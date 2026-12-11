"""插件管理页（``PluginListEdit``）+ 命令 ``gui.edit_setup_files`` + 「设置 → 插件」菜单项.

**本文件自含**：控件 :class:`PluginListEdit`（以及它的后台扫描线程 ``_ScanWorker``）、
入口 :func:`edit_setup_files`、菜单项与命令都在这里。

⚠️ **2026-10-31 由 ``zmlx/ui/tabs/plugin_list_edit.py`` 搬到 ``setups/``**（原模块删除、
**不留垫片**），同时把 `MainWindow.edit_setup_files` 的方法体与「设置 → 插件」那条
``add_action`` 原样搬到这里。

为什么在 ``setups/`` 而不是 ``tabs/``
------------------------------------

判据是 ``setups/AGENTS.md`` §1 那条：**关掉它，软件还能不能正常用？**

- **不能** —— 这一页是**插件机制的开关面板本身**。把它做成一个可以被关掉的插件，
  就成了「关掉『开关』」的循环：用户一旦取消勾选，界面上**再也找不回来**的正是
  「启用 / 禁用插件」这个入口。
- 它也**带着菜单项**（``设置 → 插件``），不只是一个「被装配层打开成页面」的控件 ——
  ``tabs/`` 收的是后者。

⚠️ 由 ``setups/__init__.py`` 的 ``setup_ui()`` 统一调用（那里是**唯一**的登记点）。

菜单与命令（**与搬迁前完全一致**）
----------------------------------

=========================  ==================================================
项                          值
=========================  ==================================================
菜单                        设置 → 插件（``name='setup_files'``、``icon='plugin'``）
工具栏按钮                  「设置」工具栏（``on_toolbar=True``）
命令                        ``gui.edit_setup_files()``
标签页                      标题「插件」，``gui_restore = 'gui.edit_setup_files()'``
=========================  ==================================================

⚠️⚠️ **``edit_setup_files`` 与 ``name='setup_files'`` 都是「命名遗留」，一个都不能改**：

| 名字 | 谁在用 |
|---|---|
| ``gui.edit_setup_files()`` | ``zmlx://gui/edit_setup_files`` 文档链接（``tabs/readme_browser.py`` 按命令名取函数）、标签页存档串、外部脚本、``scen/ai_assistant`` |
| action ``name='setup_files'`` | ribbon 配置、已保存的界面布局（按 ``name`` 定位这一项） |

名字里那个 ``setup_file`` 是「启动文件」这个旧叫法的残留 —— 显示文字早就改成「插件」了，
但**按钮 id 与命令名没动**。详见 ``../ReadMe.md`` 的「命名遗留」一节。

页面结构（2026-11-06 重做）
--------------------------

⚠️ **本控件 2026-11-06 由「一张七列表格」改成「四段式管理页」**（用户要求：原界面
「就是一个表格，无头无尾」）。现在是 :class:`QtWidgets.QWidget` 容器，四段从上到下：

::

    ┌──────────────────────────────────────────────────────────────┐
    │ 插件                                          ← 标题           │
    │ 插件是启动时自动执行的一段 Python 代码……      ← 固定说明       │
    │ [＋ 添加…] [↻ 重新扫描] [⤺ 恢复默认]          ← 全局动作       │
    ├───────────────────────────────┬──────────────────────────────┤
    │ ☑默认加载│优先级│名称│状态      │ （右侧：选中插件的详情）      │
    │  ……（QTableWidget，内部表格）  │  描述 / 路径 / 来源 / 状态    │
    │                               │  ⬤启动时自动加载 / 优先级      │
    │                               │  [临时加载][打开源码][移除]    │
    ├───────────────────────────────┴──────────────────────────────┤
    │ ✓已加载 14 · ○未加载 3 · ⚠失败 0 · ✕缺失 1 · 共 18            │
    └──────────────────────────────────────────────────────────────┘

四段各只回答一个问题（**分工是新界面的全部要点**，改之前先想清楚该改哪一段）：

==============  ==========================================================
段              回答的问题
==============  ==========================================================
顶部            这是什么东西、三个旋钮什么意思、有哪些**全局**动作 + **筛选**
中间表格        「有哪些插件、谁被选上了」 —— **只做浏览与选择**，一屏 20+ 行
右侧详情        「选中的这个具体是什么、怎么改它」 —— 逐项的设置与动作
底栏            「整体健康吗、现在真的在跑的有几个」 —— 全局统计
==============  ==========================================================

⚠️ **筛选（2026-11-06 P3 加）**：顶部工具条右侧是「只看未加载 / 只看有问题 / 搜索框」。
三条硬约束，改之前先看：

1. **只 ``setRowHidden``，不删行、不重建表** —— 行号与路径的对应关系、选中的语义、
   ``_apply_changes`` 的「能就地改就不重建」全都不受影响（见 ``_apply_filter``）；
2. **重建之后必须重新套用** —— ``setRowCount`` 会让所有行重新可见，所以 ``_apply`` /
   ``_apply_changes`` / ``_refresh_states`` 的末尾都要调 ``_apply_filter``，
   否则点一次「重新扫描」就静默清掉了筛选；
3. **被筛掉的行不算「选中」** —— Qt 不会因为 ``setRowHidden`` 取消选中，所以
   ``_selected_rows`` 显式排除隐藏行；否则「全选 → 筛选 → 批量移除」会改到用户
   根本看不见的行。

⚠️ **底栏统计永远是「全部插件」的数字**，筛选结果只在末尾追加「筛选后显示 N 个」——
底栏回答的是「整体健康吗」，不该随筛选漂移。

⚠️ **表格只剩四列**：默认加载 / 优先级 / 名称 / 状态。原来的「描述 / 来源 / 临时加载
按钮」三列**已挪到右侧详情**（2026-11-06）：描述是长文本、来源只在「移除」时有意义、
而每行一个按钮是最大的视觉噪音源。于是：

- **描述** → 右侧完整显示（在表格里它总是被宽度省略，只能看 tooltip）；
- **来源** → 右侧一行文字（自动发现 / 手动添加）+ 名称列的一个「手动」小后缀；
- **临时加载按钮** → 右侧**单个**按钮，只对选中的那一个生效。

⚠️ **「启动时自动加载」在表格和右栏用的是两种控件**（2026-11-06 用户要求，刻意不同）：

- **表格第一列 = ``QCheckBox``** —— 它是「逐行批量扫视 + 快速切换」的场合：勾/空对比强、
  扫视快。20 多个 46px 的滑块竖排会显得嘈杂，而且行高 26 与开关高 24 几乎顶满格子，
  相邻两行的可点击区挨得太近，容易点错。
- **右栏 = 滑动开关 :class:`_Switch`** —— 「针对一个插件做决定」的场合，开 / 关表达
  更直接，观感与「设置 → 系统」页一致。一行只有一个，不存在密集误触。

两者的接线完全同构（都发 ``toggled(bool)``），所以共用同一个写入点
:meth:`PluginListEdit._on_enabled_changed`，改哪边都会同步另一边。

⚠️ 表格行高固定、不重建（见 :meth:`PluginListEdit._apply_changes`）—— 右栏同样只
改文字，不重建控件。

⚠️ **状态列改成「图标 + 短文字」**（2026-11-06）：原来异常状态用 ``setCellWidget`` 放
带图标的 ``QLabel``，于是「一个格子要么放 item、要么放 widget，切换时必须显式移走另一个」
成了本文件最绕的一段（旧版 ``_apply`` / ``_set_state_cell`` 的注释里记着两次真踩到）。
现在**整列只用 item**，图标走 ``DecorationRole`` —— 那段两难**整体删掉了**。
完整的说明（如「已禁用」「勾选了但没重启」「失败原因」）一律在右侧详情里给。

⚠️ **没改的东西**（都是踩过坑打磨好的，别在重做时顺手「优化」掉）：

- 扫描走后台线程 :class:`_ScanWorker`（``plugins.get_meta`` 要读文件正文，50 个插件约 700 ms）；
- 线程**不设 parent**、登记在模块级 :data:`_RUNNING_SCANNERS`（否则关标签时进程崩溃）；
- ``update_items()`` 在表格已有内容时**只重算状态、不重建表**；
- 勾选 / 改优先级**只改那一行**，不调 ``update_items()``（否则行序会跳）；
- 「临时加载」走 ``gui.start`` + ``post_task``，并先判 ``gui.is_running()``。

每一行 = 一个插件。三个旋钮的含义见顶部说明与 ``plugins/AGENTS.md`` §3：

- **默认加载** ☑ / ☐ —— 取消勾选的插件**启动时不执行**（这段代码整个不跑）；
- **优先级** 高 / 正常 / 低 —— 只决定**执行**先后，任何档位都不改列表顺序；
- **临时加载** 右侧按钮 —— **当场**执行这个插件，不必勾选、不必重启。

⚠️ **「临时加载」与「默认加载」是两件事**：勾选决定**下次启动**跑不跑（持久设置，
写进 ``zml_plugins``）；「加载」只管**现在**跑一次（运行时事实，不写盘）。
所以一个「已禁用」的插件照样可以临时加载 —— 重启之后它仍然不会自己跑。

⚠️ 第一列 2026-10-25 由「启用」改名为「**默认加载**」：它管的正是「**启动时要不要
自动加载**」，而「启用」听起来像「这个插件现在能不能用」—— 实际不是（禁用的插件照样
能临时加载，见上一段）。⚠️ **机制侧的称呼没变**（``is_disabled`` /「禁用」= 仅启动
过滤，见 ``plugins/AGENTS.md`` §3）：改的只是显示文字，设置文件 ``zml_plugins`` 里的
标记、函数名一个都没动。

⚠️ **每个插件在本次运行里只加载一次**：``plugins.load_now`` 用进程级的
``_loaded`` 表拦住第二次（成功了按钮就变成「已加载」并置灰）。失败**不**拦截 ——
用户改完文件可以再点一次重试，失败原因在按钮的 tooltip 与右侧详情里。

⚠️ **执行通道**：按钮**不自己起线程**，而是 ``gui.start(...)`` —— 跑在界面自己的
**控制台线程**里（与启动时 ``load_all`` 同一条通道）；界面更新经 ``post_task``
回到 GUI 线程。

⚠️ **没有「文件」列**（2026-10-19 移除）：路径不再占一列。现在**完整路径在右侧详情里**
（可框选复制），名称列的 tooltip 与双击仍然照旧。路径同时存在名称单元格的 ``UserRole`` 里
—— 列表里没有任何一列的 ``text()`` 是路径，取路径一律走 :meth:`PluginListEdit._row_path`。

⚠️ **「来源 + 文件还在不在」决定能不能移除**（判据收在 :func:`_can_remove` 一处）：
**手动**登记的随时可移除（与 :func:`zmlx.ui.plugins.add_file` 成对）；**自动**发现的
只要**文件还在**就不许移除（下次启动扫描又会发现它）—— 不想让它跑请
**取消勾选「默认加载」**；但自动发现的记录若**文件已经不存在**，则**可以移除**
（2026-11-06 加）：那是扫描留下的残留，扫描再也发现不了它，不手动移除就会永远
占着一行。

⚠️ **没有拖动排序**：用户控制的是「是否默认加载」与「优先级」，不排顺序。列表顺序
= 用户登记的（按加入先后）在前、自动发现的在后。

⚠️ 「状态」来自 ``app_data`` 里的 ``gui_setup_logs``（上次启动时 ``load_all``
的逐条记录）与 ``plugins.is_loaded``（本次运行临时加载过没有）。改了「默认加载」
**必须重启**才生效，所以这里只如实显示「现在实际是什么样」，不假装「改了就马上跑」。

⚠️ 类名 :class:`PluginListEdit` **刻意没改**（2026-11-06）：它现在是容器而不是表格，
名字确实不再贴切，但改名要同步改 ``widgets/base.py`` 的 import 与多处文档，而外部脚本也
可能按 ``from zmlx.ui.setups.plugin_list_edit import PluginListEdit`` 引用它。
旧名 ``SetupFileEdit`` / ``setup_file_edit.py`` 早已改成 ``PluginListEdit`` /
``plugin_list_edit.py``（2026-10-18，「插件列表」比「启动文件编辑」准确）。

⚠️ **没有留兼容转发层**：插件机制这块没有任何外部调用（本仓与外部工作区都零引用），
旧路径 ``zmlx.ui.tabs.setup_file_edit`` 直接失效 —— 留着转发只会让「旧名到底还活
多久」变成一个没人维护的悬案。

Created by DeepSeek, 2026-10-18
Modified by DeepSeek, 2026-10-18: 按收敛后的 8 个插件 API 重写；去掉拖动排序
Modified by DeepSeek, 2026-10-18: 改名为 PluginListEdit / plugin_list_edit.py；
    加「来源」列；移除只对手动登记的生效（自动发现的给出明确提示）
Modified by DeepSeek, 2026-10-19: 去掉「文件」列 —— 路径改存名称单元格的 ``UserRole``，
    并在名称列 tooltip 里显示完整路径；删除 `_PathText` / `_PathDelegate`（路径省略
    绘制已无用处），列宽重新分配给名称与描述两列
Modified by DeepSeek, 2026-11-06: 「移除」的判据由「来源」改为「来源 + 文件还在不在」——
    自动发现但**文件已不存在**的记录现在可以移除（用户报告：这种残留行删不掉、一直
    显示「文件不存在」）；判据收进 ``_can_remove``，菜单项的可用性收进 ``_removable_rows``
Modified by DeepSeek, 2026-11-06: **页面重做**（用户要求「让这个插件设置界面更加易用」）：
    基类 ``QTableWidget`` → ``QWidget``，改成「顶部说明 + 全局动作 / 4 列表格 / 右侧详情 /
    底栏统计」四段式。描述、来源、临时加载按钮**移出表格**，进右侧详情；状态列改为
    item + 图标（删掉 cell widget 与 item 二选一的那一整套绕坑逻辑）；列宽分配简化。
    ⚠️ 类名 / 命令名 / action name / 模块路径**一律未变**，``edit_setup_files`` 与
    ``test_1`` 的调用方式照旧；机制侧（扫描线程、增量更新、增删改）**逻辑一行未改**。
"""

import os

from zmlx.system import app_data, execute_once
from zmlx.ui import plugins
from zmlx.ui.alg import create_action
from zmlx.ui.gui_buffer import gui
from zmlx.ui.pyqt import QtCore, QtGui, QtWidgets


def _norm_key(path):
    """把路径规范化成「比较 / 查日志用」的键（绝对 + 按平台归一大小写）."""
    return os.path.normcase(os.path.abspath(path))


#: 「设置 → 临时加载」这个 action 的 ``name``（``add_action(name=...)`` 那个）.
#:
#: ⚠️ 单独抽成模块级常量，是因为它有两个使用者：``setup_ui`` 注册它，
#: :func:`_refresh_load_action` 按名字刷新它。两处写字面量迟早会写岔
#: （改名时只改一处 → 刷新静默失效，菜单又「一直不出现」）。
_LOAD_ACTION_NAME = 'setup_files_load'


def _refresh_load_action():
    """**只刷新「设置 → 临时加载」这一个 action**（菜单 / 工具栏随之更新）.

    ⚠️⚠️ **为什么必须主动刷**（2026-11-06 用户反馈「并没有看到这个菜单」）：
    Qt **不会**在菜单弹出时自动重算可见性 —— 全仓没有 ``aboutToShow`` 钩子，
    ``Action.update_view()`` 只在 ``add_action`` 那一次被调用过。所以一条
    「可见性依赖控件内部状态」的菜单项，注册之后**永远停在那一刻的样子**。

    控件自己知道状态什么时候变（选中变了、加载完了），所以在**那些时刻**主动调
    ``gui.refresh_action(name)`` 是最直接的补法 —— 相当于控件替菜单栏维护它。

    ⚠️ **一定传 ``name``，不要调无参的 ``gui.refresh_action()``**：
    无参版本会遍历**全部** action 并逐个跑 ``is_visible`` / ``is_enabled`` 回调
    （见 ``main.py`` 的 ``refresh_action``）。而 ``itemSelectionChanged`` 在用户
    拖选时会连续发出很多次，全量刷等于几百次遍历 —— 只刷这一个则是一次。

    ⚠️ **不抛异常**：``gui.refresh_action`` 在无界面（headless）时不可用，
    而本文件的自测（``test_1``）正是在无主窗口的情况下跑 —— 为了「刷新一下按钮」
    把业务逻辑带崩不划算（与 ``widgets/AGENTS.md`` 里「``gui.*`` 在无头模式是
    no-op」的精神一致）。
    """
    try:
        gui.refresh_action(_LOAD_ACTION_NAME)
    except Exception as err:      # 没有主窗口 / 命令不存在：不是致命错误
        print(f'刷新菜单失败（可忽略）：{err}')


def _can_remove(path):
    """这条插件记录**现在**能不能从列表里移除（界面用的唯一判据）.

    ⚠️ 判据是「**移了还会不会回来**」，而不是「它是自动来的还是手动加的」：

    ====================  ==============================================
    情况                    能不能移除 / 为什么
    手动登记                  **能** —— 名单里删掉就没了
    自动发现、**文件还在**         不能 —— 目录扫描下次启动又会发现它
    自动发现、**文件已删**         **能** —— 扫描再也发现不了它。这条记录只会一
                          直占着一行（状态「文件缺失」），不手动移除就
                          永远清不掉（2026-11-06 用户报告的正是这种）
    ====================  ==============================================

    ⚠️ 与 ``plugins.remove_file`` **同源**（它在写入侧执行同一条判据）：改这里
    必须同步改那边，否则界面显示「可移除」、点下去却被拒（或反过来）。

    Args:
        path: 插件文件路径。

    Returns:
        bool: 可以移除返回 True。
    """
    if not os.path.isfile(path):
        return True
    return not plugins.is_standard(path)


class _StateLog:
    """从 ``gui_setup_logs`` 里读出每个插件的上次执行结果."""

    @staticmethod
    def get():
        """返回 ``{规范化路径: '已执行' | '失败：<原因>'}``."""
        result = {}
        logs = app_data.get('gui_setup_logs', None)
        if not isinstance(logs, (list, tuple)):
            return result
        for line in logs:
            if not isinstance(line, str):
                continue
            if line.startswith('Exec File: '):
                result.setdefault(_norm_key(line[len('Exec File: '):].strip()),
                                  '已执行')
            elif 'path = ' in line and 'error = ' in line:
                # 形如 "path = <路径>, error = <原因>"
                _, _, rest = line.partition('path = ')
                path, _, error = rest.partition(', error = ')
                result[_norm_key(path.strip())] = f'失败：{error.strip()}'
            elif line.startswith('Skipped (disabled): '):
                path = line[len('Skipped (disabled): '):].strip()
                result[_norm_key(path)] = '已跳过（禁用）'
            elif line.startswith('Skipped (missing): '):
                path = line[len('Skipped (missing): '):].strip()
                result[_norm_key(path)] = '已跳过（文件不存在）'
        return result

    @staticmethod
    def text(path, log, disabled=None):
        """给一个插件算状态文字（**详细的、给右侧详情看的那种**）.

        Args:
            path: 插件文件路径。
            log: :meth:`get` 的返回值。
            disabled: 这个插件是否禁用；``None`` 表示现场算。
                ⚠️ 传进来是为了**避免重复解析名单** —— ``plugins.is_disabled``
                内部要整份解析 ``zml_plugins``，逐个插件各调一次会明显变慢
                （实测 19 个插件 1.6 ms）。调用方通常在 :func:`collect_states` 里
                已经算过一次，直接传进来即可。

        Returns:
            str: 例如 ``'已执行'`` / ``'失败：...'`` / ``'已禁用（不执行）'``。
        """
        if not os.path.isfile(path):
            return '文件不存在'
        if disabled is None:
            disabled = plugins.is_disabled(path)
        if disabled:
            return '已禁用（不执行）'
        found = log.get(_norm_key(path))
        if found is not None:
            return found
        return '未执行（重启后执行）'

    @staticmethod
    def is_normal(path, log, disabled=None, state=None):
        """这条记录是不是「一切正常」（决定状态列要不要加警告图标）.

        ⚠️ **「已禁用（不执行）」算正常**（2026-11-06 修）：用户自己勾掉的插件，
        它的状态就是「用户想要的样子」，不该显示成 ⚠ 失败。旧实现里 ``disabled``
        一律返回 False，于是**每一个被禁用的插件都在状态列挂一个警告图标** ——
        在新界面上那是「失败」那个图标，直接把人吓一跳（用户报告截图中
        ``demo_off`` 就是这样）。真正的异常只有两种：**文件不存在**、**执行失败**。

        Args:
            path: 插件文件路径。
            log: :meth:`get` 的返回值。
            disabled: 是否禁用（``None`` = 现场算；理由同 :meth:`text`）。
            state: :meth:`text` 已算出的状态文字（``None`` = 现场算）。
        """
        if not os.path.isfile(path):
            return False
        if state is None:
            state = _StateLog.text(path, log, disabled)
        return '失败' not in state


#: 正在跑的扫描线程（模块级强引用）.
#:
#: ⚠️ **线程的 parent 一律留空**，靠这张表持有强引用。理由与 ``check_count_view``
#: 同一条：走标签页关闭用的是 ``TabWidget.close_tab`` → ``deleteLater()``，会连同
#: **子对象**一起销毁；线程若以控件为 parent，就会在还在跑的时候被析构 ——
#: ``QThread: Destroyed while thread is still running``，那是**进程级崩溃**，
#: ``try/except`` 兜不住。
#:
#: 挂在这里线程一定能跑完；控件销毁后迟到的结果由 :func:`_is_deleted` 拦掉。
_RUNNING_SCANNERS = []


def _forget_scanner(worker):
    """把已经跑完的线程从登记表里摘掉（主线程调用）."""
    try:
        _RUNNING_SCANNERS.remove(worker)
    except ValueError:
        pass


def _is_deleted(obj):
    """判断一个 Qt 对象的底层 C/C++ 对象是否已经被销毁.

    ⚠️ **为什么需要它**：扫描结果的槽是用 ``lambda`` 连的，而 Qt 只能对
    「接收者是 QObject 的**绑定方法**」自动断连 —— lambda 没有接收者对象，控件被
    ``deleteLater()`` 销毁后连接依然有效，线程回来时照样被调用，于是在一个已经
    死掉的控件上碰子控件，抛::

        RuntimeError: wrapped C/C++ object of type QTableWidget has been deleted

    （``check_count_view.py`` 与 ``image_browser.py`` 都踩过同一个坑。）

    Args:
        obj: 任意 Qt 对象。

    Returns:
        bool: 底层对象已被销毁返回 True。
    """
    # ⚠️ 名字必须**按绑定逐个试**：PyQt6 的 sip 在 ``PyQt6.sip`` 下，顶层
    #    ``import sip`` 在 PyQt6 环境里找不到（会静默退化成「没被删」= 没生效）。
    for name in ('PyQt6.sip', 'PyQt5.sip', 'sip', 'shiboken6', 'shiboken2'):
        try:
            mod = __import__(name, fromlist=['_'])
        except ImportError:
            continue
        try:
            return bool(mod.isdeleted(obj))
        except Exception:
            return False
    return False


class _ScanWorker(QtCore.QThread):
    """在后台线程里收集插件列表与各插件的元信息（**绝不碰界面**）.

    ⚠️ **为什么必须放线程**：``update_items()`` 里最贵的一步是 ``plugins.get_meta()`` ——
    它要**读每个插件文件的正文**再交给 ``code_config`` 解析 ``# **`` 配置。实测
    50 个插件约 **700 ms**（每个 ~14 ms，其中 ``read_text`` 占 ~11 ms，是真实 I/O，
    优化不掉）。插件数量取决于自动扫描找到多少外部 ``zml_plugin.py``，在别人的机器
    上可能远多于开发机的 10 个 —— 放在 UI 线程里就是「点一下『设置 → 插件』卡住
    再出页面」。

    ⚠️ 线程里**只算数据、不建控件**：算好的快照经 :attr:`sig_done` 发回主线程，
    由 :meth:`PluginListEdit._apply` 铺行。

    Attributes:
        sig_done: 信号，携带一份快照（``list[dict]``，见 :meth:`run`）。
    """

    sig_done = QtCore.pyqtSignal(list)

    def __init__(self, parent=None):
        """初始化。

        Args:
            parent: Qt 父对象。⚠️ 正常调用应当**留空** —— 线程的 parent 设成控件
                会让它在控件被销毁时连带析构 = 进程崩溃（见
                :data:`_RUNNING_SCANNERS`）。
        """
        super().__init__(parent)
        self.setObjectName('PluginListScanWorker')

    def run(self):
        """线程体：算出每个插件的一行所需数据，装进 list 发回主线程."""
        rows = []
        try:
            rows = collect_rows()
        except Exception as err:     # 防御性：扫描失败也要让界面退出「扫描中」
            print(f'Error (when scanning plugins): {err}')
        self.sig_done.emit(rows)


def collect_rows():
    """收集插件列表的**全部纯数据**（可在任意线程调用，不碰界面）.

    ⚠️ 这是「**重扫**」：会走 ``plugins.get_files()``（顺带首次扫描目录、把新出现的
    ``zml_plugin.py`` 并入名单）并读每个插件的文件头。**插件集合基本固定**，日常
    刷新用不着它 —— 那种场合请用 :func:`collect_states`（只重算会变的那几项）。

    Returns:
        list[dict]: 每项含 ``path`` / ``disabled`` / ``priority`` /
        ``name`` / ``desc`` / ``standard`` / ``enabled`` / ``dependencies`` /
        ``state`` / ``normal``。
    """
    log = _StateLog.get()
    rows = []
    for path in plugins.get_files():
        meta = plugins.get_meta(path)
        rows.append({
            'path': path,
            'disabled': plugins.is_disabled(path),
            'priority': plugins.get_priority(path),
            'name': meta['name'],
            'desc': meta['desc'],
            'standard': plugins.is_standard(path),
            # ★ 「这个插件自己声明的默认」—— 右侧「启动时自动加载」要说清楚
            #    「你现在看到的是用户的选择，还是插件的默认」（见 _Source 说明）。
            #    ``get_meta`` 已经返回它了，以前界面没用（零成本的信息）。
            'enabled': meta['enabled'],
            'dependencies': meta.get('dependencies', None),
            'state': _StateLog.text(path, log),
            'normal': _StateLog.is_normal(path, log),
        })
    return rows


def collect_states(paths):
    """按给定的插件路径**只重算会变的那几项**（不扫目录、不读文件正文）.

    插件集合在多数会话里是固定的（内置 17 个 + 外部项目里那几个），而
    ``plugins.get_meta()`` 本身已经按 ``(路径, mtime)`` 缓存。于是「再看一眼列表」
    真正会变的东西只有三样：

    - **默认加载 / 优先级**：用户可能刚勾过、刚改过；
    - **状态**：``plugins.is_loaded()``（临时加载过没有）、上次执行的结果
      （``app_data`` 的 ``gui_setup_logs``）、以及文件有没有被删掉；
    - **临时加载按钮**：由上面两项决定（见 ``_sync_info_actions``）。

    ``name`` / ``desc`` / ``standard`` **不在这里重算** —— 它们要么来自插件文件
    （mtime 没变就不会变），要么来自名单标记（本控件一改就自己刷那一格）。

    ⚠️⚠️ **必须批量取状态，不要逐个调 ``is_disabled`` / ``get_priority``**（2026-10-22）：
    这两个函数内部各自调 ``_registry.find()`` → ``get_entries()``，而那一步要
    **读名单字符串并整份解析**。逐个查 19 个插件 = 解析 4×19 次 —— 实测
    ``collect_states`` **6.5 ms**，其中 76% 耗在这上面。而 ``get_state_list()``
    只解析**一次**、返回全部记录，再按路径查字典。

    ⚠️ 这个函数在**切标签页的路径上**（``MainWindow.refresh`` → 控件 ``update_items``
    → :meth:`PluginListEdit._refresh_states` → 本函数），所以省下来的就是
    用户切回插件页时感觉到的那一下卡顿。

    Args:
        paths: 要重算的插件路径（**顺序即表格的行序**）。

    Returns:
        list[dict]: 每项含 ``path`` / ``disabled`` / ``priority`` / ``state`` /
        ``normal``（键是 :func:`collect_rows` 的子集）。
    """
    log = _StateLog.get()
    # ★ 一次取全部记录：避免「每个插件都把名单重新解析一遍」
    by_key = {_norm_key(item['path']): item
              for item in plugins._registry.get_state_list()}
    rows = []
    for path in paths:
        item = by_key.get(_norm_key(path), None)
        if item is None:
            # 不在名单里（例如尚未迁移的老登记表）：退回逐个查，语义不变
            disabled = plugins.is_disabled(path)
            priority = plugins.get_priority(path)
        else:
            priority = item['priority']
            # 三态判定，与 ``_registry.is_disabled`` **完全一致**：
            #   · 用户表过态（``choice`` 非 None）→ 名单里的 ``disabled`` 标记；
            #   · 没表过态 → 插件自报的默认值。
            # ⚠️ 这里**不能**再调 ``plugins.is_disabled(path)`` 做回落 —— 它内部
            #    又会 ``find()`` 重新解析一遍名单。实测 19 个插件**全部**走这条
            #    回落（用户没表过态），等于白优化。``get_state_list`` 已经告诉我们
            #    「有没有表态」，而「默认值」只是读插件文件头（``get_meta``，
            #    按 mtime 缓存，很便宜）。
            if item['choice'] is not None:
                disabled = item['disabled']
            else:
                disabled = not plugins.get_meta(path)['enabled']
        state = _StateLog.text(path, log, disabled)
        rows.append({
            'path': path,
            'disabled': disabled,
            'priority': priority,
            'state': state,
            'normal': _StateLog.is_normal(path, log, disabled, state),
        })
    return rows


class _Icons:
    """状态图标（全部由系统主题现画，**不写死颜色**）.

    ⚠️ **为什么用 ``QStyle`` 标准图标而不是色块 / 写死的颜色**：用户可换主题、可开
    暗色模式，也能用 ``zml_window_style.qss`` 改外观。写死色值的图标要么在暗色下看不清，
    要么与 QSS 打架 —— 这条路本仓已经踩过好几次（见 ``widgets/AGENTS.md`` 的「控件里的
    颜色」一节）。``QStyle.SP_MessageBoxWarning`` 这类标准图标由系统按主题着色。

    ⚠️ 图标**只在表格的状态列与右侧详情共用**（:meth:`PluginListEdit._status_icon`），
    不缓存：``QPixmap`` 依赖 DPI 与主题，缓存反而容易过期。
    """

    #: 状态键 → ``QStyle.StandardPixmap`` 名字（``None`` = 不画图标）。
    #:
    #: 四个状态是整个页面的**公共词汇**：表格只显示短名（已加载 / 未加载 / 失败 /
    #: 缺失），右侧详情显示长句（见 :meth:`PluginListEdit._describe_state`）。
    PIXMAPS = {
        'loaded': 'SP_DialogApplyButton',    # ✓ 已加载（本次运行执行过）
        'idle': None,                        # ○ 未加载（不画图标，纯文字）
        'failed': 'SP_MessageBoxWarning',    # ⚠ 失败
        'missing': 'SP_MessageBoxCritical',  # ✕ 文件缺失
    }

    #: 状态键 → 表格里显示的**短**文字（要窄，一列能放下）。
    TEXTS = {
        'loaded': '已加载',
        'idle': '未加载',
        'failed': '失败',
        'missing': '缺失',
    }

    #: 图标边长（像素）：表格行与右侧详情都用它。
    SIZE = 12


class _Switch(QtWidgets.QWidget):
    """右栏的滑动开关（自绘，与「设置 → 系统」页里的开关观感一致）.

    ⚠️ **为什么不直接 import ``env_edit._Switch``**（2026-11-06 定）：

    1. 那个类是**私有**的（``_`` 前缀），跨模块引用私有类本身就是坏味道 —— 它哪天
       改了内部实现，这里静默坏掉；
    2. 它继承 ``_BaseWidget``、绑死在**配置条目**模型上（``item['key']`` →
       ``app_data.getenv`` / ``setenv`` 落盘）。而插件页的数据源是
       ``plugins.set_disabled(path, ...)``（写 ``zml_plugins`` 名单标记），两者的
       存储与语义完全不同 —— 复用只能靠伪造 item，比重新写一个更糟。

    ⚠️ 所以这里是一个**精简版**：只管「开 / 关」两态 + 动画 + 键盘可达，取值与落盘
    全部交回宿主控件（``toggled`` 信号），不自带任何存储。

    ⚠️ **颜色全部从 ``QPalette`` 取**（``Highlight`` / ``Button`` / ``Base`` / ``Text``），
    不写任何色值 —— 亮色 / 暗色主题自动跟随，也不会被用户可编辑的
    ``zml_window_style.qss`` 盖掉（见 ``widgets/AGENTS.md`` 的「控件里的颜色」一节）。
    唯一的例外是圆点那个白色：开关圆点在深浅两种主题下都应当是白的，否则会糊进轨道。
    """

    #: 状态被用户改变时发出（携带新的 bool）。与 ``QCheckBox.toggled`` 语义一致，
    #: 宿主因此可以把它当成勾选框来接线。
    toggled = QtCore.pyqtSignal(bool)

    #: 轨道尺寸（像素）。与 ``env_edit._Switch`` 保持一致，两处观感才统一。
    WIDTH = 46
    HEIGHT = 24
    #: 圆点的内边距 —— 决定滑块直径与「关」时圆点的位置。
    PADDING = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._checked = False
        self._position = 0.0          # 0.0 = 关，1.0 = 开（动画中间值）
        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(130)
        self._anim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        # ⚠️ StrongFocus：键盘 Tab 要能停在它上面（空格 / 回车切换），
        #    否则这个控件对只用键盘的用户等于不存在。
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)

    # ---------------------------------------------------------------- 取值
    def isChecked(self):
        """当前是否为「开」."""
        return self._checked

    def setChecked(self, checked, animated=True):
        """设置状态（**不发** ``toggled`` 以外的东西，也不写任何存储）.

        ⚠️ 与 ``QCheckBox.setChecked`` 的差别：勾选框在**状态没变时**什么也不发，
        这里也一样 —— 提前返回，免得宿主把同一份设置写两遍。

        Args:
            checked: 目标状态。
            animated: 是否播放滑动动画（程序回写时传 False，免得多行一起滑动）。
        """
        checked = bool(checked)
        if checked == self._checked:
            return
        self._checked = checked
        if animated:
            self._anim.stop()
            self._anim.setStartValue(self._position)
            self._anim.setEndValue(1.0 if checked else 0.0)
            self._anim.start()
        else:
            self._position = 1.0 if checked else 0.0
            self.update()
        self.toggled.emit(checked)

    def toggle(self):
        """翻转状态（用户交互用）."""
        self.setChecked(not self._checked)

    def _on_anim(self, value):
        """动画中间值 → 圆点位置."""
        try:
            self._position = float(value)
        except (TypeError, ValueError):
            self._position = 1.0 if self._checked else 0.0
        self.update()

    # ---------------------------------------------------------------- 交互
    def mousePressEvent(self, event):
        """鼠标点击切换（⚠️ 必须判 ``isEnabled``：灰掉以后点了不该有反应）."""
        if (event.button() == QtCore.Qt.MouseButton.LeftButton
                and self.isEnabled()):
            self.toggle()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        """空格 / 回车也能切换（键盘可达性）."""
        if event.key() in (QtCore.Qt.Key.Key_Space, QtCore.Qt.Key.Key_Return,
                           QtCore.Qt.Key.Key_Enter):
            self.toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    # ---------------------------------------------------------------- 绘制
    @staticmethod
    def _blend(first, second, ratio):
        """按比例混合两个颜色（``ratio`` = 0 全取前者，1 全取后者）."""
        ratio = max(0.0, min(1.0, float(ratio)))
        return QtGui.QColor(
            int(first.red() + (second.red() - first.red()) * ratio),
            int(first.green() + (second.green() - first.green()) * ratio),
            int(first.blue() + (second.blue() - first.blue()) * ratio),
        )

    def paintEvent(self, event):
        """自绘轨道 + 圆点，颜色全部来自调色板."""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)

        palette = self.palette()
        highlight = palette.color(QtGui.QPalette.ColorRole.Highlight)
        text = palette.color(QtGui.QPalette.ColorRole.Text)
        button = palette.color(QtGui.QPalette.ColorRole.Button)
        base = palette.color(QtGui.QPalette.ColorRole.Base)
        enabled = self.isEnabled()

        # 轨道：关 = 与底色相近的「凹陷」色；开 = 强调色
        off_track = self._blend(button, base, 0.5)
        on_track = QtGui.QColor(highlight)
        if not enabled:
            off_track.setAlpha(140)
            on_track.setAlpha(140)

        track = self._blend(off_track, on_track, self._position)
        rect = QtCore.QRectF(0.5, 0.5, self.WIDTH - 1.0, self.HEIGHT - 1.0)
        radius = rect.height() / 2.0

        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QBrush(track))
        painter.drawRoundedRect(rect, radius, radius)

        # 圆点：白色 + 一点描边，深色主题下也不会糊进轨道
        diameter = self.HEIGHT - 2.0 * self.PADDING
        x0 = self.PADDING
        x1 = self.WIDTH - self.PADDING - diameter
        left = x0 + (x1 - x0) * self._position
        dot = QtCore.QRectF(left, self.PADDING, diameter, diameter)

        knob = QtGui.QColor('#ffffff')
        if not enabled:
            knob.setAlpha(200)
        painter.setPen(QtGui.QPen(self._blend(off_track, text, 0.18), 1))
        painter.setBrush(QtGui.QBrush(knob))
        painter.drawEllipse(dot)

        # 聚焦框：键盘 Tab 过来时给个可见提示
        if self.hasFocus():
            painter.setPen(QtGui.QPen(highlight, 1,
                                      QtCore.Qt.PenStyle.DotLine))
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), 4, 4)
        painter.end()


class PluginListEdit(QtWidgets.QWidget):
    """插件管理页（顶部说明 + 表格 + 右侧详情 + 底栏统计）.

    ⚠️ **构造时不出数据**：本控件不在 ``__init__`` 里扫描 —— 使用方在**显示之后**
    调 :meth:`update_items`（「设置 → 插件」由 ``main.edit_setup_files`` 的 ``oper`` 调）。
    理由见 ``__init__`` 末尾的注释（两处都调会扫两遍并重建表格）。

    ⚠️ **表格在 :attr:`table` 里**，不是 ``self``：2026-11-06 之前本类直接继承
    ``QTableWidget``，现在改成了容器。凡是要碰行 / 列 / 单元格的代码，**一律走
    ``self.table``**（别在别处再 ``findChild`` 一个表格出来）。
    """

    # ============================================================== 常量
    #: 顶部说明文字（固定不变，只讲「三个旋钮分别是什么」）。
    #:
    #: ⚠️ 这段是**页面易用性的核心**（2026-11-06）：原来这三个概念只藏在 tooltip 里，
    #:    用户几乎不会去看。三条各占一行、每行不超过 40 字 —— 再多用户就不读了。
    #: ⚠️ 别把 tooltip 里的细节搬进来（"不改列表顺序"以外的执行细节留给 tooltip）。
    INTRO = (
        '插件是一段在界面启动时自动执行的 Python 代码，可以往界面里加菜单、命令或标签页。\n'
        '· 默认加载：决定下次启动要不要执行它 —— 改完要重启才生效。\n'
        '· 临时加载：点一下当场执行一次，不写任何设置（禁用的插件也能试）。\n'
        '· 优先级：只决定多个插件谁先执行，不改变列表顺序。'
    )

    #: 右侧详情没选中任何插件时的提示。
    EMPTY_HINT = ('在上面选中一个插件，这里会显示它的完整路径、描述、来源和本次运行状态，\n'
                  '并可以「临时加载」「打开源码」或「从列表移除」。')

    #: 筛选把**所有行都筛掉**时，右侧显示的提示（2026-11-06 P3 加）。
    #:
    #: ⚠️ 这时左侧是一片空白表格，不解释一句的话用户会以为「插件全没了」。
    NO_MATCH_HINT = ('没有插件符合当前的筛选条件。\n'
                     '清空搜索框、或取消上面那两项「只看…」勾选，就能重新看到全部插件。')

    #: 右侧详情的**初始**宽度（像素）。用户拖动 ``QSplitter`` 后按实际值用。
    #:
    #: ⚠️ **没有「最小宽度」常量**（2026-11-06 删）：曾经有一个 ``INFO_MIN_WIDTH = 260``
    #: 被 ``setMinimumWidth`` 用在右栏上，于是 ``QSplitter`` 永远不肯把右栏压到 260 以下 ——
    #: 窗口变窄时它只从左边（表格）扣，扣到头就开始把整个页面撑宽。详见
    #: :meth:`_build_info` 的说明。现在右栏的宽度完全由 splitter 分配。
    INFO_DEFAULT_WIDTH = 330

    #: 右栏被压缩时的**下限**（像素）。再窄就只剩标题、看不到值了。
    #: ⚠️ 与 ``INFO_DEFAULT_WIDTH`` 一起决定「窗口能压多窄」，见 :meth:`_on_container_resized`。
    INFO_SQUEEZE_MIN = 160

    #: 表格被压缩时的**下限**（像素）：低于它就不再从表格抢空间给右栏。
    TABLE_SQUEEZE_MIN = 260

    #: 表格各列的固定宽度（名称列之外）：默认加载 / 优先级 / 状态。
    #:
    #: ⚠️ 用 ``Fixed`` 而不是 ``ResizeToContents``：后者的宽度随单元格内容跳动
    #: （状态文字一长就把相邻列挤一下），而这三列的内容本来就是几个固定的短词。
    COL_ENABLED_WIDTH = 76
    COL_PRIORITY_WIDTH = 84
    COL_STATE_WIDTH = 76

    #: 窗口太窄时，上面三列**各自压缩的下限**（像素，顺序同上）.
    #:
    #: ⚠️ 这不是可选项（2026-11-06 用户报告「把上一级控件撑宽了」）：如果前三列只有
    #: ``COL_*_WIDTH`` 而没有下限，表格的最小宽度就被钉死 ≈ 356 px，整个页面再也
    #: 压不窄。有了这一组下限，:meth:`_fit_columns` 才能按比例先把三列挤小。
    #: 取值基于「图标 + 最短文字 + 内边距」：勾选框约 22、下拉框约 60（「正常」+箭头）、
    #: 状态「已加载」约 54。再小就会截字，宁可让名称列继续让。
    COL_SQUEEZE_MIN = (34, 58, 56)

    #: 名称列的最小宽度：「螺螺是方块」这种 5 个字的名字别被压成「…」
    #:
    #: ⚠️ 2026-11-06 由 120 降到 84：它直接参与页面的最小宽度计算，120 会让
    #: 整个页面在窄窗口下压不下来。84 大约放得下 4~5 个汉字，再窄就交给省略号。
    COL_NAME_MIN_WIDTH = 84

    #: 表格行高（像素，固定）。
    #:
    #: ⚠️ **必须自己定死**：行里有 cell widget（勾选框 / 下拉框），
    #: ``ResizeToContents`` 会按它们的 ``sizeHint().height()`` 定高，实测忽高忽低
    #: （``message.py`` 踩过同一个坑）。固定值还能让 20+ 行一屏放下。
    ROW_HEIGHT = 26

    #: 打开成标签页时给一个能一眼看完十几行的初始尺寸。
    DEFAULT_SIZE = (980, 560)

    #: 优先级的显示顺序与文字（值本身是英文，见 plugins 模块文档）
    PRIORITY_TEXT = {'high': '高', 'normal': '正常', 'low': '低'}
    PRIORITY_ORDER = ['high', 'normal', 'low']

    #: 优先级色块（``None`` = 不画色块，即「正常」保持默认外观）。
    #:
    #: ⚠️ **亮色 / 暗色各一套**：暗色下用浅一档的色，否则深红 / 深绿在深色背景上
    #: 对比度不足（见 ``widgets/AGENTS.md`` 的「控件里的颜色」一节）。
    #: ⚠️ **只画 ``QIcon`` 色块，不给文字 ``setStyleSheet('color: ...')``**：那样会
    #: 盖掉用户可编辑的 ``zml_window_style.qss``，且 ``QComboBox`` 的弹出列表未必跟着变。
    PRIORITY_COLOR = {
        'high': ('#c62828', '#ef9a9a'),      # 红：亮色 / 暗色
        'normal': None,
        'low': ('#2e7d32', '#a5d6a7'),       # 绿：亮色 / 暗色
    }

    #: 优先级色块的边长（像素）。
    PRIORITY_DOT = 10

    #: 路径存在名称单元格的这个角色里（``text()`` 是给人看的名字，不是路径）
    PATH_ROLE = QtCore.Qt.ItemDataRole.UserRole

    # ==== 列的编号（改列顺序时只改这里）====
    COL_ENABLED = 0
    COL_PRIORITY = 1
    COL_NAME = 2
    COL_STATE = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False  # 搭界面时不触发保存
        self._loading_plugin = False  # 正在临时加载（防连点）
        self._resizing = False  # 正在分配列宽（防止 setColumnWidth 递归）
        self._scan_seq = 0  # 扫描序号：只有最新一次的结果会铺到界面上
        self._scan_running = False  # 有一轮扫描正在进行（见 update_items 的合并规则）
        self._refresh_again = False  # 扫描期间又有人要求刷新（铺完再补一轮）
        self._scanners = []  # 本控件发起的扫描线程（关标签时清空引用）
        #: 扫描完成后要选中的路径（``None`` = 不选）。见 :meth:`select_after_refresh`。
        self._pending_select = None
        #: 本次运行内是否已经扫描过至少一次（底栏「上次扫描」时间戳用）。
        self._scanned_once = False
        #: 右侧详情此刻对应的路径（``None`` = 没有选中）。**按路径记，不按行号** ——
        #: 重扫之后行序可能变（见 :meth:`_show_selection`）。
        self._shown_path = None
        #: 多选摘要此刻对应的路径列表（空列表 = 当前不是多选态）。
        self._multi_paths = []
        #: ``{规范化路径: 这一行的数据}`` —— 表格铺行时填好，右侧详情与底栏统计都读它。
        #:
        #: ⚠️ **为什么不每次现算**：右侧详情要显示描述 / 来源 / 依赖，这些来自插件文件头
        #: （``get_meta``，读文件正文）。铺行时 :func:`collect_rows` 已经算过一遍了，
        #: 选中一行再算一遍就是白读一次盘。这张表就是那份快照，铺完行之后**只读**。
        self._row_meta = {}
        self._build_ui()

        # ⚠️ **构造时完全不读数据**（也**不**扫目录）：这里**刻意不调 update_items()** ——
        #    打开「设置 → 插件」时，``TabWidget.get_widget`` 的 ``oper`` 已经会调一次
        #    （见 ``main.edit_setup_files``），两处都调就会**扫两遍**：第二次 ``_apply``
        #    会把刚铺好的行（含控件）全部销毁重建，用户看到的是「列表闪一下」，实测
        #    还会让刚点下去的按钮变成悬空引用。
        #    数据由使用方在**显示之后**调 :meth:`update_items` 拉取；本类的 ``test_1`` 也是这么做的。

    # ============================================================== 搭界面
    def _build_ui(self):
        """搭出四段式界面：顶部说明 + 全局动作 / 表格 / 右侧详情 / 底栏统计."""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        layout.addWidget(self._build_header())
        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_table())
        splitter.addWidget(self._build_info())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        # ⚠️ ``setSizes`` 只定**初始**比例。窗口之后变窄时，``QSplitter`` 按
        #    ``stretchFactor`` 分配多余空间，**不会**按比例回收右栏 —— 于是右栏一直
        #    占着初始宽度，表格被压到下限后整个页面就撑宽了父控件（2026-11-06 用户
        #    报告的正是这个）。真正的修正在 :meth:`_on_container_resized`。
        splitter.setSizes([640, self.INFO_DEFAULT_WIDTH])
        splitter.splitterMoved.connect(self._on_splitter_moved)
        # ⚠️ **拖动分隔条时，表格自己会变宽 / 变窄，但外层控件不触发 ``resizeEvent``**
        #    （2026-11-06 用户报告「左右拖动时表格宽度不跟着变，空间没利用起来」）。
        #    所以列宽重算不能只挂在 ``resizeEvent`` 上，这里再补两条触发：
        #    ① ``splitterMoved``：用户拖动的那一刻；② 表格自己的事件过滤器
        #    （见 :meth:`eventFilter`），兜住滚动条出现 / 消失等细微变化。
        splitter.splitterMoved.connect(self._on_splitter_changed)
        self.splitter = splitter
        layout.addWidget(splitter, stretch=1)
        layout.addWidget(self._build_status_bar())

        # ⚠️⚠️ **这两行是「页面能被压窄」的关键**（2026-11-06，用户报告
        #    「把上一级控件撑宽了」）：
        #
        #    ``QWidget`` 的 ``minimumSizeHint`` 是由布局里**所有子控件的最小宽度累加**
        #    出来的。本页那一行工具条（三个按钮 + 两个勾选框 + 搜索框 ≈ 576 px）
        #    加上 splitter 与边距，把整个控件的 ``minimumWidth`` 顶到了 **631 px** ——
        #    于是用户把窗口拖窄时 Qt 直接拒绝，看起来就是「页面自己撑住了上一级容器」。
        #
        #    1. ``layout.setSizeConstraint(SetNoConstraint)``：不让布局把自己的最小尺寸
        #       **回写给父控件**（默认的 ``SetDefaultConstraint`` 正是干这件事的）；
        #    2. ``self.setMinimumWidth(0)``：清掉已经算出来的那个 631。
        #
        #    代价：窗口极窄（< 500 px）时工具条那几项会被挤小、文字省略，而不是
        #    优雅地换行。这是边缘情况，比「根本压不下去」好得多；要彻底优雅得把
        #    工具条改成流式布局，不在本次范围内。
        layout.setSizeConstraint(
            QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        self.setMinimumWidth(0)
        # ★ 真正起作用的一句：让上层布局忽略本页的宽度建议（见上面那段说明）
        policy = self.sizePolicy()
        policy.setHorizontalPolicy(QtWidgets.QSizePolicy.Policy.Ignored)
        # ⚠️ 竖直方向保留 Preferred：高度该多大就多大，别让标签页把它拉成一条线。
        policy.setVerticalPolicy(QtWidgets.QSizePolicy.Policy.Preferred)
        self.setSizePolicy(policy)

    def _on_splitter_moved(self, pos, index):
        """用户手动拖过分隔条：记住这个宽度，之后窗口变化尽量以它为准."""
        sizes = self.splitter.sizes()
        if len(sizes) == 2:
            self._user_info_width = max(sizes[1], 0)

    def _on_splitter_changed(self, pos, index):
        """拖动分隔条时：记住宽度 **并立刻重算列宽**（否则表格不跟着变）.

        ⚠️⚠️ 这是「拖动时表格宽度不跟着变」的修复（2026-11-06 用户报告）：
        拖动分隔条改变的是 **左栏容器的宽度**，而 ``PluginListEdit`` 自己的尺寸
        没变，``resizeEvent`` 根本不会触发 —— 于是 ``_fit_columns`` 不跑，名称列
        停在旧宽度上：左栏变宽时右边留一片空白、变窄时又挤出横向滚动条。

        ⚠️ 用 ``QTimer.singleShot(0, ...)`` 把重算推到下一轮事件循环：
        ``splitterMoved`` 发出时，表格的 ``viewport()`` 还是**旧**宽度。
        ⚠️ 计时器**不传 self 作 parent** 且回调里先判一次是否已销毁（与
        ``image_browser`` / ``message.py`` 同一写法）。
        """
        sizes = self.splitter.sizes()
        if len(sizes) == 2:
            self._user_info_width = max(sizes[1], 0)
        QtCore.QTimer.singleShot(0, self._fit_columns_later)

    def _fit_columns_later(self):
        """下一轮事件循环再算列宽（控件已销毁时什么也不做）."""
        if _is_deleted(self):
            return
        self._fit_columns()

    def eventFilter(self, obj, event):
        """表格的事件过滤器：尺寸一变就重算列宽.

        ⚠️⚠️ **方法名必须是 ``eventFilter``，不能写成 ``_on_table_event`` 之类的名字**
        （2026-11-06 踩过一次）：``installEventFilter(self)`` 之后，Qt 回调的是
        **``eventFilter`` 这个固定的虚函数名**，换个名字就**永远不被调用**，
        而且不报任何错 —— 表现为「拖分隔条、滚动条出现，列宽都不跟着变」。

        ⚠️ **必须推迟到下一轮事件循环再算**：``Resize`` 事件到达的那一刻，表格的
        ``viewport().width()`` 还是**旧值**（Qt 先发事件、后更新内部几何）。当场算
        会永远慢一拍 —— 表现为「拖完停手，列宽才对上上一次的宽度」。
        """
        if obj is getattr(self, 'table', None) and \
                event.type() == QtCore.QEvent.Type.Resize:
            QtCore.QTimer.singleShot(0, self._fit_columns_later)
        return super().eventFilter(obj, event)

    def _on_container_resized(self):
        """窗口变窄时，按比例把右栏的宽度**还一部分给表格**（不撑宽父控件）.

        ⚠️⚠️ **这是「页面能被压窄」的关键**（2026-11-06，用户报告「把上一级控件
        撑宽了」）：``QSplitter`` 只在「有多余空间」时按 ``stretchFactor`` 分配，
        窗口变窄时它**只从 stretch 大的那边扣**。这里左右都是 ``Preferred``、
        stretch 又是 (1, 0)，于是表格一路被压到底，右栏岿然不动 —— 页面宽度就被
        钉死了。

        所以每次尺寸变化都主动重算一次：右栏**最多占 45%、且不超过用户拖出来的宽度**，
        多出来的部分**还给表格**（总宽守恒，不是凭空丢弃）。
        """
        sizes = self.splitter.sizes()
        if len(sizes) != 2:
            return
        total = sizes[0] + sizes[1]
        if total <= 0:
            return
        preferred = getattr(self, '_user_info_width', self.INFO_DEFAULT_WIDTH)
        cap = max(self.INFO_SQUEEZE_MIN, min(preferred, int(total * 0.45)))
        left, right = sizes
        if right > cap:
            # 右栏太宽：把差额**还给表格**（总宽守恒）
            left, right = left + (right - cap), cap
        elif right < cap and left > self.TABLE_SQUEEZE_MIN:
            # 右栏比该有的窄、而表格还宽裕：补回来一点
            take = min(cap - right, left - self.TABLE_SQUEEZE_MIN)
            left, right = left - take, right + take
        if (left, right) != tuple(sizes):
            self.splitter.setSizes([left, right])

    def _build_header(self):
        """顶部：标题 + 固定说明 + 全局动作按钮（添加 / 重新扫描 / 恢复默认）。

        ⚠️ **说明区高度固定、只随文字换行**：它不参与拉伸（``addWidget`` 不传
        ``stretch``），所以窗口拉高时多出来的空间全给表格与右栏 —— 否则说明区会
        跟着变高，把表格挤下去。

        ⚠️⚠️ **说明文字必须用「宽度下限为 0」的标签**（2026-11-06，用户报告
        「把上一级控件撑宽了」的**真正主因**就在这里）：

        那段 ``INTRO`` 是**最长的一行**（约 40 个汉字 ≈ 420 px），而普通换行
        ``QLabel`` 的 ``minimumSizeHint()`` 会按最长行报宽度。于是整个页面被它
        顶到 **631 px 的最小宽度** —— 窗口再也压不窄，表现就是「撑宽上一级」。
        （而 ``QSplitter`` 那一路只有 290 px，从来不是瓶颈。排查时容易只看表格和
        右栏，反而漏掉顶部这一段。）

        解决方式与 :meth:`_long_label` 相同：用 :class:`_LongLabel`（重写
        ``minimumSizeHint`` 把宽度报成 0），文字靠 ``setWordWrap(True)`` 折行。
        """
        header = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title = QtWidgets.QLabel('插件')
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        # ⚠️ ``setWordWrap(True)`` + 顶部说明里**已经有换行**：两者缺一不可 ——
        #    没有换行，三条要点挤成一段没人读；没有 wordWrap，窗口一窄文字被硬裁。
        # ⚠️ 必须是 _LongLabel：普通 QLabel 会按最长行报出 420 px 的最小宽度，
        #    把整个页面撑到 631 压不下来（见上面那段说明）。
        intro = self._long_label()
        intro.setText(self.INTRO)
        layout.addWidget(intro)

        # ---- 全局动作 ----
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(6)
        self.btn_add = QtWidgets.QToolButton()
        self.btn_add.setText('＋ 添加…')
        self.btn_add.setToolTip('登记一个新的插件脚本（追加到列表末尾）')
        self.btn_add.clicked.connect(self.add_file)
        bar.addWidget(self.btn_add)

        self.btn_rescan = QtWidgets.QToolButton()
        self.btn_rescan.setText('↻ 重新扫描')
        self.btn_rescan.setToolTip(
            '重新扫描插件目录、刷新全部状态\n'
            '（新装了插件、或想再看一眼现在到底谁加载了时用它）')
        self.btn_rescan.clicked.connect(self._on_rescan_clicked)
        bar.addWidget(self.btn_rescan)

        self.btn_reset = QtWidgets.QToolButton()
        self.btn_reset.setText('⤺ 恢复默认')
        self.btn_reset.setToolTip(
            '清除你对插件的所有手动设置：\n'
            '· 每个插件回到它在文件里声明的默认状态\n'
            '· 所有优先级恢复为「正常」\n'
            '· 重新扫描一次插件目录')
        self.btn_reset.clicked.connect(self.reset_files)
        bar.addWidget(self.btn_reset)

        bar.addStretch(1)

        # ---- 筛选（右对齐；2026-11-06 P3 加）----
        # ⚠️ **筛选只隐藏行，不删行、不动名单**：``setRowHidden`` 不影响 ``_row_path`` /
        #    选中 / 增删改的任何逻辑，所以「有筛选时勾选 / 临时加载 / 移除」照常工作。
        #    ⚠️ 也**不要**用「重建表格只铺匹配行」那种做法 —— 那会让行号与路径对不上，
        #    并且把``_apply_changes``「只就地更新、不重建」的既有纪律推翻。
        self.filter_only_pending = QtWidgets.QCheckBox('只看未加载')
        self.filter_only_pending.setToolTip(
            '只显示本次运行还没加载的插件（含「已禁用」与「勾选了但还没重启」）')
        self.filter_only_pending.toggled.connect(self._on_filter_changed)
        bar.addWidget(self.filter_only_pending)

        self.filter_only_issue = QtWidgets.QCheckBox('只看有问题')
        self.filter_only_issue.setToolTip(
            '只显示有问题的插件：文件缺失、或上次执行失败')
        self.filter_only_issue.toggled.connect(self._on_filter_changed)
        bar.addWidget(self.filter_only_issue)

        self.filter_edit = QtWidgets.QLineEdit()
        self.filter_edit.setPlaceholderText('搜索名称 / 描述 / 路径…')
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setFixedWidth(200)
        self.filter_edit.setToolTip(
            '按名称、描述或文件路径筛选（不区分大小写）\n'
            '输入后列表只显示匹配的行，其余照常')
        # ⚠️ 用 ``textChanged`` 而不是 ``returnPressed``：插件只有几十个，逐键过滤
        #    的成本可以忽略，而"边打边收窄"比"按回车才生效"好用得多。
        self.filter_edit.textChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_edit)

        # ⚠️⚠️ **把工具条包进一个容器，并解除它的尺寸约束**（2026-11-06）：
        #
        #    这一行的小控件（三个按钮 217 + 两个勾选框 172 + 搜索框 200 + 间距）
        #    最小宽度加起来约 576 px。直接 ``addLayout`` 的话，这个数字会**逐层往上
        #    累加**成整个页面的 ``minimumSizeHint``（实测 631 px）—— 窗口再也压不窄。
        #
        #    包一层容器 + ``SetNoConstraint`` 之后，这 576 **不再往上传播**；
        #    窗口窄到放不下时，Qt 会把这一行里的控件挤小（文字省略），而不是拒绝缩小。
        #    ⚠️ 容器本身也要 ``setMinimumWidth(0)``，否则它自己的 minHint 照样传上去。
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        bar_host = QtWidgets.QWidget()
        bar_host.setMinimumWidth(0)
        bar_host.setLayout(bar)
        layout.addWidget(bar_host)
        return header

    def _build_table(self):
        """中间：四列表格（默认加载 / 优先级 / 名称 / 状态）."""
        table = QtWidgets.QTableWidget()
        self.table = table
        # ⚠️ 装事件过滤器：表格自己的尺寸变化（拖分隔条 / 滚动条出现消失）不会触发
        #    外层控件的 ``resizeEvent``，列宽得靠这条链重新分配（见 :meth:`eventFilter`）。
        table.installEventFilter(self)
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(['默认加载', '优先级', '名称', '状态'])
        table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.setDragDropMode(
            QtWidgets.QAbstractItemView.DragDropMode.NoDragDrop)  # 不支持排序
        # ⚠️ 行高定为固定值：状态列的图标与名称列的小标记都按这个高度对齐，
        #    ``ResizeToContents`` 会被 cell widget（勾选框 / 下拉框）的 sizeHint
        #    撑得忽高忽低（message.py 踩过同一个坑）。
        table.verticalHeader().setSectionResizeMode(
            QtWidgets.QHeaderView.ResizeMode.Fixed)
        for row in range(table.rowCount()):
            table.setRowHeight(row, self.ROW_HEIGHT)

        header = table.horizontalHeader()
        mode = QtWidgets.QHeaderView.ResizeMode
        header.setSectionResizeMode(self.COL_ENABLED, mode.Fixed)
        header.setSectionResizeMode(self.COL_PRIORITY, mode.Fixed)
        header.setSectionResizeMode(self.COL_NAME, mode.Interactive)
        header.setSectionResizeMode(self.COL_STATE, mode.Fixed)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(24)
        table.setColumnWidth(self.COL_ENABLED, self.COL_ENABLED_WIDTH)
        table.setColumnWidth(self.COL_PRIORITY, self.COL_PRIORITY_WIDTH)
        table.setColumnWidth(self.COL_STATE, self.COL_STATE_WIDTH)

        table.doubleClicked.connect(self._on_double_clicked)
        # ⚠️ 选中变化要刷右侧详情：``itemSelectionChanged`` 在多选时也会触发，
        #    所以右栏必须能吃「选了好几个」这种情况（见 _show_selection）。
        table.itemSelectionChanged.connect(self._on_selection_changed)
        # ⚠️ 表格是子控件：它自己的右键事件**不会冒泡**到本控件的 contextMenuEvent，
        #    必须直接替换它的。这里把「替换前那个原实现」存下来，兜底时交还给它
        #    （照 ``widgets/AGENTS.md`` 的写法：调用 ``QTableWidget.contextMenuEvent``
        #    会绕开本控件，所以存下来的是 QTableWidget 的绑定方法，这里是**对的**
        #    —— 表格自己没有额外的右键逻辑，交还基类即可）。
        table.contextMenuEvent = self._on_table_context_menu
        return table

    def _on_table_context_menu(self, event):
        """表格的右键菜单（⚠️ 只对表格生效；本控件自己的 contextMenuEvent 兜底）."""
        self._popup_context_menu(event.globalPos())

    def _build_info(self):
        """右侧：选中插件的详情（空状态 / 单选 / 多选三种形态）.

        ⚠️⚠️ **这里不能给一个「够宽」的最小宽度**（2026-11-06 用户报告「开关把上一级
        控件撑宽了」，实测根因就在这一行）：

        ``QSplitter`` 保证**两侧都不小于各自的 window 最小宽度**。一旦这里
        ``setMinimumWidth(260)``，右栏就有了 260 的硬下限 —— 窗口变窄时，
        splitter 只能从**表格**那边扣，右栏**纹丝不动**；等表格被压到下限，
        splitter 整体就会撑出父控件，表现为「这个页面把标签页 / 主窗口撑宽」。

        ⚠️ 所以这里**只用 ``setMinimumWidth(0)`` 明确表达「宽度随 splitter 分配」**，
        真正的下限交给各个子控件自己去报（那一行只有开关 46 + 几个短标签，本来就很小）。
        用户仍然可以拖 splitter 把它拉宽，只是**不再能窄到布局发疯** —— 那个边界由
        :meth:`_fit_columns` 与各标签的省略号自然兜住。
        """
        panel = QtWidgets.QWidget()
        self.info_panel = panel
        # ⚠️ 必须显式写 0：QLabel 子控件的 ``minimumSizeHint`` 会把父容器的最小宽度
        #    顶起来，而 ``QSplitter`` 会老老实实尊重它。0 不改变子控件的下限，
        #    只是不允许本容器**额外**抬高一道墙。
        panel.setMinimumWidth(0)
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # ---- 空状态 ----
        self.info_empty = QtWidgets.QLabel(self.EMPTY_HINT)
        self.info_empty.setWordWrap(True)
        self.info_empty.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignLeft)
        self.info_empty.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.info_empty)

        # ---- 单选详情 ----
        # ⚠️ 用一个独立的容器整体显隐（而不是逐个 setVisible），否则切换选中项时
        #    会有一堆控件来回闪烁。
        detail = QtWidgets.QWidget()
        self.info_detail = detail
        grid = QtWidgets.QGridLayout(detail)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        grid.setColumnStretch(1, 1)
        # ⚠️ 第 0 列（字段名）固定宽度、第 1 列吃掉剩余宽度：否则长路径会把
        #    「文件」那个单元格撑宽，整行文字挤成一条缝（见下面 _field 的说明）。
        grid.setColumnMinimumWidth(0, 34)
        grid.setColumnStretch(0, 0)
        # ⚠️ **解除尺寸约束**：详情里有三行横排（开关 + 文字、优先级、三个按钮），
        #    它们的最小宽度一累加就把右栏顶到 229 px，于是 splitter 再也不能把右栏
        #    压窄（2026-11-06 用户报告「撑宽上一级」的一环）。这里让布局**不把**
        #    子控件的最小宽度回写给父控件，窗口太窄时由文字省略兜住。
        grid.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        detail.setMinimumWidth(0)

        self.info_title = QtWidgets.QLabel()
        title_font = self.info_title.font()
        title_font.setBold(True)
        self.info_title.setFont(title_font)
        self.info_title.setWordWrap(True)
        grid.addWidget(self.info_title, 0, 0, 1, 2)

        self.info_desc = QtWidgets.QLabel()
        self.info_desc.setWordWrap(True)
        grid.addWidget(self._field('描述'), 1, 0)
        grid.addWidget(self.info_desc, 1, 1)

        # ⚠️ 路径 / 状态这类**可能很长**的标签统一用 :meth:`_long_label`：``QLabel``
        #    关掉换行后 minimumSizeHint 就是整段文字的宽度，长路径会把右栏顶宽
        #    （image_browser 实测：1512 px 的路径把窗口压成两半）。
        #    ⚠️ 光有 ``setWordWrap(True)`` **不够**：换行的 QLabel 仍会按「最长的
        #    不可断开片段」报一个很宽的 minimumSizeHint，中文路径里的
        #    ``OneDrive\MyProjects\zml\projects\zml\zmlx\scen\...`` 就没有可断点 ——
        #    所以还要把水平策略设成 ``Ignored``（见 _long_label）。
        self.info_path = self._long_label()
        grid.addWidget(self._field('文件'), 2, 0)
        grid.addWidget(self.info_path, 2, 1)

        self.info_source = self._long_label()
        grid.addWidget(self._field('来源'), 3, 0)
        grid.addWidget(self.info_source, 3, 1)

        self.info_state = self._long_label()
        grid.addWidget(self._field('状态'), 4, 0)
        grid.addWidget(self.info_state, 4, 1)

        # ---- 设置（与表格的双向联动见 _on_enabled_changed / _on_priority_changed）----
        # ⚠️ 这里是**滑动开关**而不是勾选框（2026-11-06 用户要求）：
        #    - 表格那一列**保持勾选框**：它是「逐行批量扫视 + 快速切换」的场合，
        #      勾/空的对比更强、也更容易扫（20 多个 46px 滑块竖排会显得嘈杂，
        #      而且行高 26 与开关高 24 几乎顶满格子，相邻行容易点错）；
        #    - 右栏是「针对一个插件做决定」，开关把「开 / 关」表达得更直接，
        #      一行只有一个，也不存在密集误触的问题。
        #    ⚠️ 两边的接线完全同构（都是 ``toggled(bool)``），所以
        #    ``_on_info_enabled_toggled`` 一个字都不用改。
        enabled_row = QtWidgets.QHBoxLayout()
        enabled_row.setContentsMargins(0, 0, 0, 0)
        enabled_row.setSpacing(6)
        self.info_enabled = _Switch()
        self.info_enabled.setToolTip('与表格第一列是同一个设置，改哪边都一样')
        self.info_enabled.toggled.connect(self._on_info_enabled_toggled)
        enabled_row.addWidget(self.info_enabled)
        enabled_row.addWidget(QtWidgets.QLabel('启动时自动加载（重启后生效）'))
        enabled_row.addStretch(1)
        grid.addLayout(enabled_row, 5, 0, 1, 2)

        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        row.addWidget(QtWidgets.QLabel('优先级'))
        self.info_priority = QtWidgets.QComboBox()
        dark = self._is_dark(self)
        for value in self.PRIORITY_ORDER:
            icon = self._priority_icon(value, dark)
            if icon is None:
                self.info_priority.addItem(self.PRIORITY_TEXT[value], value)
            else:
                self.info_priority.addItem(
                    icon, self.PRIORITY_TEXT[value], value)
        self.info_priority.setToolTip('与表格第二列是同一个设置，改哪边都一样')
        self.info_priority.currentIndexChanged.connect(
            self._on_info_priority_changed)
        row.addWidget(self.info_priority)
        row.addStretch(1)
        grid.addLayout(row, 6, 0, 1, 2)

        # ---- 动作 ----
        actions = QtWidgets.QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(6)
        self.btn_load = QtWidgets.QPushButton('临时加载')
        self.btn_load.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_load.clicked.connect(self._on_load_clicked)
        actions.addWidget(self.btn_load)
        self.btn_open = QtWidgets.QToolButton()
        self.btn_open.setText('打开源码')
        self.btn_open.setToolTip('在代码编辑器中打开这个插件（也可以在列表里双击）')
        self.btn_open.clicked.connect(self._on_open_clicked)
        actions.addWidget(self.btn_open)
        self.btn_remove = QtWidgets.QToolButton()
        self.btn_remove.setText('从列表移除')
        self.btn_remove.setToolTip(
            '把这条记录移出插件名单 —— **不删除磁盘文件**')
        self.btn_remove.clicked.connect(self._on_remove_clicked)
        actions.addWidget(self.btn_remove)
        actions.addStretch(1)
        grid.addLayout(actions, 7, 0, 1, 2)

        # ---- 上下文提示（只在有意义时出现，见 _sync_info_note）----
        self.info_note = self._long_label()
        self.info_note.setVisible(False)
        grid.addWidget(self.info_note, 8, 0, 1, 2)
        grid.setRowStretch(9, 1)
        layout.addWidget(detail)

        # ---- 多选摘要 ----
        multi = QtWidgets.QWidget()
        self.info_multi = multi
        multi_layout = QtWidgets.QVBoxLayout(multi)
        multi_layout.setContentsMargins(0, 0, 0, 0)
        multi_layout.setSpacing(6)
        self.info_multi_text = QtWidgets.QLabel()
        self.info_multi_text.setWordWrap(True)
        multi_layout.addWidget(self.info_multi_text)
        multi_row = QtWidgets.QHBoxLayout()
        multi_row.setContentsMargins(0, 0, 0, 0)
        multi_row.setSpacing(6)
        self.btn_multi_on = QtWidgets.QToolButton()
        self.btn_multi_on.setText('设为默认加载')
        self.btn_multi_on.setToolTip('把选中的插件全部设为「启动时自动加载」（重启后生效）')
        self.btn_multi_on.clicked.connect(lambda: self._set_selected_enabled(True))
        multi_row.addWidget(self.btn_multi_on)
        self.btn_multi_off = QtWidgets.QToolButton()
        self.btn_multi_off.setText('设为不加载')
        self.btn_multi_off.setToolTip('把选中的插件全部设为「启动时不加载」（重启后生效）')
        self.btn_multi_off.clicked.connect(lambda: self._set_selected_enabled(False))
        multi_row.addWidget(self.btn_multi_off)
        self.btn_multi_remove = QtWidgets.QToolButton()
        self.btn_multi_remove.setText('移除可移除的')
        self.btn_multi_remove.setToolTip(
            '把选中项里能移除的移出名单（不删文件）；不能移除的会告诉你原因')
        self.btn_multi_remove.clicked.connect(self._on_multi_remove_clicked)
        multi_row.addWidget(self.btn_multi_remove)
        multi_row.addStretch(1)
        multi_layout.addLayout(multi_row)
        multi_layout.addStretch(1)
        layout.addWidget(multi)

        layout.addStretch(1)
        # 初始为「什么都没选」的空状态
        self._set_info_mode('empty')
        return panel

    def _build_status_bar(self):
        """底栏：一行统计（已加载 / 未加载 / 失败 / 缺失 / 总数）+ 扫描状态.

        ⚠️ 两段文字都用 :meth:`_long_label`（宽度下限 0）：统计行最长时有
        「✓ 已加载 14　○ 未加载 3　⚠ 失败 0　✕ 缺失 1　共 18　｜　筛选后显示 12 个」，
        普通 ``QLabel`` 会把它算成 400+ px 的最小宽度，把整个页面撑住（2026-11-06
        实测底栏贡献 421 px）。窗口够宽时它们照常显示全称，窄了由省略号兜住。
        """
        bar = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.status_summary = self._long_label()
        layout.addWidget(self.status_summary, 1)
        self.status_hint = self._long_label()
        layout.addWidget(self.status_hint, 0)
        return bar

    # ============================================================== 尺寸
    @staticmethod
    def _field(text):
        """右侧详情里的**字段名**（描述 / 文件 / 来源 / 状态）.

        ⚠️ 顶部对齐：值是多行时，字段名要贴着第一行，而不是浮在正中间。
        """
        label = QtWidgets.QLabel(text)
        label.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop
                           | QtCore.Qt.AlignmentFlag.AlignLeft)
        return label

    @staticmethod
    def _long_label():
        """右侧详情里**可能很长**的值标签（路径 / 来源 / 状态）.

        ⚠️⚠️ **必须重写 ``minimumSizeHint``，这是右栏能被压窄的唯一手段**
        （2026-11-06 实测，用户报告「开关把上一级控件撑宽了」）：

        ``QLabel`` 对**长单行文本**（典型就是长路径 ``C:\\Users\\...\\zml_plugin.py``）
        的 ``minimumSizeHint()`` 返回**整段文字的宽度**（实测 373~525 px），
        而 ``QSplitter`` 正是拿子控件的 ``minimumSizeHint`` 当**硬下限**的 ——
        于是右栏永远不能窄于这个宽度。窗口一变窄，splitter 只能从表格那边扣；
        表格扣到下限之后，整个页面就开始撑宽父控件。

        ⚠️ 下面几种写法都**试过、都不管用**（别再往回改）：

        =====================================  ==========================
        写法                                    结果
        =====================================  ==========================
        ``setWordWrap(True)``                  只影响绘制，不改 minHint
        ``Ignored`` 水平策略                    只影响拉伸权重，不改 minHint
        ``setMinimumWidth(0)``                 只清显式下限，minHint 照样生效
        ``setMinimumSize(0, 0)``               同上 —— minHint 是**重算**的
        ✅ **重写 ``minimumSizeHint()``**        真正把下限钉成 0
        =====================================  ==========================

        把宽度报成 0 之后，文字由「换行 + 省略号」兜住，splitter 想压多窄都行。
        高度仍然沿用基类的值，否则右栏的竖直布局会塌。
        """
        class _LongLabel(QtWidgets.QLabel):
            """宽度下限恒为 0 的标签（理由见 :meth:`PluginListEdit._long_label`）."""

            def minimumSizeHint(self):
                return QtCore.QSize(0, super().minimumSizeHint().height())

        label = _LongLabel()
        label.setWordWrap(True)
        label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored,
                            QtWidgets.QSizePolicy.Policy.Preferred)
        label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    def sizeHint(self):
        """打开成标签页时的初始尺寸：窄了表格只剩三四行，宽了右栏又太空."""
        hint = super().sizeHint()
        return QtCore.QSize(max(hint.width(), self.DEFAULT_SIZE[0]),
                            max(hint.height(), self.DEFAULT_SIZE[1]))

    def resizeEvent(self, event):
        """窗口尺寸变化时：回收右栏宽度 + 重新分配名称列的宽度.

        ⚠️ 顺序不能反：先调 :meth:`_on_container_resized` 把左右分配好，
        ``_fit_columns`` 才会拿到正确的 viewport 宽度。
        ⚠️ 用 ``QTimer.singleShot(0, ...)`` 而不能在这里直接算：``ResizeEvent``
        到达时 splitter 的新尺寸还没落到子控件上（``message.py`` 踩过同一类坑）。
        """
        super().resizeEvent(event)
        self._on_container_resized()
        self._fit_columns()

    def _fit_columns(self):
        """把剩余宽度分给「名称」列；窗口太窄时**按比例压缩前三列**（2026-11-06 改）.

        ⚠️⚠️ **这里以前把前三列写死在 ``COL_ENABLED_WIDTH`` 等常量上**，于是表格的
        最小宽度被钉成「76 + 84 + 76 + 名称最小 120」≈ 356 px —— 整个页面**再也压不窄**，
        表现就是用户报告的「把上一级控件撑宽了」。现在改成两级策略：

        1. **宽裕时**：前三列按常量给足，名称列吃掉全部剩余；
        2. **放不下时**：前三列按同一比例**收缩**到各自的 ``_COL_SQUEEZE_MIN``，
           名称列让到 ``COL_NAME_MIN_WIDTH``；再放不下才由表格出横向滚动条。

        这样页面能一路压到很窄而布局不崩，也不会在最常见的中等宽度下挤掉列名。

        ⚠️ 仍然用 ``Interactive`` 而不是 ``Stretch``：``Stretch`` 会把宽度平均摊到
        「剩余空间」，窗口一窄就摊得只剩几个字符；自己算才能控制「先压谁、压到哪」。

        ⚠️ ``_resizing`` 防递归：``setColumnWidth`` 会触发 ``sectionResized``。

        ⚠️ **极窄时允许出横向滚动条**（2026-11-06）：四列的「下限之和」
        （34+58+56+84 = 232）是字号决定的硬底线，可用宽度比它还小时**不可能**排得
        下。这时按各自的 ``COL_SQUEEZE_MIN`` 定格、由表格出横向滚动条 —— 硬凑成
        「刚好等于视口」只会把文字压成几个像素，反而不可读。用户把分隔条一路拖到
        关闭左栏，属于这种情形。
        """
        if self._resizing:
            return
        wanted = (self.COL_ENABLED_WIDTH, self.COL_PRIORITY_WIDTH,
                  self.COL_STATE_WIDTH)
        floor = self.COL_SQUEEZE_MIN
        # ⚠️⚠️ **用「可用宽度」而不是裸的 ``viewport().width()``**（2026-11-06）：
        #    竖直滚动条（列表够长时出现）会占掉右侧一截，而它「刚好要出现 / 刚好
        #    消失」的那一档，``viewport().width()`` 反映的仍是没有它时的宽度。
        #    直接拿它算列宽，就会在「算宽 → 撑出横向滚动条 → 视口变窄 → 再算」之间
        #    来回抖，最终**稳定地差一条滚动条的宽度**（实测逐级缩窄时稳定差 20 px）。
        #    见 :meth:`_viewport_width_available`。
        avail = self._viewport_width_available()
        # ⚠️⚠️ **列的索引不连续**：``wanted`` / ``floor`` 是按「默认加载 / 优先级 /
        #    状态」三个**非名称列**的顺序写的，而它们在表格里是 **0 / 1 / 3** ——
        #    名称列（2）夹在中间。2026-11-06 就因为直接 ``enumerate`` 写到 0/1/2，
        #    把「状态」列的宽度写进了「名称」列，结果列宽合计比视口多出 20 px、
        #    凭空冒出横向滚动条。凡是要「按下标写回某一列」的地方，**一律走这张表**。
        other_cols = (self.COL_ENABLED, self.COL_PRIORITY, self.COL_STATE)
        # 连「最低要求」都放不下 ⇒ 定格在各列下限，交给横向滚动条
        if avail < sum(floor) + self.COL_NAME_MIN_WIDTH:
            for col, width in zip(other_cols, floor):
                self._set_column_width(col, width)
            self._set_column_width(self.COL_NAME, self.COL_NAME_MIN_WIDTH)
            return
        # 先按「够宽」算：名称列拿剩余
        name = avail - sum(wanted)
        if name < self.COL_NAME_MIN_WIDTH:
            # 不够宽 ⇒ 前三列按比例收缩（名称列先保住自己的下限）
            # ⚠️ ``budget`` 是前三列**总共能分到多少**，不能低于各列下限之和。
            budget = max(sum(floor), avail - self.COL_NAME_MIN_WIDTH)
            ratio = budget / float(sum(wanted)) if sum(wanted) > 0 else 1.0
            # ⚠️ 比例收缩后**必须把总和封顶回 budget**：``max(floor, ...)`` 会让
            #    某一列比按比例算的更宽，四列加起来就超出视口。这里从「离下限最远」
            #    的列开始把超出的部分退回去。
            squeezed = [max(floor[i], int(wanted[i] * ratio)) for i in range(3)]
            extra = sum(squeezed) - budget
            idx = 0
            while extra > 0 and idx < 3:
                room = squeezed[idx] - floor[idx]
                take = min(room, extra)
                squeezed[idx] -= take
                extra -= take
                idx += 1
            for col, width in zip(other_cols, squeezed):
                self._set_column_width(col, width)
            name = max(self.COL_NAME_MIN_WIDTH, avail - sum(squeezed))
            self._set_column_width(self.COL_NAME, name)
            return
        for col, width in zip(other_cols, wanted):
            self._set_column_width(col, width)
        self._set_column_width(self.COL_NAME, name)

    def _viewport_width_available(self):
        """表格视口里**真正能用来放列**的宽度（已扣掉竖直滚动条的占用）.

        ⚠️⚠️ **别用裸的 ``viewport().width()``**（2026-11-06 实测踩到）：

        ``setColumnWidth`` 的总和只要比视口宽一点点，Qt 就弹出**横向滚动条**；
        而竖直滚动条「刚好出现 / 刚好消失」的那一档，``viewport().width()`` 给出的
        仍是没有它时的宽度。两者叠加，就是「用视口宽度算列宽 → 撑出滚动条 →
        视口变窄 → 再算」的来回抖，最终稳定地**差一条滚动条的宽度**
        （实测逐级缩窄时稳定差 20 px）。

        这里把竖直滚动条「已占用或即将占用」的厚度先扣掉，列宽总和才算得准。

        Returns:
            int: 可用于列宽的像素宽度（不小于 0）。
        """
        table = self.table
        viewport = table.viewport().width()
        bar = table.verticalScrollBar()
        # ⚠️ 滚动条**已可见**：viewport() 里已经扣过它了，不能重复扣。
        if bar is not None and bar.isVisible():
            width = viewport
        else:
            width = viewport - table.verticalScrollBar().sizeHint().width()
        return max(0, width)

    def _set_column_width(self, col, width):
        """设置某列宽度（内部用，统一处理 ``_resizing`` 防递归）."""
        self._resizing = True
        try:
            if width != self.table.columnWidth(col):
                self.table.setColumnWidth(col, width)
        finally:
            self._resizing = False

    # ============================================================== 读
    def update_items(self):
        """重新收集插件数据并在**后台线程**里算好，算完再**就地更新**界面.

        ⚠️⚠️ **刻意不叫 ``refresh``**（2026-10-22 改名）：``MainWindow.update_items()``
        会在**每次切到这个标签页**时调 ``get_current_widget().refresh()``（它挂在
        ``TabWidget.currentChanged`` 上）。本控件的状态**全都由自己的交互触发**
        —— 勾选、改优先级、点「临时加载」、以及打开时的 ``oper`` —— 一个都不依赖
        「切回来时自动刷一遍」。叫 ``refresh`` 只会让用户每次切到这一页都白算一遍
        （19 行 × 重算状态 + 重写状态格），表现出来就是**切到这个标签时有卡顿**。

        ⚠️ **不在 UI 线程里直接算**：``collect_rows()`` 要给每个插件调
        ``plugins.get_meta()``，那一步**读文件正文**，实测 50 个插件约 700 ms。
        插件数量取决于自动扫描能找到多少外部 ``zml_plugin.py``，在别人的机器上
        可能远多于开发机 —— 放在 UI 线程里就是「点一下『设置 → 插件』卡住再出
        页面」（2026-10-18 用户报告的现象）。

        ⚠️ 因此本方法是**异步**的：立刻返回，界面稍后由 :meth:`_on_scanned` 填好。

        ⚠️⚠️ **默认不重建表单，只更新状态**（2026-10-21 改）：
        结果回来之后走 :meth:`_apply_changes` —— **行还是那几行、控件还是那些控件**，
        只把「该显示的值变了」的那几格写进去：

        - 行数、行序、每个位置的路径都没变 ⇒ 只改 item 文字、勾选框、下拉框选项
          与状态，**一个控件都不重建、一行都不重排**；
        - 只有「多了 / 少了 / 换了插件」（路径序列变了）才 :meth:`_apply` 重建 ——
          Qt 没有「就地替换单元格控件」的便宜做法，插入 / 删除行也会让
          ``setCellWidget`` 建的控件跟着重排，不如一次建干净。

        ⚠️ 重复调用是安全的：**新的扫描会让旧的作废**（见 :attr:`_scan_seq`）。

        ⚠️ **「正在跑的时候又被要求刷新」不进新的一轮，只记一笔**：打开「设置 → 插件」
        这一个动作会招来好几处刷新请求（``MainWindow.get_widget`` 里的 ``update_items()``、
        ``TabWidget`` 的 ``oper``）。若每来一次就起一个 ``_ScanWorker``，同一份数据
        就会被算好几遍。这里改成：扫描期间只置 :attr:`_refresh_again`，这一轮铺完
        再补一次 —— 既不会丢请求，也不会叠出好几轮。

        ⚠️⚠️ **插件集合固定时，根本不用「重扫」**（2026-10-21 加）：
        表格里已经有内容时，走的是 :meth:`_refresh_states` —— 只按**现有行**重算
        默认加载 / 优先级 / 状态（:func:`collect_states`，实测 19 个插件 < 1 ms，就在
        UI 线程里同步做完），**不起线程、不扫目录、不读文件正文、不动表格结构**。

        只有**表格还是空的**（第一次显示）才真正 :func:`collect_rows` 扫一遍并铺表。
        想强制重扫目录（例如新装了插件），用顶部「重新扫描」按钮
        （:meth:`_on_rescan_clicked`）或「恢复默认」（它调 ``plugins.rescan()``）。
        """
        if self._scan_running:
            self._refresh_again = True
            return
        if self.table.rowCount() > 0 and not _is_deleted(self):
            # ★ 快速路径：表单原样保留，只把「状态」这一层重算并就地写回。
            self._refresh_states()
            return
        self._rescan_and_apply()

    def _refresh_states(self):
        """只重算各插件**会变的状态**并就地更新（同步、极轻、不碰表格结构）.

        见 :func:`collect_states` 的说明：插件集合固定时，唯一会变的就是
        「默认加载 / 优先级 / 状态」。这里**不重建任何控件** —— 用户点一下看到的只是
        勾选框 / 状态文字被更到最新值。
        """
        paths = [self._row_path(row) for row in range(self.table.rowCount())]
        if any(path is None for path in paths):   # 行里没有路径（异常状态），老实重扫
            self._rescan_and_apply()
            return
        try:
            rows = collect_states(paths)
        except Exception as err:   # 取状态不该让整页失败
            print(f'Error (when refreshing plugin states): {err}')
            return
        self._loading = True
        try:
            for row, data in enumerate(rows):
                self._update_row(row, data)
                self._remember_state(
                    data['path'], data['state'], data['normal'],
                    disabled=data['disabled'])
        finally:
            self._loading = False
        self._fit_columns()
        # ⚠️ 状态变了（刚临时加载 / 刚勾选）⇒ 筛选的命中行也可能变，必须重算。
        self._apply_filter()
        self._update_summary()
        path, self._pending_select = self._pending_select, None
        if path is not None:
            self._select_path(path)
            self._show_selection()

    def _rescan_and_apply(self):
        """**重扫**：重建插件名单并铺表（后台线程）. 仅用于首次显示 / 强制重扫.

        ⚠️ 重扫要在**后台线程**里做：``collect_rows()`` 会给每个插件调
        ``plugins.get_meta()``，那一步**读文件正文**，实测 50 个插件约 700 ms，
        放在 UI 线程就是「点一下『设置 → 插件』卡住再出页面」（2026-10-18 用户报告）。
        """
        self._scan_running = True
        self._scan_seq += 1
        seq = self._scan_seq
        self.status_hint.setText('正在扫描插件目录…')

        worker = _ScanWorker()
        # ⚠️ 线程的 parent 留空、登记到模块级 _RUNNING_SCANNERS：
        #    见 _RUNNING_SCANNERS 的说明（否则关标签时进程崩溃）。
        worker.sig_done.connect(
            lambda rows, s=seq: self._on_scanned(s, rows))
        worker.finished.connect(lambda w=worker: _forget_scanner(w))
        worker.finished.connect(worker.deleteLater)
        _RUNNING_SCANNERS.append(worker)
        self._scanners.append(worker)

        # ⚠️ **表格还是空的时候不动它**（2026-10-21 加）：控件**首次显示**时本来就
        #    是空的、用户什么也没看见 —— 摆一行「正在扫描…」再抹掉，只是多一次重建
        #    和一次跨列 ↔ 单列的重排版。已有内容时才需要标记：那时用户正看着旧数据，
        #    得让他知道正在重扫。⚠️ 2026-11-06 起这个标记只是底栏一行字 —— 表格内容
        #    原样保留到新结果到来为止，比「先把格子擦空」稳定得多。
        worker.start()

    def _on_scanned(self, seq, rows):
        """扫描线程的结果槽（主线程调用）.

        Args:
            seq: 发起这次扫描时的序号；**不是最新的一次就整个丢弃**。
            rows: :func:`collect_rows` 的返回。
        """
        if _is_deleted(self):
            return
        if seq != self._scan_seq:
            self._scan_running = False   # 这份作废了，但这一轮确实结束了
            return
        self._scanned_once = True
        self._apply_changes(rows)
        self._scan_running = False
        now = QtCore.QTime.currentTime().toString('HH:mm:ss')
        self.status_hint.setText(f'上次扫描 {now}')
        # 扫描期间收到的刷新请求：现在补一轮（见 update_items 的说明）
        if self._refresh_again:
            self._refresh_again = False
            self.update_items()

    def _apply_changes(self, rows):
        """把扫描结果写进表格：**能就地改的就只改，只有行结构变了才重建**.

        判据一句话：**「这一格该显示什么」与「它现在显示什么」不同，才碰它**。

        - 行数一样、且每个位置的路径都一样 ⇒ 走 :meth:`_update_row` 逐格比差异，
          表格的控件全部保留（用户刚点的按钮、选中的行、滚动位置、列宽都不动）；
        - 否则（插件多了 / 少了 / 顺序变了）⇒ 退回 :meth:`_apply` 重建。

        Args:
            rows: :func:`collect_rows` 的返回。
        """
        if not self._same_paths(rows):
            self._apply(rows)
            return

        self._loading = True
        try:
            for row, data in enumerate(rows):
                self._update_row(row, data)
        finally:
            self._loading = False
        self._fit_columns()   # 名称的文字变了，列宽可能跟着变
        self._apply_filter()
        self._update_summary()

        # ★ 「扫描完成后选中某一行」在这里兑现（``update_items()`` 是异步的，见
        #   select_after_refresh）。⚠️ 无论找没找到都要清掉 pending —— 否则它会一直
        #   挂到下一次刷新，在用户完全没预期的时刻突然选中一行。
        path, self._pending_select = self._pending_select, None
        if path is not None:
            self._select_path(path)
        self._show_selection()

    def _same_paths(self, rows):
        """扫描结果的路径序列与表格当前的行是否一一对应（且顺序相同）.

        Returns:
            bool: 一一对应返回 True（调用方走「就地更新」），否则走整表重建。
        """
        if self.table.rowCount() != len(rows):
            return False
        for row, data in enumerate(rows):
            if self._row_path(row) != data['path']:
                return False
        return True

    def _update_row(self, row, data):
        """**就地**更新一行里「会变的那几格」：默认加载 / 优先级 / 状态.

        ⚠️ **只碰会变的格子**（2026-10-21 定）：名称（含手动 / 依赖标记）来自插件
        文件头（``get_meta``，按 mtime 缓存）与名单标记，**重新看一遍列表不会让它们变**；
        真要它们变（新装 / 改名 / 改描述），那条路径会把整张表 :meth:`_apply` 重建，
        因此本方法不必也不该去写它们 —— 少碰就少几次重绘。

        ⚠️ 各列更新方式不同，不能一律 ``setItem``：

        - **默认加载**：``QCheckBox`` 只 ``setChecked``，不重建（重建会让用户手里的点击
          失效）。⚠️ 必须先 ``blockSignals`` —— 否则会反过来调
          ``_on_enabled_changed`` 再写一次配置；
        - **优先级**：同理只 ``setCurrentIndex``（``_on_priority_changed`` 会再触发刷新）；
        - **状态**：直接改 item 的文字与图标（2026-11-06 起状态列只有 item，见
          :meth:`_set_state_cell`）。

        Args:
            row: 行号。
            data: :func:`collect_rows` 或 :func:`collect_states` 的一项
                （后者只有 ``path`` / ``disabled`` / ``priority`` / ``state`` /
                ``normal`` 五个键，本方法只用到这些）。
        """
        table = self.table
        holder = table.cellWidget(row, self.COL_ENABLED)
        check = holder.findChild(QtWidgets.QCheckBox) if holder else None
        if check is not None and check.isChecked() != (not data['disabled']):
            check.blockSignals(True)
            try:
                check.setChecked(not data['disabled'])
            finally:
                check.blockSignals(False)

        # ⚠️ 优先级格里**直接**放的就是 ``QComboBox``（见 ``_make_row``），不是容器 ——
        #    所以 ``findChild`` 找不到它（它不会在自己的子树里找到自己）。
        #    这里先认「就是 combo」，再退回 ``findChild``（兼容以后若真包一层容器）。
        holder = table.cellWidget(row, self.COL_PRIORITY)
        combo = holder if isinstance(holder, QtWidgets.QComboBox) else (
            holder.findChild(QtWidgets.QComboBox) if holder else None)
        if combo is not None and combo.currentData() != data['priority']:
            combo.blockSignals(True)
            try:
                # ★ 连图标一起换：``setCurrentIndex`` 只换文字，**不改**该项的图标 ——
                #   跟着「高 / 低」走的色块必须在这里重画，否则色块会停在旧优先级上。
                index = self.PRIORITY_ORDER.index(data['priority'])
                # ⚠️ ``setItemIcon`` **不接受 None**：切回「正常」时要用**空 QIcon**
                #    显式清掉色块，否则会抛 TypeError。
                icon = self._priority_icon(data['priority'], self._is_dark(self))
                combo.setItemIcon(index, icon if icon is not None else QtGui.QIcon())
                combo.setCurrentIndex(index)
            finally:
                combo.blockSignals(False)

        self._set_state_cell(row, data['state'], data['normal'])

    def _apply(self, rows):
        """**重建**表格（行数 / 行序 / 路径集合变了时才走这里）.

        ⚠️ 重建前仍然要**先把单元格清空**（``_clear_cells``）：行里放着 cell widget
        （勾选框 / 下拉框），``setRowCount`` **不会**移除它们 —— 那会导致「旧控件盖住
        新 item」。这正是 2026-10-18 用户报告过的「勾了默认加载，状态还显示已禁用」。
        （状态列现在不再放 cell widget 了，但前两列仍然是，所以这一步不能省。）

        ⚠️ 行高要**逐行重设**：``setRowCount`` 变多之后，新行不会自动继承 Fixed 模式的
        高度（见 :meth:`_build_table` 里那段注释）。
        """
        table = self.table
        self._loading = True
        try:
            table.clearSelection()
            self._clear_cells()
            # ⚠️ 快照整份换掉再重新填：``setRowCount`` 少了几行时，残留的旧条目
            #    会让底栏统计出「多出来的那几行」，也会让右栏读到已删除的插件。
            self._row_meta = {}
            table.setRowCount(len(rows))
            for row, data in enumerate(rows):
                table.setRowHeight(row, self.ROW_HEIGHT)
                self._make_row(row, data)
        finally:
            self._loading = False
        self._fit_columns()  # 行变了，名称列宽度可能跟着变
        # ⚠️ **重建之后必须重新套用筛选**：``setRowCount`` 会让**所有行重新可见**
        #    （Qt 不保留旧的隐藏标志）。不重算的话，用户「只看有问题」后再点一次
        #    「重新扫描」，筛选就静默失效了。
        self._apply_filter()
        self._update_summary()

        # ★ 「扫描完成后选中某一行」只能在这里兑现：``update_items()`` 是异步的，
        #   调用它的那一刻表格还是空的（见 select_after_refresh）。
        #   ⚠️ 无论找没找到都要清掉 pending —— 否则它会一直挂到下一次刷新，
        #   在用户完全没预期的时刻突然选中一行。
        path, self._pending_select = self._pending_select, None
        if path is not None:
            self._select_path(path)
        self._show_selection()

    def _clear_cells(self):
        """把现有每一格的 item 与 cell widget 都移除（重建前的必要一步）."""
        table = self.table
        for row in range(table.rowCount()):
            for col in range(table.columnCount()):
                widget = table.cellWidget(row, col)
                if widget is not None:
                    table.removeCellWidget(row, col)
                    widget.deleteLater()  # 交给 Qt 回收（它是表格的子对象）
                if table.item(row, col) is not None:
                    table.setItem(row, col, None)

    def _make_row(self, row, data):
        """按 :func:`collect_rows` 算好的**一行数据**铺成一行（只建控件）.

        Args:
            row: 行号。
            data: ``{'path' / 'disabled' / 'priority' / 'name' / 'desc' /
                'standard' / 'state' / 'normal' ...}``（见 :func:`collect_rows`）。
        """
        table = self.table
        path = data['path']

        enabled = QtWidgets.QCheckBox()
        enabled.setChecked(not data['disabled'])
        enabled.setToolTip('取消勾选 = 启动时不自动加载这段代码（重启后生效）。\n'
                           '不影响「临时加载」，也不影响被其它插件作为依赖拉起。')
        enabled.toggled.connect(
            lambda checked, p=path: self._on_enabled_changed(p, checked))
        table.setCellWidget(row, self.COL_ENABLED, self._center(enabled))

        combo = QtWidgets.QComboBox()
        # ★ 每项带一个色块（高=红、低=绿，正常不画）—— 只影响**显示**，
        #   取值仍走 itemData，`_on_priority_changed` 拿到的还是英文值。
        dark = self._is_dark(self)
        for value in self.PRIORITY_ORDER:
            icon = self._priority_icon(value, dark)
            if icon is None:
                combo.addItem(self.PRIORITY_TEXT[value], value)
            else:
                combo.addItem(icon, self.PRIORITY_TEXT[value], value)
        combo.setCurrentIndex(self.PRIORITY_ORDER.index(data['priority']))
        combo.setToolTip('高优先级整段提前执行、低优先级整段延后 —— 不改列表顺序')
        combo.currentIndexChanged.connect(
            lambda index, p=path, c=combo: self._on_priority_changed(
                p, c.itemData(index)))
        table.setCellWidget(row, self.COL_PRIORITY, combo)

        # 名称：来自插件文件里的「# ** name = '...'」（见 plugins.get_meta）。
        # 没写 name 就用文件名。
        # ★ 路径存在名称单元格的 UserRole 里，并把**完整路径放在 tooltip** ——
        #   列表里没有任何一列显示路径，取路径一律走 _row_path。
        # ★ 2026-11-06：手动登记的插件在名字后加一个「手动」后缀，并在 tooltip 里
        #   带上描述 —— 描述列搬走后，这是「扫一眼知道它是干啥的」的兜底。
        text = data['name']
        if not data['standard']:
            text += '（手动）'
        name = self._make_item(text)
        name.setData(self.PATH_ROLE, path)
        tips = [path]
        if data['desc']:
            tips.append(data['desc'])
        tips.append('双击可在代码编辑器中打开')
        if not data['standard']:
            tips.append('手动登记的：可以从列表移除')
        dependencies = data.get('dependencies', None)
        if dependencies:
            # ⚠️ 依赖声明**目前只显示、不参与排序或校验**（见 plugins.get_meta）。
            #    界面上给个标记就够 —— 不然用户完全不知道插件之间有这种声明。
            name.setIcon(self._status_icon('loaded') or QtGui.QIcon())
            tips.append(f'声明了依赖：{", ".join(dependencies)}')
        if not os.path.isfile(path):
            # ★ 「文件缺失」的行原来无处可去（状态只说了一句、按钮是灰的），
            #   这里顺手把出口指出来 —— 「移除」对它是可用的（见 _can_remove）
            tips.append('⚠️ 文件已不存在：右侧「从列表移除」可以清掉这条记录')
        name.setToolTip('\n\n'.join(tips))
        table.setItem(row, self.COL_NAME, name)

        self._set_state_cell(row, data['state'], data['normal'])
        # ★ 快照：右侧详情与底栏统计都从这份数据读（见 _row_meta 的说明）。
        self._row_meta[_norm_key(path)] = dict(data)

    def _remember_state(self, path, state, normal, disabled=None):
        """把**刚算出来的状态**写回 :attr:`_row_meta`（只改状态相关的几个键）.

        ⚠️ 勾选 / 临时加载之后要刷新底栏与右栏，但那两处读的是 :attr:`_row_meta` ——
        不在这里同步的话，界面会「表格已更新、底栏还是旧数字」。
        """
        meta = self._row_meta.get(_norm_key(path), None)
        if meta is None:
            return
        meta['state'] = state
        meta['normal'] = normal
        if disabled is not None:
            meta['disabled'] = disabled

    def _remember_from_plugins(self, path):
        """按 ``plugins`` 的当前事实重算这一条的运行状态，并写回快照.

        ⚠️ 与 :meth:`_remember_state` 的区别：那个是「调用方已经把状态算好了，只同步一下」，
        这个是「不知道算没算，按事实重算一遍」。只用于**临时加载之后**这一处
        —— 那时 ``is_loaded`` / ``get_load_error`` 刚变，而 ``collect_states`` 的
        ``state`` 文字只来自 ``gui_setup_logs``（它**不会**随临时加载更新），
        所以这里不能直接复用那一份。
        """
        meta = self._row_meta.get(_norm_key(path), None)
        if meta is None:
            return
        if not os.path.isfile(path):
            state, normal = '文件不存在', False
        elif plugins.is_loaded(path):
            state, normal = '已执行', True
        else:
            error = plugins.get_load_error(path)
            if error:
                state, normal = f'失败：{error}', False
            else:
                state, normal = meta.get('state', ''), meta.get('normal', True)
        self._remember_state(path, state, normal)

    def _set_state_cell(self, row, text, normal):
        """把第 ``row`` 行的「状态」格写成短文字 + 图标.

        ⚠️ **整列只用 item**（2026-11-06 改）：旧版异常状态用 ``setCellWidget`` 放的
        带图标 ``QLabel``，于是必须小心「一个格子要么放 item、要么放 widget，切换时
        要两个都清」。现在图标走 ``DecorationRole``，那段麻烦整体消失了。

        ⚠️ 这里**只写短名**（已加载 / 未加载 / 失败 / 缺失）。完整说明
        （失败原因、是禁用还是没重启）在右侧详情里，见 :meth:`_describe_state`。

        Args:
            row: 行号。
            text: 状态文字（来自 :meth:`_StateLog.text`）。
            normal: 是否「一切正常」（False 时用警告图标）。
        """
        table = self.table
        if row < 0 or row >= table.rowCount():
            return
        key = self._state_key(text, normal)
        display = _Icons.TEXTS[key]
        item = table.item(row, self.COL_STATE)
        if item is None:
            item = self._make_item(display)
            table.setItem(row, self.COL_STATE, item)
        elif item.text() != display:
            item.setText(display)
        item.setIcon(self._status_icon(key) or QtGui.QIcon())
        item.setToolTip(text)

    # ============================================================== 右侧详情
    def _set_info_mode(self, mode):
        """切换右侧详情的三种形态：``'empty'`` / ``'detail'`` / ``'multi'``."""
        self.info_empty.setVisible(mode == 'empty')
        self.info_detail.setVisible(mode == 'detail')
        self.info_multi.setVisible(mode == 'multi')

    def _on_selection_changed(self):
        """表格选中变化 → 刷新右侧详情（单选 / 多选 / 空）+ 刷新菜单栏的可见性.

        ⚠️⚠️ **必须刷 action，这不是可选项**（2026-11-06 用户反馈「并没有看到这个菜单」）：
        菜单项「设置 → 临时加载」的 ``is_visible`` 依赖「当前选中了哪个插件、它加载了
        没有」，而这个状态**只有用户点表格时才会变**。但 Qt **不会**在菜单弹出时自动
        重算可见性 —— 全仓没有 ``aboutToShow`` 钩子，``Action.update_view`` 只在
        ``add_action`` 那一次被调用过。于是该菜单项**永远停留在注册时的状态**
        （注册时没选中任何插件 ⇒ 一直隐藏），用户自然看不到它。

        ⚠️ 反过来说：**任何改变「选中的插件 / 它加载了没有」的地方，都要刷一次**
        （选中变化在这里，加载完成在 :meth:`_apply_load_result`，见那里的说明）。
        """
        if self._loading:
            return
        self._show_selection()
        _refresh_load_action()

    def _selected_paths(self):
        """当前选中的插件路径（按行号升序，已去重；**可能为空**）."""
        result = []
        for row in self._selected_rows():
            path = self._row_path(row)
            if path is not None:
                result.append(path)
        return result

    def _selected_rows(self):
        """当前选中的行号（升序、已去重；**只算显示中的行**）.

        ⚠️ **必须排除被筛掉的行**（2026-11-06 P3）：``setRowHidden`` 只是不画，
        Qt **不会**顺带取消那一行的选中状态。不加这一条的话，用户「全选 → 只看有问题
        → 点『移除可移除的』」会连带改掉一批他看不见的行 —— 那是最难排查的一类 bug。
        """
        return sorted({index.row() for index in self.table.selectedIndexes()
                       if not self.table.isRowHidden(index.row())})

    def _show_selection(self):
        """按当前选中情况刷新右侧详情（**只改文字，不重建控件**）."""
        paths = self._selected_paths()
        if len(paths) == 0:
            self._shown_path = None
            # ⚠️ 「没选中」有两种完全不同的原因，提示语不能一样：
            #    ① 筛选把所有行都筛掉了 —— 用户需要知道「去清掉筛选」，否则会以为
            #       插件全都被删了；
            #    ② 只是没点选 —— 原来是哪句提示就哪句。
            if self._filter_active() and len(self._visible_rows()) == 0:
                self.info_empty.setText(self.NO_MATCH_HINT)
            else:
                self.info_empty.setText(self.EMPTY_HINT)
            self._set_info_mode('empty')
            return
        if len(paths) > 1:
            self._shown_path = None
            self._show_multi(paths)
            return
        self._shown_path = paths[0]
        self._show_one(paths[0])

    def _show_one(self, path):
        """显示**单个**插件的详情.

        ⚠️ 这里**不去读文件、也不解析名单**：名字 / 描述 / 来源 / 依赖全部取自
        :attr:`_row_meta`（铺行时 :func:`collect_rows` 已经算好的那份快照）。
        选中一行就重读一遍盘是不必要的 —— 而且插件多的时候逐个滑选会明显卡。
        """
        self._set_info_mode('detail')
        meta = self._row_meta.get(_norm_key(path), {})
        name = meta.get('name', os.path.basename(path))
        self.info_title.setText(name)
        desc = meta.get('desc', '')
        self.info_desc.setText(desc if desc else '（这个插件没有写描述）')
        self.info_desc.setToolTip(desc)
        self.info_path.setText(path)
        self.info_path.setToolTip(path)
        if meta.get('standard', True):
            self.info_source.setText('自动发现（目录扫描或随包分发的内置插件）')
        else:
            self.info_source.setText('手动添加（可以从列表移除）')
        dependencies = meta.get('dependencies', None)
        if dependencies:
            self.info_source.setText(
                self.info_source.text() + f'\n声明依赖：{", ".join(dependencies)}')

        disabled = meta.get('disabled', False)
        state_text = meta.get('state', '')
        normal = meta.get('normal', True)
        key = self._state_key(state_text, normal)
        self.info_state.setText(self._describe_state(path, state_text, disabled))
        self.info_state.setToolTip(state_text)

        # 设置：与表格双向同步（blockSignals 防死循环）
        # 设置：与表格双向同步（``_loading`` 防回环 —— 见 _on_info_enabled_toggled）
        self._loading = True
        try:
            # ⚠️ ``animated=False``：这是**程序回写**（切换到另一个插件），不该播滑动
            #    动画 —— 否则用户在列表里逐行滑动选择时，右栏的开关会一直被动画拖着，
            #    看起来像「它自己在动」。动画只留给用户真的点它的那一下。
            self.info_enabled.setChecked(not disabled, animated=False)
            priority = meta.get('priority', 'normal')
            if priority in self.PRIORITY_ORDER:
                self.info_priority.setCurrentIndex(
                    self.PRIORITY_ORDER.index(priority))
        finally:
            self._loading = False
        self._sync_info_actions(path)
        self._sync_info_note(path, disabled, key)

    def _show_multi(self, paths):
        """显示**多选**时的摘要（批量勾选 / 优先级 / 移除）."""
        self._set_info_mode('multi')
        self._multi_paths = list(paths)
        loaded = 0
        missing = 0
        for path in paths:
            meta = self._row_meta.get(_norm_key(path), {})
            if not os.path.isfile(path):
                missing += 1
            elif meta.get('state', '').startswith('已执行') or plugins.is_loaded(path):
                loaded += 1
        text = f'已选中 {len(paths)} 个插件'
        extra = []
        if loaded:
            extra.append(f'{loaded} 个已加载')
        if missing:
            extra.append(f'{missing} 个文件缺失')
        if extra:
            text += ' · ' + ' · '.join(extra)
        self.info_multi_text.setText(text)
        self.btn_multi_remove.setEnabled(True)
        self.btn_multi_remove.setToolTip(
            f'把选中项里能移除的移出名单（不删文件）；'
            f'当前选中 {len(paths)} 个、其中 {len(self._removable_rows())} 个可以移除')

    def _sync_info_actions(self, path):
        """按「文件在不在 / 本次运行加载过没有」刷新临时加载按钮与其余动作.

        ⚠️ 三种状态都要**显式**处理，不能只让「加载」一种：文件已被删除的记录还在
        名单里（历史遗留），此时按钮必须置灰而不是点了报错；已经加载过的也必须
        置灰 —— 再执行一次会把菜单项挂第二遍。

        ⚠️ P2 的批量操作（「设为默认加载」等）**不靠置灰闸门**，它们始终可点 ——
        没有选中时点一下，只在状态栏说一句（见 :meth:`_set_selected_enabled`）。
        「置灰等于这里不能改」那条教训见 ``widgets/AGENTS.md``。
        """
        exists = os.path.isfile(path)
        self.btn_open.setEnabled(exists)
        self.btn_remove.setEnabled(True)   # 不可移除时点下去给原因，见 _on_remove_clicked
        if self._loading_plugin:
            self.btn_load.setText('加载中…')
            self.btn_load.setEnabled(False)
            return
        if not exists:
            self.btn_load.setText('无法加载')
            self.btn_load.setEnabled(False)
            self.btn_load.setToolTip('文件不存在，无法加载')
            return
        if plugins.is_loaded(path):
            self.btn_load.setText('已加载')
            self.btn_load.setEnabled(False)
            self.btn_load.setToolTip(
                '本次运行已经加载过（重复执行会重复挂菜单），重启后按「默认加载」勾选决定')
            return
        error = plugins.get_load_error(path)
        self.btn_load.setText('临时加载')
        self.btn_load.setEnabled(True)
        tip = ('立即执行这个插件（临时加载）：当场出现它加的菜单。\n'
               '不改「默认加载」设置 —— 重启后要不要执行仍只看勾选。\n'
               '每个插件在本次运行里只会加载一次。')
        if error:
            tip += f'\n\n上次加载失败：{error}'
        self.btn_load.setToolTip(tip)

    def _sync_info_note(self, path, disabled, key):
        """右侧那一行**上下文提示**：只在「用户容易误解」的场合出现.

        这是本页面里最容易误解、又最值得说明的两条（2026-11-06 加）：

        1. **禁用的插件照样能临时加载** —— 现在 tooltip 里有一大段，但几乎没人读；
        2. **勾了却还没生效** —— 用户会以为勾选坏了，其实要重启。

        ⚠️ 只在对应场合显示：常显的提示等于没有提示。
        """
        notes = []
        if disabled and not plugins.is_loaded(path) and os.path.isfile(path):
            notes.append('本插件当前是「禁用」（下次启动不会自动加载），'
                         '但这不影响「临时加载」—— 它不会改变任何设置。')
        if (not disabled) and os.path.isfile(path) and not plugins.is_loaded(path):
            notes.append('已勾选「默认加载」但本次运行还没执行：重启后才会生效。')
        error = plugins.get_load_error(path) if os.path.isfile(path) else None
        if error:
            notes.append(f'上次加载失败：{error}')
        if key == 'missing':
            notes.append('文件已经不在了：可以用「从列表移除」清掉这条记录。')
        self.info_note.setText('\n'.join(notes))
        self.info_note.setVisible(len(notes) > 0)

    def _on_info_enabled_toggled(self, checked):
        """右侧「启动时自动加载」被点：写设置并同步表格那一行（不重建表）.

        ⚠️ 信号源是 :class:`_Switch`（2026-11-06 起，原来是 ``QCheckBox``），
        两者都发 ``toggled(bool)``，所以这里的接线与回环防护（``_loading``）
        **一个字没改** —— ``_Switch.setChecked`` 同样会发信号，靠 ``_loading`` 挡住。
        """
        if self._loading or self._shown_path is None:
            return
        self._on_enabled_changed(self._shown_path, checked)

    def _on_info_priority_changed(self, index):
        """右侧「优先级」被改：写设置并同步表格那一行."""
        if self._loading or self._shown_path is None:
            return
        value = self.info_priority.itemData(index)
        if value is None:
            return
        self._on_priority_changed(self._shown_path, value)

    def _on_open_clicked(self):
        """右侧「打开源码」：在代码编辑器中打开选中插件的文件."""
        if self._shown_path is not None:
            self.open_file(self._shown_path)

    def _on_remove_clicked(self):
        """右侧「从列表移除」：移除选中的那一个（不可移除时告诉他们原因）."""
        if self._shown_path is None:
            return
        self._remove_paths([self._shown_path])

    def _on_multi_remove_clicked(self):
        """多选摘要里的「移除可移除的」."""
        if self._multi_paths:
            self._remove_paths(self._multi_paths)

    def _set_selected_enabled(self, enabled):
        """多选摘要里的「设为默认加载 / 设为不加载」（批量写设置）.

        ⚠️ **不靠置灰闸门**：没有选中时按钮照样可点，只是在状态栏说明「先在列表里
        选几个插件」。理由见 ``widgets/AGENTS.md`` 的「置灰等于这里不能改」——
        一个灰掉的按钮在用户眼里就是「坏了」，而不是「你还差一步」。

        ⚠️ 批量改的是**持久设置**（与勾选框同一个写入点 ``plugins.set_disabled``），
        改完同样**只重算状态、不重建表** —— 与 :meth:`_on_enabled_changed` 同一条
        纪律（否则行序会跳，见那里的注释）。
        """
        paths = self._multi_paths
        if not paths:
            gui.status('先在插件列表里选中几个插件，再点这里批量设置')
            return
        changed = 0
        for path in paths:
            if plugins.is_disabled(path) != (not enabled):
                continue
            plugins.set_disabled(path, not enabled)
            row = self._row_of(path)
            if row >= 0:
                holder = self.table.cellWidget(row, self.COL_ENABLED)
                check = holder.findChild(QtWidgets.QCheckBox) if holder else None
                if check is not None:
                    check.blockSignals(True)
                    try:
                        check.setChecked(enabled)
                    finally:
                        check.blockSignals(False)
            changed += 1
        if changed == 0:
            gui.status('选中的插件已经是这个设置了，什么都没改')
            return
        gui.status(f'已把 {changed} 个插件设为「默认加载」（重启后生效）'
                   if enabled else
                   f'已把 {changed} 个插件设为「不加载」（重启后生效）')
        self._refresh_states()
        self._show_selection()

    # ============================================================== 筛选（P3）
    def _filter_active(self):
        """当前有没有启用任何筛选（没有时一切走原来的快路径）."""
        return (self.filter_only_pending.isChecked()
                or self.filter_only_issue.isChecked()
                or len(self.filter_edit.text().strip()) > 0)

    def _on_filter_changed(self, *_):
        """筛选条件变了：重新算「哪些行该显示」（**只 ``setRowHidden``，不重建表**）."""
        self._apply_filter()
        # ⚠️ 刚被筛掉的那些行可能**仍处于选中状态**（Qt 不会自动取消）—— 右侧详情
        #    必须跟着重画，否则它会继续显示一个用户根本看不见的插件，
        #    而且那个「临时加载 / 移除」按钮点下去真的作用在它身上。
        self._show_selection()
        self._update_summary()

    def _row_matches(self, row, keyword):
        """这一行是否符合当前的筛选条件.

        Args:
            row: 行号。
            keyword: 已经 ``strip`` + ``lower`` 过的搜索词（空串 = 不按文字筛）。

        Returns:
            bool: 符合（应该显示）返回 True。
        """
        path = self._row_path(row)
        meta = self._row_meta.get(_norm_key(path), {}) if path else {}
        state = meta.get('state', '')
        key = self._state_key(state, meta.get('normal', True))
        if self.filter_only_pending.isChecked() and key == 'loaded':
            return False
        if self.filter_only_issue.isChecked() and key not in ('failed', 'missing'):
            return False
        if keyword:
            # ⚠️ 搜**名称 + 描述 + 路径**三处：名称是主键，描述是「它干什么」，
            #    路径让用户能按目录 / 文件名定位（例如搜 `plugins` 或 `easter`）。
            #    全部 lower() 后比较，中文不受影响、英文不区分大小写。
            haystack = ' '.join((
                str(meta.get('name', '')),
                str(meta.get('desc', '')),
                str(path or ''),
            )).lower()
            if keyword not in haystack:
                return False
        return True

    def _apply_filter(self):
        """按 ::meth:`_row_matches` 隐藏 / 显示每一行（**不删行、不动名单**）.

        ⚠️ **为什么是「隐藏行」而不是「只铺匹配的行」**：
        ① ``_row_path`` / 选中 / 增删改全都基于行号，行号一变整套逻辑都要跟着改；
        ② :meth:`_apply_changes` 的「能就地改就不重建」是踩过坑定下的纪律（见那里的
           注释），为筛选而重建表等于把那条纪律推翻；
        ③ ``setRowHidden`` 不影响任何数据，取消筛选时一行代码就恢复原样。

        Returns:
            int: **被隐藏**的行数（0 = 全部都在显示）。
        """
        keyword = self.filter_edit.text().strip().lower()
        hidden = 0
        for row in range(self.table.rowCount()):
            visible = self._row_matches(row, keyword)
            self.table.setRowHidden(row, not visible)
            if not visible:
                hidden += 1
        return hidden

    def _visible_rows(self):
        """当前**显示中**的行号（筛选后可能比 ``rowCount()`` 少）."""
        return [row for row in range(self.table.rowCount())
                if not self.table.isRowHidden(row)]

    # ============================================================== 统计
    def _update_summary(self):
        """重算底栏统计（**从表格既有数据数**，不重新读盘）.

        ⚠️ 用 :attr:`_row_meta` 而不是再扫一遍 ``plugins.*`` —— 它由 :meth:`_make_row`
        在铺表时填好，底栏只是把同一份数据数一遍（19 行 < 0.1 ms）。

        ⚠️ **统计永远是「全部插件」的数字，不随筛选变**（2026-11-06 P3）：底栏回答的是
        「整体健康吗」，用户勾了「只看未加载」之后「共 24」不该突然变成「共 3」。
        筛选的结果只在**末尾**补一句「显示了 N 行」。
        """
        counts = {'loaded': 0, 'idle': 0, 'failed': 0, 'missing': 0}
        for meta in self._row_meta.values():
            counts[self._state_key(meta.get('state', ''),
                                   meta.get('normal', True))] += 1
        total = self.table.rowCount()
        text = (f'✓ 已加载 {counts["loaded"]}　○ 未加载 {counts["idle"]}　'
                f'⚠ 失败 {counts["failed"]}　✕ 缺失 {counts["missing"]}　共 {total}')
        if self._filter_active():
            shown = len(self._visible_rows())
            if shown == 0:
                text += '　｜　筛选后没有匹配的插件'
            else:
                text += f'　｜　筛选后显示 {shown} 个'
        self.status_summary.setText(text)

    # ============================================================== 状态词汇
    def _state_key(self, text, normal=True):
        """把 :meth:`_StateLog.text` 的长文字归到四个**公共状态键**之一.

        ``loaded`` / ``idle`` / ``failed`` / ``missing`` —— 表格短名、图标、底栏统计、
        右侧详情的配色都按这一个键走（见 :class:`_Icons`）。
        """
        if text == '文件不存在':
            return 'missing'
        if not normal or '失败' in text:
            return 'failed'
        if text == '已执行':
            return 'loaded'
        return 'idle'

    def _describe_state(self, path, text, disabled):
        """给右侧详情用的**长句**状态说明（把「为什么这样」说清楚）."""
        if text == '文件不存在':
            return '文件不存在（插件文件已被删除或移动）'
        if plugins.is_loaded(path):
            return '已加载（本次运行执行过）'
        if disabled:
            return '未加载 —— 该插件被禁用，启动时跳过'
        if '失败' in text:
            return text
        if text.startswith('已执行'):
            return '已加载（启动时执行过）'
        return '未加载 —— 勾选了「默认加载」，重启后才会执行'

    def _status_icon(self, key):
        """按状态键取系统标准图标（``None`` = 该状态不画图标）.

        ⚠️ **不缓存**：``QPixmap`` 依赖 DPI 与主题，缓存反而容易过期（见 :class:`_Icons`）。
        """
        name = _Icons.PIXMAPS.get(key)
        if name is None:
            return None
        pixmap = getattr(QtWidgets.QStyle.StandardPixmap, name, None)
        if pixmap is None:   # 极老的 Qt 没有这个枚举值
            return None
        icon = QtWidgets.QApplication.style().standardIcon(pixmap)
        return icon if not icon.isNull() else None

    # ============================================================== 小工具
    @staticmethod
    def _is_dark(widget):
        """当前是否暗色主题（决定优先级色块取深色还是浅色那一套）.

        ⚠️ **不调 ``gui.in_dark_mode()``**：那要经过 GuiApi 的通道往返，而本方法在
        建表的循环里被逐行调用。直接读控件自己的调色板就够了（与
        ``output_widget._dark()`` 同一做法）。
        """
        base = widget.palette().color(QtGui.QPalette.ColorRole.Base)
        return base.lightness() < 128

    @staticmethod
    def _priority_icon(value, dark=False):
        """优先级色块（``QIcon``）；``normal`` 返回 ``None``（不画）.

        ⚠️ **用 ``QIcon`` 画，不给文字 ``setStyleSheet('color: ...')``**：写死的
        文字颜色会盖掉用户可编辑的 ``zml_window_style.qss``，而且在暗色主题下可能
        看不清；图标不受样式表与主题影响（``style_sheet_menu.py`` 的 ``_ColorButton``
        是同一做法）。

        Args:
            value: 优先级（``'high'`` / ``'normal'`` / ``'low'``）。
            dark: 是否暗色主题（决定取深色还是浅色那一套）。

        Returns:
            QtGui.QIcon | None: 色块图标；``normal``（或未知值）返回 ``None``。
        """
        colors = PluginListEdit.PRIORITY_COLOR.get(value)
        if colors is None:
            return None
        size = PluginListEdit.PRIORITY_DOT
        pixmap = QtGui.QPixmap(size, size)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pixmap)
        try:
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            painter.setBrush(QtGui.QColor(colors[1] if dark else colors[0]))
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.drawEllipse(0, 0, size - 1, size - 1)
        finally:
            painter.end()
        return QtGui.QIcon(pixmap)

    @staticmethod
    def _center(widget):
        """把控件放进一个居中的容器（表格单元格不会自动居中）."""
        holder = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(widget)
        return holder

    @staticmethod
    def _make_item(text):
        """只读单元格（⚠️ 必须去掉 ``ItemIsEditable``，否则双击会弹编辑器）."""
        item = QtWidgets.QTableWidgetItem(text)
        item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
        return item

    def _row_path(self, row):
        """取某一行对应的插件路径（存在名称单元格的 ``PATH_ROLE`` 里）.

        ⚠️ **不能读 ``item.text()``**：名称列的正文是插件自己起的名字（可能还带
        「（手动）」后缀），不是路径；「文件」列早已移除，路径现在显示在右侧详情里。
        双击、选中、移除、右键菜单**一律**走这里，别在别处重新猜路径。

        Args:
            row: 行号。

        Returns:
            str | None: 插件文件路径；该行没有名称单元格时返回 None。
        """
        item = self.table.item(row, self.COL_NAME)
        if item is None:
            return None
        value = item.data(self.PATH_ROLE)
        return str(value) if value else None

    def _row_of(self, path):
        """按路径找行号（找不到返回 -1）.

        ⚠️ 只认**名称单元格 ``PATH_ROLE`` 里的路径**（见 :meth:`_row_path`），
        不按文本猜。
        """
        for row in range(self.table.rowCount()):
            if self._row_path(row) == path:
                return row
        return -1

    # ============================================================== 写
    def _on_enabled_changed(self, path, checked):
        """勾选 / 取消勾选「默认加载」—— 只改这一条的标记与状态格，**不重建整张表**.

        ⚠️⚠️ **这里刻意不调 ``update_items()``**（2026-10-19 改）：

        1. **没有任何列需要重算**。四列里只有「状态」列会随勾选状态变
           （「已加载」↔「未加载」），其余三列（默认加载 / 优先级 / 名称）与勾选无关
           —— 原地改那一格即可；
        2. **整表刷新会让行序跳变**。``update_items()`` 走 :func:`collect_rows`，它按
           ``plugins.get_files()`` 的顺序排；而 ``set_disabled`` 对**尚未登记**的
           内置插件会调 ``_ensure_in_list`` **把它补登进名单** —— 于是这个插件从
           「名单外的内置插件」区（``get_files`` 的末尾）挪进名单的正常位置，
           **整张表重排**。现象是：用户点了一个勾选框，转眼间鼠标底下已经是别的
           插件了；
        3. 重建还要经历重铺，视觉上等于整个界面闪一下。

        ⚠️ 2026-11-06：右栏的**滑动开关**也走这里（见 :meth:`_on_info_enabled_toggled`），
        同时把右栏的状态说明与提示一并刷新 —— 仍然不重建表。
        """
        if self._loading:
            return
        plugins.set_disabled(path, not checked)
        row = self._row_of(path)
        if row < 0:
            return
        # ⚠️ **先把表格那一行的勾选框同步过来**（2026-11-06）：从右侧详情勾选时，
        #    表格里的勾选框还停在旧状态 —— 不同步的话左右两边会互相矛盾，用户以为
        #    自己点漏了。走 `blockSignals`，免得又反过来触发一次本方法。
        holder = self.table.cellWidget(row, self.COL_ENABLED)
        check = holder.findChild(QtWidgets.QCheckBox) if holder else None
        if check is not None and check.isChecked() != checked:
            check.blockSignals(True)
            try:
                check.setChecked(checked)
            finally:
                check.blockSignals(False)
        log = _StateLog.get()
        state = _StateLog.text(path, log)
        normal = _StateLog.is_normal(path, log)
        self._set_state_cell(row, state, normal)
        self._remember_state(path, state, normal, disabled=not checked)
        self._update_summary()
        if path == self._shown_path:
            self._show_selection()

    def _on_priority_changed(self, path, value):
        """改优先级 —— 不移动这一行（只把状态重算一遍，不重扫）."""
        if self._loading or value not in self.PRIORITY_ORDER:
            return
        plugins.set_priority(path, value)
        self._refresh_states()

    def _on_double_clicked(self, index):
        """双击任意一行：用代码编辑器打开该插件（路径取自 :meth:`_row_path`）."""
        path = self._row_path(index.row())
        if path is not None:
            self.open_file(path)

    def open_file(self, file_path):
        """在代码编辑器里打开插件脚本."""
        if os.path.isfile(file_path):
            try:
                gui.open_code(file_path)
            except Exception as err:
                print(f'打开文件失败: {err}')
        else:
            print(f'文件不存在: {file_path}')

    # ---------------------------------------------------------- 公开接口（给菜单用）
    #: 这两个方法的**名字是给 menubar / toolbar 用的契约**（2026-11-06）——
    #: ``MainWindow.__init_actions`` 里那条「临时加载」菜单项正是靠
    #: ``hasattr(widget, ...)`` + ``widget.load_selected_plugin()`` 这类**按名字**的
    #: duck typing 工作的（与「文件 → 导入 / 保存 / 导出」完全同一套写法，见
    #: ``main.py`` 的 ``import_data`` / ``save_file``）。
    #: ⚠️ **改名 / 删掉会让那条菜单项静默消失**（它只在当前页有这个能力时才可见）。
    def selected_plugin(self):
        """当前选中的插件路径（没有选中、或选了多个时返回 ``None``）.

        Returns:
            str | None: 插件文件路径；未选中 / 多选时 ``None``。
        """
        return self._shown_path

    def is_selected_plugin_loaded(self):
        """当前选中的插件**是否已经在本次运行里加载过**（菜单用它决定可见性）.

        ⚠️ 「已加载」看的是 ``plugins.is_loaded``（**运行时事实**），不是
        「默认加载」那个勾选 —— 后者决定的是**下次启动**跑不跑，与本次无关。

        ⚠️ 没选中任何插件时返回 **True**（= 「当作已加载」）：
        这样菜单项会**隐藏**而不是显示一个点了没用的按钮。理由同
        ``widgets/AGENTS.md`` 的「置灰等于这里不能改」—— 一个没有对象的操作
        不该出现在工具栏上。

        Returns:
            bool: 选中的插件已经加载过（或没有选中）时返回 True。
        """
        path = self._shown_path
        if not path:
            return True
        if not os.path.isfile(path):
            return True   # 文件都没了，无从加载 —— 同样不该露出这个按钮
        return bool(plugins.is_loaded(path))

    def load_selected_plugin(self):
        """**临时加载当前选中的插件**（菜单 / 工具栏按钮调这个）.

        与右栏那个「临时加载」按钮**走同一条实现**（见 :meth:`_on_load_clicked`），
        区别只在于：那个按钮绑的是「点下去那一刻右栏显示的插件」，而这里
        **每次都重新读一次选中项**，所以用户先选别的行再点菜单也是对的。

        Returns:
            bool: 真的发起了加载返回 True；没选中 / 正在加载 / 控制台忙时返回 False。
        """
        return self._on_load_clicked()

    def _on_load_clicked(self):
        """右侧「临时加载」按钮 + 菜单「临时加载」的**共同实现**.

        ⚠️ 为什么用 ``gui.start`` 而不是自己起 ``QThread``：插件体里那句
        ``gui.add_action(...)`` 本来就设计成「任意线程发起、由 gui 缓冲区派发到 GUI
        线程」；而控制台线程（``ConsoleThread``）是界面**自己**的执行通道 —— 启动时的
        ``plugins.load_all()`` 就跑在同一个线程里（``main.py`` 的 ``__console_kernel``）。
        用它有三个好处：不用自己管线程生命周期；与按钮共用同一套「忙闲」判断（控制台
        同一时刻只跑一个任务）；执行过程会照常出现在输出面板里。

        ⚠️ 界面更新（按钮状态、状态栏）放在 ``post_task`` 里：``Console.__kernel_exited``
        是 GUI 线程上的槽，它在那里调用 ``post_task``，所以可以安全地碰控件。

        ⚠️ 路径在**点击那一刻**从右栏取一次并**当场固定成默认参数**：执行期间用户
        可能切到别的插件，而回写必须针对「刚才点的那个」。

        ⚠️⚠️ **加载完必须刷新 action**（2026-11-06）：菜单「临时加载」的可见性
        挂在 :meth:`is_selected_plugin_loaded` 上，不刷的话它会**一直亮着**，
        用户点了第二次才发现没反应（``plugins`` 本来也只允许加载一次）。

        Returns:
            bool: 真的发起了加载返回 True（见 :meth:`load_selected_plugin`）。
        """
        path = self._shown_path
        if self._loading_plugin or path is None:
            return False
        if not gui.exists():
            # 无界面（headless）：没有控制台线程，当场执行
            # ⚠️ 这里**也要**把「已加载」的回写做完 —— 与 gui 那条路（post_task）走
            #    同一个 _apply_load_result，否则无头模式下状态列会停在旧的「未加载」。
            plugins.load_now(path)
            self._apply_load_result(path)
            return True
        if gui.is_running():
            gui.status('控制台正在执行其它任务，等它结束再加载')
            return False

        self._loading_plugin = True
        self._sync_info_actions(path)

        def task(p=path):
            plugins.load_now(p)

        def done(p=path):
            self._loading_plugin = False
            if _is_deleted(self):
                return
            # ⚠️ ``_apply_load_result`` 内部已经刷过一次 action 了（菜单项随之隐藏），
            #    这里**不要**再刷 —— 那是同一次状态变化，刷两遍纯属浪费全量遍历。
            self._apply_load_result(p)
            name = os.path.basename(p)
            if plugins.is_loaded(p):
                note = '（临时加载，不改变「默认加载」设置；重启后仍按勾选决定）'
                if plugins.is_disabled(p):
                    note = '（临时加载；本插件仍是「禁用」，重启后不会自动加载）'
                gui.status(f'已临时加载：{name}{note}')
            elif plugins.get_load_error(p) is not None:
                gui.status(f'加载失败：{name}（原因见消息区）')

        gui.start(task, post_task=done, add_history=False)
        return True

    def _apply_load_result(self, path):
        """临时加载结束后的界面回写（**GUI 线程**；headless 与 post_task 共用）.

        ⚠️ **顺序不能反**：先让 ``collect_states`` 把「默认加载 / 优先级 / 文件还在不在」
        这些事实同步过来，**再**按 ``plugins.is_loaded`` 把「已加载」补上。反过来写的话，
        ``collect_states`` 读的是 ``gui_setup_logs``（它**不会**随临时加载更新），会把
        刚补的那个「已执行」又覆盖回「未加载」（实测：临时加载成功的插件，状态列仍
        写着「未加载」）。

        ⚠️ 三步都要做，缺一个界面就自相矛盾：表格那一行（:meth:`_set_state_cell`）、
        快照（:meth:`_remember_from_plugins`）、底栏与右栏（:meth:`_update_summary` /
        :meth:`_show_selection`）。
        """
        if _is_deleted(self):
            return
        self._refresh_states()
        self._remember_from_plugins(path)
        row = self._row_of(path)
        meta = self._row_meta.get(_norm_key(path), {})
        if row >= 0 and meta:
            self._set_state_cell(row, meta.get('state', ''),
                                 meta.get('normal', True))
        self._update_summary()
        # ⚠️ 单选 / 多选 / 空：不管当前是哪种，直接按现在的选中集重画一次（幂等）
        self._show_selection()
        # ★ 加载完「是否已加载」变了 ⇒ 菜单「设置 → 临时加载」要跟着隐藏
        _refresh_load_action()

    # ============================================================== 添加 / 移除
    def add_file(self):
        """手动登记一个新的插件脚本（追加到名单末尾），并选中它."""
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, '选择插件脚本', '', 'Python文件 (*.py);;所有文件 (*)')
        if not file_path or not os.path.isfile(file_path):
            return
        if not plugins.add_file(file_path):
            gui.status('这个插件已经在列表里了')
            return
        # ⚠️ **先登记、再重扫**：``_rescan_and_apply`` 是异步的，返回时表格里还没有
        #    这一行。若紧跟 ``_select_path(file_path)``，选中会静默失效（2026-10-19
        #    实测选中 0 行）。⚠️ 插件集合变了，必须**强制重扫**。
        self.select_after_refresh(file_path)
        self._rescan_and_apply()

    def select_after_refresh(self, path):
        """登记「**扫描完成之后**选中这个路径所在的行」.

        为什么需要它：``update_items()`` 立刻返回，表格此刻还是占位行 —— 所有「刷新完
        顺便选一下」的写法都必须走这里，在 :meth:`_apply` 铺完行之后才兑现。

        Args:
            path: 要选中的插件文件路径（找不到对应行时什么也不做）。
        """
        self._pending_select = path

    def _select_path(self, path):
        """选中某个路径所在的行（添加后让用户看见它加到了哪）.

        ⚠️ 只能对**已经铺好行**的表格调用。紧跟在 ``update_items()`` 后面调用是无效的，
        那种场景请用 :meth:`select_after_refresh`。
        """
        key = _norm_key(path)
        for row in range(self.table.rowCount()):
            found = self._row_path(row)
            if found is not None and _norm_key(found) == key:
                self.table.selectRow(row)
                item = self.table.item(row, self.COL_NAME)
                if item is not None:
                    self.table.scrollToItem(item)
                return

    def _removable_rows(self):
        """选中的行里**现在真的能移除**的那些（右键菜单 / 多选按钮据此决定可用性）.

        ⚠️ 判据只在 :func:`_can_remove` 一处（「自动发现且文件还在」才拒绝）——
        这里不重复一遍判断，免得界面与写入侧慢慢走偏。

        Returns:
            list[int]: 可移除的行号（升序、已去重）；一个都没有时是空列表。
        """
        result = []
        for row in self._selected_rows():
            path = self._row_path(row)
            if path is not None and _can_remove(path):
                result.append(row)
        return result

    def remove_selected(self):
        """移除选中的插件记录（**只改名单，不删磁盘文件**）.

        ⚠️ **不是**「自动发现的就一律不许移除」：自动发现的记录只有在**文件还在**
        时才拒绝（移了下次扫描又会发现它）；**文件已经不存在**的记录照样可以移除
        —— 那是扫描留下的残留，不移除就永远占着一行。判据见 :func:`_can_remove`。
        """
        self._remove_paths(self._selected_paths())

    def _remove_paths(self, paths):
        """按给定的路径列表移除（**界面上的三个入口共用这一条路**）.

        入口：右键菜单「移除」、右侧详情「从列表移除」、多选摘要「移除可移除的」。

        ⚠️ 被拒绝的那些要挑出来明确告诉用户该改用什么办法，而不是「点了没反应」。
        """
        if len(paths) == 0:
            return
        removed = 0
        refused = []
        for path in paths:
            if not _can_remove(path):
                refused.append(os.path.basename(path))
            elif plugins.remove_file(path):
                removed += 1
        # ⚠️ 插件集合变了（少了几行）⇒ 强制重扫，不能只重算状态
        self._rescan_and_apply()
        if len(refused) > 0:
            gui.information(
                '不能移除自动发现的插件',
                '下面这些插件是目录扫描发现的、而且**文件还在**，'
                '移除了下次启动也会自己回来：\n\n'
                + '\n'.join('  · ' + name for name in refused)
                + '\n\n不想让它们执行，请**取消勾选「默认加载」**。')
        elif removed > 0:
            gui.status(f'已移除 {removed} 个插件（磁盘文件未删除）')

    def reset_files(self):
        """恢复默认：清掉用户的**所有手动选择**，回到各插件自己的默认.

        具体清掉两样：

        - **启用状态**：清成「用户没表过态」，于是每个插件回到它自己声明的
          `# ** enabled = ...`（内置插件 2026-12-03 起都声明「默认加载」）。
          ⚠️ 这里**不能**写成「全部设为启用」—— 那会把用户自己加的、声明默认关闭的插件也强行打开；
        - **优先级**：全部回到 `normal`。

        ⚠️ 先**问一声**再动手：它会把用户手动调过的设置一起清掉。确认文字要说清
        **影响范围**与**生效时机**（2026-11-06 改），否则用户点完不知道发生了什么。
        """
        if not gui.question(
                '这会清除你对插件做的所有手动设置：\n'
                '· 每个插件回到它自己在文件里声明的默认状态（彩蛋类插件会重新变为不加载）\n'
                '· 所有优先级恢复为「正常」\n'
                '· 重新扫描一次插件目录\n\n'
                '改动在**下次启动**生效，本次已经加载的插件不会被卸载。\n'
                '确定继续吗？'):
            return
        plugins.clear_choice()  # 清掉「用户的选择」，回到插件自报的默认值
        for path in plugins.get_files():
            plugins.set_priority(path, 'normal')
        plugins.rescan()
        # ⚠️ 这里刻意**强制重扫**：它的语义就是「连名单一起重来」，也是用户能主动
        #    触发 `plugins.rescan()`（重新扫目录、发现新插件）的唯一入口之一
        #    （另一个是顶部「重新扫描」）。
        self._rescan_and_apply()

    def _on_rescan_clicked(self):
        """顶部「重新扫描」：调 ``plugins.rescan()``（发现新插件）并重扫列表.

        ⚠️ 这个按钮与「恢复默认」是**两件事**：它**不清**用户的任何设置，只是
        「再看一遍磁盘与名单」。以前用户想重扫目录只能靠「恢复默认」（会连带清掉
        设置），这是一个真实的坑（2026-11-06 加了这个按钮）。
        """
        try:
            plugins.rescan()
        except Exception as err:
            print(f'Error (when rescanning plugins): {err}')
        self._rescan_and_apply()

    def cleanup_before_tab_close(self):
        """关闭本标签页时调用（``TabWidget.close_tab``）：**不等**在跑的扫描.

        ⚠️ **刻意不 ``wait()``**：扫描要读一堆插件文件（见 :class:`_ScanWorker`），
        在这里同步等会把「关标签」变成冻结界面。线程本来就没有 parent（见
        :data:`_RUNNING_SCANNERS`），因此**不会**随控件一起被销毁 —— 关标签只是
        让结果失去接收者，线程照旧跑完，然后被 :func:`_forget_scanner` 摘掉。
        迟到的结果由 :func:`_is_deleted` 拦掉。

        ⚠️ 顺带把 :attr:`_scan_seq` 推进一格：万一某个线程恰好在 ``deleteLater()``
        之后、``_is_deleted`` 生效之前回来，序号已经对不上，结果同样被丢弃。
        """
        self._scan_seq += 1
        self._scanners = []

    # ============================================================== 右键菜单
    def contextMenuEvent(self, event):
        """表格的右键菜单（与顶部工具条、右侧动作是同一批动作）.

        ⚠️ 表格是**子控件**，它自己的右键事件不会冒泡到本控件 —— 所以本方法既要在
        这里兜底，也要挂到 ``self.table.contextMenuEvent`` 上（见 :meth:`_build_table`）。
        """
        self._popup_context_menu(event.globalPos())

    def _popup_context_menu(self, pos):
        """弹出右键菜单（添加 / 移除 / 恢复默认）. 选项可用性按当前选中算."""
        menu = QtWidgets.QMenu(self)
        menu.addAction(create_action(self, '添加…', slot=self.add_file))

        action = create_action(self, '移除', slot=self.remove_selected)
        # 判据只在 _can_remove 一处：自动发现且**文件还在**的才移不掉（移了下次扫描
        # 会重新发现它）；文件已不存在的残留照样能移。
        rows = self._selected_rows()
        if len(rows) > 0 and len(self._removable_rows()) == 0:
            action.setEnabled(False)
            action.setToolTip(
                '自动发现的插件只要文件还在就不能移除（下次扫描会重新发现它）：\n'
                '不想让它执行，请取消勾选「默认加载」')
        menu.addAction(action)

        path = self._shown_path
        if path is not None:
            menu.addAction(create_action(
                self, '打开源码', slot=lambda p=path: self.open_file(p)))
            menu.addAction(create_action(
                self, '复制路径',
                slot=lambda p=path: self._copy_text(p, '已复制插件路径')))
        menu.addSeparator()
        menu.addAction(create_action(self, '恢复默认', slot=self.reset_files))
        if menu.actions():
            menu.exec(pos)

    @staticmethod
    def _copy_text(text, message):
        """复制一段文字到剪贴板（复制不了时退回 print，至少还能看到）."""
        clipboard = QtWidgets.QApplication.clipboard()
        if clipboard is None:
            print(text)
            return
        clipboard.setText(text)
        gui.status(message, 3000)


# ============================================================
# 入口：菜单「设置 → 插件」与命令 gui.edit_setup_files
# ============================================================

def edit_setup_files():
    """打开（或切到）「插件」标签页；同时也是 GUI 命令 ``gui.edit_setup_files()``.

    ⚠️ 由 ``MainWindow.edit_setup_files`` **原样搬来**（2026-10-31）：那段代码靠「主窗口的
    公开方法被自动注册成 ``gui.xxx``」提供命令；方法搬走后那条链断了，所以本文件的
    :func:`setup_ui` 用 ``gui.add_func('edit_setup_files', edit_setup_files)`` **显式补上**。

    ⚠️ **名字不能改**（见模块文档的「命名遗留」表）：``gui.edit_setup_files()`` 是
    ``zmlx://gui/edit_setup_files`` 文档链接与标签页存档串里写的原文。
    """
    def oper(w):
        w.gui_restore = """gui.edit_setup_files()"""
        # 每次打开都拉一次最新数据（插件可能刚被执行过）。
        # ⚠️ 方法叫 ``update_items`` 而不是 ``refresh`` —— 后者会被
        #    ``MainWindow.refresh()`` 在**每次切到这个标签页**时调用，
        #    白白重算一遍（见该方法的说明）。
        w.update_items()

    gui.get_widget(
        PluginListEdit,
        caption="插件",
        on_top=True,
        icon="plugin",
        oper=oper,
    )


@execute_once(file=__file__)
def setup_ui():
    """注册命令 ``gui.edit_setup_files`` + 菜单项「设置 → 插件」（并挂一个工具栏按钮）.

    ⚠️ **``menu="设置"`` 必须与 ``main.py`` 里那一处逐字相同**，否则 ``get_menu`` 会另建
    一个同名顶层菜单，界面上出现两个「设置」。

    ⚠️ **``name='setup_files'`` 保持原样**：它是 ribbon 配置与已保存界面布局的定位依据。
    显示文字是「插件」、图标是 ``plugin`` —— 这两个改了不影响定位，但也别乱动。

    ⚠️ **``on_toolbar=True`` 不能丢**（2026-11-06 用户要求「插件菜单放到工具栏上」）：
    工具栏按 ``menu`` 的**第一级**命名，所以这一项落进「设置」那条工具栏
    （``get_toolbar('设置')`` 懒创建）。它与菜单项是**同一个 action** ——
    ``is_enabled`` / ``is_visible`` / 文字 / 图标天然同步，不会出现「菜单灰了按钮还亮」。
    去掉这个参数，工具栏上那个按钮就消失（菜单项照旧在）。
    """
    gui.add_func('edit_setup_files', edit_setup_files)

    gui.add_action(
        menu="设置",
        name="setup_files",
        icon="plugin",
        text="插件",
        tooltip="插件管理：启动加载 / 临时加载 / 优先级（设置 → 插件）",
        slot=edit_setup_files,
        on_toolbar=True,
        overwrite=False,
    )

    # ---------------------------------------------------------------- 临时加载
    # 「设置 → 临时加载」：**只在插件管理页、且选中的插件还没加载时**才出现
    # （2026-11-06 用户要求）。
    #
    # ⚠️ **这里的判据是「按名字探测当前页有没有那两个方法」**，与 ``main.py`` 里
    #    「文件 → 导入 / 保存 / 导出」**完全同一套写法**（见那里的 ``import_data``）：
    #    菜单项**常驻注册**，可见性由 ``is_visible`` 每次刷新时现算。于是：
    #    - 切到别的标签页 ⇒ ``get_current_widget()`` 没有那两个方法 ⇒ 隐藏；
    #    - 在插件页但没选中 / 选中的已经加载过 ⇒ :meth:`PluginListEdit.is_selected_plugin_loaded`
    #      返回 True ⇒ 隐藏。
    #    ⚠️ **不要**把它改成「按 page 类型判断」或「on_show 时动态 add/remove」——
    #       前者要 import 控件类（可能拉起 Qt），后者会让菜单项在工具栏上反复增删、
    #       位置乱跳。
    def _plugin_page():
        """当前页**如果**有那两个方法就返回它，否则 ``None``.

        ⚠️ 用 ``callable`` 而不是 ``hasattr``：属性存在但不是函数（例如恰好有个
        同名的数据字段）时，``hasattr`` 会误判成「这个页面支持临时加载」，
        点下去才发现调不了。
        """
        try:
            widget = gui.get_current_widget()
        except Exception:      # 无界面 / 正在构建：当作没有
            return None
        if widget is None:
            return None
        if (callable(getattr(widget, 'load_selected_plugin', None))
                and callable(getattr(widget, 'is_selected_plugin_loaded', None))):
            return widget
        return None

    def _is_visible():
        """菜单 / 工具栏按钮是否该出现：有插件页 + 选中的还没加载."""
        widget = _plugin_page()
        if widget is None:
            return False
        try:
            return not widget.is_selected_plugin_loaded()
        except Exception as err:     # 探测失败就按「已加载」处理（隐藏），不弹菜单
            print(f'判断选中插件是否已加载失败：{err}')
            return False

    def load_selected():
        """菜单项被点：临时加载当前选中的插件，然后刷新 action 的显示."""
        widget = _plugin_page()
        if widget is None:
            return
        try:
            widget.load_selected_plugin()
        except Exception as err:
            print(f'临时加载失败：{err}')
        finally:
            # ⚠️ 正常路径上 ``load_selected_plugin`` 内部已经刷过了（见
            #    ``_apply_load_result``），这里是**兜底**：它可能根本没发起加载
            #    （控制台忙 / 没选中），也可能在发起前就抛了 —— 那些情况下状态虽然
            #    没变，但用户点了菜单却没反应，刷一次能让菜单项回到「正确的」状态
            #    （例如控制台忙时它仍应可见），比留着一个可能过期的显示好。
            _refresh_load_action()

    gui.add_action(
        menu="设置",
        # ⚠️ 用常量而不是字面量：``_refresh_load_action`` 要按这个名字找到它来刷新，
        #    两处写死字面量的话，将来改名只改一处就会「刷新静默失效、菜单又不出现」。
        name=_LOAD_ACTION_NAME,
        # ⚠️ 图标必须是 ``zmlx/ui/data/zml_icons/`` 里**真实存在**的名字
        #    （``settings.find_icon_file`` 找不到时只是静默「没有图标」，不报错，
        #    所以写错名字表现为「按钮少了图标」而不是报错，很容易漏看）。
        #    ``begin`` =「开始执行」，语义最贴切。
        icon="begin",
        text="临时加载",
        tooltip='临时加载当前选中的插件（只对本次运行生效，不改变「默认加载」设置）',
        slot=load_selected,
        on_toolbar=True,
        is_visible=_is_visible,
        overwrite=False,
    )


def test_1():
    """直接运行本文件：用一个临时目录里的假插件演示四段式界面."""
    import sys
    import tempfile

    app = QtWidgets.QApplication(sys.argv)
    root = tempfile.mkdtemp()
    made = []
    for name, desc in (('demo_high.py', '高优先级示例：演示优先级色块'),
                       ('demo_normal.py', '普通示例：演示描述与路径在右侧显示'),
                       ('demo_off.py', '默认不加载的示例：演示「禁用但仍可临时加载」')):
        path = os.path.join(root, name)
        with open(path, 'w', encoding='utf-8') as file:
            file.write(f'# ** name = \'{os.path.splitext(name)[0]}\'\n'
                       f'# ** desc = \'{desc}\'\n')
        made.append(path)

    for path in made:
        plugins.add_file(path)
    plugins.set_priority(made[0], 'high')
    plugins.set_disabled(made[2], True)

    w = PluginListEdit()
    w.resize(*PluginListEdit.DEFAULT_SIZE)
    w.setWindowTitle('插件管理（临时目录里的假插件）')
    w.show()
    w.update_items()   # 构造时不再自动加载（见 __init__ 末尾），这里显式拉一次数据
    sys.exit(app.exec())


if __name__ == '__main__':
    test_1()
