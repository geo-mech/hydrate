"""aqueous/test_3.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '对流 + 扩散（垂直剖面）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8/Pz5+fn39/ff3OSzsLGmlZVoh6/AXl5cXFxaWVlXV1fhT0/aLi5AcbMsVIipUtFKAAAAwklEQVR42mNgoBpg2zkTCWzDVMDtaIwAht6YCjjx8CAmGMBYLCEMDNZYFChAGcxn7x5m0MajgOfOmbt4FfieOXM2AJ+CXKCCBnwKYoEKEvApsAUqcMCngPXu2at4HcngccIBvwIQGFUwqmBUwagC0hS4Pw/Aq4Dl/7vveBXwv3v33gGPAgP/d+/eFeBTEA9U8ACfFUAT3uMzQYH937v3Bni9Wf//CT5fGAiwuMA4Atbk1FmpoUggG1MBaxoySGUYUgAAaA5VrY/1b5oAAAAASUVORK5CYII='
# ** tip = '填参数后计算：左上/右下两个浓度异常区，对流与较强扩散共同作用'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jz': dict(label='z 方向网格数', group='网格', range=(5, 300)),
    'radius': dict(label='异常区半径', unit='m', group='初始条件', range=(0.05, 1.5)),
    'x_low': dict(label='低浓度区中心 x', unit='m', group='初始条件', range=(-1, 1)),
    'z_low': dict(label='低浓度区中心 z', unit='m', group='初始条件', range=(-2, 2)),
    'x_high': dict(label='高浓度区中心 x', unit='m', group='初始条件', range=(-1, 1)),
    'z_high': dict(label='高浓度区中心 z', unit='m', group='初始条件', range=(-2, 2)),
    'co2_low': dict(label='低浓度区 CO2', group='初始条件', range=(0, 1)),
    'co2_high': dict(label='高浓度区 CO2', group='初始条件', range=(0, 1)),
    'co2_bg': dict(label='背景 CO2', group='初始条件', range=(0, 1)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-05), style='log'),
    'cfl': dict(label='流动 CFL 数', group='时间推进', range=(0.01, 2)),
    'diff_cfl': dict(label='扩散 CFL 数', group='时间推进', range=(0.01, 2)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(0.1, 100000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 左上/右下两个浓度异常区.

    Args:
        options: 参数字典（至少含 ``radius`` / ``x_low`` / ``z_low`` /
            ``x_high`` / ``z_high`` / ``co2_low`` / ``co2_high`` / ``co2_bg``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流-扩散）')
        ax.axis('off')
        ax.add_patch(Rectangle((-1, -2), 2, 4, fill=False,
                               edgecolor='gray', lw=1.5))
        r = float(options['radius'])
        for x, z, c, name, color in (
                (float(options['x_low']), float(options['z_low']),
                 options['co2_low'], '低 CO2', '#4575b4'),
                (float(options['x_high']), float(options['z_high']),
                 options['co2_high'], '高 CO2', '#e05555')):
            ax.add_patch(Circle((x, z), r, facecolor=color, edgecolor='none',
                                alpha=0.65))
            ax.text(x, z, f'{name}\nco2={float(c):g}', ha='center', va='center',
                    fontsize=8, color='white')
        ax.text(0, 0, f'背景 co2={float(options["co2_bg"]):g}', ha='center',
                va='center', fontsize=9, color='#555555')
        ax.annotate('', xy=(0.75, -1.4), xytext=(0.75, 1.4),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(0.82, 0, 'g', ha='left', va='center', fontsize=9, color='gray')
        ax.text(0, -2.15, f'{int(options["jx"])} × {int(options["jz"])} 网格；'
                          f'扩散系数 {float(options["diff"]):g} m²/s',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-1.15, 1.15)
        ax.set_ylim(-2.3, 2.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出异常区扩散特征时间与冷热区叠加情况（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``radius`` / ``diff``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        diff = float(options['diff'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or diff <= 0:
        return ''
    t = r * r / diff
    return (f'扩散特征时间 r²/d ≈ {t:.2e} s（{t / 86400:.2f} 天）；'
            f'd = {diff:g} m²/s')
