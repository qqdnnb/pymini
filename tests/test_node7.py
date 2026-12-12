"""节点 7 的回归测试：import、标准库子集、open() 文件读写、命令行参数。"""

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

PM = os.path.join(ROOT, "pm")


def run_pymini(source):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.run_source(source)
    return code, out.getvalue(), err.getvalue()


def run_cpython(source):
    proc = subprocess.run([sys.executable, "-c", source], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


SNIPPETS = [
    'import math\nprint(math.sqrt(9), math.floor(2.9), math.ceil(2.1), math.gcd(8, 12))',
    'import math as m\nprint(m.pi > 3, m.factorial(5))',
    'from math import sqrt, factorial\nprint(sqrt(4), factorial(4))',
    'from math import *\nprint(floor(1.5), abs(-2))',
    'import json\nprint(json.dumps({"a": 1, "b": [1, 2]}))',
    'import json\nprint(json.loads(\'{"a": 1, "b": [true, null]}\'))',
    'import json\nprint(json.dumps([1, "x", 2.5], sort_keys=True))',
    'import re\nprint(re.findall(r"\\d+", "a1b22c333"))',
    'import re\nprint(re.sub(r"\\d", "x", "a1b2"))',
    'import re\nprint(re.search(r"(\\w+)@(\\w+)", "me@here").group(1))',
    'from string import digits, ascii_lowercase, punctuation\nprint(digits, ascii_lowercase, punctuation)',
    'import itertools\nprint(list(itertools.chain([1, 2], "ab")))',
    'import itertools\nprint(list(itertools.islice(itertools.count(0, 2), 4)))',
    'import itertools\nprint(list(itertools.takewhile(lambda x: x < 3, [1, 2, 3, 1])))',
    'import itertools\nprint(list(itertools.product([1, 2], "ab")))',
    'import functools\nprint(functools.reduce(lambda a, b: a * b, [1, 2, 3, 4]))',
    'import functools\nadd = functools.partial(lambda a, b: a + b, 10)\nprint(add(5))',
    'import collections\nc = collections.Counter("aab")\nprint(c["a"], sorted(c.items()))',
    'import collections\nprint(list(collections.deque([1, 2])))',
    'import os\nprint(os.path.join("a", "b"), os.path.splitext("x.txt"))',
    'import os.path\nprint(os.path.basename("/a/b.txt"), os.path.dirname("/a/b.txt"))',
    'import os\nprint(os.path.isfile(__file__) if False else os.sep)',
    'import sys\nprint(isinstance(sys.argv, list), isinstance(sys.modules, dict))',
    'import sys\nprint(sys.version_info if False else sys.maxsize)',
    'import math, json\nprint(math.floor(3.9), json.dumps(None))',
    # 更多标准库（宿主适配）
    'import datetime\nd = datetime.date(2024, 1, 1)\nprint(d, d.isoformat(), d.weekday())',
    'import pathlib\np = pathlib.Path("examples")\nprint(p.name, p.exists(), p.is_dir(), sorted(x.name for x in p.iterdir())[:2])',
    'import csv, io\nrows = list(csv.reader(io.StringIO("a,b\\n1,2\\n")))\nprint(rows)',
    'import argparse\nparser = argparse.ArgumentParser()\nparser.add_argument("--name", default="x")\nprint(parser.parse_args([]).name)',
    'import statistics\nprint(statistics.mean([1, 2, 3]), statistics.median([3, 1, 2]))',
    'import fractions\nprint(fractions.Fraction(1, 3), fractions.Fraction(2, 4))',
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


class TestFileIO(unittest.TestCase):
    def test_write_then_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.txt")
            src = (
                f"with open({path!r}, 'w') as f:\n"
                f"    f.write('第一行\\n')\n"
                f"    f.write('second\\n')\n"
                f"with open({path!r}) as f:\n"
                f"    text = f.read()\n"
                f"print(repr(text))\n"
                f"with open({path!r}) as f:\n"
                f"    print(len(f.readlines()))\n"
                f"with open({path!r}) as f:\n"
                f"    for line in f:\n"
                f"        print(line.strip())\n"
            )
            code, out, err = run_pymini(src)
            self.assertEqual(code, 0, err)
            self.assertEqual(out, "'第一行\\nsecond\\n'\n2\n第一行\nsecond\n")

    def test_append_and_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "log.txt")
            src = (
                f"with open({path!r}, 'a') as f:\n"
                f"    f.write('a')\n"
                f"with open({path!r}, 'a') as f:\n"
                f"    f.write('b')\n"
                f"with open({path!r}) as f:\n"
                f"    print(f.read())\n"
            )
            code, out, err = run_pymini(src)
            self.assertEqual(code, 0, err)
            self.assertEqual(out, "ab\n")

            missing = path + ".nope"
            code, out, err = run_pymini(f"open({missing!r})")
            self.assertEqual(code, 1)
            self.assertIn("No such file", err)

    def test_script_imports_local_module(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "helper.py"), "w", encoding="utf-8") as fh:
                fh.write("answer = 42\n\ndef double(x):\n    return x * 2\n")
            script = os.path.join(folder, "main.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write(
                    "import sys\n"
                    "from helper import answer, double\n"
                    "print(double(answer), sys.argv[1:])\n"
                )
            proc = subprocess.run([sys.executable, PM, script, "x", "y"],
                                  capture_output=True, text=True, cwd=folder)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, "84 ['x', 'y']\n")

    def test_package_relative_imports(self):
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "shop", "utils"))
            files = {
                "shop/__init__.py": "from .pricing import price\nVERSION = '1.0'\n",
                "shop/pricing.py": "def price(x):\n    return x * 2\n",
                "shop/utils/__init__.py": "from .helpers import shout\nNAME = 'utils'\n",
                "shop/utils/helpers.py": "def shout(text):\n    return text.upper() + '!'\n",
                "main.py": "from shop import price\nfrom shop.utils import NAME\n"
                           "print(price(21), NAME)\n",
            }
            for path, text in files.items():
                full = os.path.join(folder, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as handle:
                    handle.write(text)
            mine = subprocess.run([sys.executable, PM, "main.py"], cwd=folder,
                                  capture_output=True, text=True)
            theirs = subprocess.run([sys.executable, "main.py"], cwd=folder,
                                    capture_output=True, text=True)
            self.assertEqual(mine.returncode, theirs.returncode, mine.stderr)
            self.assertEqual(mine.stdout, theirs.stdout)

    def test_run_module_with_dash_m(self):
        proc = subprocess.run([sys.executable, PM, "-m", "itertools"],
                              capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)


class TestImportErrors(unittest.TestCase):
    def test_errors(self):
        cases = [
            ('import nope_module', "No module named 'nope_module'"),
            ('from math import nope', "cannot import name 'nope'"),
            ('from . import x', "relative import"),
        ]
        for src, needle in cases:
            with self.subTest(src=src):
                code, out, err = run_pymini(src)
                self.assertEqual(code, 1, f"{src!r} 应该失败：{out}{err}")
                self.assertIn(needle, err)


if __name__ == "__main__":
    unittest.main()
