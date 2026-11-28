"""
辅助 InvasionPercolation 类的函数.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""

from zmlx.exts._ip import InvasionPercolation
from zmlx.system import warn

__all__ = [
    "InvasionPercolation",
]

_keep = [InvasionPercolation]


warn(f'{__name__} will be removed after 2027-5-25', DeprecationWarning, stacklevel=2)
