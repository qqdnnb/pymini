"""help() 的实现：给内建函数、类、实例、函数、模块和关键字写说明。

说明文字是手写的（不依赖宿主 inspect），这样在手机上也能离线查。
"""

from __future__ import annotations

from . import values

GENERAL = """pymini 帮助

用法：
  help()            显示这段帮助
  help(对象)        查看内建函数、类、实例、函数、模块的说明
  help("for")       查看关键字说明

例：
  help(print)
  help(str)
  help("try")
"""

KEYWORD_DOCS = {
    "if": "if 条件:\n    语句\nelif 别的条件:\n    语句\nelse:\n    语句",
    "for": "for 目标 in 可迭代对象:\n    循环体\n可选 else: 循环正常结束时执行",
    "while": "while 条件:\n    循环体\n可选 else: 条件变假退出时执行",
    "def": "def 名字(参数):\n    函数体\n参数支持默认值、*args、**kwargs",
    "class": "class 名字(基类):\n    类体\n支持多继承（C3 MRO）与 @property/@classmethod/@staticmethod",
    "return": "return [值]\n从函数返回；没有值等于返回 None",
    "yield": "yield 值\n把函数变成生成器，每次 next() 从这里继续",
    "try": "try:\n    语句\nexcept 异常类型 [as 名字]:\n    处理\nelse:\n    没出错时\nfinally:\n    总会执行",
    "raise": "raise 异常类(消息) | raise 异常实例 | raise  （重抛当前异常）",
    "with": "with 表达式 [as 目标]:\n    块体\n进入时调 __enter__，离开时调 __exit__",
    "import": "import 模块\nfrom 模块 import 名字 [as 别名]\nfrom 模块 import *",
    "lambda": "lambda 参数: 表达式\n创建一个匿名函数",
    "assert": "assert 条件 [, 消息]\n条件为假时抛 AssertionError",
    "global": "global 名字\n在函数里声明要给模块级变量赋值",
    "nonlocal": "nonlocal 名字\n在嵌套函数里给外层函数的变量赋值",
    "del": "del 名字 | del 容器[下标]\n删除变量或容器元素",
    "async": "async/await 在 pymini 中暂未实现",
}

BUILTIN_DOCS = {
    "print": ("print(*args, sep=' ', end='\\n', file=None)", "把参数按 sep 连接、以 end 结尾写到 file。"),
    "len": ("len(对象)", "返回长度：字符串、列表、元组、字典、集合或实现了 __len__ 的对象。"),
    "range": ("range(stop) / range(start, stop) / range(start, stop, step)", "生成整数序列（惰性，可迭代）。"),
    "str": ("str(对象)", "转成字符串；对自定义对象会调用 __str__。"),
    "repr": ("repr(对象)", "转成给开发者看的字符串；自定义对象会调用 __repr__。"),
    "int": ("int(值, base=10)", "转成整数；可以是数字或字符串（支持 0x/0o/0b 前缀与 base 参数）。"),
    "float": ("float(值)", "转成浮点数。"),
    "bool": ("bool(值)", "真假判断：0、空串、空容器为假。"),
    "abs": ("abs(数字)", "绝对值。"),
    "round": ("round(数值, ndigits=None)", "四舍五入（.5 取偶），ndigits 控制小数位。"),
    "list": ("list(可迭代对象=())", "把可迭代对象转成列表。"),
    "tuple": ("tuple(可迭代对象=())", "把可迭代对象转成元组。"),
    "dict": ("dict(可迭代对象=(), **kwargs)", "创建字典。"),
    "set": ("set(可迭代对象=())", "创建集合（自动去重）。"),
    "frozenset": ("frozenset(可迭代对象=())", "创建不可变集合。"),
    "sorted": ("sorted(可迭代对象, key=None, reverse=False)", "返回排好的新列表，key 是排序依据。"),
    "sum": ("sum(可迭代对象, start=0)", "求和。"),
    "min": ("min(可迭代对象或若干参数, key=None)", "最小值。"),
    "max": ("max(可迭代对象或若干参数, key=None)", "最大值。"),
    "any": ("any(可迭代对象)", "有一个为真就返回 True。"),
    "all": ("all(可迭代对象)", "全部为真才返回 True。"),
    "enumerate": ("enumerate(可迭代对象, start=0)", "产出 (下标, 值)。"),
    "zip": ("zip(*可迭代对象)", "把多个序列按位置配对。"),
    "map": ("map(函数, *可迭代对象)", "惰性地把函数作用到每个元素。"),
    "filter": ("filter(函数, 可迭代对象)", "惰性地保留函数为真的元素。"),
    "reversed": ("reversed(序列)", "倒序列表（返回列表）。"),
    "iter": ("iter(对象)", "取迭代器。"),
    "next": ("next(迭代器, default=...)", "取下一个值，取完抛 StopIteration。"),
    "chr": ("chr(整数)", "整数转成对应字符。"),
    "ord": ("ord(字符)", "字符转成码位整数。"),
    "hex": ("hex(整数)", "转成 0x 开头的字符串。"),
    "oct": ("oct(整数)", "转成 0o 开头的字符串。"),
    "bin": ("bin(整数)", "转成 0b 开头的字符串。"),
    "divmod": ("divmod(a, b)", "同时返回 (商, 余数)。"),
    "pow": ("pow(a, b[, mod])", "幂运算，给了 mod 就取模。"),
    "isinstance": ("isinstance(值, 类型或类型元组)", "判断类型。"),
    "issubclass": ("issubclass(类, 父类)", "判断继承关系。"),
    "getattr": ("getattr(对象, 名字[, 默认值])", "取属性。"),
    "setattr": ("setattr(对象, 名字, 值)", "设置属性。"),
    "hasattr": ("hasattr(对象, 名字)", "属性是否存在。"),
    "delattr": ("delattr(对象, 名字)", "删除属性。"),
    "callable": ("callable(对象)", "能不能被调用。"),
    "id": ("id(对象)", "对象的身份编号。"),
    "type": ("type(对象)", "返回类型对象。"),
    "object": ("object()", "所有类的根类实例。"),
    "super": ("super()", "在方法里调用父类的同名方法。"),
    "property": ("@property / property(getter, setter, deleter)", "把方法变成属性访问。"),
    "staticmethod": ("@staticmethod", "静态方法：不接收 self。"),
    "classmethod": ("@classmethod", "类方法：第一个参数是类本身。"),
    "open": ("open(路径, mode='r', encoding='utf-8')", "打开文本文件，支持 with。"),
    "slice": ("slice(stop) / slice(start, stop, step)", "创建切片对象。"),
    "exit": ("exit(code=0)", "退出解释器。"),
    "quit": ("quit(code=0)", "退出解释器。"),
}


def _format_params(params):
    parts = []
    for param in params:
        if param.kind == "vararg":
            parts.append("*" + param.name)
        elif param.kind == "kwarg":
            parts.append("**" + param.name)
        else:
            parts.append(param.name)
    return ", ".join(parts)


def _class_help(cls):
    bases = ", ".join(base.name for base in cls.bases) or "object"
    lines = [f"class {cls.name}({bases})"]
    doc = cls.attrs.get("__doc__")
    if isinstance(doc, str) and doc.strip():
        lines.extend(["", "    " + doc.strip().splitlines()[0]])
    methods = []
    for base in reversed(cls.mro):
        for name, value in base.attrs.items():
            if name.startswith("__") and name not in ("__init__", "__repr__", "__str__", "__eq__"):
                continue
            if isinstance(value, (values.PyFunction, values.PyMethod, values.Property,
                                  values.StaticMethod, values.ClassMethod)):
                methods.append(name)
    if methods:
        lines.extend(["", "方法/属性："])
        for name in sorted(set(methods)):
            lines.append("    " + name)
    return "\n".join(lines)


def _module_help(module):
    names = sorted(name for name in module.dict if not name.startswith("_"))
    lines = [f"module {module.name}", "", "导出名字："]
    for index in range(0, len(names), 6):
        lines.append("    " + "  ".join(names[index:index + 6]))
    return "\n".join(lines)


def help_text(vm, target=None):
    """返回 help() 要打印的文本。"""
    if target is None:
        return GENERAL

    if isinstance(target, str):
        if target in KEYWORD_DOCS:
            return f"{target} 用法：\n    " + KEYWORD_DOCS[target].replace("\n", "\n    ")
        if target in vm.builtins and target in BUILTIN_DOCS:
            signature, text = BUILTIN_DOCS[target]
            return f"{signature}\n\n    {text}"
        return f"没有关于 {target!r} 的内置说明；可以直接 help({target}) 查看对象信息。"

    if isinstance(target, values.PyClass):
        return _class_help(target)

    if isinstance(target, values.PyInstance):
        return f"<{target.cls.name} 实例>\n\n" + _class_help(target.cls)

    if isinstance(target, values.PyFunction):
        doc = getattr(target.code, "doc", None)
        lines = [f"def {target.name}({_format_params_from_func(target)})"]
        if doc:
            lines.extend(["", "    " + doc.strip()])
        return "\n".join(lines)

    if isinstance(target, values.PyMethod):
        return (f"<绑定方法 {target.func.name}>\n\n"
                + help_text(vm, target.func)
                + f"\n\n绑定的对象类型：{values.typename(target.self_obj)}")

    if isinstance(target, values.PyBoundSelf):
        return (f"<类方法 {target.func.name}>\n\n" + help_text(vm, target.func))

    if isinstance(target, values.PyModule):
        return _module_help(target)

    if isinstance(target, values.PyGenerator):
        return "<生成器>\n\n用 next(gen) 取值，或用 for 遍历。"

    name = getattr(target, "__pymini_name__", None) or getattr(target, "__name__", None)
    if name and name in BUILTIN_DOCS:
        signature, text = BUILTIN_DOCS[name]
        return f"{signature}\n\n    {text}"

    import inspect

    if callable(target):
        try:
            signature = str(inspect.signature(target))
        except (TypeError, ValueError):
            signature = "(...)"
        name = getattr(target, "__name__", "函数")
        doc = (getattr(target, "__doc__", None) or "").strip()
        lines = [f"{name}{signature}"]
        if doc:
            lines.extend(["", "    " + doc.splitlines()[0]])
        return "\n".join(lines)

    return f"<{values.typename(target)} 值>\n\n    {values.repr_value(vm, target)}"


def _format_params_from_func(func):
    parts = []
    for index, name in enumerate(func.param_names):
        default_index = index - (len(func.param_names) - len(func.defaults))
        if default_index >= 0:
            parts.append(f"{name}=<默认值>")
        else:
            parts.append(name)
    if func.vararg:
        parts.append("*" + func.vararg)
    if func.kwarg:
        parts.append("**" + func.kwarg)
    return ", ".join(parts)
