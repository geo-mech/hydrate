"""
一些针对numpy的函数. 同时，也默认讲numpy内的内容引入. 因此，在大部分情况下，可以使用此模块来代替numpy
.

⚠️ 目前本模块**只提供已弃用的** :func:`get_pointer`，**不再**重导出 numpy 的内容；
需要 numpy 请直接 ``import numpy``，或从 ``zmlx.exts`` 取 ``np``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 修正模块说明（不再重导出 numpy），并补 get_pointer 的
Args/Returns/Notes。
"""
from ctypes import POINTER, c_double

from zmlx.exts import get_pointer64, np
from zmlx.system import warn


def get_pointer(data, dtype=None):
    """返回 numpy 数组数据的 C 指针（**已弃用**，请改用 ``zmlx.get_pointer64``）。

    Args:
        data: numpy 数组。
        dtype: 目标 ctypes 类型。为 None / ``c_double`` / ``float`` /
            ``np.float64`` 时直接走 ``get_pointer64``；其它类型时先确保数组 C 连续，
            再用 ``data.ctypes.data_as(POINTER(dtype))``。

    Returns:
        ctypes 指针: 指向数组首元素的内存地址。

    Notes:
        调用即发 ``DeprecationWarning``（``stacklevel=2``，因此警告位置指向调用方），
        计划 2026-4-17 之后移除。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（弃用、stacklevel 与两种
    dtype 分支）。
    """
    warn(
        f'The {__name__}.get_pointer will be removed after 2026-4-17, '
        f'please use zmlx.get_pointer64 instead.',
        DeprecationWarning, stacklevel=2)

    assert np is not None

    # dtype 也可能是 ``np.dtype('float64')`` 这类对象：那里 ``==`` 成立、``is`` 不成立，
    # 所以这里必须用 ``==``，不能按 E721 改成 ``is``。
    if dtype is None or dtype == c_double or dtype == float or dtype == np.float64:  # noqa: E721
        return get_pointer64(data)

    if not data.flags.c_contiguous:
        data = np.ascontiguousarray(data)

    if dtype is None:
        dtype = c_double

    return data.ctypes.data_as(POINTER(dtype))


if __name__ == '__main__':
    assert np is not None
    a = np.linspace(0, 3, 10)
    print(a)
    p = get_pointer(a)
    p[2] = 123
    print(a)
