"""节点 1 的回归测试：算数、字符串、print、-c / 文件执行、报错格式。

对照方式：同一段代码分别交给 pymini 和真 python3，比较 stdout 是否一字不差。
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pymini import cli  # noqa: E402


def run_pymini(source, filename="<string>"):
    """在进程内跑一段代码，返回 (退出码, stdout, stderr)。"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run_source(source, filename)
    return code, out.getvalue(), err.getvalue()


def run_cpython(source):
    proc = subprocess.run([sys.executable, "-c", source], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


# 这些片段只用到节点 1 的能力，两边的 stdout 必须完全一样
SNIPPETS = [
    'print(1+2*3)',
    'print((1+2)*3)',
    'print(2**3**2)',
    'print(-2**2)',
    'print(7//2, 7%3, 10/4)',
    'print(0x1f, 0o17, 0b101, 1_000)',
    'print(1.5e3, .5, 1.)',
    'print("a" "b")',
    'print("a" * 3, "abc" + "d")',
    'print("tab\\there")',
    'print("line1\\nline2")',
    'print("quote:\\"", \'single:\\\'\')',
    'print(r"raw\\n")',
    'print("""triple\nlines""")',
    'print()',
    'print(1, 2.5, "x", True, False, None)',
    'print(1<2, 1<=1, 2>1, 2>=3, 1==1, 1!=2)',
    'print(not 0, not 1, not "")',
    'print(1 and 2, 0 and 2, 1 or 2, 0 or "x")',
    'print(0 or 0 or 3)',
    'print(1 and 2 and 3)',
    'print(1 | 2, 1 & 3, 1 ^ 3, ~5, 1 << 4, 256 >> 4)',
    'print(print(1))',
    'print(1); print(2)',
    'print(1+2*3-4/2)',
    'print(-(3+4), +5, - -5)',
    'print(2.0 ** 0.5)',
    'print(10 % 3.5)',
    # 注释、空行、行内多语句
    '# 只有注释\n\nprint(1)  # 行尾注释\n',
]

ERROR_CASES = [
    ('print(1+', "SyntaxError"),
    ('print(x)', "NameError"),
    ('x = 1', None),
    ('print(1/0)', "ZeroDivisionError"),
    ('print(1 + "a")', "unsupported operand type(s) for +: 'int' and 'str'"),
    ('print("abc)', "SyntaxError"),
    ('print(b"x")', "NotImplementedError"),
    ('from . import x', "NotImplementedError"),
    ('async def f():\n    pass', "NotImplementedError"),
    ('print(1 2)', "SyntaxError"),
]


class TestAgainstCPython(unittest.TestCase):
    def test_snippets_match_cpython(self):
        for src in SNIPPETS:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                expected_code, expected_out, expected_err = run_cpython(src)
                self.assertEqual(code, expected_code, f"pymini 退出码不对：{err}")
                self.assertEqual(out, expected_out)
                if expected_code:
                    self.assertEqual(err.strip(), expected_err.strip())


class TestErrors(unittest.TestCase):
    def test_error_messages(self):
        for src, needle in ERROR_CASES:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                if needle is None:
                    self.assertEqual(code, 0, f"{src!r} 现在应该能跑了：{err}")
                    continue
                self.assertEqual(code, 1, f"{src!r} 应该失败")
                self.assertIn(needle, err, f"{src!r} 的报错里应该有 {needle!r}")

    def test_caret_points_at_problem(self):
        code, out, err = run_pymini('print(1 + @)')
        self.assertEqual(code, 1)
        self.assertIn("^", err)
        self.assertIn("<string>", err)

    def test_multiline_error_has_line_number(self):
        code, out, err = run_pymini('print(1)\nprint(1 +)\n')
        self.assertEqual(code, 1)
        self.assertIn("line 2", err)


class TestCommandLine(unittest.TestCase):
    def test_version(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["-V"])
        self.assertEqual(code, 0)
        self.assertIn("pymini", out.getvalue())

    def test_help(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["-h"]), 0)
        self.assertIn("-c", out.getvalue())

    def test_unknown_option(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["--nope"]), 2)
        self.assertIn("未知选项", err.getvalue())

    def test_run_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as fh:
            fh.write("print(6*7)\n")
            path = fh.name
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli.main([path])
            self.assertEqual(code, 0)
            self.assertEqual(out.getvalue(), "42\n")
        finally:
            os.unlink(path)

    def test_missing_file(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["/no/such/file.py"]), 2)
        self.assertIn("打不开文件", err.getvalue())

    def test_no_args_enters_repl(self):
        fake_stdin = io.StringIO("")
        old_stdin = sys.stdin
        sys.stdin = fake_stdin
        try:
            self.assertEqual(cli.main([]), 0)
        finally:
            sys.stdin = old_stdin


if __name__ == "__main__":
    unittest.main()
