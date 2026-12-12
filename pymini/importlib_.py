"""模块导入与内置标准库适配层。

pymini 的 import 有两种来源：
1. 内置模块（用宿主 Python 的能力实现，如 math / os / time / random / json / re / sys）
2. 磁盘上的 .py 文件（用 pymini 自己编译执行），搜索路径是 sys.path：
   先是当前脚本目录，再是 pymini/stdlib（itertools、functools 就是用它写的）
"""

from __future__ import annotations

import json as json_module
import math as math_module
import os as os_module
import random as random_module
import re as re_module
import string as string_module
import sys as sys_module
import time as time_module

from . import values
from .errors import PyError, PyRuntimeError
from .values import PyModule

STDLIB_DIR = os_module.path.join(
    os_module.path.dirname(os_module.path.abspath(__file__)), "stdlib"
)


class ImportSystem:
    def __init__(self, vm):
        self.vm = vm
        self.modules = {}  # sys.modules
        self.path = []

    def install_default_path(self, script_dir=None):
        self.path.append(script_dir or "")
        if STDLIB_DIR not in self.path:
            self.path.append(STDLIB_DIR)

    # ------------------------------------------------------------ 对外
    def import_module(self, name):
        if name in self.modules:
            return self.modules[name]

        module = self._import_new(name)
        self.modules[name] = module
        if "." in name:
            parent_name, child = name.rsplit(".", 1)
            try:
                parent = self.import_module(parent_name)
                parent.dict[child] = module
            except PyError:
                pass
        return module

    def _import_new(self, name):
        factory = BUILTIN_FACTORIES.get(name)
        if factory is not None:
            return factory(self.vm)

        path = self._find(name)
        if path is None:
            if "." in name:
                parent_name, child = name.rsplit(".", 1)
                parent = self.import_module(parent_name)
                if child in parent.dict:
                    return parent.dict[child]
            host_module = self._import_host(name)
            if host_module is not None:
                return host_module
            raise PyRuntimeError(f"No module named '{name}'", kind="ModuleNotFoundError")
        return self._load_file_module(name, path)

    def _import_host(self, name):
        """回退：把宿主解释器里已安装的模块（如 Pyodide 加载的 numpy）包成 pymini 模块。"""
        import importlib

        try:
            module = importlib.import_module(name)
        except Exception:
            return None
        wrapped = PyModule(name, "<host>")
        for key, value in vars(module).items():
            if not key.startswith("__"):
                wrapped.dict[key] = value
        return wrapped

    def import_relative(self, level, module, frame):
        package = frame.globals.get("__package__")
        if package is None:
            full_name = frame.globals.get("__name__", "")
            package = full_name.rpartition(".")[0] if "." in full_name else ""
        parts = [part for part in package.split(".") if part]
        drop = level - 1
        if drop > len(parts):
            raise PyRuntimeError("attempted relative import beyond top-level package",
                                 kind="ImportError")
        base = ".".join(parts[:len(parts) - drop]) if drop else ".".join(parts)
        absolute = f"{base}.{module}" if base and module else (base or module)
        if not absolute:
            raise PyRuntimeError("attempted relative import with no known parent package",
                                 kind="ImportError")
        return self.import_module(absolute)

    def import_from(self, module, name):
        try:
            return values.get_attr(self.vm, module, name)
        except PyError as err:
            if isinstance(module, PyModule):
                try:
                    return self.import_module(module.name + "." + name)
                except PyError:
                    pass
                raise PyRuntimeError(
                    f"cannot import name '{name}' from '{module.name}'",
                    kind="ImportError") from None
            raise

    # ------------------------------------------------------------ 文件模块
    def _find(self, name):
        relative = name.replace(".", os_module.sep)
        for directory in self.path:
            base = os_module.path.join(directory, relative) if directory else relative
            if os_module.path.isfile(base + ".py"):
                return base + ".py"
            init = os_module.path.join(base, "__init__.py")
            if os_module.path.isfile(init):
                return init
        return None

    def run_as_main(self, name):
        path = self._find(name)
        if path is None:
            raise PyRuntimeError(f"No module named '{name}'", kind="ModuleNotFoundError")
        from . import compiler, lexer, parser

        with open(path, "rb") as handle:
            source = handle.read().decode("utf-8-sig")
        module = PyModule(name, path)
        module.dict["__name__"] = "__main__"
        module.dict["__file__"] = path
        module.dict["__package__"] = name.rpartition(".")[0]
        self.modules[name] = module
        tokens = lexer.tokenize(source, path)
        tree = parser.parse(tokens, path, source)
        code = compiler.Compiler(path, name).compile_module(tree)
        self.vm.run_module(code, module.dict, source)
        return module

    def _load_file_module(self, name, path):
        from . import compiler, lexer, parser

        try:
            with open(path, "rb") as handle:
                source = handle.read().decode("utf-8-sig")
        except OSError as exc:
            raise PyRuntimeError(f"{type(exc).__name__}: {exc}", kind="OSError") from None

        module = PyModule(name, path)
        module.dict["__package__"] = (name if path.endswith("__init__.py")
                                      else name.rpartition(".")[0])
        self.modules[name] = module  # 先登记，支持循环导入
        tokens = lexer.tokenize(source, path)
        tree = parser.parse(tokens, path, source)
        code = compiler.Compiler(path, name).compile_module(tree)
        self.vm.run_module(code, module.dict, source)
        return module


# ---------------------------------------------------------------- 内置模块
def _sys_module(vm):
    module = PyModule("sys")
    data = module.dict
    data["argv"] = vm.argv
    data["path"] = vm.imports.path
    data["modules"] = vm.imports.modules
    data["stdout"] = vm.stdout
    data["stderr"] = vm.stderr
    data["stdin"] = sys_module.stdin
    data["version"] = "pymini 0.1.0（Python 3 兼容）"
    data["platform"] = "pymini"
    data["maxsize"] = 2 ** 63 - 1
    data["byteorder"] = sys_module.byteorder

    def exit_(code=0):
        raise PyRuntimeError(str(code), kind="SystemExit")

    def getrecursionlimit():
        return vm.max_depth

    def setrecursionlimit(value):
        vm.max_depth = int(value)

    exit_.__pymini_name__ = "exit"
    getrecursionlimit.__pymini_name__ = "getrecursionlimit"
    setrecursionlimit.__pymini_name__ = "setrecursionlimit"
    data["exit"] = exit_
    data["getrecursionlimit"] = getrecursionlimit
    data["setrecursionlimit"] = setrecursionlimit
    return module


_MATH_NAMES = [
    "pi", "e", "tau", "inf", "nan",
    "sqrt", "floor", "ceil", "fabs", "pow", "fmod",
    "log", "log2", "log10", "exp",
    "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "hypot",
    "degrees", "radians", "gcd", "factorial", "trunc", "copysign",
    "isfinite", "isnan", "isinf", "comb", "perm", "dist",
]


def _math_module(vm):
    module = PyModule("math")
    for name in _MATH_NAMES:
        value = getattr(math_module, name, None)
        if value is not None:
            module.dict[name] = value
    return module


def _time_module(vm):
    module = PyModule("time")
    for name in ("time", "sleep", "perf_counter", "monotonic", "process_time",
                 "strftime", "gmtime", "localtime", "asctime", "ctime"):
        value = getattr(time_module, name, None)
        if value is not None:
            module.dict[name] = value
    return module


def _random_module(vm):
    module = PyModule("random")
    rng = random_module.Random()
    for name in ("seed", "random", "randint", "randrange", "choice", "choices",
                 "shuffle", "uniform", "sample", "getrandbits", "randbytes"):
        fn = getattr(rng, name, None)
        if fn is not None:
            module.dict[name] = fn
    return module


def _os_module(vm):
    module = PyModule("os")
    for name in ("getcwd", "listdir", "remove", "unlink", "rename", "replace",
                 "mkdir", "makedirs", "rmdir", "removedirs", "getenv", "putenv",
                 "system", "urandom"):
        value = getattr(os_module, name, None)
        if value is not None:
            module.dict[name] = value
    module.dict["sep"] = os_module.sep
    module.dict["linesep"] = os_module.linesep
    module.dict["name"] = os_module.name
    module.dict["environ"] = dict(os_module.environ)
    path_module = _path_module(vm)
    module.dict["path"] = path_module
    return module


def _path_module(vm):
    module = PyModule("os.path")
    for name in ("join", "dirname", "basename", "splitext", "exists", "isdir",
                 "isfile", "isabs", "islink", "abspath", "normpath", "realpath",
                 "getsize", "expanduser"):
        value = getattr(os_module.path, name, None)
        if value is not None:
            module.dict[name] = value
    return module


def _json_module(vm):
    module = PyModule("json")
    module.dict["dumps"] = json_module.dumps
    module.dict["loads"] = json_module.loads
    module.dict["dump"] = json_module.dump
    module.dict["load"] = json_module.load
    module.dict["dumps"].__pymini_name__ = "dumps"
    module.dict["loads"].__pymini_name__ = "loads"
    module.dict["JSONDecodeError"] = json_module.JSONDecodeError
    return module


def _re_module(vm):
    module = PyModule("re")
    for name in ("search", "match", "fullmatch", "findall", "finditer", "sub",
                 "subn", "split", "compile", "escape", "purge"):
        value = getattr(re_module, name, None)
        if value is not None:
            module.dict[name] = value
    for flag in ("I", "IGNORECASE", "M", "MULTILINE", "S", "DOTALL", "X", "VERBOSE"):
        value = getattr(re_module, flag, None)
        if value is not None:
            module.dict[flag] = value
    return module


def _collections_module(vm):
    import collections as collections_module

    module = PyModule("collections")
    for name in ("Counter", "deque", "OrderedDict", "defaultdict", "namedtuple"):
        value = getattr(collections_module, name, None)
        if value is not None:
            module.dict[name] = value
    return module


def _string_module(vm):
    module = PyModule("string")
    for name in ("ascii_letters", "ascii_lowercase", "ascii_uppercase", "digits",
                 "hexdigits", "octdigits", "punctuation", "printable", "whitespace"):
        module.dict[name] = getattr(string_module, name)
    module.dict["capwords"] = string_module.capwords
    return module


BUILTIN_FACTORIES = {
    "sys": _sys_module,
    "math": _math_module,
    "time": _time_module,
    "random": _random_module,
    "os": _os_module,
    "os.path": _path_module,
    "json": _json_module,
    "re": _re_module,
    "collections": _collections_module,
    "string": _string_module,
}


def create(vm):
    return ImportSystem(vm)
