"""flow_2ph/gas_mig.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '天然气浮力运移成藏'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////5///39vbr6+vp5eXk5OStqKjTdHTiaGhoaGhjY2NiYmKKW1tTU1PNOTmoKSnN3pahAAAAqElEQVR42mNgoBa4tRsF7LqIJs98QQkFKFxFVzABTWAquoINqHwBQgoYRhWMKhhVMKpgVMHQVZD+PAGvAv937947YFewAEQy/uvo6PuIwwQBIMn+oqOj4zmIr7AUa5XEB5Tv6AMLTEFXcC0NCPLfAcF7ECsNvVJjAIvOf//////300DMBKyVJ5IVWAETxJFMeOrfd0ADHuCroNn/vfuOvwoPCwsgtdoHAFOBg4NI223dAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：深部气源在浮力下向上运移，看 6 年后的聚集形态'


import numpy as np


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(5, 200)),
    'jz': dict(label='垂直网格数', group='网格', range=(5, 300)),
    'length': dict(label='水平长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='垂直高度', unit='m', group='几何', range=(10, 3000)),
    'source_x': dict(label='气源中心 x', unit='m', group='气源', range=(0, 2000)),
    'source_z': dict(label='气源中心 z', unit='m', group='气源', range=(-3000, 0)),
    'source_r': dict(label='气源半径', unit='m', group='气源', range=(1, 500)),
    'porosity': dict(label='背景孔隙度', group='物性', range=(0.01, 0.6)),
    'source_porosity': dict(label='气源区孔隙度', group='物性', range=(0.01, 1)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    't_surface': dict(label='地表温度', unit='K', group='温压场', range=(250, 350)),
    't_grad': dict(label='地温梯度', unit='K/m', group='温压场', range=(0, 0.2)),
    'p_surface': dict(label='地表压力', unit='Pa', group='温压场', range=(100000.0, 100000000.0), style='log'),
    'p_grad': dict(label='静水压力梯度', unit='Pa/m', group='温压场', range=(1000, 20000)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 10)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.1, 1000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 深部气源 + 浮力方向.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        sx = float(options['source_x'])
        sz = float(options['source_z'])
        sr = float(options['source_r'])
        ax.add_patch(Rectangle((0, 0), length, height, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.annotate('', xy=(length * 0.92, height * 0.25),
                    xytext=(length * 0.92, height * 0.85),
                    arrowprops={'arrowstyle': '->', 'color': '#555555',
                                'lw': 2.0})
        ax.text(length * 0.95, height * 0.55, '浮力', ha='left', va='center',
                fontsize=9, color='#555555')
        if sr > 0:
            ax.add_patch(Circle((sx, sz + height), sr, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.0, alpha=0.6))
            ax.text(sx, sz + height, '气源', ha='center', va='center',
                    fontsize=9, color='white')
        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；{int(options["jx"])} × {int(options["jz"])} 网格；'
                f'气源 r = {sr:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.12)
        ax.set_ylim(-height * 0.1, height * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计气源区占剖面面积比与网格分辨率.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``length`` / ``height`` /
            ``source_r``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jz = float(options['jz'])
        length = float(options['length'])
        height = float(options['height'])
        sr = float(options['source_r'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or length <= 0 or height <= 0 or sr < 0:
        return ''
    text = (f'单元 {length / jx:.1f} × {height / jz:.1f} m；'
            f'气源占剖面面积 {np.pi * sr ** 2 / (length * height) * 100:.2f}%')
    return text
