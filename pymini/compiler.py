"""语法树 -> 指令序列。

节点 2 的指令集：
  LOAD_CONST / LOAD_NAME / STORE_NAME / BINOP / UNARY / COMPARE / CHAIN_COMPARE
  CALL / MAKE_FUNCTION / POP_TOP / RETURN / RETURN_CONST
  GET_ITER / FOR_ITER / JUMP / POP_JUMP_IF_FALSE / JUMP_IF_*_OR_POP
"""

from __future__ import annotations

from . import nodes
from .code import Code
from .errors import PySyntaxError, UnsupportedFeature
from .parser import COMPARE_NAMES


def _docstring(body):
    """取函数/类体的第一句文档字符串；没有就返回 None。"""
    if body and isinstance(body[0], nodes.ExprStmt):
        value = body[0].value
        if isinstance(value, nodes.Constant) and isinstance(value.value, str):
            return value.value
    return None


def _pattern_names(spec):
    kind = spec[0]
    if kind == "capture":
        return [spec[1]]
    if kind == "as":
        names = _pattern_names(spec[1])
        if spec[2] not in names:
            names.append(spec[2])
        return names
    if kind == "or":
        names = []
        for alternative in spec[1]:
            for name in _pattern_names(alternative):
                if name not in names:
                    names.append(name)
        return names
    if kind == "seq":
        names = []
        for item in spec[1]:
            names.extend(name for name in _pattern_names(item) if name not in names)
        if spec[2] and spec[2] not in names:
            names.append(spec[2])
        return names
    if kind == "map":
        names = []
        for _key, pattern in spec[1]:
            names.extend(name for name in _pattern_names(pattern) if name not in names)
        if spec[2] and spec[2] not in names:
            names.append(spec[2])
        return names
    if kind == "class":
        names = []
        for pattern in spec[2]:
            names.extend(name for name in _pattern_names(pattern) if name not in names)
        for pattern in spec[3].values():
            names.extend(name for name in _pattern_names(pattern) if name not in names)
        return names
    return []


class Compiler:
    def __init__(self, filename="<string>", name="<module>", return_last_expr=False):
        self.filename = filename
        self.return_last_expr = return_last_expr
        self.code = Code(name, filename)
        self.loop_stack = []  # 每个循环一层：{"breaks": [...], "continues": [...], "is_for": bool}
        self.in_function = False
        self.global_names = set()
        self.nonlocal_names = set()
        self.finally_stack = []
        self.saw_yield = False
        self.async_scope = False  # 进入 try/finally 时压入 {"body": [...]}，用于在 return/break 前补跑

    # ------------------------------------------------------------ 模块
    def compile_module(self, module):
        body = module.body
        last_is_expr = (self.return_last_expr and body
                        and isinstance(body[-1], nodes.ExprStmt))
        for stmt in (body[:-1] if last_is_expr else body):
            self.stmt(stmt)
        if last_is_expr:
            self.expr(body[-1].value)
            self.code.emit("RETURN", line=body[-1].line)
        else:
            self.code.emit("RETURN_CONST", self.code.add_const(None))
        return self.code

    def compile_block(self, body):
        for stmt in body:
            self.stmt(stmt)

    # ------------------------------------------------------------ 语句
    def stmt(self, s):
        line = getattr(s, "line", 0)
        if isinstance(s, nodes.ExprStmt):
            self.expr(s.value)
            self.code.emit("POP_TOP", line=line)
        elif isinstance(s, nodes.Assign):
            self.expr(s.value)
            for index, target in enumerate(s.targets):
                if index < len(s.targets) - 1:
                    self.code.emit("DUP_TOP", line=line)
                self.store(target)
        elif isinstance(s, nodes.AugAssign):
            self.store_load(s.target)
            self.expr(s.value)
            self.code.emit("BINOP", s.op, line)
            self.store(s.target)
        elif isinstance(s, nodes.If):
            self.compile_if(s)
        elif isinstance(s, nodes.While):
            self.compile_while(s)
        elif isinstance(s, nodes.For):
            if getattr(s, "is_async", False):
                self.compile_async_for(s)
            else:
                self.compile_for(s)
        elif isinstance(s, nodes.FunctionDef):
            self.compile_function_value(s)
            self.apply_decorators(s.decorators, line)
            self.emit_store_name(s.name, line)
        elif isinstance(s, nodes.ClassDef):
            self.compile_class(s)
        elif isinstance(s, nodes.With):
            if getattr(s, "is_async", False):
                self.compile_async_with(s)
            else:
                self.compile_with(s)
        elif isinstance(s, nodes.Match):
            self.compile_match(s)
        elif isinstance(s, nodes.Import):
            for module, asname in s.names:
                self.code.emit("IMPORT_NAME", (module, True), line)
                self.emit_store_name(asname or module.split(".")[0], line)
        elif isinstance(s, nodes.ImportFrom):
            self.code.emit("IMPORT_NAME", (s.module, False, s.level), line)
            if s.names is None:
                self.code.emit("IMPORT_STAR", line=line)
            else:
                for name, asname in s.names:
                    self.code.emit("DUP_TOP", line=line)
                    self.code.emit("IMPORT_FROM", name, line)
                    self.emit_store_name(asname or name, line)
                self.code.emit("POP_TOP", line=line)
        elif isinstance(s, nodes.Try):
            self.compile_try(s)
        elif isinstance(s, nodes.Raise):
            if s.value is None:
                self.code.emit("RAISE", None, line)
            elif getattr(s, "cause", None) is not None:
                self.expr(s.cause)
                self.expr(s.value)
                self.code.emit("RAISE", "cause", line)
            else:
                self.expr(s.value)
                self.code.emit("RAISE", "value", line)
        elif isinstance(s, nodes.Assert):
            self.expr(s.test)
            jok = self.code.emit("POP_JUMP_IF_TRUE", None, line)
            self.code.emit("LOAD_NAME", "AssertionError", line)
            if s.message is not None:
                self.expr(s.message)
                self.code.emit("CALL", (1, None), line)
            self.code.emit("RAISE", "value", line)
            self.code.patch(jok, len(self.code.instrs))
        elif isinstance(s, nodes.Global):
            self.global_names.update(s.names)
        elif isinstance(s, nodes.Nonlocal):
            self.nonlocal_names.update(s.names)
        elif isinstance(s, nodes.Return):
            if not self.in_function:
                raise PySyntaxError("'return' outside function", self.filename, line)
            self.run_finals(line)
            if s.value is None:
                self.code.emit("RETURN_CONST", self.code.add_const(None), line)
            else:
                self.expr(s.value)
                self.code.emit("RETURN", line=line)
        elif isinstance(s, nodes.Delete):
            for target in s.targets:
                if isinstance(target, nodes.Name):
                    self.emit_delete_name(target.id, line)
                elif isinstance(target, nodes.Subscript):
                    self.expr(target.value)
                    self.expr_index(target.index)
                    self.code.emit("DELETE_SUBSCR", line=line)
                elif isinstance(target, nodes.Attribute):
                    self.expr(target.value)
                    self.code.emit("DELETE_ATTR", target.attr, line)
                else:
                    raise UnsupportedFeature(
                        "只支持 del 名字和 del a[...]", self.filename, line)
        elif isinstance(s, nodes.Pass):
            pass
        elif isinstance(s, nodes.Break):
            if not self.loop_stack:
                raise PySyntaxError("'break' outside loop", self.filename, line)
            ctx = self.loop_stack[-1]
            self.run_finals(line)
            if ctx["is_for"]:
                self.code.emit("POP_TOP", line=line)  # 丢掉 for 的迭代器
            ctx["breaks"].append(self.code.emit("JUMP", None, line))
        elif isinstance(s, nodes.Continue):
            if not self.loop_stack:
                raise PySyntaxError("'continue' not properly in loop", self.filename, line)
            self.run_finals(line)
            self.loop_stack[-1]["continues"].append(self.code.emit("JUMP", None, line))
        else:
            raise UnsupportedFeature(
                f"这种语句还没实现（计划在后面节点）：{type(s).__name__}", self.filename, line
            )

    def store(self, target):
        line = getattr(target, "line", 0)
        if isinstance(target, nodes.Name):
            self.emit_store_name(target.id, line)
        elif isinstance(target, nodes.Attribute):
            self.expr(target.value)
            self.code.emit("STORE_ATTR", target.attr, line)
        elif isinstance(target, nodes.Subscript):
            self.expr(target.value)
            self.expr_index(target.index)
            self.code.emit("STORE_SUBSCR", line=line)
        elif isinstance(target, (nodes.Tuple, nodes.List)):
            starred_index = next(
                (i for i, item in enumerate(target.items)
                 if isinstance(item, nodes.Starred)), None)
            if starred_index is None:
                self.code.emit("UNPACK_SEQUENCE", len(target.items), line)
            else:
                n_after = len(target.items) - starred_index - 1
                self.code.emit("UNPACK_EX", (starred_index, n_after), line)
            for item in target.items:
                if isinstance(item, nodes.Starred):
                    self.store(item.value)
                else:
                    self.store(item)
        else:
            raise UnsupportedFeature("这种赋值目标还没实现（计划在节点 4-6）",
                                     self.filename, line)

    def store_load(self, target):
        line = getattr(target, "line", 0)
        if isinstance(target, nodes.Name):
            self.emit_load_name(target.id, line)
        elif isinstance(target, nodes.Attribute):
            self.expr(target.value)
            self.code.emit("DUP_TOP", line=line)
            self.code.emit("LOAD_ATTR", target.attr, line)
        elif isinstance(target, nodes.Subscript):
            self.expr(target.value)
            self.expr_index(target.index)
            self.code.emit("SUBSCR", line=line)
        else:
            raise UnsupportedFeature("这种赋值目标还没实现（计划在节点 4-6）",
                                     self.filename, line)

    # ------------------------------------------------------------ 名字（含 global/nonlocal）
    def emit_load_name(self, name, line):
        if name in self.global_names:
            self.code.emit("LOAD_GLOBAL", name, line)
        elif name in self.nonlocal_names:
            self.code.emit("LOAD_NONLOCAL", name, line)
        else:
            self.code.emit("LOAD_NAME", name, line)

    def emit_store_name(self, name, line):
        if name in self.global_names:
            self.code.emit("STORE_GLOBAL", name, line)
        elif name in self.nonlocal_names:
            self.code.emit("STORE_NONLOCAL", name, line)
        else:
            self.code.emit("STORE_NAME", name, line)

    def emit_delete_name(self, name, line):
        if name in self.global_names:
            self.code.emit("DELETE_GLOBAL", name, line)
        elif name in self.nonlocal_names:
            self.code.emit("DELETE_NONLOCAL", name, line)
        else:
            self.code.emit("DELETE_NAME", name, line)

    def expr_index(self, index):
        line = getattr(index, "line", 0)
        if isinstance(index, nodes.Slice):
            self.expr_or_none(index.lower)
            self.expr_or_none(index.upper)
            if index.step is None:
                self.code.emit("BUILD_SLICE", 2, line)
            else:
                self.expr(index.step)
                self.code.emit("BUILD_SLICE", 3, line)
        else:
            self.expr(index)

    def expr_or_none(self, node):
        if node is None:
            self.code.emit("LOAD_CONST", self.code.add_const(None))
        else:
            self.expr(node)

    # ------------------------------------------------------------ 控制流
    def compile_if(self, s):
        line = s.line
        self.expr(s.test)
        jfalse = self.code.emit("POP_JUMP_IF_FALSE", None, line)
        self.compile_block(s.body)
        if s.orelse:
            jend = self.code.emit("JUMP", None, line)
            self.code.patch(jfalse, len(self.code.instrs))
            self.compile_block(s.orelse)
            self.code.patch(jend, len(self.code.instrs))
        else:
            self.code.patch(jfalse, len(self.code.instrs))

    def compile_while(self, s):
        line = s.line
        start = len(self.code.instrs)
        self.expr(s.test)
        jfalse = self.code.emit("POP_JUMP_IF_FALSE", None, line)
        ctx = {"breaks": [], "continues": [], "is_for": False}
        self.loop_stack.append(ctx)
        self.compile_block(s.body)
        self.loop_stack.pop()
        self.code.emit("JUMP", start, line)
        normal = len(self.code.instrs)
        if s.orelse:
            self.compile_block(s.orelse)
        end = len(self.code.instrs)
        self.code.patch(jfalse, normal)
        for jump in ctx["breaks"]:
            self.code.patch(jump, end)
        for jump in ctx["continues"]:
            self.code.patch(jump, start)

    def compile_for(self, s):
        line = s.line
        self.expr(s.iter)
        self.code.emit("GET_ITER", line=line)
        start = len(self.code.instrs)
        for_jmp = self.code.emit("FOR_ITER", None, line)
        self.store(s.target)
        ctx = {"breaks": [], "continues": [], "is_for": True}
        self.loop_stack.append(ctx)
        self.compile_block(s.body)
        self.loop_stack.pop()
        self.code.emit("JUMP", start, line)
        normal = len(self.code.instrs)
        if s.orelse:
            self.compile_block(s.orelse)
        end = len(self.code.instrs)
        self.code.patch(for_jmp, normal)
        for jump in ctx["breaks"]:
            self.code.patch(jump, end)
        for jump in ctx["continues"]:
            self.code.patch(jump, start)

    def apply_decorators(self, decorators, line):
        for decorator in reversed(list(decorators or ())):
            self.expr(decorator)
            self.code.emit("ROT_TWO", line=line)
            self.code.emit("CALL", (1, None), line)

    def compile_class(self, s):
        line = s.line
        body = Compiler(self.filename, s.name)
        doc = _docstring(s.body)
        if doc is not None:
            body.code.emit("LOAD_CONST", body.code.add_const(doc), line)
            body.code.emit("STORE_NAME", "__doc__", line)
        body.compile_block(s.body)
        body.code.emit("RETURN_LOCALS", line=line)
        for base in s.bases:
            self.expr(base)
        has_meta = s.metaclass is not None
        if has_meta:
            self.expr(s.metaclass)
        meta = (s.name, len(s.bases), body.code, has_meta)
        self.code.emit("MAKE_CLASS", self.code.add_const(meta), line)
        self.apply_decorators(s.decorators, line)
        self.emit_store_name(s.name, line)

    def compile_async_for(self, s):
        line = s.line
        self.expr(s.iter)
        self.code.emit("AITER", line=line)
        start = len(self.code.instrs)
        for_jmp = self.code.emit("ANEXT", None, line)
        self.store(s.target)
        ctx = {"breaks": [], "continues": [], "is_for": True}
        self.loop_stack.append(ctx)
        self.compile_block(s.body)
        self.loop_stack.pop()
        self.code.emit("JUMP", start, line)
        normal = len(self.code.instrs)
        if s.orelse:
            self.compile_block(s.orelse)
        end = len(self.code.instrs)
        self.code.patch(for_jmp, normal)
        for jump in ctx["breaks"]:
            self.code.patch(jump, end)
        for jump in ctx["continues"]:
            self.code.patch(jump, start)

    def compile_async_with(self, s):
        line = s.line
        for item in s.items:
            self.expr(item.context)
            self.code.emit("DUP_TOP", line=line)
            self.code.emit("LOAD_ATTR", "__aexit__", line)
            self.code.emit("ROT_TWO", line=line)
            self.code.emit("LOAD_ATTR", "__aenter__", line)
            self.code.emit("CALL", (0, None), line)
            self.code.emit("AWAIT", line=line)
            if item.target is not None:
                self.store(item.target)
            else:
                self.code.emit("POP_TOP", line=line)

            setup = self.code.emit("SETUP_FINALLY", None, line)
            entry = {"kind": "async_with"}
            self.finally_stack.append(entry)
            self.compile_block(s.body)
            self.finally_stack.pop()
            self.code.emit("POP_BLOCK", line=line)
            for _ in range(3):
                self.code.emit("LOAD_CONST", self.code.add_const(None), line)
            self.code.emit("CALL", (3, None), line)
            self.code.emit("AWAIT", line=line)
            self.code.emit("POP_TOP", line=line)
            jend = self.code.emit("JUMP", None, line)
            self.code.patch(setup, len(self.code.instrs))
            self.code.emit("PUSH_EXC", line=line)
            self.code.emit("CALL_EXIT", line=line)
            self.code.patch(jend, len(self.code.instrs))

    def compile_with(self, s):
        self._compile_with_items(s.items, s.body, 0, s.line)

    def _compile_with_items(self, items, body, index, line):
        if index >= len(items):
            self.compile_block(body)
            return
        item = items[index]
        self.expr(item.context)
        self.code.emit("DUP_TOP", line=line)
        self.code.emit("LOAD_ATTR", "__exit__", line)
        self.code.emit("ROT_TWO", line=line)
        self.code.emit("LOAD_ATTR", "__enter__", line)
        self.code.emit("CALL", (0, None), line)
        if item.target is not None:
            self.store(item.target)
        else:
            self.code.emit("POP_TOP", line=line)

        setup = self.code.emit("SETUP_FINALLY", None, line)
        entry = {"kind": "with"}
        self.finally_stack.append(entry)
        self._compile_with_items(items, body, index + 1, line)
        self.finally_stack.pop()
        self.code.emit("POP_BLOCK", line=line)
        for _ in range(3):
            self.code.emit("LOAD_CONST", self.code.add_const(None), line)
        self.code.emit("CALL", (3, None), line)
        self.code.emit("POP_TOP", line=line)
        jend = self.code.emit("JUMP", None, line)
        self.code.patch(setup, len(self.code.instrs))
        # 异常路径：exit(type(exc), exc, None)，返回假就继续抛
        self.code.emit("PUSH_EXC", line=line)
        self.code.emit("CALL_EXIT", line=line)
        self.code.patch(jend, len(self.code.instrs))

    def compile_finally_body(self, entry, line):
        saved = self.finally_stack
        self.finally_stack = [e for e in saved if e is not entry]
        try:
            self.compile_block(entry["body"])
        finally:
            self.finally_stack = saved

    def run_finals(self, line):
        for entry in reversed(self.finally_stack):
            if entry.get("kind") in ("with", "async_with"):
                is_async = entry.get("kind") == "async_with"
                # with 块要退出时补调 __exit__(None, None, None)
                self.code.emit("POP_BLOCK", line=line)
                for _ in range(3):
                    self.code.emit("LOAD_CONST", self.code.add_const(None), line)
                self.code.emit("CALL", (3, None), line)
                if is_async:
                    self.code.emit("AWAIT", line=line)
                self.code.emit("POP_TOP", line=line)  # exit 的返回值
            else:
                self.code.emit("POP_BLOCK", line=line)
                self.compile_finally_body(entry, line)

    def compile_lambda(self, e):
        line = e.line
        pos = [p for p in e.params if p.kind == "pos"]
        vararg = next((p.name for p in e.params if p.kind == "vararg"), None)
        kwarg = next((p.name for p in e.params if p.kind == "kwarg"), None)
        defaults = [p for p in pos if p.default is not None]
        for p in defaults:
            self.expr(p.default)
        sub = Compiler(self.filename, "<lambda>")
        sub.in_function = True
        sub.expr(e.body)
        sub.code.emit("RETURN", line=line)
        meta = (sub.code, tuple(p.name for p in pos), vararg, kwarg, len(defaults))
        self.code.emit("MAKE_FUNCTION", self.code.add_const(meta), line)

    def compile_comprehension(self, kind, elt, generators, line):
        sub = Compiler(self.filename, "<comp>")
        sub.in_function = True
        acc = ".<acc>"
        if kind == "list":
            sub.code.emit("BUILD_LIST", 0, line)
            sub.code.emit("STORE_NAME", acc, line)
        elif kind == "set":
            sub.code.emit("BUILD_SET", 0, line)
            sub.code.emit("STORE_NAME", acc, line)
        elif kind == "dict":
            sub.code.emit("BUILD_MAP", 0, line)
            sub.code.emit("STORE_NAME", acc, line)

        def emit_value():
            if kind == "list":
                sub.code.emit("LOAD_NAME", acc, line)
                sub.expr(elt)
                sub.code.emit("LIST_APPEND", line=line)
                sub.code.emit("POP_TOP", line=line)
            elif kind == "set":
                sub.code.emit("LOAD_NAME", acc, line)
                sub.expr(elt)
                sub.code.emit("SET_ADD", line=line)
                sub.code.emit("POP_TOP", line=line)
            elif kind == "dict":
                key, value = elt
                sub.code.emit("LOAD_NAME", acc, line)
                sub.expr(key)
                sub.expr(value)
                sub.code.emit("MAP_SET", line=line)
                sub.code.emit("POP_TOP", line=line)
            else:  # generator：yield 掉元素，栈里只剩迭代器
                sub.expr(elt)
                sub.code.emit("YIELD_VALUE", line=line)
                sub.code.emit("POP_TOP", line=line)

        sub.compile_comp_loops(generators, 0, emit_value, line)
        if kind == "gen":
            sub.saw_yield = True
            sub.code.is_generator = True
            sub.code.emit("RETURN_CONST", sub.code.add_const(None), line)
        else:
            sub.code.emit("LOAD_NAME", acc, line)
            sub.code.emit("RETURN", line=line)

        meta = (sub.code, (), None, None, 0)
        self.code.emit("MAKE_FUNCTION", self.code.add_const(meta), line)
        self.code.emit("CALL", (0, None), line)

    def compile_comp_loops(self, generators, index, emit_value, line):
        if index >= len(generators):
            emit_value()
            return
        gen = generators[index]
        self.expr(gen.iter)
        self.code.emit("GET_ITER", line=line)
        start = len(self.code.instrs)
        forjmp = self.code.emit("FOR_ITER", None, line)
        self.store(gen.target)
        cond_jumps = []
        for cond in gen.ifs:
            self.expr(cond)
            cond_jumps.append(self.code.emit("POP_JUMP_IF_FALSE", None, line))
        self.compile_comp_loops(generators, index + 1, emit_value, line)
        for jump in cond_jumps:
            self.code.patch(jump, start)
        self.code.emit("JUMP", start, line)
        self.code.patch(forjmp, len(self.code.instrs))

    def compile_match(self, s):
        line = s.line
        self.expr(s.subject)
        self.emit_store_name(".match", line)
        end_jumps = []
        for case in s.cases:
            names = tuple(_pattern_names(case.pattern))
            self.code.emit("LOAD_NAME", ".match", line)
            self.code.emit("MATCH_BIND", (case.pattern, names), line)
            jfalse = self.code.emit("POP_JUMP_IF_FALSE", None, line)
            guard_jumps = []
            if case.guard is not None:
                self.expr(case.guard)
                guard_jumps.append(self.code.emit("POP_JUMP_IF_FALSE", None, line))
            self.compile_block(case.body)
            end_jumps.append(self.code.emit("JUMP", None, line))
            target = len(self.code.instrs)
            self.code.patch(jfalse, target)
            for jump in guard_jumps:
                self.code.patch(jump, target)
        end = len(self.code.instrs)
        for jump in end_jumps:
            self.code.patch(jump, end)

    def compile_try(self, s):
        line = s.line
        has_finally = bool(s.finalbody)
        entry = None
        finally_setup = None
        if has_finally:
            entry = {"kind": "finally", "body": s.finalbody}
            finally_setup = self.code.emit("SETUP_FINALLY", None, line)
            self.finally_stack.append(entry)

        handler_end_jumps = []
        handler_start = None
        else_start = None
        if s.handlers:
            try_setup = self.code.emit("SETUP_TRY", None, line)
            self.compile_block(s.body)
            self.code.emit("POP_BLOCK", line=line)
            jelse = self.code.emit("JUMP", None, line)
            handler_start = len(self.code.instrs)
            self.code.patch(try_setup, handler_start)
            for handler in s.handlers:
                if handler.type is not None:
                    self.code.emit("PUSH_EXC", line=line)
                    self.expr(handler.type)
                    self.code.emit("EXC_MATCH", line=line)
                    jnext = self.code.emit("POP_JUMP_IF_FALSE", None, line)
                else:
                    jnext = None
                if handler.name:
                    self.code.emit("PUSH_EXC", line=line)
                    self.emit_store_name(handler.name, line)
                self.compile_block(handler.body)
                handler_end_jumps.append(self.code.emit("JUMP", None, line))
                if jnext is not None:
                    self.code.patch(jnext, len(self.code.instrs))
            self.code.emit("RERAISE", line=line)
            else_start = len(self.code.instrs)
            self.code.patch(jelse, else_start)
            if s.orelse:
                self.compile_block(s.orelse)
        else:
            self.compile_block(s.body)

        after_else = len(self.code.instrs)
        for jump in handler_end_jumps:
            self.code.patch(jump, after_else)

        if has_finally:
            self.finally_stack.pop()
            self.code.emit("POP_BLOCK", line=line)
            self.compile_finally_body(entry, line)
            jend = self.code.emit("JUMP", None, line)
            self.code.patch(finally_setup, len(self.code.instrs))
            self.compile_finally_body(entry, line)
            self.code.emit("RERAISE", line=line)
            self.code.patch(jend, len(self.code.instrs))

    def compile_function_value(self, s):
        pos = [p for p in s.params if p.kind == "pos"]
        vararg = next((p.name for p in s.params if p.kind == "vararg"), None)
        kwarg = next((p.name for p in s.params if p.kind == "kwarg"), None)

        seen_default = False
        for p in pos:
            if p.default is not None:
                seen_default = True
            elif seen_default:
                raise PySyntaxError(
                    "non-default argument follows default argument", self.filename, s.line
                )

        defaults = [p for p in pos if p.default is not None]
        for p in defaults:  # 默认值在定义处求值，外层作用域
            self.expr(p.default)

        sub = Compiler(self.filename, s.name)
        sub.in_function = True
        if getattr(s, "is_async", False):
            sub.async_scope = True
            sub.code.is_async = True
            sub.code.is_generator = True
        doc = _docstring(s.body)
        if doc is not None:
            sub.code.doc = doc
        sub.compile_block(s.body)
        sub.code.emit("RETURN_CONST", sub.code.add_const(None), s.line)
        sub.code.is_generator = sub.saw_yield or sub.code.is_async

        meta = (sub.code, tuple(p.name for p in pos), vararg, kwarg, len(defaults))
        self.code.emit("MAKE_FUNCTION", self.code.add_const(meta), s.line)

    # ------------------------------------------------------------ 表达式
    def expr(self, e):
        line = getattr(e, "line", 0)
        if isinstance(e, nodes.Constant):
            self.code.emit("LOAD_CONST", self.code.add_const(e.value), line)
        elif isinstance(e, nodes.Name):
            self.emit_load_name(e.id, line)
        elif isinstance(e, nodes.Attribute):
            self.expr(e.value)
            self.code.emit("LOAD_ATTR", e.attr, line)
        elif isinstance(e, nodes.BinOp):
            self.expr(e.left)
            self.expr(e.right)
            self.code.emit("BINOP", e.op, line)
        elif isinstance(e, nodes.UnaryOp):
            self.expr(e.operand)
            self.code.emit("UNARY", e.op, line)
        elif isinstance(e, nodes.BoolOp):
            jump = "JUMP_IF_FALSE_OR_POP" if e.op == "and" else "JUMP_IF_TRUE_OR_POP"
            patches = []
            for value in e.values[:-1]:
                self.expr(value)
                patches.append(self.code.emit(jump, None, line))
            self.expr(e.values[-1])
            end = len(self.code.instrs)
            for p in patches:
                self.code.patch(p, end)
        elif isinstance(e, nodes.Compare):
            self.expr(e.left)
            for comparator in e.comparators:
                self.expr(comparator)
            self.code.emit(
                "CHAIN_COMPARE", tuple(COMPARE_NAMES[op] for op in e.ops), line
            )
        elif isinstance(e, nodes.JoinedStr):
            if not e.values:
                self.code.emit("LOAD_CONST", self.code.add_const(""), line)
            else:
                for index, part in enumerate(e.values):
                    if isinstance(part, nodes.Constant):
                        self.code.emit("LOAD_CONST", self.code.add_const(part.value), line)
                    else:
                        self.expr(part.value)
                        if isinstance(part.spec, nodes.Constant):
                            spec_index = self.code.add_const(part.spec.value)
                            self.code.emit("FORMAT_VALUE", (part.conversion, spec_index), line)
                        elif part.spec is not None:
                            self.expr(part.spec)
                            self.code.emit("FORMAT_VALUE_DYN", part.conversion, line)
                        else:
                            self.code.emit("FORMAT_VALUE", (part.conversion, None), line)
                    if index:
                        self.code.emit("BINOP", "add", line)
        elif isinstance(e, nodes.Lambda):
            self.compile_lambda(e)
        elif isinstance(e, nodes.ListComp):
            self.compile_comprehension("list", e.elt, e.generators, line)
        elif isinstance(e, nodes.SetComp):
            self.compile_comprehension("set", e.elt, e.generators, line)
        elif isinstance(e, nodes.DictComp):
            self.compile_comprehension("dict", (e.key, e.value), e.generators, line)
        elif isinstance(e, nodes.GeneratorExp):
            self.compile_comprehension("gen", e.elt, e.generators, line)
        elif isinstance(e, nodes.Yield):
            if not self.in_function:
                raise PySyntaxError("'yield' outside function", self.filename, line)
            self.saw_yield = True
            if e.value is None:
                self.code.emit("LOAD_CONST", self.code.add_const(None), line)
            else:
                self.expr(e.value)
            self.code.emit("YIELD_VALUE", line=line)  # 恢复时 VM 会把 send 的值压栈
        elif isinstance(e, nodes.Await):
            if not self.async_scope:
                raise PySyntaxError("'await' outside async function", self.filename, line)
            self.expr(e.value)
            self.code.emit("AWAIT", line=line)
        elif isinstance(e, nodes.YieldFrom):
            if not self.in_function:
                raise PySyntaxError("'yield' outside function", self.filename, line)
            self.saw_yield = True
            self.expr(e.value)
            self.code.emit("GET_ITER", line=line)
            start = len(self.code.instrs)
            forjmp = self.code.emit("FOR_ITER", None, line)
            self.code.emit("YIELD_VALUE", line=line)
            self.code.emit("POP_TOP", line=line)  # 丢掉 send 进来的值
            self.code.emit("JUMP", start, line)
            self.code.patch(forjmp, len(self.code.instrs))
            self.code.emit("LOAD_CONST", self.code.add_const(None), line)
        elif isinstance(e, nodes.List):
            if any(isinstance(item, nodes.Starred) for item in e.items):
                self.code.emit("BUILD_LIST", 0, line)
                for item in e.items:
                    if isinstance(item, nodes.Starred):
                        self.expr(item.value)
                        self.code.emit("LIST_EXTEND", line=line)
                    else:
                        self.expr(item)
                        self.code.emit("LIST_APPEND", line=line)
            else:
                for item in e.items:
                    self.expr(item)
                self.code.emit("BUILD_LIST", len(e.items), line)
        elif isinstance(e, nodes.Tuple):
            if any(isinstance(item, nodes.Starred) for item in e.items):
                self.code.emit("BUILD_LIST", 0, line)
                for item in e.items:
                    if isinstance(item, nodes.Starred):
                        self.expr(item.value)
                        self.code.emit("LIST_EXTEND", line=line)
                    else:
                        self.expr(item)
                        self.code.emit("LIST_APPEND", line=line)
                self.code.emit("LIST_TO_TUPLE", line=line)
            else:
                for item in e.items:
                    self.expr(item)
                self.code.emit("BUILD_TUPLE", len(e.items), line)
        elif isinstance(e, nodes.Set):
            if any(isinstance(item, nodes.Starred) for item in e.items):
                self.code.emit("BUILD_SET", 0, line)
                for item in e.items:
                    if isinstance(item, nodes.Starred):
                        self.expr(item.value)
                        self.code.emit("SET_UPDATE", line=line)
                    else:
                        self.expr(item)
                        self.code.emit("SET_ADD", line=line)
            else:
                for item in e.items:
                    self.expr(item)
                self.code.emit("BUILD_SET", len(e.items), line)
        elif isinstance(e, nodes.Dict):
            if any(key is None for key in e.keys):
                self.code.emit("BUILD_MAP", 0, line)
                for key, value in zip(e.keys, e.values):
                    if key is None:
                        self.expr(value)
                        self.code.emit("MAP_MERGE", line=line)
                    else:
                        self.expr(key)
                        self.expr(value)
                        self.code.emit("MAP_SET", line=line)
            else:
                for key, value in zip(e.keys, e.values):
                    self.expr(key)
                    self.expr(value)
                self.code.emit("BUILD_MAP", len(e.keys), line)
        elif isinstance(e, nodes.Subscript):
            self.expr(e.value)
            self.expr_index(e.index)
            self.code.emit("SUBSCR", line=line)
        elif isinstance(e, nodes.IfExp):
            self.expr(e.test)
            jfalse = self.code.emit("POP_JUMP_IF_FALSE", None, line)
            self.expr(e.body)
            jend = self.code.emit("JUMP", None, line)
            self.code.patch(jfalse, len(self.code.instrs))
            self.expr(e.orelse)
            self.code.patch(jend, len(self.code.instrs))
        elif isinstance(e, nodes.Call):
            has_star = any(isinstance(a, nodes.Starred) for a in e.args) or any(
                name is None for name, _ in e.kwargs)
            self.expr(e.func)
            if not has_star:
                for arg in e.args:
                    self.expr(arg)
                for _, value in e.kwargs:
                    self.expr(value)
                kw_index = None
                if e.kwargs:
                    kw_index = self.code.add_const(tuple(name for name, _ in e.kwargs))
                self.code.emit("CALL", (len(e.args), kw_index), line)
            else:
                self.code.emit("BUILD_LIST", 0, line)
                for arg in e.args:
                    if isinstance(arg, nodes.Starred):
                        self.expr(arg.value)
                        self.code.emit("LIST_EXTEND", line=line)
                    else:
                        self.expr(arg)
                        self.code.emit("LIST_APPEND", line=line)
                self.code.emit("BUILD_MAP", 0, line)
                for name, value in e.kwargs:
                    if name is None:
                        self.expr(value)
                        self.code.emit("MAP_MERGE", line=line)
                    else:
                        self.code.emit("LOAD_CONST", self.code.add_const(name), line)
                        self.expr(value)
                        self.code.emit("MAP_SET", line=line)
                self.code.emit("CALL_EX", line=line)
        else:
            raise UnsupportedFeature(
                f"这个表达式还没实现（计划在节点 3-6）：{type(e).__name__}", self.filename, line
            )
