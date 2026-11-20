"""Vector ↔ numpy 数组互转工具.

Modified by Claude, 2026-08-12
"""

from zmlx.exts import c_double, POINTER, np, Vector


def read_numpy(vec: Vector, data):
    """把 numpy 数组的数据读入 Vector（会把 ``vec.size`` 改成数组长度）。

    Args:
        vec: 目标 ``zmlx.exts.Vector``。
        data: 一维 numpy 数组（长度即元素数）；非 C 连续时会先
            ``np.ascontiguousarray`` 复制一份。

    Returns:
        None

    Notes:
        先 ``vec.size = len(data)`` 再整块读内存，因此会**覆盖 Vector 原有的全部
        数据**，与它原来的长度无关。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（原文档一句，未说明会改 size）。
    """
    assert np is not None
    data = np.ascontiguousarray(data)  # 如果不是C连续的内存，必须强制转换
    vec.size = len(data)
    vec.read_memory(data.ctypes.data_as(POINTER(c_double)))


def write_numpy(vec: Vector, data):
    """把 Vector 的数据写入给定的 numpy 数组。

    Args:
        vec: 源 ``zmlx.exts.Vector``。
        data: 目标 numpy 数组。长度必须 **不小于** ``vec.size``：底层
            ``write_memory`` 按 ``vec.size`` 写内存且不做长度检查，数组太短会
            越界写。

    Returns:
        numpy.ndarray: 被写入的数组；输入非 C 连续时返回的是
        ``np.ascontiguousarray`` 得到的**副本**（这时调用方要用返回值，原数组没有
        被改写）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（说明长度要求与「返回的可能
    是副本」）。
    """
    assert np is not None
    data = np.ascontiguousarray(data)  # 如果不是C连续的内存，必须强制转换
    vec.write_memory(data.ctypes.data_as(POINTER(c_double)))
    return data


def to_numpy(vec: Vector):
    """把 Vector 的内容复制成一个新的 numpy 数组。

    Args:
        vec: 源 ``zmlx.exts.Vector``。

    Returns:
        numpy.ndarray: 长度为 ``vec.size`` 的 float64 新数组（与 Vector 不共享内存）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    assert np is not None
    a = np.zeros(shape=vec.size, dtype=float)
    return write_numpy(vec, a)
