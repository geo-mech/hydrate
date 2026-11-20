"""flow_1ph/convection.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '单相水自然对流'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///+/v/+/v7//f39/f3y8vTn5+ewudPvn5/DkJ5xiqtiYmJbW1tUVFROTk8/aZyxAAAAmUlEQVR42mNgGGGA5+87OHj7FYsC/gQgwcjAoACkAp5jUcCLzDmORQFfAJBg695dADIBp4Lojo7tQMoAp4Lujo4OvAqA8t2UKQBasQOvAo4d3RvxKmCoALkRnwIIGFUwqmBUwZBTUDkTvwLOmTOn4FUwEwgGWoHnzJnT8SpgmzkTZ1lNsLTnTzAGAgFGR2NjA6z1BcEaZygDACE8eyqRBIQdAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：单相水在重力下的自然对流，观察两个密度异常体的运移'


OPTIONS = {
    'jx': dict(label='x 网格数', group='网格', range=(10, 400)),
    'jz': dict(label='z 网格数', group='网格', range=(10, 800)),
    'time_days': dict(label='模拟时间', unit='天', group='时间', range=(1, 100000)),
    'porosity': dict(label='孔隙度', group='物性与求解', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性与求解', range=(1e-18, 1e-12), style='log'),
    'p': dict(label='初始压力', unit='Pa', group='物性与求解', range=(100000.0, 10000000.0)),
    's': dict(label='初始饱和度', group='物性与求解', range=(0, 1)),
    'gravity': dict(label='重力加速度', unit='m/s²', group='物性与求解', range=(-100, 0)),
    'cfl': dict(label='CFL 数', group='物性与求解', range=(0.1, 2)),
    'low_z': dict(label='低密度体 z', unit='m', group='密度异常', range=(-2, 2)),
    'high_z': dict(label='高密度体 z', unit='m', group='密度异常', range=(-2, 2)),
    'radius': dict(label='异常体半径', unit='m', group='密度异常', range=(0.05, 1)),
    'low_factor': dict(label='低密度倍数', group='密度异常', range=(0.1, 1)),
    'high_factor': dict(label='高密度倍数', group='密度异常', range=(1, 3)),
}


def draw_sketch(options):
    """画出模型区域与两个密度异常体的位置（只画示意，不做计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``low_z`` / ``high_z`` /
            ``radius`` / ``low_factor`` / ``high_factor``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意：重力驱动下的两个密度异常体')
        # 模型区域：x ∈ [-1, 1]，z ∈ [-2, 2]
        ax.add_patch(Rectangle((-1, -2), 2, 4, fill=False,
                               edgecolor='gray', lw=1.5))
        low_z = float(options['low_z'])
        high_z = float(options['high_z'])
        radius = float(options['radius'])
        for z, factor, color, name in (
                (low_z, options['low_factor'], '#e05555', '低密度'),
                (high_z, options['high_factor'], '#4575b4', '高密度')):
            ax.add_patch(Circle((0, z), radius, facecolor=color, alpha=0.35,
                                edgecolor=color))
            ax.text(0, z, f'{name}\n× {factor:g}', ha='center', va='center',
                    fontsize=9)
        ax.text(-1.35, 2.28,
                f"jx = {options['jx']}，jz = {options['jz']}",
                ha='left', va='bottom', fontsize=9)
        ax.text(-1.35, 2.02,
                f"g = {options['gravity']:g} " + r'$\mathrm{m/s^2}$',
                ha='left', va='bottom', fontsize=9, color='gray')
        ax.set_xlim(-1.4, 1.4)
        ax.set_ylim(-2.4, 2.5)
        ax.set_aspect('equal')
        ax.axis('off')

    return on_figure
