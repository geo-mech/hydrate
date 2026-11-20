"""flow_2ph/wat_disp_oil_dfn.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '裂缝性储层水驱油（DFN）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////4///+/v729vbq6urd29zAvr6fnJ15hI1tbWxjY2NgX15YWFhVVVXNDw8cK2muG+uWAAABTklEQVR42mNgGFDg9+4BhMHighU41717BFFwd9YqBJgLZ+3cBzNhA7K57AhmHMyEQ8gKOAMUgKRCORODQhzMBGQFDRwBYDoDRDQyYCgw2AxVEAEyZgm6ArfehjZOiAJLEIFQEAGm2bYHMJSzGoDZvKgKyuF2REJpNlQFbXAF6sg+QiiYgj2sEQouEFKQYEZAAYM3IQWahBRwEVLAjSJRRsgELAqYCClgIE1BGyEFKYQUMBCjgDk8QAGfAs6dHfgVUMENlChgI6SAl5ACLgIKQjgJKCgjpCDdnICCCELetCSkgLeioxmvAua0tASqx8UBQgqmBRBQ0J5AQMF0QgqmFZCjgAlJwVRsCjgMDOAKJmCRZ10/azFMAcd/bN7kAGJI6ajQ//8TtqwFxEcgzP///++9iw7u3J979/YlmAkfsJjAgmDy/y8gUP0JMAx1AADQ35z/RTJ2GAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：两组离散裂缝作为高渗通道，看水驱油前缘如何沿裂缝推进'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(10, 300)),
    'length': dict(label='区域边长', unit='m', group='几何', range=(1, 1000)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'perm': dict(label='基质渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'q_inj': dict(label='注入流量', unit='m³/s', group='注入', range=(1e-10, 0.1), style='log'),
    'dfn_p21': dict(label='裂缝密度 P21', unit='m/m²', group='裂缝', range=(0, 10)),
    'frac_l_min': dict(label='裂缝长度下限', unit='m', group='裂缝', range=(0.1, 100)),
    'frac_l_max': dict(label='裂缝长度上限', unit='m', group='裂缝', range=(0.1, 100)),
    'dfn_l_min': dict(label='最小裂缝长度', unit='m', group='裂缝', range=(0.1, 10)),
    'frac_area_ratio': dict(label='裂缝面面积放大', group='裂缝', range=(1, 1000000.0)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 10000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'v_out': dict(label='出口单元体积', unit='m³', group='注入', range=(1000.0, 1000000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 两组方向裂缝 + 左下注入/右上出口.

    只画模型长什么样，**不做任何计算**（裂缝位置是随机生成的，示意图只表达方向）。

    Args:
        options: 参数字典（至少含 ``length`` / ``dfn_p21`` / ``frac_l_min`` /
            ``frac_l_max``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看驱替前缘）')
        ax.axis('off')

        length = float(options['length'])
        ax.add_patch(Rectangle((0, 0), length, length, fill=False,
                               edgecolor='gray', lw=1.5))
        # 示意两组方向的裂缝
        rng = np.random.default_rng(0)
        for _ in range(14):
            x0 = rng.uniform(0, length)
            y0 = rng.uniform(0, length)
            ang = rng.normal(0, 0.12) if rng.random() < 0.5 else np.pi / 2 + rng.normal(0, 0.12)
            half = float(options['frac_l_min']) / 2
            ax.plot([x0 - half * np.cos(ang), x0 + half * np.cos(ang)],
                    [y0 - half * np.sin(ang), y0 + half * np.sin(ang)],
                    color='#555555', lw=1.0)
        ax.plot([0], [0], marker='o', markersize=10, color='#4575b4')
        ax.text(0, 0, ' 注水', ha='left', va='bottom', fontsize=9,
                color='#4575b4')
        ax.plot([length], [length], marker='s', markersize=9, color='#e05555')
        ax.text(length, length, '定压出口 ', ha='right', va='bottom',
                fontsize=9, color='#e05555')
        ax.text(length / 2, -length * 0.06,
                f'{length:g} m × {length:g} m；{int(options["jx"])} × {int(options["jy"])} 网格；'
                f'P21 = {float(options["dfn_p21"]):g} m/m²，'
                f'缝长 {float(options["frac_l_min"]):g}~{float(options["frac_l_max"]):g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.08, length * 1.08)
        ax.set_ylim(-length * 0.14, length * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出裂缝面密度与网格分辨率.

    Args:
        options: 参数字典（至少含 ``dfn_p21`` / ``frac_l_max`` / ``length`` /
            ``jx``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p21 = float(options['dfn_p21'])
        l_max = float(options['frac_l_max'])
        length = float(options['length'])
        jx = float(options['jx'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p21 < 0 or l_max <= 0 or length <= 0 or jx <= 0:
        return ''
    n_est = p21 * length * length / (l_max / 2)  # 按平均缝长粗略估计条数
    return (f'P21 = {p21:g} m/m²，按平均缝长约 {l_max / 2:g} m 估计约 '
            f'{n_est:.0f} 条裂缝；单元尺寸 {length / jx:.2f} m')
