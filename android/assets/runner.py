"""pymini 在 Pyodide 里的执行器：分步运行、诊断、补全、符号。

分步执行的好处：多语句脚本运行时界面不会一次卡死，而且「停止」能生效
（长循环这类单条语句仍然无法打断，和多数 WebView IDE 一样）。
"""

import io
import sys

if "/pymini_src" not in sys.path:
    sys.path.insert(0, "/pymini_src")
if "/workspace" not in sys.path:
    sys.path.insert(0, "/workspace")

from pymini import compiler, introspect, lexer, nodes, parser, values  # noqa: E402
from pymini.errors import PyError  # noqa: E402
from pymini.vm import VM  # noqa: E402

try:
    import js  # Pyodide 注入的 JS 桥

    def _should_stop():
        try:
            return bool(js.pymini_should_stop())
        except Exception:
            return False
except Exception:  # 在普通 CPython / Node 里跑时没有 js 模块
    js = None

    def _should_stop():
        return False


STATE = {
    "active": False,
    "vm": None,
    "codes": [],
    "index": 0,
    "out": None,
    "err": None,
    "code": 0,
}


def _public(result):
    out = STATE["out"]
    err = STATE["err"]
    return {
        "done": STATE["index"] >= len(STATE["codes"]) or not STATE["active"],
        "code": STATE["code"],
        "out": out.getvalue() if out is not None else "",
        "err": err.getvalue() if err is not None else "",
        "count": len(STATE["codes"]),
        "index": STATE["index"],
    }


def pymini_prepare(source, filename="<editor>"):
    """解析并编译成「每条顶层语句一段字节码」，返回总段数。"""
    _restore_streams()
    try:
        tokens = lexer.tokenize(source, filename)
        module = parser.parse(tokens, filename, source)
    except PyError as err:
        return {"error": {"message": "%s: %s" % (err.kind, err.msg),
                          "line": err.line or 1, "col": err.col or 1}}

    machine = VM()
    machine.poll = _should_stop if js is not None else None
    out = io.StringIO()
    err = io.StringIO()
    machine.stdout = out
    machine.stderr = err
    codes = []
    try:
        for stmt in module.body:
            codes.append(compiler.Compiler(filename).compile_module(
                nodes.Module([stmt], filename)))
    except PyError as err:
        return {"error": {"message": "%s: %s" % (err.kind, err.msg),
                          "line": err.line or 1, "col": err.col or 1}}
    STATE.update(active=True, vm=machine, codes=codes, index=0,
                 out=out, err=err, code=0)
    _swap_streams(out, err)
    return {"count": len(codes), "error": None}


def pymini_step():
    """执行下一条顶层语句；返回累计输出与是否结束。"""
    if not STATE["active"]:
        return {"done": True, "code": 0, "out": "", "err": "", "count": 0, "index": 0}
    if STATE["index"] >= len(STATE["codes"]):
        return _public({})
    machine = STATE["vm"]
    code = STATE["codes"][STATE["index"]]
    try:
        machine.run(code, "")
    except PyError as error:
        STATE["err"].write(error.render() + "\n")
        STATE["code"] = 1
        STATE["index"] = len(STATE["codes"])
        return _public({})
    except KeyboardInterrupt:
        STATE["err"].write("KeyboardInterrupt: 已停止\n")
        STATE["code"] = 130
        STATE["index"] = len(STATE["codes"])
        return _public({})
    except Exception as error:  # 解释器自身出问题也要能看见
        STATE["err"].write("%s: %s\n" % (type(error).__name__, error))
        STATE["code"] = 1
        STATE["index"] = len(STATE["codes"])
        return _public({})
    STATE["index"] += 1
    return _public({})


def pymini_finish():
    result = _public({})
    result["done"] = True
    STATE["active"] = False
    _restore_streams()
    return result


def pymini_run(source, filename="<editor>"):
    """一次性跑完（测试与非分步场景用）。"""
    prepared = pymini_prepare(source, filename)
    if prepared.get("error"):
        return {"done": True, "code": 1, "out": "",
                "err": "%s\n" % prepared["error"]["message"], "count": 0, "index": 0}
    while True:
        chunk = pymini_step()
        if chunk["done"]:
            break
    return pymini_finish()


def pymini_lint(source):
    return introspect.lint(source)


def pymini_complete(source, offset):
    return introspect.complete(source, offset)


def pymini_symbols(source):
    return introspect.symbols(source)


def pymini_signature(source, name):
    return introspect.signature_for(source, name)


def pymini_definition(source, name):
    return introspect.find_definition(source, name)


def pymini_format(source):
    return introspect.format_source(source)


# ---------------------------------------------------------------- 交互式 REPL
_REPL = {"vm": None, "out": None, "err": None}


def pymini_repl_reset():
    machine = VM()
    out = io.StringIO()
    err = io.StringIO()
    machine.stdout = out
    machine.stderr = err
    _REPL.update(vm=machine, out=out, err=err)
    return {"ok": True}


def pymini_repl_run(source):
    if _REPL["vm"] is None:
        pymini_repl_reset()
    machine = _REPL["vm"]
    out = _REPL["out"]
    err = _REPL["err"]
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    code = 0
    value_repr = None
    try:
        tokens = lexer.tokenize(source, "<repl>")
        module = parser.parse(tokens, "<repl>", source)
        compiled = compiler.Compiler("<repl>", "<module>",
                                     return_last_expr=True).compile_module(module)
        result = machine.run(compiled, source)
        if result is not None:
            value_repr = values.repr_value(machine, result)
            machine.globals["_"] = result
    except PyError as error:
        err.write(error.render() + "\n")
        code = 1
    except KeyboardInterrupt:
        err.write("KeyboardInterrupt\n")
        code = 130
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    text_out = out.getvalue()
    text_err = err.getvalue()
    out.seek(0)
    out.truncate(0)
    err.seek(0)
    err.truncate(0)
    return {"code": code, "out": text_out, "err": text_err, "value": value_repr}


# ---------------------------------------------------------------- 项目打包
def pymini_zip_export(files_json):
    import base64
    import json
    import zipfile

    files = json.loads(files_json)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, text in files.items():
            archive.writestr(path, text)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def pymini_zip_import(data_base64):
    import base64
    import json
    import zipfile

    raw = base64.b64decode(data_base64)
    result = {}
    allowed = (".py", ".txt", ".md", ".json", ".cfg", ".ini")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.lstrip("./")
            if not name or name.startswith("/") or ".." in name.split("/"):
                continue
            if not name.endswith(allowed):
                continue
            try:
                result[name] = archive.read(info).decode("utf-8-sig")
            except UnicodeDecodeError:
                result[name] = archive.read(info).decode("utf-8", "replace")
    return json.dumps(result, ensure_ascii=False)


def pymini_version():
    return getattr(sys, "version", "?")


# ---------------------------------------------------------------- 流重定向
_SAVED = {"out": None, "err": None}


def _swap_streams(out, err):
    if _SAVED["out"] is None:
        _SAVED["out"] = sys.stdout
        _SAVED["err"] = sys.stderr
    sys.stdout = out
    sys.stderr = err


def _restore_streams():
    if _SAVED["out"] is not None:
        sys.stdout = _SAVED["out"]
        sys.stderr = _SAVED["err"]
        _SAVED["out"] = None
        _SAVED["err"] = None
