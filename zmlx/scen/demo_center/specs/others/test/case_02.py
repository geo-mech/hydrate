"""others/test/case_02.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '静水压力场（重力驱动）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8//zy+fLt9+3p9Onh8OHb69vV6NXP5M/J4MnF38XA3MC+2r6RvpE1gjULZwsIftAhAAAA3ElEQVR42mNgGAWjYBQMEOD9jwNcgMgz8l06erwrJ3P5sZU1UR3Ljs2qiZp+dEVXTJXvAwGoggsLJrlLiiZNTNUQdymcmKbJFtTY4i6hxotQcPholY/H1MMzoq3KlhzpjLFs3bysyjpSF0nBlixr85bN7dFaaUs2d3hrlm5alqUdMQIVHMmycW8BBhRQweEOH4gC5IA6tCUTaMKmdi/N1MmbK7w1ShZNzdTykEUoaCg0ExcJLAhRZzNOLHQVZ3UqSDZjV0XExf//7///AxEgAGZCWBcERvPCKBiCAABGOtU/ePXamAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：均匀 2 MPa 的一维管道在 x 方向重力下演化为线性静水压力梯度'

OPTIONS = {
    'n': dict(label='x 方向节点数', group='网格', range=(5, 500)),
    'length': dict(label='管道长度', unit='m', group='几何', range=(1.0, 1000.0)),
    'p_init': dict(label='初始均匀压力', unit='Pa', group='边界',
                   style='log', range=(100000.0, 100000000.0)),
    'gravity_x': dict(label='x 方向重力加速度', unit='m/s²', group='边界',
                      range=(-100.0, 100.0)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性',
                         style='log', range=(10000000.0, 10000000000.0)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1e-18, 1e-12)),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.01, 1.0)),
    'density': dict(label='水的密度', unit='kg/m³', group='流体',
                    range=(900.0, 1100.0)),
    'viscosity': dict(label='水的粘度', unit='Pa·s', group='流体',
                      style='log', range=(1e-5, 1e-2)),
    'time_days': dict(label='模拟时长', unit='天', group='求解控制',
                      range=(0.1, 10000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：水平管道 + x 方向重力 + 初始均匀压力.

    Args:
        options: 参数字典（至少含 ``n`` / ``length`` / ``p_init`` /
            ``gravity_x``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力演化）')
        ax.axis('off')

        ax.add_patch(Rectangle((0.1, 0.4), 0.8, 0.2, facecolor='#eaf3ea',
                               edgecolor='#4a8f4a', lw=1.6))
        n = min(int(options['n']), 20)
        for i in range(1, n):
            x = 0.1 + 0.8 * i / n
            ax.plot([x, x], [0.4, 0.6], color='#b5d3b5', lw=0.6)

        gravity_x = float(options['gravity_x'])
        direction = -1.0 if gravity_x < 0 else 1.0
        ax.annotate('', xy=(0.5 + 0.3 * direction, 0.78),
                    xytext=(0.5 - 0.3 * direction, 0.78),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555',
                                'lw': 1.6})
        ax.text(0.5, 0.82, f'重力 g = {gravity_x:g} m/s^2（沿 x 方向）',
                ha='center', va='bottom', fontsize=9, color='#e05555')
        ax.text(0.1, 0.34,
                f'初始均匀压力 {float(options["p_init"]) / 1e6:g} MPa',
                ha='left', va='top', fontsize=9, color='#4a8f4a')
        ax.text(0.5, 0.24,
                f'管道长度 {float(options["length"]):g} m；'
                f'{int(options["n"])} 个节点（截面 1 m × 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0.15, 0.95)

    return on_figure


def hint(options):
    """给出静水压力梯度与平衡时间估计（纯提示，不参与计算）.

    稳态压力梯度 ``ρg``；压力扩散时间按 ``t ≈ μ φ L² / (k K)`` 估计。

    Args:
        options: 参数字典（至少含 ``length`` / ``gravity_x`` /
            ``porosity`` / ``pore_modulus`` / ``perm`` / ``viscosity`` /
            ``density`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        gravity_x = float(options['gravity_x'])
        porosity = float(options['porosity'])
        pore_modulus = float(options['pore_modulus'])
        perm = float(options['perm'])
        viscosity = float(options['viscosity'])
        density = float(options['density'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if (length <= 0 or porosity <= 0 or pore_modulus <= 0 or perm <= 0
            or viscosity <= 0 or density <= 0 or time_days <= 0):
        return ''
    grad = density * abs(gravity_x)
    t_diff = viscosity * porosity * length ** 2 / (perm * pore_modulus)
    if grad <= 0:
        return f'重力为 0，压力场不会演化；压力扩散时间 ≈ {t_diff / 86400:.2f} 天'
    return (f'静水梯度 ρg = {grad:.3g} Pa/m，两端压差 ≈ {grad * length / 1e6:.3g} MPa；'
            f'压力扩散时间 ≈ {t_diff / 86400:.2f} 天（模拟 {time_days:g} 天）')
