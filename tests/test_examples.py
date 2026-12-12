"""端到端：examples/ 下每个示例脚本的输出都要和 python3 完全一致。"""

from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PM = os.path.join(ROOT, "pm")
EXAMPLES = os.path.join(ROOT, "examples")


def example_files():
    return sorted(
        os.path.join(EXAMPLES, name)
        for name in os.listdir(EXAMPLES)
        if name.endswith(".py")
    )


class TestExamples(unittest.TestCase):
    def test_every_example_matches_cpython(self):
        files = example_files()
        self.assertGreaterEqual(len(files), 20, "示例脚本至少要 20 个")
        for path in files:
            with self.subTest(example=os.path.basename(path)):
                mine = subprocess.run(
                    [sys.executable, PM, path],
                    cwd=ROOT, capture_output=True, text=True,
                )
                theirs = subprocess.run(
                    [sys.executable, path],
                    cwd=ROOT, capture_output=True, text=True,
                )
                self.assertEqual(mine.returncode, theirs.returncode, mine.stderr)
                self.assertEqual(mine.stdout, theirs.stdout)
                self.assertEqual(mine.stderr.strip(), theirs.stderr.strip())


if __name__ == "__main__":
    unittest.main()
