"""DFN v3 离散裂缝网络生成.

Modified by Claude, 2026-08-12
"""
import random

from zmlx.algs.base import clamp, linspace
from zmlx.geometries.dfn2 import dfn2
from zmlx.geometries.rect_3d import from_v3
from zmlx.geometries.rect_v3 import get_area, intersected


def from_segs(segs, z_min, z_max, heights):
    """
    基于二维裂缝（线段）生成竖直三维裂缝。

    对每条线段随机取一个 z 中心（``[z_min, z_max]`` 均匀分布）和高度
    （从 ``heights`` 中随机取），得到 6 数字的裂缝；z 端点会钳制到
    ``[z_min, z_max]``，因此靠近边界时实际高度可能变小。

    Args:
        segs: 二维裂缝列表，每个元素为 ``[x0, y0, x1, y1]``。
        z_min: z 方向最小值。
        z_max: z 方向最大值（需大于 ``z_min``）。
        heights: 可选的高度列表（非空）。

    Returns:
        list[list[float]]: 三维裂缝列表，每个元素为
        ``[x0, y0, z0, x1, y1, z1]``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    assert len(heights) > 0
    assert z_min < z_max
    fractures = []

    for f2 in segs:
        x0, y0, x1, y1 = f2
        z = random.uniform(z_min, z_max)
        assert len(heights) >= 1
        h = heights[round(random.uniform(0, len(heights) - 1))]
        z0 = z - h / 2
        z1 = z + h / 2
        z0 = clamp(z0, z_min, z_max)
        z1 = clamp(z1, z_min, z_max)
        fractures.append([x0, y0, z0, x1, y1, z1])

    return fractures


def dfn_v3(data=None, **opt):
    """
    创建一个拟三维的DFN: 裂缝面都垂直于x-y平面.  返回的裂缝数据的格式为： x0, y0, z0, x1, y1, z1.

    since 24-05-05
    """
    if data is not None:
        fractures = []
        for item in data:
            kw = opt.copy()
            kw.update(item)
            fractures = fractures + dfn_v3(**kw)
        return fractures

    # z方向的范围和裂缝的高度分布
    zr, heights = opt.get('zr'), opt.get('heights')

    if heights is None:
        hr = opt.get('hr')
        if hr is not None:
            heights = linspace(hr[0], hr[1], 100)

    if zr is None or heights is None:
        return []

    assert len(zr) == 2
    if zr[0] >= zr[1]:
        return []

    if len(heights) <= 0:
        return []

    # 生成裂缝数据
    fractures = from_segs(dfn2(**opt), z_min=zr[0], z_max=zr[1],
                          heights=heights)

    if opt.get('remove_small', False):
        return remove_small(fractures)
    else:
        return fractures


def create_fractures(box=None, p21=None, angles=None, lengths=None,
                     heights=None, l_min=None):
    """
    创建一个拟三维的DFN: 裂缝面都垂直于x-y平面.  返回的裂缝数据的格式为： x0, y0, z0, x1, y1, z1
    --
    :param box: 坐标的范围，格式为: x_min, y_min, z_min, x_max, y_max, z_max
    :param p21: 在二维平面上裂缝的密度
    :param angles: 裂缝的角度
    :param lengths: 裂缝的长度
    :param heights: 裂缝的高度
    :param l_min: 裂缝允许的最近的距离
    :return: 三维裂缝数据，格式: x0, y0, z0, x1, y1, z1
    --
    创建时间:
        2023-5-3   by 张召彬
    """
    if box is None:
        box = [-50, -150, -25, 50, 150, 25]
    if p21 is None:
        p21 = 1
    if angles is None:
        angles = [0.0, 1.57]
    if lengths is None:
        lengths = linspace(10, 50, 100)
    if heights is None:
        heights = linspace(5, 25, 100)
    if l_min is None:
        l_min = 0.1

    assert len(box) == 6
    x_min, y_min, z_min, x_max, y_max, z_max = box

    return dfn_v3(xr=[x_min, x_max], yr=[y_min, y_max], zr=[z_min, z_max],
                  p21=p21, angles=angles,
                  lengths=lengths, heights=heights, l_min=l_min)


def remove_small(fractures):
    """
    删除面积特别小的裂缝，返回新列表。

    阈值是平均面积的 2.5%：面积不超过 ``0.025 * mean(area)`` 的裂缝被剔除。

    Args:
        fractures: 三维裂缝列表，每个元素为 6 数字的 v3 数据。

    Returns:
        list[list[float]]: 过滤后的裂缝列表（空输入返回 ``[]``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档与阈值说明。
    """
    if len(fractures) == 0:
        return []
    average_s = 0
    for f3 in fractures:
        average_s += get_area(f3)
    average_s /= len(fractures)

    temp = []
    for f3 in fractures:
        if get_area(f3) > average_s * 0.025:  # 抛弃那些特别小的裂缝
            temp.append(f3)
    return temp


def create_links(fractures):
    """
    找出所有相交的裂缝对（两两检测）。

    Args:
        fractures: 三维裂缝列表，每个元素为 6 数字的 v3 数据。

    Returns:
        list[list[int]]: 相交裂缝的索引对 ``[[i0, i1], ...]``（``i0 < i1``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    links = []
    for i0 in range(len(fractures)):
        a = fractures[i0]
        for i1 in range(i0 + 1, len(fractures)):
            b = fractures[i1]
            if intersected(a, b):
                links.append([i0, i1])
    return links


def save_c14(path, fractures):
    """
    保存为14列的数据，用于Matlab绘图
    """
    with open(path, 'w') as file:
        for x0, y0, z0, x1, y1, z1 in fractures:
            file.write(
                f'{x0} {x0} {x1} {x1} {y0} {y0} {y1} {y1} {z0} {z1} {z0} {z1} 0 0\n')


def __cen(x, y):
    """
    返回点x和y的中心点
    """
    return [(x[i] + y[i]) / 2 for i in range(3)]


def __sym(c, x):
    """
    返回x关于中心点x的对称点
    """
    return [c[i] * 2 - x[i] for i in range(3)]


def to_rc3(fractures):
    """
    将<多个>竖直的裂缝（用6个数字表示）修改为用9个数字（矩形中心坐标和两个相邻边的中心坐标）表示的三维矩形的形式
    """
    return from_v3(fractures, multiple=True)


def create_demo(heights=None):
    """
    创建一个用于测试计算的裂缝网络。

    分别生成两组拟三维裂缝（一组近 x 向、一组近 y 向），合并后再用
    :func:`remove_small` 剔除小裂缝。

    Args:
        heights: 裂缝高度列表；原样传给 :func:`create_fractures`
            （None 时使用其默认范围 5~25）。

    Returns:
        list[list[float]]: 三维裂缝列表，每个元素为
        ``[x0, y0, z0, x1, y1, z1]``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    fx = create_fractures(p21=0.3, angles=linspace(-0.2, 0.2, 100),
                          lengths=linspace(10, 20, 100), heights=heights)
    fy = create_fractures(p21=0.7, angles=linspace(1.57 - 0.2, 1.57 + 0.2, 100),
                          lengths=linspace(20, 40, 100), heights=heights)

    print(f'count of fx: {len(fx)}')
    print(f'count of fy: {len(fy)}')

    fractures = fx + fy
    print(f'count of fractures: {len(fractures)}')

    fractures = remove_small(fractures)
    print(f'count of fractures: {len(fractures)} (after remove small)')

    return fractures


def test_1():
    """可视化自测：生成示例裂缝网络，转成 rc3 后用 ``show_rc3`` 显示。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    import random

    from zmlx.plt import show_rc3
    rc3 = to_rc3(create_demo(heights=linspace(5, 10, 30)))
    color = []
    alpha = []
    for _ in rc3:
        color.append(random.uniform(0, 1))
        alpha.append(random.uniform(0, 1) ** 3 + 0.5)
    show_rc3(rc3, color=color, alpha=alpha, caption='dfn_v3')


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(test_1, close_after_done=False)
