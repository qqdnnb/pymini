# pymini 进度表

每个节点都必须"能实际跑出正确输出"才算完成；完成一项就打勾。
自检：`python3 -m unittest discover -s tests`

| 节点 | 内容 | 状态 |
|---|---|---|
| 1 | 算数、字符串、`print`、`./pm -c`、文件执行 | ✅ 完成 |
| 2 | 变量赋值、`if`/`while`/`for`、函数定义与调用、`return`、关键字参数 | ✅ 完成 |
| 3 | 列表/字典/元组/集合、`len`、切片、遍历、`in`、`del`、常用内建 | ✅ 完成 |
| 4 | 类、对象、继承、`self`、装饰器、属性访问、`with`、闭包 | ✅ 完成 |
| 5 | `try/except/finally`、`raise`、`assert`、调用栈回溯、`with` 的异常路径 | ✅ 完成 |
| 6 | `yield` 生成器、推导式、f-string、lambda | ✅ 完成 |
| 7 | `import`、常用模块、`open()` 读写文件 | ✅ 完成 |
| 8 | 交互界面（REPL） | ✅ 完成 |
| 9 | 与 CPython 批量对照、补差异、文档、20 个示例 | ✅ 完成 |

## 收工状态

- 22 个示例脚本（`examples/*.py`）与 `python3` 输出逐字一致
- 42 项自检全绿（`./pm test`）：8 个功能节点测试 + 汇总差分（200+ 片段）+ 示例端到端
- 详细覆盖面与差异见 [SPEC.md](SPEC.md)，项目说明见 [README.md](../README.md)

## v0.3 编辑器集成

- `./pm lsp`：最小可用 LSP（诊断/补全/悬停/文档符号），无第三方依赖
- `./pm --dis 文件.py`：字节码反汇编，方便调试编译器
- 编辑器接入示例写进 README（Neovim 内置 LSP / 通用客户端）

## v0.2 开发者体验

- 语法高亮：`./pm --highlight 文件.py --color`（`pymini/highlight.py`）
- REPL Tab 补全 + 历史记录 + 彩色提示符（`pymini/complete.py`、`repl.py`）
- 智能提示：`NameError`/`AttributeError` 追加 `Did you mean: '...'?`（`pymini/hints.py`）
- `help()` 中文说明，支持内建、类、函数（含文档字符串）、模块、关键字（`pymini/help_.py`）

## 现在能跑

```bash
./pm -c 'print(1+2*3)'          # 7
./pm examples/node1_basics.py
./pm examples/node2_functions.py
```

节点 2 支持：赋值与 `+=` 等增量赋值、`if/elif/else`、`while/else`、`for/else`、
`break/continue`、`pass`、`def`（位置参数、默认值、`*args`、`**kwargs`、关键字调用）、
`return`、递归、条件表达式 `a if b else c`、链式比较、`print(sep=, end=)`。

节点 3 支持：列表/元组/字典/集合字面量、下标与切片（含负数与步长）、
切片赋值、解包赋值与交换、`del`、`in`/`not in`、遍历各种容器，
以及 `list/tuple/dict/set/frozenset/sorted/sum/min/max/any/all/enumerate/zip/map/filter/
reversed/chr/ord/hex/oct/bin/divmod/pow/iter/next/slice`。

节点 8 支持：`./pm` 进入交互界面：表达式显示 repr、`_` 记住上次结果、报错不退出、
多行输入（终端里复合语句用空行结束）、`Ctrl-D`/`exit()`/`quit()` 退出；
管道输入时自动不打印提示符（和 CPython 一致）。

节点 7 支持：`import x` / `import x as y` / `from x import a, b as c` / `from x import *`、
按 `sys.path` 搜索 `.py` 模块与包（`__init__.py`）、模块缓存与循环导入、
`./pm -m 模块`、`sys.argv`/`sys.path`/`sys.exit`；
标准库：`math` `sys` `os`（含 `os.path`）`time` `random` `json` `re` `collections` `string`
（宿主能力适配），`itertools` `functools` 用 pymini 自己写；
`open()` 文本读写（`read/readline/readlines/write/writelines/seek/tell/close`、`with`、逐行遍历）。

节点 6 支持：`lambda`、列表/集合/字典/生成器推导式（多 for、if、嵌套）、
生成器函数（`yield`、`yield from`、`next()`、`for` 遍历、`StopIteration`）、
f-string（表达式、`!r`/`!s`、格式说明符、`{{}}`、`{x=}` 自记录写法、嵌套引号）、
`*`/`**` 在列表/元组/集合/字典字面量与函数调用里的展开、`a, *rest, z = ...` 解包。

节点 5 支持：`try/except/else/finally`（多分支、异常类元组、`as` 绑定）、
`raise`（异常类/实例/裸重抛）、`assert`、内建异常类体系（`Exception`/`ValueError`/`KeyError`…）、
未捕获异常打印调用栈（外层在前、带源码行）、`with` 在异常路径上调用 `__exit__`（可吞掉异常），
以及 `return`/`break`/`continue` 穿越 `try/finally` 时先跑 `finally`。

节点 4 支持：`class`（继承、多继承 C3 MRO、`super()`）、`self`、实例/类属性、
属性访问与方法调用（含宿主对象的方法，如 `"x".upper()`、`d.items()`）、
`@property` / `@staticmethod` / `@classmethod`、装饰器（含带参数的装饰器、叠加装饰器）、
闭包与 `nonlocal`、`global`、`with`（正常路径）、
常用魔法方法（`__init__`/`__repr__`/`__str__`/`__eq__`/`__add__`/`__len__`/`__getitem__`/
`__iter__`/`__contains__`/`__call__`），
以及 `isinstance/issubclass/type/getattr/setattr/hasattr/delattr/repr/object/super`。

## 已知差异（有意为之，后面节点补）

- 嵌套函数还看不到外层变量（闭包在节点 4）。
- `global` / `nonlocal`、`lambda`、`class`、`with` 未实现（节点 4）。
- `async`/`await` 未实现（只做同步生成器）。
- 标准库只覆盖常用子集；`math`/`os`/`json` 等是宿主能力适配，不是用 pymini 重写。
- 相对导入（`from . import x`）、包内 `__all__`、`importlib` 动态导入未实现。
- `open()` 只做文本模式，二进制 `b` 模式与 `encoding=` 细节简化。
- 生成器只支持 `next()` 取下一个值：`gen.send()`/`throw()`/`close()` 未实现，
  `yield from` 的返回值固定是 `None`。
- f-string 的格式说明符里再套 `{}`（动态宽度）未实现。
- `raise ... from ...`、异常链 `__context__`、`except*`（异常组）未实现。
- 回溯里没有 CPython 的 `^^^^` 错误位置标记，只有文件/行/源码行。
- `with` 块内 `return` 会跳过 `__exit__`（`try/finally` 路径已正确）。
- `__slots__`、元类、`__getattr__` 之外的属性钩子（`__setattr__` 等）未实现。
- 类体内的方法能读到类体里的临时变量（CPython 读不到），属于简化实现。
- `map`/`filter` 返回的是我们的生成器对象，`print` 出来的类型名和 CPython 不同（用 `list(...)` 包一层就一致）。
- 链式比较会先把所有比较数都求值（CPython 是短路），只有带副作用时才看得出差别。
- 报错没有完整的调用栈回溯（节点 5 补）。
