"""已弃用的模块，请改用 zmlx.io.json_ex.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.io.json_ex import read, write
from zmlx.system import warn

__all__ = ['read', 'write']


warn(f'The module {__name__} will be removed after 2026-4-15',
              DeprecationWarning, stacklevel=2)
