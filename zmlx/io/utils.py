"""已弃用的模块，请改用 zmlx.io.base.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.io.base import TaskFolder, append_file, get_text_back, load_col, load_txt
from zmlx.system import warn

__all__ = [
    "TaskFolder",
    "append_file",
    "get_text_back",
    "load_col",
    "load_txt",
    "warn",
]

_ = [load_txt]


warn(f'The module {__name__} will be removed after 2026-5-17',
              DeprecationWarning, stacklevel=2)
