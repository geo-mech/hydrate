"""aqueous/test_2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '对流 + 扩散（水平面）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////x8/Xn5+fm5ubVy9C0tLSauNmwr6+rqKigoKCWmJuZlJSNjpBuZ2c6b7KEPlmJsxh7AAAAkklEQVR42mNgoAuYtQoHmK0Almf62oEDxB6AKLiAy2iWBWCKGacCjg0ETGAfVYBfAXMwAQX7/2/Aq4Dl//8veBVw////gzITGP7//4BfAceP0dgc9gq8EvArYHv3TgCvArl37x7gVeBHSAEfIQUE3cBgljAam5QpoKA6gFYoTF9LQ7GCcGiVxLDmDA6wx4BhpAAAx5mpEY7/lFkAAAAASUVORK5CYII='
# ** tip = '填参数后计算：两个 CO2 浓度异常区，密度差驱动对流、组分同时扩散'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    'radius': dict(label='异常区半径', unit='m', group='初始条件', range=(0.5, 20)),
    'co2_bottom': dict(label='左下区 CO2 浓度', group='初始条件', range=(0, 1)),
    'co2_top': dict(label='右上区 CO2 浓度', group='初始条件', range=(0, 1)),
    'co2_bg': dict(label='背景 CO2 浓度', group='初始条件', range=(0, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-05), style='log'),
    'cfl': dict(label='流动 CFL 数', group='时间推进', range=(0.01, 2)),
    'diff_cfl': dict(label='扩散 CFL 数', group='时间推进', range=(0.01, 2)),
    'dt': dict(label='初始步长', unit='s', group='时间推进', range=(0.01, 1000000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1, 1000000000000.0), style='log'),
    'step_max': dict(label='最大步数', group='时间推进', range=(1, 10000)),
    'gravity_y': dict(label='重力加速度 (y)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形平面 + 两个 CO2 浓度异常圆区.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` /
            ``co2_bottom`` / ``co2_top`` / ``co2_bg``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流-扩散）')
        ax.axis('off')
        jx, jy = float(options['jx']), float(options['jy'])
        ax.add_patch(Rectangle((0, 0), jx, jy, fill=False,
                               edgecolor='gray', lw=1.5))
        r = float(options['radius'])
        ax.add_patch(Circle((jx * 0.3, jy * 0.3), r, facecolor='#4575b4',
                            edgecolor='none', alpha=0.7))
        ax.text(jx * 0.3, jy * 0.3, f'co2={float(options["co2_bottom"]):g}',
                ha='center', va='center', fontsize=8, color='white')
        ax.add_patch(Circle((jx * 0.7, jy * 0.7), r, facecolor='#e05555',
                            edgecolor='none', alpha=0.7))
        ax.text(jx * 0.7, jy * 0.7, f'co2={float(options["co2_top"]):g}',
                ha='center', va='center', fontsize=8, color='white')
        ax.text(jx / 2, jy * 0.5, f'背景 co2={float(options["co2_bg"]):g}',
                ha='center', va='center', fontsize=9, color='#555555')
        ax.text(jx / 2, -jy * 0.06, f'{int(jx)} × {int(jy)} 网格，'
                                    f'半径 {r:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-jx * 0.05, jx * 1.05)
        ax.set_ylim(-jy * 0.12, jy * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出圆形异常区的扩散特征时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``radius`` / ``diff``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        diff = float(options['diff'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or diff <= 0:
        return ''
    t = r * r / diff
    return f'扩散特征时间 r²/d ≈ {t:.2e} s（{t / 86400:.2f} 天）'
