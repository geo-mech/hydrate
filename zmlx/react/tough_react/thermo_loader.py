"""旧模块名（兼容层，**已弃用**）：``tough_react.thermo_loader`` -> :mod:`zmlx.reactions.tough_react.thermo_loader`.

⚠️ **本模块只是一层转发**，真正的实现全在 ``zmlx/reactions/tough_react/thermo_loader.py`` 里 ——
本文件除了下面那几行 import / 别名不该再有任何内容。

⚠️⚠️ **本转发层将于 2027-10-16 删除**（2026-10-16 起弃用，保留一年）。导入本模块时
会发出 :class:`DeprecationWarning`。**新代码请写** ``from zmlx.reactions.tough_react.thermo_loader import ...``。

为什么留着而不删
----------------

2026-10-16 把包名由 ``zmlx.react`` 改为 ``zmlx.reactions`` —— 与 ``algs`` / ``utils`` /
``fluids`` / ``ui.widgets`` 统一用**复数**目录名（本包装的是一堆**反应**定义，复数才贴切）。

但 ``from zmlx.react.tough_react.thermo_loader import ...`` 这条路径仍被三类来源用着，故留一年过渡：
① 外部脚本与用户在控制台敲的命令；② 历史脚本 / 笔记里的 import；③ 更早的兼容层。

⚠️ 完整的兼容策略见 ``zmlx/react/__init__.py``。

Modified by DeepSeek, 2026-10-16

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.system import warn

warn(
    '``zmlx.react.tough_react.thermo_loader`` 已弃用（2026-10-16）：请改用 '
    '``zmlx.reactions.tough_react.thermo_loader``；本转发层将于 **2027-10-16** 删除。',
    DeprecationWarning,
    stacklevel=2,
)

from zmlx.reactions.tough_react.thermo_loader import (
    T_C,
    T_K,
    K_query,
    K_vals,
    Kv,
    T_query,
    Tc,
    f,
    i,
    intercept,
    invT,
    k,
    k_norm,
    kn,
    line,
    lines,
    lnK,
    lnK_query,
    lnKv,
    log10K,
    log10K_values,
    m,
    n,
    name_line,
    names,
    nums,
    parts,
    reactants,
    slope,
    species,
    species_tokens,
    target_block,
    tokens,
)

__all__ = [
    "K_query",
    "K_vals",
    "Kv",
    "T_C",
    "T_K",
    "T_query",
    "Tc",
    "f",
    "i",
    "intercept",
    "invT",
    "k",
    "k_norm",
    "kn",
    "line",
    "lines",
    "lnK",
    "lnK_query",
    "lnKv",
    "log10K",
    "log10K_values",
    "m",
    "n",
    "name_line",
    "names",
    "nums",
    "parts",
    "reactants",
    "slope",
    "species",
    "species_tokens",
    "target_block",
    "tokens",
    "warn",
]
