"""已弃用的模块，请改用 zmlx.kr.base.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.kr.base import Interp1, create_fracture_kr, create_kr, create_krf, linspace
from zmlx.system import warn

__all__ = [
    "Interp1",
    "create_fracture_kr",
    "create_kr",
    "create_krf",
    "linspace",
    "warn",
]

_ = [create_kr]


warn(f'The module {__name__} will be removed after 2026-5-17',
              DeprecationWarning, stacklevel=2)
