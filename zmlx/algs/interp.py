"""插值相关的函数。

只依赖 ``scipy.interpolate.interp1d``：未安装 scipy 时导入本模块不会报错，但调用
:func:`create_interp1d` / :func:`interp1` 会因断言失败而抛 ``AssertionError``。
主要用于把两列（或 x/y 两个数组）的表格数据包装成一维插值函数。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明与两个函数的 Args/Returns/Notes。
"""
try:
    from scipy.interpolate import interp1d
except ImportError:
    interp1d = None


def create_interp1d(d=None, x=None, y=None, **kwargs):
    """利用一个包含两列数据的 numpy 矩阵（或 x/y 两个数组）创建一维插值函数。

    Args:
        d: 形如 ``(n, 2)`` 的数组/矩阵，第 0 列是自变量、第 1 列是因变量。仅当
            ``x`` 或 ``y`` 为 None 时才读取它。
        x: 自变量序列；为 None 时取 ``d[:, 0]``。
        y: 因变量序列；为 None 时取 ``d[:, 1]``。
        **kwargs: 原样透传给 ``scipy.interpolate.interp1d``（如 ``kind``、
            ``bounds_error``、``fill_value``）。

    Returns:
        scipy.interpolate.interp1d: 可调用的插值对象。

    Raises:
        AssertionError: 未安装 ``scipy.interpolate.interp1d``。

    Notes:
        区间外的行为由 ``interp1d`` 的参数决定：不传时取默认值
        ``bounds_error=True``，因此越界求值会抛 ``ValueError``；需要外插或填值时
        请通过 ``**kwargs`` 传 ``bounds_error`` / ``fill_value``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises/Notes（原文档只有一句）。
    """
    assert interp1d is not None, 'scipy.interpolate.interp1d is not installed.'
    if x is None or y is None:
        x = d[:, 0]
        y = d[:, 1]
    return interp1d(x, y, **kwargs)


def interp1(x, y, xq, kind='linear'):
    """实施一维插值，类似 Matlab 的 ``interp1`` 函数。

    Args:
        x: 样本点的自变量（一维序列）。
        y: 样本点的因变量（与 ``x`` 等长）。
        xq: 待求值的位置（标量或数组）。
        kind: 插值方式，原样传给 ``interp1d``，默认 ``'linear'``。

    Returns:
        numpy.ndarray: 与 ``xq`` 形状对应的插值结果。

    Raises:
        AssertionError: 未安装 ``scipy.interpolate.interp1d``。

    Notes:
        使用 ``interp1d`` 的默认参数，因此 ``xq`` 落在样本区间之外时会抛
        ``ValueError``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises/Notes。
    """
    assert interp1d is not None, 'scipy.interpolate.interp1d is not installed.'
    f = interp1d(x, y, kind=kind)
    return f(xq)
