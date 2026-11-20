"""flow_thermal/heat_convection.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '热-流自然对流'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9/f35+fvu7e3k5Oa7truamZx4b29BcrTTOzthYWHbKirVDAxYWFgvZq4ZTI0dqoogAAAAyUlEQVR42mNgoB8IS0MFGAquoaqINUBXsACVy46h4BIqlwtDwcVBo0BYAb8Ci/8/HPApYPn/7v1XfAr4Xrx7914Bj4L4vnfv+gPwKMgHKWigRAFBK4COfPGekDe/4A0ojfc/DPAHNdNQSA+jCqingMkFvwLmOWeO4lVgc3r3ngn4FMzZvXv3ETwKmE8DFZzEo4AVpGA3IQWn8aVqQlaAHXkYnwLuM7vPBOANyewzU4ZweiBYHRCsUO5WrUIGtQroClRcUIAzw8gCAFStkyppBI+NAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：冷区下沉、热区上升，看密度差驱动的自然对流'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jz': dict(label='z 方向网格数', group='网格', range=(5, 300)),
    't_low': dict(label='低温区温度', unit='K', group='温度', range=(250, 600)),
    't_high': dict(label='高温区温度', unit='K', group='温度', range=(250, 600)),
    't_ambient': dict(label='环境温度', unit='K', group='温度', range=(250, 600)),
    'low_x': dict(label='冷区中心 x', unit='m', group='冷热区', range=(-0.6, 0.6)),
    'low_z': dict(label='冷区中心 z', unit='m', group='冷热区', range=(-1, 1)),
    'high_x': dict(label='热区中心 x', unit='m', group='冷热区', range=(-0.6, 0.6)),
    'high_z': dict(label='热区中心 z', unit='m', group='冷热区', range=(-1, 1)),
    'r_low': dict(label='冷区半径', unit='m', group='冷热区', range=(0.01, 1)),
    'r_high': dict(label='热区半径', unit='m', group='冷热区', range=(0.01, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 100000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 冷热两个圆形区域 + 对流方向.

    Args:
        options: 参数字典（至少含 ``t_low`` / ``t_high`` / ``low_x`` /
            ``low_z`` / ``high_x`` / ``high_z`` / ``r_low`` / ``r_high``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流）')
        ax.axis('off')
        ax.add_patch(Rectangle((-0.6, -1), 1.2, 2, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Circle((float(options['low_x']), float(options['low_z'])),
                            float(options['r_low']), facecolor='#4575b4',
                            edgecolor='none', alpha=0.7))
        ax.text(float(options['low_x']), float(options['low_z']),
                f'{float(options["t_low"]):g} K\n冷', ha='center', va='center',
                fontsize=8, color='white')
        ax.add_patch(Circle((float(options['high_x']), float(options['high_z'])),
                            float(options['r_high']), facecolor='#e05555',
                            edgecolor='none', alpha=0.8))
        ax.text(float(options['high_x']), float(options['high_z']),
                f'{float(options["t_high"]):g} K\n热', ha='center', va='center',
                fontsize=8, color='white')
        ax.annotate('', xy=(-0.45, -0.7), xytext=(-0.45, 0.7),
                    arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 1.6})
        ax.text(-0.52, 0, '冷的下沉', rotation=90, ha='right', va='center',
                fontsize=8, color='#4575b4')
        ax.annotate('', xy=(0.45, 0.7), xytext=(0.45, -0.7),
                    arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 1.6})
        ax.text(0.52, 0, '热的上升', rotation=90, ha='left', va='center',
                fontsize=8, color='#e05555')
        ax.text(0, -1.12, f'{int(options["jx"])} × {int(options["jz"])} 网格；'
                          f'环境 {float(options["t_ambient"]):g} K',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.75, 0.75)
        ax.set_ylim(-1.25, 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出冷热温差与当前模拟总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``t_low`` / ``t_high`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        t_low = float(options['t_low'])
        t_high = float(options['t_high'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冷热温差 {abs(t_high - t_low):g} K；模拟 {time_days:g} 天')
