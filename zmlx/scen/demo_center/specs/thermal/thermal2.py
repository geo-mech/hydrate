"""thermal/thermal2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '瞬态导热（中心热区）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX//////frm+P/Y9//Y6/7Y6/vX/P/V6f7V5vuUlZysYWncMjbcMDTcMDPcMDHcGht/D3HyAAABdUlEQVR42u3VsU6DQBgHcFY3fYPGzZlCOrgp5JwcJLyA9ELRzcm5J6Euzr6AiXHooDExlfAAJr4AOV8AKYMucpWTpEqh9wFuauJ/5Zfj+O6+D0n6I1k5r0kBOutQOhsFIB4UMirA0TaUreMfAh5pBB6RuwUBAMG4q2KL1IETPLrnszu3T2CgqaecTxPOXAUGpsOjif8wSVJMIICsIKIxpTRMbmwImJuMzhNmugEANfA/AQ1uFREg52uBfInUFoF7FheAJi4RgDn2FyC4MJaBJmeL5/TptbcMkM1KIHyzBeCw0h6iVAQHlRWYJWyyCt5FcFgBWdsK4ita91CuNPwV9qylDnJWKvXjS088rOpZiIc13H1uPk00YNUtCDdKH5duFHQnh0UlQqYSAGh4fqvjMLnug32xN8j7Ik/eFwYIkJ53VsZ56qKa3kR452oaXep2bXd7Kt7HWCFN86E0QuAJo/2CKQeD1lndOu3b/hfSGpxV6T/fzwfI2DiHnVi5ZwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心圆形高温区的热量向四周传导，看温度场演化'


OPTIONS = {
    'jx': dict(label='x 方向网格点数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格点数', group='网格', range=(5, 300)),
    't_hot': dict(label='高温区温度', unit='K', group='温度', range=(250, 800)),
    't_cold': dict(label='外围温度', unit='K', group='温度', range=(250, 800)),
    'radius': dict(label='高温区半径', unit='m', group='几何', range=(1, 70)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'heat_cond': dict(label='热导率', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'step_max': dict(label='最大步数', group='时间推进', range=(1, 100000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心圆形高温区.

    Args:
        options: 参数字典（至少含 ``t_hot`` / ``t_cold`` / ``radius``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.text(-45, 45, f'{float(options["t_cold"]):g} K', ha='left',
                va='top', fontsize=9, color='#4575b4')
        r = float(options['radius'])
        ax.add_patch(Circle((0, 0), r, facecolor='#e05555', edgecolor='none',
                            alpha=0.8))
        ax.text(0, 0, f'{float(options["t_hot"]):g} K', ha='center',
                va='center', fontsize=10, color='white')
        ax.text(0, -57, f'半径 {r:g} m；{int(options["jx"])} × {int(options["jy"])} 网格点',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出热扩散特征时间（纯提示，不参与计算）.

    特征时间按 ``t ≈ r²·ρc/K`` 估算，其中 ``ρc = denc``。

    Args:
        options: 参数字典（至少含 ``radius`` / ``denc`` / ``heat_cond``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        denc = float(options['denc'])
        k = float(options['heat_cond'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or denc <= 0 or k <= 0:
        return ''
    t = r * r * denc / k
    return f'热扩散特征时间 r²·ρc/K ≈ {t:.2e} s（{t / 86400:.2f} 天）'
