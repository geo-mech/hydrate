"""已弃用的模块，请改用 zmlx.geometry.point.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.geometry.point import point_distance
from zmlx.system import warn

__all__ = ['point_distance']


warn(f'The module {__name__} will be removed after 2026-4-15',
              DeprecationWarning, stacklevel=2)
