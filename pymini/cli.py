"""命令行入口：./pm -c "print(1)" / ./pm demo.py [参数...]"""

from __future__ import annotations

import os
import sys

from . import __version__
from . import compiler, lexer, parser
from . import vm as vm_module
from .errors import PyError
from .vm import VM

USAGE = """用法: ./pm [选项] [文件.py 参数...]

选项:
  -c CODE        直接执行一段代码
  -m 模块        像脚本一样运行一个模块
  test           跑一遍自检（单元测试 + 与 python3 的对照测试）
  -V, --version  显示版本
  -h, --help     显示这段帮助

例:
  ./pm -c "print(1+2*3)"
  ./pm demo.py
  ./pm -m itertools
  ./pm test
  ./pm --highlight 文件.py    把源码着色后打印（加 --color 强制彩色）
  ./pm lsp                    启动 LSP 服务（给编辑器用，stdin/stdout 通信）
  ./pm --dis 文件.py          反汇编：看看编译出来的字节码
"""


def run_source(source, filename="<string>", interpreter=None):
    """执行源码；成功返回 0，出错打印到 stderr 并返回 1。"""
    interpreter = interpreter or VM()
    try:
        tokens = lexer.tokenize(source, filename)
        module = parser.parse(tokens, filename, source)
        code = compiler.Compiler(filename).compile_module(module)
        interpreter.run(code, source=source)
        return 0
    except PyError as err:
        if err.kind == "SystemExit":
            try:
                return int(err.msg)
            except (TypeError, ValueError):
                return 0
        sys.stderr.write(err.render() + "\n")
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("KeyboardInterrupt\n")
        return 130


def _disassemble(path):
    from .code import Code

    try:
        source = sys.stdin.read() if path == "-" else _read_file(path)
    except OSError as exc:
        sys.stderr.write(f"./pm: 打不开文件 {path}: {exc.strerror}\n")
        return 2
    try:
        tokens = lexer.tokenize(source, path)
        module = parser.parse(tokens, path, source)
        code = compiler.Compiler(path).compile_module(module)
    except PyError as err:
        sys.stderr.write(err.render() + "\n")
        return 1

    def dump(item, indent=0):
        prefix = "    " * indent
        print(prefix + f"== {item.name} ({item.filename}) ==")
        for line in item.dis().splitlines():
            print(prefix + line)
        for const in item.consts:
            if isinstance(const, tuple):
                for part in const:
                    if isinstance(part, Code):
                        print()
                        dump(part, indent + 1)

    dump(code)
    return 0


def _run_self_tests():
    import unittest

    tests_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
    if not os.path.isdir(tests_dir):
        sys.stderr.write("./pm: 找不到 tests 目录\n")
        return 2
    suite = unittest.TestLoader().discover(tests_dir)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def _read_file(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return raw.decode("utf-8-sig")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        from .repl import Repl

        return Repl().run()

    first = argv[0]
    if first in ("-h", "--help"):
        sys.stdout.write(USAGE)
        return 0
    if first in ("-V", "--version"):
        sys.stdout.write(f"pymini {__version__}\n")
        return 0
    if first == "-c":
        if len(argv) < 2:
            sys.stderr.write("./pm: -c 需要一段代码\n")
            return 2
        interpreter = VM()
        interpreter.argv = ["-c"] + argv[2:]
        return run_source(argv[1], "<string>", interpreter)

    if first == "--dis":
        return _disassemble(argv[1] if len(argv) > 1 else "-")

    if first == "lsp":
        from .lsp import main as lsp_main

        return lsp_main()

    if first == "--highlight":
        from .highlight import highlight

        path = argv[1] if len(argv) > 1 else "-"
        try:
            text = sys.stdin.read() if path == "-" else _read_file(path)
        except OSError as exc:
            sys.stderr.write(f"./pm: 打不开文件 {path}: {exc.strerror}\n")
            return 2
        if "--color" in argv:
            force = True
        elif "--no-color" in argv:
            force = False
        else:
            force = None
        sys.stdout.write(highlight(text, color=force))
        return 0

    if first == "test":
        return _run_self_tests()

    if first == "-m":
        if len(argv) < 2:
            sys.stderr.write("./pm: -m 需要一个模块名\n")
            return 2
        name = argv[1]
        interpreter = VM()
        interpreter.argv = [name] + argv[2:]
        try:
            interpreter.imports.run_as_main(name)
        except PyError as err:
            sys.stderr.write(err.render() + "\n")
            return 1
        except KeyboardInterrupt:
            sys.stderr.write("KeyboardInterrupt\n")
            return 130
        return 0
    if first.startswith("-") and first != "-":
        sys.stderr.write(f"./pm: 未知选项 {first}\n\n{USAGE}")
        return 2

    try:
        source = _read_file(first)
    except OSError as exc:
        sys.stderr.write(f"./pm: 打不开文件 {first}: {exc.strerror}\n")
        return 2

    interpreter = VM()
    interpreter.globals["__name__"] = "__main__"
    interpreter.globals["__file__"] = first
    interpreter.argv = [first] + argv[1:]
    interpreter.imports.path[0] = os.path.dirname(os.path.abspath(first))
    return run_source(source, first, interpreter)
