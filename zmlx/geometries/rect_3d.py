"""
定义三维矩形以及相关的基本操作. 利用9个浮点数（<矩形中心坐标>以及<相邻两条边的中心坐标>）组成的list或者tuple来表示一个三维矩形.

除此之外，有一种特例，就是拟三维的矩形(v3)，这种矩形竖直，利用两个相对的顶点坐标，共6个浮点数表示.

张召彬 2023-6-21
"""

from zmlx.geometries.point import point_distance as get_distance
from zmlx.geometries.rect_v3 import get_area as v3_area
from zmlx.geometries.rect_v3 import intersected as v3_intersected

_keep = [v3_area, v3_intersected]


def from_v3(v3, multiple=False):
    """
    把拟三维（竖直）裂缝从 6 数字表示转换为 9 数字的 rc3 表示。

    6 数字为矩形的一对相对顶点 ``(x0, y0, z0, x1, y1, z1)``（边平行 z 轴）；
    9 数字为 ``(中心 x,y,z, 邻边1中点 x,y,z, 邻边2中点 x,y,z)``。

    Args:
        v3: 6 数字的裂缝数据；若长度已是 9 则原样返回；None 时返回 None。
        multiple: True 时把 ``v3`` 当作多个裂缝的列表，逐个转换
            （跳过 None），返回转换后的列表。

    Returns:
        list[float] | list[list[float]] | None: 9 数字的 rc3，或 rc3 列表。

    Notes:
        last check: 2023-9-21

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if multiple:  # 此时，要处理的是多个裂缝数据.
        return [from_v3(x, multiple=False) for x in v3 if x is not None]

    if v3 is None:
        return
    assert len(v3) == 6 or len(v3) == 9
    if len(v3) == 9:
        return v3  # 目前已经是三维的了
    else:
        assert len(v3) == 6
        x0, y0, z0, x1, y1, z1 = v3
        p0 = __cen([x0, y0, z0], [x1, y1, z1])
        p1 = [(x0 + x1) / 2, (y0 + y1) / 2, z1]
        p2 = [x0, y0, (z0 + z1) / 2]
        return p0 + p1 + p2


def to_v3(rc3, multiple=False):
    """
    把 9 数字的 rc3 表示还原为 6 数字的拟三维（竖直）裂缝表示。

    Args:
        rc3: 9 数字的 rc3 数据；若长度已是 6 则原样返回；None 时返回 None。
        multiple: True 时把 ``rc3`` 当作多个裂缝的列表，逐个转换
            （跳过 None），返回转换后的列表。

    Returns:
        list[float] | list[list[float]] | None: 6 数字的
        ``(x0, y0, z0, x1, y1, z1)``（一对相对顶点），或它们的列表。

    Notes:
        ⚠️ 必须确保原始数据确实是拟三维（竖直）的，否则结果不可预知。
        last check: 2023-9-21

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if multiple:  # 此时，要处理的是多个裂缝数据.
        return [to_v3(x, multiple=False) for x in rc3 if x is not None]

    if rc3 is None:
        return
    assert len(rc3) == 6 or len(rc3) == 9
    if len(rc3) == 6:
        return rc3
    else:
        x0, y0, z0, x1, y1, z1, x2, y2, z2 = rc3
        p1 = __cen([x1, y1, z1], [x2, y2, z2])
        p2 = __sym(p1, [x0, y0, z0])
        p3 = __sym([x0, y0, z0], p2)
        return p2 + p3


def get_rc3(cell, keys):
    """
    从 Cell 读出 rc3 格式的三维矩形。

    Cell 的 ``pos`` 作为矩形中心，另外 6 个属性（``keys.x1`` … ``keys.z2``）
    保存两条邻边中点的绝对坐标；任一属性缺失或超出 ``±1e10`` 时返回 None。

    Args:
        cell: 目标 Cell（含 ``pos`` 与自定义属性）。
        keys: 属性键容器，需提供 ``x1, y1, z1, x2, y2, z2``。

    Returns:
        list[float] | None: 9 数字的 rc3；读取失败时为 None。

    Notes:
        last check: 2023-9-21

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    rc3 = cell.pos  # 必须确保cell的坐标是矩形的中心点.
    for i in (keys.x1, keys.y1, keys.z1,
              keys.x2, keys.y2, keys.z2):
        v = cell.get_attr(i, min=-1.0e10, max=1.0e10,
                          default_val=None)  # 只取 [-1.0e10, 1.0e10] 范围的数据. 2023-9-21
        if v is None:
            return
        else:
            rc3.append(v)
    return rc3


def del_rc3(cell, keys):
    """
    删除 Cell 上的 rc3 属性。

    做法是把 6 个属性写成哨兵值 ``1.0e200``，使后续 :func:`get_rc3` 返回
    None；**不修改** ``cell.pos``。

    Args:
        cell: 目标 Cell。
        keys: 属性键容器，需提供 ``x1, y1, z1, x2, y2, z2``。

    Notes:
        2023-9-21

    Modified by DeepSeek, 2026-11-20: 补 Args 文档。
    """
    cell.set_attr(keys.x1, 1.0e200)
    cell.set_attr(keys.y1, 1.0e200)
    cell.set_attr(keys.z1, 1.0e200)

    cell.set_attr(keys.x2, 1.0e200)
    cell.set_attr(keys.y2, 1.0e200)
    cell.set_attr(keys.z2, 1.0e200)


def rc3_ok(rc3):
    """
    检查给定的 rc3 数据是否有效。

    Args:
        rc3: 待检查的数据。

    Returns:
        bool: 非 None、长度 >= 9 且所有分量的绝对值都小于 ``1e10`` 时为 True。

    Notes:
        2023-9-21

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if rc3 is None:
        return False
    if len(rc3) < 9:
        return False
    for val in rc3:
        if abs(val) >= 1.0e10:
            return False
    return True


def set_rc3(cell, rc3, keys):
    """
    把 rc3 数据写入 Cell。

    数据有效时：``cell.pos`` 设为矩形中心，6 个属性设为两条邻边中点的坐标；
    数据无效（或 ``cell`` 为 None）时：删除 rc3 属性且**不改** ``cell.pos``。

    Args:
        cell: 目标 Cell（None 时直接返回）。
        rc3: 9 数字的 rc3 数据。
        keys: 属性键容器，需提供 ``x1, y1, z1, x2, y2, z2``。

    Modified by DeepSeek, 2026-11-20: 补 Args 文档，写清无效数据的处理。
    """
    if cell is None:
        return

    if not rc3_ok(rc3):
        # 这样设置之后，后续再get_attr的时候，会返回None.
        # (这里，不修改cell的pos属性. 2023-9-21)
        del_rc3(cell, keys)
        return
    else:
        cell.pos = rc3[0: 3]  # 当给定的rc3有效的时候，修改这个属性.

        cell.set_attr(keys.x1, rc3[3])
        cell.set_attr(keys.y1, rc3[4])
        cell.set_attr(keys.z1, rc3[5])

        cell.set_attr(keys.x2, rc3[6])
        cell.set_attr(keys.y2, rc3[7])
        cell.set_attr(keys.z2, rc3[8])


def get_v3(cell, keys):
    """
    返回用 6 个浮点数表示的竖直裂缝（内部存储仍是 rc3 格式）。

    Args:
        cell: 目标 Cell。
        keys: 属性键容器（同 :func:`get_rc3`）。

    Returns:
        list[float] | None: 6 数字的 ``(x0, y0, z0, x1, y1, z1)``；
        读取失败时为 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    return to_v3(get_rc3(cell, keys))


def set_v3(cell, v3, keys):
    """
    设置用 6 个浮点数表示的竖直裂缝（内部转成 rc3 存储）。

    Args:
        cell: 目标 Cell。
        v3: 6 数字的 ``(x0, y0, z0, x1, y1, z1)``（一对相对顶点）。
        keys: 属性键容器（同 :func:`get_rc3`）。

    Modified by DeepSeek, 2026-11-20: 补 Args 文档。
    """
    set_rc3(cell, from_v3(v3), keys)


def get_cent(rc3):
    """
    返回三维矩形的中心点坐标。

    Args:
        rc3: 9 数字的 rc3 数据（None 时返回 None）。

    Returns:
        list[float] | None: 中心点 ``[x, y, z]``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if rc3 is not None:
        return rc3[0: 3]
    else:
        return None


def get_p0(rc3):
    """返回三维矩形第一条邻边的中点坐标。

    Args:
        rc3: 9 数字的 rc3 数据（None 时返回 None）。

    Returns:
        list[float] | None: ``rc3[3:6]``，即中点 ``[x, y, z]``。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    if rc3 is not None:
        return rc3[3: 6]
    else:
        return None


def get_p1(rc3):
    """返回三维矩形第二条邻边的中点坐标。

    Args:
        rc3: 9 数字的 rc3 数据（None 时返回 None）。

    Returns:
        list[float] | None: ``rc3[6:9]``，即中点 ``[x, y, z]``。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    if rc3 is not None:
        return rc3[6: 9]
    else:
        return None


def get_area(rc3):
    """
    返回三维矩形的面积。

    面积 = ``4 * |中心→邻边1中点| * |中心→邻边2中点|``。

    Args:
        rc3: 9 数字的 rc3 数据（None 时返回 None）。

    Returns:
        float | None: 矩形面积 [m²]。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档与公式。
    """
    if rc3 is not None:
        assert len(rc3) >= 9
        a = get_distance(rc3[0: 3], rc3[3: 6])
        b = get_distance(rc3[0: 3], rc3[6: 9])
        return a * b * 4.0
    else:
        return None


def __cen(x, y):
    """
    返回点x和y的中心点
    """
    if x is not None and y is not None:
        return [(x[i] + y[i]) / 2 for i in range(3)]
    else:
        return None


def __sym(c, x):
    """
    返回x关于中心点c的对称点
    """
    if c is not None and x is not None:
        return [c[i] * 2 - x[i] for i in range(3)]
    else:
        return None


def get_vertexes(rc3):
    """
    按顺序返回三维矩形的 4 个顶点坐标。

    4 个顶点依次相邻、首尾相接（沿矩形绕行一圈）。

    Args:
        rc3: 9 数字的 rc3 数据（None 时返回 None）。

    Returns:
        tuple[list[float], ...] | None: 4 个顶点坐标 ``(p1, p2, p3, p4)``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if rc3 is None:
        return None

    p0 = rc3[0: 3]  # 中心点
    p1 = rc3[3: 6]
    p2 = rc3[6: 9]
    p3 = __sym(p0, p1)  # 对边的中心点
    p4 = __sym(p0, p2)

    p5 = __cen(p1, p2)
    p6 = __cen(p2, p3)
    p7 = __cen(p3, p4)
    p8 = __cen(p4, p1)

    p1 = __sym(p5, p0)
    p2 = __sym(p6, p0)
    p3 = __sym(p7, p0)
    p4 = __sym(p8, p0)

    return p1, p2, p3, p4
