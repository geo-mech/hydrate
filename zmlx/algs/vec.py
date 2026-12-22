"""Vector ↔ numpy 数组互转工具.

Modified by Claude, 2026-08-12
"""

from zmlx.exts import POINTER, Vector, c_double, np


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
    Modified by core-audit, 2026-12-22: 先转成 float64 连续数组再读取，避免非 float64
        （如 int32）按 c_double 解释而读出垃圾值/越过原数组内存。
    """
    assert np is not None
    # 必须同时保证 dtype=float64：read_memory 按 double（8 字节）读取，
    # 直接把 int32/float32 的地址转成 POINTER(c_double) 会读错数据，甚至越过
    # 原数组的缓冲区。
    data = np.ascontiguousarray(data, dtype=np.float64)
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
        numpy.ndarray: 被写入的数组；输入非 C 连续或 dtype 不是 float64 时返回的是
        ``np.ascontiguousarray`` 得到的**副本**（这时调用方要用返回值，原数组没有
        被改写）。

    Raises:
        ValueError: ``data`` 的元素总数小于 ``vec.size``（继续写会越界）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（说明长度要求与「返回的可能
    是副本」）。
    Modified by core-audit, 2026-12-22: 先转成 float64 连续数组；写入前检查长度，
        短数组抛 ValueError（原先会按 vec.size 越界写目标缓冲区）。
    """
    assert np is not None
    # 与 read_numpy 相同：底层 write_memory 按 vec.size 个 double 写入，
    # 先转换 dtype 才能保证内存布局与写入宽度一致。
    data = np.ascontiguousarray(data, dtype=np.float64)
    if data.size < vec.size:
        raise ValueError(
            f'write_numpy: data has only {data.size} elements, '
            f'but vec.size is {vec.size}')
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
