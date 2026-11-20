"""thermal/thermal3.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '点状冷源导热'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+4uH/3tb/0tL/z87/y8v/ysr+yMv+xsb5wMC5wsLAkpK8jY2hoaeDhYUyQ4t44dGuAAAAmElEQVR42mNgGBqA8R1OcAGsgOvwTByg8wFEwUZnY+xAA6rgYGsadmAJVxCKFYSNKhhVQLGC8DICCoJUSvEqCNG6oo5XQdD//8WleBSEa/3//wmvAl0CCsJc/v9fhE9BaFH9L/yODDdSwu/N0PLy0QQzqoBWCkJhCg514ACeUAUbFAWxA2GogtdncIA9EAUMq3ACgSFSLwMABuxLUW9SM7QAAAAASUVORK5CYII='
# ** tip = '填参数后计算：区域初始高温，中心一个恒温冷点，看热量向冷源汇聚'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    't_init': dict(label='初始温度', unit='K', group='温度', range=(250, 800)),
    't_cold': dict(label='冷源温度', unit='K', group='温度', range=(250, 800)),
    'cold_mc': dict(label='冷源热容', unit='J/(m³·K)', group='温度', range=(1000000.0, 100000000000000.0), style='log'),
    'cold_x': dict(label='冷源位置 x', unit='m', group='几何', range=(-50, 50)),
    'cold_y': dict(label='冷源位置 y', unit='m', group='几何', range=(-50, 50)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'heat_cond': dict(label='热导率', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心冷源.

    Args:
        options: 参数字典（至少含 ``cold_x`` / ``cold_y`` / ``t_cold`` / ``t_init``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f6d5d5',
                               edgecolor='gray', lw=1.2))
        ax.text(-45, 45, f'{float(options["t_init"]):g} K', ha='left',
                va='top', fontsize=9, color='#a03030')
        ax.plot([float(options['cold_x'])], [float(options['cold_y'])],
                marker='o', markersize=10, color='#4575b4')
        ax.text(float(options['cold_x']), float(options['cold_y']),
                f' 冷源 {float(options["t_cold"]):g} K', ha='left', va='center',
                fontsize=9, color='#4575b4')
        ax.text(-45, -45, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                          f'{float(options["time_years"]):g} 年',
                ha='left', va='bottom', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-58, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出热扩散特征时间（纯提示，不参与计算）.

    距离取冷源到边界的距离，``t ≈ L²·ρc/K``。

    Args:
        options: 参数字典（至少含 ``denc`` / ``heat_cond`` / ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        denc = float(options['denc'])
        k = float(options['heat_cond'])
        years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if denc <= 0 or k <= 0 or years <= 0:
        return ''
    L = 50.0
    t = L * L * denc / k
    return (f'冷源到边界 50 m，特征扩散时间 L²·ρc/K ≈ {t:.2e} s'
            f'（{t / 86400 / 365:.1f} 年），模拟 {years:g} 年')
