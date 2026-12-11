# ** name = '示例中心'
# ** desc = '示例浏览（右侧栏面板）+ 通用参数界面：帮助 → 示例 → 示例中心；含 show_demo_view / has_demo_view'
"""示例中心 — 插件入口（**唯一的装配处**）.

⚠️ **2026-11-10 起默认启用**：原来的「示例浏览」插件（``ui/plugins/demo_menu.py``）
整体并入本包，``demo_view.py`` 是它的右侧栏面板；领域卡片墙 ``view.py`` 删除。
现在本插件就是示例的唯一入口：**面板 + 参数界面**同一个文件夹。

挂这些东西：

================================  =============================================
``gui.show_demo``                 打开 / 切到右侧栏的「示例」面板（主入口）
``gui.show_demo_view(file)``      打开任意 demo 的通用参数界面（没有 ``has_option`` 时只打开脚本）
``gui.demo_plot(file, kernel, ...)`` 在参数界面的标签容器里绘图；界面没打开时退回 ``gui.plot``
``gui.has_demo_view(file)``       判断某个 demo 文件**有没有**参数界面（bool，找不到时为 False）
「帮助 → 示例 → 示例中心」菜单项              给用户点（图标 / 工具栏与原来的「示例浏览」一致）
================================  =============================================

⚠️ **装配只能写在这个文件里**：插件机制 ``exec`` 的只有 ``zml_plugin.py``；它
``import`` 别的模块时 ``__name__`` 不是 ``'__zml_plugin__'``，写在那些模块里的
``if __name__ == '__zml_plugin__'`` 分支**永远不会成立**。所以 ``demo_view.py`` 里不再有
``setup_ui``，注册全部收在这里。

⚠️ **加载期只接线**：``show_demo`` / ``show_demo_view`` 都在函数体内延迟 import
``demo_view``（面板）/ ``demo_param_view``（参数界面）—— 后者会拉 Qt 控件与 ``ParamEdit``，
不该在启动关键路径上执行（``plugins/AGENTS.md`` §0.5）。

⚠️ 参数界面（``demo_param_view.py``）是**通用**的：给一个 demo 文件路径，自动读它的参数表
（``# ** has_option = True`` + 入口函数签名 + 可选 ``Options:`` 段），有
``draw_sketch`` / ``hint`` 就多显示示意图 / 提示。界面只负责「参数 / 示意图 / 脚本」；
从界面运行时 ``plot`` 会被自动重定向到本页（demo 原有的 ``plot(...)`` 不用改），
直接跑脚本时仍画到中间标签页。

Created by DeepSeek, 2026-11-08: 初版.
Modified by DeepSeek, 2026-11-08: 装配参数界面 —— 注册 ``plot_on_current`` 与
    ``cases.register_commands()``（两控制体界面从 ``teaching`` 项目迁入）
Modified by DeepSeek, 2026-11-09: 去掉 ``plot_on_current`` 的注册与 ``plot_service.py``
    —— 参数界面不再接收曲线，结果交回 demo 自己的 ``plot(...)``
Modified by DeepSeek, 2026-11-09: 注册通用命令 ``gui.show_demo_view(file)``；参数界面
    改为 ``demo_param_view.DemoParamView``（一个文件驱动），``cases.py`` 只剩登记表
Modified by DeepSeek, 2026-11-09: 登记表撤掉 ``CASES`` —— 「有没有界面 / 标题 / 图标 / 提示」
    改读 demo 文件自己的 ``# ** has_option`` / ``caption`` / ``icon`` / ``tip``；
    ``cases.py`` 只剩兼容命令名（``COMMANDS``）
Modified by DeepSeek, 2026-11-09: 去掉 ``cases.register_commands()`` 与 ``COMMANDS`` ——
    不再按示例注册 ``gui.show_demo_xxx()``，所有界面统一走 ``gui.show_demo_view(file)``
Modified by DeepSeek, 2026-11-09: 新增命令 ``gui.has_demo_view(file)`` —— 判断某个 demo
    文件有没有参数界面（与 ``show_demo_view`` 配对，供「要不要显示入口按钮」用）
Modified by DeepSeek, 2026-11-10: 按用户要求**默认启用**，并接管原「示例浏览」插件的
    ``gui.show_demo`` 与「帮助 → 示例 → 示例中心」；``demo_view.py`` 从 ``ui/plugins/demo_menu.py``
    搬入，卡片墙 ``view.py`` 删除。
Modified by DeepSeek, 2026-11-11: 删除 ``gui.show_demo_center`` 弃用别名 —— 示例中心是
    新包，旧命令/旧路径一律不留垫片。
Modified by DeepSeek, 2026-11-11: 新增 ``gui.demo_plot(file, kernel, ...)`` —— 参数与
    ``gui.plot`` 相同，多一个 ``demo_file``；找到参数界面时画在它的标签容器里。
    ``demo_param_view.get_demo_view`` 只作为内部查找函数，**不注册成 gui 命令**。
"""

from zmlx.system import execute_once


def show_demo():
    """显示（或切到）右侧栏的「示例」面板（命令 ``gui.show_demo`` 的实现）.

    ⚠️ **延迟 import**：``demo_view.py`` 会拉 Qt 控件；插件加载处在界面启动的关键路径上，
    加载期只该「接线」（``plugins/AGENTS.md`` §0.5）。

    ⚠️ 命令名不能改：``zmlx/__init__.py`` 的 ``python -m zmlx demo``、``readme_browser``
    的 ReadMe 链接、历史标签页的 ``gui_restore`` 都存的是 ``gui.show_demo()``。
    """
    from zmlx.scen.demo_center.demo_view import show_demo as _show

    return _show()


def show_demo_view(file):
    """打开任意 demo 的通用参数界面（命令 ``gui.show_demo_view`` 的实现）.

    Args:
        file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。

    ⚠️ **延迟 import**：``demo_param_view.py`` 会拉 Qt 控件与 ``ParamEdit``。

    ⚠️ **顺带读文件头补图标 / 提示**：``# ** icon`` / ``# ** tip``（只读注释，不 import
    demo）。重启后 ``gui_restore`` 重放的就是**这一条命令**（只存了 ``file``），靠它把
    标签页图标 / 提示恢复成和面板「打开界面」按钮一致。
    """
    from zmlx.scen.demo_center import cases
    from zmlx.scen.demo_center.demo_param_view import show_demo_view as _show

    entry = cases.get_case_of_file(file) or {}
    return _show(file, icon=entry.get('icon'), tooltip=entry.get('tip'))


def demo_plot(demo_file, kernel, *args, **kwargs):
    """在 demo 参数界面的标签容器里绘图（命令 ``gui.demo_plot`` 的实现）.

    参数与 ``gui.plot`` 基本一致，只是多一个 ``demo_file``：先查找已打开的参数界面，
    找到就调它所在标签容器的 ``plot``，没找到则退回 ``gui.plot``。

    Args:
        demo_file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。
        kernel: 绘图回调 ``kernel(figure, *args, **kwargs)``。
        *args: 传给 ``kernel`` 的位置参数。
        **kwargs: 与 ``gui.plot`` 相同（caption / clear / tight_layout / ...）。

    Returns:
        None

    ⚠️ **延迟 import**：``demo_param_view.py`` 会拉 Qt 控件，不在插件加载期 import。
    """
    from zmlx.scen.demo_center.demo_param_view import demo_plot as _plot

    return _plot(demo_file, kernel, *args, **kwargs)


def has_demo_view(file):
    """判断一个 demo 文件**有没有参数界面**（命令 ``gui.has_demo_view`` 的实现）.

    与 :func:`show_demo_view` 配对：先问一句「这个文件支持自定义界面吗」，再决定要不要
    显示「打开界面」按钮 / 要不要调 ``show_demo_view``。

    Args:
        file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。

    Returns:
        bool: 文件存在**且**顶部声明了 ``# ** has_option = True`` 时为 ``True``；
        找不到文件、名字不唯一、或者不是字符串时一律 ``False``（**不抛异常**）。

    ⚠️ **延迟 import 且不 import demo**：``cases`` 只用 ``code_config`` 读注释，所以这个
    判断很轻（毫秒级），可以在列表构建 / 批量扫描里逐个调用；真正的 ``import`` 发生在
    ``show_demo_view`` 里。
    """
    from zmlx.scen.demo_center.cases import has_view_of_file

    return has_view_of_file(file)


@execute_once(file=__file__)
def setup_ui():
    """注册命令与菜单项（插件被加载时跑一次）.

    ⚠️ **保持「帮助 → 示例 → 示例中心」一级**（2026-12-03 一度被收进「「帮助 → 示例 → 示例中心」（旧路径）」，
    同日改回）：它是示例的**唯一主入口**（还带工具栏按钮），加一层子菜单等于每次多一次
    点击。子菜单只留给「并列、没有主次」的条目（如「文档」「彩蛋」）。

    Modified by DeepSeek, 2026-12-03: 曾改为「「帮助 → 示例 → 示例中心」（旧路径）」，同日**改回**
        「帮助 → 示例 → 示例中心」（理由见上）。``name='demo'``、命令名、工具栏按钮与
        ``is_visible``（``HIDE_DEMO_MENU``）全程未变。
    """
    from zmlx.system import app_data
    from zmlx.ui import gui

    gui.add_func('show_demo', show_demo)
    gui.add_func('show_demo_view', show_demo_view)
    gui.add_func('demo_plot', demo_plot)
    gui.add_func('has_demo_view', has_demo_view)
    gui.mark_direct('has_demo_view')
    # ⚠️ 不再注册 ``plot_on_current``：要画进参数界面请用 ``gui.demo_plot``；
    #    普通 ``plot(...)`` 仍画到中间标签页（见 demo_param_view.py 的模块文档）。
    # ⚠️ 也不按示例注册 ``gui.show_demo_xxx()`` 命令：所有界面走 ``show_demo_view(file)``。

    gui.add_action(
        menu=['帮助', '示例'],
        name='demo',
        icon='demo',
        tooltip=None,
        text='示例中心',
        slot=show_demo,
        on_toolbar=True,
        is_enabled=None,
        # ⚠️ 原样保留「可用 HIDE_DEMO_MENU 隐藏这一项」的行为。⚠️ 这是
        #    **is_visible**，不是「禁用」—— 想让插件整体不加载，请在
        #    「设置 → 插件」里关掉本插件。
        is_visible=lambda: not app_data.get('HIDE_DEMO_MENU', False),
    )


if __name__ == '__zml_plugin__':
    # 插件机制执行时 ``__name__`` 是 ``'__zml_plugin__'``：只注册，不开窗口。
    setup_ui()


if __name__ == '__main__':
    # ⚠️ 用独立的 ``if`` 而不是 ``elif``：两种运行方式的判断互不相干。
    from zmlx.ui import gui

    if gui.exists():
        setup_ui()
        show_demo()
    else:
        def _main():
            """无界面启动时先装配、再开页面（``gui.execute`` 里跑）."""
            setup_ui()
            show_demo()

        gui.execute(_main, close_after_done=False)
