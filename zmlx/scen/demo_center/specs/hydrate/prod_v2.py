"""hydrate/prod_v2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物降压开采（竖直二维）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///+0///u7u7n5ubn4Nzg4ODj39zS4uvQ2+a42fe42PW42PSz2P3JztWy1/exnqbd6b30AAAAoklEQVR42mNgIBawJhkpIYAupgLey6FIIJ6QAnuKTRhVQC0F2OLiUhoS8CfHijfvkMB5LApe7lqFAINbwe5d+BXsPii5C6+Chfs/zsanYLXs///SeBXI//8PtgOfAim8JpwkYMWqPbIHZ+FVsHrObAoDaoBjk2CavN6BBPZjyxcuSMB/tJQb1IUYQRMuINVpSvpYFPxHAVjqRWQDlBQYRhgAAGV8i8ElnYAsAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：三层结构 + 中部生产井降压，看水合物分解产气'


OPTIONS = {
    'x_max': dict(label='x 方向长度', unit='m', group='几何', range=(5, 200)),
    'z_min': dict(label='z 最小值', unit='m', group='几何', range=(-500, 0)),
    'z_max': dict(label='z 最大值', unit='m', group='几何', range=(-100, 100)),
    'dx': dict(label='x 网格步长', unit='m', group='网格', range=(0.2, 10)),
    'dz': dict(label='z 网格步长', unit='m', group='网格', range=(0.2, 10)),
    'upper': dict(label='上覆层厚度', unit='m', group='层结构', range=(1, 200)),
    'lower': dict(label='下伏层厚度', unit='m', group='层结构', range=(1, 200)),
    's_hyd': dict(label='水合物饱和度', group='初始条件', range=(0, 1)),
    'p_well': dict(label='井底压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_ref': dict(label='压力参考值', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_grad': dict(label='压力梯度', unit='Pa/m', group='压力', range=(1000, 20000)),
    't_ref': dict(label='温度参考值', unit='K', group='温度', range=(250, 350)),
    't_grad': dict(label='地温梯度', unit='K/m', group='温度', range=(0, 0.2)),
    'perm_res': dict(label='储层渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'perm_seal': dict(label='隔层渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 100)),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进', range=(0.001, 100000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(100.0, 100000000.0), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：三层结构 + 生产井.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_min`` / ``z_max`` /
            ``upper`` / ``lower`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看分解产气）')
        ax.axis('off')
        x_max = float(options['x_max'])
        z_min, z_max = float(options['z_min']), float(options['z_max'])
        upper, lower = float(options['upper']), float(options['lower'])
        ax.add_patch(Rectangle((0, z_min), x_max, z_max - z_min,
                               fill=False, edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, z_max - upper), x_max, upper,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_min + lower), x_max,
                               (z_max - upper) - (z_min + lower),
                               facecolor='#cfe3f5', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_min), x_max, lower,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.text(x_max / 2, (z_max - upper + z_min + lower) / 2,
                '水合物层', ha='center', va='center', fontsize=9)
        ax.text(x_max / 2, z_max - upper / 2, '上覆层', ha='center',
                va='center', fontsize=8, color='#555555')
        ax.text(x_max / 2, z_min + lower / 2, '下伏层', ha='center',
                va='center', fontsize=8, color='#555555')
        ax.plot([x_max / 2], [(z_max - upper + z_min + lower) / 2],
                marker='o', markersize=9, color='#e05555')
        ax.text(x_max / 2, (z_max - upper + z_min + lower) / 2,
                f' 生产井 {float(options["p_well"]) / 1e6:g} MPa',
                ha='left', va='center', fontsize=8, color='#e05555')
        ax.text(x_max / 2, z_min - (z_max - z_min) * 0.04,
                f'x ∈ [0, {x_max:g}] m，z ∈ [{z_min:g}, {z_max:g}] m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.05, x_max * 1.05)
        ax.set_ylim(z_min - (z_max - z_min) * 0.12, z_max * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出水合物层厚度与井底压力对应的大致产气驱动（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``upper`` / ``lower`` / ``p_well`` /
            ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        upper = float(options['upper'])
        lower = float(options['lower'])
        p_well = float(options['p_well'])
        years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if upper < 0 or lower < 0 or p_well <= 0 or years <= 0:
        return ''
    return (f'水合物层厚约 {max(100.0 - upper - lower, 0.0):g} m（按默认 z 范围）；'
            f'井底 {p_well / 1e6:g} MPa，模拟 {years:g} 年')
