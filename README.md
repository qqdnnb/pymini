# pymini

用 Python 从零写的一个 Python 解释器：**自己实现**词法分析、语法分析、编译成字节码、虚拟机执行，
不借用宿主 Python 的 `ast` / `compile` / `exec` 来完成任务。

目标不是做第二个 CPython，而是让常见的 Python 写法能真的跑起来：
变量、控制流、函数、类、异常、生成器、推导式、f-string、模块导入、常用标准库、文件读写、交互界面。

## 快速开始

```bash
./pm -c "print(1 + 2 * 3)"        # 直接跑一段代码
./pm examples/primes_sieve.py     # 跑脚本
./pm                              # 交互界面（Ctrl-D 或 exit() 退出）
./pm -m itertools                 # 像脚本一样跑一个模块
./pm --highlight 文件.py --color  # 语法高亮预览
./pm --dis 文件.py                # 看编译出来的字节码
./pm lsp                          # 启动 LSP，给编辑器用
./pm test                         # 一键自检：单元测试 + 与 python3 的对照测试
```

手机上（Ubuntu / proot）也可以直接用，不依赖第三方库。

也可以当成普通 Python 包安装（装完会多一个 `pymini` 命令）：

```bash
pip install .
pymini -c "print(1 + 2)"
```

## 现在能跑什么

- 值：int / float / 复数 / 字符串 / bytes 不支持（会明确报错）/ True/False/None
- 容器：列表、元组、字典、集合，下标、切片（含负数与步长）、解包、`*` 展开
- 控制流：if/elif/else、while/else、for/else、break/continue、match 未实现
- 函数：位置参数、默认值、`*args`、`**kwargs`、关键字调用、递归、lambda、闭包、`global`/`nonlocal`
- 类：继承、多继承（C3 MRO）、`super()`、`@property`、`@staticmethod`、`@classmethod`、
  装饰器（含带参数的装饰器）、运算符重载等魔法方法
- 异常：`try/except/else/finally`、`raise`（类/实例/裸重抛）、`assert`、内建异常类体系、
  未捕获异常的调用栈（外层在前、带源码行）
- 生成器：`yield`、`yield from`、`next()`、生成器推导式；不支持 `send()`/`throw()`
- 推导式：列表 / 集合 / 字典 / 生成器，多 `for`、`if`
- f-string：表达式、`!r`/`!s`、格式说明符、`{{}}`、`{x=}`
- 模块：`import`、`from ... import`、`from ... import *`、`sys.path` 搜索、包、模块缓存、`./pm -m`
- 标准库：`sys` `math` `os`（含 `os.path`）`time` `random` `json` `re` `collections` `string`；
  `itertools`、`functools` 是用 pymini 自己写的
- 文件：`open()` 文本模式，`read/readline/readlines/write/writelines/seek/tell/close`、`with`、逐行遍历
- 交互界面：表达式显示 repr、`_` 记住上次结果、报错不退出、多行输入、
  **Tab 补全**（名字、属性）、历史记录（`~/.pymini_history`）、彩色提示符
- 开发体验：**语法高亮**（`./pm --highlight`）、**智能提示**（`Did you mean: 'print'?`）、
  `help()` 中文说明（内建、类、函数、模块、关键字）、**字节码反汇编**（`./pm --dis`）
- 编辑器集成：内置 **LSP**（`./pm lsp`），支持语法诊断、补全、悬停、文档符号

## 安卓 App（APK）

也可以直接下载构建好的安装包：
[Releases · pymini-android.apk](https://github.com/qqdnnb/pymini/releases/download/v0.4.0-android/pymini-android.apk)。

仓库里放的是 App 源码，不存二进制；自己构建：

```bash
cd android
./fetch_assets.sh      # 下载 Pyodide（CPython/WASM）与 CodeMirror，约 14 MB
./build.sh             # 生成 android/pymini-android.apk（约 6 MB）
```

依赖：JDK 17+、Android SDK（platform 23 + build-tools 29）、`r8` jar
（默认找 `/root/.tools/android/r8-8.5.35.jar`，可用 `R8_JAR=` 指定）。

安装：把 `android/pymini-android.apk` 传到手机点开安装（需允许"未知来源"），或 `adb install`。
App 里是 CodeMirror 编辑器 + 运行按钮 + 输出面板：语法高亮、Ctrl+Enter 运行、代码自动保存。

说明：Python 运行时是 CPython 的 WebAssembly 版本（Pyodide），完全离线；
需要系统 WebView 支持 WASM（Android 8+ 且 WebView 较新）。沙箱里没有手机文件系统，
`open()` 写的是内存文件系统；没有多线程与子进程。

## 编辑器集成（LSP）

`./pm lsp` 用 stdin/stdout 讲 JSON-RPC，支持：

| 能力 | 说明 |
|---|---|
| `textDocument/publishDiagnostics` | 打开/修改文件时推送语法错误，带行列范围 |
| `textDocument/completion` | 关键字、内建、文件里出现过的名字（按前缀） |
| `textDocument/hover` | 关键字与内建函数的中文说明 |
| `textDocument/documentSymbol` | 顶层函数/类（类里再列方法） |

Neovim（0.8+ 内置 LSP）：

```lua
vim.api.nvim_create_autocmd('FileType', { pattern = 'python', callback = function()
  vim.lsp.start({
    name = 'pymini',
    cmd = { '/root/workspace/pymini/pm', 'lsp' },
    root_dir = vim.fn.getcwd(),
  })
end })
```

VS Code / Emacs 用任意通用 LSP 客户端，把启动命令配成 `pm lsp` 即可。
服务只做单文件、全量同步，没有跨文件跳转与类型推断。

## 已知差异（有意保留的简化）

- 不做：`async`/`await`、`match/case`、`__slots__`、元类、C 扩展、真正多线程、`.pyc`
- 生成器只支持 `next()`；`yield from` 的返回值固定是 `None`
- f-string 的格式说明符里不能再套 `{}`（动态宽度）
- `raise ... from ...`、异常链 `__context__`、`except*` 未实现
- `with` 块内 `return` 会跳过 `__exit__`（`try/finally` 的 `return` 行为是对的）
- 回溯里没有 CPython 的 `^^^^` 位置标记，只有文件/行号/源码行
- 标准库只是常用子集，`math`/`os`/`json` 等借助宿主能力实现
- 类体的临时变量对方法可见（CPython 不可见），属于简化实现
- 链式比较会先把所有比较数求值（CPython 短路），只有带副作用时才看得出差别

## 目录结构

```
pm                    启动脚本
pymini/
  lexer.py            词法分析（缩进、字符串、f-string、数字）
  parser.py           递归下降 + 运算符优先级，产出语法树
  nodes.py            语法树节点
  compiler.py         语法树 -> 字节码（含作用域、闭包、异常块、生成器标记）
  code.py             字节码容器与反汇编
  vm.py               栈式虚拟机（帧栈、闭包链、异常展开、生成器挂起）
  values.py           值、对象模型、运算与属性派发、异常类体系
  builtins_.py        内建函数
  files.py            open() 的文件对象
  importlib_.py       模块导入与宿主标准库适配
  repl.py             交互界面（Tab 补全、历史、彩色提示符）
  highlight.py        语法高亮（ANSI）
  lsp.py              LSP 服务（诊断/补全/悬停/符号）
  complete.py         补全候选（名字/属性）
  hints.py            "Did you mean" 智能提示
  help_.py            help() 的说明文本
  cli.py              命令行
  stdlib/             用 pymini 自己写的库（itertools、functools）
tests/                单元测试 + 与 CPython 的差分测试
examples/             示例脚本（每个都和 python3 输出逐字对照）
docs/                  SPEC（详细覆盖面）、ROADMAP（进度与差异）
android/               安卓 App（Java 壳 + WebView + Pyodide，免 Gradle 构建）
```

## 自检

```bash
./pm test                 # 全部测试
python3 -m unittest discover -s tests
```

开发者体验部分（高亮/补全/提示/help）另有 `tests/test_dx.py` 覆盖。

测试里有两类关键检查：

1. **差分测试**：同一段代码分别交给 pymini 和 `python3 -c`，比较 stdout/stderr/退出码。
2. **示例对照**：`examples/*.py` 每个脚本两端输出必须逐字一致。

## 怎么实现的（一句话版）

源码 → 词法 token → 语法树 → 字节码 → 虚拟机。函数/生成器共用"帧"，闭包靠帧链，
异常靠每帧的块栈展开，`with`/`try/finally` 在编译期整理成跳转与补跑。
详细说明见 [docs/SPEC.md](docs/SPEC.md)。
