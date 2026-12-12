"""语法分析：递归下降 + 运算符优先级。

已支持（节点 1-2）：
- 表达式语句、赋值（=、+=、-=、...）
- if / elif / else、while / else、for / else、break / continue、pass
- def 函数（位置参数、默认值、*args、**kwargs、关键字调用）、return
- 全部表达式：常量、名字、括号、一元/二元运算、链式比较、and/or/not、函数调用

没做的语句会明确报"计划在节点几"。
"""

from __future__ import annotations

from . import lexer as lexer_module
from . import nodes
from .errors import PySyntaxError, UnsupportedFeature, line_of

# 各关键字计划在哪个节点实现，用于给出有用的报错
NODE_HINT = {
    "lambda": 6,
    "import": 7, "from": 7, "as": 7,
}

# 二元运算符优先级（数值越大结合越紧）；比较单独一档
BIN_PREC = {
    "or": 1, "and": 2,
    "==": 4, "!=": 4, "<": 4, "<=": 4, ">": 4, ">=": 4,
    "is": 4, "in": 4, "is not": 4, "not in": 4,
    "|": 5, "^": 6, "&": 7, "<<": 8, ">>": 8,
    "+": 9, "-": 9,
    "*": 10, "@": 10, "/": 10, "//": 10, "%": 10,
    "**": 12,
}
COMPARE_OPS = {"==", "!=", "<", "<=", ">", ">=", "is", "in", "is not", "not in"}

BINOP_NAMES = {
    "+": "add", "-": "sub", "*": "mul", "/": "truediv", "//": "floordiv",
    "%": "mod", "**": "pow", "@": "matmul", "&": "and", "|": "or",
    "^": "xor", "<<": "lshift", ">>": "rshift",
}
AUG_OPS = {
    "+=": "add", "-=": "sub", "*=": "mul", "/=": "truediv", "//=": "floordiv",
    "%=": "mod", "**=": "pow", "&=": "and", "|=": "or", "^=": "xor",
    "<<=": "lshift", ">>=": "rshift",
}
UNARY_NAMES = {"-": "neg", "+": "pos", "~": "invert", "not": "not"}
COMPARE_NAMES = {"==": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge",
                 "is": "is", "is not": "is not", "in": "in", "not in": "not in"}


class Parser:
    def __init__(self, tokens, filename="<string>", source=""):
        self.toks = tokens
        self.filename = filename
        self.source = source
        self.pos = 0

    # ------------------------------------------------------------ 基础操作
    def peek(self, offset=0):
        idx = self.pos + offset
        return self.toks[idx] if idx < len(self.toks) else self.toks[-1]

    def advance(self):
        tok = self.toks[self.pos]
        if self.pos < len(self.toks) - 1:
            self.pos += 1
        return tok

    def at(self, kind, value=None):
        tok = self.peek()
        return tok.kind == kind and (value is None or tok.value == value)

    def at_kw(self, *values):
        tok = self.peek()
        return tok.kind == "KEYWORD" and tok.value in values

    def error(self, tok, msg):
        raise PySyntaxError(msg, self.filename, tok.line, tok.col, line_of(self.source, tok.line))

    def unsupported(self, tok, what, node):
        raise UnsupportedFeature(
            f"{what} 还没实现（计划在节点 {node}）",
            self.filename, tok.line, tok.col, line_of(self.source, tok.line),
        )

    def expect(self, kind, value=None, msg=None):
        tok = self.peek()
        if tok.kind == kind and (value is None or tok.value == value):
            return self.advance()
        self.error(tok, msg or f"expected {value or kind}, got {tok.value!r}")

    def _skip_newlines(self):
        while self.at("NEWLINE"):
            self.advance()

    # ------------------------------------------------------------ 模块与语句
    def parse_module(self):
        body = []
        self._skip_newlines()
        while not self.at("EOF"):
            if self.at("INDENT"):
                self.error(self.peek(), "unexpected indent")
            if self.at("DEDENT"):
                self.error(self.peek(), "unexpected dedent")
            body.extend(self.parse_statement())
            self._skip_newlines()
        return nodes.Module(body, self.filename)

    def parse_statement(self):
        tok = self.peek()
        if self._looks_like_match():
            return [self.parse_match()]
        if tok.is_op("@"):
            decorators = []
            while self.at("OP") and self.peek().value == "@":
                self.advance()
                decorators.append(self.parse_expression())
                self._end_of_line()
            if self.at_kw("def"):
                node = self.parse_def()
            elif self.at_kw("class"):
                node = self.parse_class()
            else:
                self.error(self.peek(), "装饰器后面必须是 def 或 class")
            node.decorators = tuple(decorators)
            return [node]
        if tok.kind == "KEYWORD":
            v = tok.value
            if v == "pass":
                self.advance()
                self._end_of_line()
                return [nodes.Pass(tok.line)]
            if v == "break":
                self.advance()
                self._end_of_line()
                return [nodes.Break(tok.line)]
            if v == "continue":
                self.advance()
                self._end_of_line()
                return [nodes.Continue(tok.line)]
            if v == "if":
                return [self.parse_if()]
            if v == "while":
                return [self.parse_while()]
            if v == "for":
                return [self.parse_for()]
            if v == "def":
                return [self.parse_def()]
            if v == "return":
                return [self.parse_return()]
            if v == "del":
                return [self.parse_del()]
            if v == "import":
                return [self.parse_import()]
            if v == "from":
                return [self.parse_import_from()]
            if v == "try":
                return [self.parse_try()]
            if v == "raise":
                return [self.parse_raise()]
            if v == "assert":
                return [self.parse_assert()]
            if v == "async":
                return [self.parse_async()]
            if v == "class":
                return [self.parse_class()]
            if v == "with":
                return [self.parse_with()]
            if v == "global":
                return [self.parse_global()]
            if v == "nonlocal":
                return [self.parse_nonlocal()]
            if v in ("elif", "else", "except", "finally"):
                self.error(tok, f"unexpected '{v}'")
            if v in ("yield", "await", "True", "False", "None"):
                return self.parse_line_statements()
            hint = NODE_HINT.get(v)
            if hint:
                self.unsupported(tok, f"'{v}'", hint)
            self.error(tok, f"'{v}' 不能出现在这里")
        return self.parse_line_statements()

    def _end_of_line(self):
        if self.at("NEWLINE"):
            self.advance()
        elif self.at("EOF"):
            return
        elif self.at("OP") and self.peek().value == ";":
            self.advance()
            if self.at("NEWLINE"):
                self.advance()
        else:
            self.error(self.peek(), "invalid syntax")

    def parse_line_statements(self):
        """一行里可能有多条简单语句，用 ; 分隔。"""
        stmts = []
        while True:
            stmts.append(self.parse_small_statement())
            tok = self.peek()
            if tok.is_op(";"):
                self.advance()
                if self.at("NEWLINE"):
                    self.advance()
                    break
                if self.at("EOF") or self.at("DEDENT"):
                    break
                continue
            if self.at("NEWLINE"):
                self.advance()
                break
            if self.at("EOF") or self.at("DEDENT"):
                break
            self.error(tok, "invalid syntax")
        return stmts

    def parse_small_statement(self):
        tok = self.peek()
        if self.at_kw("True", "False", "None"):
            value = self.parse_expression()
            return nodes.ExprStmt(value, tok.line)
        if self.at("DEDENT"):
            self.error(tok, "unexpected dedent")

        start = self.pos
        value = self.parse_testlist()

        op = self.peek()
        if op.is_op("="):
            target = self.make_target(value, op)
            self.advance()
            rhs = self.parse_rhs()
            targets = [target]
            while self.at("OP") and self.peek().value == "=":
                eq = self.peek()
                targets.append(self.make_target(rhs, eq))
                self.advance()
                rhs = self.parse_rhs()
            return nodes.Assign(targets, rhs, getattr(value, "line", tok.line))
        if op.kind == "OP" and op.value in AUG_OPS:
            target = self.make_target(value, op)
            self.advance()
            rhs = self.parse_expression()
            return nodes.AugAssign(target, AUG_OPS[op.value], rhs, getattr(value, "line", tok.line))
        if op.is_op(":") and not self.at("NEWLINE"):
            self.pos = start
            self.unsupported(self.peek(), "类型注解赋值", 5)
        return nodes.ExprStmt(value, getattr(value, "line", tok.line))

    def make_target(self, node, tok):
        if isinstance(node, (nodes.Name, nodes.Subscript)):
            return node
        if isinstance(node, nodes.Starred):
            self.make_target(node.value, tok)
            return node
        if isinstance(node, (nodes.Tuple, nodes.List)):
            for item in node.items:
                self.make_target(item, tok)
            return node
        if isinstance(node, nodes.Call):
            self.error(tok, "cannot assign to function call")
        if isinstance(node, nodes.Attribute):
            return node
        self.error(tok, "cannot assign to this expression")

    def parse_rhs(self):
        """赋值右侧：单个表达式或元组（a, b = 1, 2）。"""
        return self.parse_testlist()

    def parse_block(self):
        """吃掉 : 和缩进块；也支持 `if x: pass` 这种单行写法。"""
        self.expect("OP", ":", "expected ':'")
        if self.at("NEWLINE"):
            self.advance()
            if not self.at("INDENT"):
                self.error(self.peek(), "expected an indented block")
            self.advance()
            body = []
            self._skip_newlines()
            while not self.at("DEDENT"):
                if self.at("EOF"):
                    self.error(self.peek(), "unexpected end of file while parsing block")
                body.extend(self.parse_statement())
                self._skip_newlines()
            self.advance()  # DEDENT
            if not body:
                self.error(self.peek(), "expected an indented block")
            return body
        return self.parse_statement()

    def parse_if(self):
        tok = self.advance()  # if
        test = self.parse_expression()
        body = self.parse_block()
        orelse = []
        while self.at_kw("elif"):
            etok = self.advance()
            etest = self.parse_expression()
            ebody = self.parse_block()
            orelse = [nodes.If(etest, ebody, [], etok.line)]
            # 后续 elif/else 挂到刚生成的节点上
            tail = orelse[0]
            while self.at_kw("elif", "else"):
                if self.at_kw("elif"):
                    ttok = self.advance()
                    ttest = self.parse_expression()
                    tbody = self.parse_block()
                    new = nodes.If(ttest, tbody, [], ttok.line)
                    tail.orelse = [new]
                    tail = new
                else:
                    self.advance()  # else
                    tail.orelse = self.parse_block()
                    break
            return nodes.If(test, body, orelse, tok.line)
        if self.at_kw("else"):
            self.advance()
            orelse = self.parse_block()
        return nodes.If(test, body, orelse, tok.line)

    def parse_while(self):
        tok = self.advance()
        test = self.parse_expression()
        body = self.parse_block()
        orelse = []
        if self.at_kw("else"):
            self.advance()
            orelse = self.parse_block()
        return nodes.While(test, body, orelse, tok.line)

    def parse_for(self):
        tok = self.advance()
        target_tok = self.peek()
        target = self.parse_target_list()
        if not self.at_kw("in"):
            self.error(self.peek(), "expected 'in'")
        self.advance()
        iterable = self.parse_expression()
        if self.at("OP") and self.peek().value == ",":
            self.unsupported(self.peek(), "for 的元组目标", 3)
        body = self.parse_block()
        orelse = []
        if self.at_kw("else"):
            self.advance()
            orelse = self.parse_block()
        return nodes.For(target, iterable, body, orelse, tok.line)

    def parse_target_list(self):
        first = self.parse_target_item()
        if not (self.at("OP") and self.peek().value == ","):
            return first
        items = [first]
        while self.at("OP") and self.peek().value == ",":
            self.advance()
            if self.at_kw("in") or self.at("NEWLINE"):
                break
            items.append(self.parse_target_item())
        return nodes.Tuple(items, getattr(first, "line", 0))

    def parse_target_item(self):
        tok = self.peek()
        if tok.is_op("("):
            self.advance()
            items = []
            while not (self.at("OP") and self.peek().value == ")"):
                items.append(self.parse_target_item())
                if self.at("OP") and self.peek().value == ",":
                    self.advance()
                    continue
                break
            self.expect("OP", ")", "expected ')' in target")
            return nodes.Tuple(items, tok.line)
        if tok.is_op("*"):
            self.advance()
            name = self.expect("NAME", msg="expected name after '*'")
            return nodes.Starred(nodes.Name(name.value, name.line), tok.line)
        if tok.kind != "NAME":
            self.error(tok, "cannot assign to this expression")
        name = self.advance()
        target = nodes.Name(name.value, name.line)
        while self.at("OP") and self.peek().value == "[":
            self.advance()
            index = self.parse_subscript()
            self.expect("OP", "]", "expected ']'")
            target = nodes.Subscript(target, index, tok.line)
        return target

    def parse_def(self):
        tok = self.advance()  # def
        name_tok = self.expect("NAME", msg="expected function name")
        self.expect("OP", "(", "expected '(' after function name")
        params = self.parse_params()
        if self.at("OP") and self.peek().value == "->":
            self.advance()
            self.parse_expression()  # 返回注解暂不参与语义
        body = self.parse_block()
        return nodes.FunctionDef(name_tok.value, params, body, tok.line)

    def parse_params(self):
        params = []
        if self.at("OP") and self.peek().value == ")":
            self.advance()
            return params
        while True:
            tok = self.peek()
            if tok.is_op("*"):
                self.advance()
                if self.at("OP") and self.peek().value == ",":
                    self.unsupported(tok, "仅关键字参数（裸 *）", 3)
                name_tok = self.expect("NAME", msg="expected name after '*'")
                if self.at("OP") and self.peek().value == "=":
                    self.unsupported(self.peek(), "仅关键字参数的默认值", 3)
                if any(p.kind == "vararg" for p in params):
                    self.error(tok, "duplicate *args")
                params.append(nodes.Param(name_tok.value, None, "vararg"))
            elif tok.is_op("**"):
                self.advance()
                name_tok = self.expect("NAME", msg="expected name after '**'")
                params.append(nodes.Param(name_tok.value, None, "kwarg"))
            else:
                name_tok = self.expect("NAME", msg="expected parameter name")
                if self.at("OP") and self.peek().value == ":":
                    self.advance()
                    self.parse_expression()  # 参数注解
                default = None
                if self.at("OP") and self.peek().value == "=":
                    self.advance()
                    default = self.parse_expression()
                params.append(nodes.Param(name_tok.value, default, "pos"))
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                if self.at("OP") and self.peek().value == ")":
                    break
                continue
            break
        self.expect("OP", ")", "expected ')' to close parameters")
        return params

    def parse_return(self):
        tok = self.advance()
        if self.at("NEWLINE") or self.at("EOF") or self.at("DEDENT"):
            if self.at("NEWLINE"):
                self.advance()
            return nodes.Return(None, tok.line)
        if self.at("OP") and self.peek().value == ";":
            self.advance()
            return nodes.Return(None, tok.line)
        value = self.parse_testlist()
        self._end_of_line()
        return nodes.Return(value, tok.line)

    def parse_lambda(self):
        tok = self.advance()  # lambda
        params = []
        while not (self.at("OP") and self.peek().value == ":"):
            ptok = self.peek()
            if ptok.is_op("*"):
                self.advance()
                name = self.expect("NAME", msg="expected name after '*'")
                params.append(nodes.Param(name.value, None, "vararg"))
            elif ptok.is_op("**"):
                self.advance()
                name = self.expect("NAME", msg="expected name after '**'")
                params.append(nodes.Param(name.value, None, "kwarg"))
            else:
                name = self.expect("NAME", msg="expected parameter name")
                default = None
                if self.at("OP") and self.peek().value == "=":
                    self.advance()
                    default = self.parse_expression()
                params.append(nodes.Param(name.value, default, "pos"))
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        self.expect("OP", ":", "expected ':' in lambda")
        body = self.parse_expression()
        return nodes.Lambda(params, body, tok.line)

    def parse_comprehensions(self):
        gens = []
        while self.at_kw("for"):
            self.advance()
            target = self.parse_target_list()
            if not self.at_kw("in"):
                self.error(self.peek(), "expected 'in'")
            self.advance()
            iterable = self.parse_expression(1)
            ifs = []
            while self.at_kw("if"):
                self.advance()
                ifs.append(self.parse_expression())
            gens.append(nodes.Comprehension(target, iterable, ifs))
        if not gens:
            self.error(self.peek(), "expected 'for'")
        return gens

    def build_fstring(self, tok):
        values = []
        for part in tok.literal:
            if part[0] == "text":
                text = part[1]
                if values and isinstance(values[-1], nodes.Constant):
                    values[-1] = nodes.Constant(values[-1].value + text, tok.line)
                else:
                    values.append(nodes.Constant(text, tok.line))
            else:
                _, expr_text, conversion, spec, expr_line = part
                expr = self.parse_fragment(expr_text, expr_line)
                spec_node = None
                if spec is not None:
                    if "{" in spec and "}" in spec:
                        spec_node = self.build_spec(spec, expr_line)
                    else:
                        spec_node = nodes.Constant(spec, expr_line)
                values.append(nodes.FormattedValue(expr, conversion, spec_node, expr_line))
        return nodes.JoinedStr(values, tok.line)

    def build_spec(self, text, line):
        """解析格式说明符，支持 f"{x:>{width}}" 这种嵌套 {}。"""
        values = []
        buffer = []
        index = 0
        length = len(text)
        while index < length:
            ch = text[index]
            if ch == "{":
                if buffer:
                    values.append(nodes.Constant("".join(buffer), line))
                    buffer = []
                depth = 0
                start = index + 1
                cursor = index
                while cursor < length:
                    if text[cursor] == "{":
                        depth += 1
                    elif text[cursor] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    cursor += 1
                inner = text[start:cursor]
                if inner.strip():
                    values.append(nodes.FormattedValue(
                        self.parse_fragment(inner, line), None, None, line))
                index = cursor + 1
                continue
            buffer.append(ch)
            index += 1
        if buffer:
            values.append(nodes.Constant("".join(buffer), line))
        if len(values) == 1 and isinstance(values[0], nodes.Constant):
            return values[0]
        return nodes.JoinedStr(values, line)

    def parse_fragment(self, text, line):
        """把 f-string 里的一段表达式文本解析成语法树。"""
        try:
            tokens = lexer_module.tokenize(text, self.filename)
        except PySyntaxError as err:
            raise PySyntaxError(f"f-string 表达式错误: {err.msg}",
                                self.filename, line, err.col, None) from None
        sub = Parser(tokens, self.filename, text)
        try:
            node = sub.parse_expression()
            sub._skip_newlines()
            if not sub.at("EOF"):
                raise PySyntaxError("f-string 表达式后面有多余内容", self.filename, line, None)
        except PySyntaxError as err:
            raise PySyntaxError(f"f-string 表达式错误: {err.msg}",
                                self.filename, line, err.col, None) from None
        return node

    def parse_testlist(self):
        """逗号分隔的表达式表：a, b 或 1, 2, 3。"""
        first = self.parse_expression()
        if not (self.at("OP") and self.peek().value == ","):
            return first
        items = [first]
        line = getattr(first, "line", self.peek().line)
        while self.at("OP") and self.peek().value == ",":
            self.advance()
            if self.at("NEWLINE") or self.at("EOF") or self.at("DEDENT"):
                break
            if self.at("OP") and self.peek().value in (")", "]", "}", ";", "="):
                break
            items.append(self.parse_expression())
        return nodes.Tuple(items, line)

    def parse_subscript(self):
        if self.at("OP") and self.peek().value == ":":
            return self._slice_rest(None)
        index = self.parse_expression()
        if self.at("OP") and self.peek().value == ":":
            return self._slice_rest(index)
        if index is None:
            self.error(self.peek(), "空下标")
        return index

    def _slice_rest(self, lower):
        self.expect("OP", ":")
        upper = None
        if not (self.at("OP") and self.peek().value in (":", "]")):
            upper = self.parse_expression()
        step = None
        if self.at("OP") and self.peek().value == ":":
            self.advance()
            if not (self.at("OP") and self.peek().value == "]"):
                step = self.parse_expression()
        return nodes.Slice(lower, upper, step)

    def parse_dotted_name(self):
        parts = [self.expect("NAME", msg="expected module name").value]
        while self.at("OP") and self.peek().value == ".":
            self.advance()
            parts.append(self.expect("NAME", msg="expected name after '.'").value)
        return ".".join(parts)

    def parse_import(self):
        tok = self.advance()  # import
        names = []
        while True:
            module = self.parse_dotted_name()
            asname = None
            if self.at_kw("as"):
                self.advance()
                asname = self.expect("NAME", msg="expected name after 'as'").value
            names.append((module, asname))
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        self._end_of_line()
        return nodes.Import(names, tok.line)

    def parse_import_from(self):
        tok = self.advance()  # from
        level = 0
        while True:
            if self.at("OP") and self.peek().value == ".":
                self.advance()
                level += 1
                continue
            if self.at("OP") and self.peek().value == "...":
                self.advance()
                level += 3
                continue
            break
        module = ""
        if not self.at_kw("import"):
            module = self.parse_dotted_name()
        if not self.at_kw("import"):
            self.error(self.peek(), "expected 'import'")
        self.advance()
        if self.at("OP") and self.peek().value == "*":
            self.advance()
            self._end_of_line()
            return nodes.ImportFrom(module, None, tok.line, level)
        names = []
        while True:
            name = self.expect("NAME", msg="expected name to import").value
            asname = None
            if self.at_kw("as"):
                self.advance()
                asname = self.expect("NAME", msg="expected name after 'as'").value
            names.append((name, asname))
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        self._end_of_line()
        return nodes.ImportFrom(module, names, tok.line, level)

    # ------------------------------------------------------------ match/case
    def _looks_like_match(self):
        """match 是软关键字：`match x:` 才算语句，`match = 1` 还是赋值。"""
        tok = self.peek()
        if tok.kind != "NAME" or tok.value != "match":
            return False
        depth = 0
        index = self.pos + 1
        while index < len(self.toks):
            item = self.toks[index]
            if item.is_op("(", "[", "{"):
                depth += 1
            elif item.is_op(")", "]", "}"):
                depth -= 1
            elif depth == 0 and item.is_op("="):
                return False
            elif depth == 0 and item.is_op(":"):
                return True
            elif item.kind in ("NEWLINE", "EOF"):
                return False
            index += 1
        return False

    def parse_match(self):
        tok = self.advance()  # match
        subject = self.parse_testlist()
        self.expect("OP", ":", "expected ':' after match subject")
        self.expect("NEWLINE", msg="match 后面需要换行和缩进")
        if not self.at("INDENT"):
            self.error(self.peek(), "expected an indented block after match")
        self.advance()
        cases = []
        self._skip_newlines()
        while not self.at("DEDENT"):
            ctok = self.peek()
            if not (ctok.kind == "NAME" and ctok.value == "case"):
                self.error(ctok, "match 块里只能写 case")
            self.advance()
            pattern = self.parse_pattern()
            guard = None
            if self.at_kw("if"):
                self.advance()
                guard = self.parse_expression()
            body = self.parse_block()
            cases.append(nodes.Case(pattern, guard, body, ctok.line))
            self._skip_newlines()
        self.advance()  # DEDENT
        if not cases:
            self.error(tok, "match 至少需要一个 case")
        return nodes.Match(subject, cases, tok.line)

    def parse_pattern(self):
        pattern = self.parse_pattern_or()
        if self.at_kw("as"):
            self.advance()
            name = self.expect("NAME", msg="expected name after 'as'")
            return ("as", pattern, name.value)
        return pattern

    def parse_pattern_or(self):
        first = self.parse_pattern_term()
        if not self.at("OP") or self.peek().value != "|":
            return first
        alternatives = [first]
        while self.at("OP") and self.peek().value == "|":
            self.advance()
            alternatives.append(self.parse_pattern_term())
        return ("or", alternatives)

    def parse_pattern_term(self):
        tok = self.peek()
        if tok.kind in ("NUMBER", "STRING"):
            self.advance()
            return ("literal", tok.literal)
        if tok.kind == "KEYWORD" and tok.value in ("True", "False", "None"):
            self.advance()
            return ("literal", {"True": True, "False": False, "None": None}[tok.value])
        if tok.is_op("["):
            self.advance()
            items, rest = [], None
            while not (self.at("OP") and self.peek().value == "]"):
                if self.at("OP") and self.peek().value == "*":
                    star = self.advance()
                    name = self.expect("NAME", msg="expected name after '*'")
                    rest = name.value
                else:
                    items.append(self.parse_pattern())
                if self.at("OP") and self.peek().value == ",":
                    self.advance()
                    continue
                break
            self.expect("OP", "]", "expected ']'")
            return ("seq", items, rest)
        if tok.is_op("("):
            self.advance()
            if self.at("OP") and self.peek().value == ")":
                self.advance()
                return ("seq", [], None)
            first = self.parse_pattern()
            if self.at("OP") and self.peek().value == ")":
                self.advance()
                return first
            items = [first]
            rest = None
            while self.at("OP") and self.peek().value == ",":
                self.advance()
                if self.at("OP") and self.peek().value == ")":
                    break
                if self.at("OP") and self.peek().value == "*":
                    self.advance()
                    name = self.expect("NAME", msg="expected name after '*'")
                    rest = name.value
                else:
                    items.append(self.parse_pattern())
            self.expect("OP", ")", "expected ')'")
            return ("seq", items, rest)
        if tok.is_op("{"):
            self.advance()
            pairs = []
            rest = None
            while not (self.at("OP") and self.peek().value == "}"):
                if self.at("OP") and self.peek().value == "**":
                    self.advance()
                    name = self.expect("NAME", msg="expected name after '**'")
                    rest = name.value
                else:
                    key_tok = self.peek()
                    if key_tok.kind not in ("STRING", "NUMBER"):
                        self.error(key_tok, "映射模式的键必须是字面量")
                    self.advance()
                    self.expect("OP", ":", "expected ':' in mapping pattern")
                    pairs.append((key_tok.literal, self.parse_pattern()))
                if self.at("OP") and self.peek().value == ",":
                    self.advance()
                    continue
                break
            self.expect("OP", "}", "expected '}'")
            return ("map", pairs, rest)
        if tok.kind == "NAME":
            self.advance()
            name = tok.value
            path = [name]
            while self.at("OP") and self.peek().value == ".":
                self.advance()
                path.append(self.expect("NAME", msg="expected name after '.'").value)
            if self.at("OP") and self.peek().value == "(":
                self.advance()
                positional = []
                keywords = {}
                while not (self.at("OP") and self.peek().value == ")"):
                    if self.at("NAME") and self.peek(1).is_op("="):
                        key_tok = self.advance()
                        self.advance()
                        keywords[key_tok.value] = self.parse_pattern()
                    else:
                        positional.append(self.parse_pattern())
                    if self.at("OP") and self.peek().value == ",":
                        self.advance()
                        continue
                    break
                self.expect("OP", ")", "expected ')'")
                return ("class", ".".join(path), positional, keywords)
            if len(path) > 1:
                return ("value", ".".join(path))
            if name == "_":
                return ("wildcard",)
            return ("capture", name)
        self.error(tok, "无法识别的模式")

    def parse_try(self):
        tok = self.advance()  # try
        body = self.parse_block()
        handlers = []
        orelse = []
        finalbody = []
        while self.at_kw("except"):
            htok = self.advance()
            htype = None
            name = None
            if not (self.at("OP") and self.peek().value == ":"):
                htype = self.parse_expression()
                if self.at_kw("as"):
                    self.advance()
                    name = self.expect("NAME", msg="expected name after 'as'").value
            elif self.at_kw("as"):
                self.unsupported(self.peek(), "无类型的 except as", 5)
            hbody = self.parse_block()
            handlers.append(nodes.ExceptHandler(htype, name, hbody, htok.line))
        if self.at_kw("else"):
            self.advance()
            orelse = self.parse_block()
        if self.at_kw("finally"):
            self.advance()
            finalbody = self.parse_block()
        if not handlers and not finalbody:
            self.error(tok, "try 后面必须有 except 或 finally")
        return nodes.Try(body, handlers, orelse, finalbody, tok.line)

    def parse_raise(self):
        tok = self.advance()  # raise
        if self.at("NEWLINE") or self.at("EOF") or self.at("DEDENT"):
            if self.at("NEWLINE"):
                self.advance()
            return nodes.Raise(None, tok.line)
        value = self.parse_expression()
        cause = None
        if self.at_kw("from"):
            self.advance()
            cause = self.parse_expression()
        self._end_of_line()
        return nodes.Raise(value, tok.line, cause)

    def parse_assert(self):
        tok = self.advance()  # assert
        test = self.parse_expression()
        message = None
        if self.at("OP") and self.peek().value == ",":
            self.advance()
            message = self.parse_expression()
        self._end_of_line()
        return nodes.Assert(test, message, tok.line)

    def parse_async(self):
        tok = self.advance()  # async
        if self.at_kw("def"):
            node = self.parse_def()
            node.is_async = True
            return node
        if self.at_kw("for"):
            node = self.parse_for()
            node.is_async = True
            return node
        if self.at_kw("with"):
            node = self.parse_with()
            node.is_async = True
            return node
        self.error(tok, "async 后面只能是 def / for / with")

    def parse_class(self):
        tok = self.advance()  # class
        name = self.expect("NAME", msg="expected class name")
        bases = []
        metaclass = None
        if self.at("OP") and self.peek().value == "(":
            self.advance()
            if not (self.at("OP") and self.peek().value == ")"):
                while True:
                    if self.at("NAME") and self.peek(1).is_op("="):
                        if self.peek().value == "metaclass":
                            self.advance()
                            self.advance()
                            metaclass = self.parse_expression()
                        else:
                            self.unsupported(self.peek(), "类定义里的关键字参数", 6)
                    else:
                        bases.append(self.parse_expression())
                    if self.at("OP") and self.peek().value == ",":
                        self.advance()
                        if self.at("OP") and self.peek().value == ")":
                            break
                        continue
                    break
            self.expect("OP", ")", "expected ')' after class bases")
        body = self.parse_block()
        return nodes.ClassDef(name.value, bases, body, tok.line, (), metaclass)

    def parse_with(self):
        tok = self.advance()  # with
        items = []
        while True:
            context = self.parse_expression()
            target = None
            if self.at_kw("as"):
                self.advance()
                target = self.parse_target_item()
            items.append(nodes.WithItem(context, target))
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        body = self.parse_block()
        return nodes.With(items, body, tok.line)

    def parse_global(self):
        tok = self.advance()
        names = []
        while True:
            names.append(self.expect("NAME", msg="expected name after 'global'").value)
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        self._end_of_line()
        return nodes.Global(names, tok.line)

    def parse_nonlocal(self):
        tok = self.advance()
        names = []
        while True:
            names.append(self.expect("NAME", msg="expected name after 'nonlocal'").value)
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                continue
            break
        self._end_of_line()
        return nodes.Nonlocal(names, tok.line)

    def parse_del(self):
        tok = self.advance()
        targets = []
        while True:
            targets.append(self.parse_expression())
            if self.at("OP") and self.peek().value == ",":
                self.advance()
                if self.at("NEWLINE") or self.at("EOF") or self.at("DEDENT"):
                    break
                continue
            break
        self._end_of_line()
        return nodes.Delete(targets, tok.line)

    # ------------------------------------------------------------ 表达式
    def parse_expression(self, min_prec=0):
        left = self.parse_unary()
        while True:
            tok = self.peek()
            op = self._binary_op(tok)
            if op is None:
                break
            prec = BIN_PREC[op]
            if prec < min_prec:
                break
            if op in ("is not", "not in"):
                self.advance()
                self.advance()
            else:
                self.advance()

            if op in COMPARE_OPS:
                ops = [op]
                comparators = [self.parse_expression(5)]
                while True:
                    nxt = self._binary_op(self.peek())
                    if nxt not in COMPARE_OPS:
                        break
                    if nxt in ("is not", "not in"):
                        self.advance()
                    self.advance()
                    ops.append(nxt)
                    comparators.append(self.parse_expression(5))
                left = nodes.Compare(left, ops, comparators, tok.line)
                continue

            if op == "**":
                right = self.parse_expression(prec)  # 右结合
            else:
                right = self.parse_expression(prec + 1)
            if op in ("and", "or"):
                if isinstance(left, nodes.BoolOp) and left.op == op:
                    left.values.append(right)
                else:
                    left = nodes.BoolOp(op, [left, right], tok.line)
            else:
                left = nodes.BinOp(BINOP_NAMES[op], left, right, tok.line)

        # 条件表达式：a if cond else b（优先级最低，右结合）
        if min_prec == 0 and self.at_kw("if"):
            self.advance()
            cond = self.parse_expression(0)
            if not self.at_kw("else"):
                self.error(self.peek(), "条件表达式缺少 'else'")
            self.advance()
            orelse = self.parse_expression(0)
            return nodes.IfExp(left, cond, orelse, getattr(left, "line", 0))
        return left

    def _binary_op(self, tok):
        if tok.kind == "KEYWORD":
            if tok.value in ("and", "or", "in"):
                return tok.value
            if tok.value == "is":
                if self.peek(1).is_kw("not"):
                    return "is not"
                return "is"
            if tok.value == "not" and self.peek(1).is_kw("in"):
                return "not in"
            return None
        if tok.kind == "OP" and tok.value in BIN_PREC:
            return tok.value
        return None

    def parse_unary(self):
        tok = self.peek()
        if tok.is_kw("yield"):
            self.advance()
            if self.at("NEWLINE") or self.at("EOF") or self.at("DEDENT"):
                value = None
            elif self.at_kw("from"):
                self.advance()
                return nodes.YieldFrom(self.parse_expression(), tok.line)
            else:
                value = self.parse_expression()
            return nodes.Yield(value, tok.line)
        if tok.is_kw("await"):
            self.advance()
            return nodes.Await(self.parse_unary(), tok.line)
        if tok.is_kw("lambda"):
            return self.parse_lambda()
        if tok.is_op("-", "+", "~"):
            self.advance()
            operand = self.parse_expression(11)
            return nodes.UnaryOp(UNARY_NAMES[tok.value], operand, tok.line)
        if tok.is_kw("not"):
            self.advance()
            operand = self.parse_expression(3)
            return nodes.UnaryOp("not", operand, tok.line)
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while True:
            tok = self.peek()
            if tok.is_op("("):
                self.advance()
                args, kwargs = self.parse_args()
                node = nodes.Call(node, args, kwargs, tok.line)
                continue
            if tok.is_op("."):
                self.advance()
                name = self.expect("NAME", msg="expected attribute name after '.'")
                node = nodes.Attribute(node, name.value, tok.line)
                continue
            if tok.is_op("["):
                self.advance()
                index = self.parse_subscript()
                self.expect("OP", "]", "expected ']'")
                node = nodes.Subscript(node, index, tok.line)
                continue
            break
        return node

    def parse_args(self):
        args, kwargs = [], []
        if self.at("OP") and self.peek().value == ")":
            self.advance()
            return args, kwargs
        while True:
            tok = self.peek()
            if tok.is_op("*"):
                self.advance()
                args.append(nodes.Starred(self.parse_expression(), tok.line))
                tok = self.peek()
                if tok.is_op(","):
                    self.advance()
                    if self.at("OP") and self.peek().value == ")":
                        break
                    continue
                break
            if tok.is_op("**"):
                self.advance()
                kwargs.append((None, self.parse_expression()))
                tok = self.peek()
                if tok.is_op(","):
                    self.advance()
                    if self.at("OP") and self.peek().value == ")":
                        break
                    continue
                break
            name_tok = None
            if tok.kind == "NAME" and self.peek(1).is_op("="):
                name_tok = self.advance()
                self.advance()  # '='
            value = self.parse_expression()
            if self.at_kw("for"):
                gens = self.parse_comprehensions()
                value = nodes.GeneratorExp(value, gens, getattr(value, "line", tok.line))
            if name_tok is not None:
                kwargs.append((name_tok.value, value))
            elif kwargs:
                self.error(tok, "positional argument follows keyword argument")
            else:
                args.append(value)
            tok = self.peek()
            if tok.is_op(","):
                self.advance()
                if self.at("OP") and self.peek().value == ")":
                    break
                continue
            break
        self.expect("OP", ")", "expected ')' to close call")
        return args, kwargs

    def parse_primary(self):
        tok = self.peek()
        if tok.is_op("("):
            self.advance()
            if self.at("OP") and self.peek().value == ")":
                self.advance()
                return nodes.Tuple([], tok.line)
            first = self.parse_expression()
            if self.at("OP") and self.peek().value == ",":
                items = [first]
                while self.at("OP") and self.peek().value == ",":
                    self.advance()
                    if self.at("OP") and self.peek().value == ")":
                        break
                    items.append(self.parse_expression())
                self.expect("OP", ")", "expected ')'")
                return nodes.Tuple(items, tok.line)
            if self.at_kw("for"):
                gens = self.parse_comprehensions()
                self.expect("OP", ")", "expected ')'")
                return nodes.GeneratorExp(first, gens, tok.line)
            self.expect("OP", ")", "expected ')'")
            return first
        if tok.is_op("["):
            self.advance()
            if self.at("OP") and self.peek().value == "]":
                self.advance()
                return nodes.List([], tok.line)
            first = self.parse_expression()
            if self.at_kw("for"):
                gens = self.parse_comprehensions()
                self.expect("OP", "]", "expected ']'")
                return nodes.ListComp(first, gens, tok.line)
            items = [first]
            while self.at("OP") and self.peek().value == ",":
                self.advance()
                if self.at("OP") and self.peek().value == "]":
                    break
                items.append(self.parse_expression())
            self.expect("OP", "]", "expected ']'")
            return nodes.List(items, tok.line)
        if tok.is_op("{"):
            self.advance()
            if self.at("OP") and self.peek().value == "}":
                self.advance()
                return nodes.Dict([], [], tok.line)
            if self.at("OP") and self.peek().value == "**":
                self.advance()
                value = self.parse_expression()
                dictnode = nodes.Dict([None], [value], tok.line)
                while self.at("OP") and self.peek().value == ",":
                    self.advance()
                    if self.at("OP") and self.peek().value == "}":
                        break
                    if self.at("OP") and self.peek().value == "**":
                        self.advance()
                        dictnode.keys.append(None)
                        dictnode.values.append(self.parse_expression())
                        continue
                    dictnode.keys.append(self.parse_expression())
                    self.expect("OP", ":", "expected ':' in dict literal")
                    dictnode.values.append(self.parse_expression())
                self.expect("OP", "}", "expected '}'")
                return dictnode
            first = self.parse_expression()
            if self.at("OP") and self.peek().value == ":":
                self.advance()
                value = self.parse_expression()
                if self.at_kw("for"):
                    gens = self.parse_comprehensions()
                    self.expect("OP", "}", "expected '}'")
                    return nodes.DictComp(first, value, gens, tok.line)
                keys = [first]
                values = [value]
                while self.at("OP") and self.peek().value == ",":
                    self.advance()
                    if self.at("OP") and self.peek().value == "}":
                        break
                    keys.append(self.parse_expression())
                    self.expect("OP", ":", "expected ':' in dict literal")
                    values.append(self.parse_expression())
                self.expect("OP", "}", "expected '}'")
                return nodes.Dict(keys, values, tok.line)
            if self.at_kw("for"):
                gens = self.parse_comprehensions()
                self.expect("OP", "}", "expected '}'")
                return nodes.SetComp(first, gens, tok.line)
            items = [first]
            while self.at("OP") and self.peek().value == ",":
                self.advance()
                if self.at("OP") and self.peek().value == "}":
                    break
                items.append(self.parse_expression())
            self.expect("OP", "}", "expected '}'")
            return nodes.Set(items, tok.line)
        if tok.kind == "FSTRING":
            self.advance()
            return self.build_fstring(tok)
        if tok.kind == "NUMBER" or tok.kind == "STRING":
            self.advance()
            if tok.kind == "STRING":
                text = tok.literal
                # 相邻字符串自动拼接："a" "b" == "ab"
                while self.at("STRING"):
                    text += self.advance().literal
                return nodes.Constant(text, tok.line)
            return nodes.Constant(tok.literal, tok.line)
        if tok.kind == "NAME":
            self.advance()
            return nodes.Name(tok.value, tok.line)
        if tok.kind == "KEYWORD" and tok.value in ("True", "False", "None"):
            self.advance()
            return nodes.Constant({"True": True, "False": False, "None": None}[tok.value], tok.line)
        if tok.is_op("*"):
            self.advance()
            return nodes.Starred(self.parse_unary(), tok.line)
        if tok.kind == "KEYWORD":
            hint = NODE_HINT.get(tok.value)
            if hint:
                self.unsupported(tok, f"'{tok.value}'", hint)
        if tok.kind == "NEWLINE":
            self.error(tok, "unexpected end of input")
        self.error(tok, "invalid syntax")


def parse(tokens, filename="<string>", source=""):
    return Parser(tokens, filename, source).parse_module()
