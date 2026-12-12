"""节点 3 的回归测试：列表、字典、元组、集合、下标切片、解包、del、常用内建。"""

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
    # 列表
    'xs = [1, 2, 3]\nprint(xs, len(xs))',
    'xs = [1]\nxs[0] = 9\nxs[1:1] = [2, 3]\nprint(xs)',
    'print([1, 2, 3][0], [1, 2, 3][-1], [1, 2, 3][-3])',
    'print([1, 2, 3, 4][1:], [1, 2, 3, 4][:2], [1, 2, 3, 4][1:3])',
    'print([1, 2, 3, 4][::2], [1, 2, 3, 4][::-1], [1, 2, 3, 4][3:1:-1])',
    'xs = [1, 2, 3]\ndel xs[1]\nprint(xs)',
    # 元组与解包
    't = (1, "two", 3.0)\nprint(t, t[1], len(t))',
    'a, b, c = (1, 2, 3)\nprint(a, b, c)',
    'a, b = 1, 2\na, b = b, a\nprint(a, b)',
    'x = ()\nprint(x, len(x))',
    'x = (1,)\nprint(x, len(x))',
    # 字典
    'd = {"a": 1, "b": 2}\nd["c"] = 3\nprint(d, len(d), d["a"])',
    'd = {"a": 1}\nprint("a" in d, "z" in d)',
    'd = {"a": 1, "b": 2}\ndel d["a"]\nprint(d)',
    'print({} == dict(), len({}))',
    # 集合
    's = {1, 2, 3}\nprint(len(s), 2 in s, 9 in s)',
    'print({1, 2} | {2, 3}, {1, 2} & {2, 3}, {1, 2} - {2}, {1, 2} ^ {2, 3})',
    'print(sorted({3, 1, 2}))',
    # 遍历
    'for x in [3, 1]:\n    print(x)',
    'for ch in "ab":\n    print(ch)',
    'for k in {"a": 1, "b": 2}:\n    print(k)',
    'for i, ch in enumerate("ab"):\n    print(i, ch)',
    'for a, b in zip([1, 2], "xy"):\n    print(a, b)',
    'for i, x in enumerate([10, 20], 1):\n    print(i, x)',
    # 内建
    'print(sum([1, 2, 3]), sum([1, 2], 10), min([3, 1]), max(3, 1, 2))',
    'print(list(range(3)), tuple([1, 2]), set([1, 1, 2]), sorted([2, 1]))',
    'print(chr(65), ord("A"), hex(255), oct(8), bin(5), divmod(7, 2), pow(2, 10))',
    'print(any([0, 1]), all([1, 2]), any([]), all([]))',
    'print(list(reversed([1, 2, 3])), list(enumerate([])))',
    'print(int("42"), int(3.9), float("1.5"), str(12), bool(0), bool([]), abs(-3))',
    # 回调用户函数
    'def neg(x):\n    return -x\nprint(sorted([1, 3, 2], key=neg))',
    'def dbl(x):\n    return x * 2\nprint(list(map(dbl, [1, 2, 3])))',
    'def odd(x):\n    return x % 2\nprint(list(filter(odd, [1, 2, 3, 4])))',
    'def neg(x):\n    return -x\nprint(min([4, 2, 9], key=neg), max([4, 2, 9], key=neg))',
    'print(sorted(["bb", "a", "ccc"], reverse=True))',
    # 字符串下标与切片
    'print("abcdef"[1], "abcdef"[1:3], "abcdef"[::-1], "abc"[3:])',
    # bytes / bytearray
    'print(b"hi", len(b"hi"), b"hi"[0], b"hi"[::-1])',
    'print(b"a" + b"b", b"x" * 3, bytes([65, 66]), bytearray(b"ab"))',
    'print(b"a,b".split(b","), "hi".encode("utf-8"), b"hi".decode("utf-8"))',
    # 迭代器内建
    'it = iter([1, 2])\nprint(next(it), next(it))',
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
            ('print([1][5])', "list index out of range"),
            ('print({"a": 1}["b"])', "KeyError"),
            ('a, b = (1, 2, 3)', "too many values to unpack"),
            ('a, b = (1,)', "not enough values to unpack"),
            ('a, b = 1', "cannot unpack non-iterable"),
            ('print(1[0])', "not subscriptable"),
            ('t = (1, 2)\nt[0] = 9', "does not support item assignment"),
            ('print([1, 2] + 3)', "unsupported operand type"),
            ('del nope', "NameError"),
            ('print("abc"[9])', "string index out of range"),
            ('d = {}\nd[[1]] = 1', "unhashable"),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                self.assertEqual(code, 1, f"{src!r} 应该失败，实际输出：{out}{err}")
                self.assertIn(needle, err)


if __name__ == "__main__":
    unittest.main()
