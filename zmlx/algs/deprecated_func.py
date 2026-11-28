"""弃用函数包装器（延迟导入 + 警告）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""

import importlib

from zmlx.system import warn

warn(f'{__name__} will be removed after 2026-4-15', DeprecationWarning,
              stacklevel=2)
from zmlx.algs.sys import create_deprecated as create
from zmlx.algs.sys import get_deprecated as get
from zmlx.exts import log


def deprecated_func(deprecated_name, pack_name, func_name, date=None):
    """生成一个「弃用转发」函数：调用时发警告、记日志，再转发到新实现。

    Args:
        deprecated_name: 旧函数名（只用于警告文本）。
        pack_name: 新实现所在的模块名。
        func_name: 新实现里的函数名。
        date: 计划移除日期（只用于警告文本）。

    Returns:
        function: 包装后的函数。它先 ``warn(..., DeprecationWarning,
        stacklevel=2)`` 并记一条日志，再调用新实现；转发过程出异常时返回 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（转发失败返回 None）。
    """

    def the_function(*args, **kwargs):
        warn(
            f'function "{deprecated_name}" will be removed after {date}, '
            f'please use "{pack_name}.{func_name}" instead. ',
            DeprecationWarning, stacklevel=2)
        log(text=f'The function "{deprecated_name}" is used',
            tag=f'function_used_{deprecated_name}')
        try:
            mod = importlib.import_module(pack_name)
            f = getattr(mod, func_name)
            return f(*args, **kwargs)
        except Exception:
            pass

    return the_function


__all__ = ['deprecated_func', 'get', 'create']
