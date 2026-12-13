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

- 值：int / float / 复数 / 字符串 / bytes / bytearray / True/False/None
- 容器：列表、元组、字典、集合，下标、切片（含负数与步长）、解包、`*` 展开
- 控制流：if/elif/else、while/else、for/else、break/continue、`match/case`（含守卫与 as）
- 函数：位置参数、默认值、`*args`、`**kwargs`、关键字调用、递归、lambda、闭包、`global`/`nonlocal`
- 类：继承、多继承（C3 MRO）、`super()`、`__slots__`、简化 metaclass、`@property`、`@staticmethod`、`@classmethod`、
  装饰器（含带参数的装饰器）、运算符重载等魔法方法
- 异常：`try/except/else/finally`、`raise`（类/实例/裸重抛）、`assert`、内建异常类体系、
  未捕获异常的调用栈（外层在前、带源码行）
- 生成器：`yield`、`yield from`（含子生成器返回值）、`next()`/`send()`/`throw()`/`close()`、生成器推导式
- 异步：`async def` / `await` / `async for` / `async with`，以及最小 `asyncio`（`run`/`sleep`/`gather`）；
  没有真正的事件循环与并发（协程按同步方式驱动）
- 推导式：列表 / 集合 / 字典 / 生成器，多 `for`、`if`
- f-string：表达式、`!r`/`!s`、格式说明符、`{{}}`、`{x=}`
- 模块：`import`、`from ... import`、`from ... import *`、相对导入（`from .x`）、包、`sys.path` 搜索、模块缓存、`./pm -m`
- 标准库：`sys` `math` `os`（含 `os.path`）`time` `random` `json` `re` `collections` `string`
  `datetime` `pathlib` `csv` `argparse` `statistics` `fractions` `io`；
  `itertools`、`functools` 是用 pymini 自己写的
- 文件：`open()` 文本模式，`read/readline/readlines/write/writelines/seek/tell/close`、`with`、逐行遍历
- 交互界面：表达式显示 repr、`_` 记住上次结果、报错不退出、多行输入、
  **Tab 补全**（名字、属性）、历史记录（`~/.pymini_history`）、彩色提示符
- 开发体验：**语法高亮**（`./pm --highlight`）、**智能提示**（`Did you mean: 'print'?`）、
  `help()` 中文说明（内建、类、函数、模块、关键字）、**字节码反汇编**（`./pm --dis`）
- 编辑器集成：内置 **LSP**（`./pm lsp`），支持语法诊断、补全、悬停、文档符号

## 安卓 App（APK）

**快速下载（推荐，国内直连通常可用）**：
<https://raw.githubusercontent.com/qqdnnb/pymini/apk-dist/pymini-android.apk>

GitHub 页面（国内可能打不开）：
<https://github.com/qqdnnb/pymini/releases/latest>

> 网络说明：国内直连 `github.com` 经常超时（实测），而 `raw.githubusercontent.com` 一般可用、
> `ghproxy.net` 很慢。App 内「检查更新」已按 raw → ghproxy → GitHub 的顺序自动换源，
> 并在状态栏显示下载进度。

App 是一个离线的移动 IDE：

- **资源管理器**：多文件/文件夹，新建、重命名、复制、删除；`导入/导出` 走系统文件选择器
- **多标签编辑**：自动保存到本机，重启恢复上次打开的文件
- **编辑器**：CodeMirror 语法高亮、行号、括号匹配与自动闭合、代码折叠、当前行高亮、
  `Tab` 补全（变量/函数/类/关键字、`对象.` 属性、代码片段）、`Ctrl-Space` 手动触发
- **搜索替换**：`Ctrl-F` 查找、`Ctrl-H` 替换、`Ctrl-G` 下一个
- **参数提示**：输入 `(` 时浮窗显示函数签名（自定义函数与内建都有）
- **跳转定义**：`Ctrl + 点击` 名字跳到定义处
- **多光标**：`Alt + 点击` 加光标（同步输入/删除），`Esc` 清除
- **格式化**：更多菜单 → 格式化当前文件（去行尾空白、tab 转空格、压缩连续空行）
- **动效**：输入字符弹出、删除字符"划掉"、跳转行闪烁、按钮涟漪与回弹、
  对话框/Toast/抽屉/标签弹簧动画、触感反馈，并尊重系统"减少动态效果"
- **实时诊断**：语法错误直接标在行号槽，问题面板可点击跳转；状态栏显示问题数
- **大纲**：列出顶层函数/类，点击跳转
- **REPL**：内置交互式解释器（回车执行、↑↓ 历史、`/reset`、`/clear`）
- **库管理**：从 Pyodide 仓库加载 numpy / sympy / pandas 等，加载后 pymini 里可直接 `import`
- **项目打包**：整个工作区导出为 zip、再导入回来（系统文件选择器）
- **输出保存**：控制台内容可一键存成文件
- **设备文件**：授权后浏览手机存储（`/storage/emulated/0`），点 `.py/.txt/.md` 直接导入工作区
- **应用内更新**：更多 → 检查更新（读 GitHub Release，下载后交给系统安装器确认）
- **诊断日志**：一键导出 JSON（App/WebView/系统信息 + 控制台与 JS 异常），方便反馈问题
- **无障碍与适配**：按钮 aria 标注、键盘焦点环、界面缩放 90%–130%、输出面板可折叠、横屏紧凑布局
- **Worker 运行（实验）**：设置里开启后，代码跑在独立线程，`while True:` 也能被「停止」真正打断；
  启动稍慢、会多占一份内存；Worker 起不来会自动回退主线程
- **运行**：分步执行，控制台实时输出，可中途「停止」；语法错误给出精确行列
- **设置**：字号、主题（Dracula / Material Dark / 浅色）、缩进宽度
- 运行环境是内置的 CPython（Pyodide/WebAssembly）+ pymini 源码，**完全离线**；
  还能 `import` Pyodide 里已加载的宿主模块（如 `statistics`）

自己构建（仓库不存二进制与第三方运行时）：

```bash
cd android
./fetch_assets.sh      # 下载 Pyodide、CodeMirror、JetBrains Mono（约 15 MB）
./build.sh             # 生成 android/pymini-android.apk（约 6 MB）
```

依赖：JDK 17+、Android SDK（platform 23 + build-tools 29）、`r8` jar
（默认找 `/root/.tools/android/r8-8.5.35.jar`，可用 `R8_JAR=` 指定）。

已知限制：脚本在主线程分步执行，单条超长循环（`while True:` 一行写完）仍可能卡住，
「停止」只保证在语句边界生效；沙箱里 `open()` 是内存文件系统；没有 pip/第三方包管理。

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

## 签名

APK 用仓库内固定的 `android/pymini-release.keystore`（口令 `android`）签名，与前几个版本一致，
可直接覆盖升级；该密钥仅用于侧载，正式上架请改用你自己的密钥。Release 附 `SHA256SUMS`。

## 界面

![界面示意图](docs/screenshots/overview.svg)

![抽屉布局示意图](docs/screenshots/drawers.svg)

> 示意图（非真机截图）；真机截图可用 `tools/screenshot.sh` 一键抓取。
>
> 0.18 起按 WebCatX 的实机界面重做：纯黑底 + 深灰卡片 + 蓝色强调，整页切换（文件 → 编辑器 → 输出），
> 不再使用大面积毛玻璃与动态极光（这两者是卡顿来源）。桌面三栏需在设置里手动开启。
> 材质换成液态玻璃（模糊、增饱和、镜面高光、极光背景、细噪点），并补齐页面切换、导航胶囊、
> 分段控件、列表与弹层的弹簧动效（尊重 reduced-motion）。

完整交付清单（35 项、状态与证据）：[docs/STATUS.md](docs/STATUS.md)。

## 已知差异（有意保留的简化）

- 不做：C 扩展、真正多线程、`.pyc`；`asyncio` 没有事件循环（协程顺序执行）；metaclass 是简化版（不要求继承 `type`）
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

打包 APK（AIDE-lite，已在桌面端验证全链路）：见 [docs/PACKAGING.md](docs/PACKAGING.md)（Java → dex → 模板 → 重签，应用名/版本名/图标可配）。

性能：见 [docs/BENCHMARKS.md](docs/BENCHMARKS.md)（有基准表与复现方式；比 CPython 慢十几到几十倍是预期）。

## 怎么实现的（一句话版）

源码 → 词法 token → 语法树 → 字节码 → 虚拟机。函数/生成器共用"帧"，闭包靠帧链，
异常靠每帧的块栈展开，`with`/`try/finally` 在编译期整理成跳转与补跑。
详细说明见 [docs/SPEC.md](docs/SPEC.md)。
