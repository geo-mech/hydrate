"""二维/三维点几何计算（距离、角度、法向量）.

Modified by Claude, 2026-08-12
"""
import math

from zmlx.exts import get_distance
from zmlx.exts import get_distance as point_distance

_keep = [point_distance]


def get_angle(x, y):
    """
    返回点（x,y）对应的弧度（与x轴正方向的夹角，范围[-π, π]）
    Args:
        x: 点的x坐标
        y: 点的y坐标

    Returns:
        点（x,y）对应的弧度（与x轴正方向的夹角，范围[-π, π]）
    """
    return math.atan2(y, x)


def get_norm(p):
    """
    计算向量的模长
    Args:
        p: 向量

    Returns:
        向量的模长

    """
    return get_distance(p, [0] * len(p))


# if __name__ == '__main__':
#     print(get_norm([3, 4]))


def get_center(*points):
    """
    计算多个点的中心
    Args:
        *points: 多个点的坐标

    Returns:
        多个点的中心坐标

    Raises:
        ValueError: 如果没有提供点
    """
    if len(points) == 0:
        return []
    n_dim = min(len(p) for p in points)
    if n_dim == 0:
        return []
    res = [0] * n_dim
    for p in points:
        for i in range(n_dim):
            res[i] += p[i]
    return [x / len(points) for x in res]


def test_1():
    """自测 ``get_angle`` 与 ``Array2.get_angle`` 是否一致。

    随机取 100 个点，逐一打印两者的夹角，便于人工比对。

    Modified by DeepSeek, 2026-11-20: 补自测函数的说明。
    """
    import random

    from zmlx.exts import Array2
    for i in range(100):
        x = random.uniform(-1, 1)
        y = random.uniform(-1, 1)
        a1 = get_angle(x, y)
        a2 = Array2(x, y).get_angle()
        print(x, y, a1, a2)


def test_2():
    """自测 ``get_center``：对维数不同的两个点求中心。

    以 ``[0, 0]`` 和 ``[1, 1, 1]`` 为例，按最小维数（2）计算中心。

    Modified by DeepSeek, 2026-11-20: 补自测函数的说明。
    """
    a = get_center([0, 0], [1, 1, 1])
    print(a)

# if __name__ == '__main__':
#     test_1()
#     test_2()
