"""flow_1ph/p_evolution1d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '一维压力演化曲线'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////Ps//++wb6srKykpqWWlpZiamRZWVnfAADLAACfAAAALZUAHn4AEW4ABWUwWbNAAAAAUUlEQVR42mNgGAWjYAQCpt27KzqwgvZ37wVACnbOxKX33HmIglW4FJwdVYCiYCVOBefACnbtNnHBCpz//wcpYHA2CUvDClKdTUbT8igYBQMEAIuCRf9Mrm5tAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：一维柱体左端定压、右端定压，看压力分布如何随时间趋于稳态'


OPTIONS = {
    'length': dict(label='柱体长度', unit='m', group='网格', range=(1, 1000)),
    'n_cell': dict(label='网格数', unit='个', group='网格', range=(3, 500)),
    'p_left': dict(label='左端压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'p_right': dict(label='右端压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'p_init': dict(label='内部初始压力', unit='Pa', group='边界与初始', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='物性', range=(0.0001, 10000.0)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'v_bound': dict(label='边界单元体积', unit='m³', group='体积', range=(1, 1000000000000.0), style='log'),
    'v_inner': dict(label='内部单元体积', unit='m³', group='体积', range=(1e-06, 1000000.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(0.01, 10000000000.0), style='log'),
    'n_step': dict(label='记录时刻数', unit='个', group='时间推进', range=(1, 200)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：一维柱体 + 两端定压边界 + 中间初始压力.

    只画模型长什么样（长度、网格数、两端压力），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``p_left`` / ``p_right`` / ``p_init``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力演化曲线）')
        ax.axis('off')

        n = max(int(options['n_cell']), 2)
        ax.add_patch(Rectangle((0, 0.4), 1.0, 0.2, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0.4), 0.06, 0.2, facecolor='#e05555',
                               edgecolor='none'))
        ax.add_patch(Rectangle((0.94, 0.4), 0.06, 0.2, facecolor='#4575b4',
                               edgecolor='none'))
        ax.text(0.03, 0.72, f'左端 {float(options["p_left"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#e05555')
        ax.text(0.97, 0.72, f'右端 {float(options["p_right"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#4575b4')
        ax.text(0.5, 0.5, f'内部初始 {float(options["p_init"]) / 1e6:g} MPa\n'
                           f'{n} 个单元', ha='center', va='center', fontsize=9,
                color='#333333')
        ax.annotate('', xy=(0.9, 0.3), xytext=(0.1, 0.3),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(0.5, 0.24, '压力从左向右传播，最终趋于稳态', ha='center',
                va='top', fontsize=9, color='gray')
        ax.text(0.5, 0.1, f'总记录 {int(options["n_step"])} 个时刻，'
                           f'每步 dt = {float(options["dt"]):g} s',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(0, 0.95)

    return on_figure


def hint(options):
    """按当前参数估计压力扩散到稳态所需时间与当前推进的总时间.

    一维压力扩散的特征时间按 ``t ≈ L²·μ·c/K`` 估算，其中
    ``c = dv_ratio/1e6`` 是单位体积的孔隙压缩系数。只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``perm`` / ``vis`` / ``dv_ratio`` /
            ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    t_total = dt * n_step
    return (f'特征扩散时间 L²·μ·c/K ≈ {t_char:.2e} s（{t_char / 86400:.2f} 天）；'
            f'当前推进 {t_total:.2e} s（约 {t_total / t_char:.2f} 个特征时间）')
