"""thermal/thermal7.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '各向异性导热系数'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0///4+Pj39/fy+vrx8/Pw8PDw7+/v7+/t7e3s7OyXkpJ5eXl3d3d2dna0MjK5jk30AAAAiElEQVR42mNgGCTAyEgJCzAygMnzvTmDFbyDKeDBYTBcnG/qKmxg6TyYAt6ktjQsoCkXbkIyVgXNeaMKRrqC9JXL8SsoFRQsw6cgPXD/F3F8CrKk///Hr0D+/3/RMkpMALrhK14FaakEfEE4HEYTzKgCIkpaQmU14dKeUH3BsHImVrCAYRQQDwAamAQna2cocQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：x/y 方向导热系数不同，热源温度场沿不同方向传播快慢不同'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    't_init': dict(label='初始温度', unit='K', group='温度', range=(250, 800)),
    'well_t': dict(label='井温', unit='K', group='温度', range=(250, 1000)),
    'well_mc': dict(label='井点热容', unit='J/(m³·K)', group='温度', range=(1000000.0, 100000000000000.0), style='log'),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'cond_x': dict(label='x 方向导热', unit='W/(m·K)', group='各向异性', range=(0.001, 100), style='log'),
    'cond_y': dict(label='y 方向导热', unit='W/(m·K)', group='各向异性', range=(0.001, 100), style='log'),
    'cond_z': dict(label='z 方向导热', unit='W/(m·K)', group='各向异性', range=(0.001, 100), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 1000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心热源 + 各方向导热系数.

    Args:
        options: 参数字典（至少含 ``cond_x`` / ``cond_y`` / ``cond_z`` / ``well_t``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看各向异性扩散）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        ax.plot([0], [0], marker='o', markersize=9, color='#e05555')
        ax.text(0, 0, f' {float(options["well_t"]):g} K', ha='left', va='center',
                fontsize=9, color='#e05555')
        # 方向箭头长度按导热系数示意（开方缩放）
        for (dx, dy), key, name in (((1, 0), 'cond_x', 'x'),
                                    ((0, 1), 'cond_y', 'y'),
                                    ((0, 0), 'cond_z', 'z')):
            k = float(options[key])
            length = 18.0 * (abs(k) ** 0.5) / 3 ** 0.5
            if dx or dy:
                ax.annotate('', xy=(dx * length, dy * length),
                            xytext=(0, 0),
                            arrowprops={'arrowstyle': '->', 'color': '#4575b4',
                                        'lw': 1.6})
                ax.text(dx * (length + 3), dy * (length + 3),
                        f'{name}: {k:g}', ha='left', va='bottom', fontsize=8,
                        color='#4575b4')
            else:
                ax.text(-45, -45, f'z: {k:g}（厚度方向）', ha='left',
                        va='bottom', fontsize=8, color='#4575b4')
        ax.text(0, -57, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                        f'{float(options["time_years"]):g} 年',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出各向异性比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``cond_x`` / ``cond_y`` / ``cond_z``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        kx = float(options['cond_x'])
        ky = float(options['cond_y'])
        kz = float(options['cond_z'])
    except (KeyError, TypeError, ValueError):
        return ''
    if kx <= 0 or ky <= 0 or kz <= 0:
        return ''
    return (f'导热系数 {kx:g} / {ky:g} / {kz:g} W/(m·K)；'
            f'Kx/Ky = {kx / ky:.1f}（x 方向传播最快）')
