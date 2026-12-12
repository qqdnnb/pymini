"""节点 8 的回归测试：交互界面（REPL）。"""

from __future__ import annotations

import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pymini.repl import Repl  # noqa: E402


class FakeTty(io.StringIO):
    def isatty(self):
        return True


def run_repl(text, interactive=False):
    stdin = FakeTty(text) if interactive else io.StringIO(text)
    out, err = io.StringIO(), io.StringIO()
    code = Repl(stdin=stdin, stdout=out, stderr=err, interactive=interactive).run()
    return code, out.getvalue(), err.getvalue()


class TestRepl(unittest.TestCase):
    def test_banner_and_prompts(self):
        code, out, err = run_repl("1 + 1\n", interactive=True)
        self.assertEqual(code, 0)
        self.assertIn("pymini", out)
        self.assertIn(">>> ", out)
        self.assertIn("2", out)

    def test_piped_mode_has_no_prompts(self):
        code, out, err = run_repl("1 + 1\n")
        self.assertNotIn(">>> ", out)
        self.assertIn("2", out)

    def test_expression_prints_repr(self):
        code, out, err = run_repl("1 + 1\n" + '"x"\n' + "[1, 2]\n")
        self.assertEqual(code, 0)
        self.assertIn("2", out)
        self.assertIn("'x'", out)
        self.assertIn("[1, 2]", out)

    def test_statement_no_output(self):
        code, out, err = run_repl("x = 5\nprint(x)\n")
        self.assertIn("5", out)
        self.assertNotIn("None", out)

    def test_underscore_last_value(self):
        code, out, err = run_repl("2 * 3\n_ + 1\n")
        lines = [ln for ln in out.splitlines() if ln.strip() in ("6", "7")]
        self.assertEqual(lines, ["6", "7"])

    def test_multiline_def(self):
        code, out, err = run_repl(
            "def add(a, b):\n    return a + b\n\nadd(2, 3)\n")
        self.assertIn("5", out)

    def test_multiline_def_interactive_needs_blank_line(self):
        code, out, err = run_repl(
            "def add(a, b):\n    return a + b\n\nadd(2, 3)\n", interactive=True)
        self.assertIn("5", out)
        self.assertIn("... ", out)

    def test_error_does_not_exit(self):
        code, out, err = run_repl("nope()\n1 + 1\n")
        self.assertEqual(code, 0)
        self.assertIn("NameError", err)
        self.assertIn("2", out)

    def test_exit_stops(self):
        code, out, err = run_repl("1 + 1\nexit()\nprint('no')\n")
        self.assertIn("2", out)
        self.assertNotIn("no", out)

    def test_syntax_error_recovery(self):
        code, out, err = run_repl("print(]\n3\n")
        self.assertIn("SyntaxError", err)
        self.assertIn("3", out)

    def test_try_except_in_repl(self):
        code, out, err = run_repl(
            "try:\n    1 / 0\nexcept ZeroDivisionError:\n    print('zero')\n\n")
        self.assertIn("zero", out)


if __name__ == "__main__":
    unittest.main()
