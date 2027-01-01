# AGENTS.md

本约定适用于已发布的 **IGG-Hydrate**（`import zmlx`）及其子目录。

## 首要要求：外部脚本无需修改，已有结果保持一致

把现有用户的脚本、参数、模型存档和后处理程序当作兼容性检查的起点。仓库内搜不到调用，
不能证明外部没有用户。子目录可以补充具体做法，不能放宽本节和行为回归要求。

- **调用方式**。检查 `zmlx/__init__.py` 导出、已公开的子模块路径、历史兼容入口和插件调用。
  保持参数顺序、关键字、默认值、单位及错误处理。新增参数应有保持旧行为的默认值。
- **结果与状态**。同一输入、相同设置下，返回类型、键名、维度、顺序、文件格式及含义保持兼容。
  核对数值、状态更新、存档续算和用于绘图的数据。即使签名未变，修改默认模型或步长策略也可能破坏结果。
- **变更分类**。以 [CONTRIBUTING.md 第 3 节](CONTRIBUTING.md) 的分类、容差和弃用流程为准。
  A 类明确错误须有复现、独立判据和回归用例，在 CHANGELOG 标注 `[行为变更]`、影响范围和复核方法。
  B 类等价优化必须通过新旧对比。C 类新模型或公式使用显式选项或新入口，旧调用继续走原路径。
  需要迁移时保留转发层并按约定弃用。
- **工作流**。如当前工作区提供 `GIT.md`，在提交、合并、发布或批量测试前先读该文件。
  不执行 `git push`。提交涉及包版本时保持 `pyproject.toml` 和 `zmlx/__init__.py` 一致，并同步变更记录。
  版本号按**语义化规则**升级：修复 / 文档 / 测试升补丁号 z；向后兼容的新增（新公开模块、类、函数、
  算子、导出、带默认值的新参数等）升次版本号 y 并把 z 归零；不兼容的变更升主版本号 x，须作者批准。
  基准取自已推送的版本（`origin/master`），一个未推送周期内 y 最多自动 +1，用掉之后的提交一律 z+1；
  升号前运行 `python tools/version_check.py` 核对。
  发布（同步到发布仓）不改号。
  本文件随源码分发，只写下游维护者也能使用的约定。

## 工作区边界：只动自己维护的东西

⚠️ **硬规则（2026-11-17，用户明确要求）**：在本工作区（即本文件所在的 `projects/zml/`）里工作时，
**命令和修改默认只落在本工作区之内**。这条规则防的是**改到那些不是你维护的项目上**（别人的仓库、
别的项目的文件、系统配置）—— 它**不是**不让你干活，也**不是**禁止临时文件。

**不用问就能动的地方**

| 位置 | 说明 |
|---|---|
| 工作区 `projects/zml/` 之内 | ✅ 正常改，遵守本文件其余约定即可 |
| **临时工作区**：系统临时目录（`tempfile.gettempdir()`、本项目约定的 `app_data.temp(...)`），或工作区内一个 `git status` 看不见的草稿目录 | ✅ **允许，不必问** —— 验证脚本、中间产物、临时结果放这里正是它该去的地方 |

⚠️ 临时脚本**用完别留在仓库里**：进 `zmlx/` 的只有正式的 demo / 测试（同
`zmlx/ui/widgets/AGENTS.md` §4、`zmlx/scen/demo_center/AGENTS.md` 的要求）。工作区内若要开草稿
目录，先在 `git status` 里确认它不可见 —— 本工作区**没有**自己的 `.gitignore`（忽略规则在仓库根），
要往里加规则属于工作区外修改，得先问。

**要先征求同意的地方** —— 也就是「不是你维护的项目」

| 情形 | 做法 |
|---|---|
| **读**工作区之外的文件（仓库根 `AGENTS.md`、`cpp/include/zml/` C++ 内核、`igg-hydrate-works` 下的外部项目等） | ✅ 可以读，用于理解上下文；但不得产生任何副作用 |
| **写 / 删 / 改名 / 移动**工作区之外的文件 —— 别人的项目、别的仓库、发布仓的 clone、系统配置、用户目录 | ❌ **先停下**：把**完整绝对路径**和**要做哪处改动**告诉用户，等到明确的「同意 / 可以」再动手 |
| 仓库根 `cpp/`（同一代码库，但**在本工作区之外**） | ❌ 同样先问一句，除非用户已明确说过「那个也归你改」 |

- **沉默不算同意**：用户没回复、之前对别的事说过「可以」、或一句「你看着办」，都**不构成**
  对某个工作区外改动的授权。每一处工作区外的改动都要**单独**、**点名路径**地征得同意。
- **临时工作区不是跳板**：里面只放**你自己的脚本和中间产物**；不要借它去写别的项目的文件，
  也不要往别人的临时目录、别人的项目里丢东西。
- **不要自己扩大范围**：不要 `cd ..` 之后接着干，不要把路径拼成绝对路径绕出工作区，
  也不要拿「就改一个文件」当理由。
- **与下面的「外部搜索」不冲突**：「删除任何'已弃用'的包之前，必须连外部工作区一起搜」讲的是
  **搜索（只读）**；搜完若发现需要改外部项目，仍然要走上面的征求同意流程。

## Project overview

**IGG-Hydrate** is a reservoir multi-field coupling simulator (Thermal-Hydraulic-Mechanical-Chemical).

## 什么该进 `zmlx`：只放核心，非核心做外部插件

⚠️ **2026-12-08 定**：`zmlx/` 是对外发布的库，**只放所有使用者共享的核心能力**（求解器、
物理模型、插件机制、公共控件、稳定 API）。课程演示、课题算例、单项目的界面 / 脚本 / 数据
**一律放外部插件**（在 [geomech](https://gitee.com/geomech) 下建独立仓库，按 `zmlx/ui/plugins/AGENTS.md` 写
`zml_plugin.py` 接入，通过 `gui.*` 使用 zmlx），**不要往 `zmlx/` 里塞**。

- 判据：这段代码是「软件能力」，还是「某个课程 / 课题 / 项目的用法」？后者 → 外部。
- **除非绝对有必要**，否则放外部；不确定时按非核心处理，不要「先塞进来再说」。
- 确实必须进核心时，在提交信息里写清「为什么非进不可」。
- 参照：2026-12-08 把 16 个岩体力学教学案例从 `zmlx/demos/rock_mech/` 整体迁到
  [teaching](https://gitee.com/geomech/teaching)，zmlx 只保留插件机制。
- 完整判据表见仓库根 `AGENTS.md` 的「仓库边界」一节。

## 写模拟代码时的文档入口

模型代码（`tfc`）的规则、最短模板与常见陷阱，先读 **`zmlx/tfc/ReadMe.md`**：「推进 TFC
模型用 `tfc.iterate()` 而不是 `model.iterate()`」「`create` 的 `p` 必给」「未知参数会被
忽略」三条硬规则都在那里。底层类型的参数与单位见 `zmlx/exts/_seepage.py`、`_mesh.py`
的 docstring；流体定义见 `zmlx/fluids/`，相渗与 gr 曲线见 `zmlx/krs/base.py`。
（这四类文档在 2026-11-20 统一补全过。）


## Architecture

Strict layering — upper layers may use lower ones, never the reverse:

| Layer | Directory | Purpose |
|---|---|---|
| 5 | `zmlx/scen/` | Application scenarios |
| 4 | `zmlx/tfc/` | Physics engine — `Seepage.iterate()` |
| 3 | `zmlx/ui/`, `zmlx/plt/`, `zmlx/fig/` | GUI / plotting |
| 2 | `zmlx/fluids/`, `zmlx/reactions/` | Physics models — see `fluid/ReadMe.md` |
| 1 | `zmlx/exts/` | DLL bindings — **thin**, one export per function |

Also: `zmlx/demos/` (runnable examples — learn the API here), `zmlx/fem/`, `zmlx/meshes/`,
`zmlx/geometries/`, `zmlx/io/`, `zmlx/algs/`, `zmlx/krs/`, `zmlx/utils/`.

- **`Seepage`** = central data structure (cells, faces, fluids, iteration state)
- **Dependency**: `system/` → `exts/` → everything else

## GUI mode

**界面与绘图的维护方向**（2026-12-20）：`zmlx.ui`、`zmlx.plt`、`zmlx.fig`、`zmlx.pg`
逐步转为按需维护。优先修复影响使用、结果显示或兼容性的问题，减少主动扩展和重构。
课题专用界面和图表优先放在外部插件或脚本中。项目开发重心逐步转向储层物理模型、多场耦合算法和数值验证。

内置的 `zmlx.scen.ai_assistant` 插件自 2026-12-20 起停止维护，保留现有入口。建模、脚本编写与结果分析建议使用通用 AI 工具。

### Entry point pattern

`gui.execute(main, close_after_done=False)` **only** inside `if __name__ == '__main__'` —
never inside a function (it nests and behaves unpredictably). `main()` runs on the GUI thread,
so use `gui.break_point()` / `gui.progress(...)` inside long loops (both no-op headless).

### `gui.*` functions (auto no-op in headless mode)

| Function | Purpose |
|----------|---------|
| `gui.break_point()` | Pause/stop checkpoint |
| `gui.progress(label, range, value)` | Progress bar |
| `gui.information(title, text)` | Info dialog |
| `gui.question(text)` | Yes/no dialog |
| `gui.show_attrs(**attrs)` | Dynamic variable display |
| `gui.in_dark_mode()` | Check dark mode (GUI only) |

Only the most common ones are listed here. For the curated external-facing list (~40 commands,
with plugin wiring and headless behavior) see [`zmlx/ui/gui_api.md`](zmlx/ui/gui_api.md);
the full reference is the docstrings in `main.py` / `utils/gui_api.py` / `gui_buffer.py` —
the in-app `gui.show_api_doc()` page just renders them, so agents never need to open the GUI.
To enumerate everything headless: `python -m zmlx gui_api [--json] [--grep PATTERN]`.

### Calling registered commands: only `gui.xxx(...)`

To call a function in the GUI command table, **always** write `gui.xxx(...)` — never
`gui.get().xxx()`:

```python
gui.list_all()                 # ✅  __getattr__ -> Agent -> command('list_all')
gui.get_func('plot')           # ✅
gui.get().list_all()           # ❌  bypasses GuiBuffer's dispatch layer
```

The attribute access *is* the contract: `GuiBuffer.__getattr__` turns `gui.<name>` into
`Agent` → `command('<name>', ...)`, so a missing command raises `RuntimeError` at one single
place and a cross-thread call is moved to the GUI thread automatically. `gui.get()` returns the
`GuiApi` instance; calling methods on it skips that layer — inside the GUI thread you cannot tell
the difference, from a worker thread you lose the only thread guarantee there is. Rule of thumb:
if the name appears in `gui.list_all()`, call it as `gui.<name>(...)`. See `zmlx/ui/AGENTS.md`
§6.2 and the module docstring of `zmlx/ui/gui_buffer.py`.

### Matplotlib plotting: `zmlx.ui.plot`

Produce figures via a callback + `zmlx.ui.plot(on_figure, caption="...")` (the callback gets a
`fig`; add axes to it). It auto-adapts: GUI → new tab, headless → saved file, direct run without
`fname` → `plt.show()`. Import Qt via `from zmlx.ui.pyqt import ...`, never `from PyQt6 import ...`.

## 验证与验收

每次改动先运行直接相关的检查。修复缺陷时先验证旧版能复现，再验证新版消除缺陷且相邻正常场景保持不变。
局部界面或文档改动可做针对性检查。新开关须分别覆盖未设置时的旧行为和显式启用后的预期行为。

### 重大改变的行为回归（必做）

**按影响判断**。涉及求解器、物理模型、公共接口、默认值、共享算法、数据结构、配置、存档或
内核绑定的运行时改动均属重大改变。更换底层计算库、修改其实现、依赖、并行或编译设置时，
即使 Python 源码未变，只要可能影响本包，也执行同样的回归。仅修改文档、注释或测试且不影响运行时的除外。

**先确认全量范围**。说明原因、范围、预计耗时和资源安排，取得用户明确确认后再启动长耗时回归。
用户已明确要求的范围直接执行，不重复询问。仅要求某个算例、某套测试或针对性验证时，不扩大到其他批次。
未确认时可进行静态检查和轻量针对性验证。所有测试遵守下节资源约束。

以下三项都要完成。命令从含 `zmlx/` 的项目目录或隔离副本执行。

1. **对比新旧版本**。选取受影响的原有脚本和有代表性的边界算例，优先使用未经改写的外部调用。
   固定输入、随机种子、线程数和运行环境，分别保存结果。记录基线与待测版本、`zmlx.__file__`、
   实际加载的内核路径和文件哈希。涉及内核时保留基线并重建待测库，固定同一份 Python 代码单独比较新旧库。
   涉及两侧时另验最终组合。新增功能另用独立判据验证。
2. **全量 verifications**。运行 `python -B -X utf8 -m zmlx.verifications`，逐项检查容差。
   可先用 `--case` 定位问题，用 `--output` 指定独立结果目录。
3. **全量 demos**。运行 `python -B -X utf8 zmlx/demos/test_all_demos.py --jobs N --timeout T`，
   按下节选择并发数，按算例耗时设定单例超时秒数。检查 `test_report.log` 中的通过、失败、错误和超时。
   即使退出码为 0 也可能存在超时，须排查并单独复跑。批量脚本只检查运行状态。
   对受影响的图形核对数据、单位、曲线走势和关键帧。

**判断结果**。根据算例选取终止时间、步数、累计产量、压力、分相流量、守恒误差、时序或空间分布。
事先写明指标和适用容差，按 [CONTRIBUTING.md](CONTRIBUTING.md) 第 3 节执行。基准接近零时用有单位、
有依据的绝对误差。记录实测差异，不得事后放宽容差或覆盖参考结果。出现非预期差异先排查，
只允许已证明的错误修复在所述影响范围内改变已有结果。

**报告**。列出版本、命令、输入、比较指标、最大差异、容差、各批次统计和结果路径。
对失败、超时、缺少基线或用户限定范围而未跑的项目，注明原因和复跑方法。缺少必要证据时明确标为
“未完成验证”，不得宣称全量通过或结果等价。

### 测试记录（必做）

每次测试（demos、verifications、单元测试、针对性检查和新旧版本对比）结束后，都要在
[`test_logs/`](test_logs/README.md) 写一份记录，并在 [`test_logs/INDEX.md`](test_logs/INDEX.md)
最上面加一行。无论通过、失败、超时、只跑了用户限定的范围还是未运行，都必须留档。

- 文件命名为 `test_logs/YYYY-MM-DD-<简短主题>.md`，按 [`test_logs/TEMPLATE.md`](test_logs/TEMPLATE.md)
  填写。同一次改动、同一轮连续测试可以合并为一条记录，但要列出每个命令与结果。
- 至少写清：触发原因与用户确认、改动与基线版本、`zmlx.__file__` 和内核路径/哈希、测试环境、
  资源设置（优先级、并发数及依据、线程限制）、命令与范围、各批次的通过/失败/超时/错误统计、
  关键数值与容差、结果路径、未测项、失败或超时原因、结论和后续动作。
- 状态如实写为 `通过` / `部分通过` / `失败` / `未完成`；只跑子集、缺少基线或用户限定范围时，
  不能写成「全量通过」或「结果等价」。退出码为 0 也要单独检查并记录超时。
- 记录进入版本控制，不删除、不改写历史结论；更正另加带日期的说明。大型 PNG/JSON/原始日志仍放
  临时目录或既有 `results/`，记录里写清路径和复跑命令，关键数字抄进记录。

### 测试进程的资源约束（必做）

测试会启动大量计算进程，**必须确保测试期间电脑不卡死**：

- **最低优先级**：所有测试进程及其子进程都以尽可能低的优先级启动。Windows 用
  `start "" /b /low python ...`（cmd）或等价的 Idle 优先级；Linux / macOS 用
  `nice -n 19 python ...`。不要以普通或更高优先级运行。
- **并发由 CPU 与内存共同决定**：启动前查看物理 / 逻辑核数和当前可用内存，并估算单个算例的
  峰值内存。并发数 `N` 取「物理核数 − 1」与「可用内存的一半 ÷ 单进程峰值内存」二者中的较小值，
  且至少为 1；还要计入单进程自身的线程数，单进程已吃满多核时用 `N = 1` 并限制线程数。
  没有单进程内存实测数据时从 `N = 1` 或 `2` 开始，观察系统响应后再增加。**不要把逻辑核数或
  `os.cpu_count()` 直接当作并发数**——`test_all_demos.py` 的 `--jobs` 默认就是 CPU 核数，
  必须显式传保守值。
- **串行优先、避免叠加**：`python -m zmlx.verifications` 本身串行执行，不要为了快再并行跑多份；
  demos 与 verifications **不要同时运行**。需要时限制 OMP / OpenBLAS / MKL 线程数。
- **运行中监控**：出现卡顿、换页或可用内存紧张时，立即降低并发或停止测试。为每个子进程设超时；
  输出放临时目录，不污染仓库。

## Anti-patterns

- **Delete** test scripts — add new ones
- **Import** from `zml` — use `zmlx`
- **Add** deps to `zmlx/exts/`

## Coding style

- **Imports**: stdlib → typing → zmlx → local. 排序由 **Ruff 的 isort 规则（I001）** 强制，
  配置在 `pyproject.toml` 的 `[tool.ruff]`（PyCharm 的 Ruff 检查读的就是那一节）；
  改完 import 后跑 `ruff check zmlx --select I --fix` 即可。
- **星号导入（2026-11-24 起）**: 只有**包的 `__init__.py`**（再导出层）允许
  `from x import *`，且必须带 `# noqa: F401,F403`；其余文件一律**显式导入用到的名字**
  （转发层用 `__all__` 声明再导出，不要靠 `*`）。
- **Docstrings**: Google-style, Chinese module docs. `"""简述。\n\nArgs:\n    p: 说明\n\nReturns:\n    值\n"""`
- **AI 署名与修改记录（2026-11-15 起，硬要求）**: AI **新建**的函数在 docstring **末尾**写
  `Created by <AI 名字>, <YYYY-MM-DD>`。AI **修改**已有函数时，必须在 docstring 末尾留下
  **具体改了哪些逻辑**的修改记录：`Modified by <AI 名字>, <YYYY-MM-DD>: <改动说明>`，
  不要只写「优化」「修复」这种没信息量的话；改动较多时写成 `修改记录:` 小节。
  目的：看函数文档就知道它是 AI 写的 / 改的、以及改了什么。**只加在函数 docstring 里，
  不要写成普通注释**；模块/文件级的 `Created by` / `Modified by` 照旧写在模块 docstring
  末尾。
- **Signatures**: `fn(P, T)` pressure-first, SI units. `Optional[X]` for nullable. `*` for keyword-only.
- **Validation**: `if x <= 0: raise ValueError(...)` — not `assert` (stripped by `-O`).
- **Naming**: `snake_case` functions, `PascalCase` classes, `_private` modules.
- **Gotchas**: No Chinese in install path; `zmlx/config/` and `zmlx/base/` are deprecated.

### 包名：只有「内容集合」才用复数

⚠️ **不要一看到单数包名就想改成复数。** 判据是**这个包是"装东西的容器"，还是"架构里的一层"**：

| 类型 | 判据 | 例子 | 用法 |
|---|---|---|---|
| **内容集合** | 包里是**同类事物的多个实例** | `fluids`（一堆流体）、`reactions`（一堆反应）、`geometries`、`meshes`、`demos`、`utils`、`ui/widgets` | ✅ **用复数** |
| **架构分层 / 缩写** | 它是**层级坐标**，或本身就是**约定俗成的缩写** | `ui`、`io`、`exts`、`tfc`、`fem`、`fig`、`plt`、`pg`、`scen`、`ptree`、`base`、`config`、`data`、`system`、`matlab` | ❌ **保持原样** |

**为什么分层名/缩写不动**：

1. **缩写的复数形式往往认不出来** —— `scen` 是 `scenario` 的缩写，改成 `scens` 是个**英语里不存在、编程圈也无先例**的词，比原名更难懂。（`algs` 是例外：`algorithms → algs` 在算法库里有惯例。）
2. **层级名用单数/缩写是通行做法** —— 没人会把 `ui` / `io` / `exts` / `tfc` 改成复数；单挑其中一个改反而破坏一致性。
3. **收益小于代价** —— 这类包往往文件多（`scen/` 有 131 个），改名要动一大片加全套垫片，而外部使用极少。

⚠️ **要改就整批改，不要只挑一个。** 只把 `scen` 改成 `scens`、而 `exts`/`tfc`/`ui` 保持单数，是**最差的结果** —— 既不统一，又多了个认不出的名字。

⚠️ **改名必须留兼容垫片**：旧路径保留为转发层，**导入即发 `DeprecationWarning`**，
并写明**确定的删除日期**（惯例：改名之日起**一年**，如 2026-10-16 改名 → 2027-10-16 删除）。
垫片用「模块级 shim + 子包 shim + 包级 PEP 562 `__getattr__` 惰性转发」三层齐备，
且 `__init__.py` **不可省略**（没有它旧包就不是包，所有老路径全失效）。

⚠️⚠️ **删除任何"已弃用"的包之前，必须连外部工作区一起搜** ——
**「本仓没人 import」不等于「没人用」**。本项目曾因此误删 `ui/GuiBuffer.py` 与 `zmlx/demo`，
事后核对 `igg-hydrate-works` 下 **12 个项目、432 条导入语句**才发现有**外部引用**，只能恢复。
所以：① 搜范围要包含外部项目；② 改完用**基准提交反推全量清单**逐个验证，
而不是"看代码觉得没问题"（那样会漏掉别名、`get_path` 这类直接赋值、以及
`os.path.join(..., 'demo', ...)` 这种 import 检查看不见的**字面量路径**）。

### 警告：一律用 `zmlx.system.warn`，不用标准库 `warnings.warn`

⚠️ **本仓（`zmlx/`）内除 `zmlx/system/` 自己以外，发警告一律用**
:func:`zmlx.system.warn`，**不要**写 `warnings.warn(...)`，也**不要**再用
`import zmlx.algs.sys as warnings` 这种别名（那是历史写法，2026-10-17 已全量迁移完毕）。

```python
from zmlx.system import warn          # ✅

warn('``zmlx.alg`` 已弃用（2026-10-16）：…')
warn('参数越界，已改用默认值', UserWarning, stacklevel=2)
```

**为什么**

`zmlx.system.warn` 在 `warnings.warn` **之外多做一件事**：把这条警告**记到日志并保留标记**
（`log(tag=...)` → `app_data.add_tag_today`，同一标签**当天只记一次**）。于是作者能回答一个
光靠警告问不出来的问题 ——「**这个东西标了弃用，到底还有没有人在用**」：只有一条条
`DeprecationWarning` 飘过去，是看不出"该不该删"的；而"今天有没有被用到"是**可查的**。

⚠️ **「当天只记一次」是刻意的**：需求是「知道**是否**用过」，不是「用了多少次」。
所以不要为它另做计数机制 —— 去重正好就是需要的语义。

**范围与例外**（重要）

| 范围 | 做法 |
|---|---|
| `zmlx/` 下**除** `zmlx/system/` 以外 | ✅ **必须**用 `from zmlx.system import warn` |
| `zmlx/system/` 内部 | ❌ **不要**这么写 —— 它就是 `warn` 的定义处，自己导入自己会**循环导入**（依赖链 `_warn → _log → _app_data`，实测报 `partially initialized module`） |
| 需要 `warnings` 的**其它**能力（`simplefilter` / `catch_warnings` / `filterwarnings`） | 照常用 `import warnings` —— 本约定只管 **`warn`** |

**三条实操要点**

1. **导入必须在调用之前**。垫片常见写法是「先发警告、再转发」，所以 `from zmlx.system import warn`
   要放在模块**最上面的 import 区**（紧跟 docstring），不能跟着下面的转发 import 一起放 ——
   否则 `warn(...)` 运行时 `NameError`。2026-10-17 的迁移**真的踩过这个坑（297 个文件）**。
2. **`stacklevel` 语义不变**：`warn()` 内部是 `warnings.warn(..., stacklevel=stacklevel + 1)`，
   所以原来写 `stacklevel=2` 的地方**原样保留 2** 即可，警告位置与改造前完全一致。
3. **`warn()` 的默认 `category` 是 `None`**（= 普通 `UserWarning`），而 `warnings.warn` 默认是
   `UserWarning` —— 两者一致，不必特意传。弃用请显式传 `DeprecationWarning`。

⚠️ **改完自检**：用 AST 确认「每个文件的 `from zmlx.system import warn` 行号 < 第一处
`warn(` 调用行号」，别只用正则 —— 多行调用、别名、条件分支都会骗过正则。
