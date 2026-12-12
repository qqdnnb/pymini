"""值与对象模型。

- 数字/字符串/布尔/None/容器：直接用宿主对象（语义最稳）
- 用户定义：PyFunction（函数）、PyClass（类）、PyInstance（实例）、PyMethod（绑定方法）、
  PySuper、Property / StaticMethod / ClassMethod
- 所有语义入口都在这：binop / compare / unary / truthy / get_attr / set_attr /
  subscript / get_iter / str_value / repr_value / 实例化
- 自定义对象的魔法方法（__add__、__str__、__len__、__getitem__ ...）也在这一层派发，
  VM 只负责调这里，不自己写语义

节点 4 加上闭包：PyFunction 记得自己定义时的 Frame，调用时挂成 enclosing。
"""

from __future__ import annotations

from . import hints
from .errors import PyError, PyRuntimeError

MISSING = object()
YIELDED = object()  # _run_loop 用：遇到 yield 时返回 (YIELDED, 值)

# ---------------------------------------------------------------- 运算表
BINOP_FUNCS = {
    "add": lambda a, b: a + b,
    "sub": lambda a, b: a - b,
    "mul": lambda a, b: a * b,
    "truediv": lambda a, b: a / b,
    "floordiv": lambda a, b: a // b,
    "mod": lambda a, b: a % b,
    "pow": lambda a, b: a ** b,
    "matmul": lambda a, b: a @ b,
    "and": lambda a, b: a & b,
    "or": lambda a, b: a | b,
    "xor": lambda a, b: a ^ b,
    "lshift": lambda a, b: a << b,
    "rshift": lambda a, b: a >> b,
}

BINOP_SYMBOL = {
    "add": "+", "sub": "-", "mul": "*", "truediv": "/", "floordiv": "//",
    "mod": "%", "pow": "**", "matmul": "@", "and": "&", "or": "|",
    "xor": "^", "lshift": "<<", "rshift": ">>",
}

BINOP_DUNDER = {
    "add": ("__add__", "__radd__"), "sub": ("__sub__", "__rsub__"),
    "mul": ("__mul__", "__rmul__"), "truediv": ("__truediv__", "__rtruediv__"),
    "floordiv": ("__floordiv__", "__rfloordiv__"), "mod": ("__mod__", "__rmod__"),
    "pow": ("__pow__", "__rpow__"), "matmul": ("__matmul__", "__rmatmul__"),
    "and": ("__and__", "__rand__"), "or": ("__or__", "__ror__"),
    "xor": ("__xor__", "__rxor__"), "lshift": ("__lshift__", "__rlshift__"),
    "rshift": ("__rshift__", "__rrshift__"),
}

COMPARE_FUNCS = {
    "eq": lambda a, b: a == b, "ne": lambda a, b: a != b,
    "lt": lambda a, b: a < b, "le": lambda a, b: a <= b,
    "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b,
    "is": lambda a, b: a is b, "is not": lambda a, b: a is not b,
    "in": lambda a, b: a in b, "not in": lambda a, b: a not in b,
}
COMPARE_SYMBOL = {
    "eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">=",
    "is": "is", "is not": "is not", "in": "in", "not in": "not in",
}
COMPARE_DUNDER = {
    "eq": ("__eq__", "__eq__"), "ne": ("__ne__", "__ne__"),
    "lt": ("__lt__", "__gt__"), "le": ("__le__", "__ge__"),
    "gt": ("__gt__", "__lt__"), "ge": ("__ge__", "__le__"),
}

UNARY_DUNDER = {
    "neg": "__neg__", "pos": "__pos__", "invert": "__invert__", "not": "__bool__",
}


# ---------------------------------------------------------------- 对象模型
class PyFunction:
    __slots__ = ("code", "name", "param_names", "defaults", "vararg", "kwarg",
                 "closure", "owner_class")

    def __init__(self, code, name, param_names, defaults, vararg=None, kwarg=None,
                 closure=None):
        self.code = code
        self.name = name
        self.param_names = tuple(param_names)
        self.defaults = tuple(defaults)
        self.vararg = vararg
        self.kwarg = kwarg
        self.closure = closure
        self.owner_class = None

    def __repr__(self):
        return f"<function {self.name} at 0x{id(self):x}>"

    __str__ = __repr__

    def bind(self, args, kwargs):
        names = self.param_names
        n_names = len(names)
        if (not kwargs and not self.defaults and self.vararg is None
                and self.kwarg is None and len(args) == n_names):
            return dict(zip(names, args))
        local = {}

        if len(args) > n_names and self.vararg is None:
            plural = "" if len(args) == 1 else "s"
            raise PyRuntimeError(
                f"{self.name}() takes {n_names} positional argument{'' if n_names == 1 else 's'} "
                f"but {len(args)} were given", kind="TypeError",
            )

        for i, name in enumerate(names):
            if i < len(args):
                local[name] = args[i]
        if self.vararg is not None:
            local[self.vararg] = tuple(args[n_names:])

        extra = {}
        for key, value in kwargs.items():
            if key in names:
                if key in local:
                    raise PyRuntimeError(
                        f"{self.name}() got multiple values for argument '{key}'", kind="TypeError"
                    )
                local[key] = value
            elif self.kwarg is not None:
                extra[key] = value
            else:
                raise PyRuntimeError(
                    f"{self.name}() got an unexpected keyword argument '{key}'", kind="TypeError"
                )
        if self.kwarg is not None:
            local[self.kwarg] = extra

        n_defaults = len(self.defaults)
        first_default = n_names - n_defaults
        missing = []
        for i, name in enumerate(names):
            if name in local:
                continue
            if i >= first_default:
                local[name] = self.defaults[i - first_default]
            else:
                missing.append(name)
        if missing:
            if len(missing) == 1:
                raise PyRuntimeError(
                    f"{self.name}() missing 1 required positional argument: '{missing[0]}'",
                    kind="TypeError",
                )
            joined = ", ".join(f"'{m}'" for m in missing)
            raise PyRuntimeError(
                f"{self.name}() missing {len(missing)} required positional arguments: {joined}",
                kind="TypeError",
            )
        return local


class PyMethod:
    __slots__ = ("func", "self_obj")

    def __init__(self, func, self_obj):
        self.func = func
        self.self_obj = self_obj

    def __repr__(self):
        return f"<bound method {getattr(self.func, 'name', '?')} of {self.self_obj!r}>"

    __str__ = __repr__


class StaticMethod:
    __slots__ = ("func",)

    def __init__(self, func):
        self.func = func


class ClassMethod:
    __slots__ = ("func",)

    def __init__(self, func):
        self.func = func


class Property:
    __slots__ = ("fget", "fset", "fdel")

    def __init__(self, fget=None, fset=None, fdel=None):
        self.fget = fget
        self.fset = fset
        self.fdel = fdel

    def __repr__(self):
        return "<property object>"

    def getter(self, fget):
        return Property(fget, self.fset, self.fdel)

    def setter(self, fset):
        return Property(self.fget, fset, self.fdel)

    def deleter(self, fdel):
        return Property(self.fget, self.fset, fdel)


def _c3_merge(*seqs):
    seqs = [list(s) for s in seqs if s]
    result = []
    while seqs:
        for seq in seqs:
            head = seq[0]
            if all(head not in other[1:] for other in seqs):
                break
        else:
            raise PyRuntimeError("Cannot create a consistent method resolution order (MRO)",
                                 kind="TypeError")
        result.append(head)
        for seq in seqs:
            if seq and seq[0] is head:
                seq.pop(0)
        seqs = [s for s in seqs if s]
    return result


class PyClass:
    __slots__ = ("name", "bases", "attrs", "mro", "module", "metaclass")

    def __init__(self, name, bases=(), attrs=None):
        self.name = name
        self.module = None
        self.metaclass = None
        self.attrs = dict(attrs or {})
        bases = tuple(bases)
        if not bases and name != "object":
            root = globals().get("OBJECT")
            if root is not None:
                bases = (root,)
        self.bases = bases
        if self.bases:
            self.mro = [self] + _c3_merge(*([list(b.mro) for b in self.bases] + [list(self.bases)]))
        else:
            self.mro = [self]

    def lookup(self, name, default=MISSING):
        for cls in self.mro:
            if name in cls.attrs:
                return cls.attrs[name]
        return default

    def __repr__(self):
        return class_repr(self)

    __str__ = __repr__


class PyInstance:
    __slots__ = ("cls", "dict")

    def __init__(self, cls):
        self.cls = cls
        self.dict = {}

    def __repr__(self):
        return f"<{self.cls.name} object at 0x{id(self):x}>"

    __str__ = __repr__


class PyModule:
    __slots__ = ("name", "dict", "filename")

    def __init__(self, name, filename="<builtin>"):
        self.name = name
        self.filename = filename
        self.dict = {
            "__name__": name,
            "__doc__": None,
        }

    def __repr__(self):
        if self.filename == "<builtin>":
            return f"<module '{self.name}' (built-in)>"
        return f"<module '{self.name}' from '{self.filename}'>"

    __str__ = __repr__


class PySuper:
    __slots__ = ("cls", "instance")

    def __init__(self, cls, instance):
        self.cls = cls
        self.instance = instance

    def __repr__(self):
        return f"<super: <class '{self.cls.name}'>, <{getattr(self.instance.cls, 'name', '?')}>>"


class PyBoundSelf:
    """classmethod 绑定出来的对象：调用时把类塞成第一个参数。"""

    __slots__ = ("func", "cls")

    def __init__(self, func, cls):
        self.func = func
        self.cls = cls

    def __repr__(self):
        return f"<bound method {getattr(self.func, 'name', '?')} of {self.cls!r}>"


def class_repr(cls):
    if cls.module and cls.module != "builtins":
        return f"<class '{cls.module}.{cls.name}'>"
    return f"<class '{cls.name}'>"


OBJECT = PyClass("object", ())

# 内建异常类的继承关系（父类必须排在子类前面）
EXCEPTION_TREE = [
    ("BaseException", None), ("Exception", "BaseException"),
    ("ArithmeticError", "Exception"), ("ZeroDivisionError", "ArithmeticError"),
    ("OverflowError", "ArithmeticError"), ("LookupError", "Exception"),
    ("IndexError", "LookupError"), ("KeyError", "LookupError"),
    ("ValueError", "Exception"), ("TypeError", "Exception"),
    ("NameError", "Exception"), ("UnboundLocalError", "NameError"),
    ("AttributeError", "Exception"), ("RuntimeError", "Exception"),
    ("RecursionError", "RuntimeError"), ("NotImplementedError", "RuntimeError"),
    ("StopIteration", "Exception"), ("AssertionError", "Exception"),
    ("ImportError", "Exception"), ("ModuleNotFoundError", "ImportError"),
    ("OSError", "Exception"), ("IOError", "OSError"),
    ("KeyboardInterrupt", "BaseException"), ("SystemExit", "BaseException"),
    ("GeneratorExit", "BaseException"),
    ("StopAsyncIteration", "Exception"),
]
EXCEPTION_CLASSES = {}
for _name, _base in EXCEPTION_TREE:
    EXCEPTION_CLASSES[_name] = PyClass(
        _name, (EXCEPTION_CLASSES[_base],) if _base else ()
    )

# 宿主类型 -> pymini 类型对象（type()/isinstance 用）
PRIMITIVE_CLASSES = {}


def primitive_class(host_type, name=None):
    key = host_type
    cls = PRIMITIVE_CLASSES.get(key)
    if cls is None:
        cls = PyClass(name or host_type.__name__, ())
        PRIMITIVE_CLASSES[key] = cls
    return cls


# ---------------------------------------------------------------- 基础工具
def typename(v):
    if isinstance(v, PyInstance):
        return v.cls.name
    if isinstance(v, PyClass):
        return "type"
    if isinstance(v, PyModule):
        return "module"
    if isinstance(v, (PyFunction, PyMethod, PyBoundSelf)):
        return "function"
    return type(v).__name__


def is_user_object(v):
    return isinstance(v, (PyInstance, PyClass))


def call_dunder(vm, obj, name, args=(), kwargs=None):
    """在类型上找魔法方法并调用；没有就返回 MISSING。"""
    if isinstance(obj, PyInstance):
        fn = obj.cls.lookup(name)
        if fn is MISSING or fn is None:
            return MISSING
        return vm.invoke(bind_attr(vm, obj, fn), list(args), kwargs)
    if isinstance(obj, PyClass):
        fn = obj.lookup(name)
        if fn is MISSING or fn is None:
            return MISSING
        return vm.invoke(bind_attr(vm, obj, fn), list(args), kwargs)
    return MISSING


def bind_attr(vm, obj, value):
    if isinstance(value, StaticMethod):
        return value.func
    if isinstance(value, ClassMethod):
        cls = obj.cls if isinstance(obj, PyInstance) else obj
        return PyBoundSelf(value.func, cls)
    if isinstance(value, Property):
        if value.fget is None:
            raise PyRuntimeError("unreadable attribute", kind="AttributeError")
        return vm.invoke(value.fget, [obj])
    if isinstance(value, PyFunction) and isinstance(obj, PyInstance):
        return PyMethod(value, obj)
    return value


def get_attr(vm, obj, name):
    if isinstance(obj, PyInstance):
        if name in obj.dict:
            return obj.dict[name]
        value = obj.cls.lookup(name)
        if value is not MISSING:
            return bind_attr(vm, obj, value)
        getter = obj.cls.lookup("__getattr__")
        if getter is not MISSING:
            return vm.invoke(bind_attr(vm, obj, getter), [name])
        candidates = set(obj.dict)
        for cls in obj.cls.mro:
            candidates |= set(cls.attrs)
        raise PyRuntimeError(
            hints.with_hint(f"'{obj.cls.name}' object has no attribute '{name}'", name, candidates),
            kind="AttributeError")

    if isinstance(obj, PySuper):
        if isinstance(obj.instance, PyInstance):
            mro = obj.instance.cls.mro
        else:
            mro = obj.cls.mro
        try:
            start = mro.index(obj.cls) + 1
        except ValueError:
            start = 1
        found = None
        for cls in mro[start:]:
            if name in cls.attrs:
                found = cls.attrs[name]
                break
        if found is None:
            raise PyRuntimeError(f"'super' object has no attribute '{name}'",
                                 kind="AttributeError")
        return bind_attr(vm, obj.instance, found)

    if isinstance(obj, PyClass):
        value = obj.lookup(name)
        if value is MISSING:
            candidates = set()
            for cls in obj.mro:
                candidates |= set(cls.attrs)
            raise PyRuntimeError(
                hints.with_hint(f"type object '{obj.name}' has no attribute '{name}'",
                                name, candidates), kind="AttributeError")
        return bind_attr(vm, obj, value)

    if isinstance(obj, PyModule):
        if name in obj.dict:
            return obj.dict[name]
        raise PyRuntimeError(
            hints.with_hint(f"module '{obj.name}' has no attribute '{name}'",
                            name, obj.dict), kind="AttributeError")

    try:
        return getattr(obj, name)
    except AttributeError:
        try:
            candidates = dir(obj)
        except Exception:
            candidates = []
        raise PyRuntimeError(
            hints.with_hint(f"'{typename(obj)}' object has no attribute '{name}'",
                            name, candidates), kind="AttributeError") from None
    except Exception as exc:
        raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind=type(exc).__name__) from None


def instance_slots(cls):
    """收集 __slots__；没定义过返回 None（表示没有限制）。"""
    names = set()
    restricted = False
    for base in cls.mro:
        slots = base.attrs.get("__slots__", MISSING)
        if slots is MISSING:
            continue
        restricted = True
        if isinstance(slots, str):
            names.add(slots)
        else:
            try:
                for item in slots:
                    names.add(item)
            except TypeError:
                pass
    return names if restricted else None


def set_attr(vm, obj, name, value):
    if isinstance(obj, PyInstance):
        descriptor = obj.cls.lookup(name)
        if isinstance(descriptor, Property):
            if descriptor.fset is None:
                raise PyRuntimeError("can't set attribute", kind="AttributeError")
            vm.invoke(descriptor.fset, [obj, value])
            return
        slots = instance_slots(obj.cls)
        if slots is not None and name not in slots:
            raise PyRuntimeError(
                hints.with_hint(f"'{obj.cls.name}' object has no attribute '{name}'",
                                name, slots), kind="AttributeError")
        obj.dict[name] = value
        return
    if isinstance(obj, PyClass):
        obj.attrs[name] = value
        return
    if isinstance(obj, PyModule):
        obj.dict[name] = value
        return
    try:
        setattr(obj, name, value)
    except AttributeError:
        raise PyRuntimeError(f"'{typename(obj)}' object has no attribute '{name}'",
                             kind="AttributeError") from None
    except Exception as exc:
        raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind=type(exc).__name__) from None


def del_attr(vm, obj, name):
    if isinstance(obj, PyInstance):
        if name in obj.dict:
            del obj.dict[name]
            return
        descriptor = obj.cls.lookup(name)
        if isinstance(descriptor, Property) and descriptor.fdel is not None:
            vm.invoke(descriptor.fdel, [obj])
            return
        raise PyRuntimeError(f"'{obj.cls.name}' object has no attribute '{name}'",
                             kind="AttributeError")
    if isinstance(obj, PyClass):
        if name in obj.attrs:
            del obj.attrs[name]
            return
        raise PyRuntimeError(f"type object '{obj.name}' has no attribute '{name}'",
                             kind="AttributeError")
    raise PyRuntimeError(f"'{typename(obj)}' object has no attribute '{name}'",
                         kind="AttributeError")


# ---------------------------------------------------------------- 实例化
def instantiate(vm, cls, args, kwargs):
    if not isinstance(cls, PyClass):
        raise PyRuntimeError(f"'{typename(cls)}' object is not callable", kind="TypeError")
    if is_exception_class(cls) and cls.lookup("__init__") is MISSING:
        return make_exception(cls, args)
    instance = PyInstance(cls)
    init = cls.lookup("__init__")
    if init is not MISSING and init is not None:
        vm.invoke(bind_attr(vm, instance, init), args, kwargs)
    elif args or kwargs:
        raise PyRuntimeError(f"{cls.name}() takes no arguments", kind="TypeError")
    return instance


# ---------------------------------------------------------------- 真值/迭代
def truthy(vm, v):
    result = call_dunder(vm, v, "__bool__")
    if result is not MISSING:
        return bool(result)
    length = call_dunder(vm, v, "__len__")
    if length is not MISSING:
        return bool(length)
    try:
        return bool(v)
    except Exception as exc:
        raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind=type(exc).__name__) from None


def _sequence_iter(vm, obj):
    """旧式序列协议：没有 __iter__ 但有 __getitem__，就从 0 开始取到 IndexError。"""
    index = 0
    while True:
        try:
            yield subscript(vm, obj, index)
        except PyRuntimeError as err:
            if err.kind == "IndexError":
                return
            raise
        index += 1


def get_iter(vm, value):
    result = call_dunder(vm, value, "__iter__")
    if result is not MISSING:
        return result if hasattr(result, "__next__") else iter(result)
    if isinstance(value, PyInstance) and value.cls.lookup("__getitem__") is not MISSING:
        return _sequence_iter(vm, value)
    try:
        return iter(value)
    except TypeError:
        raise PyRuntimeError(f"'{typename(value)}' object is not iterable", kind="TypeError") from None


def len_value(vm, value):
    result = call_dunder(vm, value, "__len__")
    if result is not MISSING:
        return result
    try:
        return len(value)
    except TypeError:
        raise PyRuntimeError(f"object of type '{typename(value)}' has no len()",
                             kind="TypeError") from None


# ---------------------------------------------------------------- 运算派发
def binop(vm, a, op, b):
    dunder, rdunder = BINOP_DUNDER[op]
    left = call_dunder(vm, a, dunder, (b,))
    if left is not MISSING:
        return left
    right = call_dunder(vm, b, rdunder, (a,))
    if right is not MISSING:
        return right
    fn = BINOP_FUNCS[op]
    symbol = BINOP_SYMBOL[op]
    try:
        return fn(a, b)
    except ZeroDivisionError:
        raise PyRuntimeError("division by zero", kind="ZeroDivisionError") from None
    except TypeError:
        raise PyRuntimeError(
            f"unsupported operand type(s) for {symbol}: "
            f"'{typename(a)}' and '{typename(b)}'", kind="TypeError"
        ) from None


def compare(vm, a, op, b):
    if op in ("is", "is not"):
        return (a is b) if op == "is" else (a is not b)
    if op in ("in", "not in"):
        dunder = call_dunder(vm, b, "__contains__", (a,))
        if dunder is not MISSING:
            result = bool(dunder)
        else:
            try:
                result = a in b
            except TypeError:
                raise PyRuntimeError(
                    f"argument of type '{typename(b)}' is not iterable", kind="TypeError"
                ) from None
        return result if op == "in" else not result

    dunder, rdunder = COMPARE_DUNDER[op]
    left = call_dunder(vm, a, dunder, (b,))
    if left is not MISSING:
        if left is NotImplemented:
            left = MISSING
        else:
            return bool(left)
    right = call_dunder(vm, b, rdunder, (a,))
    if right is not MISSING:
        return bool(right)
    try:
        return COMPARE_FUNCS[op](a, b)
    except TypeError:
        raise PyRuntimeError(
            f"'{typename(a)}' and '{typename(b)}' are not comparable with {COMPARE_SYMBOL[op]}",
            kind="TypeError",
        ) from None


def unary(vm, op, value):
    dunder = UNARY_DUNDER.get(op)
    if dunder:
        result = call_dunder(vm, value, dunder)
        if result is not MISSING:
            return result if op == "not" else result
    try:
        if op == "neg":
            return -value
        if op == "pos":
            return +value
        if op == "invert":
            return ~value
        if op == "not":
            return not truthy(vm, value)
    except PyError:
        raise
    except TypeError:
        raise PyRuntimeError(
            f"bad operand type for unary operator: '{typename(value)}'", kind="TypeError"
        ) from None
    raise PyRuntimeError(f"unknown unary operator {op}", kind="SystemError")


# ---------------------------------------------------------------- 下标
def subscript(vm, container, key):
    dunder = call_dunder(vm, container, "__getitem__", (key,))
    if dunder is not MISSING:
        return dunder
    try:
        return container[key]
    except IndexError:
        if isinstance(container, (list, tuple)):
            what = "list" if isinstance(container, list) else "tuple"
            raise PyRuntimeError(f"{what} index out of range", kind="IndexError") from None
        if isinstance(container, str):
            raise PyRuntimeError("string index out of range", kind="IndexError") from None
        raise PyRuntimeError("index out of range", kind="IndexError") from None
    except KeyError:
        raise PyRuntimeError(repr(key), kind="KeyError") from None
    except TypeError:
        raise PyRuntimeError(f"'{typename(container)}' object is not subscriptable",
                             kind="TypeError") from None


def store_subscript(vm, container, key, value):
    if isinstance(container, PyInstance):
        if call_dunder(vm, container, "__setitem__", (key, value)) is not MISSING:
            return
        raise PyRuntimeError(f"'{container.cls.name}' object does not support item assignment",
                             kind="TypeError")
    try:
        container[key] = value
    except IndexError:
        raise PyRuntimeError("list assignment index out of range", kind="IndexError") from None
    except KeyError:
        raise PyRuntimeError(repr(key), kind="KeyError") from None
    except TypeError as exc:
        raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind="TypeError") from None


def delete_subscript(vm, container, key):
    if isinstance(container, PyInstance):
        if call_dunder(vm, container, "__delitem__", (key,)) is not MISSING:
            return
        raise PyRuntimeError(f"'{container.cls.name}' object does not support item deletion",
                             kind="TypeError")
    try:
        del container[key]
    except IndexError:
        raise PyRuntimeError("list assignment index out of range", kind="IndexError") from None
    except KeyError:
        raise PyRuntimeError(repr(key), kind="KeyError") from None
    except TypeError as exc:
        raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind="TypeError") from None


def unpack(value, count):
    try:
        items = list(value)
    except TypeError:
        raise PyRuntimeError(f"cannot unpack non-iterable {typename(value)} object",
                             kind="TypeError") from None
    if len(items) > count:
        raise PyRuntimeError(f"too many values to unpack (expected {count})", kind="ValueError")
    if len(items) < count:
        raise PyRuntimeError(
            f"not enough values to unpack (expected {count}, got {len(items)})", kind="ValueError"
        )
    return items


# ---------------------------------------------------------------- 显示
def repr_value(vm, v):
    if isinstance(v, list):
        return "[" + ", ".join(repr_value(vm, item) for item in v) + "]"
    if isinstance(v, tuple):
        if len(v) == 1:
            return "(" + repr_value(vm, v[0]) + ",)"
        return "(" + ", ".join(repr_value(vm, item) for item in v) + ")"
    if isinstance(v, dict):
        return "{" + ", ".join(
            f"{repr_value(vm, k)}: {repr_value(vm, val)}" for k, val in v.items()
        ) + "}"
    if isinstance(v, (set, frozenset)):
        if not v:
            return "set()" if isinstance(v, set) else "frozenset()"
        return "{" + ", ".join(repr_value(vm, item) for item in v) + "}"
    if is_exception_instance(v):
        args = v.dict.get("args", ())
        if not args:
            return f"{v.cls.name}()"
        return v.cls.name + "(" + ", ".join(repr_value(vm, a) for a in args) + ")"
    if isinstance(v, PyInstance):
        result = call_dunder(vm, v, "__repr__")
        if result is not MISSING:
            return str(result)
        return f"<{v.cls.name} object at 0x{id(v):x}>"
    if isinstance(v, PyClass):
        return class_repr(v)
    if isinstance(v, PyFunction):
        return f"<function {v.name} at 0x{id(v):x}>"
    if isinstance(v, PyMethod):
        return f"<bound method {v.func.name} of {repr_value(vm, v.self_obj)}>"
    return repr(v)


def str_value(vm, v):
    if is_exception_instance(v):
        return exception_message(v, vm)
    if isinstance(v, (list, tuple, dict, set, frozenset)):
        return repr_value(vm, v)
    if isinstance(v, PyInstance):
        result = call_dunder(vm, v, "__str__")
        if result is not MISSING:
            return str(result)
        return repr_value(vm, v)
    if isinstance(v, PyClass):
        return class_repr(v)
    if isinstance(v, PyFunction):
        return f"<function {v.name} at 0x{id(v):x}>"
    if isinstance(v, PyMethod):
        return f"<bound method {v.func.name} of {str_value(vm, v.self_obj)}>"
    return str(v)


class PyGenerator:
    """生成器：包着一个可挂起的 Frame；支持 next/send/throw/close。"""

    __slots__ = ("vm", "frame", "exhausted", "name", "started", "awaiting")

    def __init__(self, vm, frame, name="<genexpr>"):
        self.vm = vm
        self.frame = frame
        self.exhausted = False
        self.started = False
        self.awaiting = False
        self.name = name

    def __iter__(self):
        return self

    def __next__(self):
        return self.send(None)

    def send(self, value):
        if self.exhausted:
            raise StopIteration
        if not self.started and value is not None:
            raise PyRuntimeError("can't send non-None value to a just-started generator",
                                 kind="TypeError")
        self.started = True
        if self.awaiting:
            self.frame.stack.append(value)
            self.awaiting = False
        try:
            result = self.vm._execute([self.frame])
        except BaseException:
            self.exhausted = True
            raise
        if isinstance(result, tuple) and len(result) == 2 and result[0] is YIELDED:
            self.awaiting = True
            return result[1]
        self.exhausted = True
        raise StopIteration(None if result is None else result)

    def throw(self, exc):
        if self.exhausted:
            raise StopIteration
        if isinstance(exc, PyClass):
            instance = instantiate(self.vm, exc, [], {})
        elif isinstance(exc, PyInstance):
            instance = exc
        elif isinstance(exc, Exception):
            instance = error_to_instance(exc) if not isinstance(exc, PyError) else error_to_instance(exc)
        else:
            instance = make_exception("RuntimeError", (str(exc),))
        self.started = True
        self.awaiting = False
        self.frame.inject = instance
        try:
            result = self.vm._execute([self.frame])
        except BaseException:
            self.exhausted = True
            raise
        if isinstance(result, tuple) and len(result) == 2 and result[0] is YIELDED:
            self.awaiting = True
            return result[1]
        self.exhausted = True
        raise StopIteration(None if result is None else result)

    def close(self):
        if self.exhausted or not self.started:
            self.exhausted = True
            return
        instance = make_exception("GeneratorExit")
        self.awaiting = False
        self.frame.inject = instance
        try:
            result = self.vm._execute([self.frame])
        except PyError:
            self.exhausted = True
            return
        except BaseException:
            self.exhausted = True
            raise
        self.exhausted = True
        if isinstance(result, tuple) and len(result) == 2 and result[0] is YIELDED:
            raise PyRuntimeError("generator ignored GeneratorExit", kind="RuntimeError")

    def __repr__(self):
        return f"<generator object {self.name} at 0x{id(self):x}>"

    __str__ = __repr__


# ---------------------------------------------------------------- 模式匹配
def isinstance_of(value, cls):
    if not isinstance(cls, PyClass):
        return False
    if isinstance(value, PyInstance):
        return cls in value.cls.mro
    if isinstance(value, PyClass):
        return cls.name == "type" or cls is OBJECT
    primitive = PRIMITIVE_CLASSES.get(type(value))
    if primitive is not None and (primitive is cls or cls in primitive.mro):
        return True
    return cls is OBJECT


def _merge_bindings(target, extra):
    if extra:
        target.update(extra)


def match_pattern(vm, subject, spec):
    """返回值：成功时给绑定字典，失败给 None。"""
    kind = spec[0]
    if kind == "wildcard":
        return {}
    if kind == "capture":
        return {spec[1]: subject}
    if kind == "literal":
        return {} if compare(vm, subject, "eq", spec[1]) else None
    if kind == "or":
        for alternative in spec[1]:
            result = match_pattern(vm, subject, alternative)
            if result is not None:
                return result
        return None
    if kind == "as":
        result = match_pattern(vm, subject, spec[1])
        if result is None:
            return None
        result[spec[2]] = subject
        return result
    if kind == "value":
        target = vm.resolve_name(spec[1])
        return {} if compare(vm, subject, "eq", target) else None
    if kind == "seq":
        items = spec[1]
        rest_name = spec[2]
        if isinstance(subject, (str, bytes, bytearray, dict, set, frozenset)) or isinstance(subject, PyInstance):
            return None
        if not isinstance(subject, (list, tuple, range)):
            return None
        if rest_name is None and len(subject) != len(items):
            return None
        if rest_name is not None and len(subject) < len(items):
            return None
        bindings = {}
        for pattern, value in zip(items, subject):
            result = match_pattern(vm, value, pattern)
            if result is None:
                return None
            _merge_bindings(bindings, result)
        if rest_name is not None:
            bindings[rest_name] = list(subject[len(items):])
        return bindings
    if kind == "map":
        pairs = spec[1]
        rest_name = spec[2]
        if not isinstance(subject, dict):
            return None
        bindings = {}
        used = set()
        for key, pattern in pairs:
            if key not in subject:
                return None
            result = match_pattern(vm, subject[key], pattern)
            if result is None:
                return None
            _merge_bindings(bindings, result)
            used.add(key)
        if rest_name is not None:
            bindings[rest_name] = {k: v for k, v in subject.items() if k not in used}
        return bindings
    if kind == "class":
        name, positional, keywords = spec[1], spec[2], spec[3]
        cls = vm.resolve_type(name)
        if not isinstance(cls, PyClass):
            raise PyRuntimeError(f"类模式需要类，得到 '{typename(cls)}'", kind="TypeError")
        if not isinstance_of(subject, cls):
            return None
        bindings = {}
        if positional:
            match_args = cls.lookup("__match_args__")
            if match_args is MISSING:
                raise PyRuntimeError(
                    f"{cls.name}() accepts 0 positional sub-patterns", kind="TypeError")
            names = tuple(match_args)
            if len(positional) > len(names):
                raise PyRuntimeError(
                    f"too many positional patterns for {cls.name}", kind="TypeError")
            for pattern, attr in zip(positional, names):
                result = match_pattern(vm, get_attr(vm, subject, attr), pattern)
                if result is None:
                    return None
                _merge_bindings(bindings, result)
        for key, pattern in keywords.items():
            result = match_pattern(vm, get_attr(vm, subject, key), pattern)
            if result is None:
                return None
            _merge_bindings(bindings, result)
        return bindings
    raise PyRuntimeError(f"未知模式 {kind!r}", kind="SystemError")


# ---------------------------------------------------------------- 异常
def is_exception_class(cls):
    return isinstance(cls, PyClass) and EXCEPTION_CLASSES["BaseException"] in cls.mro


def is_exception_instance(v):
    return isinstance(v, PyInstance) and is_exception_class(v.cls)


def exception_class(name):
    return EXCEPTION_CLASSES.get(name) or EXCEPTION_CLASSES["RuntimeError"]


def make_exception(cls_or_name, args=()):
    cls = cls_or_name if isinstance(cls_or_name, PyClass) else exception_class(cls_or_name)
    instance = PyInstance(cls)
    instance.dict["args"] = tuple(args)
    instance.dict["__tb__"] = []
    if cls.name == "StopIteration" and args:
        instance.dict["value"] = args[0]
    return instance


def format_value(vm, value, conversion=None, spec=None):
    """f-string 的 {value!conv:spec}。"""
    if conversion == "r":
        text = repr_value(vm, value)
    elif conversion == "s":
        text = str_value(vm, value)
    elif conversion == "a":
        text = repr_value(vm, value)
    else:
        text = None

    if isinstance(value, PyInstance):
        if conversion is None:
            result = call_dunder(vm, value, "__format__", (spec or "",))
            if result is not MISSING:
                return result
        base = text if text is not None else str_value(vm, value)
        return format(base, spec) if spec else base

    if text is None:
        try:
            return format(value, spec or "")
        except (TypeError, ValueError):
            return str_value(vm, value)
    return format(text, spec) if spec else text


def await_sync(vm, value):
    """同步驱动一个协程直到结束，返回它的返回值。"""
    if isinstance(value, PyGenerator):
        try:
            while True:
                value.send(None)
        except StopIteration as stop:
            return getattr(stop, "value", None)
    if isinstance(value, PyInstance):
        dunder = call_dunder(vm, value, "__await__")
        if dunder is not MISSING:
            return await_sync(vm, dunder)
    raise PyRuntimeError(
        f"object {typename(value)} can't be used in 'await' expression", kind="TypeError")


def exception_message(instance, vm=None):
    # 从 VM 错误转过来的异常：消息已经格式化好，不要再套一层
    if "__pyerror_msg__" in instance.dict:
        return instance.dict["__pyerror_msg__"]
    args = instance.dict.get("args", ())
    if not args:
        return ""
    if len(args) == 1:
        if instance.cls.name == "KeyError":
            return repr_value(vm, args[0]) if vm is not None else repr(args[0])
        return str_value(vm, args[0]) if vm is not None else str(args[0])
    return repr(tuple(args))


def error_to_instance(err):
    """把 VM 内部的 PyError 转成用户能 except 的异常实例。"""
    cls = exception_class(err.kind)
    instance = make_exception(cls, (err.msg,))
    instance.dict["__pyerror_msg__"] = err.msg
    if getattr(err, "tb", None):
        instance.dict["__tb__"] = list(err.tb)
    return instance


def exc_matches(instance, cls):
    if isinstance(cls, tuple):
        return any(exc_matches(instance, item) for item in cls)
    if not isinstance(cls, PyClass):
        raise PyRuntimeError("catching classes that do not inherit from BaseException "
                             "is not allowed", kind="TypeError")
    if not is_exception_class(cls):
        raise PyRuntimeError("catching classes that do not inherit from BaseException "
                             "is not allowed", kind="TypeError")
    return cls in instance.cls.mro
