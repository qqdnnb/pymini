"""内建函数。

vm 相关的（print/str/len/iter/type/super/getattr...）在 make_builtins 里闭包持有解释器；
真正的实现在模块级，签名是 (vm, ...)。
"""

from __future__ import annotations

import sys

from . import values
from .errors import PyRuntimeError
from .files import PyFile

CONVERSION_TYPES = {}


def _range(*args):
    return range(*args)


def _int(value=0, base=None):
    return int(value) if base is None else int(value, base)


def _float(value=0.0):
    return float(value)


def _bool(value):
    return values.truthy(_CURRENT["vm"], value) if isinstance(value, values.PyInstance) else bool(value)


def _abs(value):
    return abs(value)


def _round(value, ndigits=None):
    return round(value) if ndigits is None else round(value, ndigits)


def _chr(code):
    return chr(code)


def _ord(ch):
    return ord(ch)


def _hex(value):
    return hex(value)


def _oct(value):
    return oct(value)


def _bin(value):
    return bin(value)


def _divmod(a, b):
    return divmod(a, b)


def _pow(a, b, mod=None):
    return pow(a, b) if mod is None else pow(a, b, mod)


def _slice(*args):
    return slice(*args)


def _id(value):
    return id(value)


def _callable(value):
    return isinstance(value, (values.PyFunction, values.PyMethod, values.PyBoundSelf,
                              values.PyClass, values.PyInstance)) or callable(value)


def _bytes(value=0, encoding=None):
    if encoding is None:
        if isinstance(value, str):
            raise PyRuntimeError("string argument without an encoding", kind="TypeError")
        return bytes(value)
    return value.encode(encoding)


def _bytearray(value=0, encoding=None):
    if encoding is None:
        if isinstance(value, str):
            raise PyRuntimeError("string argument without an encoding", kind="TypeError")
        return bytearray(value)
    return bytearray(value.encode(encoding))


def _open(path, mode="r", encoding=None, newline=None):
    return PyFile(path, mode, encoding or "utf-8")


def _exit(code=0):
    raise PyRuntimeError(str(code), kind="SystemExit")


def _property(fget=None, fset=None, fdel=None):
    return values.Property(fget, fset, fdel)


def _staticmethod(func):
    return values.StaticMethod(func)


def _classmethod(func):
    return values.ClassMethod(func)


def _isinstance(value, cls):
    if isinstance(cls, tuple):
        return any(_isinstance(value, item) for item in cls)
    if isinstance(cls, values.PyClass):
        if isinstance(value, values.PyInstance):
            return cls in value.cls.mro
        if isinstance(value, values.PyClass):
            return cls.name == "type" or cls is values.OBJECT
        prim = values.PRIMITIVE_CLASSES.get(type(value))
        if prim is not None and (prim is cls or cls in prim.mro):
            return True
        return cls is values.OBJECT
    if cls in CONVERSION_TYPES:
        return isinstance(value, CONVERSION_TYPES[cls])
    raise PyRuntimeError("isinstance() arg 2 must be a type", kind="TypeError")


def _issubclass(cls, parent):
    if isinstance(cls, values.PyClass):
        if isinstance(parent, values.PyClass):
            return parent in cls.mro
        raise PyRuntimeError("issubclass() arg 2 must be a type", kind="TypeError")
    raise PyRuntimeError("issubclass() arg 1 must be a class", kind="TypeError")


# ---------------------------------------------------------------- vm 相关实现
def _len(vm, value):
    return values.len_value(vm, value)


def _iter(vm, value):
    return values.get_iter(vm, value)


def _next(vm, iterator, default=values.MISSING):
    try:
        return next(iterator)
    except StopIteration as exc:
        if default is not values.MISSING:
            return default
        from .errors import PyRaised

        instance = values.make_exception("StopIteration", (getattr(exc, "value", None),))
        raise PyRaised(instance) from None


def _list(vm, iterable=()):
    return list(values.get_iter(vm, iterable)) if not isinstance(iterable, (list, tuple, str)) else list(iterable)


def _tuple(vm, iterable=()):
    return tuple(values.get_iter(vm, iterable)) if not isinstance(iterable, (list, tuple, str)) else tuple(iterable)


def _set(vm, iterable=()):
    return set(values.get_iter(vm, iterable))


def _frozenset(vm, iterable=()):
    return frozenset(values.get_iter(vm, iterable))


def _dict(vm, *args, **kwargs):
    return dict(*args, **kwargs)


def _sum(vm, iterable, start=0):
    return sum(values.get_iter(vm, iterable), start)


def _any(vm, iterable):
    return any(values.get_iter(vm, iterable))


def _all(vm, iterable):
    return all(values.get_iter(vm, iterable))


def _enumerate(vm, iterable, start=0):
    return enumerate(values.get_iter(vm, iterable), start)


def _zip(vm, *iterables):
    return zip(*[values.get_iter(vm, it) for it in iterables])


def _reversed(vm, seq):
    items = list(values.get_iter(vm, seq))
    items.reverse()
    return items


def _sorted(vm, iterable, key=None, reverse=False):
    items = values.get_iter(vm, iterable)
    if key is None:
        return sorted(items, reverse=reverse)
    return sorted(items, key=lambda item: vm.invoke(key, [item]), reverse=reverse)


def _min(vm, *args, key=None):
    items = values.get_iter(vm, args[0]) if len(args) == 1 else args
    if key is None:
        return min(items)
    return min(items, key=lambda item: vm.invoke(key, [item]))


def _max(vm, *args, key=None):
    items = values.get_iter(vm, args[0]) if len(args) == 1 else args
    if key is None:
        return max(items)
    return max(items, key=lambda item: vm.invoke(key, [item]))


def _map(vm, func, *iterables):
    for items in zip(*[values.get_iter(vm, it) for it in iterables]):
        yield vm.invoke(func, list(items))


def _filter(vm, func, iterable):
    for item in values.get_iter(vm, iterable):
        if vm.invoke(func, [item]):
            yield item


def _help(vm, target=None):
    from .help_ import help_text

    vm.stdout.write(help_text(vm, target) + "\n")


def _print(vm, *args, sep=" ", end="\n", file=None):
    target = file if file is not None else vm.stdout
    target.write(sep.join(values.str_value(vm, a) for a in args) + end)


def _str(vm, value=""):
    return values.str_value(vm, value)


def _repr(vm, value):
    return values.repr_value(vm, value)


def _type(vm, value):
    if isinstance(value, values.PyInstance):
        return value.cls
    if isinstance(value, values.PyClass):
        return values.primitive_class(type)
    return values.primitive_class(type(value))


def _object(vm):
    return values.PyInstance(values.OBJECT)


def _super(vm, cls=None, obj=None):
    if cls is None:
        frame = vm.current_frame()
        if frame is None or frame.func is None or frame.func.owner_class is None:
            raise PyRuntimeError("super(): no arguments", kind="RuntimeError")
        cls = frame.func.owner_class
        obj = frame.locals.get("self")
        if obj is None:
            raise PyRuntimeError("super(): __class__ cell not found", kind="RuntimeError")
    return values.PySuper(cls, obj)


def _getattr(vm, obj, name, default=values.MISSING):
    try:
        return values.get_attr(vm, obj, name)
    except PyRuntimeError as err:
        if err.kind == "AttributeError" and default is not values.MISSING:
            return default
        raise


def _setattr(vm, obj, name, value):
    values.set_attr(vm, obj, name, value)


def _hasattr(vm, obj, name):
    try:
        values.get_attr(vm, obj, name)
        return True
    except PyRuntimeError as err:
        if err.kind == "AttributeError":
            return False
        raise


def _delattr(vm, obj, name):
    values.del_attr(vm, obj, name)


VM_BUILTINS = {
    "len": _len, "iter": _iter, "next": _next, "list": _list, "tuple": _tuple,
    "set": _set, "frozenset": _frozenset, "dict": _dict, "sum": _sum,
    "any": _any, "all": _all, "enumerate": _enumerate, "zip": _zip,
    "reversed": _reversed, "sorted": _sorted, "min": _min, "max": _max,
    "map": _map, "filter": _filter, "print": _print, "str": _str, "repr": _repr,
    "type": _type, "object": _object, "super": _super, "getattr": _getattr,
    "setattr": _setattr, "hasattr": _hasattr, "delattr": _delattr,
    "help": _help,
}

SIMPLE_BUILTINS = {
    "range": _range, "int": _int, "float": _float, "bool": _bool, "abs": _abs,
    "round": _round, "chr": _chr, "ord": _ord, "hex": _hex, "oct": _oct,
    "bin": _bin, "divmod": _divmod, "pow": _pow, "slice": _slice, "id": _id,
    "callable": _callable, "isinstance": _isinstance, "issubclass": _issubclass,
    "property": _property, "staticmethod": _staticmethod, "classmethod": _classmethod,
    "open": _open, "exit": _exit, "quit": _exit,
    "bytes": _bytes, "bytearray": _bytearray,
}

for _name, _fn in SIMPLE_BUILTINS.items():
    _fn.__pymini_name__ = _name

CONVERSION_TYPES.update({_int: int, _float: float, SIMPLE_BUILTINS["bool"]: bool,
                         SIMPLE_BUILTINS["bytes"]: bytes,
                         SIMPLE_BUILTINS["bytearray"]: bytearray})

_CURRENT = {"vm": None}


def make_builtins(vm):
    """返回一个新的内建名字表（每个解释器实例一份）。"""
    _CURRENT["vm"] = vm

    def wrap(fn, name):
        def builtin(*args, **kwargs):
            return fn(vm, *args, **kwargs)
        builtin.__pymini_name__ = name
        return builtin

    table = dict(SIMPLE_BUILTINS)
    for name, fn in VM_BUILTINS.items():
        table[name] = wrap(fn, name)

    CONVERSION_TYPES[table["str"]] = str
    # isinstance 的第二参数可以是 list/dict/tuple/set 这些转换函数
    for name in ("list", "tuple", "dict", "set", "frozenset"):
        CONVERSION_TYPES[table[name]] = {
            "list": list, "tuple": tuple, "dict": dict,
            "set": set, "frozenset": frozenset,
        }[name]

    table.update(values.EXCEPTION_CLASSES)
    table.update({
        "True": True, "False": False, "None": None,
        "Ellipsis": Ellipsis, "__name__": "builtins",
    })
    return table
