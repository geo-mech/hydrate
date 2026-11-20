"""flow_2ph/oil_disp_wat_cap.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '压力+毛管力的油驱水'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+//////j7/P3u7Oro6Ojk5ee4papjY2NcXV5VVVWiLCzRAADGAAAjToIAEHvH5InYAAAAf0lEQVR42mNgGFDA9u+dAJjBHIoVhKn//28AVsC1ogMb6Oz7/x9iFCcuK+AmGGCVZ2Z7/w7C4sLlSg4F/AqYORIImRAwqmBUwaiCUQWjCohRwEnQBAP8CpjOHMevgOfO2QTsCrigCs6c2bkKK5hlQMAEKGC9e5tA9ccewDDEAQDCeErfJC+UFgAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：注入点高压驱动、叠加毛管力，看驱替效率如何变化'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    'length': dict(label='区域边长', unit='m', group='几何', range=(1, 1000)),
    'p_high': dict(label='注入点压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_low': dict(label='背景压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    's_oil_high': dict(label='注入点油饱和度', group='初始条件', range=(0, 1)),
    's_oil_low': dict(label='背景油饱和度', group='初始条件', range=(0, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'v_out': dict(label='定压单元体积', unit='m³', group='时间推进', range=(1000.0, 1000000000000.0), style='log'),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(1, 100000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 左下角高压注入点 + 右上角定压出口.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``p_high`` / ``p_low`` /
            ``s_oil_high`` / ``s_oil_low``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看驱替与毛管效应）')
        ax.axis('off')

        length = float(options['length'])
        ax.add_patch(Rectangle((0, 0), length, length, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.plot([0], [0], marker='o', markersize=11, color='#e05555')
        ax.text(0, 0,
                f' 高压注入点\n {float(options["p_high"]) / 1e6:g} MPa，'
                f'油 {float(options["s_oil_high"]):g}',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.plot([length], [length], marker='s', markersize=9, color='#4575b4')
        ax.text(length, length,
                f'定压出口 {float(options["p_low"]) / 1e6:g} MPa ',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.text(length * 0.55, length * 0.4,
                f'背景：油 {float(options["s_oil_low"]):g}',
                ha='center', va='center', fontsize=9, color='#555555')
        ax.annotate('', xy=(length * 0.8, length * 0.8),
                    xytext=(length * 0.2, length * 0.2),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.6})
        ax.text(length / 2, -length * 0.06,
                f'{length:g} m × {length:g} m；{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.1, length * 1.08)
        ax.set_ylim(-length * 0.14, length * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出驱替压差与注入点/背景的油饱和度对比.

    Args:
        options: 参数字典（至少含 ``p_high`` / ``p_low`` / ``s_oil_high`` /
            ``s_oil_low`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_high = float(options['p_high'])
        p_low = float(options['p_low'])
        s_high = float(options['s_oil_high'])
        s_low = float(options['s_oil_low'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_low <= 0:
        return ''
    return (f'驱替压差 {(p_high - p_low) / 1e6:+.2f} MPa；'
            f'注入点油饱和度 {s_high:g}，背景 {s_low:g}；'
            f'模拟 {time_days:g} 天')
