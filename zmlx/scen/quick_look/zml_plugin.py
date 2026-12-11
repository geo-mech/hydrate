# ** name = 'Quick Look 快速评估'
# ** desc = '2D 单相流压力的快速评估工具：注册「帮助 → 示例 → Quick Look 快速评估」入口'
# ** enabled = True
"""Quick Look 快速评估 — GUI 集成入口.

仿照 scen/frac/zml_plugin.py 的模式：
  示例 > Quick Look 快速评估 → 打开评估控件

⚠️ **2026-12-03 去掉了「帮助 → 加载」这一层**：插件被执行时菜单就该**当场出现**
（与 ``admin_menu`` / ``vtk_view`` / ``zip_files`` 2026-10-18 的处理一致）——
它原先要先点一次「加载」才出入口，与「插件 = 开着的功能」自相矛盾。
本插件 2026-12-03 起默认加载，入口在「帮助 → 示例 → Quick Look 快速评估」。
"""

from zmlx.system import execute_once
from zmlx.ui import gui

#: 菜单图标：base64 内联 SVG（规格同 ``zmlx/ui/data/zml_icons/icons_src/svg/``：
#: 128px 画布、24 单位坐标、圆角底 + 白色图形；``load_icon`` 会预渲染 7 个尺寸）。
_ICON_GAUGE = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMTBCOTgxIi8+PHBhdGggZD0iTTUuNiAxNi40YTcgNyAwIDEgMSAxMi44IDAiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuNSIvPjxwYXRoIGQ9Ik0xMiAxMy4ybDMuMi0zIiBzdHJva2U9IiNmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxLjciLz48Y2lyY2xlIGN4PSIxMiIgY3k9IjEzLjQiIHI9IjEuMyIgZmlsbD0iI2ZmZiIvPjwvZz48L3N2Zz4='


def open_the_widget():
    from zmlx.scen.quick_look._widget import QuickLookWidget
    gui.get_widget(
        the_type=QuickLookWidget,
        caption='Quick Look 快速评估',
        icon='matplotlib',
        tooltip='2D 单相流压力快速评估工具',
    )


@execute_once(file=__file__)
def main():
    """挂「帮助 → 示例 → Quick Look 快速评估」这一项（插件执行时跑一次）.

    Modified by DeepSeek, 2026-12-03: ``menu`` 从 ``['帮助', '加载']`` 改为
        ``['帮助', '示例']`` —— 去掉遗留的「加载」中间层。
    """
    gui.add_action(
        menu=['帮助', '示例'],
        text='Quick Look 快速评估', icon=_ICON_GAUGE,
        slot=open_the_widget,
    )


if __name__ == '__zml_plugin__':
    # 插件机制执行时 ``__name__`` 是 ``'__zml_plugin__'``：只注册
    # 「帮助 → 示例 → Quick Look 快速评估」这一项，不要开窗口。
    main()

if __name__ == '__main__':
    # ⚠️ 用独立的 ``if`` 而不是 ``elif``：两种运行方式的判断互不相干。
    if gui.exists():
        main()
    else:
        def main_x():
            main()
            open_the_widget()


        gui.execute(main_x, close_after_done=False)
