"""flow_2ph/oil_disp_wat.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '油驱水（注油采水）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////32///y8Ovi8f/i7/7q7Oje7P7c7v/a6PvT6PvI2/SCipt7kpx9gYhuKFQTm8TLAAAAhUlEQVR42mNgGFCw/t0HCEPYGCtIvP8fquDdGezgPUzBISWsQGH//08QBS8qZ2IDk/b9uwBV4F6ODVQoHGTAq6B80jFCCg6PKhhVMKpgVMGoAuIUhBNQcIWACXz/t5SGYgEhRVAF5///cHXBBmAK/v//d+8dVvAQogBe8+AC/P8TGIY7AACiIqaeuW3CMwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左下角注油、右上角定压出口，看油如何驱替水'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    'length': dict(label='区域边长', unit='m', group='几何', range=(1, 1000)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'q_inj': dict(label='注油流量', unit='m³/s', group='注入', range=(1e-10, 0.1), style='log'),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 10000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'v_out': dict(label='出口单元体积', unit='m³', group='注入', range=(1000.0, 1000000000000.0), style='log'),
    'oil_den': dict(label='油相密度', unit='kg/m³', group='流体', range=(1, 2000)),
    'oil_vis': dict(label='油相粘度', unit='Pa·s', group='流体', range=(1e-05, 10), style='log'),
    'water_den': dict(label='水相密度', unit='kg/m³', group='流体', range=(500, 1500)),
    'water_vis': dict(label='水相粘度', unit='Pa·s', group='流体', range=(1e-06, 1), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 左下角注油 + 右上角定压出口.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``q_inj`` / ``jx`` / ``jy``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看油驱水）')
        ax.axis('off')

        length = float(options['length'])
        ax.add_patch(Rectangle((0, 0), length, length, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0), length, length, facecolor='#d5e3f6',
                               edgecolor='none', alpha=0.6))
        ax.text(length / 2, length / 2, '初始充满水', ha='center', va='center',
                fontsize=10, color='#4575b4')
        # 注油井（左下）
        ax.plot([0], [0], marker='o', markersize=10, color='#e05555')
        ax.text(0, 0, ' 注油', ha='left', va='bottom', fontsize=9,
                color='#e05555')
        # 出口（右上）
        ax.plot([length], [length], marker='s', markersize=9, color='#4575b4')
        ax.text(length, length, '定压出口 ', ha='right', va='bottom',
                fontsize=9, color='#4575b4')
        ax.annotate('', xy=(length * 0.85, length * 0.85),
                    xytext=(length * 0.15, length * 0.15),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.6})
        ax.text(length / 2, -length * 0.06,
                f'{length:g} m × {length:g} m；q = {float(options["q_inj"]):g} m³/s；'
                f'{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.08, length * 1.08)
        ax.set_ylim(-length * 0.14, length * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计注入孔隙体积倍数.

    Args:
        options: 参数字典（至少含 ``length`` / ``porosity`` / ``q_inj`` /
            ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        porosity = float(options['porosity'])
        q_inj = float(options['q_inj'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or porosity <= 0 or time_days <= 0:
        return ''
    pore_volume = length * length * porosity
    injected = q_inj * time_days * 86400.0
    return (f'孔隙体积 ≈ {pore_volume:.3g} m³；模拟 {time_days:g} 天注入 '
            f'{injected:.3g} m³ ≈ {injected / pore_volume:.2f} 倍孔隙体积')
