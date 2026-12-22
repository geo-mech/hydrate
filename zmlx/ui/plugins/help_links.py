# ** name = '相关链接'
# ** desc = '「帮助 → 链接」下的外部链接（项目主页 / 中科院 / 已发表文章 / 新建 Issue），以及「设置 → 创建桌面快捷方式」'
# ** enabled = True
"""相关链接（插件，**默认加载**）—— 菜单「帮助 → 链接 ▸ …」.

⚠️ **2026-12-03 由 ``admin_menu`` 拆出**：那一批里「外部链接」与「调试工具」是两类东西，
却被绑在同一个默认不加载的开关上 —— 结果是普通用户开箱看不到「主页 / 新建 Issue」。
现在按任务拆开：本插件默认加载（这些链接多数用户会想有），调试工具去 ``dev_tools``。

=====================  ==========================================================
菜单位置                条目
=====================  ==========================================================
``帮助 → 链接``         项目主页 · 中科院地质地球所 · 已发表文章 · 新建 Issue
``设置``                创建桌面快捷方式
                       （**动作**，不是链接；2026-12-03 从「帮助」一级移到「设置」——
                       它做的是桌面集成，与「设置 → 路径」同类；放「文件」会落到
                       「退出」之后，见该插件第 100 行附近的说明）
=====================  ==========================================================

⚠️ **菜单叫「链接」、插件显示名叫「相关链接」**（2026-12-03 定）：

- **菜单**里只写「链接」 —— 它在「帮助」之下，上下文已经说明"链接到哪"，
  「相关」是废话；
- **插件列表**里叫「相关链接」 —— 那一列是**独立显示**的，只写「链接」看不出指向；
- 名字**不叫「关于作者」**：四个条目里只有「中科院」「已发表文章」是关于作者的，
  「主页」是**项目**主页、「新建 Issue」是**给项目提 issue**。共同点是「打开外部网站」。

⚠️ **``is_enabled=not_running`` 保持原样**：这些动作会打开外部程序 / 网页，仿真跑起来时
点它们只会排队，不如置灰。

⚠️ **链接实现统一走 ``zmlx.ui.alg.open_*``**：``setups/about.py`` 的右键菜单用的也是
同一套（2026-12-03 起；此前那边是写死的 URL，与本文件是两份实现）。
"""

import os

from zmlx.system import execute_once


@execute_once(file=__file__)
def setup_ui():
    """挂「帮助 → 链接」子菜单与「设置 → 创建桌面快捷方式」（插件被执行时调一次）.

    ⚠️ **菜单路径必须与 ``main.py`` / ``setups`` 逐字一致**（``'帮助'`` / ``'链接'``）：
    ``get_menu`` 按标题查找、缺则新建，写错就会出现两个同名菜单。

    ⚠️ 子菜单「链接」由本插件**自己建**（不是 ``setups`` 的锚点）：它只在
    本插件启用时才该出现，且没有别的插件往里填条目 —— 与「用户 / 文档 / 示例 / 彩蛋」
    那四个需要统一排序的锚点不同。

    Created by DeepSeek, 2026-12-03: 由 ``plugins/admin_menu.py`` 拆出（原文件删除）。
        动作名（``homepage`` / ``iggcas`` / ``papers`` / ``new_issue`` / ``create_lnk``）
        与实现来源（``zmlx.ui.alg.open_*`` / ``zmlx.algs.sys.create_ui_lnk_on_desktop``）
        都沿用原插件。
    """
    from zmlx.algs.sys import create_ui_lnk_on_desktop
    from zmlx.ui import gui
    from zmlx.ui.alg import (
        open_gitee_geomech_hydrate,
        open_iggcas,
        open_my_publications,
        open_new_issue,
    )

    def not_running():
        return not gui.is_running()

    menu = ['帮助', '链接']

    gui.add_action(
        menu=menu, name='homepage', text='主页',
        icon='home',
        tooltip='在浏览器中打开 IGG-Hydrate（Gitee）主页',
        slot=open_gitee_geomech_hydrate,
        is_enabled=not_running,
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='iggcas', text='中科院地质地球所',
        icon='iggcas',
        tooltip='在浏览器中打开中科院地质与地球物理研究所主页',
        slot=open_iggcas,
        is_enabled=not_running,
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='papers', text='已发表文章', icon='web',
        tooltip='在浏览器中打开作者的已发表文章列表',
        slot=open_my_publications,
        is_enabled=not_running,
        overwrite=False,
    )

    gui.add_action(
        menu=menu, name='new_issue', text='新建 Issue',
        icon='issues',
        tooltip='在 Gitee 上给本项目提一个 Issue',
        slot=open_new_issue,
        is_enabled=not_running,
        overwrite=False,
    )

    # ⚠️ 这一项是**动作**而不是链接，所以不塞进「链接」。
    #    2026-12-03 从「帮助」一级移到「设置」：它做的是「桌面集成」（建一个 .lnk），
    #    与「设置 → 路径」同类；**不放「文件」** —— 「文件」收的是工作目录里的数据文件，
    #    而且插件只能往菜单末尾追加，会落到「退出」之后。
    def create_ui_lnk():
        from zmlx import get_path

        icon = get_path("..", "tools", "app.ico")
        if not os.path.isfile(icon):
            icon = None

        create_ui_lnk_on_desktop(icon=icon)

    gui.add_action(
        menu='设置', name='create_lnk', text='创建桌面快捷方式', icon='app',
        tooltip='在当前用户的桌面创建一个启动本程序的快捷方式',
        slot=create_ui_lnk,
        overwrite=False,
    )


# ⚠️ 插件路径：由 load_all exec 执行，**没人会替我们调 setup_ui()**，所以本文件
#    把调用写在**模块顶层**（``setups/*.py`` 则由 ``setups/__init__.py``
#    统一调用 —— 这是两者唯一的区别）。
if __name__ == '__zml_plugin__':
    setup_ui()
