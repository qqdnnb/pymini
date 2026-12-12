"""汇总对照测试：把前面各节点的片段 + 额外补充片段全部和 CPython 比一遍。"""

from __future__ import annotations

import contextlib
import importlib
import io
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
for path in (ROOT, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from pymini import cli  # noqa: E402

EXTRA = [
    # 表达式与优先级
    'print(1 + 2 * 3 ** 2 // 2 % 5)',
    'print((1 + 2) * (3 - 1) ** 2)',
    'print(not True or 0 and 1)',
    'print(1 < 2 < 3 < 4, 4 > 3 >= 3 > 1)',
    'print(-1 ** 2, (-1) ** 2, 2 ** -1)',
    'print(1 if 0 else 2 if 1 else 3)',
    'print("a" if [] else "b")',
    # 变量与作用域
    'x = 1\ndef f():\n    global x\n    x = 2\nf()\nprint(x)',
    'def outer():\n    n = 1\n    def inner():\n        nonlocal n\n        n += 1\n        return n\n    return [inner(), inner()]\nprint(outer())',
    'a = b = 3\nprint(a, b)',
    'x = [1, 2]\ny = x\ny.append(3)\nprint(x is y, x)',
    # 容器细节
    'print([1, 2] * 2, [0] * 3)',
    'print((1, 2) * 2, (1, 2)[::-1])',
    'print(sorted({1, 2, 3}.union({4})))',
    'print(list({"a": 1}.items()), list({"a": 1}.values()))',
    'd = {}\nd[1] = "a"\nd[1] = "b"\nprint(d, len(d))',
    'print([x for x in range(3) if x], [x for x in range(3) if not x])',
    'xs = [1, 2, 3, 4, 5]\nprint(xs[1:4], xs[:2], xs[2:], xs[::2], xs[::-2])',
    'print(len({"a": 1, "b": 2}), len([1, [2, 3]]))',
    # 函数细节
    'def f(a, b=2, *args, **kw):\n    return (a, b, args, kw)\nprint(f(1))\nprint(f(1, 3))\nprint(f(1, 3, 4, k=5))',
    'def f():\n    return\nprint(f())',
    'def f(x):\n    return lambda y: x + y\nprint(f(10)(5))',
    'print((lambda *a, **k: (a, k))(1, 2, x=3))',
    'def f(*args):\n    return list(args)\nprint(f(*[1, 2], *[3]))',
    # 类
    'class A:\n    pass\na = A()\na.x = 1\nprint(a.x)\nprint(type(a) is A)',
    'class A:\n    count = 0\n    def __init__(self):\n        A.count += 1\na = A()\nb = A()\nprint(A.count)',
    'class A:\n    def __repr__(self):\n        return "A"\nprint(str([A(), A()]))',
    'class P:\n    def __init__(self, v):\n        self.v = v\n    def __eq__(self, o):\n        return self.v == o.v\n    def __hash__(self):\n        return self.v\nprint(P(1) == P(1), len({P(1)}))',
    'class B:\n    def f(self):\n        return "B"\nclass C(B):\n    def f(self):\n        return "C" + super().f()\nprint(C().f())',
    'class A:\n    @property\n    def v(self):\n        return 42\nprint(A().v)',
    # 异常
    'try:\n    raise ValueError("x")\nexcept ValueError:\n    print("caught")\nfinally:\n    print("fin")',
    'def f():\n    try:\n        raise KeyError("k")\n    except KeyError:\n        return "inner"\n    finally:\n        print("cleanup")\nprint(f())',
    'try:\n    [][0]\nexcept IndexError as e:\n    print(e)\nelse:\n    print("no")',
    # 生成器与推导式
    'def g():\n    for i in range(3):\n        yield i\nprint(list(g()), list(g()))',
    'g = (i * i for i in range(4))\nprint(list(g), sum(i for i in range(3)))',
    'print({k: v for k, v in zip("ab", [1, 2])})',
    # f-string
    'x = 3.14159\nprint(f"{x:.2f}", f"{x:>8.2f}", f"{x!r}")',
    'print(f"{[1, 2]}" , f"{{}}")',
    # 字符串方法
    'print("a,b,c".split(","), "x".join(["1", "2"]))',
    'print("Hello".lower(), "Hello".upper(), "  x  ".strip())',
    'print("abc".startswith("a"), "abc".endswith("c"), "abc".find("b"))',
    # 内建函数
    'print(list(range(3)), list(enumerate("ab")), list(zip([1], [2])))',
    'print(abs(-3), round(2.567, 2), pow(2, 8), divmod(9, 4))',
    'print(min([3, 1]), max([3, 1]), sum([1, 2, 3]), sorted([2, 1]))',
    'print(isinstance(1, int), isinstance("x", str), isinstance([], list))',
    'print(int("12") + 1, float("1.5") * 2, str(12) + "x", bool(""))',
    'print(chr(97), ord("a"), hex(255), oct(8), bin(5))',
    'print(list(reversed([1, 2, 3])), list(reversed("ab")))',
    # 导入
    'import math\nprint(round(math.sqrt(16)), math.floor(2.9))',
    'from math import ceil, floor\nprint(ceil(1.2), floor(1.8))',
    'import json\nprint(json.dumps([1, {"a": True}], sort_keys=True))',
]


def collect_snippets():
    snippets = []
    for index in range(1, 8):
        try:
            module = importlib.import_module(f"test_node{index}")
        except ImportError:
            continue
        snippets.extend(getattr(module, "SNIPPETS", []))
    snippets.extend(EXTRA)
    return snippets


def run_pymini(source):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run_source(source)
    return code, out.getvalue(), err.getvalue()


class TestConformance(unittest.TestCase):
    def test_all_snippets_match_cpython(self):
        snippets = collect_snippets()
        self.assertGreaterEqual(len(snippets), 200, "对照片段应该够多")
        for source in snippets:
            with self.subTest(src=source[:60]):
                code, out, err = run_pymini(source)
                proc = subprocess.run([sys.executable, "-c", source],
                                      capture_output=True, text=True)
                self.assertEqual(code, proc.returncode, f"{source!r}\n{err}")
                self.assertEqual(out, proc.stdout, source)
                self.assertEqual(err.strip(), proc.stderr.strip(), source)


if __name__ == "__main__":
    unittest.main()
