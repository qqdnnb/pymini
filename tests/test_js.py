"""前端（JS）模型测试：调用 node 跑 tests/js/*.mjs；没有 node 就跳过。"""

from __future__ import annotations

import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipIf(shutil.which("node") is None, "没有 node，跳过前端测试")
class TestFrontend(unittest.TestCase):
    def test_workspace_model(self):
        script = os.path.join(ROOT, "tests", "js", "test_workspace.mjs")
        proc = subprocess.run(["node", script, ROOT], cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("前端测试通过", proc.stdout)


if __name__ == "__main__":
    unittest.main()
