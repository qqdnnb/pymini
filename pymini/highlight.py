"""语法高亮：把源码着色成终端 ANSI 文本。

独立扫描（不依赖语法树），所以拼写错误、半截代码也能着色，适合编辑器和仓库展示。
变量名/函数名一类默认颜色，关键字、内建、字符串、数字、注释、装饰器各有颜色。
"""

from __future__ import annotations

import os
import re

from .tokens import KEYWORDS

SOFT_KEYWORDS = {"match", "case", "type", "_"}

BUILTIN_NAMES = {
    "print", "range", "len", "str", "int", "float", "bool", "abs", "round",
    "list", "tuple", "dict", "set", "frozenset", "sorted", "sum", "min", "max",
    "any", "all", "enumerate", "zip", "map", "filter", "reversed", "chr", "ord",
    "hex", "oct", "bin", "divmod", "pow", "iter", "next", "slice", "id",
    "callable", "isinstance", "issubclass", "property", "staticmethod",
    "classmethod", "open", "exit", "quit", "repr", "type", "object", "super",
    "True", "False", "None", "NotImplemented", "Ellipsis", "Exception",
    "BaseException", "ValueError", "TypeError", "KeyError", "IndexError",
    "NameError", "AttributeError", "RuntimeError", "ZeroDivisionError",
    "StopIteration", "AssertionError", "ImportError", "OSError", "IOError",
    "ModuleNotFoundError", "RecursionError", "ArithmeticError", "LookupError",
}

COLORS = {
    "keyword": "\033[35m",
    "builtin": "\033[36m",
    "string": "\033[32m",
    "number": "\033[33m",
    "comment": "\033[90m",
    "decorator": "\033[34m",
    "definition": "\033[1;33m",
    "operator": "\033[37m",
}
RESET = "\033[0m"

NAME_RE = re.compile(r"[^\W\d]\w*", re.UNICODE)
NUMBER_RE = re.compile(
    r"0[xX][0-9a-fA-F_]+|0[oO][0-7_]+|0[bB][01_]+"
    r"|(\d[\d_]*(\.\d*)?|\.\d+)([eE][+-]?\d+)?[jJ]?"
)
OPERATORS = sorted(
    {"**=", "//=", ">>=", "<<=", "!=", "==", "<=", ">=", "->", ":=", "**", "//",
     "<<", ">>", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "@=",
     "+", "-", "*", "/", "%", "@", "&", "|", "^", "~", "<", ">", "=",
     ":", ";", ".", ",", "(", ")", "[", "]", "{", "}"},
    key=len, reverse=True,
)

STRING_PREFIX_RE = re.compile(r"(?i)(?:r|u|b|f|br|rb|fr|rf|ur|ru)*")


def use_color(force=None):
    if force is not None:
        return force
    if os.environ.get("NO_COLOR"):
        return False
    return True


def _paint(text, kind, enabled):
    if not enabled or kind is None:
        return text
    return COLORS.get(kind, "") + text + RESET


def highlight(source, color=None):
    """把源码着色；color=False 时原样返回（便于测试与管道）。"""
    enabled = use_color(color)
    out = []
    index = 0
    length = len(source)
    line_start = True
    previous_word = None

    def emit(text, kind=None):
        out.append(_paint(text, kind, enabled))

    while index < length:
        ch = source[index]

        # 注释
        if ch == "#":
            end = source.find("\n", index)
            if end == -1:
                end = length
            emit(source[index:end], "comment")
            index = end
            continue

        # 字符串（含 r/b/f/u 前缀）
        if ch in "\"'":
            quote = ch
            triple = source.startswith(quote * 3, index)
            end = index + (3 if triple else 1)
            while end < length:
                if source[end] == "\\":
                    end += 2
                    continue
                if triple:
                    if source.startswith(quote * 3, end):
                        end += 3
                        break
                elif source[end] == quote:
                    end += 1
                    break
                end += 1
            emit(source[index:min(end, length)], "string")
            index = min(end, length)
            line_start = False
            continue

        # 字符串前缀：r"..." / f"..." 之类
        if ch in "rRbBuUfF":
            m = STRING_PREFIX_RE.match(source, index)
            if m:
                after = m.end()
                if after < length and source[after] in "\"'":
                    continue  # 交给下一轮的字符串分支
                if after > index:
                    pass

        # 数字
        if ch.isdigit() or (ch == "." and index + 1 < length and source[index + 1].isdigit()):
            m = NUMBER_RE.match(source, index)
            if m:
                emit(m.group(0), "number")
                index = m.end()
                line_start = False
                previous_word = None
                continue

        # 名字 / 关键字 / 内建
        m = NAME_RE.match(source, index)
        if m:
            word = m.group(0)
            if word in KEYWORDS or word in SOFT_KEYWORDS:
                kind = "keyword"
            elif previous_word in ("def", "class"):
                kind = "definition"
            elif word in BUILTIN_NAMES:
                kind = "builtin"
            else:
                kind = None
            emit(word, kind)
            index = m.end()
            previous_word = word
            line_start = False
            continue

        # 装饰器
        if ch == "@" and line_start:
            m = NAME_RE.match(source, index + 1)
            if m:
                emit(source[index:m.end()], "decorator")
                index = m.end()
                line_start = False
                previous_word = None
                continue

        if ch in " \t":
            emit(ch)
            index += 1
            continue
        if ch == "\n":
            emit(ch)
            index += 1
            line_start = True
            previous_word = None
            continue

        for op in OPERATORS:
            if source.startswith(op, index):
                emit(op, "operator")
                index += len(op)
                line_start = False
                previous_word = None
                break
        else:
            emit(ch)
            index += 1
            line_start = False

    return "".join(out)


def highlight_file(path):
    with open(path, "r", encoding="utf-8-sig") as handle:
        return highlight(handle.read())
