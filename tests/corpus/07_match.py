"""match/case 各种模式。"""
class Point:
    __match_args__ = ("x", "y")

    def __init__(self, x, y):
        self.x = x
        self.y = y


def describe(value):
    match value:
        case 0:
            return "zero"
        case [x, y] if x > y:
            return f"desc {x}>{y}"
        case [x, y]:
            return f"seq {x},{y}"
        case {"kind": kind, **rest}:
            return f"map {kind} {rest}"
        case Point(0, y):
            return f"axis y={y}"
        case str() as text:
            return f"text {text}"
        case _:
            return "other"


for value in [0, [3, 1], [1, 2], {"kind": "k", "a": 1}, Point(0, 9), "s", 4.5, (7, 8)]:
    print(describe(value))
