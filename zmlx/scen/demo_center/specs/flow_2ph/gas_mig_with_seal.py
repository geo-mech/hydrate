"""flow_2ph/gas_mig_with_seal.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '含隔挡层的气体运移'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+//////f3+Pnx8fD36Mfw0pnTvZqnpaCfn5+8mEvqb2qLiYpfX1/PQ0NwTEQMQNrUAAAAt0lEQVR42mNgoBbgvYsGAtAU+DIbIwMTngnoCtD4HKMKRhUMsAL5VXCwHKsC+zQ4WIVdQRhcQTkhE8oJmJCaTsiR2N1gq+ICAw6j0T2qYCgpYN/3XACfAuZ37949xaeA7/Xu3fvwJfu+3UAFD4AMRhwKgAbs3v0A7Bh0Bf4VHUDwDgTegFi16Ao455w5c2bOP5CCt2CmA9baE2EFDlAHcyQuAPLmOwN8NfS+d++e4K3CWcpLSa32ASvpnqw6kThoAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：气源向上运移遇到高排驱压力隔挡层，看气体如何侧向聚集'


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(5, 200)),
    'jz': dict(label='垂直网格数', group='网格', range=(5, 300)),
    'length': dict(label='水平长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='垂直高度', unit='m', group='几何', range=(10, 3000)),
    'source_x': dict(label='气源中心 x', unit='m', group='气源', range=(0, 2000)),
    'source_z': dict(label='气源中心 z', unit='m', group='气源', range=(-3000, 0)),
    'source_r': dict(label='气源半径', unit='m', group='气源', range=(1, 500)),
    'seal_x0': dict(label='隔挡层 x 起点', unit='m', group='隔挡层', range=(0, 2000)),
    'seal_x1': dict(label='隔挡层 x 终点', unit='m', group='隔挡层', range=(0, 2000)),
    'seal_z0': dict(label='隔挡层 z 起点', unit='m', group='隔挡层', range=(-3000, 0)),
    'seal_z1': dict(label='隔挡层 z 终点', unit='m', group='隔挡层', range=(-3000, 0)),
    'pc_max': dict(label='最大毛管压力', unit='Pa', group='隔挡层', range=(10000.0, 100000000.0), style='log'),
    'porosity': dict(label='背景孔隙度', group='物性', range=(0.01, 0.6)),
    'source_porosity': dict(label='气源区孔隙度', group='物性', range=(0.01, 1)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    't_surface': dict(label='地表温度', unit='K', group='温压场', range=(250, 350)),
    't_grad': dict(label='地温梯度', unit='K/m', group='温压场', range=(0, 0.2)),
    'p_surface': dict(label='地表压力', unit='Pa', group='温压场', range=(100000.0, 100000000.0), style='log'),
    'p_grad': dict(label='静水压力梯度', unit='Pa/m', group='温压场', range=(1000, 20000)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 10)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.1, 1000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 深部气源 + 隔挡层.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r`` / ``seal_x0`` / ``seal_x1`` /
            ``seal_z0`` / ``seal_z1``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看气体聚集）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        sx, sz = float(options['source_x']), float(options['source_z'])
        sr = float(options['source_r'])
        ax.add_patch(Rectangle((0, 0), length, height, fill=False,
                               edgecolor='gray', lw=1.5))
        # 隔挡层（换算成示意图坐标：z 从 -height..0）
        x0 = float(options['seal_x0'])
        x1 = float(options['seal_x1'])
        z0 = float(options['seal_z0']) + height
        z1 = float(options['seal_z1']) + height
        ax.add_patch(Rectangle((x0, min(z0, z1)), x1 - x0, abs(z1 - z0),
                               facecolor='#f0d8a8', edgecolor='#a08030',
                               lw=1.0, alpha=0.8))
        ax.text((x0 + x1) / 2, (z0 + z1) / 2, '隔挡层', ha='center',
                va='center', fontsize=9)
        if sr > 0:
            ax.add_patch(Circle((sx, sz + height), sr, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.0, alpha=0.6))
            ax.text(sx, sz + height, '气源', ha='center', va='center',
                    fontsize=9, color='white')
        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.05)
        ax.set_ylim(-height * 0.1, height * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出隔挡层厚度与最大毛管压力对应的气柱高度.

    气柱高度按 ``h = pc_max / (Δρ·g)`` 估算（Δρ 取 1000 kg/m³，g 取 10 m/s²），
    只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``seal_z0`` / ``seal_z1`` / ``pc_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        z0 = float(options['seal_z0'])
        z1 = float(options['seal_z1'])
        pc = float(options['pc_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if pc <= 0:
        return ''
    h = pc / (1000.0 * 10.0)
    return (f'隔挡层厚度 {abs(z1 - z0):g} m；最大毛管压力 {pc / 1e6:g} MPa '
            f'约能封堵 {h:g} m 高的气柱')
