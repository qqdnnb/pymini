"""栈式执行引擎。

一个 Frame = 一份 Code + 一个值栈 + 局部变量表 + 指令指针 + 外层 Frame（闭包链）。
函数调用靠自己的 Frame 栈，不借宿主递归。
内建函数需要回调用户函数（sorted(key=)、map、super 等）时走 invoke()。
"""

from __future__ import annotations

from . import hints, values
from .errors import PyError, PyRuntimeError, line_of
from .values import (
    MISSING, PyBoundSelf, PyClass, PyFunction, PyGenerator, PyInstance, PyMethod,
)

DEFAULT_MAX_DEPTH = 800
_PUSHED = object()
_EMPTY_DICT = {}
_SIMPLE_TYPES = {int, float, str, bytes, bytearray, bool, type(None),
                 list, tuple, dict, set, frozenset}
_NUM_STR_TYPES = {int, float, str, bytes}


def _fast_compare(op, left, right):
    """原生类型的常见比较快路径；不支持就返回 None 交给完整实现。"""
    try:
        if op == "eq":
            return left == right
        if op == "ne":
            return left != right
        if op == "lt":
            return left < right
        if op == "le":
            return left <= right
        if op == "gt":
            return left > right
        if op == "ge":
            return left >= right
    except TypeError:
        return None
    return None


class Frame:
    __slots__ = ("code", "globals", "locals", "stack", "pc", "name", "enclosing", "func",
                 "line", "blocks", "current_exc", "inject")

    def __init__(self, code, globals_, locals_, enclosing=None, func=None):
        self.code = code
        self.globals = globals_
        self.locals = locals_
        self.stack = []
        self.pc = 0
        self.name = code.name
        self.enclosing = enclosing
        self.func = func
        self.line = 0
        self.blocks = []       # [{"kind": "try"/"finally", "handler": pc, "level": int}]
        self.current_exc = None
        self.inject = None


class VM:
    def __init__(self, builtins=None, max_depth=DEFAULT_MAX_DEPTH):
        self.max_depth = max_depth
        self.globals = {"__name__": "__main__"}
        self.call_stack = []
        import sys as _sys
        self.argv = []
        self.stdout = _sys.stdout
        self.stderr = _sys.stderr
        from .importlib_ import create as _create_imports

        self.imports = _create_imports(self)
        self.imports.install_default_path()
        self.poll = None          # 可选的停止检查：返回 True 就中断
        self._poll_count = 0
        if builtins is None:
            from .builtins_ import make_builtins

            builtins = make_builtins(self)
        self.builtins = builtins
        self.globals["__builtins__"] = builtins

    # ------------------------------------------------------------ 调用
    def current_frame(self):
        return self.call_stack[-1] if self.call_stack else None

    def call_host(self, func, args, kwargs):
        name = getattr(func, "__pymini_name__", None) or getattr(func, "__name__", "函数")
        if not callable(func):
            raise PyRuntimeError(f"'{values.typename(func)}' object is not callable",
                                 kind="TypeError")
        try:
            return func(*args, **kwargs)
        except PyError:
            raise
        except StopIteration as exc:
            from .errors import PyRaised

            instance = values.make_exception("StopIteration", (getattr(exc, "value", None),))
            raise PyRaised(instance) from None
        except TypeError as exc:
            raise PyRuntimeError(f"{name}(): {exc}", kind="TypeError") from None
        except Exception as exc:
            raise PyRuntimeError(f"{type(exc).__name__}: {exc}",
                                 kind=type(exc).__name__) from None

    def invoke(self, func, args=(), kwargs=None):
        """内建函数/属性访问回调用户函数。"""
        kwargs = kwargs or {}
        if isinstance(func, PyMethod):
            args = [func.self_obj] + list(args)
            func = func.func
        elif isinstance(func, PyBoundSelf):
            args = [func.cls] + list(args)
            func = func.func
        if isinstance(func, PyFunction):
            local = func.bind(list(args), kwargs)
            frame = Frame(func.code, self.globals, local, func.closure, func)
            if len(self.call_stack) >= self.max_depth:
                raise PyRuntimeError("maximum recursion depth exceeded", kind="RecursionError")
            return self._execute([frame])
        return self.call_host(func, args, kwargs)

    def instantiate(self, cls, args, kwargs):
        return values.instantiate(self, cls, args, kwargs)

    # ------------------------------------------------------------ 入口
    def run_module(self, code, module_dict, source=""):
        """执行一个模块的代码（import 用），它的 __dict__ 就是模块命名空间。"""
        frame = Frame(code, module_dict, module_dict)
        return self._execute([frame], source)

    def run(self, code, source=""):
        return self._execute([Frame(code, self.globals, self.globals)], source)

    def resolve_name(self, path):
        """按点号路径解析名字（类模式/值模式用）。"""
        parts = path.split(".")
        frame = self.current_frame()
        name = parts[0]
        if frame is not None and name in frame.locals:
            value = frame.locals[name]
        elif name in self.globals:
            value = self.globals[name]
        elif name in self.builtins:
            value = self.builtins[name]
        else:
            raise PyRuntimeError(f"name '{name}' is not defined", kind="NameError")
        for part in parts[1:]:
            value = values.get_attr(self, value, part)
        return value

    def resolve_type(self, path):
        """类模式用：把名字解析成类对象（str/int 这类内建也能用）。"""
        from . import builtins_

        obj = self.resolve_name(path)
        if isinstance(obj, PyClass):
            return obj
        host = builtins_.CONVERSION_TYPES.get(obj)
        if host is not None:
            return values.primitive_class(host)
        if isinstance(obj, PyInstance) and obj.cls.name == "type":
            return obj
        raise PyRuntimeError(f"类模式需要类，得到 '{values.typename(obj)}'", kind="TypeError")

    def _normalize_exception(self, value):
        """raise 的值可以是异常类、异常实例，或者（少见）裸的错。"""
        if isinstance(value, PyClass):
            if not values.is_exception_class(value):
                raise PyRuntimeError(
                    f"exceptions must derive from BaseException, not '{value.name}'",
                    kind="TypeError")
            return values.instantiate(self, value, [], {})
        if values.is_exception_instance(value):
            return value
        if isinstance(value, PyError):
            return values.error_to_instance(value)
        raise PyRuntimeError("exceptions must derive from BaseException", kind="TypeError")

    def _dispatch_call(self, func, args, kwargs, frame, frames):
        """真正执行一次调用；压入新帧时返回 _PUSHED。"""
        if isinstance(func, PyMethod):
            args = [func.self_obj] + list(args)
            func = func.func
        elif isinstance(func, PyBoundSelf):
            args = [func.cls] + list(args)
            func = func.func

        if isinstance(func, PyFunction):
            if len(self.call_stack) >= self.max_depth:
                raise PyRuntimeError("maximum recursion depth exceeded", kind="RecursionError")
            local = func.bind(list(args), kwargs)
            new_frame = Frame(func.code, frame.globals, local, func.closure, func)
            if func.code.is_generator:
                return PyGenerator(self, new_frame, func.name)
            frames.append(new_frame)
            self.call_stack.append(new_frame)
            return _PUSHED
        if isinstance(func, PyClass):
            return values.instantiate(self, func, list(args), kwargs)
        if isinstance(func, PyInstance):
            dunder = values.call_dunder(self, func, "__call__", list(args), kwargs)
            if dunder is MISSING:
                raise PyRuntimeError(f"'{func.cls.name}' object is not callable",
                                     kind="TypeError")
            return dunder
        return self.call_host(func, list(args), kwargs)

    # ------------------------------------------------------------ 主循环
    def _execute(self, frames, source=""):
        """跑帧直到结束；异常先按块栈展开，没人接就往上报。"""
        base = len(self.call_stack)
        self.call_stack.extend(frames)
        try:
            while True:
                try:
                    return self._run_loop(frames, source)
                except PyError as exc:
                    instance = self._handle_exception(frames, exc, source)
                    if instance is not None:
                        from .errors import PyRaised
                        raise PyRaised(instance)
                    # 已经被某个 except/finally 接住，继续从处理点执行
        finally:
            del self.call_stack[base:]

    def _handle_exception(self, frames, exc, source=""):
        """把异常装进当前帧的块栈；处理了就返回 None，没人接就返回异常实例。"""
        from .errors import PyRaised

        if isinstance(exc, PyRaised):
            instance = exc.instance
        else:
            instance = values.error_to_instance(exc)

        while frames:
            frame = frames[-1]
            if frame.blocks:
                block = frame.blocks.pop()
                del frame.stack[block["level"]:]
                frame.current_exc = instance
                frame.pc = block["handler"]
                return None
            tb = instance.dict.setdefault("__tb__", [])
            tb.append((frame.code.filename, frame.line or 1, frame.name,
                       line_of(source, frame.line) if source else None))
            frames.pop()
            self.call_stack.pop()
        return instance

    def _run_loop(self, frames, source=""):
        line = 0
        cached_frame = None
        instrs = ()
        consts = ()
        try:
            while frames:
                self._poll_count += 1
                if self.poll is not None and (self._poll_count & 0x7FF) == 0:
                    if self.poll():
                        raise PyRuntimeError("运行被中断", kind="KeyboardInterrupt")
                frame = frames[-1]
                if cached_frame is not frame:
                    cached_frame = frame
                    instrs = frame.code.instrs
                    consts = frame.code.consts
                if frame.inject is not None:
                    injected = frame.inject
                    frame.inject = None
                    from .errors import PyRaised
                    raise PyRaised(injected)
                ins = instrs[frame.pc]
                line = ins.line
                frame.line = line
                op = ins.op
                arg = ins.arg
                stack = frame.stack

                if op == "IMPORT_NAME":
                    name, want_root, level = (arg + (0,))[:3] if len(arg) == 2 else arg
                    if level:
                        module = self.imports.import_relative(level, name, frame)
                    else:
                        module = self.imports.import_module(name)
                    if want_root and "." in name:
                        module = self.imports.import_module(name.split(".")[0])
                    stack.append(module)
                    frame.pc += 1
                elif op == "IMPORT_FROM":
                    module = stack.pop()
                    stack.append(self.imports.import_from(module, arg))
                    frame.pc += 1
                elif op == "IMPORT_STAR":
                    module = stack.pop()
                    for key, value in module.dict.items():
                        if not key.startswith("_"):
                            frame.locals[key] = value
                    frame.pc += 1
                elif op == "LOAD_CONST":
                    stack.append(consts[arg])
                    frame.pc += 1
                elif op == "LOAD_NAME":
                    if arg in frame.locals:
                        stack.append(frame.locals[arg])
                    else:
                        env = frame.enclosing
                        found = MISSING
                        while env is not None:
                            if arg in env.locals:
                                found = env.locals[arg]
                                break
                            env = env.enclosing
                        if found is not MISSING:
                            stack.append(found)
                        elif arg in frame.globals:
                            stack.append(frame.globals[arg])
                        elif arg in self.builtins:
                            stack.append(self.builtins[arg])
                        else:
                            candidates = list(frame.locals) + list(frame.globals) + list(self.builtins)
                            raise PyRuntimeError(
                                hints.with_hint(f"name '{arg}' is not defined", arg, candidates),
                                kind="NameError")
                    frame.pc += 1
                elif op == "LOAD_GLOBAL":
                    if arg in frame.globals:
                        stack.append(frame.globals[arg])
                    elif arg in self.builtins:
                        stack.append(self.builtins[arg])
                    else:
                        candidates = list(frame.globals) + list(self.builtins)
                        raise PyRuntimeError(
                            hints.with_hint(f"name '{arg}' is not defined", arg, candidates),
                            kind="NameError")
                    frame.pc += 1
                elif op == "STORE_NAME":
                    frame.locals[arg] = stack.pop()
                    frame.pc += 1
                elif op == "STORE_GLOBAL":
                    frame.globals[arg] = stack.pop()
                    frame.pc += 1
                elif op == "LOAD_NONLOCAL":
                    env = frame.enclosing
                    found = MISSING
                    while env is not None:
                        if arg in env.locals:
                            found = env.locals[arg]
                            break
                        env = env.enclosing
                    if found is MISSING:
                        raise PyRuntimeError(f"cannot access free variable '{arg}'",
                                             kind="NameError")
                    stack.append(found)
                    frame.pc += 1
                elif op == "STORE_NONLOCAL":
                    value = stack.pop()
                    env = frame.enclosing
                    while env is not None:
                        if arg in env.locals:
                            env.locals[arg] = value
                            break
                        env = env.enclosing
                    else:
                        raise PyRuntimeError(f"no binding for nonlocal '{arg}' found",
                                             kind="NameError")
                    frame.pc += 1
                elif op == "DUP_TOP":
                    stack.append(stack[-1])
                    frame.pc += 1
                elif op == "DELETE_GLOBAL":
                    if arg in frame.globals:
                        del frame.globals[arg]
                    else:
                        raise PyRuntimeError(f"name '{arg}' is not defined", kind="NameError")
                    frame.pc += 1
                elif op == "DELETE_NONLOCAL":
                    env = frame.enclosing
                    while env is not None:
                        if arg in env.locals:
                            del env.locals[arg]
                            break
                        env = env.enclosing
                    else:
                        raise PyRuntimeError(f"no binding for nonlocal '{arg}' found",
                                             kind="NameError")
                    frame.pc += 1
                elif op == "DELETE_NAME":
                    if frame.locals is not frame.globals and arg in frame.locals:
                        del frame.locals[arg]
                    elif arg in frame.globals:
                        del frame.globals[arg]
                    else:
                        raise PyRuntimeError(f"name '{arg}' is not defined", kind="NameError")
                    frame.pc += 1
                elif op == "LOAD_ATTR":
                    obj = stack.pop()
                    if type(obj) in _SIMPLE_TYPES:
                        try:
                            stack.append(getattr(obj, arg))
                            frame.pc += 1
                            continue
                        except AttributeError:
                            pass
                    stack.append(values.get_attr(self, obj, arg))
                    frame.pc += 1
                elif op == "STORE_ATTR":
                    obj = stack.pop()
                    value = stack.pop()
                    values.set_attr(self, obj, arg, value)
                    frame.pc += 1
                elif op == "DELETE_ATTR":
                    obj = stack.pop()
                    values.del_attr(self, obj, arg)
                    frame.pc += 1
                elif op == "BINOP":
                    right = stack.pop()
                    left = stack.pop()
                    if type(left) is type(right) and type(left) in _NUM_STR_TYPES:
                        if arg == "add":
                            stack.append(left + right)
                        elif arg == "sub":
                            stack.append(left - right)
                        elif arg == "mul":
                            stack.append(left * right)
                        else:
                            stack.append(values.binop(self, left, arg, right))
                    else:
                        stack.append(values.binop(self, left, arg, right))
                    frame.pc += 1
                elif op == "UNARY":
                    stack.append(values.unary(self, arg, stack.pop()))
                    frame.pc += 1
                elif op == "CHAIN_COMPARE":
                    ops = arg
                    n = len(ops)
                    comparators = stack[-n:] if n else []
                    if n:
                        del stack[-n:]
                    left = stack.pop()
                    if n == 1 and type(left) in _SIMPLE_TYPES:
                        right = comparators[0]
                        if type(right) in _SIMPLE_TYPES:
                            fast = _fast_compare(ops[0], left, right)
                            if fast is not None:
                                stack.append(fast)
                                frame.pc += 1
                                continue
                    result = True
                    previous = left
                    for opname, right in zip(ops, comparators):
                        if not values.compare(self, previous, opname, right):
                            result = False
                            break
                        previous = right
                    stack.append(result)
                    frame.pc += 1
                elif op == "BUILD_LIST":
                    items = stack[-arg:] if arg else []
                    if arg:
                        del stack[-arg:]
                    stack.append(list(items))
                    frame.pc += 1
                elif op == "BUILD_TUPLE":
                    items = stack[-arg:] if arg else []
                    if arg:
                        del stack[-arg:]
                    stack.append(tuple(items))
                    frame.pc += 1
                elif op == "BUILD_SET":
                    items = stack[-arg:] if arg else []
                    if arg:
                        del stack[-arg:]
                    result = set()
                    for item in items:
                        result.add(item)
                    stack.append(result)
                    frame.pc += 1
                elif op == "BUILD_MAP":
                    pairs = stack[-2 * arg:] if arg else []
                    if arg:
                        del stack[-2 * arg:]
                    result = {}
                    for i in range(0, len(pairs), 2):
                        result[pairs[i]] = pairs[i + 1]
                    stack.append(result)
                    frame.pc += 1
                elif op == "LIST_APPEND":
                    value = stack.pop()
                    stack[-1].append(value)
                    frame.pc += 1
                elif op == "LIST_TO_TUPLE":
                    stack[-1] = tuple(stack[-1])
                    frame.pc += 1
                elif op == "LIST_EXTEND":
                    items = stack.pop()
                    stack[-1].extend(items)
                    frame.pc += 1
                elif op == "MAP_SET":
                    value = stack.pop()
                    key = stack.pop()
                    stack[-1][key] = value
                    frame.pc += 1
                elif op == "MAP_MERGE":
                    other = stack.pop()
                    stack[-1].update(other)
                    frame.pc += 1
                elif op == "BUILD_SLICE":
                    parts = stack[-arg:] if arg else []
                    if arg:
                        del stack[-arg:]
                    while len(parts) < 3:
                        parts.append(None)
                    stack.append(slice(parts[0], parts[1], parts[2]))
                    frame.pc += 1
                elif op == "SUBSCR":
                    key = stack.pop()
                    container = stack.pop()
                    if type(container) in (dict, list, tuple, str, bytes, bytearray):
                        try:
                            stack.append(container[key])
                            frame.pc += 1
                            continue
                        except (KeyError, IndexError, TypeError):
                            pass
                    stack.append(values.subscript(self, container, key))
                    frame.pc += 1
                elif op == "STORE_SUBSCR":
                    key = stack.pop()
                    container = stack.pop()
                    value = stack.pop()
                    if type(container) in (dict, list):
                        try:
                            container[key] = value
                            frame.pc += 1
                            continue
                        except (KeyError, IndexError, TypeError):
                            pass
                    values.store_subscript(self, container, key, value)
                    frame.pc += 1
                elif op == "DELETE_SUBSCR":
                    key = stack.pop()
                    container = stack.pop()
                    values.delete_subscript(self, container, key)
                    frame.pc += 1
                elif op == "UNPACK_SEQUENCE":
                    result = values.unpack(stack.pop(), arg)
                    stack.extend(reversed(result))
                    frame.pc += 1
                elif op == "CALL" or op == "CALL_EX":
                    if op == "CALL":
                        npos, kw_index = arg
                        names = consts[kw_index] if kw_index is not None else ()
                        nkw = len(names)
                        if nkw:
                            kwvalues = stack[-nkw:]
                            del stack[-nkw:]
                            kwargs = dict(zip(names, kwvalues))
                        else:
                            kwargs = _EMPTY_DICT
                        args = stack[-npos:] if npos else []
                        if npos:
                            del stack[-npos:]
                        func = stack.pop()
                    else:
                        kwargs = dict(stack.pop())
                        args = list(stack.pop())
                        func = stack.pop()
                    frame.pc += 1
                    result = self._dispatch_call(func, args, kwargs, frame, frames)
                    if result is _PUSHED:
                        continue
                    stack.append(result)
                elif op == "MAKE_FUNCTION":
                    subcode, param_names, vararg, kwarg, n_defaults = consts[arg]
                    defaults = tuple(stack[-n_defaults:]) if n_defaults else ()
                    if n_defaults:
                        del stack[-n_defaults:]
                    stack.append(PyFunction(subcode, subcode.name, param_names, defaults,
                                            vararg, kwarg, closure=frame))
                    frame.pc += 1
                elif op == "MAKE_CLASS":
                    name, n_bases, body_code, has_meta = consts[arg]
                    metaclass = stack.pop() if has_meta else None
                    bases = stack[-n_bases:] if n_bases else []
                    if n_bases:
                        del stack[-n_bases:]
                    for base_cls in bases:
                        if not isinstance(base_cls, PyClass):
                            raise PyRuntimeError(
                                f"class bases must be classes, got "
                                f"'{values.typename(base_cls)}'", kind="TypeError")
                    body_frame = Frame(body_code, frame.globals, {}, enclosing=frame)
                    attrs = self._execute([body_frame], source)
                    cls = PyClass(name, bases, attrs)
                    cls.module = frame.globals.get("__name__")
                    if metaclass is not None:
                        if not isinstance(metaclass, PyClass):
                            raise PyRuntimeError(
                                f"metaclass 必须是类，得到 '{values.typename(metaclass)}'",
                                kind="TypeError")
                        cls.metaclass = metaclass
                        initializer = metaclass.lookup("__init__")
                        if initializer is not MISSING:
                            self.invoke(initializer,
                                        [cls, name, tuple(bases), dict(attrs)])
                    for value in cls.attrs.values():
                        _set_owner(value, cls)
                    stack.append(cls)
                    frame.pc += 1
                elif op == "SETUP_TRY":
                    frame.blocks.append({"kind": "try", "handler": arg, "level": len(stack)})
                    frame.pc += 1
                elif op == "SETUP_FINALLY":
                    frame.blocks.append({"kind": "finally", "handler": arg, "level": len(stack)})
                    frame.pc += 1
                elif op == "POP_BLOCK":
                    if frame.blocks:
                        frame.blocks.pop()
                    frame.pc += 1
                elif op == "PUSH_EXC":
                    stack.append(frame.current_exc)
                    frame.pc += 1
                elif op == "EXC_MATCH":
                    cls = stack.pop()
                    instance = stack.pop()
                    stack.append(values.exc_matches(instance, cls))
                    frame.pc += 1
                elif op == "RERAISE":
                    instance = frame.current_exc
                    if instance is None:
                        raise PyRuntimeError("No active exception to reraise",
                                             kind="RuntimeError")
                    from .errors import PyRaised
                    raise PyRaised(instance)
                elif op == "RAISE":
                    from .errors import PyRaised

                    if arg is None:
                        instance = frame.current_exc
                        if instance is None:
                            raise PyRuntimeError("No active exception to reraise",
                                                 kind="RuntimeError")
                        raise PyRaised(instance)
                    if arg == "cause":
                        value = stack.pop()
                        cause_value = stack.pop()
                        instance = self._normalize_exception(value)
                        if cause_value is None:
                            instance.dict["__cause__"] = None
                            instance.dict["__suppress_context__"] = True
                        else:
                            instance.dict["__cause__"] = self._normalize_exception(cause_value)
                    else:
                        instance = self._normalize_exception(stack.pop())
                        previous = frame.current_exc
                        if previous is not None and previous is not instance:
                            instance.dict.setdefault("__context__", previous)
                    raise PyRaised(instance)
                elif op == "CALL_EXIT":
                    instance = stack.pop()
                    exit_method = stack.pop()
                    result = self.invoke(exit_method, [instance.cls, instance, None])
                    if isinstance(result, PyGenerator):
                        result = values.await_sync(self, result)
                    if not values.truthy(self, result):
                        from .errors import PyRaised
                        raise PyRaised(instance)
                    frame.pc += 1
                elif op == "YIELD_VALUE":
                    value = stack.pop()
                    frame.pc += 1
                    return (values.YIELDED, value)
                elif op == "UNPACK_EX":
                    n_before, n_after = arg
                    seq = list(values.get_iter(self, stack.pop()))
                    if len(seq) < n_before + n_after:
                        raise PyRuntimeError(
                            "not enough values to unpack", kind="ValueError")
                    before = seq[:n_before]
                    after = seq[len(seq) - n_after:] if n_after else []
                    middle = seq[n_before: len(seq) - n_after if n_after else len(seq)]
                    result = before + [middle] + after
                    stack.extend(reversed(result))
                    frame.pc += 1
                elif op == "SET_ADD":
                    value = stack.pop()
                    stack[-1].add(value)
                    frame.pc += 1
                elif op == "SET_UPDATE":
                    items = stack.pop()
                    stack[-1].update(items)
                    frame.pc += 1
                elif op == "FORMAT_VALUE_DYN":
                    spec = stack.pop()
                    stack.append(values.format_value(self, stack.pop(), arg, spec))
                    frame.pc += 1
                elif op == "AWAIT":
                    stack.append(values.await_sync(self, stack.pop()))
                    frame.pc += 1
                elif op == "AITER":
                    value = stack.pop()
                    if isinstance(value, PyInstance) and value.cls.lookup("__aiter__") is not MISSING:
                        method = values.bind_attr(self, value, value.cls.lookup("__aiter__"))
                        iterator = self.invoke(method, [])
                        if isinstance(iterator, PyGenerator):
                            iterator = values.await_sync(self, iterator)
                        stack.append(iterator)
                    else:
                        raise PyRuntimeError(
                            f"'{values.typename(value)}' object is not async iterable",
                            kind="TypeError")
                    frame.pc += 1
                elif op == "ANEXT":
                    iterator = stack[-1]
                    item = None
                    try:
                        if isinstance(iterator, PyInstance) and iterator.cls.lookup("__anext__") is not MISSING:
                            method = values.bind_attr(self, iterator, iterator.cls.lookup("__anext__"))
                            item = self.invoke(method, [])
                        elif hasattr(iterator, "__anext__"):
                            item = iterator.__anext__()
                        else:
                            raise PyRuntimeError(
                                f"'{values.typename(iterator)}' object is not async iterable",
                                kind="TypeError")
                        if isinstance(item, PyGenerator):
                            item = values.await_sync(self, item)
                    except PyError as exc:
                        if exc.kind == "StopAsyncIteration":
                            stack.pop()
                            frame.pc = arg
                            continue
                        raise
                    except StopIteration:
                        stack.pop()
                        frame.pc = arg
                        continue
                    stack.append(item)
                    frame.pc += 1
                elif op == "MATCH_BIND":
                    spec, names = arg
                    subject = stack.pop()
                    bindings = values.match_pattern(self, subject, spec)
                    if bindings is None:
                        stack.append(False)
                    else:
                        for name in names:
                            if name in bindings:
                                frame.locals[name] = bindings[name]
                        stack.append(True)
                    frame.pc += 1
                elif op == "FORMAT_VALUE":
                    conversion, spec_index = arg
                    spec = consts[spec_index] if spec_index is not None else None
                    stack.append(values.format_value(self, stack.pop(), conversion, spec))
                    frame.pc += 1
                elif op == "POP_TOP":
                    stack.pop()
                    frame.pc += 1
                elif op == "ROT_TWO":
                    stack[-1], stack[-2] = stack[-2], stack[-1]
                    frame.pc += 1
                elif op == "JUMP":
                    frame.pc = arg
                elif op == "POP_JUMP_IF_FALSE":
                    value = stack.pop()
                    if type(value) in _SIMPLE_TYPES:
                        falsey = not value
                    else:
                        falsey = not values.truthy(self, value)
                    frame.pc = arg if falsey else frame.pc + 1
                elif op == "POP_JUMP_IF_TRUE":
                    value = stack.pop()
                    frame.pc = arg if values.truthy(self, value) else frame.pc + 1
                elif op == "JUMP_IF_FALSE_OR_POP":
                    top = stack[-1]
                    falsey = (not top) if type(top) in _SIMPLE_TYPES else (not values.truthy(self, top))
                    if falsey:
                        frame.pc = arg
                    else:
                        stack.pop()
                        frame.pc += 1
                elif op == "JUMP_IF_TRUE_OR_POP":
                    top = stack[-1]
                    truthy = bool(top) if type(top) in _SIMPLE_TYPES else values.truthy(self, top)
                    if truthy:
                        frame.pc = arg
                    else:
                        stack.pop()
                        frame.pc += 1
                elif op == "GET_ITER":
                    stack.append(values.get_iter(self, stack.pop()))
                    frame.pc += 1
                elif op == "FOR_ITER":
                    iterator = stack[-1]
                    try:
                        item = next(iterator)
                    except StopIteration:
                        stack.pop()
                        frame.pc = arg
                    else:
                        stack.append(item)
                        frame.pc += 1
                elif op == "FOR_ITER_VALUE":
                    iterator = stack[-1]
                    try:
                        item = next(iterator)
                    except StopIteration as stop:
                        stack.pop()
                        stack.append(getattr(stop, "value", None))
                        frame.pc = arg
                    else:
                        stack.append(item)
                        frame.pc += 1
                elif op == "RETURN":
                    result = stack.pop()
                    frames.pop()
                    self.call_stack.pop()
                    if frames:
                        frames[-1].stack.append(result)
                        continue
                    return result
                elif op == "RETURN_CONST":
                    result = consts[arg]
                    frames.pop()
                    self.call_stack.pop()
                    if frames:
                        frames[-1].stack.append(result)
                        continue
                    return result
                elif op == "RETURN_LOCALS":
                    result = frame.locals
                    frames.pop()
                    self.call_stack.pop()
                    if frames:
                        frames[-1].stack.append(result)
                        continue
                    return result
                else:
                    raise PyRuntimeError(f"未知指令 {op}", kind="SystemError")
        except PyError as err:
            if err.line is None:
                err.line = line
                err.filename = frames[-1].code.filename if frames else "<string>"
                err.text = line_of(source, line)
            raise


def _set_owner(value, cls):
    if isinstance(value, PyFunction):
        value.owner_class = cls
    elif isinstance(value, (values.StaticMethod, values.ClassMethod)):
        _set_owner(value.func, cls)
    elif isinstance(value, values.Property):
        for fn in (value.fget, value.fset, value.fdel):
            if fn is not None:
                _set_owner(fn, cls)
