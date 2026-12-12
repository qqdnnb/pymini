#!/usr/bin/env python3
"""pymini 启动脚本（免安装）：./pm -c "print(1)" """

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pymini.cli import main

if __name__ == "__main__":
    sys.exit(main())
