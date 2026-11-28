"""已弃用的模块，请改用 zmlx.exts.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.exts import get_nearest_cell
from zmlx.system import warn

__all__ = [
    "get_nearest_cell",
]

_keep = [get_nearest_cell]

warn(f'The module {__name__} will be removed after 2027-5-23',
              DeprecationWarning, stacklevel=2)
