"""flow_1ph/diffusion3.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '双溶质扩散：A/B + 重力'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////v3///r7u3X19e+wb+vr6+qqqqoqKiera2fn5+Xl5eUlJRycnKqHBwKMXmCfF4PAAAA0klEQVR42mNgGCrAZs8ZLGCPAVzB2fA0TJAeewCuYCtWc1k3wJk7GLHIM3IgKcBqwhBXwBhMQMH9/x/wKuD9//8vXgX8////F8CnQB6owIEiE1j///+D1w3O8f8T8ClgCiIQUFwEQpI5gYACUwUCChIIRJYWgdhkCSCgAOECHAoWEEgw5nhTFEsKcyBeBffePcWbJnnfvXuLV4Heu3fvDAgpcMCngA+oQAGfApZ3717izzi+bwOGU/YnRwGhcpJgSbv+LjZwH5H+WFywAoZRMLgAALGjn85ReroPAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：溶质 A / B 各自扩散并受重力分层影响，可调位置、扩散系数与重力'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(2, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(2, 200)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'd_a': dict(label='溶质A扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-06), style='log'),
    'd_b': dict(label='溶质B扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-06), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='初始条件', range=(100000.0, 10000000.0), style='line'),
    's_a': dict(label='溶质A初始浓度', group='初始条件', range=(0, 1)),
    's_b': dict(label='溶质B初始浓度', group='初始条件', range=(0, 1)),
    'fx_a': dict(label='A 斑块 x 比例', group='初始条件', range=(0, 1)),
    'fy_a': dict(label='A 斑块 y 比例', group='初始条件', range=(0, 1)),
    'fx_b': dict(label='B 斑块 x 比例', group='初始条件', range=(0, 1)),
    'fy_b': dict(label='B 斑块 y 比例', group='初始条件', range=(0, 1)),
    'radius': dict(label='斑块半径', unit='m', group='初始条件', range=(0, 50)),
    'gravity': dict(label='重力加速度', unit='m/s²', group='重力', range=(0, 30)),
    'step_max': dict(label='总步数', group='求解控制', range=(1, 10000)),
    'dt': dict(label='初始步长', unit='s', group='求解控制', range=(0.001, 1000000.0), style='log'),
    'cfl_flow': dict(label='渗流 CFL 数', group='求解控制', range=(0.01, 2)),
    'cfl_diff': dict(label='扩散 CFL 数', group='求解控制', range=(0.01, 2)),
    'dt_max': dict(label='步长上限', unit='s', group='求解控制', range=(1, 1000000000000.0), style='log'),
    'show_every': dict(label='绘图间隔', unit='步', group='求解控制', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 两个不同溶质的斑块 + 重力方向.

    只画模型长什么样（区域尺寸、A/B 的位置与初始浓度），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s_a`` / ``s_b`` /
            ``d_a`` / ``d_b`` / ``gravity`` 与四个比例 ``fx_a`` / ``fy_a`` /
            ``fx_b`` / ``fy_b``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看浓度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s_a = float(options['s_a'])
        s_b = float(options['s_b'])
        d_a = float(options['d_a'])
        d_b = float(options['d_b'])
        gravity = float(options['gravity'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        centers = (
            (float(options['fx_a']) * lx, float(options['fy_a']) * ly,
             'A', '#e05555', s_a),
            (float(options['fx_b']) * lx, float(options['fy_b']) * ly,
             'B', '#4575b4', s_b),
        )
        for cx, cy, label, color, conc in centers:
            if r0 <= 0:
                continue
            ax.add_patch(Circle((cx, cy), r0, facecolor=color,
                                edgecolor='#333333', lw=0.8, alpha=0.85,
                                zorder=2))
            # 斑块半径小（默认 3 m = 区域的 7.5%），圆内只标 A / B
            ax.text(cx, cy, label, ha='center', va='center',
                    fontsize=10, color='white', fontweight='bold', zorder=3)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.annotate(
                    '', xy=(cx + dx * (r0 + lx * 0.05),
                            cy + dy * (r0 + ly * 0.05)),
                    xytext=(cx + dx * r0, cy + dy * r0),
                    arrowprops={'arrowstyle': '->', 'color': color,
                                'lw': 1.0, 'alpha': 0.7})

        # 两个斑块中心之间画一条虚线，标出中心距
        if r0 > 0:
            (x_a, y_a, _, _, _), (x_b, y_b, _, _, _) = centers
            ax.plot([x_a, x_b], [y_a, y_b], ls='--', lw=0.8, color='gray',
                    zorder=0)
            dist = np.hypot(x_b - x_a, y_b - y_a)
            ax.text((x_a + x_b) / 2, (y_a + y_b) / 2 + ly * 0.06,
                    f'中心距 = {dist:.1f} m', ha='center', va='bottom',
                    fontsize=8, color='gray')

        # 重力方向（-y）
        if gravity > 0:
            gx = lx * 0.95
            ax.annotate('', xy=(gx, ly * 0.18), xytext=(gx, ly * 0.50),
                        arrowprops={'arrowstyle': '->', 'color': '#333333',
                                    'lw': 1.6})
            ax.text(gx + lx * 0.02, ly * 0.34,
                    f'g = {gravity:g}\n' + r'$\mathrm{m/s^2}$',
                    ha='left', va='center', fontsize=8)

        ax.text(lx / 2, -ly * 0.06,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        if r0 > 0:
            ax.text(lx / 2, -ly * 0.15,
                    f'A：s = {s_a:g}，d = {d_a:g} ' + r'$\mathrm{m^2/s}$'
                    + f'；B：s = {s_b:g}，d = {d_b:g} '
                    + r'$\mathrm{m^2/s}$' + f'；半径 r = {r0:g} m',
                    ha='center', va='top', fontsize=8, color='#333333')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.26, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出斑块占比、中心距、特征扩散时间与网格 Fourier 数.

    只做量级提示，**不参与计算**。特征时间按 ``r²/d`` 估算；网格 Fourier 数
    ``d·dt/dx²``（单元边长 1 m）用来判断当前步长是否足够分辨扩散。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``d_a`` / ``d_b`` /
            ``radius`` / ``dt`` / ``gravity`` 与四个比例）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        d_a = float(options['d_a'])
        d_b = float(options['d_b'])
        r0 = float(options['radius'])
        dt = float(options['dt'])
        fx_a = float(options['fx_a'])
        fy_a = float(options['fy_a'])
        fx_b = float(options['fx_b'])
        fy_b = float(options['fy_b'])
        gravity = float(options['gravity'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or d_a <= 0 or d_b <= 0 or dt <= 0 or r0 < 0:
        return ''
    if gravity < 0:
        return ''
    if not (0.0 <= fx_a <= 1.0 and 0.0 <= fy_a <= 1.0
            and 0.0 <= fx_b <= 1.0 and 0.0 <= fy_b <= 1.0):
        return ''

    centers_dist = np.hypot((fx_b - fx_a) * lx, (fy_b - fy_a) * ly)
    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'A / B 各占面积 ≈ {area_ratio * 100:.1f}%'
            f'（中心距 {centers_dist:.1f} m）')
    if r0 > 0:
        t_a = r0 ** 2 / d_a
        t_b = r0 ** 2 / d_b
        text += f'；特征时间 A / B ≈ {t_a:.2e} / {t_b:.2e} s'
    if 0 < centers_dist < 2 * r0:
        text += '；⚠️ 两斑块重叠（重叠区按 if/elif 只保留先判定的溶质 A）'
    text += f'；Fourier A / B ≈ {d_a * dt:.1e} / {d_b * dt:.1e}'
    if gravity > 0:
        text += f'；重力 {gravity:g} m/s²（-y）'
    return text
