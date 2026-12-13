# pymini 规范与实现说明

本文记录 pymini 支持的语法/语义范围、实现结构，以及和 CPython 的已知差异。
任何一项"不支持"的行为都应该是**明确报错**，而不是悄悄算错。

## 1. 总体结构

```
源码
 └─ lexer.py     词法：缩进、隐式/显式续行、数字、字符串、f-string 拆分
 └─ parser.py    语法：递归下降 + Pratt 表达式优先级，产出 nodes.py 的语法树
 └─ compiler.py  编译：语法树 -> code.py 的字节码（作用域/闭包/异常块/生成器标记）
 └─ vm.py        执行：帧栈 + 值栈 + 块栈；调用、异常展开、生成器挂起
```

- 表达式语句的求值顺序与 CPython 一致（左→右），赋值先算右侧。
- 模块与函数都用 `Frame`；函数的 `enclosing` 指向定义处的帧，因此闭包按词法作用域工作。
- 每个帧有一个**块栈**（`try`/`finally` 块），异常时逐块展开；`finally` 在异常路径上补跑后重抛。
- 生成器就是一个可挂起的帧：`yield` 返回控制权，`next()` 从这里继续。
- 内建函数需要回调用户代码时（`sorted(key=)`、`map`、`super` 等）通过 `VM.invoke`。

## 2. 词法

| 项目 | 状态 |
|---|---|
| 缩进 / 反缩进（INDENT / DEDENT） | 支持；tab 与空格混用会报错 |
| 空行、注释、行尾反斜杠续行 | 支持 |
| 括号内隐式续行 | 支持 |
| 十进制 / 0x / 0o / 0b / 下划线 / 浮点 / 科学计数 / 虚数 | 支持 |
| 字符串：单双引号、三引号、r 前缀、常用转义（`\n \t \x \u \0 \\` 等） | 支持 |
| f-string（`{expr!r:spec}`、`{{}}`、`{x=}`） | 支持 |
| b"" 字节串 | 明确报"未实现" |
| 编码声明（`# -*- coding: -*-`） | 忽略（一律按 UTF-8 读，兼容 BOM） |

## 3. 语法

| 语句 | 状态 |
|---|---|
| 表达式语句、分号分隔多语句 | 支持 |
| 赋值、链式赋值、增量赋值、多目标解包、带 `*` 解包 | 支持 |
| `if/elif/else`、`while/else`、`for/else`、`break/continue`、`pass` | 支持 |
| `def`（默认值、`*args`、`**kwargs`、关键字调用、注解忽略） | 支持 |
| `return`、`yield`、`yield from`、`lambda` | 支持 |
| `class`（继承、多继承、装饰器） | 支持 |
| `try/except/else/finally`、`raise`、`assert`、`with` | 支持 |
| `global`、`nonlocal`、`del` | 支持 |
| `import` / `from ... import` / `as` / `*` | 支持 |
| 装饰器（函数、类、带参数、叠加） | 支持 |
| `match/case`（字面量/序列/映射/类/或/捕获/守卫/as） | 支持 |
| 相对导入 `from .x` / `from ..pkg` | 支持 |
| `async/await`、`with (...)` 括号多上下文 | 未实现（明确报错） |

表达式：括号、调用（含 `*`/`**` 展开）、属性、下标与切片、全部一元/二元/比较/布尔运算、
链式比较、条件表达式、lambda、四种推导式、f-string、`await`（未实现）。

## 4. 对象模型

- 基础值直接使用宿主对象：`int/float/complex/str/tuple/list/dict/set/frozenset/bool/None`。
- 自建对象：`PyFunction`（含闭包帧）、`PyClass`（C3 MRO、`module` 名）、`PyInstance`、
  `PyMethod`、`PySuper`、`Property`、`staticmethod`/`classmethod` 包装、`PyModule`、`PyGenerator`。
- 属性访问顺序：实例字典 → 类型 MRO → `__getattr__`；`property` 会调用 getter。
- 宿主对象（字符串、列表、字典等）的属性直接落到宿主的绑定方法，因此 `"x".upper()`、
  `d.items()` 这类方法天然可用。
- 魔法方法派发：`__add__` 等二元运算、`__eq__` 等比较、`__bool__`/`__len__`、
  `__getitem__`/`__setitem__`/`__delitem__`、`__iter__`、`__contains__`、`__call__`、
  `__repr__`/`__str__`/`__format__`、`__enter__`/`__exit__`。
- 类型对象：内建类型映射到 `type()` 返回的 `<class 'int'>` 这类对象；
  `isinstance`/`issubclass` 支持用户类、内建类型与 `int` 这类转换函数。
- 异常类体系：`BaseException` 之下的 `Exception/ArithmeticError/LookupError/...`，
  用户可继承；`raise` 支持异常类、实例、裸重抛。
- 未捕获异常：打印 `Traceback (most recent call last):` + 各帧（外层在前）+ `类型: 消息`。

## 5. 内建函数一览

- 输出/类型：`print(sep,end,file)`、`str`、`repr`、`type`、`bool`、`int`、`float`、`abs`、`round`
- 容器：`list`、`tuple`、`dict`、`set`、`frozenset`、`len`、`sorted`、`min`、`max`、`sum`、`any`、`all`
- 迭代：`range`、`enumerate`、`zip`、`map`、`filter`、`reversed`、`iter`、`next`、`slice`
- 反射：`isinstance`、`issubclass`、`getattr`、`setattr`、`hasattr`、`delattr`、`callable`、`id`
- 转换：`chr`、`ord`、`hex`、`oct`、`bin`、`divmod`、`pow`
- 对象/协议：`object`、`super`、`property`、`staticmethod`、`classmethod`、`open`
- 退出：`exit`/`quit`（抛 SystemExit，命令行映射成退出码）

## 6. 标准库

| 模块 | 实现方式 | 覆盖 |
|---|---|---|
| `sys` | 宿主适配 | `argv` `path` `modules` `stdout/stderr` `exit` `maxsize` `version` `platform` `getrecursionlimit` |
| `math` | 宿主适配 | 常量与 sqrt/floor/ceil/log/trig/gcd/factorial/comb 等 |
| `os`、`os.path` | 宿主适配 | getcwd/listdir/remove/rename/mkdir/makedirs/getenv；path.join/dirname/basename/splitext/exists/isdir/isfile |
| `time`、`random` | 宿主适配 | time/sleep/perf_counter；seed/random/randint/choice/shuffle/uniform |
| `json` | 宿主适配 | dumps/loads/dump/load |
| `re` | 宿主适配 | search/match/fullmatch/findall/sub/split/compile 与常用 flags |
| `collections` | 宿主适配 | Counter/deque/OrderedDict/defaultdict/namedtuple |
| `string` | 宿主常量 | ascii_letters/digits/punctuation/whitespace 等 |
| `datetime` `pathlib` `csv` `argparse` `statistics` `fractions` `io` | 宿主适配（回退导入） | 常用 API；`pathlib` 在 App 里操作 Pyodide 内存盘 |
| `asyncio` | **pymini 自己写** | `run` / `sleep` / `gather` / `wait_for`（无事件循环，顺序驱动） |
| 更新检查 | Java + GitHub API | 读取 `releases/latest`，下载 APK 交给 PackageInstaller |
| `itertools` | **pymini 自己写** | chain/count/cycle/repeat/islice/takewhile/dropwhile/product |
| `functools` | **pymini 自己写** | reduce/partial/lru_cache |

导入规则：`sys.path`（脚本目录 + `pymini/stdlib`）→ 找 `name.py` 或 `name/__init__.py`；
内置模块优先；模块执行前先登记进 `sys.modules`（支持循环导入）。

## 7. 与 CPython 的差异清单

会被测试覆盖、且**故意不做到**的行为：

1. `async`/`await` 为同步驱动实现：`asyncio.run` 按顺序驱动协程，没有真正的事件循环、
   并发、任务取消与 `asyncio.Queue` 等；metaclass 为简化版（不校验是否继承 `type`）。
2. `b"bytes"` 与 `bytearray` 已支持（`memoryview` 未实现）。
3. 生成器 `send()`/`throw()`/`close()` 已支持；`yield from` 已返回子生成器的 `return` 值。
4. f-string 支持动态宽度（`f"{x:>{w}}"`），更复杂的嵌套说明符仍有限。
5. `except*`（异常组）未实现；`raise ... from`、`__cause__`/`__context__` 已支持。
6. `with` 体内 `return`/`break` 会触发 `__exit__`（已对齐）。
7. 回溯缺少 CPython 新版的 `^^^^` 标记。
8. 类体里定义的临时变量对方法可见。
9. 链式比较的所有比较数都会被求值（不短路）。
10. 标准库只覆盖常用子集；部分模块是宿主能力适配而不是自研。
11. 不做 `.pyc`、字节码兼容、C 扩展、真实多线程与 GIL 语义。

## 8. 开发者体验

| 功能 | 入口 | 说明 |
|---|---|---|
| 语法高亮 | `./pm --highlight FILE [--color|--no-color]`、`pymini.highlight.highlight()` | 独立扫描源码（不依赖语法树），关键字/内建/字符串/数字/注释/装饰器着色；遵守 `NO_COLOR` |
| Tab 补全 | REPL 里按 Tab | 名字补全（全局 + 内建 + 关键字），`对象.` 后补全属性；取候选时不执行用户代码 |
| 历史记录 | REPL 自动读写 `~/.pymini_history` | 需要宿主 `readline`；没有就静默降级 |
| 智能提示 | 报错信息 | `NameError`/`AttributeError` 用 `difflib` 找最像的名字，追加 `Did you mean: '...'?`（阈值 0.6） |
| `help()` | `help(对象)`、`help("关键字")` | 内建函数签名与中文说明、类的基类/方法列表、函数签名与文档字符串、模块导出名、关键字用法 |
| 文档字符串 | `def f(): """说明"""` / `class C: """说明"""` | 第一句字符串会被记录，`help()` 能显示 |
| LSP 服务 | `./pm lsp` | JSON-RPC over stdio：语法诊断、补全、悬停、文档符号、shutdown/exit |
| 反汇编 | `./pm --dis FILE` | 打印模块与各函数的字节码（含常量与行号） |

限制：补全只按前缀匹配、不猜参数；高亮不感知语义（例如不会区分同名变量）；`help` 的说明是手写的，
不是从源码 extract 出来的完整文档；LSP 只做单文件全量同步，诊断只有语法错误（没有类型检查与未定义名分析），
补全不解析 `对象.` 后面的真实类型。

## 9. 安卓 App

`android/` 是免 Gradle 的 APK 工程（aapt2 + javac + d8 + apksigner），结构：

| 部分 | 说明 |
|---|---|
| `MainActivity.java` | WebView + assets 拦截 + JS 桥（文本/二进制文件选择与保存、设备文件浏览、诊断信息、Toast） |
| `assets/index.html` | IDE 布局：工具栏、资源管理器、标签页、编辑器、控制台/问题/大纲、状态栏 |
| `assets/js/workspace.js` | 文件/文件夹/标签模型，localStorage 持久化 |
| `assets/js/editor.js` | CodeMirror：补全（`pymini.introspect.complete`）、诊断（`pymini_lint`）、主题/字号 |
| `assets/js/app.js` | 启动、分步运行/停止、导入导出、设置、对话框 |
| `assets/js/effects.js` | 动效层：输入弹出、删除划掉、行闪烁、按钮涟漪、触感、reduced-motion |
| `pymini/introspect.py` | 补全/诊断/符号/签名/定义/格式化（编辑器共用） |
| `assets/runner.py` | 在 Pyodide 里：`pymini_prepare/step/finish`、`pymini_lint/complete/symbols/signature/definition/format`、`pymini_repl_*`、`pymini_zip_*` |
| `pymini/introspect.py` | 静态补全、语法诊断、文档符号（编辑器共用，也被 LSP 之外的工具复用） |

运行机制：每条**顶层语句**编译成一段字节码，JS 循环调用 `pymini_step`，每次让出事件循环，
所以控制台能实时刷新、界面不卡死；VM 里每 2048 条指令查一次 `pymini_should_stop()`，
在语句执行中途也能中断（前提是 JS 能跑到——单条超长循环仍会占住主线程）。

设备文件：需要 Android 11+ 的「所有文件访问权限」（`MANAGE_EXTERNAL_STORAGE`，旧系统用读写权限），
授权后可浏览 `/storage/emulated/0` 并导入文本文件到工作区；导出走系统文件选择器。

诊断：`导出诊断日志` 会生成 JSON（包名/版本、Android/设备/WebView、存储授权状态、最近 200 条控制台
日志、JS 异常与未处理 Promise）。

无障碍与适配：主要按钮有 `aria-label`，文件树/标签/对话框有 role，`:focus-visible` 焦点环，
设置里可调界面缩放（90%–130%），输出面板可折叠，横屏高度小于 560px 时使用紧凑布局。

限制：`open()` 是 Pyodide 的内存文件系统；没有多线程/子进程/pip；需要 WebView 支持 WASM；
停止：默认主线程分步执行，只能在语句边界停止；设置里开启「Worker 运行」后代码跑在独立线程，
`「停止」= terminate Worker`，长循环也能立刻中断（代价：首次启动慢、内存翻倍；Worker 加载失败自动回退主线程）。

## 10. 签名与分发

APK 用仓库里的 `android/pymini-release.keystore`（口令 `android`，别名 `pymini`）签名，
与 0.4–0.11 的签名一致，可直接覆盖升级。这个密钥只用于侧载演示，**不要用于应用商店**
（上架必须换成你自己的正式密钥）。Release 里同时提供 `SHA256SUMS` 供校验。

## 11. 测试

```bash
./pm test
python3 -m unittest discover -s tests
```

- `tests/test_node1.py` … `test_node8.py`：按功能节点组织的差分测试（同时跑 pymini 与 CPython）。
- `tests/test_conformance.py`：把上述片段汇总再跑一遍，并补充 40+ 段边界写法。
- `tests/test_examples.py`：`examples/` 下 20+ 个脚本逐个和 `python3` 比 stdout/stderr/退出码。
- `tests/test_dx.py`：语法高亮、补全、智能提示、`help()`、`--highlight` 的测试。
- `tests/test_lsp.py`：LSP 的 initialize、诊断、补全、悬停、文档符号、变更推送测试。
- `tests/test_corpus.py`：`tests/corpus/` 下 12 个真实小程序与 `python3` 逐字对照。
- `tests/test_js.py`：用 node 在无浏览器环境里测试前端工作区模型（没有 node 时跳过）。

一键 CI：`./tools/ci.sh`（可加 `BUILD_APK=1`、`BENCH=1`）。GitHub Actions 工作流文件在
`.github/workflows/tests.yml`，但推送需要令牌具备 `workflow` 权限（当前令牌没有，接口返回 404）。
