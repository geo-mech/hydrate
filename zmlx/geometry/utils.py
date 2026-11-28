"""已弃用的模块，请改用 zmlx.geometry.base.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.geometry.base import (
    get_angle,
    get_center,
    get_norm,
    get_seg_angle,
    point_distance,
    seg_intersection,
    seg_point_distance,
    triangle_area,
)
from zmlx.system import warn

__all__ = [
    "get_angle",
    "get_center",
    "get_norm",
    "get_seg_angle",
    "point_distance",
    "seg_intersection",
    "seg_point_distance",
    "triangle_area",
    "warn",
]

_ = [get_angle]


warn(f'The module {__name__} will be removed after 2026-5-17',
              DeprecationWarning, stacklevel=2)
