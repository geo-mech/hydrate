"""三维矩形 v3 版本.

Modified by Claude, 2026-08-12
"""
from zmlx.geometries.point import point_distance as get_distance
from zmlx.geometries.segment import seg_intersection


def get_area(v3):
    """
    返回一个竖直裂缝（6 数字 v3）的面积。

    面积 = ``|(x0,y0)→(x1,y1)| * |z1 - z0|``（水平投影长度 × 高度）。

    Args:
        v3: 6 数字的裂缝 ``(x0, y0, z0, x1, y1, z1)``。

    Returns:
        float: 裂缝面积 [m²]。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档与公式。
    """
    assert len(v3) == 6
    x0, y0, z0, x1, y1, z1 = v3
    return get_distance((x0, y0), (x1, y1)) * abs(z0 - z1)


def intersected(a, b):
    """
    判断两个竖直裂缝是否相交。

    两个条件同时满足才算相交：z 区间严格重叠（端点相切不算），
    且 xy 投影线段真正相交（共端点不算）。

    Args:
        a: 6 数字的裂缝；None 时视为不相交。
        b: 6 数字的裂缝；None 时视为不相交。

    Returns:
        bool: 是否相交。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档与判定条件。
    """
    if a is None or b is None:
        return False
    assert len(a) == 6 and len(b) == 6
    az0, az1 = a[2], a[5]
    bz0, bz1 = b[2], b[5]
    if max(bz0, bz1) <= min(az0, az1):
        return False
    if min(bz0, bz1) >= max(az0, az1):
        return False
    xy = seg_intersection(*a[0: 2], *a[3: 5], *b[0: 2], *b[3: 5])
    return xy is not None
