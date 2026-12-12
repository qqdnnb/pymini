"""交互式界面（REPL）。

像 Python 的 `>>>` 一样：敲一行执行一行；表达式会显示 repr；`_` 记住上次结果；
报错只打印、不退出；支持多行（终端里缩进块要再敲一个空行结束）；Ctrl-D 或 exit() 退出。
不是终端（管道输入）时不打印提示符，和 CPython 的行为一致。
"""

from __future__ import annotations

import sys

from . import __version__, compiler, lexer, parser, values
from .errors import PyError
from .vm import VM

# 这些报错说明"还没输完"，应该继续等待输入
INCOMPLETE_MARKERS = (
    "unexpected end of input",
    "expected an indented block",
    "unexpected end of file",
    "was never closed",
    "unterminated",
    "缺少 '}'",
)

COMPOUND_WORDS = {
    "if", "elif", "else", "for", "while", "def", "class", "try",
    "except", "finally", "with", "async",
}


def compile_repl(source, filename="<stdin>"):
    tokens = lexer.tokenize(source, filename)
    module = parser.parse(tokens, filename, source)
    return compiler.Compiler(filename, "<module>", return_last_expr=True).compile_module(module)


def _leading_word(source):
    stripped = source.lstrip()
    if not stripped:
        return ""
    word = stripped.split(None, 1)[0]
    for stop in ("(", ":", "="):
        word = word.split(stop)[0]
    return word


def _is_incomplete(err, source, interactive):
    if any(marker in err.msg for marker in INCOMPLETE_MARKERS):
        return True
    if _leading_word(source) in COMPOUND_WORDS and (
            "unexpected '" in err.msg or err.msg.startswith("expected")
            or "必须有 except" in err.msg):
        return True
    return False


def _needs_blank_line(source):
    """终端里复合语句要等一个空行才算输完（跟 CPython REPL 一样）。"""
    return _leading_word(source) in COMPOUND_WORDS and not source.endswith("\n\n")


class Repl:
    def __init__(self, interpreter=None, stdin=None, stdout=None, stderr=None,
                 interactive=None):
        self.vm = interpreter or VM()
        self.stdin = stdin or sys.stdin
        self.stdout = stdout or sys.stdout
        self.stderr = stderr or sys.stderr
        if interactive is None:
            interactive = bool(getattr(self.stdin, "isatty", lambda: False)())
        self.interactive = interactive
        self.vm.stdout = self.stdout
        self.vm.stderr = self.stderr
        self.vm.globals["_"] = None

    # ------------------------------------------------------------ 输出
    def write(self, text):
        self.stdout.write(text)

    def show_error(self, err):
        self.stderr.write(err.render() + "\n")

    # ------------------------------------------------------------ 单次执行
    def execute_once(self, source, allow_incomplete=False):
        """返回 "ok" / "incomplete" / ("exit", 退出码)。"""
        try:
            code = compile_repl(source)
        except PyError as err:
            if allow_incomplete and _is_incomplete(err, source, self.interactive):
                return "incomplete"
            self.show_error(err)
            return "ok"

        try:
            result = self.vm.run(code, source)
        except PyError as err:
            if err.kind == "SystemExit":
                return ("exit", _exit_code(err))
            self.show_error(err)
            return "ok"
        except KeyboardInterrupt:
            self.stderr.write("KeyboardInterrupt\n")
            return "ok"

        if result is not None:
            self.write(values.repr_value(self.vm, result) + "\n")
            self.vm.globals["_"] = result
        return "ok"

    # ------------------------------------------------------------ 主循环
    def run(self):
        if self.interactive:
            self.write(f"pymini {__version__}（Python 3 兼容）\n")
            self.write("输入代码回车执行，Ctrl-D 或 exit() 退出。\n")

        buffer = []
        while True:
            if self.interactive:
                self.write("... " if buffer else ">>> ")
            try:
                line = self.stdin.readline()
            except KeyboardInterrupt:
                if self.interactive:
                    self.write("\n")
                buffer = []
                continue

            if not line:  # Ctrl-D
                if buffer:
                    self.execute_once("".join(buffer))
                if self.interactive:
                    self.write("\n")
                return 0

            buffer.append(line)
            source = "".join(buffer)
            if not source.strip():
                buffer = []
                continue
            if self.interactive and _needs_blank_line(source):
                continue

            status = self.execute_once(source, allow_incomplete=True)
            if status == "incomplete":
                continue
            if isinstance(status, tuple) and status[0] == "exit":
                return status[1]
            buffer = []


def _exit_code(err):
    try:
        return int(err.msg)
    except (TypeError, ValueError):
        return 0


def main(interpreter=None):
    return Repl(interpreter).run()
