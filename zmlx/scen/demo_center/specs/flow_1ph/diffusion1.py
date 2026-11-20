"""``flow_1ph/diffusion1.py`` 的界面配置（从 demo 顶层迁出）.

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。
"""

# ** caption = '盐度扩散：中心高盐区'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9///19PTm5ubl5eXi4uLd3d3c3NyPdnZtbW2RaGhqamppaWljY2PcJSWTExN7/76/AAAAiElEQVR42mNgGCrA2NkYCzAxhskz37yLFcw1gCpgb8BuMEcBTMEEAWzyjJwIBdhNGFUwqoCQAsb1vwTwKpD/9/4jXgXr3737hVfBv3fv3lOmgKAV/P/ef8AfDut/jUb3qAICCthwKUiAmXAAe1HMU0BsYc568/RuLGDP3ACYUrc0rCCFYRQQDwADKH3HC0PM5gAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心高盐区的盐度向四周扩散，可调网格 / 扩散系数 / 初始盐度与步长'

import numpy as np

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(2, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(2, 200)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性',
                 style='log', range=(1.0e-12, 1.0e-6)),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(1.0e-3, 1.0)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性',
                style='log', range=(1.0e-5, 1.0e-1)),
    'p_init': dict(label='初始压力', unit='Pa', group='初始条件',
                   style='line', range=(1.0e5, 1.0e7)),
    's0': dict(label='中心盐度', group='初始条件', range=(0.0, 1.0)),
    'radius': dict(label='高盐区半径', unit='m', group='初始条件', range=(0.0, 50.0)),
    'step_max': dict(label='总步数', group='求解控制', range=(1, 10000)),
    'dt': dict(label='初始步长', unit='s', group='求解控制',
               style='log', range=(1.0e-3, 1.0e6)),
    'cfl_flow': dict(label='渗流 CFL 数', group='求解控制', range=(0.01, 2.0)),
    'cfl_diff': dict(label='扩散 CFL 数', group='求解控制', range=(0.01, 2.0)),
    'dt_max': dict(label='步长上限', unit='s', group='求解控制',
                   style='log', range=(1.0, 1.0e12)),
    'show_every': dict(label='绘图间隔', unit='步', group='求解控制', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心高盐区 + 扩散方向.

    只画模型长什么样（区域尺寸、网格数量、高盐区位置与初始盐度），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看盐度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        if r0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=2))
            ax.text(lx / 2, ly / 2, f'初始盐度\ns = {s0:g}',
                    ha='center', va='center', fontsize=9, color='white',
                    zorder=3)
            # 扩散方向：从中心指向四个方向的箭头
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.annotate(
                    '', xy=(lx / 2 + dx * (r0 + lx * 0.2),
                            ly / 2 + dy * (r0 + ly * 0.2)),
                    xytext=(lx / 2 + dx * r0, ly / 2 + dy * r0),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.4})

        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.18, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出区域尺度、高盐区占比、特征扩散时间与网格 Fourier 数.

    只做量级提示，**不参与计算**。特征扩散时间按 ``t ≈ r²/d`` 估算（圆斑扩散到
    自身尺度所需的时间）；网格 Fourier 数 ``d·dt/dx²`` 用来判断当前步长是否足够
    分辨扩散 —— 远小于 1 时扩散在单步内几乎不发生。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``diff`` / ``radius`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        diff = float(options['diff'])
        r0 = float(options['radius'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or diff <= 0 or dt <= 0 or r0 < 0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'高盐区占面积 {area_ratio * 100:.1f}%')
    if r0 > 0:
        t_char = r0 ** 2 / diff
        text += f'；特征扩散时间 r²/d ≈ {t_char:.2e} s（{t_char / 86400:.2f} 天）'
    text += f'；dt = {dt:g} s 时网格 Fourier 数 d·dt/dx² ≈ {diff * dt:.1e}'
    return text
