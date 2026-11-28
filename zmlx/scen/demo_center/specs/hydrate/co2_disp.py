"""``hydrate/co2_disp.py`` 的界面配置。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '水合物开采：CO₂ 注入 + 降压开采（双水平井）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////DJ///t7e3m5ubk3tne3t7E5Pfc3NvS2eC31/Sx1PPHx8eqy+qqsbd6YXzzWs0TAAAApklEQVR42mNgIAHYmLiAgcUEHAr8PDrAIOcBDgV2Fmlg4HNgVMGogqGiwDQUDHArqFoFBrU4FVTvBoO1uBVATCCoALcVa/fe3b13916cJsgwGxubKykpaePKvP7v3r37+x8IcGXe+/+h4AMOBXLq5eVF5eXltRNwBlR5OcGA2kVMQNVSEJKE4sJyJhjgSTCE0sNoxqGbAmiVZINLAd87KDjAMAqoDwD5b/LHCmH2/wAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：右侧水平井注入 CO₂，左侧水平井以 3 MPa 降压开采，看置换与分解产气'

OPTIONS = {
    'co2_mass_rate': dict(label='CO₂ 注入质量速率', unit='kg/s', group='注入',
                          style='log', range=(1e-6, 1e-2)),
    'year_beg_inj': dict(label='注入开始时间', unit='年', group='注入',
                         range=(0.0, 100.0)),
    'year_prod': dict(label='总生产时间', unit='年', group='时间推进',
                      range=(1.0, 100.0)),
    'years_max': dict(label='最长模拟时间', unit='年', group='时间推进',
                      range=(1.0, 1000.0)),
    'co2_temp': dict(label='注入 CO₂ 温度', unit='K', group='注入',
                     range=(200.0, 373.0)),
    'well_dist': dict(label='注采井距', unit='m', group='几何',
                      range=(10.0, 500.0)),
    'res_depth': dict(label='储层中心深度', unit='m', group='几何',
                      range=(30.0, 500.0)),
    'p_seabed': dict(label='海底压力', unit='Pa', group='海底边界',
                     style='log', range=(4.0e6, 3.0e7)),
    'res_perm': dict(label='储层渗透率', unit='m²', group='物性',
                     style='log', range=(1.0e-17, 1.0e-13)),
    'bound_perm': dict(label='隔层渗透率', unit='m²', group='物性',
                       style='log', range=(1.0e-17, 1.0e-13)),
    'dx': dict(label='x 网格尺寸', unit='m', group='网格', range=(0.5, 20.0)),
    'dz': dict(label='z 网格尺寸', unit='m', group='网格', range=(0.5, 20.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：上覆层 / 水合物储层 / 下伏层 + 注采双水平井.

    Args:
        options: 参数字典（至少含 ``well_dist`` / ``res_depth``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看注采结果）')
        ax.axis('off')
        try:
            well_dist = float(options['well_dist'])
            res_depth = float(options['res_depth'])
        except (KeyError, TypeError, ValueError):
            well_dist, res_depth = 60.0, 125.0
        z_top = -(res_depth - 25.0)
        z_bot = -(res_depth + 25.0)
        z_min = -(res_depth + 75.0)

        ax.add_patch(Rectangle((0, z_min), well_dist, -z_min,
                               fill=False, edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, z_top), well_dist, -z_top,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_min), well_dist, z_bot - z_min,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_bot), well_dist, z_top - z_bot,
                               facecolor='#cfe3f5', edgecolor='none'))
        ax.text(well_dist / 2, (z_top + z_bot) / 2, '水合物储层',
                ha='center', va='center', fontsize=9)
        ax.text(well_dist / 2, z_top / 2, '上覆层', ha='center',
                va='center', fontsize=8, color='#555555')
        ax.text(well_dist / 2, (z_min + z_bot) / 2, '下伏层', ha='center',
                va='center', fontsize=8, color='#555555')

        # 注入井（右）与生产井（左），均为水平井
        ax.plot([well_dist * 0.55, well_dist], [-res_depth, -res_depth],
                color='#c0392b', lw=3.0, solid_capstyle='round')
        ax.plot([0, well_dist * 0.45], [-res_depth, -res_depth],
                color='#2b6cb0', lw=3.0, solid_capstyle='round')
        ax.text(well_dist, -res_depth, ' CO₂ 注入井', ha='left',
                va='bottom', fontsize=8, color='#c0392b')
        ax.text(0, -res_depth, '生产井 3 MPa ', ha='right', va='top',
                fontsize=8, color='#2b6cb0')
        ax.annotate('', xy=(well_dist * 0.45, -res_depth),
                    xytext=(well_dist * 0.7, -res_depth),
                    arrowprops={'arrowstyle': '->', 'color': '#666666', 'lw': 1.2})

        ax.text(well_dist / 2, z_min * 1.06, f'井距 {well_dist:g} m；'
                f'储层 {res_depth:g} m 深（厚 50 m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-well_dist * 0.5, well_dist * 1.5)
        ax.set_ylim(z_min * 1.16, z_top * 0.15)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出 CO₂ 注入总量与网格规模（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``co2_mass_rate`` / ``year_beg_inj`` /
            ``year_prod`` / ``well_dist`` / ``res_depth`` / ``dx`` / ``dz``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        rate = float(options['co2_mass_rate'])
        year_beg = float(options['year_beg_inj'])
        years = float(options['year_prod'])
        well_dist = float(options['well_dist'])
        res_depth = float(options['res_depth'])
        dx = float(options['dx'])
        dz = float(options['dz'])
    except (KeyError, TypeError, ValueError):
        return ''
    if rate <= 0 or years <= year_beg or well_dist <= 0 or dx <= 0 or dz <= 0:
        return ''
    mass = rate * (years - year_beg) * 365.0 * 24.0 * 3600.0
    cells = (well_dist / dx) * ((res_depth + 75.0) / dz)
    return (f'CO₂ 注入总量约 {mass / 1e3:.3g} t（{years - year_beg:g} 年）；'
            f'网格约 {cells / 1e4:.2g} 万单元；生产井恒压 3 MPa')
