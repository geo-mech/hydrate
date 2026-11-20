"""flow_1ph/pressure.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '压降漏斗（3D 曲面）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0/v/w///a+//a7P3V6fzU5/rR5/rR5vrO4feeweWXut+aoMTcAAAAAHcAAG+ysm+pAAAApElEQVR42mNgGByAezd2sGsTVAH/OxzgN1QB3wIlrEDgFcyEDS0u2IDja5iCjdM7sAEnhIJpaVhAxqiCUQWZ0wgoSDbFryDF8rAZXgXBd+9Oxqcg0+bu3cvTKFGQ5nL37mG8CpLn3jHF701j4zACATVzNMGMKsCqIB2hYNNMrCAJrmCBoiAWIMQAU8B3chV2AFfw/j9W8A9WoTDiqqsEGEYBDAAALApO6rQ5y0cAAAAASUVORK5CYII='
# ** tip = '填参数后计算：四周定压、中心定压抽采，看压力降漏斗如何形成'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 200)),
    'p_bound': dict(label='边界压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'p_well': dict(label='井底压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='物性', range=(0.0001, 10000.0)),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'v_bound': dict(label='定压单元体积', unit='m³', group='体积', range=(1, 1000000000000.0), style='log'),
    'v_inner': dict(label='内部单元体积', unit='m³', group='体积', range=(1e-06, 1000000.0)),
    'dt': dict(label='初始步长', unit='s', group='时间推进', range=(0.01, 1000000000000.0), style='log'),
    'cfl': dict(label='体积变化容差', group='时间推进', range=(0.01, 2)),
    'step_max': dict(label='总步数', group='时间推进', range=(1, 2000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 四周定压边界 + 中心生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_bound`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压降漏斗）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        # 四周定压带
        ax.add_patch(Rectangle((0, 0), lx, ly, facecolor='#dbe7f3',
                               edgecolor='#4575b4', lw=1.5))
        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='#4575b4', lw=3))
        # 中心井
        ax.plot([lx / 2], [ly / 2], marker='o', markersize=10, color='#e05555')
        ax.text(lx / 2, ly / 2, ' 井', ha='left', va='center',
                fontsize=10, color='#e05555')
        # 汇流箭头
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ax.annotate('', xy=(lx / 2 - dx * lx * 0.06, ly / 2 - dy * ly * 0.06),
                        xytext=(lx / 2 - dx * lx * 0.3, ly / 2 - dy * ly * 0.3),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})
        ax.text(lx / 2, ly * 0.93, f'四周定压 {float(options["p_bound"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#4575b4')
        ax.text(lx / 2, ly * 0.07, f'井底 {float(options["p_well"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#e05555')
        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}（区域 {lx:g} × {ly:g} m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.08, lx * 1.08)
        ax.set_ylim(-ly * 0.16, ly * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计从边界到井的压力扩散特征时间与当前推进的总时间.

    特征时间按 ``t ≈ L²·μ·c/K`` 估算（L 取区域半宽，``c = dv_ratio/1e6``）。
    只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``vis`` /
            ``dv_ratio`` / ``dt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        step_max = int(options['step_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 1 or jy <= 1 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    length = min(jx, jy) / 2.0
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    t_total = dt * step_max
    return (f'半宽 {length:g} m，压力扩散特征时间 L²·μ·c/K ≈ {t_char:.2e} s'
            f'（{t_char / 86400:.2f} 天）；当前推进 {t_total:.2e} s'
            f'（约 {t_total / t_char:.2f} 个特征时间）')
