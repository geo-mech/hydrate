"""线段几何计算（交点、点到线段距离、角度）.

Modified by Claude, 2026-08-12
"""
from zmlx.geometries.point import get_angle, point_distance


def get_seg_angle(x0, y0, x1, y1):
    """返回二维线段的方向角（与 x 轴正方向的夹角）。

    Args:
        x0: 起点 x 坐标。
        y0: 起点 y 坐标。
        x1: 终点 x 坐标。
        y1: 终点 y 坐标。

    Returns:
        float: 方向角 [rad]，范围 ``[-π, π]``（等价于 ``atan2(y1-y0, x1-x0)``）。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    return get_angle(x1 - x0, y1 - y0)


def get_center(p1, p2):
    """返回两个点的中点。

    维数取两个点中较小的那个，多余的分量被忽略。

    Args:
        p1: 第一个点的坐标（序列）。
        p2: 第二个点的坐标（序列）。

    Returns:
        list[float]: 中点坐标，长度等于 ``min(len(p1), len(p2))``。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    return [(p1[i] + p2[i]) * 0.5 for i in range(min(len(p1), len(p2)))]


def seg_intersection(ax, ay, bx, by, cx, cy, dx, dy):
    """
    返回线段 ab 和线段 cd 的交点；没有交点时返回 None。

    退化情形（零长度线段、两线段共端点、线段 cd 不跨过 ab 所在直线、
    交点落在 ab 之外）一律返回 None。

    Args:
        ax: 线段 ab 起点 x 坐标。
        ay: 线段 ab 起点 y 坐标。
        bx: 线段 ab 终点 x 坐标。
        by: 线段 ab 终点 y 坐标。
        cx: 线段 cd 起点 x 坐标。
        cy: 线段 cd 起点 y 坐标。
        dx: 线段 cd 终点 x 坐标。
        dy: 线段 cd 终点 y 坐标。

    Returns:
        tuple[float, float] | None: 交点坐标；无交点时为 None。

    Notes:
        算法来自网络，已忘记具体来源，原本为 C 语言代码。

    by zzb. 2022-11-28

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    if ax == bx and ay == by or cx == dx and cy == dy:
        # Fail if either line segment is zero-length.
        return

    if ax == cx and ay == cy or bx == cx and by == cy or ax == dx and ay == dy or bx == dx and by == dy:
        # Fail if the segments share an end-point.
        return

    # (1) Translate the system so that point A is on the origin.
    bx -= ax
    by -= ay
    cx -= ax
    cy -= ay
    dx -= ax
    dy -= ay

    # Discover the length of segment A-B.
    dst_ab = (bx * bx + by * by) ** 0.5

    #  (2) Rotate the system so that point B is on the positive X axis.
    cos_ = bx / dst_ab
    sin_ = by / dst_ab

    def rotate_(x, y):
        new_x = x * cos_ + y * sin_
        y = y * cos_ - x * sin_
        x = new_x
        return x, y

    cx, cy = rotate_(cx, cy)
    dx, dy = rotate_(dx, dy)

    # Fail if segment C-D doesn't cross line A-B.
    if cy < 0. and dy < 0. or cy >= 0. and dy >= 0.:
        return

    # (3) Discover the position of the intersection point along line A-B.
    pos_ab = dx + (cx - dx) * dy / (dy - cy)

    # Fail if segment C-D crosses line A-B outside of segment A-B.
    if pos_ab < 0.0 or pos_ab > dst_ab:
        return

    #  (4) Apply the discovered position to line A-B in the
    #  original coordinate system.
    return ax + pos_ab * cos_, ay + pos_ab * sin_


def _triangle_area(a, b, c):
    """
    get the area of a triangle by the length of its edge.
        see: http://baike.baidu.com/view/1279.htm
    """
    p = (a + b + c) / 2
    p = p * (p - a) * (p - b) * (p - c)
    return p ** 0.5 if p > 0 else 0


def seg_point_distance(seg, point):
    """
    返回线段（由两个点定义）到一个点的最短距离。

    投影落在端点之外时，取到该端点的距离。

    Args:
        seg: 线段，格式 ``[p0, p1]``（两个点的坐标序列）。
        point: 目标点坐标（序列，维数与 ``seg`` 一致）。

    Returns:
        float: 点到线段的最短距离。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    assert len(seg) == 2, 'The segment should be defined by two points'

    a = point_distance(seg[0], point)
    b = point_distance(seg[1], point)
    c = point_distance(seg[0], seg[1])

    if c <= 0.0:
        return a

    s = _triangle_area(a, b, c)
    assert s >= 0

    h = s * 2 / c
    if h > a:
        h = a
    if h > b:
        h = b

    if a ** 2 - h ** 2 >= c ** 2:
        return b
    if b ** 2 - h ** 2 >= c ** 2:
        return a
    else:
        return h


def test():
    """自测 ``seg_intersection``。

    第一组线段相交（对角线），第二组共端点（应返回 None）。

    Modified by DeepSeek, 2026-11-20: 补自测函数的说明。
    """
    ax, ay, bx, by = 0, 0, 1, 1
    cx, cy, dx, dy = 0, 1, 1, 0
    print(seg_intersection(ax, ay, bx, by, cx, cy, dx, dy))

    ax, ay, bx, by = 0, 0, 1, 0
    cx, cy, dx, dy = 0, 0, 0, 1
    print(seg_intersection(ax, ay, bx, by, cx, cy, dx, dy))


if __name__ == '__main__':
    test()
