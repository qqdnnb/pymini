"""最小可用的 LSP（Language Server Protocol）服务：./pm lsp

编辑器（VS Code / Neovim / Emacs）通过 stdin/stdout 的 JSON-RPC 和它通信，支持：
- 语法诊断（打开/修改文件就推送 publishDiagnostics）
- 补全（关键字、内建、文件里出现过的名字）
- 悬停（关键字与内建函数的说明）
- 文档符号（顶层函数/类）
- shutdown / exit
没有依赖第三方库；只做单文件、全量同步。
"""

from __future__ import annotations

import json
import re
import sys

from . import __version__, complete, compiler, help_, lexer, parser
from .errors import PyError
from .vm import VM

KEYWORDS = set(lexer.KEYWORDS)

_SEVERITY_ERROR = 1
_SEVERITY_WARNING = 2


# ---------------------------------------------------------------- JSON-RPC
def read_message(stream):
    headers = {}
    while True:
        line = stream.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        key, _, value = line.decode("ascii", "replace").partition(":")
        headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", 0))
    if length <= 0:
        return None
    body = stream.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def write_message(stream, payload):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    stream.write(f"Content-Length: {len(data)}\r\n\r\n".encode("ascii"))
    stream.write(data)
    stream.flush()


def response(message_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": message_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    return payload


def notification(method, params):
    return {"jsonrpc": "2.0", "method": method, "params": params}


# ---------------------------------------------------------------- 服务
class Server:
    def __init__(self, stdin=None, stdout=None):
        self.stdin = stdin or sys.stdin.buffer
        self.stdout = stdout or sys.stdout.buffer
        self.documents = {}  # uri -> text
        self.vm = VM()
        self.shutdown = False

    # ------------------------------------------------------------ 工具
    def send(self, payload):
        write_message(self.stdout, payload)

    def log(self, message):
        self.send(notification("window/logMessage",
                               {"type": 3, "message": f"pymini: {message}"}))

    def document_text(self, params):
        uri = params["textDocument"]["uri"]
        return uri, self.documents.get(uri, "")

    @staticmethod
    def position_of(text, line, character):
        lines = text.splitlines(keepends=True)
        if line >= len(lines):
            return len(text)
        return sum(len(item) for item in lines[:line]) + min(character, len(lines[line]))

    # ------------------------------------------------------------ 诊断
    def diagnose(self, uri, text):
        problems = []
        try:
            tokens = lexer.tokenize(text, uri)
            tree = parser.parse(tokens, uri, text)
            compiler.Compiler(uri).compile_module(tree)
        except PyError as err:
            source_lines = text.splitlines() or [""]
            line = min(max((err.line or 1) - 1, 0), len(source_lines) - 1)
            character = max((err.col or 1) - 1, 0)
            character = min(character, len(source_lines[line]))
            problems.append({
                "range": {
                    "start": {"line": line, "character": character},
                    "end": {"line": line, "character": character + 1},
                },
                "severity": _SEVERITY_ERROR,
                "source": "pymini",
                "message": f"{err.kind}: {err.msg}",
            })
        self.send(notification("textDocument/publishDiagnostics",
                               {"uri": uri, "diagnostics": problems}))
        return problems

    # ------------------------------------------------------------ 补全
    def word_at(self, text, position):
        offset = self.position_of(text, position["line"], position["character"])
        start = offset
        while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
            start -= 1
        end = offset
        while end < len(text) and (text[end].isalnum() or text[end] == "_"):
            end += 1
        return text[start:end], text[start:offset]

    def names_in_document(self, text):
        names = set()
        try:
            for token in lexer.tokenize(text):
                if token.kind == "NAME":
                    names.add(token.value)
        except PyError:
            for match in re.finditer(r"[^\W\d]\w*", text):
                names.add(match.group(0))
        return names

    def completion_items(self, text, position):
        word, prefix = self.word_at(text, position)
        candidates = set(complete.available_names(self.vm))
        candidates |= self.names_in_document(text)
        base = candidates if not prefix else {
            item for item in candidates if item.startswith(prefix)
        }
        if not base:
            base = {item for item in candidates if item.lower().startswith(prefix.lower())}
        items = []
        for name in sorted(base):
            kind = 14 if name in KEYWORDS else (3 if name in self.vm.builtins else 6)
            items.append({"label": name, "kind": kind})
        return items

    # ------------------------------------------------------------ 悬停
    def hover_text(self, text, position):
        word, _ = self.word_at(text, position)
        if not word:
            return None
        if word in help_.KEYWORD_DOCS:
            body = "```python\n" + help_.KEYWORD_DOCS[word] + "\n```"
            return {"contents": {"kind": "markdown", "value": f"**{word}**\n\n{body}"}}
        doc = help_.BUILTIN_DOCS.get(word)
        if doc:
            signature, description = doc
            value = f"```python\n{signature}\n```\n\n{description}"
            return {"contents": {"kind": "markdown", "value": value}}
        if word in self.vm.builtins:
            return {"contents": {"kind": "markdown",
                                 "value": f"内建对象 `{word}`"}}
        return None

    # ------------------------------------------------------------ 文档符号
    def document_symbols(self, text):
        symbols = []
        try:
            tokens = lexer.tokenize(text)
            tree = parser.parse(tokens, text)
        except PyError:
            return symbols
        from . import nodes

        for stmt in tree.body:
            if isinstance(stmt, nodes.FunctionDef):
                symbols.append(self._symbol(stmt.name, 12, stmt.line))
            elif isinstance(stmt, nodes.ClassDef):
                children = []
                for inner in stmt.body:
                    if isinstance(inner, nodes.FunctionDef):
                        children.append(self._symbol(inner.name, 6, inner.line))
                item = self._symbol(stmt.name, 5, stmt.line)
                if children:
                    item["children"] = children
                symbols.append(item)
        return symbols

    @staticmethod
    def _symbol(name, kind, line):
        line = max(line - 1, 0)
        rng = {"start": {"line": line, "character": 0},
               "end": {"line": line, "character": len(name) + 10}}
        return {"name": name, "kind": kind, "range": rng, "selectionRange": rng}

    # ------------------------------------------------------------ 主循环
    def capabilities(self):
        return {
            "textDocumentSync": 1,  # full
            "completionProvider": {"triggerCharacters": ["."]},
            "hoverProvider": True,
            "documentSymbolProvider": True,
        }

    def handle(self, message):
        method = message.get("method")
        message_id = message.get("id")
        params = message.get("params") or {}

        if method == "initialize":
            self.send(response(message_id, {
                "capabilities": self.capabilities(),
                "serverInfo": {"name": "pymini", "version": __version__},
            }))
            return None
        if method == "initialized":
            return None
        if method == "shutdown":
            self.shutdown = True
            self.send(response(message_id, None))
            return None
        if method == "exit":
            return "exit"

        if method == "textDocument/didOpen":
            document = params["textDocument"]
            self.documents[document["uri"]] = document["text"]
            self.diagnose(document["uri"], document["text"])
            return None
        if method == "textDocument/didChange":
            uri = params["textDocument"]["uri"]
            changes = params.get("contentChanges") or []
            if changes:
                self.documents[uri] = changes[-1].get("text", self.documents.get(uri, ""))
            self.diagnose(uri, self.documents.get(uri, ""))
            return None
        if method == "textDocument/didClose":
            uri = params["textDocument"]["uri"]
            self.documents.pop(uri, None)
            self.send(notification("textDocument/publishDiagnostics",
                                   {"uri": uri, "diagnostics": []}))
            return None

        if method == "textDocument/completion":
            uri, text = self.document_text(params)
            items = self.completion_items(text, params["position"])
            self.send(response(message_id, {"isIncomplete": False, "items": items}))
            return None
        if method == "textDocument/hover":
            uri, text = self.document_text(params)
            hover = self.hover_text(text, params["position"])
            self.send(response(message_id, hover))
            return None
        if method == "textDocument/documentSymbol":
            uri, text = self.document_text(params)
            self.send(response(message_id, self.document_symbols(text)))
            return None

        if message_id is not None:
            self.send(response(message_id, None, {"code": -32601,
                                                  "message": f"未支持的方法: {method}"}))
        return None

    def run(self):
        while True:
            message = read_message(self.stdin)
            if message is None:
                return 0
            result = self.handle(message)
            if result == "exit":
                return 0


def main():
    return Server().run()
