"""flow_1ph/p_evolution2d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '二维压力场演化'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9/////v7+/v7z9fXX19fNz87BwcHCvb24vsWIhYV1kKGAgIB9fHtycnJpIE1+gK7hAAAAkklEQVR42mNgGAV0BB0MxtiBAUSe//8HvPoV+v//37UKKzgKU/A3oxwbaLvLTMCKKIgChr8MCljlDXogCgy2MuEwoQaq4AYDAQXHRxWMKhhVQLyCKqiCE8w4FORA8+hSHPKc/x9AFNwKxQ7i//9mBKvIu/cOG3j7/v9//IUbP8wEZhyFHMv7DZQWoAIGo5XIYAIA7n+EVI/sbg8AAAAASUVORK5CYII='
# ** tip = '填参数后计算：对角两端定压，看 30×20 区域内的压力云图逐步演化为稳态'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(3, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(3, 200)),
    'p_high': dict(label='注入端压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'p_low': dict(label='采出端压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'p_init': dict(label='内部初始压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='物性', range=(0.0001, 10000.0)),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'v_bound': dict(label='定压单元体积', unit='m³', group='体积', range=(1, 1000000000000.0), style='log'),
    'v_inner': dict(label='内部单元体积', unit='m³', group='体积', range=(1e-06, 1000000.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(0.01, 10000000000.0), style='log'),
    'step_max': dict(label='总步数', group='时间推进', range=(1, 2000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 两个定压角点 + 网格数量.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_high`` / ``p_low``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力云图演化）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5))

        # 两个定压角点：左上高压、右下低压
        ax.plot([0], [ly], marker='o', markersize=10, color='#e05555')
        ax.plot([lx], [0], marker='o', markersize=10, color='#4575b4')
        ax.text(0, ly * 0.93, f'注入端\n{float(options["p_high"]) / 1e6:g} MPa',
                ha='left', va='top', fontsize=9, color='#e05555')
        ax.text(lx, ly * 0.07, f'采出端\n{float(options["p_low"]) / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.annotate('', xy=(lx * 0.82, ly * 0.18), xytext=(lx * 0.18, ly * 0.82),
                    arrowprops={'arrowstyle': '->', 'color': '#888888', 'lw': 1.6})
        ax.text(lx * 0.5, ly * 0.5, f'{int(options["jx"])} × {int(options["jy"])} 网格\n'
                                    f'（单元边长 1 m）',
                ha='center', va='center', fontsize=9, color='#333333')
        ax.text(lx * 0.5, -ly * 0.08, f'初始压力 {float(options["p_init"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.1, lx * 1.1)
        ax.set_ylim(-ly * 0.18, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计对角压力扩散的特征时间与当前推进的总时间.

    特征时间按 ``t ≈ L²·μ·c/K`` 估算（L 取两个定压角点的对角距离，
    ``c = dv_ratio/1e6`` 是单位体积的孔隙压缩系数）。只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``vis`` /
            ``dv_ratio`` / ``dt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        step_max = int(options['step_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 1 or jy <= 1 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    length = np.hypot(jx - 1, jy - 1)
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    t_total = dt * step_max
    return (f'对角距离 {length:.1f} m，特征扩散时间 L²·μ·c/K ≈ {t_char:.2e} s'
            f'（{t_char / 86400:.2f} 天）；当前推进 {t_total:.2e} s'
            f'（约 {t_total / t_char:.2f} 个特征时间）')
