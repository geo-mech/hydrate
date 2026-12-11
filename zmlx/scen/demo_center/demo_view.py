"""示例浏览面板（``demo_center`` 的入口）：右侧窄栏列表 + ``gui.show_demo``.

⚠️ **2026-11-10 由 ``zmlx/ui/plugins/demo_menu.py`` 整体搬入本包**：
「示例中心」成为唯一的示例插件/文件夹，本模块是它的**主入口**（右侧栏面板）；
原来的领域卡片墙 ``view.py`` 删除，参数界面在 ``demo_param_view.py``。
插件装配（注册命令 / 挂菜单 / 默认启用）在 ``zml_plugin.py``，**不在本文件**。

⚠️ **2026-11-10 按用户要求改成「侧边入口」**：本页不再是顶部的一整页，而是主窗口
**右侧栏**（``right_tabs``）里的一个标签页 —— 一条列表 + 一段说明 + 四个动作按钮
（运行 / 打开界面 / 打开代码 / 打开目录）。
点列表只是「选中」，真正的操作（运行 / 打开代码 / 打开界面）都发生在主界面或
控制台里。这样示例变成常驻的导航器，主区域留给代码、图和计算结果。

界面形态（宽度按右侧栏默认的 ~22% 设计，约 236~264 px 内容宽）::

    ┌ 示例 ────────────────┐   ← 右侧栏标签（TabPosition.East，标题竖排）
    │ [筛选…          ] ⟳  │
    │ 最近运行 (3)          │
    │  co2.py      hydrate  │
    │ 全部示例 (107)        │
    │  …                    │
    ├───────────────────────┤
    │ 一维达西流动与扩散…   │   ← desc，**完整显示**（多行；支持 HTML 富文本）
    ├───────────────────────┤
    │ [运行] [打开界面]     │   ← 运行与「操作 → 运行」同图标（begin）；
    │ [打开代码] [打开目录]  │     打开界面仅「有界面」的示例显示，没有 has_option 时隐藏
    └───────────────────────┘

⚠️ **这个窄栏里没有「详情区」**：原来右侧的说明 / 作者 / 只读代码预览全部取消。
说明挪到列表下方（用户明确要求）；代码改为「打开代码」在**主界面**的标签页里看
（``gui.open_code(..., read_only=True)``，只读预览，零写盘）；作者 / 全路径进
tooltip。因此本文件里的 ``_DemoDetail`` / ``_ReadOnlyCode`` / 左右分栏 / 窄屏收起
全部删除 —— 不要按旧版的结构去找它们。

交互（与文件资源管理器一致）::

    单击           选中（只更新说明与按钮状态，不动主界面）
    双击 / Enter   打开界面；没有参数界面时退回打开代码（只读预览；见 _open_default）
    Ctrl+Enter     运行选中的示例（走 gui.start，控制台单槽位）
    Ctrl+F         焦点进筛选框
    右键           运行 / 打开代码 / 打开目录 /（有界面时）打开界面

运行入口仍然收敛到 :meth:`DemoView._run`（记账 → 交控制台 → 置灰），
``post_task`` 通常能在任务结束（含普通异常）后把按钮恢复，但它**不保证一定执行**
（见 ``Console.start_func``；本页没有额外的兜底）。

### ✅ 设 ``gui_restore``（2026-11-10 按用户要求改；此前刻意不设）

``oper`` 里写 ``gui.show_demo()``：关闭界面时 ``MainWindow.__save_tabs`` 把这一串存进
``tab_start_code.json``，重启后按原文重放 —— 本页会自动回来。

⚠️ **已知副作用**：右栏的**可见性**原本由框架自己记（``console_visible``），现在重放
``gui.show_demo()`` 会把它重新设为可见；即使用户上次把右栏隐藏了，重启后它也会出现。
这是**用户明确要求**的（2026-11-10），不是回归。右栏**宽度**仍由
``settings.save_console_width`` 记，不受影响。

### 「打开界面」按钮（同包内的参数界面）

「打开界面」打开的是**同一个包**里的 ``demo_param_view.DemoParamView``。已经不需要
「先 ``gui.get_func`` 查命令」那一套：本面板存在就说明 ``demo_center`` 插件已启用，
``show_demo_view`` / ``has_demo_view`` 必然已注册。规则简化为：

- demo **没有** ``# ** has_option = True`` → 隐藏按钮；
- 有 ``has_option`` → 显示并可用。

⚠️ 极少数历史情况（有人从别处 import 本面板、却没有走插件）下按钮仍能工作：
``_open_demo_view`` 内部延迟 import ``demo_param_view``，不依赖命令表。

⚠️ **参数页与面板都设 ``gui_restore``**（2026-11-10）：参数页写
``gui.show_demo_view('<相对路径>')``（见 ``demo_param_view.py``），面板写 ``gui.show_demo()``。
两者是**独立**的标签页，各自恢复。

### 说明区：完整显示 + 富文本（2026-11-10）

- **不截断、不省略**：描述最长约 95 字，236 px 宽下约 5~6 行，放得下；早期版本限 2 行
  并加 `…`，用户反馈「只显示一行、显示不全」，已改掉；
- **按内容切换 PlainText / RichText**：desc 里写了 ``<b>`` / ``<font color>`` 时渲染
  粗体与颜色（如 ``flow_2ph/wat_disp_oil.py``）；没有标签时用纯文本，避免
  ``r<0.2`` / ``x<2`` 这类比较被当成标签吞掉（判断见 :data:`_RICH_TAG`）；
- 高度用 ``QLabel.heightForWidth(实际宽度)`` 显式算再 ``setFixedHeight``：换行标签交给
  布局自己算会多留 / 少留行（旧版导读条踩过）。

### 有参数界面的示例：**粗体 + 行首图标 + 「只看有界面」开关**

扫描时读界面元数据：**有 spec 优先读 spec 的 ``# **`` 注释**（``specs/...``），没有
spec 的 demo 才读自己的 ``# ** has_option`` / ``# ** icon``。这些只读注释、不 import
demo。列表里给这类示例加三重标记（后两项是 2026-11-10 加的：用户反馈
「只有加粗不够清楚」）：

- **文件名加粗**：不占宽度，但选中 / 悬停高亮时字重差别容易被盖住；
- **行首小图标**：2026-11-16 起**优先用 demo 自己的 ``# ** icon``**（多数 demo 是
  ``draw_sketch`` 生成的 64×64 缩略图，见 ``zmlx/demos/_gen_icons.py``），只有在
  「有参数界面但没有自己图标」时才退回 :data:`VIEW_ICON`（``matplotlib``，即原先那个
  「有界面」标记）。没界面的行放**同尺寸透明占位图标** —— 否则 Qt 会按「有没有图标」
  分别算文字起点，列表看起来参差不齐；
- **搜索行右侧的「只看有界面」开关**：勾上后列表只剩有界面配置（spec 或旧
  ``has_option``）的示例。

**图标来源**（2026-11-16）：列表行首（16 px）与说明区左侧（32 px）都取选中 demo
自己的 ``# ** icon``（图标名 / base64 都行）；没有自己图标时，行首退回
:data:`VIEW_ICON`、说明区直接隐藏（不拿占位图凑数）。图标按**元数据原文**缓存在
:class:`_DemoList` 里（:meth:`_DemoList.icon_of`）：搜索 / 展开 / 重扫都会重建列表，
不缓存就会每次把 55 张 base64 PNG 重新解码一遍。

tooltip 里另有一句「有参数界面（选中后可点『打开界面』）」。**没有加「（有界面）」后缀**：
在 236 px 的窄栏里它要占约 60 px，会把文件名提前截断。

### 数据与性能

- 列表数据来自 :func:`_scan_rows`（**内部七元组**，最后两项是 ``has_option`` / ``icon``；
  公开的 :func:`scan_demo_files` 仍返回**五元组**，口径不变）。遍历 ``zmlx/demos``
  要逐个读 ``# **`` 配置，约 150 ms，在 :class:`DemoScanThread` 里跑，结果经信号
  回 GUI 线程填列表；
- **懒创建**：本控件只在用户第一次点「帮助 → 示例 → 示例中心」时才建（``gui.get_widget``），
  启动时不做任何示例相关的扫描；
- 右侧栏**收不到** ``MainWindow.refresh()``（那个只调顶部当前页），所以刷新靠自己：
  ``showEvent`` 调一次 :meth:`DemoView.refresh`（带 :data:`RESCAN_INTERVAL` 闸门），
  搜索框右侧的 ⟳ 按钮强制重扫；
- 「最近运行」记录在 ``app_data.temp('demo_recent_files.json')``；「上次选中」记在
  ``demo_last_selected.json``。

### 为什么删掉序号列（2026-11-10）

旧版列表有「序号 / 名称 / 主题」三列，序号列实测要 ~50 px —— 在 236 px 的内容宽里
吃掉五分之一，名称只剩十几个字。窄栏里它的价值（「第 12 条」）抵不过代价，所以
**整列删除**；需要定位时用文件名 / 搜索 / 分组计数。

Created by DeepSeek, 2026-10-22: 由 ``MainWindow.show_demo`` + ``__init_actions`` 里
    那条「帮助 → 示例 → 示例中心」菜单项合并而来
Modified by DeepSeek, 2026-10-22: ``ui/tabs/demo_view.py`` 整体并入本文件
    （``DemoView`` 只有本插件在用 → 完全自含）
Modified by DeepSeek, 2026-11-02: 按用户要求拆成「最近运行」+「全部示例」两组
Modified by DeepSeek, 2026-11-06: 改成「导读 + 左半宽列表 + 右侧详情」
Modified by DeepSeek, 2026-11-09: 详情区加可选的「参数界面」按钮
Modified by DeepSeek, 2026-11-10: 按用户要求改成**右侧栏窄面板** —— 列表 + desc +
    动作按钮，删掉详情区 / 代码预览 / 左右分栏 / 序号列；「打开代码」改走
    ``gui.open_code(read_only=True)``（只读预览）；不设 ``gui_restore``；
    双击 / Enter / Ctrl+Enter / 右键四项的交互同时落地。
Modified by DeepSeek, 2026-11-10: 整体由 ``ui/plugins/demo_menu.py`` 搬到
    ``scen/demo_center/panel.py``（示例中心成为唯一入口，卡片墙删除）；装配移到
    ``zml_plugin.py``，「打开界面」不再走可选命令检查。
Modified by DeepSeek, 2026-11-10: 按用户要求给面板加 ``gui_restore = 'gui.show_demo()'``
    —— 重启后自动恢复（此前刻意不设；副作用见模块文档「设 gui_restore」一节）。
Modified by DeepSeek, 2026-11-11: 模块由 ``panel.py`` 改名为 **``demo_view.py``**
    （类 ``DemoView`` 与文件名一致）；原 ``demo_view.py`` 的参数界面改名为
    ``demo_param_view.py``（类 ``DemoParamView``）。本包新加、无历史包袱，旧路径不保留垫片。
Modified by DeepSeek, 2026-11-10: 双击 / Enter 改为**默认动作**（有参数界面就打开界面，
    没有才退回打开代码；按用户要求改，原来一律打开代码）。
Modified by DeepSeek, 2026-11-10: 有界面的示例再加**行首图标**与「只看有界面」过滤开关
    （用户反馈只加粗不够清楚）；无界面的行用同尺寸透明占位图标，保证名称对齐。
Modified by DeepSeek, 2026-11-15: 列表上方加「添加 / 移除」手动管理按钮；右键菜单加
    「移除」；移除失败（不是手动添加的）弹框说明原因。
Modified by DeepSeek, 2026-11-19: 界面标记 / 图标改为问 ``cases.get_case_of_file``
    （spec 优先、旧 ``has_option`` 兜底）；列表形状与公开的 ``scan_demo_files`` 口径不变。
"""

import json
import os
import re
import sys
import time

if __name__ == '__main__':  # 直接运行本文件时，把仓库根目录加入搜索路径
    sys.path.insert(0, os.path.abspath(os.path.join(
        os.path.dirname(__file__), '..', '..', '..')))

from zmlx.system import read_text
from zmlx.ui.pyqt import QtCore, QtGui, QtWidgets

#: 列表还没扫出来时的占位文字。
WAITING_TEXT = '正在载入示例列表，请稍候 ...'

#: 扫描完成、但一个示例都没找到时的提示。
EMPTY_TEXT = '未找到示例文件。'

#: 没选中任何 demo 时，说明区显示的提示。
NO_SELECTION_TEXT = '选中一个示例，这里显示它的说明。'

#: 说明为空时的占位（``# ** desc`` 是可选键）。
NO_DESC_TEXT = '（这个示例没有写 ``# ** desc`` 说明。）'

#: 判断 ``desc`` 是否含 **HTML 富文本标签**（``<b>`` / ``<font color=...>`` 等）.
#:
#: ⚠️ 只认「真正的标签」：示例描述里常有 ``r<0.2`` / ``x<2`` 这种数学比较，
#: 一概交给 ``Qt.mightBeRichText`` 会被误判，所以这里匹配 ``<字母 ...>`` 或
#: ``</字母>``（``<0.2`` 不会被当成标签）。
#:
#: 为什么要区分：``QLabel`` 一旦进入 RichText 模式，普通文本里的 ``<`` 会被当标签
#: 吞掉；而全用 PlainText 又会让真正写了 ``<b>`` / ``<font color>`` 的 desc 丢掉格式。
_RICH_TAG = re.compile(r'</?[A-Za-z][^>]*>')


def _escape_html_text(text):
    """把一段**纯文本**转义成 HTML 文本（仅用于富文本 desc 的正文片段）."""
    return (text.replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;'))


def _rich_text(text):
    """保留 desc 里的 HTML 标签，把**标签之外**的 ``<`` / ``&`` 转义.

    例：``'<b>标题</b> (r<0.2)'`` → ``'<b>标题</b> (r&lt;0.2)'``。

    ⚠️ 不转义的话，同一段 desc 里只要有一个真正的标签（如 ``<b>``），QLabel 就会
    进入 RichText 模式，后面的 ``r<0.2`` 会被当成未知标签吞掉（和「整段 PlainText
    导致格式丢失」是同一个坑的两面）。
    """
    parts = []
    pos = 0
    for match in _RICH_TAG.finditer(text):
        parts.append(_escape_html_text(text[pos:match.start()]))
        parts.append(match.group(0))
        pos = match.end()
    parts.append(_escape_html_text(text[pos:]))
    return ''.join(parts)


def _load_icon(name):
    """取 ``zmlx/ui/data/zml_icons`` 里的图标；拿不到时返回**空** ``QIcon``（不抛异常）.

    ⚠️ 图标缺失不该影响功能：调用方用 ``isNull()`` 判断，空图标就退回文字 / 占位图标。
    """
    try:
        from zmlx.ui.settings import load_icon

        return load_icon(name)
    except Exception as err:
        print(err)
        return QtGui.QIcon()


def _blank_icon(size):
    """造一个**全透明**的占位图标（边长 ``size``），只用来占住图标那一格."""
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    return QtGui.QIcon(pixmap)

#: 宽度低于它时**隐藏「主题」列**，让文件名独占宽度。
#:
#: 右侧栏可以被用户拖到 ``settings.MIN_CONSOLE_WIDTH``（120 px），再扣掉 East 侧
#: 标签条与边距，内容只剩 ~80 px —— 那时两列都没法看，不如只留文件名。
NARROW_THEME_WIDTH = 190

#: 筛选框的占位文字（窄栏里不带「文件名 / 说明 / 作者」这种长说明）。
SEARCH_PLACEHOLDER = '筛选（Ctrl+F）'

#: 「有参数界面」的标记图标（与右键菜单「打开界面」用的是同一个）。
#:
#: ⚠️ 用 ``matplotlib`` 而不是 ``set``：``set`` 是深色六边形，缩到 16 px 后在
#: 暗色主题下几乎看不见；这张有蓝 / 橙 / 绿三色，明暗背景都清楚。
VIEW_ICON = 'matplotlib'

#: 列表行首图标的边长（px）。无界面的行用**同尺寸透明占位图标**，保证名称起始位置一致。
VIEW_ICON_SIZE = 16

#: 说明区左侧图标（选中 demo 的 ``# ** icon``）的边长（px）。
#:
#: ⚠️ 32 = 说明区的显示尺寸；图标源是 64×64（``zmlx/demos/_gen_icons.py``），缩到 32
#: 正好清晰（高分屏也是 2× 原生）。没有自己图标的 demo 直接隐藏这一格，不拿
#: ``VIEW_ICON`` 凑数（说明区不承担「有没有界面」的标记，那是列表行首 + 粗体 +
#: 过滤开关的事）。
DETAIL_ICON_SIZE = 32

#: 「最近运行」记录的文件名（存在 ``app_data.temp()`` 下，**跨进程保留**）。
#:
#: ⚠️ 用 ``app_data.temp(...)`` 建**文件**，不用 ``app_data.put``（内存键，重启即丢），
#: 也不用 ``setenv``（那是「环境变量」那一套）。文件内容是 JSON 数组，最近跑的在前。
RECENT_FILE = 'demo_recent_files.json'

#: 「上次选中了哪个 demo」的记录文件（同样在 ``app_data.temp()`` 下，跨进程保留）。
LAST_FILE = 'demo_last_selected.json'

#: 「最近运行」最多保留多少条（比界面上显示的多留一些余量）。
RECENT_MAX = 20

#: 界面上「最近运行」这一组最多显示几条。
RECENT_SHOWN = 3

#: 两个分组行的文字（``{}`` 处补条数）。
GROUP_TEXT_RECENT = '最近运行 ({})'
GROUP_TEXT_ALL = '全部示例 ({})'

#: 多少毫秒看一眼控制台有没有新发起的运行（见 :meth:`DemoView._poll_running`）。
RECENT_POLL_MS = 1000

#: 距上次扫描不到这么多秒时，:meth:`DemoView.refresh` 直接跳过（不再读目录）。
#:
#: demo 是随包发布的静态内容，只有用户自己增删文件时才变；而 ``showEvent`` 会在
#: 每次切到本页时调用。5 秒是「手滑来回切完全无感」与「改完文件很快能看到」的折中。
RESCAN_INTERVAL = 5.0

#: 正在后台扫描的线程（模块级强引用）。
#:
#: ⚠️ **不要把线程的 parent 设成本控件**：关标签页 / 退出时控件会 ``deleteLater()``，
#: 而 ``QThread`` 在运行中被析构会让进程直接崩（"QThread: Destroyed while thread is
#: still running"）。挂在这里线程一定能跑完；控件若已销毁，Qt 会自动断连信号。
_RUNNING = []


def _forget(thread):
    """把已经跑完的线程从登记表里摘掉（主线程调用）."""
    try:
        _RUNNING.remove(thread)
    except ValueError:
        pass


def _path_key(path):
    """把路径规整成「同一个文件只有一种写法」（用于比对与去重）.

    ⚠️ Windows 上路径**不区分大小写**，而同一个 demo 既可能以 ``D:/a/b.py``
    被记进来，也可能以 ``d:/A/B.py`` 再来一次 —— 不 ``normcase`` 就会在
    「最近运行」里出现两行。``normpath`` 顺带消掉 ``..`` 与重复分隔符。
    """
    try:
        return os.path.normcase(os.path.normpath(os.path.abspath(path)))
    except Exception:  # 防御性：非法路径原样返回（比对不到时最多多一条记录）
        return path


def _read_json_file(path):
    """读一个「应用自己的小 JSON 文件」；读不出来返回 ``None``（**不抛异常**）.

    文件不存在 / 空文件 / 内容不是合法 JSON 都返回 ``None`` —— 这些都是正常状态，
    不是错误。
    """
    try:
        if not os.path.isfile(path):
            return None
        text = read_text(path, encoding='utf-8', default=None)
        if not isinstance(text, str) or len(text.strip()) == 0:
            return None
        return json.loads(text)
    except Exception as err:
        print(f'Error (when read {os.path.basename(path)}): {err}')
        return None


def _write_json_file(path, data):
    """把 ``data`` 写成 JSON 文件，**先写临时文件再替换**（失败只打印，不抛）."""
    try:
        from zmlx.system import make_parent

        make_parent(path)
        temp = path + '.tmp'
        with open(temp, 'w', encoding='utf-8') as file:
            json.dump(data, file, ensure_ascii=False, indent=1)
        os.replace(temp, path)
    except Exception as err:
        print(f'Error (when write {os.path.basename(path)}): {err}')


def recent_file():
    """「最近运行」记录文件的完整路径（``app_data.temp`` 下；只算路径、不建文件）."""
    from zmlx.system import app_data

    return app_data.temp(RECENT_FILE)


def last_file():
    """「上次选中」记录文件的完整路径（同上）."""
    from zmlx.system import app_data

    return app_data.temp(LAST_FILE)


def load_recent():
    """读出「最近运行」的 demo 路径列表（**最近跑的在前**；读不出返回 ``[]``）."""
    data = _read_json_file(recent_file())
    if not isinstance(data, list):
        return []
    return [x for x in data if isinstance(x, str) and len(x) > 0]


def save_recent(paths):
    """把「最近运行」列表写回记录文件（调用方负责去重与截断）."""
    _write_json_file(recent_file(), list(paths))


def load_last():
    """读出「上次选中的 demo」路径；没有记录时返回 ``None``."""
    data = _read_json_file(last_file())
    if isinstance(data, str) and len(data) > 0:
        return data
    if isinstance(data, list) and len(data) > 0 and isinstance(data[0], str):
        return data[0]  # 历史上曾写成数组，读得出来就照用
    return None


def save_last(path):
    """把 ``path`` 记成「上次选中的 demo」（只存一条）.

    ⚠️ 存**原样路径**（只做 ``abspath`` / ``normpath``），不做 :func:`_path_key`
    那种 ``normcase``：Windows 上 ``normcase`` 会把整条路径压成小写，读起来不对劲。
    比对时两侧都过 ``normcase``，所以大小写差异不影响匹配。
    """
    if isinstance(path, str) and len(path) > 0:
        _write_json_file(last_file(), os.path.normpath(os.path.abspath(path)))


def mark_run(path):
    """把 ``path`` 记成「刚刚运行过」（排到最前；旧位置删掉）.

    Returns:
        bool: 记录**变了**返回 ``True``；路径非法时返回 ``False``。
    """
    if not isinstance(path, str) or len(path) == 0:
        return False
    key = _path_key(path)
    new = [key]  # 存规整后的绝对路径：列表比对用的就是这个口径
    for old in load_recent():
        k = _path_key(old)
        if k != key:
            new.append(k)
    save_recent(new[:RECENT_MAX])
    return True


def _scan_rows():
    """扫描 demo 目录，返回**内部使用**的原始行（七元组，**纯计算，不碰界面**）.

    Returns:
        list: 每行 ``[相对路径, 描述, 作者, 绝对路径, 是否高亮, 是否有参数界面,
        图标元数据]``。

    ⚠️ 第 6 项 ``has_option`` 是给列表**标记**用的（存在参数界面的 demo 会加粗 +
    受「只看有界面」开关过滤）；第 7 项是 ``# ** icon`` 的原文（名字 / 路径 / base64
    都原样保留，由界面自己 ``load_icon``）。两项与 ``desc`` / ``author`` 一样来自
    同一个 ``code_config`` —— 不额外读文件、也不会 import demo。

    ⚠️ 第 6/7 项现在问 ``cases.get_case_of_file``：有 spec 的 demo 从 spec 的
    ``# **`` 注释取（spec 存在即有界面），没有 spec 的才退回 demo 文件旧元数据；
    仍然不 import demo。

    ⚠️ 对外公开的 :func:`scan_demo_files` 仍然只返回前五项（口径不变）；七元组是
    本文件内部的形状。``_compose`` / ``_data_row`` 里路径仍在 **``x[4]``**
    （追加的是最后两项，没有挪动下标）。

    Modified by DeepSeek, 2026-11-19: 第 6/7 项改为 ``cases.get_case_of_file(path)``
        的返回值（spec 优先，旧 ``has_option`` 兜底）；函数的返回形状与下标不变。
    """
    from zmlx.algs import code_config
    from zmlx.demos import get_path, list_demo_files
    from zmlx.scen.demo_center import cases

    folder = get_path()
    data = []
    for path, desc in list_demo_files():
        cfg = code_config(path=path, encoding='utf-8')
        # 界面标记 / 图标：spec 优先，没有 spec 时 cases 会退回 demo 旧元数据。
        case = cases.get_case_of_file(path)
        data.append([
            os.path.relpath(path, folder),
            desc,
            cfg.get('author', ''),
            path,
            cfg.get('highlight', False),
            case is not None,
            case['icon'] if case is not None else '',
        ])
    return data


def scan_demo_files():
    """遍历 demo 目录，返回列表所需的原始数据（**纯计算，不碰界面**）.

    Returns:
        list: 每行 ``[相对路径, 描述, 作者, 绝对路径, 是否高亮]``（**五元组**，
        与旧版口径一致；``has_option`` / ``icon`` 是本文件内部用的第 6、7 项，
        不对外暴露）。
    """
    return [row[:5] for row in _scan_rows()]


class DemoScanThread(QtCore.QThread):
    """在后台线程里扫描 demo 目录（**绝不碰界面**）.

    ⚠️ 异常绝不允许逃出 :meth:`run`：真逃出去线程会静默死掉、信号永不发出，
    列表就会永远停在「正在载入 ...」。

    Attributes:
        sig_data: 信号，携带 :func:`_scan_rows` 的返回值（**七元组**，含
            ``has_option`` / ``icon``；公开的 :func:`scan_demo_files` 仍是五元组）。
    """

    sig_data = QtCore.pyqtSignal(list)

    def __init__(self, parent=None):
        super(DemoScanThread, self).__init__(parent)
        self.setObjectName('DemoScanThread')

    def run(self):
        try:
            data = _scan_rows()
        except Exception as err:  # 防御性：正常路径不会触发
            print(f'Error (when scan demo files): {err}')
            data = []
        self.sig_data.emit(data)


class _DemoList(QtWidgets.QTreeWidget):
    """示例列表：两列（名称 / 主题），**每行固定一行高**，表头隐藏.

    ⚠️ **窄栏里只留两列，且表头不占高度**：表头那一行在 236 px 宽的面板里纯属浪费，
    而列宽由 :meth:`DemoView.resizeEvent` 按宽度决定（窄于 :data:`NARROW_THEME_WIDTH`
    时隐藏「主题」列）。

    ⚠️ 只读：去掉 ``ItemIsEditable``。``QTreeWidgetItem`` 默认带这个标志，
    双击会弹出就地编辑器（在 WSLg 下再双击别的项会**段错误**，见
    ``widgets/AGENTS.md`` 的「只读表格必须关掉编辑触发器」）。

    ⚠️ 本类**不建右键菜单**（与旧版不同）：菜单里要显示「打开界面」这一项与否，
    取决于 ``has_demo_view`` 命令与当前 demo 的 ``has_option``，只有 :class:`DemoView`
    知道。所以 ``DemoView`` 接管 ``customContextMenuRequested``，本类只负责显示与
    选中状态。
    """

    #: 两列的列号常量（别在别处写死 0/1）。
    COL_NAME = 0
    COL_THEME = 1

    HEADERS = ['名称', '主题']

    def __init__(self, parent=None):
        super(_DemoList, self).__init__(parent)
        self.setColumnCount(len(self.HEADERS))
        self.setHeaderLabels(self.HEADERS)
        self.setHeaderHidden(True)
        # ⚠️ 所有项都是顶层项（分组行靠 setFirstColumnSpanned 横跨），不需要缩进；
        #    缩进会白吃 20 px —— 窄栏里那是 8% 的宽度。
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setUniformRowHeights(True)  # 行高恒定：省掉逐行测量
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)  # ⚠️ 不许换行：换行 = 行高不定 = 文字顶开最小宽度
        self.setTextElideMode(QtCore.Qt.TextElideMode.ElideRight)
        self.setEditTriggers(
            QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.setExpandsOnDoubleClick(False)

        # 「有参数界面」的行首图标。⚠️ 两种形状都必须有：Qt 按「这一行有没有
        # decoration」分别计算文字起点，只给部分行加图标会让名称参差不齐。
        self.setIconSize(QtCore.QSize(VIEW_ICON_SIZE, VIEW_ICON_SIZE))
        icon = _load_icon(VIEW_ICON)
        self.icon_view = icon if not icon.isNull() else _blank_icon(VIEW_ICON_SIZE)
        self.icon_blank = _blank_icon(VIEW_ICON_SIZE)
        #: 行首图标缓存：``# ** icon`` 的**原文** → ``QIcon``（见 :meth:`icon_of`）.
        self._icons = {}

        hdr = self.header()
        hdr.setSectionResizeMode(
            self.COL_NAME, QtWidgets.QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(
            self.COL_THEME, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        hdr.setStretchLastSection(False)
        hdr.setSectionsClickable(False)
        hdr.setSortIndicatorShown(False)

    def icon_of(self, name):
        """取一个 demo 的行首图标（按元数据**原文**缓存；拿不到返回空 ``QIcon``）.

        Args:
            name: ``# ** icon`` 的原文（图标名 / 路径 / base64 都行）。

        Returns:
            QIcon: 解析成功为非空图标；不是字符串 / 解析失败时为空图标（不抛异常）。

        Note:
            缓存键是**原文**而不是路径：55 张 base64 图标每张都不同，而搜索 / 展开 /
            重扫都会重建列表 —— 不缓存就要每次重新 base64 解码 + 构造 ``QPixmap``。

        Created by DeepSeek, 2026-11-16.
        """
        if not isinstance(name, str) or name.strip() == '':
            return QtGui.QIcon()
        key = name.strip()
        icon = self._icons.get(key)
        if icon is None:
            icon = _load_icon(key)
            self._icons[key] = icon
        return icon

    def make_data_item(self, name, theme, desc, author, path, highlight,
                       has_view=False, icon=None):
        """造一个数据项（**路径存在两列的 ``UserRole`` 上**，取用一律走 :meth:`path_of`）.

        Args:
            name: 文件名（不含目录）。
            theme: 主题目录名（相对 ``zmlx/demos`` 的上一级目录；根目录下为空串）。
            desc: ``# ** desc`` 的描述（放 tooltip）。
            author: ``# ** author``（放 tooltip）。
            path: 绝对路径。
            highlight: 是否高亮（``# ** highlight``）。
            has_view: 是否声明了 ``# ** has_option = True``。为真时**文件名加粗**，
                行首图标优先用 ``icon``，取不到才退回 :data:`VIEW_ICON`。
            icon: ``# ** icon`` 的原文（可选；demo 自己的图标名 / base64 文本）。
                非空且能解析时**一律用它**（不区分有没有界面）；解析不出时，
                有界面的行退回 :data:`VIEW_ICON`，没界面的行用透明占位。

        Note:
            ⚠️ 加粗只作用于**名称列**：「主题」列保持常规字重，否则整行都在喊，反而看不出
            区别。``has_option`` / ``icon`` 由扫描阶段一并读出（与 ``desc`` 同一个
            ``code_config``），不额外读文件。

        Modified by DeepSeek, 2026-11-16: 行首图标由「固定 ``VIEW_ICON`` / 透明占位」
            改为「``has_view`` 时优先用 demo 自己的 ``icon``（经 :meth:`icon_of` 缓存，
            base64 也走这条），解析不出才退回 ``VIEW_ICON``」；无界面的行仍是透明占位
            （保证文字起点一致）。
        """
        if has_view:
            row_icon = self.icon_of(icon)
            if row_icon.isNull():
                row_icon = self.icon_view
        else:
            row_icon = self.icon_of(icon)
            if row_icon.isNull():
                row_icon = self.icon_blank
        item = QtWidgets.QTreeWidgetItem([name, theme])
        item.setIcon(self.COL_NAME, row_icon)
        item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
        tips = [path]
        if isinstance(desc, str) and len(desc) > 0:
            tips.append(desc)
        if isinstance(author, str) and len(author) > 0:
            tips.append(f'作者：{author}')
        if has_view:
            tips.append('有参数界面（选中后可点「打开界面」）')
        item.setToolTip(self.COL_NAME, '\n'.join(tips))
        item.setToolTip(self.COL_THEME, theme)
        for col in (self.COL_NAME, self.COL_THEME):
            item.setData(col, QtCore.Qt.ItemDataRole.UserRole, path)
        if has_view:
            font = QtGui.QFont(item.font(self.COL_NAME))
            font.setBold(True)
            item.setFont(self.COL_NAME, font)
        if highlight:
            color = QtGui.QColor(200, 50, 50) if highlight is True else QtGui.QColor(
                highlight)
            for col in (self.COL_NAME, self.COL_THEME):
                item.setForeground(col, color)
        return item

    @staticmethod
    def make_group_item(text):
        """造一个分组项（**不是**一条 demo：只有 ``ItemIsEnabled``，不可选中）."""
        item = QtWidgets.QTreeWidgetItem([text, ''])
        item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        font = QtGui.QFont()
        font.setBold(True)
        item.setFont(0, font)
        return item

    @staticmethod
    def make_placeholder_item(text):
        """造一个占位项（「正在载入 ...」/「没有匹配 ...」），两个单元格都要有字."""
        return QtWidgets.QTreeWidgetItem([text, ''])

    def _span_top_row(self, item):
        """让一个**顶层**项横跨所有列.

        ⚠️ ``setFirstColumnSpanned`` 的签名是 ``(row, parent, span)``，不是
        ``(index, span)``；顶层项的 parent 用无效索引 ``QModelIndex()``。
        """
        row = self.indexOfTopLevelItem(item)
        if row < 0:
            return
        self.setFirstColumnSpanned(row, QtCore.QModelIndex(), True)

    def add_group_item(self, text):
        """加一个跨列的分组行（``setFirstColumnSpanned`` 必须在项加进树**之后**调）."""
        item = self.make_group_item(text)
        item.setIcon(self.COL_NAME, self.icon_blank)  # 透明：让标题与数据行左对齐
        self.addTopLevelItem(item)
        self._span_top_row(item)
        return item

    def add_placeholder_item(self, text):
        """加一条跨列的占位行（不可选中）."""
        item = self.make_placeholder_item(text)
        item.setIcon(self.COL_NAME, self.icon_blank)  # 透明：与数据行左对齐
        item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        self.addTopLevelItem(item)
        self._span_top_row(item)
        return item

    @staticmethod
    def path_of(item):
        """取一项上的 demo 绝对路径（分组行 / 占位行返回 ``None``）."""
        if item is None:
            return None
        value = item.data(
            _DemoList.COL_NAME, QtCore.Qt.ItemDataRole.UserRole)
        return value if isinstance(value, str) and len(value) > 0 else None

    def select_path(self, paths):
        """按路径列表顺序选中第一个还在树里的项（找不到返回 ``False``）."""
        for path in paths:
            item = self.find_item(path)
            if item is not None:
                self.setCurrentItem(item)
                return True
        return False

    def find_item(self, path):
        """按绝对路径找数据项（规整后比对，Windows 下大小写无关）."""
        if not isinstance(path, str) or len(path) == 0:
            return None
        key = _path_key(path)
        iterator = QtWidgets.QTreeWidgetItemIterator(
            self, QtWidgets.QTreeWidgetItemIterator.IteratorFlag.NotHidden)
        while True:
            item = iterator.value()
            if item is None:
                return None
            value = item.data(
                self.COL_NAME, QtCore.Qt.ItemDataRole.UserRole)
            if isinstance(value, str) and _path_key(value) == key:
                return item
            iterator += 1


class DemoView(QtWidgets.QWidget):
    """右侧栏的示例面板：**列表 + 说明 + 动作按钮**（唯一功能：选一个再操作）.

    数据来源：:func:`_scan_rows`（内部七元组：相对路径 / 描述 / 作者 / 绝对路径 /
    是否高亮 / 是否有界面 / ``icon`` 元数据原文）。

    列表最上面是**分组项**：「最近运行 (N)」+ 它下面 N 行，然后是「全部示例 (M)」
    + 剩下那些行。见 :meth:`_compose`。

    ⚠️ **列表是异步载入的**：构造时只显示「正在载入 ...」占位，扫描在
    :class:`DemoScanThread` 里跑，结果经 :meth:`_on_data` 回到 GUI 线程填列表。
    因此调用方不要假设「构造完就有数据」。

    ⚠️ **不实现 ``console_exec`` 之外的重载**：``main.py`` 的「操作 → 运行」只探测
    **顶部当前页**，本控件住在右侧栏，永远等不到（见模块文档）。``console_exec``
    仍保留，供快捷键与历史调用方使用。
    """

    #: 本页标签的标题（:func:`show_demo` 用它打开本页）。
    CAPTION = '示例'

    #: 「运行」按钮的两种文案（图标与「操作 → 运行」菜单项相同，见 :data:`RUN_ICON`）。
    TEXT_RUN = '运行'
    TEXT_RUNNING = '运行中…'

    #: 「运行」按钮 / 菜单项用的图标名（``zmlx/ui/data/zml_icons`` 里的文件名）。
    #:
    #: ⚠️ 与 ``main.py`` 里「操作 → 运行」那条 action 的 ``icon='begin'`` **保持一致**：
    #: 同一件事在两处出现时，图标一样才不会让人以为是两个功能。
    RUN_ICON = 'begin'

    def __init__(self, parent=None):
        super(DemoView, self).__init__(parent)
        #: 扫描到的**全部**数据，口径同 :func:`_scan_rows`（内部七元组）。
        self.__data = []
        #: 上一次成功扫到数据时设置的工作目录（见 :meth:`_poll_running`）。
        self._demo_folder = None
        self.__loaded = False  # 是否已经成功扫过一次（空结果也算）
        self.__scanned_at = 0.0  # 上次扫描结束的 time.monotonic()
        #: 是否显示「最近运行」分组（见 :meth:`refresh` 的说明）。
        self.__show_recent = False
        #: 上一次「排到了最前的那几条」—— 变了才重建列表（见 :meth:`_poll_running`）。
        self.__recent_paths = []
        #: 上一次轮询时控制台是否在跑（用来抓「没在跑 → 在跑」这个跳变）。
        self.__was_running = False
        self._thread = None  # 在飞的扫描线程（持有引用，防被 GC）
        #: 搜索框里的过滤词（小写；空串 = 不过滤）。只过滤**已缓存**的数据。
        self.__keyword = ''
        #: 是否「只看有界面」（搜索行右侧的开关；只过滤**已缓存**的数据）。
        self.__only_view = False
        #: 刚用「添加」加入、等列表重建后要选中的 demo（见 :meth:`_add_demo`）。
        self.__pending_select = None

        self._build_ui()

        # ⚠️ 计时器**要设 parent 为本控件**（与后台线程的规矩相反）：QTimer 随控件
        #    销毁是安全的。它做两件事：① 记录「在别处发起的运行」；② 让运行按钮
        #    跟上控制台的忙闲。
        self._poll_timer = QtCore.QTimer(self)
        self._poll_timer.setInterval(RECENT_POLL_MS)
        self._poll_timer.timeout.connect(self._poll_running)
        self._poll_timer.start()

        # ⚠️ 占位行**当场**放进去：延后一拍才 start 扫描，若那一步被异常打断，
        #    界面至少有一句「正在载入」，而不是一张空白列表。
        self._show_placeholder(WAITING_TEXT)
        QtCore.QTimer.singleShot(0, self.refresh)

    # ------------------------------------------------------------------
    # 界面骨架
    # ------------------------------------------------------------------
    def _build_ui(self):
        """建「搜索行 + 手动管理行 + 列表 + 说明 + 按钮」的结构（只做一次）.

        修改记录:
            Modified by DeepSeek, 2026-11-15: 搜索行与列表之间加入「添加 / 移除」行。
        """
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        layout.addLayout(self._build_search_row())
        layout.addLayout(self._build_manage_row())

        self.list = _DemoList(self)
        self.list.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Expanding)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.list.setContextMenuPolicy(
            QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.list, 1)

        layout.addWidget(self._build_desc())
        layout.addLayout(self._build_buttons())

        # Ctrl+F 把焦点送进搜索框
        self._shortcuts = [
            self._make_shortcut(self, 'Ctrl+F', self._focus_search),
            # Ctrl+Enter：无论焦点在列表还是搜索框，都能跑当前选中的那个
            self._make_shortcut(self, 'Ctrl+Return', self._run_current),
        ]
        # Enter：默认动作。⚠️ 父对象是**列表**：搜索框里的回车不该被截走。
        for key in ('Return', 'Enter'):
            self._shortcuts.append(
                self._make_shortcut(self.list, key, self._open_default_current))

    @staticmethod
    def _make_shortcut(parent, key, slot):
        """建一个**只在 ``parent``（及其子控件）有焦点时**才生效的快捷键.

        ⚠️ ``QShortcut`` 在 PyQt6 里属于 ``QtGui``、PyQt5 里属于 ``QtWidgets``：
        这里按可用性取，别写死一个（本文件要同时支持两种绑定）。
        """
        cls = getattr(QtGui, 'QShortcut', None) or QtWidgets.QShortcut
        shortcut = cls(QtGui.QKeySequence(key), parent)
        shortcut.setContext(
            QtCore.Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(slot)
        return shortcut

    def _build_search_row(self):
        """搜索框 + 「只看有界面」开关 + 刷新按钮（一行，尽量省高度）."""
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText(SEARCH_PLACEHOLDER)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_search_changed)
        row.addWidget(self.search, 1)

        # 「只看有界面」：勾上只显示声明了 `# ** has_option = True` 的示例。
        # ⚠️ 图标与列表行首、右键菜单「打开界面」用同一个（VIEW_ICON）；拿不到就退回
        #    文字「界面」，不影响功能。
        self.btn_filter = QtWidgets.QToolButton()
        self.btn_filter.setCheckable(True)
        self.btn_filter.setAutoRaise(True)
        self.btn_filter.setText('界面')
        icon = _load_icon(VIEW_ICON)
        if not icon.isNull():
            self.btn_filter.setIcon(icon)
            self.btn_filter.setText('')
        self.btn_filter.setToolTip(
            '只看有参数界面的示例（判据：`# ** has_option = True`）')
        self.btn_filter.toggled.connect(self._on_filter_toggled)
        row.addWidget(self.btn_filter)

        self.btn_refresh = QtWidgets.QToolButton()
        self.btn_refresh.setText('↻')
        try:  # 有图标就用图标；拿不到不影响使用
            from zmlx.ui.settings import load_icon

            self.btn_refresh.setIcon(load_icon('refresh'))
            self.btn_refresh.setText('')
        except Exception as err:
            print(err)
        self.btn_refresh.setAutoRaise(True)
        self.btn_refresh.setToolTip('重新扫描示例目录（加删了 demo 文件后点它）')
        self.btn_refresh.clicked.connect(lambda: self.refresh(force=True))
        row.addWidget(self.btn_refresh)
        return row

    def _build_manage_row(self):
        """列表顶部的手动管理行：「添加」/「移除」.

        ⚠️ 这两个动作改的是**手动列表**（``app_data`` 环境变量 ``demo_extra_files``），
        与下方「运行 / 打开…」那组按钮不是一类动作，所以单独一行、放在列表上方。

        Created by DeepSeek, 2026-11-15.
        """
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)

        self.btn_add = QtWidgets.QPushButton('添加')
        self.btn_add.setToolTip(
            '从磁盘选择一个 .py 文件，加进「手动添加」的示例列表')
        self.btn_add.clicked.connect(self._add_demo)
        self._allow_shrink(self.btn_add)
        row.addWidget(self.btn_add, 1)

        self.btn_remove = QtWidgets.QPushButton('移除')
        self.btn_remove.setToolTip(
            '把选中的示例从「手动添加」列表里移除；随包分发的示例不能移除')
        self.btn_remove.clicked.connect(self._remove_current)
        self._allow_shrink(self.btn_remove)
        self.btn_remove.setEnabled(False)
        row.addWidget(self.btn_remove, 1)
        return row

    def _build_desc(self):
        """列表下方的说明区：**完整显示** desc（多行；支持 HTML 富文本）.

        ⚠️ 不再限制 2 行、也不做省略：示例描述最长约 95 字，在 236 px 宽下约 5~6 行，
        完全放得下；截断反而让人看不清关键信息（用户反馈「只显示一行、显示不全」）。

        修改记录:
            Modified by DeepSeek, 2026-11-16: 左侧加一个 32×32 的 demo 图标（选中项有
            ``# ** icon`` 才显示，没有则隐藏）；图标宽度从说明文字算高度时的可用宽度里
            扣掉（见 :meth:`_relayout_desc`），否则换行会多算、文字被截断。
        """
        #: 选中 demo 的图标（32×32；没有自己的 icon 时隐藏，见 :meth:`_set_detail_icon`）。
        self.detail_icon = QtWidgets.QLabel()
        self.detail_icon.setFixedSize(DETAIL_ICON_SIZE, DETAIL_ICON_SIZE)
        self.detail_icon.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignTop
            | QtCore.Qt.AlignmentFlag.AlignHCenter)
        self.detail_icon.setVisible(False)

        self.desc_label = QtWidgets.QLabel()
        self.desc_label.setWordWrap(True)
        self.desc_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.desc_label.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignLeft)
        # ⚠️ 水平策略 Ignored + 最小宽 0：换行标签的 minimumSizeHint 会拿「最长
        #    片段」的宽度去顶开右侧栏，而那些片段常常很长。
        self.desc_label.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Preferred)
        self.desc_label.setMinimumWidth(0)
        self._set_desc_text(NO_SELECTION_TEXT)

        box = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(self.detail_icon, 0,
                      QtCore.Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.desc_label, 1)
        return box

    def _set_desc_text(self, text):
        """设置说明文字（按内容在 PlainText / RichText 间切换），并重算高度.

        ⚠️ 不能一概用 PlainText：有些 demo 的 desc 写了 ``<b>`` / ``<font color>``
        （如 ``flow_2ph/wat_disp_oil.py``），那样粗体与颜色会显示不出来。
        ⚠️ 也不能一概用 RichText：desc 里常见 ``r<0.2`` / ``x<2`` 这类比较，会被当成
        标签吞掉。所以用 :data:`_RICH_TAG` 判断「是不是真的有标签」。
        """
        text = text if isinstance(text, str) else ''
        if len(text) == 0:
            text = NO_DESC_TEXT
        rich = _RICH_TAG.search(text) is not None
        self.desc_label.setTextFormat(
            QtCore.Qt.TextFormat.RichText if rich
            else QtCore.Qt.TextFormat.PlainText)
        self.desc_label.setText(_rich_text(text) if rich else text)
        self._relayout_desc()

    def _set_detail_icon(self, icon):
        """把说明区左侧的图标换成 ``icon``（空图标 / ``None`` ⇒ 隐藏并重排）.

        Args:
            icon: ``QIcon``；空图标时整格隐藏（不拿占位图标凑数）。
        """
        if icon is None or icon.isNull():
            self.detail_icon.clear()
            self.detail_icon.setVisible(False)
        else:
            self.detail_icon.setPixmap(
                icon.pixmap(DETAIL_ICON_SIZE, DETAIL_ICON_SIZE))
            self.detail_icon.setVisible(True)
        # 图标显隐会改变说明文字可用的宽度：高度必须按新宽度重算。
        self._relayout_desc()

    def _relayout_desc(self):
        """按当前宽度把说明区高度设成**刚好容纳全文**（不截断、不留空行）.

        ⚠️ 不能只靠布局：换行 QLabel 的 sizeHint 是按「建议宽度」推行数的，实际宽度
        一变就会多留 / 少留高度（旧版导读条踩过）。这里用 ``heightForWidth(实际宽度)``
        显式量。

        修改记录:
            Modified by DeepSeek, 2026-11-16: 左侧图标显示时，从可用宽度里扣掉
            ``DETAIL_ICON_SIZE + 间距``；否则按整栏宽度算会低估行数、文字被截断。
        """
        label = self.desc_label
        width = self.width() - 12
        detail = getattr(self, 'detail_icon', None)
        if detail is not None and not detail.isHidden():
            width -= DETAIL_ICON_SIZE + 6
        width = max(width, 60)
        # ⚠️ 量之前必须先**解除上一次的固定高度**：QLabel 一旦设了
        #    ``setFixedHeight``，之后的 ``heightForWidth`` 会直接返回那个固定值
        #    （实测：设完 200 后无论问多宽都答 200），于是宽度一变高度只会往上涨。
        label.setMinimumHeight(0)
        label.setMaximumHeight(16777215)
        height = label.heightForWidth(width)
        if height <= 0:  # 防御性：量不出来时退回一行高
            height = label.fontMetrics().lineSpacing()
        label.setFixedHeight(height + 2)

    def _build_buttons(self):
        """两排按钮：主操作（运行 + 打开界面）/ 次操作（代码 + 目录）.

        ⚠️ **四个按钮不能挤成一行**：236 px 的内容宽里，一个 4 字按钮约 76 px，
        三个就 240 px 起步，全会被截断。主次分排之后，最窄的 120 px 也能看：
        每排两个，横向策略设 ``Ignored`` 允许被压窄（文字截断总比顶开右栏好）。
        """
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(4)

        row_1 = QtWidgets.QHBoxLayout()
        row_1.setSpacing(4)
        self.btn_run = QtWidgets.QPushButton(self.TEXT_RUN)
        try:  # 与「操作 → 运行」菜单项同一个图标（见 RUN_ICON）
            from zmlx.ui.settings import load_icon

            self.btn_run.setIcon(load_icon(self.RUN_ICON))
        except Exception as err:  # 拿不到图标不影响使用，文字「运行」仍在
            print(err)
        self.btn_run.setToolTip('在控制台里运行选中的示例（Ctrl+Enter）')
        self.btn_run.clicked.connect(self._run_current)
        self._allow_shrink(self.btn_run)
        row_1.addWidget(self.btn_run, 1)

        # 「打开界面」：默认隐藏；只有 demo 声明了 `# ** has_option = True` 才显示。
        # 命令不存在（示例中心插件未启用 / 已移除）时显示但置灰，见 _refresh_view_button。
        self.btn_open_view = QtWidgets.QPushButton('打开界面')
        self.btn_open_view.setToolTip(
            '打开这个示例的参数界面（填参数 / 看示意图 / 看脚本）。'
            '只有声明了 `# ** has_option = True` 的示例才显示这个按钮；'
            '灰色表示「示例中心」插件没有启用')
        self.btn_open_view.clicked.connect(self._open_view_current)
        self._allow_shrink(self.btn_open_view)
        row_1.addWidget(self.btn_open_view, 1)
        box.addLayout(row_1)

        row_2 = QtWidgets.QHBoxLayout()
        row_2.setSpacing(4)
        self.btn_open_code = QtWidgets.QPushButton('打开代码')
        self.btn_open_code.setToolTip(
            '在主窗口标签页里打开这个示例的代码（只读预览：能复制，不能改）')
        self.btn_open_code.clicked.connect(self._open_code_current)
        self._allow_shrink(self.btn_open_code)
        row_2.addWidget(self.btn_open_code, 1)

        self.btn_open_folder = QtWidgets.QPushButton('打开目录')
        self.btn_open_folder.setToolTip(
            '在文件管理器里打开当前示例所在的文件夹')
        self.btn_open_folder.clicked.connect(self._open_folder_current)
        self._allow_shrink(self.btn_open_folder)
        row_2.addWidget(self.btn_open_folder, 1)
        box.addLayout(row_2)

        for button in (self.btn_run, self.btn_open_view, self.btn_open_code,
                       self.btn_open_folder):
            button.setEnabled(False)
        return box

    @staticmethod
    def _allow_shrink(button):
        """允许按钮被压得比 ``sizeHint`` 更窄（窄栏里宁可文字截断，也别顶开右栏）."""
        button.setMinimumWidth(0)
        button.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Fixed)

    # ------------------------------------------------------------------
    # 数据：扫描与填充
    # ------------------------------------------------------------------
    def _show_placeholder(self, text):
        """列表里只显示一句提示（跨列），并清空动作区."""
        self.list.clear()
        self.list.add_placeholder_item(text)
        self._clear_selection_ui()

    def refresh(self, force=False, show_recent=None):
        """核对一遍 demo 目录，并（可选）展开「最近运行」分组（**立即返回**）.

        Args:
            force: 忽略 :data:`RESCAN_INTERVAL` 闸门，强制核对一遍。菜单 /
                刷新按钮用它，保证「刚加了 demo」立刻能看到。
            show_recent: 是否显示「最近运行」分组。``None``（默认）**保持原状**，
                所以 ``showEvent`` / 按刷新按钮不会把分组变出来或收回去；
                只有显式打开本页（:func:`show_demo`）才传 ``True``。

        ⚠️ 上一次扫描还没回来时**总是直接返回**（不叠加线程）。
        """
        old = self.__show_recent
        if show_recent is not None:
            self.__show_recent = bool(show_recent)
        changed = self.__show_recent != old

        if self._thread is not None:
            return  # 上一次扫描还没回来，不叠加
        if self.__loaded and not force:
            if time.monotonic() - self.__scanned_at < RESCAN_INTERVAL:
                if changed:
                    self._rebuild()  # 目录没变，但分组要换一种排法
                return
        if not self.__loaded:
            self._show_placeholder(WAITING_TEXT)  # 首次：先给个占位
        elif changed:
            self._rebuild()  # 立刻响应「展开 / 收起」，不必等这次扫描回来

        thread = DemoScanThread()
        thread.sig_data.connect(self._on_data)
        thread.finished.connect(self._on_thread_finished)
        # 摘登记表要在 deleteLater 之前连接（槽按连接顺序触发）
        thread.finished.connect(lambda t=thread: _forget(t))
        thread.finished.connect(thread.deleteLater)
        _RUNNING.append(thread)
        self._thread = thread
        thread.start()

    def _on_thread_finished(self):
        """后台扫描结束（主线程调用）：释放引用并记下时刻."""
        self._thread = None
        self.__scanned_at = time.monotonic()

    def _on_data(self, data):
        """扫描结果回来了（主线程调用）：只在内容真的变了时才重建列表.

        内容没变时**什么都不做**是这里的关键：切回本页 / 按刷新都会走到这条路径，
        若每次都重建，就会出现「列表闪一下、滚动位置跳回顶部、选中项丢失」。
        """
        self.__loaded = True
        try:
            from zmlx.demos import get_path

            self._demo_folder = get_path()
        except Exception:  # 防御性：拿不到就退回「不判断目录」（见 _poll_running）
            self._demo_folder = None
        candidate = list(data or [])
        if candidate == self.__data and self.list.topLevelItemCount() > 0:
            # 数据没变，但「示例中心」可能在运行期被临时加载 / 禁用 —— 顺手核一次
            # 「打开界面」的可用性，别等用户重新选中才变。
            self._refresh_view_button(self._current_path())
            return  # 一模一样：不重建、不重绘
        self.__data = candidate
        self._update_filter_tooltip()
        self._rebuild()

    def _compose(self):
        """把缓存的数据排成「列表的顺序」（**纯计算**，不碰 Qt）.

        Returns:
            list: 每项是一个八元组 ::

                ('group', 分组文字 | None, None, None, None, False, False, None)
                ('data',  相对路径, 描述, 作者, 绝对路径, 是否高亮, 是否有界面, 图标)

        ⚠️ ``'data'`` 行是「标记 + 七个字段」，所以绝对路径是 **``x[4]``**
        （``x[3]`` 是作者）—— 取路径请用 :meth:`_row_path`。``has_option`` / ``icon``
        追加在最后（``x[6]`` / ``x[7]``），没有挪动任何旧下标；``icon`` 只用于行首图标，
        不参与过滤与 tooltip（base64 可能是几百字符）。

        ⚠️ 「最近运行」没有可显示的东西时，整段降级成普通列表（不出现空分组）。
        """
        rows = self._apply_filter(list(self.__data))
        if self.__only_view:  # 「只看有界面」：x[5] 是 has_option
            rows = [x for x in rows if x[5]]
        if not self.__show_recent or len(rows) == 0:
            return [self._group_row(GROUP_TEXT_ALL, len(rows))] + [
                self._data_row(x) for x in rows]

        recent = []
        seen = set()
        by_key = {}
        for x in rows:
            by_key.setdefault(_path_key(x[3]), x)
        for path in load_recent():
            key = _path_key(path)
            if key in seen:
                continue
            x = by_key.get(key)
            if x is None:
                continue  # 已经不在示例目录里了（删掉了 / 改名了 / 被筛掉了）
            seen.add(key)
            recent.append(x)
            if len(recent) >= RECENT_SHOWN:
                break

        if len(recent) == 0:
            return [self._group_row(GROUP_TEXT_ALL, len(rows))] + [
                self._data_row(x) for x in rows]

        out = [self._group_row(GROUP_TEXT_RECENT, len(recent))]
        out += [self._data_row(x) for x in recent]
        rest = [x for x in rows if _path_key(x[3]) not in seen]
        if len(rest) > 0:
            out.append(self._group_row(GROUP_TEXT_ALL, len(rest)))
            out += [self._data_row(x) for x in rest]
        return out

    @staticmethod
    def _group_row(text, count):
        """拼一个分组项（``text`` 里的 ``{}`` 换成条数；与数据行同宽，便于解包）."""
        return ('group', text.format(count), None, None, None, False, False, None)

    @staticmethod
    def _data_row(x):
        """把一条原始数据转成 :meth:`_compose` 的一行."""
        return ('data',) + tuple(x)

    @staticmethod
    def _row_path(row):
        """取 :meth:`_compose` 里一条 ``'data'`` 行的**绝对路径**（``x[4]``）.

        ⚠️ 存在的唯一理由是「这个下标踩过」：``_data_row`` 在最前面塞了 ``'data'``
        标记，路径往后挪了一位。要取路径一律走这里。
        """
        return row[4]

    def _apply_filter(self, data):
        """按搜索框里的词过滤（**纯计算**；空词原样返回）.

        匹配范围是「相对路径 + 描述 + 作者」，大小写不敏感。
        """
        keyword = self.__keyword
        if len(keyword) == 0:
            return data

        def hit(x):
            for value in (x[0], x[1], x[2]):
                if isinstance(value, str) and keyword in value.lower():
                    return True
            return False

        return [x for x in data if hit(x)]

    def _rebuild(self):
        """按缓存的数据重建列表（**纯 Qt 操作，约十几毫秒**）.

        ⚠️ 重建会**尽力保住当前选中的 demo**：搜索、展开最近运行、重新扫描都会走到
        这里，若每次都把选中项丢掉，用户正在看的说明就会突然变成「未选中」。

        修改记录:
            Modified by DeepSeek, 2026-11-15: 重建后若 ``__pending_select`` 有值（刚用
            「添加」加入的 demo），选中它并清空。
        """
        current = self._current_path()
        rows = self._compose()
        data_rows = [x for x in rows if x[0] == 'data']

        self.list.blockSignals(True)
        try:
            self.list.clear()
            if len(data_rows) == 0:
                if len(self.__data) == 0:
                    text = EMPTY_TEXT
                elif self.__only_view and len(self.__keyword) > 0:
                    text = f'没有匹配「{self.__keyword}」且有参数界面的示例。'
                elif self.__only_view:
                    text = '没有声明 `# ** has_option = True` 的示例。'
                else:
                    text = f'没有匹配「{self.__keyword}」的示例。'
                self.list.add_placeholder_item(text)
            else:
                for row in rows:
                    kind, name, desc, author, path, highlight, has_view, icon = row
                    if kind == 'group':
                        self.list.add_group_item(name)
                        continue
                    rel = name if isinstance(name, str) else ''
                    folder = os.path.dirname(rel)
                    item = self.list.make_data_item(
                        name=os.path.basename(rel),
                        theme=folder,
                        desc=desc, author=author, path=path,
                        highlight=highlight, has_view=has_view, icon=icon)
                    self.list.addTopLevelItem(item)
        finally:
            self.list.blockSignals(False)

        if len(data_rows) == 0:
            self._clear_selection_ui()
            return

        # 恢复选中，优先级从高到低：
        #   ① **用户刚换过**的那个（搜索 / 展开 / 重扫都不该把它弄丢）；
        #   ② 上次选中的那个（跨重启）；③ 列表第一条 —— ②③ 都在 _select_initial 里。
        if current is None or not self.list.select_path([current]):
            self._select_initial(data_rows)
        self._on_current_changed(self.list.currentItem(), None)
        if self.__pending_select is not None:
            if self.list.select_path([self.__pending_select]):
                self.__pending_select = None

    def _select_initial(self, data_rows):
        """没有当前选中时选谁：**上次选中的那个**；没有就选第一条（返回是否选中）."""
        last = load_last()
        if last is not None and self.list.select_path([last]):
            return True
        paths = [self._row_path(x) for x in data_rows]
        if len(paths) > 0:
            return self.list.select_path(paths[:1])
        return False

    def _on_current_changed(self, current, previous):
        """选中项变了：更新说明 / 可选按钮 / 记账（不动主界面）."""
        path = _DemoList.path_of(current)
        values = self._data_of(path) if path is not None else None
        if values is None:
            self._clear_selection_ui()
            return
        # 只需要文件路径：相对路径 / desc / 作者 / 高亮都在 _refresh_desc 里现取。
        file_path = values[3]
        self._set_actions_enabled(True)
        self._refresh_desc()
        self._refresh_view_button(file_path)
        self._set_running(self._is_running())
        try:
            save_last(file_path)
        except Exception as err:  # 记账失败不该挡住界面
            print(err)

    def _refresh_desc(self):
        """把说明区换成当前 demo 的 ``desc``（**完整显示**，支持 HTML 富文本）."""
        path = self._current_path()
        values = self._data_of(path) if path is not None else None
        if values is None:
            self._set_desc_text(NO_SELECTION_TEXT)
            self.desc_label.setToolTip('')
            return
        _, desc, author, file_path, _, _, icon_name = values
        self._set_detail_icon(self.list.icon_of(icon_name))
        desc = desc if isinstance(desc, str) else ''
        self._set_desc_text(desc if len(desc.strip()) > 0 else NO_DESC_TEXT)
        # 说明已经完整显示，tooltip 只补作者与路径（不再重复一遍带 HTML 标签的原文）。
        tips = []
        if isinstance(author, str) and len(author) > 0:
            tips.append(f'作者：{author}')
        tips.append(file_path)
        self.desc_label.setToolTip('\n'.join(tips))

    def _set_actions_enabled(self, enabled):
        """启用 / 禁用动作按钮（运行按钮的文案另由 :meth:`_set_running` 管）.

        ⚠️ 「打开界面」在这里只负责「没选中时隐藏」；选中之后是显示 / 置灰 / 隐藏，
        由 :meth:`_refresh_view_button` 按 ``has_option`` 与命令存在性决定。

        修改记录:
            Modified by DeepSeek, 2026-11-15: 同时启用 / 禁用顶部的「移除」按钮。
        """
        self.btn_open_code.setEnabled(enabled)
        self.btn_open_folder.setEnabled(enabled)
        self.btn_remove.setEnabled(enabled)
        if not enabled:
            self.btn_run.setEnabled(False)
            self.btn_open_view.setVisible(False)
            self.btn_open_view.setEnabled(False)

    def _clear_selection_ui(self):
        """「什么都没选中」的样子：说明给提示、按钮全部不可用、打开界面隐藏."""
        self._set_desc_text(NO_SELECTION_TEXT)
        self._set_detail_icon(None)
        self.desc_label.setToolTip('')
        self._set_actions_enabled(False)
        self.btn_run.setText(self.TEXT_RUN)

    def _set_running(self, running):
        """按「控制台是否在跑」切换运行按钮（置灰 + 文案）."""
        has = self._current_path() is not None
        self.btn_run.setText(
            self.TEXT_RUNNING if (running and has) else self.TEXT_RUN)
        self.btn_run.setEnabled(has and not running)

    def _refresh_view_button(self, path):
        """按 ``has_option`` 决定「打开界面」的显隐（**同包命令必然存在**）.

        本面板与 ``demo_param_view`` 在同一个插件里：面板存在 ⇒ 插件已启用 ⇒
        ``show_demo_view`` 已注册。因此不再需要「命令不存在就置灰」那一套：

        - demo 声明了 ``# ** has_option = True`` → 显示 + 可用；
        - 没声明 → 隐藏（否则 111 条里 107 条都挂一个灰按钮，纯噪音）；
        - 没选中 → 隐藏。

        ⚠️ ``has_option`` 来自扫描结果（``_data_of(path)[5]``），不额外读文件。
        """
        has_option = self._has_option(path)
        self.btn_open_view.setVisible(has_option)
        self.btn_open_view.setEnabled(has_option)

    # ------------------------------------------------------------------
    # 选中 / 搜索
    # ------------------------------------------------------------------
    def _current_path(self):
        """当前选中的 demo 绝对路径（没选中返回 ``None``）."""
        return _DemoList.path_of(self.list.currentItem())

    def _data_of(self, path):
        """按绝对路径从缓存里取原始行 ``[相对路径, 描述, 作者, 绝对路径, 是否高亮, 是否有界面]``."""
        if not isinstance(path, str) or len(path) == 0:
            return None
        key = _path_key(path)
        for x in self.__data:
            if _path_key(x[3]) == key:
                return x
        return None

    def _has_option(self, path):
        """这个 demo 有没有 ``# ** has_option = True``（来自扫描缓存）."""
        values = self._data_of(path) if isinstance(path, str) else None
        return bool(values[5]) if values is not None else False

    def _focus_search(self):
        """把焦点送进搜索框并全选（``Ctrl+F``）."""
        self.search.setFocus()
        self.search.selectAll()

    def _on_search_changed(self, text):
        """搜索框变了：只重排已缓存的数据（不扫目录）."""
        keyword = (text or '').strip().lower()
        if keyword == self.__keyword:
            return
        self.__keyword = keyword
        if self.__loaded:
            self._rebuild()

    def _on_filter_toggled(self, checked):
        """「只看有界面」开关变了：只重排已缓存的数据（不扫目录）."""
        self.__only_view = bool(checked)
        if self.__loaded:
            self._rebuild()

    def _update_filter_tooltip(self):
        """把「有参数界面的示例有几个」写进过滤按钮的 tooltip（扫描后调用）."""
        n = sum(1 for x in self.__data if len(x) > 5 and x[5])
        self.btn_filter.setToolTip(
            f'只看有参数界面的示例（当前 {n} 个；判据：`# ** has_option = True`）')

    # ------------------------------------------------------------------
    # 动作
    # ------------------------------------------------------------------
    def _on_item_double_clicked(self, item, column):
        """双击 = **默认动作**（2026-11-10 按用户要求改；原来一律打开代码）.

        ⚠️ 分组行 / 占位行没有路径，直接忽略。
        """
        path = _DemoList.path_of(item)
        if path is not None:
            self._open_default(path)

    def _open_default(self, path):
        """默认动作：**有参数界面就打开界面，没有才退回打开脚本**（只读预览）.

        ⚠️ 判据只看 demo 顶部的 ``# ** has_option``（:func:`cases.has_view_of_file`：
        只读注释、不 import demo），与右键菜单里「打开界面」显不显示的判断是**同一个**，
        所以不会出现「双击开了界面、右键却说没有」这种不一致。
        """
        from zmlx.scen.demo_center import cases

        if cases.has_view_of_file(path):
            self._open_demo_view(path)
        else:
            self._open_code(path)

    def _open_default_current(self):
        """``Enter``：对当前选中项执行**默认动作**（与双击一致）."""
        path = self._current_path()
        if path is not None:
            self._open_default(path)

    def _open_code_current(self):
        """「打开代码」按钮：打开当前选中项的代码（只读预览）."""
        path = self._current_path()
        if path is None:
            return
        self._open_code(path)

    def _open_folder_current(self):
        path = self._current_path()
        if path is not None:
            self._open_folder(path)

    def _open_view_current(self):
        path = self._current_path()
        if path is not None:
            self._open_demo_view(path)

    # ------------------------------------------------------------------
    # 手动管理（添加 / 移除）
    # ------------------------------------------------------------------
    def _add_demo(self):
        """「添加」按钮：选一个 ``.py`` 加进手动列表，然后刷新列表并选中它.

        Created by DeepSeek, 2026-11-15.
        """
        start = self._demo_folder or os.getcwd()
        current = self._current_path()
        if current is not None:
            start = os.path.dirname(current)
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(
            self, '添加示例', start, 'Python 脚本 (*.py)')
        if not path:
            return
        try:
            from zmlx.demos import add_demo_file

            add_demo_file(path)
        except Exception as err:
            print(err)
            QtWidgets.QMessageBox.warning(
                self, '添加失败', f'无法添加示例：\n{path}\n\n{err}')
            return
        if self._data_of(path) is None:
            self.__pending_select = path
        self._status(f'已加入手动列表：{os.path.basename(path)}', 5000)
        self.refresh(force=True)

    def _remove_current(self):
        """「移除」按钮：移除当前选中的手动示例（没选中时给一句提示）.

        Created by DeepSeek, 2026-11-15.
        """
        path = self._current_path()
        if path is None:
            self._status('请先在列表里选一个示例，再点「移除」。', 5000)
            return
        self._remove_demo(path)

    def _remove_demo(self, path):
        """从手动列表里移除 ``path``；不是手动添加的则弹框说明（不静默失败）.

        Created by DeepSeek, 2026-11-15.
        """
        try:
            from zmlx.demos import remove_demo_file

            removed = remove_demo_file(path)
        except Exception as err:
            print(err)
            removed = False
        if not removed:
            QtWidgets.QMessageBox.information(
                self, '无法移除',
                '只能移除通过「添加」手动加入的示例。\n\n'
                '随包分发的示例（或已经不在手动列表里的示例）不能在这里移除；'
                '要移除随包示例，请直接在文件系统里删除文件。')
            return
        self._status(f'已从手动列表移除：{os.path.basename(path)}', 5000)
        self.refresh(force=True)

    def _open_code(self, path):
        """「打开代码」：在**主界面**的顶部标签页里打开只读预览.

        ⚠️ 走 ``gui.open_code(..., read_only=True)``：语法高亮 / 行号照常，能选中复制，
        但不能改、也不会写回包内的示例文件（见 ``MainWindow.open_code``）。
        """
        try:
            _gui().open_code(path, read_only=True)
        except Exception as err:
            print(err)

    def _open_folder(self, path):
        """「打开目录」：在系统文件管理器里打开 demo 所在的文件夹."""
        try:
            folder = os.path.dirname(path)
            if os.path.isdir(folder):
                from zmlx.algs import startfile

                startfile(folder)
        except Exception as err:
            print(err)

    # ------------------------------------------------------------------
    # 参数界面（同一个插件包里）
    # ------------------------------------------------------------------
    def _open_demo_view(self, path):
        """「打开界面」：打开该 demo 的通用参数界面（同包 ``demo_param_view.py``）.

        ⚠️ 2026-11-10 起**直接调函数**，不再经过 ``gui.show_demo_view`` 命令表：
        面板与参数界面在同一个插件里，不存在「命令没注册」的情况。延迟 import 仍然
        保留 —— ``DemoView`` 会拉 ``ParamEdit`` 等控件，不该在面板加载时就付这个代价。
        """
        try:
            from zmlx.scen.demo_center import cases
            from zmlx.scen.demo_center.demo_param_view import show_demo_view

            entry = cases.get_case_of_file(path) or {}
            show_demo_view(path, icon=entry.get('icon'),
                           tooltip=entry.get('tip'))
        except Exception as err:
            print(err)

    def _show_context_menu(self, pos):
        """右键菜单：**对着哪一条就操作哪一条**（不要求先左键选中）.

        ⚠️ 菜单建在这里（而不是 :class:`_DemoList` 里）：「打开界面」那一项的有无
        取决于 demo 的 ``has_option``，只有本类知道。
        ⚠️ 分组行 / 占位行没有菜单（它们不是 demo）。

        修改记录:
            Modified by DeepSeek, 2026-11-15: 菜单末尾加「移除」（与上面的操作用分隔线
            隔开）；不是手动添加的示例会在弹框里说明原因。
        """
        item = self.list.itemAt(pos)
        path = _DemoList.path_of(item)
        if path is None:
            return
        self.list.setCurrentItem(item)

        from zmlx.ui.pyqt import QAction

        menu = QtWidgets.QMenu(self.list)
        entries = [
            ('运行', 'begin', lambda: self._run(path)),
            ('打开代码', 'python', lambda: self._open_code(path)),
            ('打开目录', None, lambda: self._open_folder(path)),
        ]
        if self._has_option(path):
            entries.append(('打开界面', 'matplotlib',
                            lambda: self._open_demo_view(path)))
        for text, icon, slot in entries:
            action = QAction(text, menu)
            if icon is not None:
                try:
                    from zmlx.ui.settings import load_icon

                    action.setIcon(load_icon(icon))
                except Exception:  # 拿不到图标不影响可用性
                    pass
            action.triggered.connect(lambda checked=False, f=slot: f())
            menu.addAction(action)

        menu.addSeparator()
        remove_action = QAction('移除', menu)
        remove_action.triggered.connect(
            lambda checked=False, p=path: self._remove_demo(p))
        menu.addAction(remove_action)
        menu.exec(self.list.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------------
    # 运行
    # ------------------------------------------------------------------
    def _is_running(self):
        """控制台此刻是否在跑（拿不到界面时按「没在跑」处理）."""
        try:
            return bool(_gui().is_running())
        except Exception:
            return False

    def _run_current(self):
        """``Ctrl+Enter`` / 运行按钮 / 右键「运行」：跑当前选中的那个."""
        path = self._current_path()
        if path is None:
            self._status('请先在列表里选一个示例，再点「运行」。', 5000)
            return
        self._run(path)

    def console_exec(self):
        """**运行当前选中的 demo** —— 「操作 → 运行」约定的同名接口.

        ⚠️ 2026-11-10 之后本控件住在右侧栏，``main.py`` 的「操作 → 运行」只探测
        **顶部当前页**，所以它**不会**再调到本方法；保留它是为了：
        ① 历史脚本 / 外部代码仍可 ``gui.get_widget(...).console_exec()``；
        ② ``CodeEdit`` 等控件沿用同一个命名约定。
        签名必须保持 ``()``（无参）。
        """
        self._run_current()

    def _run(self, path):
        """由本页发起一次运行：**先记账，再交给控制台**.

        ⚠️ 顺序不能反：任务体一开始就把 ``__file__`` 写进 ``app_data.space``，
        :meth:`_poll_running` 下一拍就会看到这个跳变 —— 先记账才能把基线更新掉。

        ⚠️ **先判 ``is_running()``**：控制台是单槽位，忙时 ``start_func`` 直接把请求
        丢掉、只响一声。不判的话用户看到的是「点了没反应」。

        ⚠️ **用 ``gui.start(func, post_task=...)`` 而不是 ``gui.exec_file``**：只有前者
        能挂 ``post_task``，按钮恢复通常靠它；但 ``post_task`` **不保证执行**
        （普通异常通常执行，``SystemExit`` 等 BaseException / 忙时丢弃 / 强杀等不会），
        详见 ``Console.start_func``。
        """
        if not isinstance(path, str) or not os.path.isfile(path):
            return
        if self._is_running():
            self._status('控制台正在执行其它任务，请等它结束后再运行。', 5000)
            self._set_running(True)  # 让按钮如实反映「控制台正忙」
            return
        try:
            self._remember_run(path)
        except Exception as err:  # 记账失败不该挡住运行本身
            print(err)
        if self.__show_recent:
            self._rebuild()  # 最近一组变了：当场把它挪到最上面
        self._set_running(True)
        try:
            _gui().start(
                _make_runner(path),
                text_beg=f'Start: {path}',
                text_end='Done',
                file=path,
                name='__main__',
                post_task=self._on_run_done)
        except Exception as err:
            print(err)
            self._set_running(self._is_running())

    def _on_run_done(self):
        """任务结束（**GUI 线程**，异常也会走到这里）：把运行按钮恢复原样.

        ⚠️ 这是「按钮不会永远停在运行中…」的唯一保障。用绑定方法，
        Qt 会在控件销毁时自动断连（lambda 不会，见 ``widgets/AGENTS.md``）。
        """
        try:
            self._set_running(self._is_running())
            if self.__show_recent:
                self._rebuild()  # 最近运行可能因为「刚跑过」换了一组
        except RuntimeError:  # 控件已销毁（迟到信号）
            pass

    def _remember_run(self, path):
        """把 ``path`` 记成「刚运行过」，并同步 :attr:`__recent_paths` 这个基线.

        ⚠️ 基线按**记录文件里的前 :data:`RECENT_SHOWN` 条**算，与
        :meth:`_poll_running` 用同一个口径。
        """
        mark_run(path)
        self.__recent_paths = self._recent_head()

    @staticmethod
    def _recent_head():
        """「最近运行」记录的前 :data:`RECENT_SHOWN` 条（规整后的路径，去重保序）."""
        keys = []
        for old in load_recent():
            try:
                k = _path_key(old)
            except Exception:
                continue
            if k not in keys:
                keys.append(k)
        return keys[:RECENT_SHOWN]

    def _poll_running(self):
        """每秒看一眼：控制台是不是**刚刚**开始跑一个示例目录下的 demo.

        判据是**状态跳变**（上一拍没在跑 → 这一拍在跑），所以同一个 demo 跑两次也
        会各记一次；长任务跑到一半切回本页不会重复记。

        ⚠️ 只认 ``app_data.space['__file__']`` **在示例目录下**的运行。

        ⚠️ 这个方法**绝不能抛异常**：它在 GUI 线程的计时器里，抛出去就会刷屏。
        """
        running = self._is_running()
        try:
            self._set_running(running)
        except Exception:  # 控件正在析构：忽略
            pass
        was = self.__was_running
        self.__was_running = running
        if not running or was:
            return  # 没在跑、或者上一拍就在跑（不是新发起的）
        try:
            path = self._current_running_file()
            if path is None:
                return
            mark_run(path)
            keys = self._recent_head()
            if keys == self.__recent_paths:
                return  # 记录没有变化：不重建、不重绘
            self.__recent_paths = keys
            if self.__show_recent and self.__loaded:
                self._rebuild()
        except Exception as err:  # 轮询绝不能把界面拖垮
            print(f'Error (when record recent demo): {err}')

    def _current_running_file(self):
        """取「控制台此刻在跑的那个文件」的绝对路径；不在示例目录下时返回 ``None``.

        ``__file__`` 由 ``Console.start_func`` 写进 ``app_data.space``；先在
        ``app_data`` 里找，拿不到再退回 ``sys.modules['__main__'].__file__``。
        """
        from zmlx.system import app_data

        path = app_data.space.get('__file__')
        if not isinstance(path, str) or len(path) == 0:
            import sys

            path = getattr(sys.modules.get('__main__'), '__file__', None)
        if not isinstance(path, str) or len(path) == 0:
            return None
        if not os.path.isfile(path):
            return None
        folder = self._demo_folder
        if not isinstance(folder, str) or len(folder) == 0:
            try:
                from zmlx.demos import get_path

                folder = get_path()
            except Exception:
                return None
        try:
            if _path_key(path).startswith(_path_key(folder) + os.sep):
                return path
        except Exception:
            return None
        return None

    def _status(self, text, timeout=0):
        """在状态栏说一句话（拿不到界面就算了）."""
        try:
            _gui().status(text, timeout)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 刷新钩子 / 对外查询（原有方法，签名不变）
    # ------------------------------------------------------------------
    def showEvent(self, event):
        """切到本页时核对一次目录（右侧栏收不到 ``MainWindow.refresh()``）."""
        super(DemoView, self).showEvent(event)
        # 字体可能被全局 QSS 改过：按**当前**字体与宽度重算说明区高度。
        self._relayout_desc()
        self.refresh()
        # 切回本页时也核一次「打开界面」的可用性（示例中心可能刚被启用 / 禁用）。
        self._refresh_view_button(self._current_path())

    def resizeEvent(self, event):
        """宽度变了：决定要不要隐藏「主题」列，并按新宽度重算说明区高度."""
        super(DemoView, self).resizeEvent(event)
        try:
            self.list.setColumnHidden(
                _DemoList.COL_THEME, self.width() < NARROW_THEME_WIDTH)
        except Exception as err:  # 防御性：列还没建好
            print(err)
        self._relayout_desc()

    def refresh_recent(self):
        """重新读一遍「最近运行」记录并重建列表（**只重排缓存，不扫目录**）."""
        if self.__loaded:
            self._rebuild()

    def data_row(self, row_id):
        """取「列表里第 ``row_id`` 项」对应的数据；不是数据项时返回 ``None``.

        Returns:
            list | None: ``[相对路径, 描述, 作者, 绝对路径, 是否高亮]``（五元组）。
        """
        if row_id is None or row_id < 0:
            return None
        try:
            x = self._compose()[row_id]
        except Exception:
            return None
        if not isinstance(x, tuple) or len(x) != 7 or x[0] != 'data':
            return None
        # ⚠️ 只取前五项：``x[6]``（有没有界面）是内部渲染用的，不掺进对外口径。
        return list(x[1:6])

    def get_shown_data(self):
        """返回当前列表里**真正显示着的**数据行（不含分组项，受搜索影响）."""
        return [list(x[1:6]) for x in self._compose() if x[0] == 'data']

    def get_shown_paths(self):
        """返回当前列表里显示的 demo 路径（顺序与列表一致）."""
        return [data[3] for data in self.get_shown_data()]

    def get_recent_paths(self):
        """返回「最近运行」分组里**正显示着**的路径（最近跑的在前）."""
        comp = self._compose()
        if len(comp) == 0:
            return []
        first = comp[0]
        if first[0] != 'group' or not str(first[1]).startswith(
                GROUP_TEXT_RECENT.split('(')[0].strip()):
            return []  # 首个分组不是「最近运行」⇒ 这一组没显示
        out = []
        for x in comp[1:]:
            if x[0] != 'data':
                break  # 到下一个分组行（「全部示例」）为止
            out.append(x[4])
        return out


def _make_runner(path):
    """造一个「在控制台线程里执行 ``path``」的可调用对象.

    ⚠️ 必须在**调用 ``gui.start`` 之前**就把文件内容读出来（在主线程读，几 KB 的
    文件是毫秒级），这样任务体只做 ``exec``，与 ``Console.exec_file`` 的行为一致。
    """
    def run():
        text = read_text(path, encoding='utf-8', default=None)
        if not isinstance(text, str):
            raise RuntimeError(f'读不出文件内容：{path}')
        from zmlx.system import app_data

        exec(text, app_data.space)

    return run


def _gui():
    """取 ``gui`` 缓冲区（延迟导入，避免本模块在导入期就把 Qt 拉满）."""
    from zmlx.ui.gui_buffer import gui

    return gui


def show_demo():
    """显示（或切到）右侧栏的「示例」面板 —— 内置 demo 的浏览器.

    ⚠️ **只通过 ``gui.get_widget`` 打开**：这样标签页只会**一个**，重复调用只是把
    已有页面切到前面；右栏被隐藏时 ``get_widget`` 会自动把它设为可见。

    ⚠️ **本页设 ``gui_restore``**（2026-11-10 按用户要求改；此前刻意不设）：
    ``oper`` 里写 ``gui.show_demo()``，重启后本页自动回来。⚠️ 副作用：用户把右栏隐藏后，
    重启时重放会把右栏重新显示出来 —— 这是用户确认要的行为；右栏宽度仍由
    ``settings.save_console_width`` 记。

    ⚠️ ``oper`` 里用 ``refresh(force=True, show_recent=True)``：``force=True`` 忽略
    ``RESCAN_INTERVAL`` 闸门（刚加了 demo 文件也能马上看到）；``show_recent=True``
    是本页的**显式展开**动作（``showEvent`` 走的普通 ``refresh()`` 不会把分组变出来）。

    ⚠️ 与 ``MainWindow`` 时期一样，**支持用 ``app_data`` 里的 ``show_demo`` 回调覆盖**
    本行为（那里放了可调用对象时就直接调它）。本仓没有任何代码写这个键。
    """
    from zmlx.system import app_data

    f = app_data.get('show_demo')
    if callable(f):
        f()
        return

    def oper(w):
        # ⚠️ 写 ``gui_restore``（2026-11-10 按用户要求）：关闭界面时
        #    ``MainWindow.__save_tabs`` 把这一串存进 ``tab_start_code.json``，
        #    下次启动按原文重放 —— 本页会自己回来。
        w.gui_restore = 'gui.show_demo()'
        w.refresh(force=True, show_recent=True)

    return _gui().get_widget(
        the_type=DemoView,
        caption=DemoView.CAPTION,
        on_top=True,
        position='right',
        oper=oper,
        icon='demo',
        tooltip='内置示例：选一个，看说明，运行 / 打开界面 / 打开代码 / 打开目录',
    )


def test_1():
    """直接运行本文件时的自测：单独开一个**窄**窗口把示例面板跑起来."""
    import sys

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    w = DemoView()
    w.refresh(show_recent=True)  # 自测要把分组那一块也显示出来
    w.resize(300, 720)  # 按右侧栏的窄宽度看，别用 1100
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    test_1()
