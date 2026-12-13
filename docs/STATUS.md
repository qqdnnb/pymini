# pymini 交付清单（35 项）

图例：✅ 完成并验证｜🔶 部分完成（有说明）｜❌ 未完成

## 编辑器

| # | 项 | 状态 | 位置 / 证据 |
|---|---|---|---|
| 1 | 搜索替换 | ✅ | `android/assets/js/editor.js`（Ctrl-F / Ctrl-H，CodeMirror search） |
| 2 | 跳转定义 | ✅ | `Editor.jumpToDefinition` + `pymini/introspect.py: find_definition` |
| 3 | 参数提示 | ✅ | `Editor.updateSignature` + `introspect.signature_for` |
| 4 | 代码片段 | ✅ | `SNIPPETS`（def/class/for/try/with/if）+ 菜单插入 |
| 5 | 多光标 | ✅ | `Editor.addMultiCursor / replicateChange`，Alt+点击，Esc 清除 |
| 6 | 格式化 | ✅ | `introspect.format_source` + 更多菜单 |
| 7 | 自动缩进 | ✅ 基础 | 由 CodeMirror Python 模式负责（冒号后自动缩进、括号对齐） |
| 8 | 主题 / 字号 / 缩放 | ✅ | 设置：Dracula / Material Dark / 浅色，字号，90–130% 界面缩放 |

## 应用功能

| # | 项 | 状态 | 位置 / 证据 |
|---|---|---|---|
| 9 | REPL | ✅ | 底部 REPL 页：↑↓ 历史、`/reset`、`/clear`、`_` |
| 10 | 库管理 | ✅ | 库页：`pyodide.loadPackage`（numpy/sympy/pandas…），加载后 `import` 可用 |
| 11 | 真机存储 | ✅ | 设备文件浏览（`MANAGE_EXTERNAL_STORAGE`）+ SAF 导入/导出 |
| 12 | 项目导入导出 | ✅ | `pymini_zip_export/import`（zipfile）+ 二进制文件桥 |
| 13 | 错误复制 / 输出保存 | ✅ | 控制台「复制」「导出输出」 |
| 14 | Worker 级停止 | ✅ | `android/assets/worker.js` + 设置开关；失败自动回退主线程 |
| 15 | 启动页 | ✅ | 启动遮罩、Logo 弹跳、进度条、失败原因 + 重试 |
| 16 | 诊断日志 | ✅ | 更多 → 导出诊断日志（App/系统/WebView + 控制台 + JS 异常） |
| 17 | 横屏 / 平板 | ✅ | `style.css` 900px 三栏 + 横屏紧凑 + 输出折叠 |
| 18 | 无障碍 | ✅ | aria/role、`:focus-visible`、界面缩放、reduced-motion |

## 解释器

| # | 项 | 状态 | 证据 |
|---|---|---|---|
| 19 | async/await | ✅ | `async def/await/async for/async with` + 最小 `asyncio`（v0.14） |
| 20 | match/case | ✅ | 字面量/序列/映射/类/或/as/守卫（v0.9） |
| 21 | bytes/bytearray | ✅ | b 字面量、内建、二进制文件（v0.9） |
| 22 | 生成器 send/throw/close | ✅ | v0.9；v0.17 起 `yield from` 返回子生成器的 `return` 值 |
| 23 | 异常链 | ✅ | `raise ... from`、`__cause__`/`__context__`（v0.8/0.9） |
| 24 | with 内 return 调 `__exit__` | ✅ | v0.9 |
| 25 | 相对导入 | ✅ | `from .x`/`from ..pkg`，真实包结构校验（v0.9） |
| 26 | `__slots__` / 元类 | 🔶 | `__slots__` 完整；metaclass 为简化版（不校验继承 `type`） |
| 27 | f-string 动态宽度 | ✅ | `f"{x:>{w}}"`（v0.9） |
| 28 | 标准库扩展 | ✅ | datetime/pathlib/csv/argparse/statistics/fractions/io + 原有（v0.13） |
| 29 | 性能 | ✅ | v0.15，快 6–22%；见 `docs/BENCHMARKS.md` |

## 工程

| # | 项 | 状态 | 说明 |
|---|---|---|---|
| 30 | CI | 🔶 | `tools/ci.sh` 与 `.github/workflows/tests.yml` 就绪；**远程推送被 GitHub 令牌权限阻塞**（缺 `workflow` scope，接口对 `.github/workflows/*` 返回 404） |
| 31 | 前端 JS 测试 | ✅ | `tests/js/test_workspace.mjs` + `tests/test_js.py`（无 node 自动跳过） |
| 32 | CPython 测试子集 | 🔶 | 用 `tests/corpus/`（12 个真实程序）+ 250+ 差分片段近似；未接官方 test suite |
| 33 | README 截图 / 英文 | ✅ | `README.en.md`；截图脚本 `tools/screenshot.sh` + 界面示意图 |
| 34 | 正式签名 / 自更新 | ✅ | 固定 `android/pymini-release.keystore` + PackageInstaller 自更新（v0.13） |
| 35 | checksum | ✅ | 每次 Release 附 `SHA256SUMS` |

## 界面（0.16）

- 手机端一屏一页：文件 / 编辑 / 输出 / 更多，底部玻璃导航；顶部只留运行 FAB 和必要按钮。
- 液态玻璃：`liquid-glass.css`（模糊 + 增饱和 + 镜面高光 + 极光 + 噪点），玻璃卡片分层。
- 动效：页面切换、导航胶囊滑动、分段指示器、文件行/更多行入场、运行 FAB 呼吸与转圈、
  弹层/Toast、编辑器逐字弹出与删除划动，全部尊重 `prefers-reduced-motion`。
- 0.18 起统一为**整页切换**（文件 / 编辑 / 输出 / 更多 + 底部导航），移除抽屉模式，交互更直接。
- 视觉按 WebCatX 实机截图重做：纯黑底、`#1C1C1E` 页面、`#2C2C2E` 卡片、蓝色强调、28px 圆角。
- 性能：移除全屏 `backdrop-filter` 与动态极光，改用实色卡片；启动改为单次加载 `pymini_bundle.json`。
- 系统返回键：先关弹窗，再从非文件页回到文件页，最后才退出应用。
- 编辑器顶栏新增撤销/重做；控制台输出自动滚到底部。
- 三栏只在手动开启「平板/桌面三栏」且视口 ≥1100px 时出现，**默认任何宽度都是紧凑布局**。
- 界面主题：暗色（金）/ 极光蓝紫（WebCatX 风）/ 浅色。
- 关于弹窗显示 **App 版本、视口尺寸、当前布局、各页面 computed opacity**，方便反馈“显示不对”时定位。
- 冒烟测试用 computed style 断言未激活页面 opacity=0（确认不会叠在一起）。
- 无浏览器冒烟：`node tools/ui-smoke.mjs android/assets`（需 `npm i jsdom`），覆盖启动、
  切页、目录菜单、更多页、设置、抽屉/边缘滑动、主题切换，以及 **980px 仍紧凑、1400px 才三栏**。
- 更多页按「项目 / 应用 / 编辑 / 关于」分组。
- 键盘弹出时自动隐藏底部导航与状态栏，横屏高度 <520px 时进一步紧凑。

## 验证入口

```bash
./tools/ci.sh                 # 全套（跳过 APK 构建）
BUILD_APK=1 BENCH=1 ./tools/ci.sh
./pm test                     # 73 项测试
python3 tools/bench.py        # 性能基准
```
