"""节点 5 的回归测试：异常、try/except/finally、raise、assert、with 的异常路径。"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pymini import cli  # noqa: E402


def run_pymini(source):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run_source(source)
    return code, out.getvalue(), err.getvalue()


def run_cpython(source):
    proc = subprocess.run([sys.executable, "-c", source], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


SNIPPETS = [
    # 基本捕获
    'try:\n    raise ValueError("坏")\nexcept ValueError:\n    print("caught")',
    'try:\n    x = 1 / 0\nexcept ZeroDivisionError as e:\n    print("zero", e)',
    'try:\n    int("abc")\nexcept ValueError as e:\n    print(type(e) == ValueError if False else "value")',
    'try:\n    [1][5]\nexcept IndexError as e:\n    print(e)',
    'try:\n    {"a": 1}["b"]\nexcept KeyError as e:\n    print(e)',
    'try:\n    undefined_name\nexcept NameError as e:\n    print("name")',
    'try:\n    1 + "a"\nexcept TypeError as e:\n    print("type", str(e))',
    'try:\n    raise RuntimeError("x")\nexcept (ValueError, RuntimeError) as e:\n    print("tuple", e)',
    'try:\n    raise KeyError("k")\nexcept Exception as e:\n    print("base", e, e.args)',
    'try:\n    raise ValueError(1, 2)\nexcept ValueError as e:\n    print(e.args)',
    # 多分支
    'def f(n):\n    try:\n        if n == 1:\n            raise ValueError("v")\n        raise KeyError("k")\n    except ValueError:\n        return "value"\n    except KeyError:\n        return "key"\nprint(f(1), f(2))',
    'try:\n    pass\nexcept ValueError:\n    print("no")\nelse:\n    print("else")',
    'try:\n    raise ValueError\nexcept ValueError:\n    print("handler")\nelse:\n    print("else")',
    # finally
    'try:\n    print("try")\nfinally:\n    print("finally")',
    'try:\n    raise ValueError("x")\nexcept ValueError:\n    print("caught")\nfinally:\n    print("finally")',
    'def f():\n    try:\n        return "r"\n    finally:\n        print("cleanup")\nprint(f())',
    'def f():\n    try:\n        raise ValueError("x")\n    finally:\n        print("cleanup")\ntry:\n    f()\nexcept ValueError:\n    print("outer")',
    'i = 0\nwhile i < 3:\n    try:\n        i += 1\n        if i == 2:\n            continue\n        print("body", i)\n    finally:\n        print("fin", i)',
    'n = 0\nfor x in [1, 2, 3]:\n    try:\n        if x == 2:\n            break\n        n += x\n    finally:\n        print("fin", x)\nprint(n)',
    'def f():\n    try:\n        return 1\n    finally:\n        return 2\nprint(f())',
    # 嵌套与重抛
    'try:\n    try:\n        raise RuntimeError("inner")\n    finally:\n        print("inner finally")\nexcept RuntimeError as e:\n    print("outer", e)',
    'try:\n    raise ValueError("first")\nexcept ValueError:\n    try:\n        raise KeyError("second")\n    except KeyError as e:\n        print("nested", e)',
    # raise 类 / 裸 raise
    'try:\n    raise ValueError\nexcept ValueError as e:\n    print(repr(e))',
    'def f():\n    try:\n        raise ValueError("x")\n    except ValueError:\n        raise\n\ntry:\n    f()\nexcept ValueError as e:\n    print("reraised", e)',
    # assert
    'assert True\nprint("ok")',
    'try:\n    assert False, "消息"\nexcept AssertionError as e:\n    print(e)',
    # with 正常与异常
    'class C:\n    def __enter__(self):\n        print("enter")\n        return self\n    def __exit__(self, t, v, tb):\n        print("exit", t)\nwith C():\n    print("body")',
    'class C:\n    def __enter__(self):\n        return self\n    def __exit__(self, t, v, tb):\n        print("swallow")\n        return True\nwith C():\n    raise ValueError("x")\nprint("after")',
    'class C:\n    def __enter__(self):\n        return self\n    def __exit__(self, t, v, tb):\n        print("not swallow")\n        return False\ntry:\n    with C():\n        raise ValueError("x")\nexcept ValueError as e:\n    print("caught", e)',
    'class A:\n    def __enter__(self):\n        print("A enter")\n    def __exit__(self, *a):\n        print("A exit")\nclass B:\n    def __enter__(self):\n        print("B enter")\n    def __exit__(self, *a):\n        print("B exit")\nwith A(), B():\n    print("body")',
    # 异常链：raise ... from
    'try:\n    try:\n        raise ValueError("inner")\n    except ValueError as err:\n        raise RuntimeError("outer") from err\nexcept RuntimeError as err:\n    print("cause:", err.__cause__)',
    'def f():\n    try:\n        raise ValueError("inner")\n    except ValueError as err:\n        raise KeyError("outer")\ntry:\n    f()\nexcept KeyError as err:\n    print("context:", err.__context__)',
    # with 内 return / break 也要调 __exit__
    'class C:\n    def __enter__(self):\n        print("enter")\n        return self\n    def __exit__(self, t, v, tb):\n        print("exit", t is None)\n        return False\n\ndef f():\n    with C():\n        return "ret"\nprint(f())',
    'class C:\n    def __enter__(self):\n        return self\n    def __exit__(self, *a):\n        print("exit")\n        return False\nfor i in range(2):\n    with C():\n        if i == 1:\n            break\nprint("done")',
    # 异常作为值传递
    'errs = [ValueError("a"), KeyError("b")]\nfor e in errs:\n    print(e)',
]


class TestAgainstCPython(unittest.TestCase):
    def test_snippets_match_cpython(self):
        for src in SNIPPETS:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                expected_code, expected_out, expected_err = run_cpython(src)
                self.assertEqual(code, expected_code, f"pymini 退出码不对：{err}")
                self.assertEqual(out, expected_out)
                self.assertEqual(err.strip(), expected_err.strip())


class TestTraceback(unittest.TestCase):
    def test_uncaught_has_traceback(self):
        src = "def inner():\n    raise ValueError('坏了')\n\ndef outer():\n    inner()\n\nouter()\n"
        code, out, err = run_pymini(src)
        self.assertEqual(code, 1)
        self.assertIn("Traceback (most recent call last):", err)
        self.assertIn("in inner", err)
        self.assertIn("in outer", err)
        self.assertIn("in <module>", err)
        self.assertIn("ValueError: 坏了", err)
        # 外层应该在前面（和 CPython 一样，"most recent call last"）
        self.assertLess(err.index("in <module>"), err.index("in inner"))

    def test_runtime_error_traceback(self):
        code, out, err = run_pymini("def f():\n    return 1 / 0\n\nf()\n")
        self.assertEqual(code, 1)
        self.assertIn("Traceback (most recent call last):", err)
        self.assertIn("ZeroDivisionError: division by zero", err)

    def test_uncaught_custom_class_error(self):
        code, out, err = run_pymini("try:\n    {}['k']\nexcept KeyError:\n    raise ValueError('换成别的')\n")
        self.assertEqual(code, 1)
        self.assertIn("ValueError: 换成别的", err)


class TestErrors(unittest.TestCase):
    def test_bad_exception_usage(self):
        cases = [
            ('raise 1', "exceptions must derive from BaseException"),
            ('raise int', "exceptions must derive from BaseException"),
            ('raise', "No active exception to reraise"),
            ('try:\n    pass', "except"),
            ('except ValueError:\n    pass', "unexpected 'except'"),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                self.assertEqual(code, 1, f"{src!r} 应该失败，实际输出：{out}{err}")
                self.assertIn(needle, err)


if __name__ == "__main__":
    unittest.main()
