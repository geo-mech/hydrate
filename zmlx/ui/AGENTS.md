# AGENTS.md

**`zmlx/ui/`** 的规范补充页：**界面元素的注册 / 转发** + **控制台与线程模型**。

⚠️ **控件怎么写**不在本文件里 —— 控件骨架、命名、导入顺序、右键菜单、线程生命周期契约、
`refresh()` 的性能约束、自测与验收，一律看 [`widgets/AGENTS.md`](widgets/AGENTS.md)
（那是全仓控件的唯一规范来源；[`tabs/AGENTS.md`](tabs/AGENTS.md) 补充「哪些控件归 `tabs/`」）。
本文件回答**两件事**：① 新增的界面元素要不要在 `__init__.py` 里转发（§1–§5）；
② **后台线程怎么安全地动界面**、控制台的执行模型（§6）。

界面及其子目录遵守[包级兼容与回归约定](../../AGENTS.md)。保留现有脚本和外部插件使用的
导入路径、命令名、参数、返回值以及同步和异步语义。涉及仿真配置或结果显示时，用相同输入
核对传给求解器的值和界面呈现的数据，检查无头运行仍可用。历史迁移记录不构成新的破坏性改动授权。

## 1. 默认**不**转发（2026-10-16 起）

⚠️⚠️ **新增的界面元素 —— 控件、对话框、工具模块、`setups` 动作 —— 默认一律
不在任何 `__init__.py` 里转发（不追加 import、不加 `__getattr__`、不进 `__all__`）。**
需要用它时，写**子模块路径**直接导入：

```python
from zmlx.ui.tabs.about import About                       # ✅ 子模块路径（默认这样写）
from zmlx.ui.plugins.image_browser import ImageBrowser  # ✅
from zmlx.ui.tabs import About                             # ❌ 新元素不要靠这条
```

### 为什么

| 理由 | 说明 |
|---|---|
| **导入期副作用** | `__init__.py` 是**导入期**就执行的：往里加一行，就等于让每一个 `import zmlx.ui.tabs` 的人都**被迫**付这次导入的代价。控件越重（可选依赖、大表、联网）越明显 |
| **循环导入** | 这正是 2026-10-16 真实踩到的坑：`widget/__init__.py`（当时还是真控件包）静态转发 `tabs/` 的名字，而 `tabs/code_history_view` / `output_history_view` / `readme_browser` 又在自己**顶层** import `widget/` 的底层控件 ⇒ 抛 `cannot import name ... from partially initialized module`。**不转发就没有这个环** |
| **无头模式** | `import zmlx.ui.utils` 曾因转发了「要求 Qt 存在」的模块，在无头模式下直接失败（见 `utils/__init__.py` 的说明） |
| **公共 API 只增不改** | 一旦某名字进了 `__init__.py` 就成了事实上的公共 API，**再也删不掉**；子模块路径没有这个包袱 |

⚠️ **注意「不转发」不等于「不能是顶层控件」。** 归属判据（顶层性 vs 底层组件）看的是
**它会不会被别的控件当子控件用**，与「有没有被 `__init__` 转发」**无关**。
`ImageBrowser` 就是现成范例：它是顶层控件、**已挂菜单**，也**没有**进 `tabs/__init__.py`。
⚠️ 2026-10-30 起它连 `tabs/` 都不在了 —— 控件与入口一起住进
`plugins/image_browser.py`（只服务那一个可关闭的插件 ⇒ 按 `plugins/AGENTS.md`
§0.2「独立、完整」并入）。**它的归属变了，但「不转发」这条规矩没变**。

## 2. 那什么时候才转发

只有一种情况：**为了「不断老路径」**。

`widget/`（整个包）与 `tabs/__init__.py` 里现有的转发，是 2026-10-16「控件分家」那次
留下的**兼容层**（老路径 `from zmlx.ui.widget import About` 等），**已弃用、2027-10-16 删除**
（详见 [`tabs/AGENTS.md`](tabs/AGENTS.md) §5）。它们是**历史包袱**，不是范例 ——
**新代码不许再往里面加名字**。

判据很简单：**「如果我不加这一行，会不会有人原来的代码就坏了？」**
- 会（老路径已被外部脚本 / 历史 `gui_restore` 用着）→ 才考虑加，且要写明弃用日期；
- 不会（**新元素**）→ **一律不加**。

## 3. 挂到界面上：走 `setups/`，不动 `main.py`

给界面新增一个**入口**（菜单项、命令）时，**不要**去改 `main.py`（那个文件 2760 行，
是所有界面的共用枢纽）。放到 [`setups/`](setups/)：它就是「**必须加载**的装配」
的落脚处。

⚠️ **本章只讲「放哪」**。**怎么放**（`@execute_once`、模块顶层不许有语句、必须登记到
`__init__.py`、启动顺序契约、加菜单项前的三问）在
[`setups/AGENTS.md`](setups/AGENTS.md) —— 那里是唯一来源，本节不复制。

⚠️ **先判一次「能不能关」**（判据与完整对照表见那份文档 §1）：

| 关掉它，软件还能不能正常用？ | 放哪 |
|---|---|
| **不能** | [`setups/`](setups/)（必加载） |
| **能** | 插件：[`plugins/`](plugins/AGENTS.md) 或 `scen/<包>/zml_plugin.py` |

⚠️ 两者**运行环境几乎完全一样**（都在 `__console_kernel` 里、console 线程、`MainWindow`
构造之后、都走 `gui.xxx`）—— 唯一的分界线就是上面那个「能不能关」，不是「重不重要」。
（⚠️ 彩蛋 `tetris` 已随两个游戏搬进 `zmlx/scen/easter_eggs/`，不再从本目录挂。）

```python
# zmlx/ui/setups/xxx.py  —— 完整要求见 setups/AGENTS.md §2
from zmlx.system import execute_once

@execute_once(file=__file__)
def setup_ui():
    from zmlx.ui import gui
    gui.add_func('show_xxx', _open)                     # 命令（给 gui_restore 重放用）
    gui.add_action(menu='显示', name='xxx', text='……',
                   slot=show_xxx, overwrite=False)    # 菜单项：已存在就跳过
```

常用命令的精选清单（约 40 条，含无头行为与「模块级函数 vs `gui.*` 命令」的差别）见
[`gui_api.md`](gui_api.md)；全量以**源码 docstring** 为准（无头也能读，见那份文档 §9），
GUI 里的 `gui.show_api_doc()` 只是它的图形化渲染。无头枚举全部命令：
`python -m zmlx gui_api [--json] [--grep 关键字]`（静态扫描，不需要 Qt）。

⚠️ **`overwrite` 的含义**（2026-10-27 由 `overwritable` 改名，完整说明见
[`plugins/AGENTS.md`](plugins/AGENTS.md) 的「`overwrite` 到底管什么」）：

| 取值 | `name` 已被占用时 |
|---|---|
| `True`（默认） | **就地覆盖**已有那条（重设槽 / 图标 / 提示 / 文字 / 快捷键），菜单里始终只有一条 |
| `False` | 发一条 `UserWarning` 并**跳过**，已有那条**保持原样** |

本目录的 setup **建议显式写 `overwrite=False`**：它表达「**只挂一次**」，与上面的
`@execute_once` 互为保险 —— 万一被「临时加载」和「启动」各跑一遍，也不会把条目改掉
或挂出第二条。

写完**还要**在 [`setups/__init__.py`](setups/__init__.py) 里按现有
`try/except` 风格加一段调用（那里是**唯一**需要登记的地方 —— 那不算「转发公共 API」，
而是「让装配层知道有这个 setup」，正是 `setups` 的用途）。

⚠️ **三个必须注意的点**（都是真踩过的，细节见 `plugins/image_browser.py` 的模块文档）：

1. **命令名要与 `MainWindow` 的方法名不撞车** —— `__init_gui_api` 会把主窗口的**所有公开
   方法自动注册**进命令表，撞名会把那个方法悄悄顶掉；
2. **命令名一旦发布就不能改** —— 标签页状态里存的就是 `gui.show_xxx()` 这串原文，
   重启时按原文重放（`gui_restore`）。要改就得照
   [`plugins/user_admin.py`](plugins/user_admin.py) 末尾那样留旧名别名；
3. **`oper` 里不要放有副作用的动作** —— `get_widget` 每次调用都会跑到它（点菜单也不例外），
   放个 `refresh()` 就等于「点一次菜单重扫一次」。

## 4. 现状速查

| 位置 | 是否转发 | 说明 |
|---|---|---|
| `ui/__init__.py` | 转发**极少**（`gui` / `plot` / `break_point` …） | 这是**门面**，外部唯一该用的入口；**只增不改**，新元素别往里塞 |
| `ui/widgets/__init__.py` | 静态转发底层控件（**真控件在这儿**） | 新代码用它。⚠️ 例外：`CoreParallelEdit`（2026-10-31 按用户要求加入包级转发，原只能走 `widgets._parallel` 子模块路径） |
| `ui/widget/`（整个包） | **纯兼容垫片**：转发到 `widgets/` 与 `tabs/` | ⚠️ 导入即发 `DeprecationWarning`，**2027-10-16 删**；zmlx 内部**不得**再从这里导入 |
| `ui/tabs/__init__.py` | 静态转发 27 个顶层控件中的一部分 | ⚠️ 同为**兼容层**；**新控件不要加进去**（`ImageBrowser` 就没加） |
| `ui/utils/__init__.py` | 转发需要 Qt 的基础设施 | 见该文件 docstring：「三条转发」与「两条不转发」 |
| `ui/setups/*` | **不**转发 | 靠 `setups/__init__.py` 的 `setup_ui()` 登记 |
| [`ui/plugins/`](plugins/AGENTS.md) | **不**转发 | 机制（`_alg` / `_registry`）不对外暴露；`_` 开头的是机制、其余 `.py` 是插件，由启动时 `exec` 加载，不走 `import`。加插件的规范见 [`plugins/AGENTS.md`](plugins/AGENTS.md) |

## 5. 历史

- **2026-10-16（同日）**：控件包 **`zmlx.ui.widget` 改名为 `zmlx.ui.widgets`**（单数与
  Qt 自己的 `QtWidgets` 太像，极易看错）。旧名整个包变成**兼容垫片**：
  它把**所有**老路径都转发过来（底层控件→`widgets/`、顶层控件→`tabs/`，
  共 44 个模块 + 包级名字），导入即发 `DeprecationWarning`，**2027-10-16 删除**。
  ⚠️ 这也让「哪里是兼容层」变得一眼可见：**整个 `widget/` 就是**。
- **2026-10-16**：确立本约定「**新增界面元素默认不在 `__init__` 转发**」。
  同日 `ImageBrowser` 挂菜单时即按此办：挂载点 `plugins/image_browser.py` 按子模块
  路径导入 `zmlx.ui.tabs.image_browser.ImageBrowser`，**没有**动 `tabs/__init__.py`。
  此前 `widgets/AGENTS.md` §2「注册」一节写的是相反的规则（「想让
  `from zmlx.ui.widget import XxxView` 可用就追加一行 import」），已改为指向本文件。
- **2026-10-30**：`ImageBrowser` 连同它的 `tabs/image_browser.py` **整体并入插件**
  `plugins/image_browser.py`，原文件删除、**不留垫片**（已核实全仓与外部工作区
  都没有别处 import 它）。⚠️ 这条不影响 §1 的规矩，反而印证它：控件「归 `tabs/`」从来
  不是「不转发」的对立面 —— 归属看顶层性，转发看是否需要不断老路径，与住址无关。

## 6. 控制台与线程模型（2026-10-20 实测补写）

**一句话**：界面上跑长任务的地方只有**一个线程槽位**（控制台内核），而所有「从别的线程
动界面」的操作都必须经过 `gui` 缓冲区。这一章说的是这两件事的边界与用法 —— 写插件、
写菜单动作、写带后台线程的控件之前先读它。

> **`Console` 仍是长任务唯一槽位，而且全进程只有一个实例（单例）**
>
> - **只跑「非常耗时」的计算任务**：仿真、批量计算这类**要能被暂停/停止**、动辄几分钟
>   到几小时的工作。短任务 / 工具性后台动作**不归它** —— 并发短/中任务用 §6.8 的
>   `thread_runner`，一次性 GUI 操作用 `gui.add_task` / `gui.call`（§6.2）。
> - **全局唯一**：`MainWindow.console` 是整个进程里**唯一**的 `Console`，在
>   `MainWindow.__init__` 里创建、与主窗口同生命周期。**不是**「每个标签页一个」，
>   也**不是**「每个任务一个」。所以暂停 / 停止 / `gui.is_running()` / 运行历史 /
>   输出面板 / `app_data.space` 全都只有一份，而且都属于这一个实例。
> - ⚠️ **不要 `Console(...)` 新建第二个实例**：构造函数**不做**单例检查（不会报错），
>   但周边全是按「只有一个」写的 —— 第二个实例暂停不了、停不了、界面上看不见，输出
>   与运行历史还会串。「控制台忙时还想再跑一个」的正确答案是 §6.8，不是第二个 `Console`。
>
> 这里说的「长任务」指仿真、批量计算这类**要能被暂停/停止**、动辄几分钟到几小时的工作。
> **这句话不因新增工具而改变**：2026-10-20 加入的 `zmlx.ui.utils.thread_runner`（§6.8）
> 只解决「**多个短/中任务并发**」（扫描目录、加载图片、批量小请求），**不是** `Console`
> 的替代品 —— 它不接管工具栏的「暂停 / 继续 / 停止」（那三个按钮只对 `gui.break_point()`
> 生效），也不参与 `Console.thread` 的单槽位记账，两者**互不知情**。
>
> 于是三条边界，写代码前先确认自己没越界：
>
> 1. **别把长任务塞进 `thread_runner`** —— 它停不下来，只能「取消 + 放弃」（§6.8）；
> 2. **别把并发短任务塞给 `gui.start`** —— 单槽位，第二个请求被直接丢弃（§6.3）；
> 3. **更不要自己写 `QThread` 子类** —— 既有的 17 处属历史遗留，新代码走 §6.8。

### 6.1 涉及的角色

| 角色 | 位置 | 线程亲和性 |
|---|---|---|
| `MainWindow` | `main.py` | GUI 线程（它就是 `sys.stdout`，见 §6.4） |
| `Console` | `console.py` | GUI 线程（`QObject`，`parent=MainWindow`）；**全进程唯一实例**（`MainWindow.console`，见本章开头） |
| `ConsoleThread`（`QThread`） | `console.py` | **内核线程**：用户脚本/长任务真正跑的地方 |
| `GuiApi` | `utils/gui_api.py` | GUI 线程；**命令桥**：非 GUI 线程的调用在这里被搬到 GUI 线程 |
| `TaskProc` | `utils/task_proc.py` | GUI 线程；**异步队列**（丢下就走，拿不到结果）。⚠️ 全仓**只剩一个实例**：`MainWindow.task_proc`（`gui.add_task` 的落地）。`TabWidget` 曾经也各有一个，2026-10-30 已删（理由见 §6.2 末条） |
| `OutputWidget` | `widgets/output_widget.py` | GUI 线程；右侧常驻的「控制台」标签（§6.5） |
| `ThreadRunner` | `utils/thread_runner.py` | 无 Qt 依赖；**daemon 线程**（不是 `QThread`），每个任务一条，完成回调由信号泵回投 GUI 线程（§6.8） |

### 6.2 四条通道，怎么选

| 想要 | 用什么 | 谁执行 | 同步？ | 拿得到返回值/异常？ |
|---|---|---|---|---|
| 改界面（有现成导出函数） | `gui.xxx(...)` | GUI 线程 | ✅ 阻塞等 | ✅ |
| 改界面（**没有**导出函数） | `gui.call(func, ...)` | GUI 线程 | ✅ | ✅ |
| 跑长任务（脚本、仿真） | `gui.start(func, post_task=...)` | **内核线程** | ❌ 立刻返回 | 结果在 `Console.result` |
| 只是「稍后在 GUI 线程跑一下」 | `gui.add_task(func)` | GUI 线程 | ❌ | ❌（异常只打印） |

`gui.xxx` / `gui.call` 走的都是 `GuiApi.command`：**为这次调用就地新建一个通道**，把
「命令名 + 参数」写进去，`emit` 一个**携带该通道对象**的信号，由 Qt 的信号/槽把执行搬到
GUI 线程；调用线程**阻塞等待**，返回值与异常原样带回（实测：`gui.call` 与 `gui.command`
的 `QThread.currentThreadId()` 都与主窗口相同，而内核线程是另一个 id）。

⚠️ **没有并发上限**（2026-10-30 起）：通道一次调用一个、用完即弃，既不进池也不复用，
因此不需要「是否被占用」的检查，也不存在「用满就丢」。旧实现是 20 个通道的池，用满时打印
`Gui Command Ignored: ...` 并返回 `None`；该路径已删除，**现在不会再有这条打印**。
附带好处是**嵌套天然安全**：外层与内层调用是两个不同对象，互不干扰（实测 48 线程 0 丢弃，
且 `a` 内部调 `b` 正常返回）。

⚠️ **这条仍然成立**：`command` 是**同步**的，所以 GUI 线程内调用是「直连就地执行」，
跨线程则是「后台线程单向等 GUI 线程」。由此推出一条禁忌 —— 别在持有锁时调 `gui.xxx`，
也别让 GUI 线程去等一个正在调 `gui.xxx` 的后台线程。

⚠️ `gui.channel_n()` **已弃用**（2026-10-30，恒返回 0，2027-10-30 删除）：
它原本返回通道池大小，池没了就没有意义。

⚠️⚠️ **`gui.mark_direct(key)` 默认不要用**（2026-10-23 定，这条是被踩过一次才写下的）：
它把某条命令登记成「**is_direct**」，于是 `gui.<key>(...)` **不在 GUI 线程执行，而是在
调用者线程直接执行**（见 `gui_buffer.py` 的 `mark_direct` / `GuiApi.command` 的
`is_direct` 分支）。去掉的那一步**正是**「派发到 GUI 线程」。

⚠️ **判据只有一条：函数体不触碰任何 Qt 对象。** 目前全仓**只有 `window`** 符合
（`lambda: self`，只返回 `MainWindow` 实例本身）。

⚠️ **它只在「非 GUI 线程调用」时才有差别**：GUI 线程内调用，正常路径本来就是直连、
就地执行，登不登记一样。所以 `is_direct` 的全部意义都落在后台线程那条路上 ——
而那正是最危险的一条。

它换来的是**确定的延迟上界**（2026-10-30 实测：GUI 线程在槽里阻塞 1.5 s 期间，
从后台线程调 `gui.window()`）：

| 走法 | 耗时 |
|---|---|
| `is_direct`（登记后） | **0.023 ms** |
| 正常派发 | **1200 ms**（一直等到 GUI 回到事件循环） |

两者拿到的是**同一个窗口对象** ⇒ 正确性无差别，差别只在延迟。而「GUI 忙」须指
**阻塞了事件循环**（长槽里的计算 / IO）；模态对话框自带事件循环，不会拖住排队的调用。

⚠️ **2026-10-30 撤掉了 `edit_in_tab` / `reg_file_type` 两条登记**：前者全部工作就是调
`gui.get_widget(...)`（登记成 direct = 在后台线程里调 GUI 命令，绕一圈没有收益），
后者只做注册、GUI 线程执行一样快 —— **它们换不到上表那个延迟收益，只会多一份
「在后台线程执行」的风险面**。通道池取消后（v1.9.9），连「省一个通道」也不再是理由。

❌ **凡是会建控件、碰窗口、读标签容器的命令，哪怕它只是「转发」，也不能登记**：
登记后后台线程（控制台 / 插件）调 `gui.xxx()` 就**当场在后台线程里**建控件 —— Qt 控件
只能在 GUI 线程碰，轻则不刷新、重则崩，而且不可复现。

⚠️ **「它只是转发、多绕了一跳」不构成理由**（2026-10-23 因此把 14 条插件命令登记过、
当日撤销）：命令表里放的往往是**插件函数本身**（`gui.add_func` 后写覆盖），主窗口经
`gui.xxx` 是「GUI 线程内直接执行 + 它自己再派发一次 `get_widget`」—— 那一跳是必须的，
不是白跳。只有插件被禁用、命令表里仍是 `MainWindow` 的方法时才多绕一跳，代价只是一句
`print`，不值得为它牺牲线程安全。

📌 **口诀**：**要动界面就走通道（派发到 GUI 线程）；`mark_direct` 只留给「本来就不需要
GUI 线程」的东西。** 在 GUI 线程里嫌多一跳，正确的做法是**直接调那个对象**
（`w.show_timer()`），而不是把 `gui.show_timer` 改成直调。

⚠️ **`TabWidget` 曾经的「每个容器一个 `TaskProc`」已于 2026-10-30 删除**（`top_tabs` /
`right_tabs` 各一个），`TabWidget.add_task` 一并**直接删除**（复核过：全仓与外部工作区无调用方，
`.add_task` 的其它命中都指向 `MainWindow.add_task` / `gui.add_task`）。
理由不是「省一个对象」，而是**它是假的异步**：两处投递都在 `get_widget` 里，而 `TaskProc.add`
的 `emit` 是 `AutoConnection` —— GUI 线程内是**直连、就地执行**，和直接调 `oper(widget)`
一模一样（实测两条分支都是 `oper` 先于函数返回）。留着只会让人以为「标签容器也有自己的
异步通道」，从而误判时序。⚠️ **反过来说：`get_widget` 的 `oper` 必须是同步的** ——
`zmlx/pg/plot2.py`、`plot3.py` 的 `make_fn` / `get_widget` 都靠它立刻拿到结果，改成
`QTimer.singleShot(0, ...)` 会让它们全部返回 `None`（实测）。

**⚠️ 出口只有一个：`gui.xxx(...)`，不要 `gui.get().xxx()`（2026-11-02 定）**

```python
gui.list_all()                  # ✅  __getattr__ -> Agent -> command('list_all')
gui.get_func('plot')            # ✅
gui.get().list_all()            # ❌  绕过派发层
```

`gui.xxx` 这个**属性访问本身就是契约**：`GuiBuffer.__getattr__` 返回 `Agent`，于是
「命令不存在」只有一处处理点（`GuiApi.__proc` 抛 `RuntimeError`），跨线程调用也由它
自动搬到 GUI 线程。`gui.get()` 返回的是 `GuiApi` 实例，拿它再调方法就绕过了这一层 ——
GUI 线程里看不出差别，后台线程里等于直接读一个属于 GUI 线程的对象，**没有任何保证**。

**判据**：名字出现在 `gui.list_all()` 里 ⇒ 一律 `gui.名字(...)`。
`GuiBuffer` 自己的显式方法（`command` / `call` / `start` / `add_task` / `exists` /
`mark_direct`）**不是**命令表里的命令，照常用。完整说明与反例在 `gui_buffer.py` 的
模块文档；`GuiApi` 那一侧不要直接交给外部代码用（见 `utils/gui_api.py`）。

### 6.3 单任务约束（硬约束，2026-10-20 实测）

`Console` 只有**一个** `thread` 槽位，`start_func` 的第一件事是：

```python
if self.is_running():
    play_error()      # 响一声
    return            # 直接丢弃，不排队、不抛异常
```

实测：一个任务在跑时再调 `gui.start(...)`，第二个任务**根本不会执行**（标记列表保持空）。

⚠️ 这里的「只允许一个」指**这个机制**（控制台的线程槽位），不是「进程里只能有一个线程」——
界面里本来就有别的工作线程（图片浏览的扫描/解码、插件列表的 `_ScanWorker` 等）。它们
**不能**借控制台跑长任务，动界面同样要按 §6.4 走 `gui.*`。控制台线程的优先级由设置决定
（`load_priority()`，实测默认 `LowPriority`）—— 刻意不与界面抢 CPU。

推论（每条都踩过或会踩）：

1. **调 `gui.start` 之前必须自己判 `gui.is_running()`**，并把「忙」明确告诉用户。
   否则用户看到的是「点了没反应」——插件页的「临时加载」就是这么处理的
   （`plugin_list_edit._on_load_clicked`：忙时 `gui.status('控制台正在执行其它任务…')`）。
2. **不能在任务体里再 `gui.start`**（自嵌套）：要么被丢弃，要么把外层顶掉。
   要串行就在**同一个** `func` 里顺序写。
3. **「跑完再做」用 `post_task`**，不要再 `start` 一个。`post_task` 由
   `Console.__kernel_exited`（GUI 线程的槽）调用；普通 `Exception`、`SystemExit`
   等通常也会执行，但**只对已接受的任务**执行（忙时丢弃 / 文件不存在 / `code=None`
   不执行，详见 `Console.start_func`）。所以它是「恢复按钮 / 状态栏」的地方。
   需要「任务没启动也要执行」的清理，用 `gui.start(..., on_cleanup=...)`：
   它在被拒绝时立即执行、任务结束时（`post_task` 之后）也执行，最多一次。
4. **`Console.start_func` 必须在 GUI 线程调用**（它要建 `QThread`、连信号、改
   `self.thread`）；`gui.start(...)` 会先派发到 GUI 线程，所以**从后台线程调
   `gui.start` 是安全的**。直接调 `Console.start_func` / `MainWindow.start_func`
   不会派发 —— 那种写法才必须在 GUI 线程。
5. 界面侧的配套：`操作 → 运行` 的 `is_enabled` 就是 `not is_running()`；暂停/继续/停止
   也都按 `is_running()` 开关（见 `main.py` 的 `console_exec` / `console_pause` …）。
6. **「多个短/中任务并发」不归本节管** —— 单槽位只约束「长任务」。要并行跑几个短任务，
   用 §6.8 的 `thread_runner`；反复调 `gui.start` 是错的，第二个必定被丢。

⚠️⚠️ **为什么不要「再 `Console(self)` new 一个」**（2026-11-17 评估，用户问过）

`Console` 类本身没有类级可变状态，两个实例在 Qt 层面能共存。但「只有一个实例」这条假设
写在**周边**，直接新建第二个会踩下面这一串（前两条是硬伤，后三条是串台）：

| 位置 | 后果 |
|---|---|
| `GuiApi` 在 `MainWindow` 构造时**绑定**这一个实例的 `BreakPoint` / `flag_exit`（`main.py` 的 `GuiApi(widget, console.get_break_point(), console.get_flag_exit())`） | `gui.break_point()` 只认第一个实例 ⇒ 第二个**暂停不了 / 停不了**；反过来，暂停第一个会把第二个的线程一起卡住，停止第一个会让第二个在断点抛 `KeyboardInterrupt` **被误杀** |
| `is_running()` / 工具栏 enable / 运行状态灯 / `kill_thread` / `closeEvent` 全看 `MainWindow.console` | 第二个实例在界面上**完全隐形**；**关窗时不会问「内核还在跑」** ⇒ 线程随窗口析构，`QThread: Destroyed while thread is still running`（进程直接 abort，不是异常） |
| `app_data.space` 是**全局唯一**的 dict（`start_func` 还会改写它的 `__file__` / `__name__`） | 两个任务共享命名空间、互相覆盖变量与 `__file__`，行为不可复现（GIL 保证不内存损坏，但语义已乱） |
| `OutputWidget` 只有一块，`Console.__kernel_exited` 会调 `flush_pending()` | 第二个结束时把第一个**还在写的半行**提前冲掉，破坏行缓冲（图片标记可能变成原文） |
| 运行历史 `add_exec_history` 是全局的 | 第二个的任务会进第一个的「运行上一次」，`start_last` 在新实例上重放旧实例的代码与 `post_task` 闭包 |

结论：想「多个可独立暂停/停止的长任务」= **接口级改造**（`GuiApi` 按线程反查所属
console、`is_running` 拆分、输出流与历史分组、关窗检查全部），不是多 `new` 一个对象就行；
只是想「忙的时候再跑一个短任务」⇒ §6.8 的 `thread_runner`。

### 6.4 内核线程里动界面：规则

**只能用** `gui.xxx(...)`、`gui.call(func, ...)`、`print`。**不能**直接
`widget.setXxx(...)`（Qt 控件只能在 GUI 线程碰：轻则不刷新，重则崩，且不可复现）。

- **`gui.call` 是「没有导出函数时」的出口**。它执行的是你给的任意 callable，所以闭包里的
  控件访问也发生在 GUI 线程：

  ```python
  gui.call(self.btn.setEnabled, False)
  gui.call(lambda: self.label.setText(f'进度 {n}%'))
  ```

  ⚠️ 它是**同步**的：调用线程会等到 GUI 线程执行完。**绝不要**在持有锁时调它，也不要
  让 GUI 线程去等一个正在调 `gui.call` 的内核线程 —— 那是教科书式死锁。只要「稍后跑」、
  不要结果，用 `gui.add_task`。

- **`print` 是安全的**：`MainWindow` 自己被设成 `sys.stdout`（`main.py` 的 `__on_init`），
  它的 `write()` 把**整段**文本 `add_task` 到 GUI 线程再写控件（跨线程直接
  `isVisible()` 都是未定义行为，见那里的注释）。所以内核里 `print` 不需要额外处理。

- **`gui.break_point()` 是「暂停/停止」唯一的生效点**：内核线程在这里**阻塞**等「继续」，
  而 GUI 线程**径直返回**（`BreakPoint.pass_only`，按调用者身份区分 —— 否则 GUI 线程会
  自己等自己，界面彻底冻死）。长循环里必须放，否则「暂停」「停止」按了也没用。
  实测：暂停期间内核在 `break_point` 停住（0.5 s 内一圈都没多走），恢复后继续。

- **`gui.progress` / `gui.show_attrs`**：显示在右侧控制台标签里，内核里直接调即可。
- **`gui.status(text)`**：左侧状态栏的一行字（`statusBar().showMessage`）。
- **`gui.information` / `gui.question`**：模态对话框。`command` 是同步的，所以内核会
  **阻塞到用户点掉**为止（这本身就是一次「断点」）；`gui_buffer` 模块级的同名函数
  （`from zmlx.ui.gui_buffer import information`）还会先显式 `break_point()`；
  无界面时 `question` 退化为终端 `input()`。

### 6.5 右侧「控制台」标签（`OutputWidget`）

- 位置：`MainWindow.right_tabs`，标题「控制台」，`closeable=False`（**常驻、不可关**），
  由 `get_output_widget()` **懒创建**（第一次用到时才建）。
- 承载四样东西：`print` 输出（支持 ANSI 着色）、`progress` 进度条、`show_attrs` 属性表、
  底部的**命令行**（`>>>` 输入框，在控制台线程里 `eval`/`exec`，namespace 就是
  `app_data.space` —— **与脚本共用**，所以命令行里能拿到脚本刚定义的变量）。
- 面板**没打开**时，`print` 的**首行**会同步显示到左侧状态栏（`_write_output`），否则用户
  看不见脚本输出。这是「常驻到最后一次输出」的常显消息，不是 3 秒即逝的 toast。
- ⚠️ **`gui.add_message(...)` 不是控制台输出**：它写进「消息」标签/对话框并**落盘**
  （`tabs/message.py`，最多保留 50 条），用于「出了问题需要回看」的消息，别拿它刷日志。

#### 控制台图片标记（2026-11-02）

`print` 里**独占一行**的标记会被渲染成图片，语法见 `widgets/output_widget.py` 的模块文档：

```python
print('[[image: path="a.png", w=640]]')
print('[[image: a.png]]')                       # path 可省引号
```

四条设计约束（改之前先读）：

1. **图片就是一个超链接，控件不管理任何数据**：只把**绝对路径**填进
   `QTextImageFormat.name`，**不** `addResource`、不编码、不缓存、不复制 ——
   **唯一例外**是下面第 5 条的「大图预览缓存」，那是**为了不让文档按原分辨率解码**
   才必须做的。
2. **保存 / 恢复本身不碰图片数据，但要改写图片路径**：`save_text` / `load_text` 对图片
   **不存任何数据**，也不复制图片文件；但存的时候要把 `src` 改回原图路径
   （`get_html` → `_html_with_original_src`），读的时候要换回预览路径
   （`set_html` → `_rebind_images`）。⚠️ 早期版本这里写的是「图片零特殊处理、别给它们
   加图片逻辑」—— 那是在「文档直接存原图路径」的阶段成立，**大图缓存引入后就不成立了**，
   照那句办会让历史里只剩哈希文件名。
3. **文件不存在 / 不是图片 / 超过 30 MB ⇒ 原位显示文本**，只留一行灰字 `[图片] <路径>`，
   不画裂图、不弹窗、不报错。
4. **`_trim()` 不为图片做任何事**：图片在 `characterCount()` 里只算 1 个字符，
   显示宽度不参与计数，裁剪行为与没有图片时完全一致。
5. **大图先缩、再显示**（2026-11-02 改）：`QTextImageFormat.name` 指向哪个文件，
   `QTextDocument` 就按那个文件**原分辨率解码** —— **缩小显示不等于省内存**。
   所以像素数超过 `MAX_CACHED_PIXELS`（1000×1000）的图，先用
   `QImageReader.setScaledSize` **解码到长边 1000**、写成缓存文件，文档指向缓存。

⚠️ **「能不能显示」只看文件大小，不看像素**（2026-11-02 与用户确认）：判据是
`_ImageFit.MAX_FILE_BYTES = 30 MB`。原先「超 3200 万像素就整张丢弃」已删除 ——
8K 截图、相机原图本来完全能看，却被一句「图片过大」挡住。现在它们缩到 1000 以内照常显示。

⚠️⚠️ **记录的永远是原图，显示路径是算出来的**（2026-11-02 定；**不要**再加映射表或清单文件）：

| | 是什么 | 存在哪 |
|---|---|---|
| **原图** | 唯一真相：「这个位置是哪张图」 | 图片字符格式的 `IMAGE_PROP` 自定义属性 |
| **预览** | 这次渲染用哪个文件 | `QTextImageFormat.name`（文档渲染就认它） |

- **缓存路径是原图路径的纯函数**（`_cached_image_size`）：`sha1(原图绝对路径 + 大小 +
  修改时间 + 目标边长)` 的前 16 位。于是「原图 → 缓存」随时能**重新算一遍**：
  缓存删掉就重建、原图改了哈希自动变，不需要任何失效逻辑、也没有第二份状态可丢。
- **`_preview_of(path)` 是「怎么显示」的唯一入口**：`_add_image`（新打印）与
  `_rebind_images`（恢复历史）都走它，显示逻辑只有一份。
- ⚠️ 曾实现过 `_index.json` 清单 + `_origin_of()` 反查，**已删除**。用户明确要求
  「真正要记录的总是原始图片，不要依赖 json」—— 那份清单丢了就还原不出原图，
  而且要维护两套写入点。

⚠️ **预览缓存的三条规矩**：

| | 做法 | 为什么 |
|---|---|---|
| 存哪 | `app_data.temp('console_images')`<br>（Windows：`C:\Users\<用户名>\AppData\Roaming\zml\temp\console_images`） | 可丢的中间产物；放用户目录会在他们的文件夹里乱拉屎 |
| 叫什么 | `sha1(原图路径 + 大小 + 修改时间 + 目标边长)` 前 16 位 | **纯函数**：同一张图只写一次，原图改了自然换新哈希 |
| 怎么生成 | `_cached_image_size`，用 `QImageReader.setScaledSize` **解码时**就按目标尺寸解 | 不能「先解全图再缩小」—— 后者正是要避免的几百 MB 峰值 |

⚠️ **控制台里的图是「预览」**：双击 / 右键「在新标签页中打开原图」/「复制图片路径」一律
给**原图**，取自 `IMAGE_PROP`，**不从缓存文件名反推**（哈希推不回去）。
四种组合都有明确行为（已实测）：原图+缓存都在 → 开原图；原图被删 → 不调 `gui.open_image`，
补一句「已不存在」；缓存被清理 → 开原图（纯函数随时能重算）。

⚠️⚠️ **历史 HTML 的两处改写必须成对存在**（删掉任何一个都会出问题）：

| 时机 | 方法 | 做什么 | 不做的后果 |
|---|---|---|---|
| **存** | `get_html()` → `_html_with_original_src()` | 把 `src` 从**缓存路径改写回原图路径** | 历史里只剩哈希文件名，原图信息永久丢失 |
| **读** | `set_html()` → `_rebind_images()` | 把 `src` 当原图：记进 `IMAGE_PROP`，`name` 换回缓存 | 大图按原分辨率解码（几百 MB 位图） |

⚠️ 为什么必须改写：`toHtml()` **只写 `name`，自定义属性不落盘**（实测：`setHtml` 回来后
`properties()` 里一个自定义属性都没有）。所以「原图路径」这条信息只能靠 `src` 承载 ——
这正是「真正记录的永远是原图」在**历史文件**里的落点。

⚠️ `_rebind_images` 里 **`IMAGE_PROP` 必须无条件写回**，不能只在「预览路径 ≠ 原图」时才写。
小图的预览路径**就等于**原图，只在路径不同才写的话，恢复后的小图没有原图属性，
双击拿到的是渲染路径（2026-11-02 实测踩到这一条）。

⚠️ PyQt6 **没有** `QTextImageFormat(QTextCharFormat)` 这个构造重载（实测报
`argument 1 has unexpected type 'QTextCharFormat'`）；拷贝格式要先 `.toImageFormat()`。

⚠️ 旧版历史 HTML（`src` 是原图、无自定义属性）由同一条 `_rebind_images` 正确接管，
不需要额外的兼容分支。

⚠️ **行缓冲是必要的**：真标记一定以 `\n` 结尾，但 `print(..., end='')`、`\r` 进度输出
会把半行交给 `add_text`。因此**打开「显示图片」时** `add_text` 按 `\n` 逐段处理，
「疑似标记开头」的半行先留在 `_line_pending`（上限 `LINE_BUFFER_MAX`），
其余半行立即放行（不做任何延迟）。`Console.__kernel_exited` 与 `save_text` 会调
`flush_pending()` 把残留半行冲刷出来 —— **新增的出口忘了调它，输出就会「少最后一段」**。

⚠️ **尺寸规则**（`_ImageFit.fit`）：等比缩放进「面板宽 × 面板高」包围盒、整张可见；
`w=` 只是上限、先被可用宽度截断；高的下限 `MIN_H=240`（方案 B：极端细长图允许滚动，
不缩成细线）；**最后一定再夹一次宽度**，保证任何路径都不撑开面板。

⚠️ **`needs_cache` 判的是原图像素数，不是 `decode_size` 的结果** —— 后者已被夹到 1000
以内，拿它去比 `MAX_CACHED_PIXELS` 会恒为假（2026-11-02 实测踩到，等于分支永远不生效）。

⚠️ 右键菜单里「显示图片」可关（`console_image`，与「ANSI 颜色」同构），关掉后整行标记
原样显示。图片上右键还有「在新标签页中打开原图 / 复制图片路径」；**双击图片**同样会
`gui.open_image` 在新标签页打开原图（非图片处双击**原样交还**默认的「选中一个词」）。

⚠️ 面板右键另有 **「打开图片…」**：弹文件对话框选一个图片，**追加显示**到输出面板
（走同一个 `_add_image`，所以尺寸 / 缺图退化 / 开关规则完全一致）。它与「在新标签页中
打开原图」是**两件事**，名字里故意带「…」以示区别：前者把图贴进控制台，后者开标签页。

⚠️⚠️ **替换 `TextBrowser.contextMenuEvent` / `mouseDoubleClickEvent` 时，兜底必须调用
「替换之前存下来的那个原函数」**：

```python
original = browser.contextMenuEvent          # 替换前先存
browser.contextMenuEvent = _new              # 再替换
...
original(event)                              # 兜底：交还原实现
```

两种错误写法都踩过，表现完全不同：

| 错误写法 | 后果 |
|---|---|
| `browser.contextMenuEvent(event)` | 那时它是本函数自己 ⇒ 无限递归，弹 `RecursionError` |
| `QtWidgets.QTextBrowser.contextMenuEvent(browser, event)` | 跳到 Qt 基类，走另一条内部路径、**不经** `TextBrowser.get_context_menu` ⇒ **菜单整体消失**（实测 6 项 → 0 项） |

两次都发生在 2026-11-02。回归测试必须**同时**断言「不抛异常」**和**「菜单项与替换前
逐项一致」—— 只测前者会漏掉菜单消失。

### 6.6 现象 → 原因（排查表）

| 现象 | 原因 |
|---|---|
| 点了「运行」毫无反应，只响一声 | 控制台正忙，`start_func` 直接把请求丢了（§6.3） |
| 界面彻底冻死，「继续」也点不动 | GUI 线程被 `break_point` 挂住，或 GUI 线程在等内核线程 |
| 控件随机不刷新 / 偶发崩溃 | 从内核线程直接碰了控件，没走 `gui.xxx` / `gui.call` |
| 后台线程调用 `gui.xxx()` 时界面卡住 / 崩在 Qt 内部 | 那条命令被 `mark_direct` 登记过，于是**在后台线程里**建了控件（§6.2） |
| 打印 `Gui Command Ignored: ...` | **旧版本才有**（20 通道池满）。2026-10-30 起该路径已删除；若仍出现，说明跑的是旧代码 |
| 脚本 `print` 的内容看不到 | 面板没开 —— 看左侧状态栏（只有首行）；或面板被别的标签挡住 |
| 后一个任务覆盖/顶掉了前一个 | 单槽位；先判 `is_running()`（§6.3） |
| 暂停按了没效果 | 脚本里没放 `gui.break_point()`，它停不下来 |

### 6.7 要加一个「能在后台动界面」的能力，按这个顺序选

1. **它是主窗口的稳定能力** → 写成 `MainWindow` 的**公开方法**（`__init_gui_api` 会自动把
   所有公开方法注册成 `gui.xxx`），什么额外的都不用做。
2. **只有一次性逻辑 / 需要带一个对象或闭包** → `gui.call(func, ...)`，不要为它新增 API。
3. **只是稍后在 GUI 线程跑一下**（高频、不要结果，例如日志） → `gui.add_task(func)`。
4. **是长任务**（仿真、批量处理、要能被暂停/停止） → `gui.start(func, post_task=...)`，
   并按 §6.3 处理「忙」；任务里按 §6.4 动界面。
5. **是「多个短/中任务并发」**（扫描、加载、批量小请求，**不需要**暂停/停止） →
   `zmlx.ui.utils.thread_runner`（§6.8）；不要塞给 `gui.start`，也不要新写 `QThread` 子类。

⚠️ **以上五条都不会用到 `gui.mark_direct`** —— 它在第 1 条之外，是「**本来就不需要 GUI
线程**」时才有的例外（判据与踩坑记录见 §6.2）。

### 6.8 多个短/中任务并发：`thread_runner`（2026-10-20 新增）

⚠️ **先记住前提**：`Console` 仍是长任务唯一槽位（见本章开头）。本节讲的是**另一件事** ——
「同时跑好几个短/中任务」，例如图片浏览的扫描/缩略图/解码、插件的批量小请求。这类工作
**不需要**暂停/停止，但需要并行，而且做完要回写界面。

```python
from functools import partial

from zmlx.ui.utils.thread_runner import run, count, cancel_all

btn.setEnabled(False)
handle = run(partial(load, paths), lambda: btn.setEnabled(True))   # 回调自动回投 GUI 线程
count()                 # 还有几个在跑
cancel_all(wait=0.2)    # 立刻叫停；返回「没能停下来」的个数
```

三条硬事实：

1. **线程是 stdlib daemon 线程，不是 `QThread`** —— 句柄被丢弃也不会出现
   `Destroyed while thread is still running` 那种硬崩；无头模式（`--no-gui`）照常可用。
2. **`cancel_all()` 不能真的「杀」线程**（Python 没有 `kill`）—— 它是**协作式取消**：
   任务体必须轮询 `task.check()` / `task.sleep()`，否则只能被**放弃**（daemon，不阻止
   进程退出，收工时也**不再**触发完成回调）。返回值是「没停下来的个数」，不是「全部已停」。
3. **完成回调默认回到 GUI 线程**（模块级信号泵），与「谁调的 `start`」无关；进程里没有
   `QCoreApplication` 时就地执行。它同时提供 `dispatch='inline'` 强制留在工作线程。

与 `Console` 的分工（本节存在的理由）：

| | `Console` / `gui.start` | `thread_runner` |
|---|---|---|
| 用途 | **一个**长任务（仿真、脚本） | **多个**短/中任务并发 |
| 排队 | 单槽位，忙时**丢弃**（§6.3） | 默认不限并发；超 `max_threads` **抛错**，不静默丢 |
| 暂停/停止 | 工具栏按钮 + `gui.break_point()` | ❌ 不参与；只能协作取消 + 放弃 |
| 完成回调 | `post_task`（GUI 线程；只对已接受的任务执行，普通异常 / `SystemExit` 通常执行）；`on_cleanup`（必然执行，含被拒绝 / 启动失败） | `on_done`（默认回投 GUI 线程） |
| 线程类型 | `QThread`（内核线程） | daemon `threading.Thread` |

⚠️ **判断口诀**：需要「暂停/继续/停止」⇒ `gui.start`；只是「并行做完再回写界面」⇒
`thread_runner`。两者都不要拿来替代对方。


## 7. 文件拖放（2026-11-02 新增）

把文件从资源管理器拖进窗口 → 按扩展名交给 `FileHandler` 打开，实现只在
[`utils/file_drop.py`](utils/file_drop.py)（`FileDropHandler`）+ `MainWindow.drop_files()`。
**加新文件类型不用为拖放做任何事** —— 拖放不认识扩展名，它只调 `file_handler`。

⚠️ **不要改用「重写 `MainWindow.dragEnterEvent` / `dropEvent`」的写法**，两条理由：

1. **文本类子控件会截走事件**：`TextBrowser` / `CodeEdit` / 文本编辑器 / `QLineEdit`
   的 `acceptDrops()` 本来就是 `True`（松手后把路径当文本插进去），事件到不了主窗口
   —— 结果是「拖空白处能开、拖编辑器正文没反应」。只有装到 `QApplication` 上的
   事件过滤器能看到这些事件。
2. **会污染命令表**：`MainWindow.list_member_functions()` 扫的是类上的公开方法，
   重写这 4 个事件等于往 `gui.xxx` 里塞 4 条要带 `event` 参数的假命令。
   （所以 `FileDropHandler` 是独立的 `QObject`，主窗口只多一个 `drop_files`。）

接管条件（三条同时成立，见 `FileDropHandler.eventFilter`）：`DragEnter/DragMove/DragLeave/Drop`
＋ `obj.window() is 主窗口`（模态子对话框不抢）＋ `mimeData().hasUrls()` 且有本地文件。
⇒ 标签页内部拖动、拖选文字片段、往输入框拖文本**都不带本地文件 URL**，一律走 Qt 原生。

⚠️ **测试不要真去拖鼠标**：`gui.drop_files([...])` 就是同一条代码路径
（`open_files` 的 `_resolve` 与 `open_file` 共用），offscreen 下可直接断言标签页数。
要验事件层，用 `QApplication.sendEvent(widget, QDragEnterEvent(...))` 构造事件即可
—— 实测能走到过滤器，也能验「路径没被插进 `TextBrowser`」。

⚠️ 拖入**目录**等于 `gui.set_cwd`（会**存盘**！测试里传目录会改掉用户上次的工作路径）。
