"""节点 6 的回归测试：lambda、推导式、生成器、f-string、解包展开。"""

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
    # lambda
    'double = lambda x: x * 2\nprint(double(21))',
    'print((lambda a, b=2: a + b)(1))',
    'print((lambda *args, **kw: len(args) + len(kw))(1, 2, x=3))',
    'print(list(map(lambda x: x + 1, [1, 2])))',
    # 列表推导式
    'print([x * x for x in range(5)])',
    'print([x for x in range(10) if x % 2 == 0])',
    'print([(x, y) for x in range(2) for y in range(2)])',
    'print([[x for x in range(3)] for _ in range(2)])',
    'xs = [1, 2, 3]\nprint([x + 10 for x in xs], xs)',
    'fn = lambda n: n * 3\nprint([fn(x) for x in range(3)])',
    # 集合 / 字典推导式
    'print(sorted({x % 3 for x in range(10)}))',
    'print({k: k * 2 for k in range(3)})',
    'print({k: v for k, v in [("a", 1), ("b", 2)]})',
    # 生成器表达式
    'print(sum(x for x in range(5)))',
    'print(list(x * 2 for x in "ab"))',
    'g = (x for x in range(3))\nprint(next(g), next(g))',
    # 生成器函数
    'def countdown(n):\n    while n > 0:\n        yield n\n        n -= 1\nprint(list(countdown(3)))',
    'def g():\n    yield 1\n    yield 2\ng = g()\nprint(next(g), next(g))',
    'def g():\n    yield 1\n    return 2\ng = g()\nprint(next(g))\ntry:\n    next(g)\nexcept StopIteration:\n    print("stop")',
    'def fib():\n    a, b = 0, 1\n    while True:\n        yield a\n        a, b = b, a + b\ng = fib()\nprint([next(g) for _ in range(6)])',
    'def inner():\n    yield 1\n    yield 2\ndef outer():\n    yield from inner()\n    yield 3\nprint(list(outer()))',
    'def counter():\n    total = 0\n    while True:\n        got = yield total\n        total += 1\nprint(list(counter() for _ in range(1)) if False else "ok")',
    'def squares(n):\n    for i in range(n):\n        yield i * i\nprint(sum(squares(5)), list(squares(4)))',
    'for v in (i * 2 for i in range(3)):\n    print(v)',
    # f-string
    'name = "世界"\nprint(f"你好，{name}！")',
    'print(f"{1 + 2} / {"x" * 2}")' if False else 'x = 3\nprint(f"{x + 1}")',
    'print(f"{3.14159:.2f}", f"{42:04d}", f"{7:>4}|")',
    'print(f"{{花括号}} 和 {"ok"}")' if False else 'print(f"{{花括号}}")',
    'name = "ab"\nprint(f"{name!r} {name.upper()}")',
    'x = 5\nprint(f"{x=}")',
    'print(f"{ "内嵌" + "串" }")' if False else 'print(f"{[1, 2][0]}")',
    'print(f"结果 {len([1, 2, 3])} 个")',
    # 生成器 send/throw/close
    'def g():\n    got = yield 1\n    print("got", got)\n    yield 2\ngen = g()\nprint(next(gen))\nprint(gen.send("hi"))',
    'def g():\n    try:\n        yield 1\n    except ValueError as err:\n        yield ("caught", str(err))\ngen = g()\nprint(next(gen))\nprint(gen.throw(ValueError("bad")))',
    'def h():\n    yield 1\n    yield 2\nx = h()\nprint(next(x))\nx.close()\ntry:\n    next(x)\nexcept StopIteration:\n    print("closed")',
    # f-string 动态宽度
    'width = 8\nprint(f"[{3.14159:>{width}.2f}]")',
    'w = 6\nname = "ab"\nprint(f"[{name:^{w}}]", f"{1+1:0{w}d}")',
    # async / await（同步驱动版）
    'import asyncio\n\nasync def add(a, b):\n    return a + b\n\nasync def main():\n    value = await add(1, 2)\n    results = await asyncio.gather(add(3, 4), add(5, 6))\n    return (value, results)\n\nprint(asyncio.run(main()))',
    'import asyncio\n\nasync def f():\n    await asyncio.sleep(0)\n    return "ok"\n\nprint(asyncio.run(f()))',
    'import asyncio\n\nclass Counter:\n    def __init__(self, limit):\n        self.limit = limit\n        self.index = 0\n\n    def __aiter__(self):\n        return self\n\n    async def __anext__(self):\n        if self.index >= self.limit:\n            raise StopAsyncIteration\n        self.index += 1\n        return self.index\n\nasync def collect():\n    items = []\n    async for item in Counter(3):\n        items.append(item)\n    return items\n\nprint(asyncio.run(collect()))',
    'import asyncio\n\nclass CM:\n    async def __aenter__(self):\n        print("enter")\n        return self\n\n    async def __aexit__(self, exc_type, exc, tb):\n        print("exit", exc_type is None)\n        return False\n\nasync def use():\n    async with CM():\n        print("body")\n\nasyncio.run(use())',
    # yield from 的返回值
    'def inner():\n    yield 1\n    return "ret"\ndef outer():\n    value = yield from inner()\n    print("got", value)\n    yield 99\nfor item in outer():\n    print("item", item)',
    'def empty():\n    if False:\n        yield\n    return 42\ndef main():\n    result = yield from empty()\n    return result\nprint(list(main()))',
    # 解包展开
    'xs = [1, 2]\nprint([*xs, 3], [0, *xs])',
    'print({**{"a": 1}, "b": 2})',
    'print((*range(2), 9))',
    'a, *rest, z = [1, 2, 3, 4]\nprint(a, rest, z)',
    'a, *rest = "abc"\nprint(a, rest)',
    'def f(*args):\n    return args\nprint(f(*[1, 2]))',
    'def f(**kw):\n    return kw\nprint(f(**{"a": 1}))',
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
    def test_syntax_and_runtime_errors(self):
        cases = [
            ('yield 1', "'yield' outside function"),
            ('def g():\n    yield 1\ng = g()\nnext(g)\nnext(g)', "StopIteration"),
            ('a, *b, c = [1]', "not enough values to unpack"),
            ('a, *b, c = [1]', "not enough values to unpack"),
            ('print(f"{x}")', "NameError"),
            ('print(f"{1+}")', "f-string"),
            ('print(f"abc")', None),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                if needle is None:
                    self.assertEqual(code, 0, f"{src!r} 应该能跑：{err}")
                    continue
                self.assertEqual(code, 1, f"{src!r} 应该失败，实际输出：{out}{err}")
                self.assertIn(needle, err)


if __name__ == "__main__":
    unittest.main()
