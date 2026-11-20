"""thermal/thermal6.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '非均匀导热系数（随机场）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0/v749/f39/f09PTy8vLu8/Px8fHw8PDx7u7u7u7t7Ozo4OB/fn54eHi0KioBD1esAAAAqUlEQVR42mNgGCTAyBgGjBiYEGwDmDzf23cw8Pb933tw9juYAl6EWTz//yI4cHG+LbthQP7/fykYe8s+uILgciiolv3/XxLGKY5DKGiHilUK/v8DV9CMRUH5REnB6XgVVE6sLMeroBwhj0NB+aiCUQWjCkYVkKuAUAlTOZlAGVUojL+Uw1lOEippCZXVhEv7t3fh4P1fBBteXzDsWgUHgmIIzgaGUUA8AABErUFnjfQzQQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：随机场的导热系数差异下，两口热源井的加热与自然扩散'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(10, 300)),
    't_init': dict(label='初始温度', unit='K', group='温度', range=(250, 800)),
    'well_t': dict(label='热源井温', unit='K', group='温度', range=(250, 1000)),
    'well_y': dict(label='井位 ±y', unit='m', group='井', range=(1, 49)),
    'well_mc': dict(label='井点热容', unit='J/(m³·K)', group='井', range=(1000000.0, 100000000000000.0), style='log'),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'cond_hot': dict(label='高导热系数', unit='W/(m·K)', group='物性', range=(0.001, 100), style='log'),
    'cond_cold': dict(label='低导热系数', unit='W/(m·K)', group='物性', range=(1e-06, 1), style='log'),
    'threshold': dict(label='随机场阈值', group='物性', range=(0, 1)),
    'heat_years': dict(label='加热时长', unit='年', group='阶段', range=(0.01, 1000)),
    'diffuse_years': dict(label='扩散时长', unit='年', group='阶段', range=(0, 1000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 两口热源井.

    Args:
        options: 参数字典（至少含 ``well_y`` / ``well_t`` / ``cond_hot`` /
            ``cond_cold``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        wy = float(options['well_y'])
        for y in (-wy, wy):
            ax.plot([0], [y], marker='o', markersize=9, color='#e05555')
            ax.text(2, y, f'井 {float(options["well_t"]):g} K', ha='left',
                    va='center', fontsize=9, color='#e05555')
        ax.text(-45, 45, f'K高 = {float(options["cond_hot"]):g} W/(m·K)\n'
                         f'K低 = {float(options["cond_cold"]):g} W/(m·K)',
                ha='left', va='top', fontsize=8, color='#555555')
        ax.text(0, -57, f'导热系数由随机场划分；{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出两阶段总时长与导热系数对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``heat_years`` / ``diffuse_years`` /
            ``cond_hot`` / ``cond_cold``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        h = float(options['heat_years'])
        d = float(options['diffuse_years'])
        kh = float(options['cond_hot'])
        kc = float(options['cond_cold'])
    except (KeyError, TypeError, ValueError):
        return ''
    if h <= 0 or d < 0 or kc <= 0:
        return ''
    return (f'高/低导热比 {kh / kc:.0f}；加热 {h:g} 年 + 扩散 {d:g} 年 '
            f'= {h + d:g} 年')
