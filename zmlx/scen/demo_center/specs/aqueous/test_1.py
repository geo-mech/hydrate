"""aqueous/test_1.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '重力驱动的CO2对流'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8/Pz5+fn/+Pj39/je2N+xr7Kik5NcgbHAXV1cXFxbW1tXV1fdPz86bbEtUoP71302AAAAuUlEQVR42mNgoBpgP7VrFRzsOo6pgCfQBQEcYzAVcOHhQUxwAFOhAWDKB4sCBRBpe/cuWIUOLgV3b969jE8B6827N6/hU8B28+7dmwQU3MSrgPnu3LlX8Toy9u7dArwKWOdOZcCrAAZGFYwqGFUwqoBkBax9rfgV5L9734BPAcu/d+++4i0ngQpeUKSAFajgG15Hvn/37iFeBRL//+GsLxwEEDWOgA85dVZZGhKowVTAVo4MyhiGFAAA0sBdT2N0bt4AAAAASUVORK5CYII='
# ** tip = '填参数后计算：底部纯水、顶部高 CO2，密度差在重力下驱动对流'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jz': dict(label='z 方向网格数', group='网格', range=(5, 300)),
    'radius': dict(label='圆形区半径', unit='m', group='初始条件', range=(0.05, 1.5)),
    'bottom_z': dict(label='底部区中心 z', unit='m', group='初始条件', range=(-2, 0)),
    'top_z': dict(label='顶部区中心 z', unit='m', group='初始条件', range=(0, 2)),
    'co2_bottom': dict(label='底部 CO2 浓度', group='初始条件', range=(0, 1)),
    'co2_top': dict(label='顶部 CO2 浓度', group='初始条件', range=(0, 1)),
    'co2_bg': dict(label='背景 CO2 浓度', group='初始条件', range=(0, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 100000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 底部纯水区 + 顶部高 CO2 区.

    Args:
        options: 参数字典（至少含 ``radius`` / ``bottom_z`` / ``top_z`` /
            ``co2_bottom`` / ``co2_top`` / ``co2_bg``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流）')
        ax.axis('off')
        ax.add_patch(Rectangle((-1, -2), 2, 4, fill=False,
                               edgecolor='gray', lw=1.5))
        r = float(options['radius'])
        for z, c, name, color in ((float(options['bottom_z']), options['co2_bottom'],
                                   '纯水', '#4575b4'),
                                  (float(options['top_z']), options['co2_top'],
                                   '高 CO2', '#e05555')):
            ax.add_patch(Circle((0, z), r, facecolor=color, edgecolor='none',
                                alpha=0.65))
            ax.text(0, z, f'{name}\nco2 = {float(c):g}', ha='center',
                    va='center', fontsize=8, color='white')
        ax.text(0.95, 0, f'背景 co2 = {float(options["co2_bg"]):g}',
                ha='right', va='center', fontsize=9, color='#555555')
        ax.annotate('', xy=(-0.55, 1.4), xytext=(-0.55, -1.4),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(-0.62, 0, '密度差驱动对流', rotation=90, ha='right',
                va='center', fontsize=8, color='gray')
        ax.text(0, -2.15, f'{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-1.15, 1.15)
        ax.set_ylim(-2.3, 2.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出三个区的 CO2 浓度对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``co2_bottom`` / ``co2_top`` / ``co2_bg`` /
            ``radius``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        cb = float(options['co2_bottom'])
        ct = float(options['co2_top'])
        cg = float(options['co2_bg'])
        r = float(options['radius'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'底部 co2 = {cb:g}，顶部 co2 = {ct:g}，背景 = {cg:g}；'
            f'圆形区半径 {r:g} m（占剖面高度 {r:.2g}/4 m）')
