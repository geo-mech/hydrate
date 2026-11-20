"""flow_1ph/horizontal_well.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水平井模型：扁平压力场与泄油区'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////v///q9Pze6/fd6ffa6ffc5vPX6PbT4/PO3/HT1eOswt2XkZ9Wh8V/RksTKk9hfNEBAAACyUlEQVR42t2VS0wTURSG79SEhEdI48bgqmJIjbDQ3I5QtrUiO3R6bd2hJEQSE3lIbOMGHGo7O+yUzNyoCe4INhHQhTxqUBMTobZFVthMZN2Sga2htJ4JgeDcad0a73L+b875/zsnZxD6X09tUqui1iQ1LZespHKvQX2L0Etr+bmmae/tCAdjVhVaQV10oObAU4UMmYCGvVqj8RBna5fiRGCBuvWDXMzOtYQekS6Z+BThhgmo+TbHnVcjpNtrAFgJmD2cKiyoI1OE3CbEK/qjlD4zAVxhfhQ6k25MgpRGFGxugQrzYUHx8N0SpbKAWZOoMCdiBUpHCC9bpUCFLKjRUbfLMAnAuBlY31BF2WWYNGJOCT3mmPvZEY/iPYoZZ2JCCzAJACHXxC6LmMcA5gMqpXF8xwpQr2I3xJy5hMKsSQA8kevGLdhRk+YkYxYAdKYYRqJcLvNWAFVVB8wiyKV9p2eQBUQ83voT5IOUHSlSzDy069mwvxXknY91pz/nqTq2bAKK2TBxl38kzq4llr4uDV8Zy7EmfTHEnXmxkk+3zXY2MwC0EKIDlIqdszu6rud7WMBnTIq7vw8Pp/QdvZcBvkNM7HKPkntyc0ovTbPAQxzlCQB++Ul+t/SKATaI7xDwymJ6l62Q+n4I9PEhSi/qa4NWgOQyvqYqu+4OsTFLm0QIdkhUMYb21kz/JFNhkw9AzI4RMEmIGnaYgZUtSZUw754gJB4UHbblXwzA4wEwOeGPxuy2pJabZIAWXwgA9SZygtzLLI/ElpOE2qPY3gSyw2K7JHJOP71sLJmc9XK6n7twjgN5q9Jy+7CIHmvau8q78c2+pi1U3a3lyb8s34Zty8ezJ5pMs3KbXjw52Ga5PlP846XGVZNcNtfMnNysmdIc63PvWE5byHAerB7Jq9ZR64uH8qeKl9G4bUuXvlS7rkxprfp91v2rv9nfT694HwnvXPYAAAAASUVORK5CYII='
# ** tip = '填参数后计算：x=-5~5 的水平井段通过多个井面连到 y=10 井单元，看压力场如何沿水平段铺开'


import math


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──

def _draw_well_geometry(ax, x0, x1, z0):
    """在 3D 轴上画水平段、y=10 井单元和多个连接面（示意）.

    Args:
        ax: 3D axes。
        x0: 水平段起点 x，m。
        x1: 水平段终点 x，m。
        z0: 水平段所在 z，m。

    Returns:
        float: 井单元顶面的 y 坐标，供设置坐标范围。

    Created by DeepSeek, 2026-11-15.
    """
    xc = (x0 + x1) / 2.0
    y_well = 10.0
    box = max(1.2, 0.18 * (x1 - x0))
    y_lo = y_well - box / 2.0
    y_hi = y_well + box / 2.0
    # 与云图同在 y=0；用较高 zorder 避免被云图遮住
    y_line = 0.0

    # 平面内的水平段
    ax.plot([x0, x1], [y_line, y_line], [z0, z0], color='#1f4e79', lw=4,
            solid_capstyle='round', zorder=10)

    # y=10 处的大体积井单元：立方体
    ax.bar3d(xc - box / 2.0, y_lo, z0 - box / 2.0,
             box, box, box, color='#fde0dd',
             edgecolor='#e05555', alpha=0.85, linewidth=1.2, zorder=10)

    # 多个连接面（示意：抽 5 条）
    for i in range(5):
        x = x0 + (x1 - x0) * (i + 0.5) / 5.0
        ax.plot([x, xc], [y_line, y_lo], [z0, z0], '--',
                color='#e05555', lw=1.0, zorder=10)
    return y_hi


def equivalent_area(s0, s1):
    """计算线性变截面通道的**流体阻力等效面积**（对数平均面积）.

    假设通道长 ``L``、流通面积从 ``s0`` 线性变到 ``s1``，满足
    ``dp = dL / s``；等效面积取 ``(s1 - s0) / ln(s1 / s0)``。

    Args:
        s0: 一端的流通面积，m²。
        s1: 另一端的流通面积，m²。

    Returns:
        float: 等效面积；任一面积非正时返回 ``0.0``，两面积相等时原样返回。

    Created by DeepSeek, 2026-11-15.
    """
    if s0 <= 0 or s1 <= 0:
        return 0.0
    if s0 == s1:
        return float(s0)
    return (s1 - s0) / math.log(s1 / s0)


def get_average_area(s1, l1, s2, l2):
    """两段串联通道的等效面积（按长度加权的调和平均）.

    等效面积 ``(l1 + l2) / (l1/s1 + l2/s2)``；长度只取比例，绝对长度没有意义。

    Args:
        s1: 第一段的流通面积，m²。
        l1: 第一段的长度，m。
        s2: 第二段的流通面积，m²。
        l2: 第二段的长度，m。

    Returns:
        float: 等效面积；任一面积非正时返回 ``0.0``。

    Created by DeepSeek, 2026-11-15.
    """
    if s1 <= 0 or s2 <= 0:
        return 0.0
    return (l1 + l2) / (l1 / s1 + l2 / s2)


OPTIONS = {
    'jx': dict(label='x 网格数', group='网格', range=(5, 200)),
    'jz': dict(label='z 网格数', group='网格', range=(5, 200)),
    'half': dict(label='区域半宽', unit='m', group='网格', range=(0.5, 100)),
    'well_d': dict(label='井径', unit='m', group='井', range=(0.01, 2)),
    'well_x0': dict(label='井线起点 x', unit='m', group='井', range=(-100, 100)),
    'well_x1': dict(label='井线终点 x', unit='m', group='井', range=(-100, 100)),
    'well_z': dict(label='井线 z', unit='m', group='井', range=(-100, 100)),
    'p_res': dict(label='储层/边界压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_well': dict(label='井底压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'v_well': dict(label='井单元体积', unit='m³', group='井', range=(1000.0, 100000000000000.0), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 1000)),
    'dt_ini': dict(label='初始步长', unit='s', group='时间推进', range=(0.01, 1000000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(100.0, 100000000.0), style='log'),
    'show_every': dict(label='日志间隔', unit='步', group='时间推进', range=(1, 100)),
    'verbose': dict(label='打印每步进度', group='时间推进'),
    'press_scale': dict(hide=True),
    'press_unit': dict(hide=True),
    'cmap_name': dict(hide=True),
}


def draw_sketch(options):
    """画出 3D 模型示意图：y=0 平面 + 水平段 + y=10 井单元.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``half`` / ``well_d`` /
            ``well_x0`` / ``well_x1`` / ``well_z`` / ``p_res`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    Modified by DeepSeek, 2026-11-15: 示意图改为「y=0 平面 + 平面内井线 +
        独立井单元」，用多条虚线表示井线各单元与井单元之间的多个连接面。

    Modified by DeepSeek, 2026-11-15: 从 2D 示意图改为 3D（mplot3d）：
        画出 y=0 储层平面、平面内水平段、y=10 井单元及多个连接面。
    """
    def on_figure(fig):
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection

        fig.clear()
        ax = fig.add_subplot(1, 1, 1, projection='3d')
        ax.set_title('水平井模型示意（3D）')

        half = float(options['half'])
        x0 = float(options['well_x0'])
        x1 = float(options['well_x1'])
        z0 = float(options['well_z'])
        y_well = 10.0

        # y=0 平面（真实储层单元）
        plane = Poly3DCollection(
            [[(-half, 0, -half), (half, 0, -half),
              (half, 0, half), (-half, 0, half)]],
            facecolor='#dbe7f3', edgecolor='#4575b4',
            linewidths=1.2, alpha=0.75)
        ax.add_collection3d(plane)

        # 平面网格（示意，5 × 5）
        n = 5
        for i in range(n + 1):
            t = -half + 2.0 * half * i / n
            ax.plot([-half, half], [0, 0], [t, t],
                    color='#9bb7d4', lw=0.6)
            ax.plot([t, t], [0, 0], [-half, half],
                    color='#9bb7d4', lw=0.6)

        y_hi = _draw_well_geometry(ax, x0, x1, z0)

        # 坐标轴
        ax.set_xlabel('x / m')
        ax.set_ylabel('y / m')
        ax.set_zlabel('z / m')
        ax.set_xlim(-half, half)
        ax.set_ylim(-1.5, y_hi + 2.5)
        ax.set_zlim(-half, half)
        ax.set_yticks([0, y_well])
        ax.set_box_aspect((1.0, 0.8, 1.0))
        ax.view_init(elev=22, azim=60)
        ax.invert_xaxis()
        ax.grid(False)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_alpha(0.05)

        fig.text(
            0.02, 0.97,
            '浅蓝平面：y=0 储层单元\n'
            '深蓝线：平面内水平段\n'
            '红色立方体：y=10 井单元\n'
            '红虚线：多个连接 Face\n'
            f'四周定压 {options["p_res"] / 1e6:g} MPa；'
            f'井底 {options["p_well"] / 1e6:g} MPa\n'
            f'井径 {options["well_d"]:g} m；'
            f'{options["jx"]} × {options["jz"]} 网格',
            ha='left', va='top', fontsize=8, color='#1f4e79',
            bbox=dict(boxstyle='round', facecolor='white',
                      alpha=0.82, edgecolor='#cccccc'))
        fig.tight_layout()

    return on_figure


def hint(options):
    """提示井线长度、连接单元数，以及每个连接面的等效面积.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``half`` / ``well_d`` /
            ``well_x0`` / ``well_x1``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Modified by DeepSeek, 2026-11-15: 井改为平面线段后，按 thermal 案例的
        等效面积法提示单面面积：``s_well = πd·Δx`` 与 ``s_grid = Δx·Δz``
        先求等效面积，再与半格长度合成。
    """
    try:
        jx = int(options['jx'])
        jz = int(options['jz'])
        half = float(options['half'])
        well_d = float(options['well_d'])
        well_x0 = float(options['well_x0'])
        well_x1 = float(options['well_x1'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or half <= 0 or well_d <= 0 or well_x1 <= well_x0:
        return ''

    dx = 2.0 * half / jx
    dz = 2.0 * half / jz
    n_face = 0
    for i in range(jx):
        xc = -half + dx * (i + 0.5)
        if well_x0 - 1.0e-9 <= xc <= well_x1 + 1.0e-9:
            n_face += 1
    if n_face == 0:
        return f'井线 x=[{well_x0:g}, {well_x1:g}] 没有选中任何单元'

    grid_area = dx * dz
    well_share = math.pi * well_d * dx
    s1 = equivalent_area(well_share, grid_area)
    face_area = get_average_area(s1, 0.5, grid_area, 0.5)
    return (f'井线 L = {well_x1 - well_x0:g} m，连接 {n_face} 个单元；'
            f'单面等效面积 A ≈ {face_area:.4g} m²'
            f'（井段 πd·Δx = {well_share:.4g} m²，'
            f'网格面 Δx·Δz = {grid_area:.4g} m²）')
