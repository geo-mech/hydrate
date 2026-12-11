# ** name = '开发工具'
# ** desc = '开发 / 调试与诊断入口：「帮助 → 开发」下的命令列表、Action 列表、插件加载日志、系统路径、打开工作路径 / 数据目录 / AppData，以及「显示 → 日历」'
# ** enabled = True
"""开发 / 调试工具（插件）—— 菜单「帮助 → 开发 ▸ …」与「显示 → 日历」.

⚠️ **2026-12-03 由 ``admin_menu`` 拆出**：那个插件把五类东西塞进一个开关
（演示、日常动作、外部链接、调试、小工具），"关掉它我失去什么"说不清。现在按任务拆开：

============================  ==================================================
本插件（``dev_tools``）  调试与诊断
``help_links``        作者主页 / 单位 / 文章 / 新建 Issue（另：设置 → 创建桌面快捷方式）
``zip_files.py``      压缩 / 解压 / 添加时间标签 / 播放图片
============================  ==================================================

**为什么 2026-12-03 起也默认加载**：用户要求「内置插件全部默认打开」。代价是
「帮助 → 开发」里出现 7 个内部名字 —— 但它们收在一个子菜单里，不占「帮助」的一级条目。

条目一览
--------

=====================  ==========================================================
菜单位置                条目（命令）
=====================  ==========================================================
``帮助 → 开发``         命令列表（``gui.print_funcs``）、Action 列表
                       （``gui.print_actions``）、插件加载日志
                       （``gui.print_gui_setup_logs``，日志键仍叫
                       ``gui_setup_logs``）、系统路径
                       （``gui.print_sys_folders``）、打开工作路径（``gui.open_cwd``）、
                       数据目录（``gui.open_opath``）、AppData
``显示``                日历（``gui.show_calendar``）
=====================  ==========================================================

⚠️ **命令名一律沿用 ``admin_menu`` 时期的原文**（``show_calendar`` / ``print_funcs`` /
``open_cwd`` / …）：它们 2026-10-22 起就是 ``gui`` 命令表里的正式名字，外部脚本与
历史标签页（``gui_restore``）按原文调用，改名会让那些入口静默失效。

⚠️ **「插件加载日志」的命令名 / 键名仍带 ``setup``**（``print_gui_setup_logs`` /
``gui_setup_logs``）：那是历史叫法（当年的函数叫 ``run_setup()``，2026-10-23 改名
``load_all()``），**日志内容是插件加载结果**（``Exec File`` / ``Skipped`` / ``Failed``），
与 ``setups/`` 无关。菜单文字 2026-12-03 纠正为「插件加载日志」。

⚠️ **``show_calendar`` 仍然只在本插件启用后才存在**：日历本来就被列为 admin / 调试类
入口，随这个开关走是合理的（``setups/plugin_placeholders.py`` 里保留着它的占位，
所以插件关掉时 ``gui.show_calendar()`` 得到的是"请先启用『开发工具』"，不是
``not found``）。
"""

import os

from zmlx.system import execute_once

#: 菜单图标：base64 内联 SVG（规格同 ``zmlx/ui/data/zml_icons/icons_src/svg/``：
#: 128px 画布、24 单位坐标、圆角底 + 白色图形；``load_icon`` 会预渲染 7 个尺寸）。
_ICON_CALENDAR = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMEVBNUU5Ii8+PHBhdGggZD0iTTcuMiA1LjR2Mi4yTTE2LjggNS40djIuMiIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS41Ii8+PHJlY3QgeD0iNC44IiB5PSI3IiB3aWR0aD0iMTQuNCIgaGVpZ2h0PSIxMS42IiByeD0iMS44IiBzdHJva2U9IiNmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxLjQiLz48cGF0aCBkPSJNNC44IDEwLjZoMTQuNCIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS4zIi8+PHBhdGggZD0iTTguNiAxMy4yaDEuOE0xMy42IDEzLjJoMS44TTguNiAxNmgxLjhNMTMuNiAxNmgxLjgiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuMyIvPjwvZz48L3N2Zz4='
_ICON_DATABASE = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjRjU5RTBCIi8+PGVsbGlwc2UgY3g9IjEyIiBjeT0iNy40IiByeD0iNiIgcnk9IjIuNSIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS40Ii8+PHBhdGggZD0iTTYgNy40djguOGMwIDEuNCAyLjcgMi41IDYgMi41czYtMS4xIDYtMi41VjcuNCIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS40Ii8+PHBhdGggZD0iTTYgMTJjMCAxLjQgMi43IDIuNSA2IDIuNXM2LTEuMSA2LTIuNSIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS4yIi8+PC9nPjwvc3ZnPg=='
_ICON_FOLDER = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjRjU5RTBCIi8+PHBhdGggZD0iTTUuMiA4aDRsMS40IDEuOGg3LjhhMS40IDEuNCAwIDAgMSAxLjQgMS40djUuNmExLjQgMS40IDAgMCAxLTEuNCAxLjRINS4yQTEuNCAxLjQgMCAwIDEgMy44IDE2LjhWOS40QTEuNCAxLjQgMCAwIDEgNS4yIDh6IiBzdHJva2U9IiNmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxLjQiLz48L2c+PC9zdmc+'
_ICON_LOG = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMzM0MTU1Ii8+PHJlY3QgeD0iNS42IiB5PSI1IiB3aWR0aD0iMTAuMiIgaGVpZ2h0PSIxNCIgcng9IjEuNiIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS40Ii8+PHBhdGggZD0iTTguMiA4LjhoNU04LjIgMTEuNmg1TTguMiAxNC40aDMiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuMiIvPjxwYXRoIGQ9Ik0xNS44IDguNmgyLjZ2MTAuMiIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS4yIiBvcGFjaXR5PSIuNyIvPjwvZz48L3N2Zz4='
_ICON_TABS = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMzM0MTU1Ii8+PHJlY3QgeD0iNS40IiB5PSI2LjIiIHdpZHRoPSIxMC40IiBoZWlnaHQ9IjguNCIgcng9IjEuNSIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS40Ii8+PHBhdGggZD0iTTggOWg1TTggMTEuNGgzLjQiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuMiIvPjxwYXRoIGQ9Ik05LjIgMThoOS40YTEuNiAxLjYgMCAwIDAgMS42LTEuNlY4LjYiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuNCIvPjwvZz48L3N2Zz4='



def show_calendar():
    """显示一个「日历」标签页（就是 Qt 自带的 ``QCalendarWidget``）.

    ⚠️ **命令名不能改**：历史标签页的 ``gui_restore`` 里存着 ``gui.show_calendar()``，
    重启时按原文重放。⚠️ 本插件 2026-12-03 起默认加载；若用户把它关掉，这个命令
    由 ``setups/plugin_placeholders.py`` 的占位兜底（只打印一句提示）。

    ⚠️ 只通过 ``gui.get_widget`` 打开 —— 标签页只会一个，重复调用只是切到前面。

    Created by DeepSeek, 2026-10-22: 由 ``MainWindow.show_calendar`` 搬入
        ``plugins/admin_menu.py``，命令名与行为不变。
    Modified by DeepSeek, 2026-12-03: 随 ``admin_menu`` 拆分搬进 ``plugins/dev_tools.py``
        （实现未改，只是换了家与插件显示名）。
    """
    from zmlx.ui import gui
    from zmlx.ui.pyqt import QtWidgets

    def oper(w):
        w.gui_restore = 'gui.show_calendar()'

    gui.get_widget(
        the_type=QtWidgets.QCalendarWidget, caption='日历', on_top=True, oper=oper)


@execute_once(file=__file__)
def setup_ui():
    """把这批开发 / 调试入口挂上（插件被执行时调一次）.

    ⚠️ **必须自己调 ``setup_ui()``**（文件末尾的 ``__zml_plugin__`` 分支）——
    插件机制只 ``exec`` 本文件，没有谁会替它调。

    ⚠️ **菜单路径必须与 ``main.py`` / ``setups`` 逐字一致**（``'帮助'`` / ``'显示'`` /
    ``'开发'``）：``get_menu`` 按标题查找、缺则新建，写错就会出现两个同名菜单。

    Modified by DeepSeek, 2026-12-03: 由 ``plugins/admin_menu.py`` 拆出（原文件删除）。
        只保留**调试 / 诊断**那一类；外部链接与日常动作分别去了 ``help_links`` /
        ``zip_files``。菜单从「帮助 → 显示」改为「帮助 → 开发」，AppData 等目录类
        条目一并收进同一个子菜单。
    """
    from zmlx.algs import startfile
    from zmlx.system import app_data
    from zmlx.ui import gui

    # ⚠️ ``show_calendar`` 原来靠 ``MainWindow`` 的「所有公开方法自动注册」当上
    #    ``gui.show_calendar``；方法搬走后必须显式注册，否则菜单项点了会报
    #    ``gui function <show_calendar> not found``。
    gui.add_func('show_calendar', show_calendar)

    def not_running():
        return not gui.is_running()

    def print_funcs():
        """命令列表：优先打开「帮助 → 开发 → GUI 接口」那一页，没有就退化成表格."""
        if gui.get_func('show_api_doc') is None:
            gui.show_string_table(list(gui.list_all()), '命令列表')
        else:
            gui.show_api_doc()

    def print_actions():
        names = gui.list_actions()
        names.sort()
        gui.show_string_table(names, 'Action列表')

    def print_gui_setup_logs():
        logs = app_data.get('gui_setup_logs')
        gui.show_string_table(logs, 'gui_setup_logs', 1)

    def print_sys_folders():
        from zmlx.algs.sys import listdir
        paths = listdir(app_data.get_paths())
        gui.show_string_table(paths, '系统路径', 1)

    def open_cwd():
        print(f'当前工作路径：\n{os.getcwd()}\n')
        startfile(os.getcwd())

    def open_opath():
        from zmlx.io import opath
        print(f'数据目录：\n{opath()}\n')
        startfile(opath())

    # ⚠️ 命令名沿用 ``admin_menu`` 时期的原文（外部脚本可能按名字调用）
    for name, func in [
        ('print_funcs', print_funcs),
        ('print_actions', print_actions),
        ('print_gui_setup_logs', print_gui_setup_logs),
        ('print_sys_folders', print_sys_folders),
        ('open_cwd', open_cwd),
        ('open_opath', open_opath),
    ]:
        gui.add_func(name, func)

    menu = ['帮助', '开发']

    gui.add_action(
        menu=menu, name='print_funcs', text='命令列表', icon='console',
        tooltip='列出全部 gui 命令（有「GUI 接口」页时直接打开它）',
        slot=lambda: gui.print_funcs(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='print_actions', text='Action 列表', icon=_ICON_TABS,
        tooltip='列出全部菜单动作（按名字排序）',
        slot=lambda: gui.print_actions(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='print_gui_setup_logs', text='插件加载日志', icon=_ICON_LOG,
        tooltip='查看本次启动时每个插件的加载结果（执行 / 跳过 / 失败）',
        slot=lambda: gui.print_gui_setup_logs(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='print_sys_folders', text='系统路径', icon=_ICON_FOLDER,
        tooltip='列出 app_data 用到的全部系统路径',
        slot=lambda: gui.print_sys_folders(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='open_cwd', text='打开工作路径', icon='open',
        tooltip='在系统文件管理器里打开当前工作路径',
        slot=lambda: gui.open_cwd(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='open_opath', text='数据目录', icon=_ICON_DATABASE,
        tooltip='在系统文件管理器里打开 zmlx 的数据目录',
        slot=lambda: gui.open_opath(),
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='open_app_data', text='AppData', icon='app',
        tooltip='在系统文件管理器里打开本程序的 AppData 目录',
        slot=lambda: startfile(app_data.root()),
        is_enabled=not_running,
        overwrite=False,
    )

    # ⚠️ 日历挂在「显示」下：它是**一个页面**，与「控制台 / 变量 / 耗时」同类，
    #    不是开发工具的一部分 —— 只是它的开关跟着本插件走（它原本就在 admin 里）。
    gui.add_action(
        menu='显示', name='calendar', text='日历', icon=_ICON_CALENDAR,
        tooltip='打开一个日历页面',
        slot=lambda: gui.show_calendar(),
        overwrite=False,
    )


# ⚠️ 插件路径：由 load_all exec 执行，**没人会替我们调 setup_ui()**，所以本文件
#    把调用写在**模块顶层**（``setups/*.py`` 则由 ``setups/__init__.py``
#    统一调用 —— 这是两者唯一的区别）。插件机制执行时 ``__name__`` 是
#    ``'__zml_plugin__'``；直接 ``python dev_tools.py`` 时才是 ``'__main__'``。
if __name__ == '__zml_plugin__':
    setup_ui()
