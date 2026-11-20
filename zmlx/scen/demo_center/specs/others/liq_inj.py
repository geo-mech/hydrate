"""others/liq_inj.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '二维两相驱替（随机网格）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////p9//m8f7l8f/l8f7k8v7j7/7c7fzd6vueu+GSsdiNr9uAdaEDR6EAQJ0vF2vXCk68AAAAlUlEQVR42mNgoAuYtQoHWN0AUfD3Lg5w7wFEwQNcRnNegCqo6MAOuGEKRFywAnW4AlHsCtxHFYwqGAYK0ggocBNMwa9AUFAQrwJnmf8HQ/ApSOz//0sMn4LG8///SBAw4acYRW5wCSTgCxe3UALh4OI2mqIGWgHBwjy9HCuogCsgVKH8xFFpzZoD1XrvHQ5wbwPDSAEA7aHmkPwCjlwAAAAASUVORK5CYII='
# ** tip = '填参数后计算：中心注入高密度流体驱替轻质相，看压力与饱和度场'


OPTIONS = {
    'n': dict(label='每方向网格数', group='网格', range=(10, 200)),
    'size_x': dict(label='x 方向尺寸', unit='m', group='几何', range=(1, 1000)),
    'size_y': dict(label='y 方向尺寸', unit='m', group='几何', range=(1, 1000)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'q_inj': dict(label='注入速率', unit='m³/s', group='注入', range=(1e-10, 0.1), style='log'),
    'inj_x': dict(label='注入井 x', unit='m', group='注入', range=(0, 1000)),
    'inj_y': dict(label='注入井 y', unit='m', group='注入', range=(0, 1000)),
    'size_jitter': dict(label='尺寸随机幅度', group='随机', range=(0, 0.8)),
    'vis_jitter': dict(label='粘度随机幅度', group='随机', range=(0, 0.8)),
    'seed': dict(label='随机种子 (-1=随机)', group='随机', range=(-1, 1000000)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 10000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 四周定压 + 中心注入井.

    Args:
        options: 参数字典（至少含 ``size_x`` / ``size_y`` / ``inj_x`` /
            ``inj_y`` / ``q_inj``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看驱替）')
        ax.axis('off')
        sx, sy = float(options['size_x']), float(options['size_y'])
        ax.add_patch(Rectangle((0, 0), sx, sy, facecolor='#e8f0f8',
                               edgecolor='#4575b4', lw=2))
        ax.plot([float(options['inj_x'])], [float(options['inj_y'])],
                marker='o', markersize=10, color='#e05555')
        ax.text(float(options['inj_x']), float(options['inj_y']),
                f' 注入 q = {float(options["q_inj"]):g} m³/s', ha='left',
                va='center', fontsize=9, color='#e05555')
        ax.text(sx / 2, sy * 0.94, '四周定压', ha='center', va='top',
                fontsize=9, color='#4575b4')
        ax.text(sx / 2, -sy * 0.04,
                f'{sx:g} m × {sy:g} m；{int(options["n"])} × {int(options["n"])} 网格'
                f'；种子 {int(options["seed"])}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-sx * 0.05, sx * 1.05)
        ax.set_ylim(-sy * 0.12, sy * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出注入孔隙体积倍数与随机参数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``size_x`` / ``size_y`` / ``porosity`` /
            ``q_inj`` / ``time_days`` / ``seed``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        sx = float(options['size_x'])
        sy = float(options['size_y'])
        porosity = float(options['porosity'])
        q = float(options['q_inj'])
        days = float(options['time_days'])
        seed = int(options['seed'])
    except (KeyError, TypeError, ValueError):
        return ''
    if sx <= 0 or sy <= 0 or porosity <= 0 or days <= 0:
        return ''
    v = sx * sy * porosity
    injected = q * days * 86400
    return (f'孔隙体积 ≈ {v:.3g} m³；{days:g} 天注入 {injected:.3g} m³ '
            f'≈ {injected / v:.2f} 倍；随机种子 {"每次随机" if seed < 0 else seed}')
