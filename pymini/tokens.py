"""词法单元。

kind 只有七种：NAME / KEYWORD / NUMBER / STRING / OP / NEWLINE / INDENT / DEDENT / EOF。
value 是原始文本；literal 是已经算好的值（数字、字符串），只有 NUMBER / STRING 才有。
"""

from __future__ import annotations

from dataclasses import dataclass

# 真正的关键字。match / case / type / _ 是"软关键字"，先不放进这里，
# 这样可以继续把 match 当普通变量名用。
KEYWORDS = {
    "False", "None", "True",
    "and", "as", "assert", "async", "await", "break", "class", "continue",
    "def", "del", "elif", "else", "except", "finally", "for", "from",
    "global", "if", "import", "in", "is", "lambda", "nonlocal", "not",
    "or", "pass", "raise", "return", "try", "while", "with", "yield",
}


@dataclass(slots=True)
class Token:
    kind: str
    value: str
    line: int
    col: int
    literal: object = None

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, {self.line}:{self.col})"

    def is_op(self, *values):
        return self.kind == "OP" and self.value in values

    def is_kw(self, *values):
        return self.kind == "KEYWORD" and self.value in values
