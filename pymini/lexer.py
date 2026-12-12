"""把源码切成词法单元。

负责的事：
- 缩进（INDENT / DEDENT）与空行、注释
- 隐式续行（括号里可以换行）与显式续行（行尾反斜杠）
- 数字（十进制 / 0x / 0o / 0b / 下划线 / 浮点 / 科学计数 / 虚数）
- 字符串（单引号、双引号、三引号、r 前缀、全部常用转义）
- 运算符（最长匹配）
- 关键字与名字

f-string、b"" 字节串还没做，遇到会直接报"计划在节点 X"。
"""

from __future__ import annotations

import re

from .errors import PySyntaxError, UnsupportedFeature, line_of
from .tokens import KEYWORDS, Token

# 最长匹配：先试 3 字符，再 2 字符，再 1 字符
OPERATORS = sorted(
    {
        "**=", "//=", ">>=", "<<=", "...", "->", ":=", "!=", "==", "<=", ">=",
        "<<", ">>", "**", "//", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "@=",
        "+", "-", "*", "/", "%", "@", "&", "|", "^", "~", "<", ">", "=",
        "(", ")", "[", "]", "{", "}", ",", ":", ".", ";",
    },
    key=len,
    reverse=True,
)

NAME_RE = re.compile(r"[^\W\d]\w*", re.UNICODE)
HEX_RE = re.compile(r"0[xX][0-9a-fA-F_]+")
OCT_RE = re.compile(r"0[oO][0-7_]+")
BIN_RE = re.compile(r"0[bB][01_]+")
# 1 / 1. / 1.5 / .5 / 1e3 / 1.5e-3 / 1_000
FLOAT_RE = re.compile(r"(\d[\d_]*(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
INT_RE = re.compile(r"\d[\d_]*")

SIMPLE_ESCAPES = {
    "\\": "\\", "'": "'", '"': '"', "n": "\n", "t": "\t", "r": "\r",
    "b": "\b", "f": "\f", "v": "\v", "a": "\a", "0": "\0", "\n": "",
}


class Lexer:
    def __init__(self, source, filename="<string>"):
        if source.startswith("\ufeff"):  # UTF-8 BOM
            source = source[1:]
        self.src = source
        self.filename = filename
        self.n = len(source)
        self.i = 0
        self.line = 1
        self.line_start = 0
        self.lines = source.splitlines()
        self.tokens = []
        self.indents = [0]
        self.indent_mode = None  # "space" / "tab"
        self.brackets = []  # 未闭合的 ( [ {
        self.at_line_start = True

    # ------------------------------------------------------------ 小工具
    def _col(self):
        return self.i - self.line_start + 1

    def _error(self, msg, line=None, col=None):
        line = line if line is not None else self.line
        col = col if col is not None else self._col()
        raise PySyntaxError(msg, self.filename, line, col, line_of(self.src, line))

    def _advance(self, count=1):
        """吃掉 count 个字符，顺便维护行号。"""
        for _ in range(count):
            if self.i >= self.n:
                return
            ch = self.src[self.i]
            self.i += 1
            if ch == "\n":
                self.line += 1
                self.line_start = self.i

    def _emit(self, kind, value, line=None, col=None, literal=None):
        self.tokens.append(
            Token(kind, value, self.line if line is None else line,
                  self._col() if col is None else col, literal)
        )

    # ------------------------------------------------------------ 主循环
    def tokenize(self):
        while True:
            if self.i >= self.n:
                break
            if self.at_line_start and not self.brackets:
                if not self._skip_blank_lines():
                    break
                self._handle_indentation()

            ch = self.src[self.i]

            if ch in " \t\f":
                self._advance()
                continue
            if ch == "#":
                while self.i < self.n and self.src[self.i] not in "\r\n":
                    self._advance()
                continue
            if ch == "\\" and self.i + 1 < self.n and self.src[self.i + 1] in "\r\n":
                self._advance(2)  # 显式续行：不产生 NEWLINE
                self.at_line_start = False
                continue
            if ch in "\r\n":
                self._newline()
                continue

            self.at_line_start = False

            # 字符串前缀：r"" / R'' 之类
            pref = self._string_prefix()
            if pref is not None:
                letters, quote = pref
                if "f" in letters:
                    self._fstring(letters, quote)
                else:
                    self._string(letters, quote)
                continue
            if ch in "'\"":
                self._string("", ch)
                continue
            if ch.isdigit() or (ch == "." and self.i + 1 < self.n and self.src[self.i + 1].isdigit()):
                self._number()
                continue

            m = NAME_RE.match(self.src, self.i)
            if m:
                word = m.group(0)
                col = self._col()
                self._advance(len(word))
                if word in KEYWORDS:
                    self._emit("KEYWORD", word, col=col)
                else:
                    self._emit("NAME", word, col=col)
                continue

            op = self._operator()
            if op is not None:
                col = self._col()
                self._advance(len(op))
                self._emit("OP", op, col=col)
                if op in "([{":
                    self.brackets.append(op)
                elif op in ")]}":
                    opening = {")": "(", "]": "[", "}": "{"}[op]
                    if not self.brackets or self.brackets[-1] != opening:
                        self._error(f"unmatched '{op}'")
                    self.brackets.pop()
                continue

            self._error(f"invalid character {ch!r}")

        # 收尾：补 NEWLINE、补齐 DEDENT、EOF
        if self.tokens and self.tokens[-1].kind != "NEWLINE":
            self._emit("NEWLINE", "", line=self.line, col=self._col())
        if self.brackets:
            self._error(f"'{self.brackets[-1]}' was never closed")
        while len(self.indents) > 1:
            self.indents.pop()
            self._emit("DEDENT", "", line=self.line, col=self._col())
        self._emit("EOF", "", line=self.line, col=self._col())
        return self.tokens

    # ------------------------------------------------------------ 行首处理
    def _skip_blank_lines(self):
        """跳过空行与纯注释行；返回 False 表示已到文件尾。"""
        while True:
            start = self.i
            j = start
            while j < self.n and self.src[j] in " \t\f":
                j += 1
            if j >= self.n:
                self.i = j
                self._advance(0)
                return False
            if self.src[j] in "\r\n" or self.src[j] == "#":
                # 吃掉这一整行
                while self.i < self.n and self.src[self.i] not in "\r\n":
                    self._advance()
                if self.i < self.n:
                    self._advance(2 if self.src[self.i] == "\r" else 1)
                continue
            return True

    def _handle_indentation(self):
        start_line = self.line
        width = 0
        saw_space = saw_tab = False
        while self.i < self.n and self.src[self.i] in " \t\f":
            ch = self.src[self.i]
            if ch == " ":
                saw_space = True
                width += 1
            elif ch == "\t":
                saw_tab = True
                width = (width // 8 + 1) * 8
            self._advance()
        if saw_space and saw_tab:
            self._error("inconsistent use of tabs and spaces in indentation",
                        line=start_line, col=1)
        if width and not saw_tab:
            self.indent_mode = self.indent_mode or "space"
        elif width and saw_tab:
            self.indent_mode = self.indent_mode or "tab"

        top = self.indents[-1]
        if width > top:
            self.indents.append(width)
            self._emit("INDENT", "", line=start_line, col=1)
        elif width < top:
            while len(self.indents) > 1 and width < self.indents[-1]:
                self.indents.pop()
                self._emit("DEDENT", "", line=start_line, col=1)
            if width != self.indents[-1]:
                self._error("unindent does not match any outer indentation level",
                            line=start_line, col=1)

    def _newline(self):
        line = self.line
        col = self._col()
        if self.src[self.i] == "\r":
            self._advance(2 if self.i + 1 < self.n and self.src[self.i + 1] == "\n" else 1)
        else:
            self._advance()
        self.at_line_start = True
        if self.brackets:
            return  # 括号里的换行不算语句结束
        if self.tokens and self.tokens[-1].kind not in ("NEWLINE", "INDENT"):
            self._emit("NEWLINE", "", line=line, col=col)

    def _operator(self):
        for op in OPERATORS:
            if self.src.startswith(op, self.i):
                return op
        return None

    # ------------------------------------------------------------ 数字
    def _number(self):
        start = self.i
        col = self._col()
        rest = self.src[start:]
        end = None
        value = None

        for rx, base in ((HEX_RE, 16), (OCT_RE, 8), (BIN_RE, 2)):
            m = rx.match(rest)
            if m:
                text = m.group(0)
                if text.endswith("_"):
                    self._error("invalid decimal literal", col=col + len(text) - 1)
                value = int(text.replace("_", ""), base)
                end = len(text)
                break

        if end is None:
            m = FLOAT_RE.match(rest)
            if not m or not m.group(0):
                self._error("invalid number")
            text = m.group(0)
            end = len(text)
            body = text.replace("_", "")
            try:
                if "." in body or "e" in body or "E" in body:
                    value = float(body)
                else:
                    value = int(body)
            except ValueError:
                self._error("invalid decimal literal", col=col)

        # 虚数：1j / 1.5j
        if self.i + end < self.n and self.src[self.i + end] in "jJ":
            end += 1
            try:
                value = complex(0, float(str(value)))
            except ValueError:
                self._error("invalid imaginary literal", col=col)

        # 数字后面紧跟名字：123abc 是错的
        after = self.i + end
        if after < self.n and (self.src[after].isalnum() or self.src[after] == "_"):
            self._error("invalid decimal literal", col=col + end)

        text = self.src[self.i:after]
        self._advance(end)
        self._emit("NUMBER", text, col=col, literal=value)

    # ------------------------------------------------------------ f-string
    def _take_escape(self):
        """处理一个转义序列（调用前 src[i] 是反斜杠）。"""
        nxt = self.src[self.i + 1] if self.i + 1 < self.n else ""
        if nxt in SIMPLE_ESCAPES:
            self._advance(2)
            return SIMPLE_ESCAPES[nxt]
        if nxt == "x":
            digits = self.src[self.i + 2:self.i + 4]
            if not re.fullmatch(r"[0-9a-fA-F]{2}", digits):
                self._error("invalid \\x escape")
            self._advance(4)
            return chr(int(digits, 16))
        if nxt in "uU":
            size = 4 if nxt == "u" else 8
            digits = self.src[self.i + 2:self.i + 2 + size]
            if not re.fullmatch(r"[0-9a-fA-F]{%d}" % size, digits):
                self._error("invalid \\%s escape" % nxt)
            self._advance(2 + size)
            return chr(int(digits, 16))
        if nxt and nxt in "01234567":
            digits = ""
            k = self.i + 1
            while k < self.n and len(digits) < 3 and self.src[k] in "01234567":
                digits += self.src[k]
                k += 1
            self._advance(1 + len(digits))
            return chr(int(digits, 8))
        self._advance(2)
        return "\\" + nxt

    def _scan_fstring_expr(self):
        """从 { 之后扫到配对的 }，返回中间文本（引号里的花括号不算）。"""
        start = self.i
        depth = 0
        while self.i < self.n:
            ch = self.src[self.i]
            if ch in "'\"":
                quote = ch
                self._advance()
                while self.i < self.n and self.src[self.i] != quote:
                    if self.src[self.i] == "\\":
                        self._advance(2)
                        continue
                    self._advance()
                self._advance()  # 收尾引号
                continue
            if ch in "([{":
                depth += 1
                self._advance()
                continue
            if ch in ")]":
                depth -= 1
                self._advance()
                continue
            if ch == "}":
                if depth == 0:
                    text = self.src[start:self.i]
                    self._advance()
                    return text
                depth -= 1
                self._advance()
                continue
            self._advance()
        self._error("f-string 里缺少 '}'")

    def _split_fstring_expr(self, text):
        """把 {expr!r:spec} 拆成 (expr, conversion, spec)。"""
        depth = 0
        in_str = None
        i = 0
        while i < len(text):
            ch = text[i]
            if in_str is not None:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch in "'\"":
                in_str = ch
            elif ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif depth == 0 and ch == "!" and i + 1 < len(text) and text[i + 1] in "rsa":
                conversion = text[i + 1]
                rest = text[i + 2:]
                if rest.startswith(":"):
                    return text[:i], conversion, rest[1:]
                return text[:i], conversion, None
            elif depth == 0 and ch == ":":
                return text[:i], None, text[i + 1:]
            i += 1
        return text, None, None

    def _fstring(self, prefix, quote_char):
        col = self._col()
        start_line = self.line
        self._advance(len(prefix))
        quote = self.src[self.i]
        triple = self.src.startswith(quote * 3, self.i)
        self._advance(3 if triple else 1)

        parts = []
        buf = []
        terminated = False
        while self.i < self.n:
            if triple:
                if self.src.startswith(quote * 3, self.i):
                    self._advance(3)
                    terminated = True
                    break
            else:
                if self.src[self.i] == quote:
                    self._advance()
                    terminated = True
                    break
                if self.src[self.i] in "\r\n":
                    self._error("unterminated f-string", line=start_line, col=col)

            ch = self.src[self.i]
            if ch == "{":
                if self.src.startswith("{{", self.i):
                    self._advance(2)
                    buf.append("{")
                    continue
                self._advance()
                expr_line = self.line
                text = self._scan_fstring_expr()
                expr_text, conversion, spec = self._split_fstring_expr(text)
                stripped = expr_text.rstrip()
                if stripped.endswith("=") and not stripped.endswith(
                        ("==", "!=", "<=", ">=", ":=")):
                    # f"{x=}"：把 "x=" 原样输出，再输出 repr(x)
                    head = stripped
                    body = head[:-1]
                    if not body.strip():
                        self._error("f-string 里是空的表达式")
                    if buf:
                        parts.append(("text", "".join(buf)))
                        buf = []
                    parts.append(("text", head))
                    parts.append(("expr", body, conversion or "r", spec, expr_line))
                    continue
                if not expr_text.strip():
                    self._error("f-string 里是空的表达式")
                if buf:
                    parts.append(("text", "".join(buf)))
                    buf = []
                parts.append(("expr", expr_text, conversion, spec, expr_line))
                continue
            if ch == "}":
                if self.src.startswith("}}", self.i):
                    self._advance(2)
                    buf.append("}")
                    continue
                self._error("f-string: single '}' is not allowed")
            if ch == "\\" and prefix != "r":
                buf.append(self._take_escape())
                continue
            if ch in "\r\n":
                if ch == "\r" and self.i + 1 < self.n and self.src[self.i + 1] == "\n":
                    self._advance(2)
                else:
                    self._advance()
                buf.append("\n")
                continue
            buf.append(ch)
            self._advance()

        if not terminated:
            self._error("unterminated f-string literal", line=start_line, col=col)
        if buf:
            parts.append(("text", "".join(buf)))
        self._emit("FSTRING", "", col=col, literal=parts)

    # ------------------------------------------------------------ 字符串
    def _string_prefix(self):
        """识别 r'x' 这种前缀，返回 (prefix, quote) 或 None。"""
        if self.src[self.i] not in "rRuUbBfF":
            return None
        j = self.i
        letters = ""
        while j < self.n and self.src[j] in "rRuUbBfF" and len(letters) < 3:
            letters += self.src[j]
            j += 1
        if j >= self.n or self.src[j] not in "'\"":
            return None
        if "b" in letters.lower() and "f" in letters.lower():
            self._error("bf/br 组合暂不支持")
        if len(set(letters.lower())) > 1 or len(letters) > 2:
            self._error("invalid string prefix")
        return letters.lower(), self.src[j]

    def _string(self, prefix, quote_char):
        col = self._col()
        start_line = self.line
        self._advance(len(prefix))
        quote = self.src[self.i]
        triple = self.src.startswith(quote * 3, self.i)
        self._advance(3 if triple else 1)

        chars = []
        terminated = False
        while self.i < self.n:
            ch = self.src[self.i]
            if triple:
                if self.src.startswith(quote * 3, self.i):
                    self._advance(3)
                    terminated = True
                    break
            else:
                if ch == quote:
                    self._advance()
                    terminated = True
                    break
                if ch in "\r\n":
                    self._error("unterminated string literal", line=start_line, col=col)
            if ch == "\\" and not (prefix == "r"):
                nxt = self.src[self.i + 1] if self.i + 1 < self.n else ""
                if nxt in SIMPLE_ESCAPES:
                    chars.append(SIMPLE_ESCAPES[nxt])
                    self._advance(2)
                    continue
                if nxt == "x":
                    digits = self.src[self.i + 2:self.i + 4]
                    if not re.fullmatch(r"[0-9a-fA-F]{2}", digits):
                        self._error("invalid \\x escape")
                    chars.append(chr(int(digits, 16)))
                    self._advance(4)
                    continue
                if nxt in "uU":
                    size = 4 if nxt == "u" else 8
                    digits = self.src[self.i + 2:self.i + 2 + size]
                    if not re.fullmatch(r"[0-9a-fA-F]{%d}" % size, digits):
                        self._error(f"invalid \\{nxt} escape")
                    chars.append(chr(int(digits, 16)))
                    self._advance(2 + size)
                    continue
                if nxt and nxt in "01234567":
                    digits = ""
                    k = self.i + 1
                    while k < self.n and len(digits) < 3 and self.src[k] in "01234567":
                        digits += self.src[k]
                        k += 1
                    chars.append(chr(int(digits, 8)))
                    self._advance(1 + len(digits))
                    continue
                # 未知转义：保留反斜杠（和 CPython 一样不算错）
                chars.append("\\")
                chars.append(nxt)
                self._advance(2)
                continue
            if ch in "\r\n":
                # 三引号里的换行：统一成 \n
                if ch == "\r" and self.i + 1 < self.n and self.src[self.i + 1] == "\n":
                    self._advance(2)
                else:
                    self._advance()
                chars.append("\n")
                continue
            chars.append(ch)
            self._advance()

        if not terminated:
            self._error("unterminated triple-quoted string literal" if triple
                        else "unterminated string literal", line=start_line, col=col)

        text = "".join(chars)
        if "b" in prefix:
            try:
                literal = text.encode("latin-1")
            except UnicodeEncodeError:
                self._error("bytes 只能包含 ASCII 字符或用转义写")
            self._emit("STRING", text, col=col, literal=literal)
            return
        self._emit("STRING", text, col=col, literal=text)


def tokenize(source, filename="<string>"):
    return Lexer(source, filename).tokenize()
