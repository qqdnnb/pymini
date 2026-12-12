"""pymini 的错误类型与报错渲染。

报错格式模仿 CPython：

  File "demo.py", line 2
    print(1 +

SyntaxError: invalid syntax

每个错误都带 文件名 / 行 / 列 / 出错行原文，用来画插入符。
"""

from __future__ import annotations


class PyError(Exception):
    """所有 pymini 错误的基类。"""

    kind = "Error"

    def __init__(self, msg, filename="<string>", line=None, col=None, text=None, kind=None):
        super().__init__(msg)
        self.msg = msg
        self.filename = filename
        self.line = line
        self.col = col
        self.text = text  # 出错那一行的源码（不带换行），用于画插入符
        self.tb = None  # [(filename, line, func_name, source_text), ...] 由 VM 填充
        if kind is not None:
            self.kind = kind

    # ------------------------------------------------------------------ 渲染
    def render(self) -> str:
        out = []
        if self.tb:
            out.append("Traceback (most recent call last):")
            for filename, line, func_name, text in reversed(self.tb):
                out.append(f'  File "{filename}", line {line}, in {func_name}')
                if text and text.strip():
                    out.append("    " + text.strip().replace("\t", "    "))
            out.append(f"{self.kind}: {self.msg}")
            return "\n".join(out)
        if self.line is not None:
            out.append(f'  File "{self.filename}", line {self.line}')
        else:
            out.append(f'  File "{self.filename}"')
        text = (self.text or "").rstrip("\n")
        if text.strip():
            out.append("    " + text.replace("\t", "    "))
            if self.col is not None and self.col >= 1:
                # 制表符按 4 空格展开，插入符才对得齐
                prefix = text[: self.col - 1].replace("\t", "    ")
                padding = " " * (4 + len(prefix))
                out.append(padding + "^")
        out.append("")
        out.append(f"{self.kind}: {self.msg}")
        return "\n".join(out)

    def __str__(self):
        return self.render()


class PyRaised(PyError):
    """用户代码 raise 出来的异常实例，在宿主层的载体。"""

    def __init__(self, instance):
        super().__init__("", kind=instance.cls.name)
        self.instance = instance
        self.tb = instance.dict.get("__tb__") or []

    def render(self) -> str:
        from . import values

        out = []
        if self.tb:
            out.append("Traceback (most recent call last):")
            for filename, line, func_name, text in reversed(self.tb):
                out.append(f'  File "{filename}", line {line}, in {func_name}')
                if text and text.strip():
                    out.append("    " + text.strip().replace("\t", "    "))
        out.append(f"{kind_name(self.instance)}: {values.exception_message(self.instance)}")
        return "\n".join(out)


def kind_name(instance):
    return instance.cls.name


class PySyntaxError(PyError):
    """词法 / 语法错误。"""

    kind = "SyntaxError"


class PyRuntimeError(PyError):
    """运行时错误；kind 可以改成 NameError / TypeError 等。"""

    kind = "RuntimeError"


class UnsupportedFeature(PyError):
    """pymini 明确尚未实现的特性。

    计划里按节点推进，遇到没做的语法要给出"计划在哪个节点"的提示，
    而不是静默算错结果。
    """

    kind = "NotImplementedError"


def syntax(msg, filename, line, col, text=None):
    raise PySyntaxError(msg, filename, line, col, text)


def line_of(source, line):
    """取出源码第 line 行（1 起）；越界返回空串。"""
    if line is None:
        return None
    lines = source.splitlines()
    if 1 <= line <= len(lines):
        return lines[line - 1]
    return ""
