"""节点 2 的回归测试：变量、控制流、函数、关键字参数。

同样用"真 python3 跑一遍，比对 stdout"的办法。
"""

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
    # 变量与增量赋值
    'x = 1\nx += 2\nx *= 3\nprint(x)',
    'a = "x"\na += "y"\nprint(a)',
    'x = 5\nx -= 1\nx //= 2\nx %= 2\nprint(x)',
    # 分号与空行
    'x = 1; y = 2; print(x + y)',
    'x = 1\n\n\nprint(x)\n',
    # if / elif / else
    'x = 3\nif x > 5:\n    print("big")\nelif x > 2:\n    print("mid")\nelse:\n    print("small")',
    'if 0:\n    print(1)\nelse:\n    print(2)',
    'if "s":\n    print("truthy")',
    # 单行 if
    'x = 1\nif x: print("inline")\nelse: print("no")',
    # while / else / break
    'i = 0\nwhile i < 3:\n    print(i)\n    i += 1',
    'i = 0\nwhile i < 5:\n    i += 1\n    if i == 3:\n        break\nelse:\n    print("never")\nprint(i)',
    'i = 0\nwhile i < 3:\n    i += 1\nelse:\n    print("done", i)',
    # for / range / else / continue
    'for i in range(3):\n    print(i)',
    'for i in range(1, 5, 2):\n    print(i)',
    'for i in range(4):\n    if i % 2:\n        continue\n    print(i)',
    'for i in range(3):\n    print(i)\nelse:\n    print("end")',
    'for i in range(5):\n    if i == 2:\n        break\nelse:\n    print("no break")\nprint("after", i)',
    'for ch in "abc":\n    print(ch)',
    # 函数
    'def f():\n    print("hi")\nf()',
    'def add(a, b):\n    return a + b\nprint(add(2, 3))',
    'def add(a, b=10):\n    return a + b\nprint(add(1), add(1, 2))',
    'def f(a, b=2, c=3):\n    print(a, b, c)\nf(1)\nf(1, 5)\nf(1, c=9)',
    'def f(*args):\n    print(len(args), args)\nf()\nf(1, 2, 3)',
    'def f(**kw):\n    print(kw)\nf(a=1, b=2)',
    'def f(a, *rest, **kw):\n    print(a, rest, len(kw))\nf(1, 2, 3, x=4)',
    'def fib(n):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)\nprint(fib(15))',
    'def f():\n    return\nprint(f())',
    'def f():\n    pass\nprint(f())',
    'def f(x):\n    return x * 2\nprint(f(f(3)))',
    'def greet(name="world"):\n    return "hello " + name\nprint(greet(), greet("you"))',
    # match / case
    'def f(v):\n    match v:\n        case 0:\n            return "zero"\n        case [a, b]:\n            return f"seq {a} {b}"\n        case {"k": x}:\n            return f"map {x}"\n        case _:\n            return "other"\nfor v in [0, [1, 2], {"k": 3}, "s"]:\n    print(f(v))',
    'def g(v):\n    match v:\n        case [a, *rest] if a > 0:\n            return (a, rest)\n        case _:\n            return None\nprint(g([1, 2, 3]), g([-1]))',
    # 条件表达式
    'x = 5\nprint("big" if x > 3 else "small")',
    'print(1 if 0 else 2 if 0 else 3)',
    # 链式比较
    'print(1 < 2 < 3, 3 > 2 > 1, 1 < 2 > 0, 1 == 1 != 2)',
    # 内建与 print 参数
    'print("a", "b", sep="-", end="!\\n")',
    'print(len("hello"), len(range(5)), abs(-3), round(2.567, 2), int("42"), float("1.5"))',
    'print(str(12), bool(0), bool("x"))',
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


class TestErrors(unittest.TestCase):
    def test_runtime_errors(self):
        cases = [
            ('return 1', "'return' outside function"),
            ('break', "'break' outside loop"),
            ('continue', "not properly in loop"),
            ('def f(a):\n    pass\nf()', "missing 1 required positional argument"),
            ('def f(a):\n    pass\nf(1, 2)', "takes 1 positional argument"),
            ('def f(a):\n    pass\nf(b=1)', "unexpected keyword argument"),
            ('def f(a):\n    pass\nf(1, a=2)', "multiple values for argument"),
            ('def f(a=1, b):\n    pass', "non-default argument"),
            ('def f():\n    return f()\nf()', "maximum recursion depth"),
            ('print(nope)', "NameError"),
            ('x = 1\nfor i in x:\n    pass', "not iterable"),
            ('def f():\n    return 1\nx = f(1)', "takes 0 positional arguments"),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                self.assertEqual(code, 1, f"{src!r} 应该失败，实际输出：{out}{err}")
                self.assertIn(needle, err)


if __name__ == "__main__":
    unittest.main()
