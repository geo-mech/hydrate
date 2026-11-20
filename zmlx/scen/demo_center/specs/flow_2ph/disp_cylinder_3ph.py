"""flow_2ph/disp_cylinder_3ph.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '圆柱三相驱替'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///l7OzS0tLR0dHHzcy+vr6nq6uIiIiFk5O3dnZ3d3dbWlq+FhYAJ4sAAW9uZO52AAAAcklEQVR42mNgGCmAZTdO4ABWwNHkbIwVmGg0QBQ44DQbqiABlwK2UQWjCpAAKwEFXEsnCIAVBOBQwHt3AZjmLBTAYcJdsApG9v8PCCj4h1MB2Ao8CpYW4FcA9SYeBWyjCkYVYBak7P/+nMEBJjCMgkEEABaEfHFyVXifAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：注水驱动气-油混合物，看三相在圆柱模型中的流动差异'


import numpy as np


OPTIONS = {
    'jx': dict(label='轴向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='径向网格数', group='网格', range=(3, 200)),
    'length': dict(label='轴向长度', unit='m', group='几何', range=(0.01, 100)),
    'r_max': dict(label='径向半径', unit='m', group='几何', range=(0.01, 10)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'q_inj': dict(label='注水流量', unit='m³/s', group='注入与边界', range=(1e-09, 0.01), style='log'),
    's_gas': dict(label='初始气饱和度', group='初始条件', range=(0, 1)),
    's_oil': dict(label='初始油饱和度', group='初始条件', range=(0, 1)),
    'time_forward': dict(label='模拟时长', unit='s', group='时间推进', range=(1, 1000000000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1, 100000000.0), style='log'),
    'v_out': dict(label='出口单元体积', unit='m³', group='注入与边界', range=(1000.0, 1000000000000.0), style='log'),
    'gas_den': dict(label='气相密度', unit='kg/m³', group='流体', range=(1, 2000)),
    'gas_vis': dict(label='气相粘度', unit='Pa·s', group='流体', range=(1e-06, 10), style='log'),
    'oil_den': dict(label='油相密度', unit='kg/m³', group='流体', range=(1, 2000)),
    'oil_vis': dict(label='油相粘度', unit='Pa·s', group='流体', range=(1e-05, 10), style='log'),
    'water_den': dict(label='水相密度', unit='kg/m³', group='流体', range=(500, 1500)),
    'water_vis': dict(label='水相粘度', unit='Pa·s', group='流体', range=(1e-06, 1), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱截面（轴向 × 径向）+ 左侧注水 + 右侧定压.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``r_max`` / ``q_inj`` /
            ``s_gas`` / ``s_oil``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看三相驱替）')
        ax.axis('off')

        length = float(options['length'])
        r_max = float(options['r_max'])
        ax.add_patch(Rectangle((0, 0), length, r_max, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0), length * 0.06, r_max * 0.5,
                               facecolor='#4575b4', edgecolor='none'))
        ax.text(length * 0.03, r_max * 0.55, '注水', ha='center', va='bottom',
                fontsize=9, color='#4575b4')
        ax.plot([length], [r_max / 2], marker='>', markersize=12,
                color='#e05555')
        ax.annotate('', xy=(length * 0.9, r_max * 0.25),
                    xytext=(length * 0.12, r_max * 0.25),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(length / 2, r_max * 0.32,
                f'初始：气 {float(options["s_gas"]):g}，油 {float(options["s_oil"]):g}',
                ha='center', va='bottom', fontsize=9, color='#555555')
        ax.text(length / 2, -r_max * 0.12,
                f'轴向 {length:g} m × 径向 {r_max:g} m；'
                f'{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.08, length * 1.08)
        ax.set_ylim(-r_max * 0.22, r_max * 1.15)

    return on_figure


def hint(options):
    """按当前参数估计注入孔隙体积倍数与初始饱和度合计.

    Args:
        options: 参数字典（至少含 ``length`` / ``r_max`` / ``porosity`` /
            ``q_inj`` / ``time_forward`` / ``s_gas`` / ``s_oil``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        r_max = float(options['r_max'])
        porosity = float(options['porosity'])
        q_inj = float(options['q_inj'])
        time_forward = float(options['time_forward'])
        s_gas = float(options['s_gas'])
        s_oil = float(options['s_oil'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or r_max <= 0 or porosity <= 0 or time_forward <= 0:
        return ''
    pore_volume = np.pi * r_max ** 2 * length * porosity
    injected = q_inj * time_forward
    s_water = 1.0 - s_gas - s_oil
    text = (f'孔隙体积 ≈ {pore_volume:.3g} m³；模拟 {time_forward:.3g} s 注入 '
            f'{injected:.3g} m³ ≈ {injected / pore_volume:.2f} 倍孔隙体积')
    if s_water < 0:
        text += '；⚠️ 初始气+油饱和度已超过 1，水饱和度将为负'
    return text
