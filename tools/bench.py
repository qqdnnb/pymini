"""性能基准：同一段代码分别交给 pymini 和 python3，比较耗时与倍数。

用法：python3 tools/bench.py [--json]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PM = os.path.join(ROOT, "pm")

CASES = {
    "arith_loop": "total = 0\nfor i in range(1000000):\n    total += i * 2 - 1\nprint(total)\n",
    "func_calls": "def add(a, b):\n    return a + b\ntotal = 0\nfor i in range(250000):\n    total = add(total, 1)\nprint(total)\n",
    "fib": "def fib(n):\n    return n if n < 2 else fib(n - 1) + fib(n - 2)\nprint(fib(22))\n",
    "method": "class P:\n    def __init__(self):\n        self.x = 0\n    def bump(self):\n        self.x += 1\np = P()\nfor i in range(150000):\n    p.bump()\nprint(p.x)\n",
    "generator": "def gen(n):\n    for i in range(n):\n        yield i\nprint(sum(gen(250000)))\n",
    "listcomp": "print(sum([i * i for i in range(150000)]))\n",
    "dict": "d = {}\nfor i in range(150000):\n    d[i] = i * 2\nprint(len(d))\n",
    "compare": "count = 0\nfor i in range(500000):\n    if i % 2 == 0 and i < 250000:\n        count += 1\nprint(count)\n",
}


def run(command: list[str], source: str) -> float:
    started = time.perf_counter()
    subprocess.run(command + [source], capture_output=True, text=True, check=True)
    return time.perf_counter() - started


def main():
    rows = []
    for name, source in CASES.items():
        mine = min(run([sys.executable, PM, "-c"], source) for _ in range(2))
        theirs = min(run([sys.executable, "-c"], source) for _ in range(2))
        ratio = mine / theirs
        rows.append({"case": name, "pymini_s": round(mine, 3),
                     "cpython_s": round(theirs, 3), "ratio": round(ratio, 1)})
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    print(f"{'case':<12}{'pymini':>9}{'cpython':>9}{'ratio':>8}")
    for row in rows:
        print(f"{row['case']:<12}{row['pymini_s']:>9.3f}{row['cpython_s']:>9.3f}"
              f"{row['ratio']:>7.1f}x")


if __name__ == "__main__":
    main()
