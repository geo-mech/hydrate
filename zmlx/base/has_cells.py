"""已弃用的模块，请改用 zmlx.exts.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.exts import get_cell_mask
from zmlx.system import warn

__all__ = [
    "get_cell_mask",
]

_keep = [get_cell_mask]


warn(f'{__name__} will be removed after 2027-5-17', DeprecationWarning, stacklevel=2)
