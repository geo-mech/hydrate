"""每个 demo 的界面配置（spec），目录结构与 ``zmlx/demos`` 镜像.

一个文件对应一个 demo：``specs/flow_1ph/two_cells.py`` ↔
``demos/flow_1ph/two_cells.py``。**spec 存在 = 该 demo 有参数界面**——这里不放任何
集中登记表，加 / 删界面就是加 / 删一个文件。

写法规格见 ``zmlx/scen/demo_center/AGENTS.md``；加载逻辑见 ``spec.py``。

⚠️ 每个子目录都要有 ``__init__.py``（spec 按模块路径 import）。
"""
