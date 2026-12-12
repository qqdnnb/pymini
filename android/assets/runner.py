"""在 Pyodide 里执行一段 pymini 代码，并把 stdout/stderr 收回来。"""

import sys

if "/pymini_src" not in sys.path:
    sys.path.insert(0, "/pymini_src")

import io

from pymini import cli
from pymini.vm import VM


def pymini_run(source, filename="<编辑器>"):
    machine = VM()
    out = io.StringIO()
    err = io.StringIO()
    machine.stdout = out
    machine.stderr = err
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.run_source(source, filename, machine)
    except BaseException as exc:  # 解释器自身出问题也要能把信息显示出来
        err.write("%s: %s\n" % (type(exc).__name__, exc))
        code = 1
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return {"code": code, "out": out.getvalue(), "err": err.getvalue()}
