"""旧模块名（兼容层，**已弃用**）：``demo_view`` -> :mod:`zmlx.scen.demo_center.demo_view`.

⚠️ **本模块只是一层转发**，真正的实现在 ``zmlx/scen/demo_center/demo_view.py`` 里
（2026-11-10 随「示例浏览」并入「示例中心」插件；2026-11-11 模块由 ``panel.py``
改名 ``demo_view.py``）—— 本文件除了下面那几行 import / 别名不该再有内容。

⚠️⚠️ **本转发层将于 2027-10-16 删除**（2026-10-16 起弃用，保留一年）。导入本模块时
会发出 :class:`DeprecationWarning`。**新代码请写**
``from zmlx.scen.demo_center.demo_view import DemoView``。

⚠️ 目标变过三次：2026-10-22 由 ``zmlx.ui.tabs.demo_view`` 改为
``zmlx.ui.plugins.demo_menu``；2026-11-10 又随面板并入
``zmlx.scen.demo_center.panel``；2026-11-11 起 ``panel`` 改名
``zmlx.scen.demo_center.demo_view``。老路径继续可用。

为什么留着而不删
----------------

2026-10-16 把「**顶层控件**」（只被装配层打开成一个标签页、**不会被任何控件当组件
（子控件）用**）集中迁到 ``zmlx/ui/tabs/``；本目录只留**底层控件**（会被
``addWidget()`` 进别处的、或被继承的）以及宿主不是标签页的常驻控件（状态栏按钮 /
右侧栏面板 / 标签容器 / 对话框组件集）。

但 ``from zmlx.ui.widgets.demo_view import DemoView`` 这条路径仍被三类来源用着，故留一年过渡：
① 外部脚本与用户在控制台敲的命令；② 历史标签页的 ``gui_restore``（重启时按存下来的
字符串重放）；③ 更早的兼容层（``license_count`` / ``license_feedback``）。

⚠️ 这是 ``ui`` → ``scen`` 的**逆向 import**，只允许出现在兼容层（同
``ui/widgets/seepage.py`` 转发到 ``zmlx.ui.widgets.editors`` 的情形）。正常代码不要效仿：
面板与参数界面都只服务 ``demo_center`` 插件，`ui` 层的 anchor（``widgets/base.py``）
**不再** import 它。

Created by DeepSeek, 2026-10-16

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
Modified by DeepSeek, 2026-10-22: 目标改为 ``zmlx.ui.plugins.demo_menu``
    （``DemoView`` 随 show_demo 并入插件）
Modified by DeepSeek, 2026-11-06: 显式导入清单里删掉 ``HtmlDelegate``（示例页改版时
     那个委托已删除）；否则本兼容层会 ``ImportError``。
Modified by DeepSeek, 2026-11-10: 目标改为 ``zmlx.scen.demo_center.panel``
    （示例浏览并入示例中心插件）。
Modified by DeepSeek, 2026-11-11: 目标改为 ``zmlx.scen.demo_center.demo_view``
    （原 ``panel.py`` 改名，类 ``DemoView`` 与文件名一致）。
"""
from zmlx.system import warn

warn(
    '``zmlx.ui.widgets.demo_view`` 已弃用（2026-10-16）：控件 ``DemoView`` 已随插件搬到 '
    '``zmlx.scen.demo_center.demo_view``；本转发层将于 **2027-10-16** 删除。'
    '请改用 ``from zmlx.scen.demo_center.demo_view import DemoView``。',
    DeprecationWarning,
    stacklevel=2,
)

# ⚠️ 这里**只能**列 ``demo_view`` 里真实存在的名字：少一个，本模块就 import 失败
#    （它是兼容层，但 import 失败会连累任何还在走老路径的调用方）。
#    ``HtmlDelegate`` 已于 2026-11-06 随「示例页改成导读 + 列表 + 详情」一并删除 ——
#    那是表格行高的委托，新界面用固定行高的 QTreeWidget，不再需要它。
from zmlx.scen.demo_center.demo_view import (
    DETAIL_ICON_SIZE,
    EMPTY_TEXT,
    GROUP_TEXT_ALL,
    GROUP_TEXT_RECENT,
    LAST_FILE,
    NARROW_THEME_WIDTH,
    NO_DESC_TEXT,
    NO_SELECTION_TEXT,
    RECENT_FILE,
    RECENT_MAX,
    RECENT_POLL_MS,
    RECENT_SHOWN,
    RESCAN_INTERVAL,
    SEARCH_PLACEHOLDER,
    VIEW_ICON,
    VIEW_ICON_SIZE,
    WAITING_TEXT,
    DemoScanThread,
    DemoView,
    last_file,
    load_last,
    load_recent,
    mark_run,
    recent_file,
    save_last,
    save_recent,
    scan_demo_files,
    show_demo,
    test_1,
)

__all__ = [
    "DETAIL_ICON_SIZE",
    "DemoScanThread",
    "DemoView",
    "EMPTY_TEXT",
    "GROUP_TEXT_ALL",
    "GROUP_TEXT_RECENT",
    "LAST_FILE",
    "NARROW_THEME_WIDTH",
    "NO_DESC_TEXT",
    "NO_SELECTION_TEXT",
    "RECENT_FILE",
    "RECENT_MAX",
    "RECENT_POLL_MS",
    "RECENT_SHOWN",
    "RESCAN_INTERVAL",
    "SEARCH_PLACEHOLDER",
    "VIEW_ICON",
    "VIEW_ICON_SIZE",
    "WAITING_TEXT",
    "last_file",
    "load_last",
    "load_recent",
    "mark_run",
    "recent_file",
    "save_last",
    "save_recent",
    "scan_demo_files",
    "show_demo",
    "test_1",
    "warn",
]
