"""flow_1ph/diffusion_with_gravity.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '重力驱动的盐水下沉'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9///k4+O4uLjEsrK0nZ2Li4uIiIhYWFhTU1PlMzPbKSndJCTBLi60AACEGholYgY3AAAAiElEQVR42mNgGAVDCrCWpWEF6QFQBZzGOMAEqAIOXEY3wEzApWDCqAJcClj+vXfAq+DemTNv8SlgfbV617oAPAr4Tu/evecBHgV6q3fv3vWIEgVyu4HgIR4FvK927153AY8CxnerVr0TwBcO8u/efcQf1CpOoykKpwLKMy/HTBygYbRwHQWkAgAy4VOtUrPfmAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：盐组分密度高于水，高盐区在重力下下沉并向四周扩散'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(2, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(2, 200)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-06), style='log'),
    'salt_den': dict(label='盐组分密度', unit='kg/m³', group='物性', range=(1000, 5000)),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='初始条件', range=(100000.0, 10000000.0), style='log'),
    's0': dict(label='中心盐度', group='初始条件', range=(0, 1)),
    'radius': dict(label='高盐区半径', unit='m', group='初始条件', range=(0, 50)),
    'gravity': dict(label='重力加速度 (y)', unit='m/s²', group='初始条件', range=(-100, 100)),
    'step_max': dict(label='总步数', group='求解控制', range=(1, 10000)),
    'dt': dict(label='初始步长', unit='s', group='求解控制', range=(0.001, 1000000.0), style='log'),
    'cfl_flow': dict(label='渗流 CFL 数', group='求解控制', range=(0.01, 2)),
    'cfl_diff': dict(label='扩散 CFL 数', group='求解控制', range=(0.01, 2)),
    'dt_max': dict(label='步长上限', unit='s', group='求解控制', range=(1, 1000000000000.0), style='log'),
    'show_every': dict(label='绘图间隔', unit='步', group='求解控制', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心高盐区 + 重力方向.

    只画模型长什么样（区域尺寸、高盐区位置与初始盐度、重力方向），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0`` / ``gravity``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力与盐度演化）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        g = float(options['gravity'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        if r0 > 0 and s0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=2))
            ax.text(lx / 2, ly / 2, f'高盐区\ns = {s0:g}',
                    ha='center', va='center', fontsize=9, color='white',
                    zorder=3)

        # 重力方向：向下（负值）或向上（正值）
        if g != 0:
            arrow_end = ly * (0.12 if g < 0 else 0.88)
            ax.annotate('', xy=(lx * 0.86, arrow_end),
                        xytext=(lx * 0.86, ly * (0.88 if g < 0 else 0.12)),
                        arrowprops={'arrowstyle': '->', 'color': '#555555',
                                    'lw': 2.0})
            ax.text(lx * 0.9, ly * 0.5, f'g = {g:g}\n' + r'$\mathrm{m/s^2}$',
                    ha='left', va='center', fontsize=9, color='#555555')

        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.18, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出高盐区占比、浮力速度与特征扩散时间.

    只做量级提示，**不参与计算**：浮力驱动的达西速度按
    ``u ≈ K·Δρ·g/μ`` 估算（Δρ 取 ``s0·(salt_den-1000)``），扩散特征时间按
    ``t ≈ r²/d`` 估算。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``diff`` /
            ``s0`` / ``radius`` / ``salt_den`` / ``gravity``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        perm = float(options['perm'])
        diff = float(options['diff'])
        s0 = float(options['s0'])
        r0 = float(options['radius'])
        salt_den = float(options['salt_den'])
        g = float(options['gravity'])
        vis = float(options['vis'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or perm <= 0 or diff <= 0 or s0 < 0 or r0 < 0 or vis <= 0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'高盐区占面积 {area_ratio * 100:.1f}%')
    if r0 > 0 and diff > 0:
        t_diff = r0 ** 2 / diff
        text += f'；扩散特征时间 r²/d ≈ {t_diff:.2e} s（{t_diff / 86400:.2f} 天）'
    delta_den = abs(s0 * (salt_den - 1000.0))
    if delta_den > 0 and abs(g) > 0:
        u = perm * delta_den * abs(g) / vis
        text += f'；浮力达西速度 ≈ {u:.2e} m/s'
        if r0 > 0 and u > 0:
            text += f'（穿过高盐区约 {r0 / u / 86400:.2f} 天）'
    return text
