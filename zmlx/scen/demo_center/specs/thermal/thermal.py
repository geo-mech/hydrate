"""thermal/thermal.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '瞬态导热（方形区域中心热区）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX//////frm+P/Y9//Y6/7Y6/vX/P/V6f7V5vuUlZysYWncMjbcMDTcMDPcMDHcGht/D3HyAAABdUlEQVR42u3VsU6DQBgHcFY3fYPGzZlCOrgp5JwcJLyA9ELRzcm5J6Euzr6AiXHooDExlfAAJr4AOV8AKYMucpWTpEqh9wFuauJ/5Zfj+O6+D0n6I1k5r0kBOutQOhsFIB4UMirA0TaUreMfAh5pBB6RuwUBAMG4q2KL1IETPLrnszu3T2CgqaecTxPOXAUGpsOjif8wSVJMIICsIKIxpTRMbmwImJuMzhNmugEANfA/AQ1uFREg52uBfInUFoF7FheAJi4RgDn2FyC4MJaBJmeL5/TptbcMkM1KIHyzBeCw0h6iVAQHlRWYJWyyCt5FcFgBWdsK4ita91CuNPwV9qylDnJWKvXjS088rOpZiIc13H1uPk00YNUtCDdKH5duFHQnh0UlQqYSAGh4fqvjMLnug32xN8j7Ik/eFwYIkJ53VsZ56qKa3kR452oaXep2bXd7Kt7HWCFN86E0QuAJo/2CKQeD1lndOu3b/hfSGpxV6T/fzwfI2DiHnVi5ZwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心圆形高温区的热量向四周传导，看温度场随时间的演化'


OPTIONS = {
    'jx': dict(label='x 方向网格点数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格点数', group='网格', range=(5, 300)),
    'size': dict(label='方形区域边长', unit='m', group='几何', range=(10.0, 500.0)),
    'radius': dict(label='高温区半径', unit='m', group='几何', range=(1.0, 200.0)),
    'thickness': dict(label='z 方向厚度', unit='m', group='几何', range=(0.1, 10.0)),
    't_hot': dict(label='高温区温度', unit='K', group='温度', range=(250.0, 800.0)),
    't_cold': dict(label='外围温度', unit='K', group='温度', range=(250.0, 800.0)),
    'denc': dict(label='体积热容 ρc', unit='J/(m³·K)', group='物性',
                 style='log', range=(1.0e4, 1.0e8)),
    'heat_cond': dict(label='热导率', unit='W/(m·K)', group='物性',
                      range=(0.1, 20.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进',
               style='log', range=(1.0e3, 1.0e9)),
    'step_max': dict(label='总迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='显示间隔', unit='步', group='时间推进',
                       range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：方形区域 + 中心圆形高温区.

    Args:
        options: 参数字典（至少含 ``size`` / ``radius`` / ``t_hot`` /
            ``t_cold`` / ``jx`` / ``jy``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        try:
            size = float(options['size'])
            radius = float(options['radius'])
            t_hot = float(options['t_hot'])
            t_cold = float(options['t_cold'])
            jx, jy = int(options['jx']), int(options['jy'])
        except (KeyError, TypeError, ValueError):
            size, radius, t_hot, t_cold, jx, jy = 100.0, 30.0, 380.0, 280.0, 50, 50
        size = max(size, 1.0)
        half = size / 2.0
        ax.add_patch(Rectangle((-half, -half), size, size, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.text(-0.92 * half, 0.92 * half, f'{t_cold:g} K', ha='left',
                va='top', fontsize=9, color='#4575b4')
        r = min(max(radius, 0.01 * size), 0.48 * size)
        ax.add_patch(Circle((0, 0), r, facecolor='#e05555', edgecolor='none',
                            alpha=0.8))
        ax.text(0, 0, f'{t_hot:g} K', ha='center', va='center', fontsize=10,
                color='white')
        ax.text(0, -0.56 * size,
                f'边长 {size:g} m，半径 {radius:g} m；{jx} × {jy} 网格点',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.58 * size, 0.58 * size)
        ax.set_ylim(-0.68 * size, 0.58 * size)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格 Fourier 数与热扩散特征时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``size`` / ``radius`` / ``denc`` /
            ``heat_cond`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = int(options['jx'])
        size = float(options['size'])
        radius = float(options['radius'])
        denc = float(options['denc'])
        k = float(options['heat_cond'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx < 2 or size <= 0 or radius <= 0 or denc <= 0 or k <= 0 or dt <= 0:
        return ''
    dx = size / (jx - 1)
    alpha = k / denc
    fo = alpha * dt / (dx * dx)
    t = radius * radius * denc / k
    return (f'Δx ≈ {dx:.3g} m；Fourier 数 α·dt/Δx² ≈ {fo:.2g}；'
            f'热扩散特征时间 r²·ρc/K ≈ {t:.2e} s（{t / 86400:.2f} 天）')
