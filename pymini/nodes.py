"""语法树节点。

每个节点都带 line（源码行号），报错和调试时要用。
节点只放数据；怎么执行是 compiler + vm 的事。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Module:
    body: list
    filename: str = "<string>"


# ---------------------------------------------------------------- 语句
@dataclass
class Delete:
    targets: list
    line: int = 0


@dataclass
class ExprStmt:
    value: object
    line: int = 0


@dataclass
class Assign:
    targets: list
    value: object
    line: int = 0


@dataclass
class AugAssign:
    target: object
    op: str
    value: object
    line: int = 0


@dataclass
class If:
    test: object
    body: list
    orelse: list
    line: int = 0


@dataclass
class While:
    test: object
    body: list
    orelse: list
    line: int = 0


@dataclass
class For:
    target: object
    iter: object
    body: list
    orelse: list
    line: int = 0
    is_async: bool = False


@dataclass
class FunctionDef:
    name: str
    params: list
    body: list
    line: int = 0
    decorators: tuple = ()
    is_async: bool = False


@dataclass
class ClassDef:
    name: str
    bases: list
    body: list
    line: int = 0
    decorators: tuple = ()
    metaclass: object = None


@dataclass
class ExceptHandler:
    type: object
    name: str
    body: list
    line: int = 0


@dataclass
class Try:
    body: list
    handlers: list
    orelse: list
    finalbody: list
    line: int = 0


@dataclass
class Raise:
    value: object
    line: int = 0
    cause: object = None


@dataclass
class Assert:
    test: object
    message: object
    line: int = 0


@dataclass
class Case:
    pattern: object
    guard: object
    body: list
    line: int = 0


@dataclass
class Match:
    subject: object
    cases: list
    line: int = 0


@dataclass
class Import:
    names: list
    line: int = 0


@dataclass
class ImportFrom:
    module: str
    names: list
    line: int = 0
    level: int = 0


@dataclass
class Global:
    names: list
    line: int = 0


@dataclass
class Nonlocal:
    names: list
    line: int = 0


@dataclass
class WithItem:
    context: object
    target: object


@dataclass
class With:
    items: list
    body: list
    line: int = 0
    is_async: bool = False


@dataclass
class Param:
    name: str
    default: object
    kind: str  # "pos" / "vararg" / "kwarg"


@dataclass
class Return:
    value: object
    line: int = 0


@dataclass
class Pass:
    line: int = 0


@dataclass
class Break:
    line: int = 0


@dataclass
class Continue:
    line: int = 0


# ---------------------------------------------------------------- 表达式
@dataclass
class Constant:
    value: object
    line: int = 0


@dataclass
class Name:
    id: str
    line: int = 0


@dataclass
class BinOp:
    op: str
    left: object
    right: object
    line: int = 0


@dataclass
class UnaryOp:
    op: str
    operand: object
    line: int = 0


@dataclass
class BoolOp:
    op: str  # "and" / "or"
    values: list
    line: int = 0


@dataclass
class Compare:
    left: object
    ops: list
    comparators: list
    line: int = 0


@dataclass
class List:
    items: list
    line: int = 0


@dataclass
class Tuple:
    items: list
    line: int = 0


@dataclass
class Set:
    items: list
    line: int = 0


@dataclass
class Dict:
    keys: list
    values: list
    line: int = 0


@dataclass
class Slice:
    lower: object
    upper: object
    step: object
    line: int = 0


@dataclass
class Subscript:
    value: object
    index: object
    line: int = 0


@dataclass
class Lambda:
    params: list
    body: object
    line: int = 0


@dataclass
class Comprehension:
    target: object
    iter: object
    ifs: list


@dataclass
class ListComp:
    elt: object
    generators: list
    line: int = 0


@dataclass
class SetComp:
    elt: object
    generators: list
    line: int = 0


@dataclass
class DictComp:
    key: object
    value: object
    generators: list
    line: int = 0


@dataclass
class GeneratorExp:
    elt: object
    generators: list
    line: int = 0


@dataclass
class Yield:
    value: object
    line: int = 0


@dataclass
class YieldFrom:
    value: object
    line: int = 0


@dataclass
class Await:
    value: object
    line: int = 0


@dataclass
class JoinedStr:
    values: list
    line: int = 0


@dataclass
class FormattedValue:
    value: object
    conversion: object
    spec: object
    line: int = 0


@dataclass
class Starred:
    value: object
    line: int = 0


@dataclass
class IfExp:
    body: object
    test: object
    orelse: object
    line: int = 0


@dataclass
class Call:
    func: object
    args: list
    kwargs: list
    line: int = 0


@dataclass
class Attribute:
    value: object
    attr: str
    line: int = 0
