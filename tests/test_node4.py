"""节点 4 的回归测试：类、对象、属性、继承、装饰器、闭包、with。"""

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
    # 类与实例
    'class C:\n    x = 1\nc = C()\nprint(c.x, C.x)\nc.x = 2\nprint(c.x, C.x)',
    'class C:\n    def hi(self):\n        return "hi"\nprint(C().hi())',
    'class P:\n    def __init__(self, x):\n        self.x = x\np = P(5)\nprint(p.x)',
    'class P:\n    def __init__(self, x):\n        self.x = x\n    def __repr__(self):\n        return "P<" + str(self.x) + ">"\nprint(P(3), [P(1), P(2)])',
    'class P:\n    def __str__(self):\n        return "str!"\np = P()\nprint(p, str(p))',
    'class P:\n    def __eq__(self, o):\n        return self.v == o.v\n    def __init__(self, v):\n        self.v = v\nprint(P(1) == P(1), P(1) == P(2))',
    'class V:\n    def __init__(self, x):\n        self.x = x\n    def __add__(self, o):\n        return V(self.x + o.x)\n    def __repr__(self):\n        return "V" + str(self.x)\nprint(V(1) + V(2))',
    'class Box:\n    def __init__(self, items):\n        self.items = items\n    def __len__(self):\n        return len(self.items)\n    def __getitem__(self, i):\n        return self.items[i]\nb = Box([7, 8])\nprint(len(b), b[1], b[0])',
    'class C:\n    def __call__(self, x):\n        return x * 2\nprint(C()(21))',
    'class C:\n    def __contains__(self, v):\n        return v == 1\nprint(1 in C(), 2 in C())',
    # 继承与 super
    'class A:\n    def hi(self):\n        return "A"\nclass B(A):\n    def hi(self):\n        return "B+" + super().hi()\nprint(B().hi())',
    'class A:\n    def hi(self):\n        return "A"\nclass B(A):\n    def hi(self):\n        return "B+" + super().hi()\nclass C(A):\n    def hi(self):\n        return "C+" + super().hi()\nclass D(B, C):\n    def hi(self):\n        return "D+" + super().hi()\nprint(D().hi())',
    'class A:\n    def __init__(self, n):\n        self.n = n\nclass B(A):\n    def __init__(self, n, m):\n        super().__init__(n)\n        self.m = m\nb = B(1, 2)\nprint(b.n, b.m)',
    # property / staticmethod / classmethod
    'class T:\n    def __init__(self):\n        self._v = 1\n    @property\n    def v(self):\n        return self._v * 10\nt = T()\nprint(t.v)',
    'class T:\n    @staticmethod\n    def k():\n        return "static"\nprint(T.k(), T().k())',
    'class T:\n    @classmethod\n    def make(cls):\n        return cls()\nprint(isinstance(T.make(), T))',
    # 装饰器
    'def deco(fn):\n    def wrapper(x):\n        return fn(x) + 1\n    return wrapper\n@deco\ndef f(x):\n    return x * 2\nprint(f(3))',
    'def d1(fn):\n    def w(x):\n        return fn(x) * 2\n    return w\ndef d2(fn):\n    def w(x):\n        return fn(x) + 1\n    return w\n@d1\n@d2\ndef f(x):\n    return x\nprint(f(3))',
    'def repeat(n):\n    def deco(fn):\n        def wrapper(*args):\n            total = ""\n            i = 0\n            while i < n:\n                total += fn(*args)\n                i += 1\n            return total\n        return wrapper\n    return deco\n@repeat(3)\ndef hi():\n    return "ha"\nprint(hi())',
    # 闭包 / nonlocal / global
    'def outer(n):\n    def inner(x):\n        return x + n\n    return inner\nprint(outer(5)(10))',
    'def counter():\n    n = 0\n    def step():\n        nonlocal n\n        n += 1\n        return n\n    return step\ns = counter()\nprint(s(), s(), s())',
    'g = 0\ndef bump():\n    global g\n    g += 1\nbump()\nbump()\nprint(g)',
    # with
    'class C:\n    def __enter__(self):\n        print("enter")\n        return self\n    def __exit__(self, t, v, tb):\n        print("exit")\nwith C() as c:\n    print("body")',
    'class C:\n    def __enter__(self):\n        return [1, 2]\n    def __exit__(self, t, v, tb):\n        return False\nwith C() as xs:\n    print(xs)',
    # 宿主对象的方法
    'print("abc".upper(), "a-b".split("-"), "-".join(["x", "y"]))',
    'print([3, 1, 2].count(2), [1, 2, 3].index(2))',
    'print({"a": 1}.get("a"), {"a": 1}.get("z", 0))',
    'print("  x ".strip(), "abc".startswith("ab"), "ABC".lower())',
    # __slots__
    'class P:\n    __slots__ = ("x",)\n    def __init__(self):\n        self.x = 1\np = P()\nprint(p.x)\ntry:\n    p.y = 2\nexcept AttributeError as err:\n    print("blocked", err)',
    # 内建反射
    'class C:\n    pass\nc = C()\nprint(isinstance(c, C), type(c))',
    'class C:\n    pass\nprint(getattr(C, "nope", 42), hasattr(C, "nope"))',
    'class A:\n    pass\nclass B(A):\n    pass\nprint(issubclass(B, A), issubclass(A, B))',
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
            ('class C:\n    pass\nC(1)', "takes no arguments"),
            ('object().foo', "has no attribute 'foo'"),
            ('super()', "super(): no arguments"),
            ('def f():\n    nonlocal x\n    x = 1\nf()', "nonlocal 'x'"),
            ('class A:\n    def hi(self):\n        return 1\nA().nope', "has no attribute 'nope'"),
            ('class A:\n    def hi(self):\n        return 1\nA(1).hi()', "takes no arguments"),
            ('class A:\n    def hi(self):\n        return 1\nA.hi()', "missing 1 required positional argument"),
            ('class A:\n    @property\n    def p(self):\n        return 1\nA().p = 2', "can't set attribute"),
            ('class A:\n    pass\ndel A().nope', "has no attribute"),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                self.assertEqual(code, 1, f"{src!r} 应该失败，实际输出：{out}{err}")
                self.assertIn(needle, err)


class TestPyminiExtras(unittest.TestCase):
    def test_metaclass_minimal(self):
        # pymini 的 metaclass 是简化版：不要求继承 type，构造时调用 __init__
        source = (
            "class Meta:\n"
            "    def __init__(cls, name, bases, ns):\n"
            "        cls.tag = name.lower()\n"
            "\n"
            "class Widget(metaclass=Meta):\n"
            "    pass\n"
            "print(Widget.tag)\n"
        )
        code, out, err = run_pymini(source)
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "widget\n")


if __name__ == "__main__":
    unittest.main()
