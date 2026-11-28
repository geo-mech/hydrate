"""旧模块名（兼容层，**已弃用**）：``dfn_v3`` -> :mod:`zmlx.geometries.dfn_v3`.

⚠️ **本模块只是一层转发**，真正的实现全在 ``zmlx/geometries/dfn_v3.py`` 里 ——
本文件除了下面那几行 import / 别名不该再有任何内容。

⚠️⚠️ **本转发层将于 2027-10-16 删除**（2026-10-16 起弃用，保留一年）。导入本模块时
会发出 :class:`DeprecationWarning`。**新代码请写** ``from zmlx.geometries.dfn_v3 import ...``。

为什么留着而不删
----------------

2026-10-16 把包名由 ``zmlx.geometry`` 改为 ``zmlx.geometries`` —— 与 ``algs`` / ``utils`` /
``fluids`` / ``reactions`` / ``ui.widgets`` 统一用**复数**目录名。

但 ``from zmlx.geometry.dfn_v3 import ...`` 这条路径仍被三类来源用着，故留一年过渡：
① 外部脚本与用户在控制台敲的命令；② 历史脚本 / 笔记里的 import；③ 更早的兼容层
（本包内那 10 个改名之前就已弃用的垫片，它们**原地保留**、不搬进新包）。

⚠️ 完整的兼容策略见 ``zmlx/geometry/__init__.py``。

Modified by DeepSeek, 2026-10-16

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.system import warn

warn(
    '``zmlx.geometry.dfn_v3`` 已弃用（2026-10-16）：请改用 '
    '``zmlx.geometries.dfn_v3``；本转发层将于 **2027-10-16** 删除。',
    DeprecationWarning,
    stacklevel=2,
)

from zmlx.geometries.dfn_v3 import (
    create_demo,
    create_fractures,
    create_links,
    dfn_v3,
    from_segs,
    remove_small,
    save_c14,
    test_1,
    to_rc3,
)

__all__ = [
    "create_demo",
    "create_fractures",
    "create_links",
    "dfn_v3",
    "from_segs",
    "remove_small",
    "save_c14",
    "test_1",
    "to_rc3",
    "warn",
]
