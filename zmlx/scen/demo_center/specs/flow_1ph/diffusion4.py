"""flow_1ph/diffusion4.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '盐度对流-扩散：对角压差'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////7///19fXs7Ozr6+uysbG/qqqampqTk5OWdXVgYGBcXFytRERRUVHGGho4ODgZbZhrAAAAcUlEQVR42mNgGCqAvQMrKIArsA/FCj7DFVhhN3gxnOXNiE1eYAvxJowqGKEKmM69UcCrQO7du4d4Fcw79+YlXgXn3r17Q5kCv3fvnuBVwPbuXQL+cBBLHI3uUQUUK7DGrmAznCW/9y4WcPsjwygYVAAAHExjv/4c22sAAAAASUVORK5CYII='
# ** tip = '填参数后计算：中心高盐区在扩散 + 对角压差对流下演化，可调压差 / 扩散系数 / 网格'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(2, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(2, 200)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-06), style='log'),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'p_init': dict(label='平均压力', unit='Pa', group='初始条件', range=(100000.0, 10000000.0), style='line'),
    's0': dict(label='中心盐度', group='初始条件', range=(0, 1)),
    'radius': dict(label='高盐区半径', unit='m', group='初始条件', range=(0, 50)),
    'd_pre': dict(label='对角压差', unit='Pa', group='初始条件', range=(0, 2000000.0), style='line'),
    'v_bound': dict(label='定压单元体积', unit='m³', group='数值设置', range=(1000.0, 1000000000.0)),
    'time_max': dict(label='总模拟时间', unit='s', group='求解控制', range=(1000000.0, 1000000000000.0), style='log'),
    'dt': dict(label='初始步长', unit='s', group='求解控制', range=(0.001, 1000000.0), style='log'),
    'cfl_flow': dict(label='渗流 CFL 数', group='求解控制', range=(0.01, 2)),
    'cfl_diff': dict(label='扩散 CFL 数', group='求解控制', range=(0.01, 2)),
    'dt_max': dict(label='步长上限', unit='s', group='求解控制', range=(1, 1000000000000.0), style='log'),
    'show_every': dict(label='绘图间隔', unit='步', group='求解控制', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心盐斑 + 对角压差与流向.

    只画模型长什么样（区域尺寸、盐斑初始浓度、两个定压角点的压力），**不做计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0`` /
            ``p_init`` / ``d_pre``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力 / 盐度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        p_init = float(options['p_init'])
        d_pre = float(options['d_pre'])
        p_high = p_init + d_pre * 0.5
        p_low = p_init - d_pre * 0.5

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        # 对角流向：高压角 (0,0) → 低压角 (jx,jy)
        ax.annotate('', xy=(lx * 0.86, ly * 0.86),
                    xytext=(lx * 0.14, ly * 0.14),
                    arrowprops={'arrowstyle': '-|>', 'color': '#555555',
                                'lw': 1.4, 'ls': '--'})
        # Δp 标注放在左上角空白处（对角线中点会压到中心盐斑）
        ax.text(lx * 0.22, ly * 0.86,
                f'Δp = {d_pre / 1e6:g} MPa', ha='center', va='center',
                fontsize=9, color='#555555')

        # 中心盐斑
        if r0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=3))
            ax.text(lx / 2, ly / 2, f's = {s0:g}', ha='center', va='center',
                    fontsize=8, color='white', fontweight='bold', zorder=4)

        # 两个定压角点
        ax.text(lx * 0.02, ly * 0.02,
                f'(0, 0) 高压\n{p_high / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=8, color='#a03030')
        ax.text(lx * 0.98, ly * 0.98,
                f'(jx, jy) 低压\n{p_low / 1e6:g} MPa',
                ha='right', va='top', fontsize=8, color='#2b5d8a')

        ax.text(lx / 2, -ly * 0.06,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        if r0 > 0:
            ax.text(lx / 2, -ly * 0.15,
                    f'中心盐度 s = {s0:g}，半径 r = {r0:g} m',
                    ha='center', va='top', fontsize=9, color='#a03030')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.24, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出盐斑占比、Péclet 数、对流 / 扩散特征时间与 Fourier 数.

    只做量级提示，**不参与计算**：

    - Péclet 数 ``Pe = perm·Δp / (vis·diff)``：远大于 1 表示对流占主导；
    - 对流穿越时间 ``t_flow = L / v``，其中对角线长度 ``L = hypot(jx, jy)``、
      达西速度 ``v = perm·Δp / (vis·L)``；
    - 特征扩散时间 ``t_diff = r² / diff``；
    - 网格 Fourier 数 ``diff·dt / dx²``（单元边长 1 m）。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``vis`` / ``diff`` /
            ``d_pre`` / ``radius`` / ``s0`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        diff = float(options['diff'])
        d_pre = float(options['d_pre'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or perm <= 0 or vis <= 0 or diff <= 0 or dt <= 0:
        return ''
    if d_pre < 0 or r0 < 0 or not 0.0 <= s0 <= 1.0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = f'区域 {lx:g} × {ly:g} m；盐斑占面积 ≈ {area_ratio * 100:.1f}%'
    pe = perm * d_pre / (vis * diff)
    text += f'；Péclet ≈ {pe:.3g}（{"对流主导" if pe > 1 else "扩散主导"}）'
    if pe > 1:
        length = np.hypot(lx, ly)
        t_flow = length ** 2 * vis / (perm * d_pre)
        text += f'；对流穿越时间 ≈ {t_flow:.2e} s'
    if r0 > 0:
        text += f'；特征扩散时间 r²/d ≈ {r0 ** 2 / diff:.2e} s'
    text += f'；dt = {dt:g} s 时 Fourier ≈ {diff * dt:.1e}'
    return text
