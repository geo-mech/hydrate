"""``gui.check_license`` —— 旧的「检查本机授权」命令（**已弃用**，现在只发一条警告）.

⚠️ **本文件 2026-10-31 新建**：原 `MainWindow.check_license` 的方法体搬到这里。

⚠️⚠️ **这是一个已弃用的方法**
-----------------------------

用户 2026-10-05 要求弃用：授权已迁移到 **web 授权**（``zmlx.exts.web_license``，见状态栏
右下角与「设置 → 系统」）。

⚠️ 2026-11-16：它依赖的「旧本机授权」判据（``lic.valid`` / ``License``）已弃用、离线
授权那条路整体退役 —— 本命令**不再检查任何东西**，只剩一条 ``DeprecationWarning``。

⚠️ 它**至今没有任何调用方**（全仓 grep 只有定义处与注释）。保留的唯一理由是
「不破坏外部脚本里可能存在的调用」，所以：

1. **照旧发 ``DeprecationWarning``**（同一句文案，含 2027-10-05 的删除日期）；
2. **照旧不挂菜单、不自动触发**（原先的启动检查与「关于」页里的调用都已移除）；
3. 仍然注册成命令 ``gui.check_license`` —— 它原本靠「主窗口公开方法被自动注册」得来，
   搬走之后必须显式补上，否则外部调用会从「一条弃用警告」变成「找不到命令」，
   那是**更糟**的破坏。

⚠️ **为什么不删掉？** 没人调用 ≠ 没人依赖。外部脚本 / `igg-hydrate-works` 下的项目
可能仍在调；按仓库约定，**弃用要留到声明的删除日期（2027-10-05）**，届时再删。

为什么在 ``setups/`` 而不是别处
------------------------------

它是个**命令**（不是控件、不挂菜单），按 ``setups/AGENTS.md`` §1 的判据：
关掉它，``gui.check_license()`` 就报「找不到命令」—— 那是破坏性的。所以归 **必加载**的
``setups/``，与其它「命令型」装配并列（``open_url.py`` / ``text_in_tab.py``）。

⚠️ 由 ``setups/__init__.py`` 的 ``setup_ui()`` 统一调用（那里是**唯一**的登记点）。

行为契约（2026-11-16 起）
------------------------

1. 发 ``DeprecationWarning``（``stacklevel=2``，指向调用者）；
2. **仅此而已** —— 不再清 ``core`` 日志、不再读授权判据、不再弹红字。

⚠️ 原先那套「读 ``lic.valid``、打印内核日志、用 ``gui.toolbar_warning`` 弹红字」的
逻辑已随离线授权一起删除；``toolbar_warning`` 本身仍在（``MainWindow`` 的静态方法），
只是本命令不再用它。
"""

from zmlx.system import execute_once, warn
from zmlx.ui import gui


def check_license():
    """检查本机授权（**已弃用**；现在只发一条弃用警告，不再检查任何东西）。

    ⚠️ **已弃用**（用户 2026-10-05 要求）：授权已迁移到 web 授权
    （``zmlx.exts.web_license``，见状态栏右下角与「关于」页面）。
    因此它**不再有任何自动触发点**（原先的启动检查与 ``show_about`` 里的调用都已移除），
    保留只是为了不破坏既有调用方。

    ⚠️ 由 ``MainWindow.check_license`` **原样搬来**（2026-10-31）：那段代码靠「主窗口的
    公开方法被自动注册成 ``gui.xxx``」提供命令；方法搬走后那条链断了，所以本文件的
    :func:`setup_ui` 用 ``gui.add_func('check_license', check_license)`` **显式补上**。

    Modified by DeepSeek, 2026-11-16: 判定所依赖的「旧本机授权」已随 ``License``
    退役（离线授权那条路整体删除）—— 本命令**不再检查任何东西**，只剩一条
    ``DeprecationWarning``；``core`` 日志清理与工具栏红字一并删除。
    """
    warn(
        "MainWindow.check_license() is deprecated (will be removed after 2027-10-05), "
        "the license is now checked by the web license "
        "(see zmlx.exts.web_license and the status bar). This method will be removed.",
        DeprecationWarning,
        stacklevel=2,
    )


@execute_once(file=__file__)
def setup_ui():
    """注册命令 ``gui.check_license``（由 ``setups/__init__.py`` 调用）.

    ⚠️ **本文件不挂菜单项、不加任何自动触发点**：它是已弃用的命令，只供外部脚本
    显式调用（调一次就收到一条弃用警告）。别「顺手」把它挂到启动流程或某个页面上 ——
    那正是 2026-10-05 被撤掉的东西。

    ⚠️ 报错文案里的 ``MainWindow.check_license()`` **保持原样**：它是这条弃用警告的
    历史原文，外部若有断言 / 日志匹配，改字会让人对不上。方法已经不在
    ``MainWindow`` 上了，但**警告文案不改**。
    """
    gui.add_func('check_license', check_license)
