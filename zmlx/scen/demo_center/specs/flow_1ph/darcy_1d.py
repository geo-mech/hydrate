"""flow_1ph/darcy_1d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '一维达西渗流：压力分布'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////s///h8P3S6PrM4fXF3PO/1/Cyzuutx+WlxeSdvN97oNBGUl8ZWasNOHkAAAHRIMPWAAAAvklEQVR42mNgGAWjgPqgEZugBBL7DzYF5+mr4H/1Kgyw/T+ygr13McBtZAV/mJiYmIGASUhQwQAIFBWFhFDdIJGZaeVl5eWRkTZ5yeIlS9raMjKTUBSIu3tYWmpamoeHFk+eNHlyaVm4uyN2BanNUAXhTiNCgTuagogISytLT/P0tObJi6dMLitLjwhCUcAsLMwqyirCrKxoEBgQ6GBkJCwsgBLd92Dg7lsIuHfv7f9BliYJKiCYs0bBKKAbAADgc7JdVaN7SgAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：一维稳态压力分布，对比数值流量与达西定律理论解'


OPTIONS = {
    'length': dict(label='模型长度', unit='m', group='模型设置', range=(1, 1000)),
    'n_cell': dict(label='网格数', group='模型设置', range=(2, 201)),
    'p_left': dict(label='左端压力', unit='Pa', group='边界条件', range=(10000.0, 20000000.0)),
    'p_right': dict(label='右端压力', unit='Pa', group='边界条件', range=(10000.0, 20000000.0)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='物性', range=(0.01, 100)),
    'vis': dict(label='流体粘度', unit='Pa·s', group='物性', range=(1e-05, 1), style='log'),
    'v_inner': dict(label='内部单元体积', unit='m³', group='数值设置', range=(0.01, 1000000.0)),
    'v_bound': dict(label='边界单元体积', unit='m³', group='数值设置', range=(1, 1000000000.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(1000.0, 1000000000000.0), style='log'),
    'press_scale': dict(hide=True),
    'press_unit': dict(hide=True),
    'color': dict(hide=True),
}


def draw_sketch(options):
    """画出**模型设置示意图**：一维柱体 + 两端定压 + 几何 / 物性标注.

    只画模型长什么样，**不做任何计算** —— 参数界面打开时调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``length`` / ``n_cell`` / ``p_left`` /
            ``p_right`` / ``perm`` / ``area`` / ``vis``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        length = float(options['length'])
        n_cell = int(float(options['n_cell']))
        p_left = float(options['p_left'])
        p_right = float(options['p_right'])
        perm = float(options['perm'])
        area = float(options['area'])
        vis = float(options['vis'])

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力分布）')
        ax.axis('off')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

        # 柱体：左端 0.15 → 右端 0.85
        ax.add_patch(Rectangle((0.15, 0.38), 0.7, 0.24,
                               facecolor='#dbe9f6', edgecolor='#4575b4',
                               linewidth=1.5))

        # 网格线：太多就只画 20 条，避免糊成一片
        n_line = min(n_cell, 20)
        for i in range(1, n_line):
            x = 0.15 + 0.7 * i / n_line
            ax.plot([x, x], [0.38, 0.62], color='#4575b4', lw=0.5, alpha=0.5)

        # 两端定压（竖线 + 压力标注）
        for x, p, label, align, offset in (
                (0.15, p_left, '左端', 'right', -0.02),
                (0.85, p_right, '右端', 'left', 0.02)):
            ax.plot([x, x], [0.30, 0.70], color='#333333', lw=3)
            ax.text(x + offset, 0.76, f'{label}\np = {p / 1e6:g} MPa',
                    ha=align, va='bottom', fontsize=9)

        # 流动方向
        ax.annotate('', xy=(0.72, 0.50), xytext=(0.28, 0.50),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 2})
        ax.text(0.50, 0.52, 'Q', color='#e05555', ha='center', va='bottom')

        # 几何 / 物性标注（上标用 mathtext：中文默认字体没有 ² / ³ 字形）
        ax.text(0.50, 0.22,
                f'L = {length:g} m    n = {n_cell}\n'
                f'A = {area:g} ' + r'$\mathrm{m^2}$' + '    '
                f'K = {perm:g} ' + r'$\mathrm{m^2}$' + '    '
                r'$\mu$' + f' = {vis:g} Pa·s',
                ha='center', va='top', fontsize=9)

    return on_figure


def hint(options):
    """按当前参数给出**理论流量 / 每步输运体积**（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``p_left`` / ``p_right`` /
            ``perm`` / ``area`` / ``vis`` / ``dt`` / ``v_bound``）。

    Returns:
        str: 一行提示；参数缺项 / 无法转成数字 / 非正时返回空串。
    """
    try:
        length = float(options['length'])
        dp = abs(float(options['p_left']) - float(options['p_right']))
        perm = float(options['perm'])
        area = float(options['area'])
        vis = float(options['vis'])
        dt = float(options['dt'])
        v_bound = float(options['v_bound'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or perm <= 0 or area <= 0 or vis <= 0 or dt <= 0:
        return ''
    q = area * perm * dp / (vis * length)
    dv = q * dt
    text = (f'理论流量 Q ≈ {q:.3g} m³/s；'
            f'每步（dt = {dt:g} s）输运约 {dv:.3g} m³')
    if v_bound > 0 and dv > 0.01 * v_bound:
        text += f'；⚠️ 边界体积偏小（dv / v_bound ≈ {dv / v_bound:.1%}）'
    return text
