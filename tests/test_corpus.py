"""真实小程序语料：每个 corpus 程序都要和 python3 输出逐字一致。"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PM = os.path.join(ROOT, "pm")
CORPUS = os.path.join(ROOT, "tests", "corpus")


class TestCorpus(unittest.TestCase):
    def test_corpus_matches_cpython(self):
        names = sorted(name for name in os.listdir(CORPUS) if name.endswith(".py"))
        self.assertGreaterEqual(len(names), 10, "语料太少了")
        for name in names:
            path = os.path.join(CORPUS, name)
            with self.subTest(program=name):
                mine = subprocess.run([sys.executable, PM, path], cwd=ROOT,
                                      capture_output=True, text=True)
                theirs = subprocess.run([sys.executable, path], cwd=ROOT,
                                        capture_output=True, text=True)
                self.assertEqual(mine.returncode, theirs.returncode, mine.stderr)
                self.assertEqual(mine.stdout, theirs.stdout, name)
                self.assertEqual(mine.stderr.strip(), theirs.stderr.strip(), name)


if __name__ == "__main__":
    unittest.main()
