"""开发者体验相关测试：语法高亮、补全、智能提示、help()、--highlight。"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pymini import cli, complete, highlight  # noqa: E402
from pymini.vm import VM  # noqa: E402

SOURCE = '''"""演示用代码。"""


def add(a, b=2):
    # 注释
    total = a + "x"  # 类型错误演示
    return total + b


@staticmethod
def deco():
    pass


class Widget:
    size = 3

    def __init__(self, name):
        self.name = name


w = Widget("测试")
print(w.name, add(1), 3.14, 0x1F)
'''

def run(source):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run_source(source)
    return code, out.getvalue(), err.getvalue()


class TestHighlight(unittest.TestCase):
    def test_plain_output_keeps_source(self):
        self.assertEqual(highlight.highlight(SOURCE, color=False), SOURCE)

    def test_colored_output_has_ansi(self):
        colored = highlight.highlight(SOURCE, color=True)
        self.assertIn("\033[", colored)
        self.assertIn("\033[35mdef\033[0m", colored)      # 关键字
        self.assertIn("\033[36mprint\033[0m", colored)     # 内建
        self.assertIn("\033[33m3.14\033[0m", colored)      # 数字
        self.assertIn("\033[90m#", colored)                # 注释
        self.assertIn("\033[34m@staticmethod", colored)    # 装饰器

    def test_string_and_triple_quoted(self):
        colored = highlight.highlight('x = "abc"\ny = """多行"""\n', color=True)
        self.assertIn("\033[32m\"abc\"", colored)
        self.assertIn('"""多行"""', colored)

    def test_color_can_be_disabled_by_env(self):
        old = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        try:
            self.assertEqual(highlight.highlight("x = 1"), "x = 1")
        finally:
            if old is None:
                del os.environ["NO_COLOR"]
            else:
                os.environ["NO_COLOR"] = old


class TestCompletion(unittest.TestCase):
    def setUp(self):
        self.vm = VM()
        self.vm.globals["number"] = 42
        self.vm.globals["name"] = "abc"
        from pymini import values
        cls = values.PyClass("Thing", (), {})
        self.vm.globals["thing"] = values.PyInstance(cls)

    def test_complete_name(self):
        names = complete.complete(self.vm, "pri")
        self.assertIn("print", names)
        self.assertTrue(all(n.startswith("pri") for n in names))

    def test_complete_attribute(self):
        self.assertIn("upper", complete.complete(self.vm, "name.up"))
        self.assertEqual(complete.complete(self.vm, "number.up"), [])

    def test_complete_keywords_and_underscore(self):
        self.assertIn("return", complete.complete(self.vm, "ret"))
        self.assertIn("_", complete.complete(self.vm, "_"))

    def test_resolve_dotted(self):
        self.assertEqual(complete.resolve_dotted(self.vm, "thing"), self.vm.globals["thing"])
        self.assertIsNone(complete.resolve_dotted(self.vm, "nope.x"))

    def test_complete_after_dot_only(self):
        self.assertIn("upper", complete.complete(self.vm, "name."))


class TestHints(unittest.TestCase):
    def test_name_suggestion(self):
        code, out, err = run("pritn(1)")
        self.assertEqual(code, 1)
        self.assertIn("Did you mean: 'print'?", err)

    def test_attribute_suggestion(self):
        code, out, err = run('"abc".uper()')
        self.assertEqual(code, 1)
        self.assertIn("Did you mean: 'upper'?", err)

    def test_no_suggestion_when_nothing_similar(self):
        code, out, err = run("zzzzqqq(1)")
        self.assertEqual(code, 1)
        self.assertIn("name 'zzzzqqq' is not defined", err)
        self.assertNotIn("Did you mean", err)


class TestHelp(unittest.TestCase):
    def test_help_builtin(self):
        code, out, err = run("help(print)")
        self.assertEqual(code, 0, err)
        self.assertIn("print(*args", out)
        self.assertIn("把参数", out)

    def test_help_keyword(self):
        code, out, err = run('help("for")')
        self.assertIn("for 目标 in", out)

    def test_help_no_arg(self):
        code, out, err = run("help()")
        self.assertIn("help(对象)", out)

    def test_help_function_with_docstring(self):
        code, out, err = run('def f(a):\n    """我的函数说明"""\n    return a\nhelp(f)')
        self.assertIn("def f(a)", out)
        self.assertIn("我的函数说明", out)

    def test_help_class_with_docstring(self):
        code, out, err = run('class A:\n    """类说明"""\n    def m(self):\n        pass\nhelp(A)')
        self.assertIn("class A", out)
        self.assertIn("类说明", out)
        self.assertIn("m", out)

    def test_help_module_and_host_function(self):
        code, out, err = run("import math\nhelp(math)\nhelp(math.sqrt)")
        self.assertIn("module math", out)
        self.assertIn("sqrt", out)


class TestHighlightCli(unittest.TestCase):
    def test_cli_highlight_with_forced_color(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "demo.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("x = 1\nprint(x)\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli.main(["--highlight", path, "--color"])
            self.assertEqual(code, 0)
            self.assertIn("\033[", out.getvalue())

    def test_cli_highlight_plain(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "demo.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("x = 1\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli.main(["--highlight", path, "--no-color"])
            self.assertEqual(code, 0)
            self.assertEqual(out.getvalue(), "x = 1\n")


if __name__ == "__main__":
    unittest.main()
