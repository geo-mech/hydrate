"""flow_2ph/gas_prod.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '气藏降压开采（背斜）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////4///o6PHP6P7+1NO50Oz/wsL2wcHRwc/yvb3mtLWbs9GIp8WikJCIjo6HWFk8+AY8AAABGklEQVR42mNgGAUjF7CsWrUAv4r///ErEP3/PxCfvN7f9X/vP8Itz/fLhf+Ty/oHuOSZ/rpUei2Z7nJfAYeC/VMqy8vdy6d7/sZhwRfPcjCY4o/dkrdu0yEKKkvuYZPnv1IOB74fsCj4645QUHIfU15+STkS8PqI4cVfnsgKpqxH92r/kunICio9f6DKc39DMQBoRP4GFAXvXaajKqh0+YdiwZXMcjQwzRfJEr1f7uUYoGQ9LFo17v9CtwBiyfq/TWAF92+5zMQKXNb+hQQBiwsO4MQC8cH/f39h4N///+/vw8D7///BCvbs3n369FEgOA0Eu3fvAYIYINgDFD8DVmCMB4AVhOIBxJmwGzfYA1bwDg8YLYxGwRAEANUYDhM0LZQaAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：背斜顶部定压生产，看气-水两相如何向井筒流动'


import numpy as np


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(10, 300)),
    'jz': dict(label='垂直网格数', group='网格', range=(10, 200)),
    'perm_h': dict(label='水平渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'perm_v': dict(label='垂直渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'topo_amp': dict(label='地形起伏幅度', unit='m', group='几何', range=(1, 50)),
    'topo_period': dict(label='地形周期参数', unit='m', group='几何', range=(10, 200)),
    'porosity': dict(label='储层孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'p_res': dict(label='地层压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_well': dict(label='井底压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'interface_z': dict(label='气-水界面', unit='m', group='初始条件', range=(-15, 15)),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进', range=(0.001, 1000000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'boundary_x': dict(label='定压边界位置', unit='m', group='边界', range=(10, 50)),
    'well_radius': dict(label='生产井半径', unit='m', group='边界', range=(0.01, 2)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(1, 10000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：背斜构造 + 气/水分布 + 顶部生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``topo_amp`` /
            ``interface_z`` / ``p_res`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Polygon

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看开采过程）')
        ax.axis('off')

        amp = float(options['topo_amp'])
        # 区域 x: -50~50, z: -15~15，再叠加余弦起伏
        xs = np.linspace(-50, 50, 200)
        top = 15 + amp * np.cos(xs * np.pi / 50)
        bottom = np.full_like(xs, -15)
        # 气区（上半）：用浅红填充；水区（下半）：浅蓝
        ax.fill_between(xs, -5, top, color='#f6d5d5')
        ax.fill_between(xs, bottom, -5, color='#d5e3f6')
        ax.plot(xs, top, color='gray', lw=1.2)
        ax.plot(xs, bottom, color='gray', lw=1.2)
        ax.plot([-50, 50], [-5, -5], 'k--', lw=0.8)
        ax.text(0, 22, '气', ha='center', va='center', fontsize=11, color='#a03030')
        ax.text(0, -12, '水', ha='center', va='center', fontsize=11, color='#4575b4')
        ax.plot([0], [15 + amp], marker='v', markersize=12, color='#e05555')
        ax.text(0, 15 + amp, f' 生产井\n {float(options["p_well"]) / 1e6:g} MPa',
                ha='left', va='top', fontsize=9, color='#e05555')
        ax.text(-48, 18, f'地层压力 {float(options["p_res"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#555555')
        ax.text(0, -20,
                f'水平 100 m × 垂直 30 m（起伏 ±{amp:g} m）；'
                f'{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-55, 55)
        ax.set_ylim(-26, 34)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出生产压差与井底压力对应的压降幅度.

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_res = float(options['p_res'])
        p_well = float(options['p_well'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_res <= 0 or p_well <= 0:
        return ''
    return (f'生产压差 {abs(p_res - p_well) / 1e6:.2f} MPa'
            f'（地层 {p_res / 1e6:g} MPa，井底 {p_well / 1e6:g} MPa）')
