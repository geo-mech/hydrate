"""单次执行装饰器（@execute_once）。

Modified by Claude, 2026-08-12
"""
import functools

from zmlx.system._app_data import app_data


def first_execute(name, key=None):
    """判断某个名字是不是「第一次执行」。

    Args:
        name: 用于去重的名字/全路径；为 None 时按 ``''`` 处理。
        key: 在 ``app_data`` 内存空间里的存储键，默认 ``'files_executed'``。

    Returns:
        bool: 该名字此前没记录过返回 True（并记录它），否则返回 False。

    Notes:
        记录写在 ``app_data`` 的**内存空间**（``put``），因此**只在本次运行内有效**：
        新进程里同一个名字会重新返回 True。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（记录不跨进程）。
    """
    if name is None:
        name = ''
    if key is None:
        key = 'files_executed'
    executed = app_data.get(key, [])
    if name in executed:
        return False
    else:
        executed.append(name)
        app_data.put(key, executed)
        return True


def execute_once(func=None, *, name=None, file=None):
    """
    执行一次装饰器：标记函数只执行一次。

    支持两种用法：
        1. 不带参数：  @execute_once
        2. 带参数：    @execute_once(name="xxx")

    Args:
        func: 被装饰的函数（自动传入）
        name: 用于存储执行记录的name
        file: 函数所在的文件/模块

    Returns:
        包装后的函数
    """

    def decorator(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            if first_execute(
                    name=f'{f.__module__ if file is None else file}.{f.__qualname__ if name is None else name}'):
                return f(*args, **kwargs)
            else:
                return None

        return wrapper

    if func is not None:
        return decorator(func)
    return decorator
