"""已弃用的模块，请改用 zmlx.algs.vec.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.algs.vec import Vector
from zmlx.system import warn

__all__ = [
    "Vector",
]

_keep = [Vector]


warn(f'{__name__} will be removed after 2027-5-17', DeprecationWarning, stacklevel=2)
