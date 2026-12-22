"""XYZ 点云文件加载.

Modified by Claude, 2026-08-12
"""
def load_xyz(ipath=None, ix=None, iy=None, iz=None):
    """从 XYZ 文本文件读取点云的坐标列。

    Args:
        ipath: 文件路径。为 None 时**不读文件**，直接返回 ``(None, None, None)``。
        ix: x 坐标所在列的序号（从 0 开始）；为 None 时 x 返回 None。
        iy: y 坐标所在列的序号；为 None 时 y 返回 None。
        iz: z 坐标所在列的序号；为 None 时 z 返回 None。

    Returns:
        tuple: ``(x, y, z)``，各元素是由 ``numpy.loadtxt`` 读出的列数组，或 None。

    Notes:
        文件按 ``numpy.loadtxt(ipath, float)`` 读取，因此必须是**列数一致、没有表头**
        的数字矩阵；否则 numpy 会直接抛异常。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    Modified by core-audit, 2026-12-22: 单行文件先按一行二维数组处理，
        避免 ``data[:, ix]`` 对一维 loadtxt 结果抛 IndexError。
    """
    if ipath is not None:
        import numpy as np
        data = np.loadtxt(ipath, float)
        if data.ndim == 1 and data.size > 0:
            data = data.reshape(1, -1)
        if ix is not None:
            x = data[:, ix]
        else:
            x = None
        if iy is not None:
            y = data[:, iy]
        else:
            y = None
        if iz is not None:
            z = data[:, iz]
        else:
            z = None
        return x, y, z
    else:
        return None, None, None
