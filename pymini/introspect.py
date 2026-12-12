"""编辑器用的静态分析：补全候选、语法诊断、文档符号。

不执行用户代码，只做词法/语法分析 + 少量类型猜测，供 App 的 CodeMirror 插件调用。
"""

from __future__ import annotations

import re

from . import compiler, lexer, nodes, parser
from .errors import PyError
from .tokens import KEYWORDS

SOFT_KEYWORDS = {"match", "case", "type"}

NAME_RE = re.compile(r"[^\W\d]\w*", re.UNICODE)
ASSIGN_RE = re.compile(r"(?m)^[ \t]*([^\W\d]\w*)[ \t]*=[^=]")
FOR_RE = re.compile(r"\bfor[ \t]+([^\W\d]\w*)[ \t]+in\b")
DEF_RE = re.compile(r"\bdef[ \t]+([^\W\d]\w*)")
CLASS_RE = re.compile(r"\bclass[ \t]+([^\W\d]\w*)")
IMPORT_RE = re.compile(r"(?m)^[ \t]*(?:from[ \t]+[\w.]+[ \t]+import[ \t]+(.+)|import[ \t]+([\w., ]+))")


def _host_attrs(builtin_type):
    return {name for name in dir(builtin_type) if not name.startswith("_")}


TYPE_METHODS = {
    "str": _host_attrs(str),
    "list": _host_attrs(list),
    "dict": _host_attrs(dict),
    "set": _host_attrs(set),
    "tuple": _host_attrs(tuple),
    "int": _host_attrs(int),
    "float": _host_attrs(float),
    "file": {"read", "readline", "readlines", "write", "writelines", "close",
             "flush", "seek", "tell"},
    "bytes": _host_attrs(bytes),
    "bytearray": _host_attrs(bytearray),
}

_COMMON_METHODS = set()
for _names in TYPE_METHODS.values():
    _COMMON_METHODS |= _names


def builtin_names():
    """内建函数 + 内建异常类名。"""
    from . import builtins_, values

    names = set(builtins_.SIMPLE_BUILTINS) | set(builtins_.VM_BUILTINS)
    names |= set(values.EXCEPTION_CLASSES)
    names |= {"True", "False", "None", "help", "open", "input"}
    return {name for name in names if not name.startswith("_")}


# ---------------------------------------------------------------- 诊断
def lint(source):
    """返回 [{line(1起), col(1起), message, severity(1错误/2警告), kind}]。"""
    problems = []
    try:
        tokens = lexer.tokenize(source, "<editor>")
        tree = parser.parse(tokens, "<editor>", source)
        compiler.Compiler("<editor>").compile_module(tree)
    except PyError as err:
        lines = source.splitlines() or [""]
        line = min(max((err.line or 1) - 1, 0), len(lines) - 1) + 1
        col = max(err.col or 1, 1)
        col = min(col, len(lines[line - 1]) + 1)
        problems.append({
            "line": line,
            "col": col,
            "message": f"{err.kind}: {err.msg}",
            "severity": 2 if err.kind == "NotImplementedError" else 1,
            "kind": err.kind,
        })
        return problems
    return problems


# ---------------------------------------------------------------- 名字收集
def document_names(source):
    """收集文件里出现过的名字（赋值、def、class、for 目标、import、参数）。"""
    names = set()
    try:
        tokens = lexer.tokenize(source, "<editor>")
        tree = parser.parse(tokens, "<editor>", source)
    except PyError:
        tree = None
    if tree is not None:
        _walk(tree.body, names)
    if not names:
        names |= set(ASSIGN_RE.findall(source))
        names |= set(FOR_RE.findall(source))
        names |= set(DEF_RE.findall(source))
        names |= set(CLASS_RE.findall(source))
    for _line, imports in _import_names(source):
        names |= imports
    return sorted(names)


def _walk(body, names):
    for stmt in body:
        if isinstance(stmt, nodes.Assign):
            for target in stmt.targets:
                _collect_target(target, names)
        elif isinstance(stmt, nodes.AugAssign):
            _collect_target(stmt.target, names)
        elif isinstance(stmt, (nodes.For,)):
            _collect_target(stmt.target, names)
            _walk(stmt.body, names)
        elif isinstance(stmt, nodes.FunctionDef):
            names.add(stmt.name)
            for param in stmt.params:
                names.add(param.name)
            _walk(stmt.body, names)
        elif isinstance(stmt, nodes.ClassDef):
            names.add(stmt.name)
            _walk(stmt.body, names)
        elif isinstance(stmt, nodes.If):
            _walk(stmt.body, names)
            _walk(stmt.orelse, names)
        elif isinstance(stmt, (nodes.While,)):
            _walk(stmt.body, names)
            _walk(stmt.orelse, names)
        elif isinstance(stmt, nodes.Try):
            _walk(stmt.body, names)
            for handler in stmt.handlers:
                if handler.name:
                    names.add(handler.name)
                _walk(handler.body, names)
            _walk(stmt.orelse, names)
            _walk(stmt.finalbody, names)
        elif isinstance(stmt, nodes.With):
            for item in stmt.items:
                if item.target is not None:
                    _collect_target(item.target, names)
            _walk(stmt.body, names)
        elif isinstance(stmt, nodes.Import):
            for module, alias in stmt.names:
                names.add(alias or module.split(".")[0])
        elif isinstance(stmt, nodes.ImportFrom):
            for name, alias in (stmt.names or []):
                names.add(alias or name)


def _collect_target(target, names):
    if isinstance(target, nodes.Name):
        names.add(target.id)
    elif isinstance(target, (nodes.Tuple, nodes.List)):
        for item in target.items:
            if isinstance(item, nodes.Starred):
                _collect_target(item.value, names)
            else:
                _collect_target(item, names)


def _import_names(source):
    result = []
    for match in IMPORT_RE.finditer(source):
        part = match.group(1) or match.group(2) or ""
        names = set()
        for chunk in part.split(","):
            words = chunk.strip().split()
            if not words:
                continue
            if "as" in words:
                names.add(words[words.index("as") + 1])
            else:
                names.add(words[0].split(".")[0])
        result.append((match.start(), names))
    return result


# ---------------------------------------------------------------- 类型猜测
def _literal_type(text):
    text = text.strip()
    if not text:
        return None
    if text[0] in "\"'":
        return "str"
    if text[0] == "[":
        return "list"
    if text[0] == "{":
        return "dict" if ":" in text else "set"
    if text[0] == "(":
        return "tuple"
    if re.fullmatch(r"\d+", text):
        return "int"
    if re.fullmatch(r"\d+\.\d*|\d*\.\d+", text):
        return "float"
    if text.startswith("True") or text.startswith("False"):
        return "bool"
    call = re.match(r"(str|list|dict|set|tuple|int|float|open)\(", text)
    if call:
        return "file" if call.group(1) == "open" else call.group(1)
    return None


def guess_type(source, name, offset):
    if name[0] in "\"'":
        return "str"
    if name in ("True", "False"):
        return "bool"
    if not name.isidentifier():
        return None
    latest = None
    for match in re.finditer(rf"(?m)^[ \t]*{re.escape(name)}[ \t]*=[ \t]*(.+)$", source[:offset]):
        latest = match.group(1)
    if latest is not None:
        return _literal_type(latest)
    for match in re.finditer(rf"\bfor[ \t]+{re.escape(name)}[ \t]+in[ \t]+(.+):", source[:offset]):
        guess = _literal_type(match.group(1))
        if guess in ("str", "list", "dict", "set", "tuple"):
            return {"str": "str", "list": "list", "dict": "dict",
                    "set": "set", "tuple": "tuple"}[guess]
    return None


# ---------------------------------------------------------------- 补全
def _word_prefix(source, offset):
    start = offset
    while start > 0 and (source[start - 1].isalnum() or source[start - 1] == "_"):
        start -= 1
    return source[start:offset]


def complete(source, offset):
    """返回 [{'label': 名字, 'kind': kind}]，kind 与 LSP 一致（14 关键字/3 函数/6 变量）。"""
    prefix = _word_prefix(source, offset)
    line_head = source[:offset].rsplit("\n", 1)[-1]
    member_match = re.match(r"^(.*?)\.([\w]*)$", line_head)
    if member_match:
        base = member_match.group(1).strip().split()[-1] if member_match.group(1).strip() else ""
        type_name = guess_type(source, base, offset)
        methods = TYPE_METHODS.get(type_name) if type_name else _COMMON_METHODS
        items = [{"label": name, "kind": 2, "detail": type_name or "?"}
                 for name in sorted(methods) if name.startswith(prefix)]
        return items

    names = set(builtin_names()) | set(document_names(source))
    names |= KEYWORDS | SOFT_KEYWORDS
    items = []
    for name in sorted(names):
        if not name.startswith(prefix):
            continue
        if name in KEYWORDS or name in SOFT_KEYWORDS:
            kind = 14
        elif name in builtin_names():
            kind = 3
        else:
            kind = 6
        items.append({"label": name, "kind": kind, "detail": ""})
    return items


# ---------------------------------------------------------------- 签名/定义
DEF_SIG_RE = re.compile(r"(?m)^[ \t]*def[ \t]+{name}[ \t]*\(([^)]*)\)")
BUILTIN_SIGS = {}


def _builtin_signatures():
    if BUILTIN_SIGS:
        return BUILTIN_SIGS
    from . import help_

    for name, (signature, _text) in help_.BUILTIN_DOCS.items():
        BUILTIN_SIGS[name] = signature
    return BUILTIN_SIGS


def signature_for(source, name):
    """返回函数的签名文本（含参数），找不到返回 None。"""
    match = DEF_SIG_RE.search(source, 0)
    for match in re.finditer(rf"(?m)^[ \t]*def[ \t]+{re.escape(name)}[ \t]*\(([^)]*)\)",
                             source):
        tail = source[match.start():match.end() + 80]
        returns = re.search(r"\)\s*->\s*([^:\n]+):", tail)
        params = " ".join(match.group(1).split())
        suffix = f" -> {returns.group(1).strip()}" if returns else ""
        return f"{name}({params}){suffix}"
    builtin = _builtin_signatures().get(name)
    if builtin:
        return builtin
    return None


def find_definition(source, name):
    """找名字的定义行（def/class/赋值），返回 1 起的行号或 None。"""
    if not name or not name.isidentifier():
        return None
    patterns = [
        rf"(?m)^[ \t]*(?:def|class)[ \t]+{re.escape(name)}\b",
        rf"(?m)^[ \t]*{re.escape(name)}[ \t]*=[^=]",
        rf"(?m)^[ \t]*{re.escape(name)}[ \t]*:[^=]",
    ]
    for pattern in patterns:
        match = re.search(pattern, source)
        if match:
            return source.count("\n", 0, match.start()) + 1
    return None


def word_at(source, offset):
    start = offset
    while start > 0 and (source[start - 1].isalnum() or source[start - 1] == "_"):
        start -= 1
    end = offset
    while end < len(source) and (source[end].isalnum() or source[end] == "_"):
        end += 1
    return source[start:end], start, end


# ---------------------------------------------------------------- 格式化
def format_source(source):
    """保守格式化：去行尾空白、缩进里的 tab 换 4 空格、最多两个连续空行、末尾一个换行。"""
    lines = source.splitlines()
    output = []
    blank = 0
    for line in lines:
        stripped_right = line.rstrip()
        if not stripped_right:
            blank += 1
            if blank <= 2:
                output.append("")
            continue
        blank = 0
        indent = len(stripped_right) - len(stripped_right.lstrip(" \t"))
        prefix = stripped_right[:indent].replace("\t", "    ")
        output.append(prefix + stripped_right[indent:])
    while output and not output[-1]:
        output.pop()
    return "\n".join(output) + "\n"


# ---------------------------------------------------------------- 文档符号
def symbols(source):
    try:
        tree = parser.parse(lexer.tokenize(source, "<editor>"), "<editor>", source)
    except PyError:
        return []
    result = []
    for stmt in tree.body:
        if isinstance(stmt, nodes.FunctionDef):
            result.append({"name": stmt.name, "kind": "function", "line": stmt.line,
                           "detail": "def"})
        elif isinstance(stmt, nodes.ClassDef):
            children = [inner.name for inner in stmt.body
                        if isinstance(inner, nodes.FunctionDef)]
            result.append({"name": stmt.name, "kind": "class", "line": stmt.line,
                           "detail": ", ".join(children[:4])})
    return result
