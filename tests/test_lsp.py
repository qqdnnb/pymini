"""LSP 服务测试：用内存流跑一遍 initialize / 诊断 / 补全 / 悬停 / 符号 / 退出。"""

from __future__ import annotations

import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pymini.lsp import Server, read_message, write_message  # noqa: E402


def frame(payload):
    buffer = io.BytesIO()
    write_message(buffer, payload)
    return buffer.getvalue()


def run_messages(messages, tmpdir_uri="file:///tmp/demo.py"):
    stdin = io.BytesIO(b"".join(frame(item) for item in messages))
    stdout = io.BytesIO()
    server = Server(stdin=stdin, stdout=stdout)
    server.run()
    stdout.seek(0)
    replies = []
    while True:
        message = read_message(stdout)
        if message is None:
            break
        replies.append(message)
    return replies


def request(message_id, method, params=None):
    return {"jsonrpc": "2.0", "id": message_id, "method": method, "params": params or {}}


def notify(method, params):
    return {"jsonrpc": "2.0", "method": method, "params": params}


def open_doc(text, uri="file:///tmp/demo.py"):
    return notify("textDocument/didOpen",
                  {"textDocument": {"uri": uri, "languageId": "python",
                                    "version": 1, "text": text}})


class TestLsp(unittest.TestCase):
    def test_initialize_and_shutdown(self):
        replies = run_messages([
            request(1, "initialize", {"capabilities": {}}),
            notify("initialized", {}),
            request(2, "shutdown"),
            notify("exit", {}),
        ])
        init = replies[0]
        self.assertEqual(init["id"], 1)
        caps = init["result"]["capabilities"]
        self.assertIn("completionProvider", caps)
        self.assertTrue(caps["hoverProvider"])
        self.assertEqual(init["result"]["serverInfo"]["name"], "pymini")
        self.assertEqual(replies[1]["id"], 2)

    def test_diagnostics_on_bad_syntax(self):
        replies = run_messages([open_doc("def f(:\n    pass\n")])
        publish = [item for item in replies
                   if item.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(publish), 1)
        diagnostics = publish[0]["params"]["diagnostics"]
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(diagnostics[0]["severity"], 1)
        self.assertLessEqual(diagnostics[0]["range"]["start"]["line"], 1)
        self.assertIn("was never closed", diagnostics[0]["message"])

    def test_diagnostics_clean_on_valid_code(self):
        replies = run_messages([open_doc("x = 1\nprint(x)\n")])
        publish = [item for item in replies
                   if item.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(publish[0]["params"]["diagnostics"], [])

    def test_completion(self):
        text = "def greet(name):\n    return name\n\npri"
        replies = run_messages([
            open_doc(text),
            request(2, "textDocument/completion",
                    {"textDocument": {"uri": "file:///tmp/demo.py"},
                     "position": {"line": 3, "character": 3}}),
        ])
        completion = [item for item in replies if item.get("id") == 2][0]
        labels = [item["label"] for item in completion["result"]["items"]]
        self.assertIn("print", labels)
        self.assertTrue(all(label.startswith("pri") for label in labels))

    def test_hover_for_keyword_and_builtin(self):
        text = "for x in range(3):\n    print(x)\n"
        replies = run_messages([
            open_doc(text),
            request(2, "textDocument/hover",
                    {"textDocument": {"uri": "file:///tmp/demo.py"},
                     "position": {"line": 0, "character": 1}}),
            request(3, "textDocument/hover",
                    {"textDocument": {"uri": "file:///tmp/demo.py"},
                     "position": {"line": 1, "character": 6}}),
        ])
        first = [item for item in replies if item.get("id") == 2][0]
        second = [item for item in replies if item.get("id") == 3][0]
        self.assertIn("for", first["result"]["contents"]["value"])
        self.assertIn("print(", second["result"]["contents"]["value"])

    def test_document_symbols(self):
        text = "def top():\n    pass\n\nclass Box:\n    def method(self):\n        pass\n"
        replies = run_messages([
            open_doc(text),
            request(2, "textDocument/documentSymbol",
                    {"textDocument": {"uri": "file:///tmp/demo.py"}}),
        ])
        symbols = [item for item in replies if item.get("id") == 2][0]["result"]
        names = [item["name"] for item in symbols]
        self.assertEqual(names, ["top", "Box"])
        self.assertEqual(symbols[1]["children"][0]["name"], "method")

    def test_change_updates_diagnostics(self):
        uri = "file:///tmp/demo.py"
        replies = run_messages([
            open_doc("x = 1\n"),
            notify("textDocument/didChange",
                   {"textDocument": {"uri": uri, "version": 2},
                    "contentChanges": [{"text": "if True\n"}]}),
        ])
        publishes = [item for item in replies
                     if item.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(publishes), 2)
        self.assertEqual(publishes[0]["params"]["diagnostics"], [])
        self.assertGreaterEqual(len(publishes[1]["params"]["diagnostics"]), 1)


if __name__ == "__main__":
    unittest.main()
