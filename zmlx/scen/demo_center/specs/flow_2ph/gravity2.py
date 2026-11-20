"""flow_2ph/gravity2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '非均匀初始的重力分异'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////70///28fXa8f/g4/P/3drH3fz+0tH8x8f8x8TB2fnWvMlxm9SKPlAOBCSuH4icAAAAfElEQVR42mNgoBbgewcBb+9CQQC6gq5VYLB+NwT4XkBXINEBBvYuYOCuuwFdgRXEhPxyMKjWxTDBaiYIzKJYwUwqmOA+asKoCaMmkGrCzKFhwmgBMhxMyIJVKLiqJDZjMJBXgtRJvBtw1HrnYbUeugk8ZyDgLEyBAsNwAgC/Keu+UDEVmAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左半部气多、右半部水多，看重力与横向梯度共同作用下的再分布'


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(5, 200)),
    'jz': dict(label='垂直网格数', group='网格', range=(5, 300)),
    'length': dict(label='水平长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='垂直高度', unit='m', group='几何', range=(10, 3000)),
    'split_x': dict(label='左右分界位置', unit='m', group='几何', range=(0, 2000)),
    's_left': dict(label='左侧 CH4 饱和度', group='初始条件', range=(0, 1)),
    's_right': dict(label='右侧 CH4 饱和度', group='初始条件', range=(0, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 10)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.1, 1000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 左右两侧不同的初始气饱和度.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``split_x`` /
            ``s_left`` / ``s_right``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看再分布）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        split = float(options['split_x'])
        ax.add_patch(Rectangle((0, 0), split, height, facecolor='#f6d5d5',
                               edgecolor='#a03030', lw=1.2))
        ax.add_patch(Rectangle((split, 0), length - split, height,
                               facecolor='#d5e3f6', edgecolor='#4575b4', lw=1.2))
        ax.text(split / 2, height / 2,
                f'CH4 = {float(options["s_left"]):g}\nH2O = {1 - float(options["s_left"]):g}',
                ha='center', va='center', fontsize=9)
        ax.text(split + (length - split) / 2, height / 2,
                f'CH4 = {float(options["s_right"]):g}\nH2O = {1 - float(options["s_right"]):g}',
                ha='center', va='center', fontsize=9)
        ax.plot([split, split], [0, height], 'k--', lw=0.8)
        ax.annotate('', xy=(length * 0.9, height * 0.12),
                    xytext=(length * 0.9, height * 0.88),
                    arrowprops={'arrowstyle': '->', 'color': '#555555',
                                'lw': 2.0})
        ax.text(length * 0.94, height * 0.5, 'g', ha='left', va='center',
                fontsize=9, color='#555555')
        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；分界 x = {split:g} m；'
                f'{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.08)
        ax.set_ylim(-height * 0.1, height * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出左右两侧的气量占比.

    Args:
        options: 参数字典（至少含 ``split_x`` / ``length`` / ``s_left`` / ``s_right``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        split = float(options['split_x'])
        length = float(options['length'])
        s_left = float(options['s_left'])
        s_right = float(options['s_right'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or not 0 <= split <= length:
        return ''
    left = split / length
    total = left * s_left + (1 - left) * s_right
    return (f'左区占水平长度 {left * 100:.0f}%；两侧平均 CH4 饱和度 '
            f'{total * 100:.1f}%（左 {s_left:g}，右 {s_right:g}）')
