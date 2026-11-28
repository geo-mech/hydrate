"""``others/pre.py`` 的界面配置（天然气储层降压开采：压力降低漏斗）。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '压降漏斗：中心定压生产（方形网格）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0///c7/7W6PvV6PvV6PfU+f7S5vrN4fefweWNt94mS53dAAAAAHYAAHUAAHGOrSpUAAAAm0lEQVR42mNgoAtYORMHmAVV8PcuDnAfquAmoyBWIDAXquAVixJW4LAOpkCiHCtohCvgcMEKGkYVjCogpKC8nICCtDT8CsJqTqbgU+CudubMtBB8CjLPnDlWQokCF7czZ9rwK8ichteRLq5uSSX4w8G9fDTBjCogqMAEm7wzQoFEB1YAL8xv4KqKeqH07904wH6ogt04AcMogAEAP4DX7P6VXrsAAAAASUVORK5CYII='
# ** tip = '填参数后计算：100m×100m 区域中心定压 3MPa 生产、边界 10MPa，看压降漏斗向外传播'

OPTIONS = {
    'n': dict(label='每方向网格节点数', group='网格', range=(10, 400)),
    'p_init': dict(label='初始 / 边界压力', unit='Pa', group='压力',
                   style='log', range=(1.0e5, 1.0e8)),
    'p_well': dict(label='井底压力', unit='Pa', group='压力',
                   style='log', range=(1.0e4, 1.0e8)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'porosity': dict(label='内部孔隙度', group='物性', range=(0.01, 0.6)),
    'temperature': dict(label='初始温度', unit='K', group='物性', range=(250.0, 400.0)),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进',
                   style='log', range=(1.0e-3, 1.0e5)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进',
                   style='log', range=(1.0e3, 1.0e9)),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2.0)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进',
                      range=(0.1, 1000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：100m×100m 正方形 + 四周恒压边界 + 中心生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``n`` / ``p_init`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压降漏斗）')
        ax.axis('off')

        length = 100.0  # 区域固定 100 m × 100 m（-50 ~ 50）
        ax.add_patch(Rectangle((0, 0), length, length, facecolor='#dbe7f3',
                               edgecolor='#4575b4', lw=3))
        # 汇流箭头（由边界指向中心井）
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ax.annotate('',
                        xy=(length / 2 - dx * length * 0.06,
                            length / 2 - dy * length * 0.06),
                        xytext=(length / 2 - dx * length * 0.32,
                                length / 2 - dy * length * 0.32),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})
        ax.plot([length / 2], [length / 2], marker='o', ms=10, color='#e05555')
        ax.text(length / 2, length / 2, ' 生产井', ha='left', va='center',
                fontsize=9, color='#e05555')
        ax.text(length / 2, length * 0.94,
                f'四周恒压 {float(options["p_init"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#4575b4')
        ax.text(length / 2, length * 0.06,
                f'井底 {float(options["p_well"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#e05555')
        ax.text(length / 2, -length * 0.06,
                f'{int(options["n"])} × {int(options["n"])} 网格节点；'
                f'模拟 {float(options["time_days"]):g} 天',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-length * 0.06, length * 1.06)
        ax.set_ylim(-length * 0.14, length * 1.06)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按一维扩散量级估计压降传播距离（纯提示，不参与计算）.

    用 ``L ≈ sqrt(K·t / (μ·φ·c_t))`` 估算压力扰动在 ``time_days`` 天内传多远，
    其中 ``μ`` 取甲烷 1.5e-5 Pa·s、``c_t`` 取 1/p_init（气体压缩系数）。

    Args:
        options: 参数字典（至少含 ``n`` / ``perm`` / ``porosity`` /
            ``p_init`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n = int(options['n'])
        perm = float(options['perm'])
        porosity = float(options['porosity'])
        p_init = float(options['p_init'])
        days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n < 2 or perm <= 0 or porosity <= 0 or p_init <= 0 or days <= 0:
        return ''
    t = days * 86400.0
    vis = 1.5e-5  # 甲烷粘度，Pa·s
    c_t = 1.0 / p_init  # 气体压缩系数，1/Pa
    length = (perm * t / (vis * porosity * c_t)) ** 0.5
    return (f'单元 {100.0 / (n - 1):.2f} m；{days:g} 天内压力扰动约传 {length:.1f} m'
            f'（区域半宽 50 m，{"可波及边界" if length >= 50 else "只影响井周"}）')
