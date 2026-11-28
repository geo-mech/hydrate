"""已弃用的模块，请改用 zmlx.geometries.rect_3d_intersection.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.geometries.rect_3d_intersection import print_enable
from zmlx.system import warn

__all__ = [
    "print_enable",
]

_keep = [print_enable]

warn(f'{__name__} will be removed after 2026-12-23', DeprecationWarning,
              stacklevel=2)
