"""
界面模块。

界面将逐步转为按需维护，优先处理影响建模、运行和查看结果的问题。
项目将把更多精力投入储层物理模型、多场耦合算法和数值验证。

在外部使用的时候，任何情况下，不要从此包的子模块中导入任何内容。所有允许被外部使用的内容
已经在此__init__中给定了。

Modified by Codex, 2026-12-20: 说明按需维护的范围和项目后续投入方向。
"""

from zmlx.system import SelfPath
from zmlx.ui.gui_buffer import (
    add_action,
    break_point,
    gui,
    gui_exec,
    information,
    open_gui,
    open_gui_without_setup,
    plot,
    progress,
    question,
    show_attrs,
)

get_path = SelfPath(__file__)

if __name__ == "__main__":
    print(get_path())
