"""示例中心（**场景侧的插件包**）：示例浏览面板 + 通用参数界面.

⚠️ **2026-11-10 起默认启用**：原来的「示例浏览」插件
（``zmlx/ui/plugins/demo_menu.py``）整体并入本包，``demo_view.py`` 是它的
右侧栏面板；领域卡片墙 ``view.py`` 删除。现在「示例中心」是示例的唯一入口：
**右侧栏面板（挑一个跑 / 看代码）+ 参数界面（调参跑）** 都在同一个文件夹。

⚠️ **包本身不导出任何东西**（与 ``zmlx.scen`` 的约定一致）：这里只有一段说明。
真正会被插件机制执行的是同目录的 ``zml_plugin.py``。

目录内容
--------

====================  ==========================================================
文件                   职责
====================  ==========================================================
``zml_plugin.py``      **插件入口**（唯一装配处）：注册 ``gui.show_demo`` / ``gui.show_demo_view`` /
                       ``gui.demo_plot`` / ``gui.has_demo_view``，
                       挂「帮助 → 示例」；默认启用
``demo_view.py``       ``DemoView``（右侧栏面板）+ ``show_demo()``：列表 / 说明 /
                       运行 / 打开界面 / 打开代码 / 打开目录
``cases.py``           参数界面登记（不 import Qt）：``has_view`` / ``get_case`` 读 demo 文件的
                       ``# ** has_option`` / ``caption`` / ``icon`` / ``tip``
``demo_opts.py``       ``get_demo_opts`` / ``load_demo``：从入口函数签名自动生成参数表 +
                       可选钩子（``draw_sketch`` / ``hint``）
``demo_param_view.py`` ``DemoParamView`` + ``show_demo_view(file)`` / ``get_demo_view(file)``：**通用**参数界面（一个文件驱动）
``param_edit.py``      ``ParamEdit``：**通用参数编辑控件**（定义 dict → 表单 → 值 dict），
                       不绑定算例
``ReadMe.md``          本包的说明（入口、面板交互、参数界面）
``AGENTS.md``          给 demo 作者 / AI 的规范（``has_option`` / ``Options:`` / 钩子）
====================  ==========================================================

「最近运行」记录
----------------

``app_data.temp('demo_recent_files.json')``：面板的「最近运行」分组用；记录由面板
维护（``mark_run`` / ``load_recent`` 也在 ``demo_view.py`` 里）。

参数界面（2026-11-09 起通用）
----------------------------

``demo_param_view.DemoParamView`` 给一个 demo 文件路径就搭出界面：左侧参数表单（``ParamEdit`` 按
``# ** has_option = True`` + 入口函数签名自动生成），右侧「脚本」+（有 ``draw_sketch``
时）「示意图」，底部可选 ``hint`` 提示。从界面点「开始计算」后，界面会把全局 ``plot``
临时重定向到本页，demo 原有的 ``plot(...)`` 自动画进本界面自己的标签页；直接跑脚本时
仍画到中间标签页。入口是面板上的「打开界面」按钮（demo 顶部声明 ``# ** has_option = True`` 就有，
标题 / 图标 / 悬停提示取 ``# ** caption`` / ``icon`` / ``tip``）与命令
``gui.show_demo_view(file)`` —— 不再为每个示例单发一条命令。

2026-11-08 从外部项目 ``igg-hydrate-works/teaching`` 迁入的「两控制体」界面，现已并入
这条通用路径，本包**不依赖** ``teaching``。

``param_edit.py`` 提供**通用参数编辑器** ``ParamEdit``：给它一份「参数定义 dict」就生成
表单，再把用户编辑后的值收成 dict。参数表本身由 ``demo_opts`` 从入口函数的签名 +
docstring **自动生成**（demo 零改动）；``DemoParamView`` 用 ``load_demo`` 一次拿到参数表与
可选钩子。
"""
