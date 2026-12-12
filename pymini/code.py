"""编译产物：指令序列 + 常量表。

节点 1 的指令集很小：
  LOAD_CONST / LOAD_NAME / BINOP / UNARY / COMPARE / CALL / POP_TOP
  JUMP / JUMP_IF_FALSE_OR_POP / JUMP_IF_TRUE_OR_POP / RETURN_CONST
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Instruction:
    op: str
    arg: object = None
    line: int = 0


class Code:
    def __init__(self, name="<module>", filename="<string>"):
        self.name = name
        self.filename = filename
        self.instrs = []
        self.consts = []
        self.is_generator = False
        self.doc = None
        self.is_async = False

    # ------------------------------------------------------------ 生成
    def add_const(self, value):
        for i, existing in enumerate(self.consts):
            if type(existing) is type(value) and existing == value:
                return i
        self.consts.append(value)
        return len(self.consts) - 1

    def emit(self, op, arg=None, line=0):
        self.instrs.append(Instruction(op, arg, line))
        return len(self.instrs) - 1

    def patch(self, index, arg):
        self.instrs[index].arg = arg

    # ------------------------------------------------------------ 反汇编
    def dis(self):
        out = []
        for i, ins in enumerate(self.instrs):
            arg = "" if ins.arg is None else f" {ins.arg!r}"
            out.append(f"{i:4d}  L{ins.line:<3d} {ins.op}{arg}")
        return "\n".join(out)

    def __repr__(self):
        return f"<Code {self.name} {len(self.instrs)} instrs, {len(self.consts)} consts>"
