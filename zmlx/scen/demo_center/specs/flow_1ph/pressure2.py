"""flow_1ph/pressure2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '一注一采与压降漏斗'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////y///j8v7S8P7W5/rU5/rU5/nS5/rQ5vrO4fanyuqYuuCTosfWAAAAAHcAAGsAH+8BAAAA0ElEQVR42mNgGByAezcOsBGqgP8dDvAbqoBvgaIgNiDwGmbChhQXbEARrmDj9A5swBGhYGooFhAxqmBUARhktGFVEDkzFSJf4eLSjkVBeJOQBURBo4CgBBYFETJ3hSEKJvz/w4lFwWTfu4cgbpk4/4MGNgVz716CKIjkfzAVmxW8d5khroyUVCrFpsBQwRLihpCJGli92WEBC47K6dgDKm00wYwqwK0gHEnBTKyg8DWB0p4BruDUrlVYwOpVcAXv/2MF/2AVCiOuukqAYRTAAACJIhNtVE4WeAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左注（3 MPa）右采（1 MPa），初始/边界 2 MPa，看压力场与压降漏斗'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 200)),
    'p_bound': dict(label='边界/初始压力', unit='Pa', group='边界与井', range=(100000.0, 100000000.0), style='log'),
    'p_well1': dict(label='注水井压力', unit='Pa', group='边界与井', range=(100000.0, 100000000.0), style='log'),
    'p_well2': dict(label='生产井压力', unit='Pa', group='边界与井', range=(100000.0, 100000000.0), style='log'),
    'well1_x': dict(label='注水井 x 相对位置', group='井位', range=(0, 1)),
    'well1_y': dict(label='注水井 y 相对位置', group='井位', range=(0, 1)),
    'well2_x': dict(label='生产井 x 相对位置', group='井位', range=(0, 1)),
    'well2_y': dict(label='生产井 y 相对位置', group='井位', range=(0, 1)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='物性', range=(0.0001, 10000.0)),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'v_bound': dict(label='定压单元体积', unit='m³', group='体积', range=(1, 1000000000000.0), style='log'),
    'v_inner': dict(label='内部单元体积', unit='m³', group='体积', range=(1e-06, 1000000.0)),
    'dt': dict(label='初始步长', unit='s', group='时间推进', range=(0.01, 1000000000000.0), style='log'),
    'dv_rela': dict(label='体积变化容差', group='时间推进', range=(0.01, 2)),
    'step_max': dict(label='总步数', group='时间推进', range=(1, 2000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 四周定压边界 + 左注水井 / 右生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_bound`` / ``p_well1`` /
            ``p_well2`` / ``well1_x`` / ``well1_y`` / ``well2_x`` /
            ``well2_y``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 两口井分别按注水井（红圆）与生产井
        （蓝倒三角）显示各自压力，不再共用一个 ``p_well``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看一注一采压力场）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        ax.add_patch(Rectangle((0, 0), lx, ly, facecolor='#dbe7f3',
                               edgecolor='#4575b4', lw=3))

        for ix, iy, p, name, marker, color in (
                (options['well1_x'], options['well1_y'], options['p_well1'],
                 '注水井', 'o', '#e05555'),
                (options['well2_x'], options['well2_y'], options['p_well2'],
                 '生产井', 'v', '#1f4e79')):
            wx, wy = float(ix) * lx, float(iy) * ly
            ax.plot([wx], [wy], marker=marker, markersize=10, color=color,
                    markeredgecolor='white', markeredgewidth=1.2)
            ax.text(wx + lx * 0.02, wy, f'{name}\n{float(p) / 1e6:g} MPa',
                    ha='left', va='center', fontsize=9, color=color)
        ax.text(lx / 2, ly * 0.93,
                f'四周定压/初始 {float(options["p_bound"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#4575b4')
        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}；左注右采',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.08, lx * 1.08)
        ax.set_ylim(-ly * 0.16, ly * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出注采压力、两井间距、扩散特征时间与初始步长.

    特征时间按 ``t ≈ L²·μ·c/K`` 估算（L 取区域半宽，``c = dv_ratio/1e6``）。
    只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_well1`` / ``p_well2`` /
            ``well1_x`` / ``well1_y`` / ``well2_x`` / ``well2_y`` / ``perm`` /
            ``vis`` / ``dv_ratio`` / ``dt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 提示里补注水井 / 生产井各自压力；
        初始 dt 改为 1 s 后不再用 ``dt*step_max`` 估算总时间（dt 会自适应放大），
        只报初始 dt 与步数。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        p_well1 = float(options['p_well1'])
        p_well2 = float(options['p_well2'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        step_max = int(options['step_max'])
        dx = (float(options['well2_x']) - float(options['well1_x'])) * jx
        dy = (float(options['well2_y']) - float(options['well1_y'])) * jy
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 1 or jy <= 1 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    dist = np.hypot(dx, dy)
    length = min(jx, jy) / 2.0
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    return (f'注水井 {p_well1 / 1e6:g} MPa / 生产井 {p_well2 / 1e6:g} MPa；'
            f'两井间距 {dist:.1f} m（区域半宽 {length:g} m）；'
            f'压力扩散特征时间 L²·μ·c/K ≈ {t_char:.2e} s'
            f'（{t_char / 86400:.2f} 天）；初始 dt = {dt:g} s，共 {step_max} 步'
            f'（dt 自适应放大）')
