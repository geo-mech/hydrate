"""hydrate/prod_v2_vari_kr_inj_hot_water.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物注热水 + 降压（变相对渗透率）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////t7eno5+b24M/g4ODg4N/c4OLh39392cf108Px1MX30b7Ozs7Nzs/NxcG6hIH7V2XhAAAAqUlEQVR42mNgoBLgO4MEjmNR8O7cOwQ4j0XBGSElBJDDouCcaigC6GFTIOqCAKMKqKTAFasCtTQEwKbgnno5AmBV0L0bAfZjU9A5EwH6B7WC3bvxK5htKLgSr4LJ9v+l8CrY+P//x514TSCkgKAJm+3/WxHyhSWBcJg9BCILnwKCaZJQqj4nRiBfEM5Zo0UQtRQQqi8I1jjvapAqNWx1lhxSnfbuDcPIAwARfGRCnWZnFAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：变相渗模型先注 50°C 热水，再降压生产到设定年份'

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
    'dt_min': dict(label='最小步长', unit='s', group='时间推进', range=(0.001, 100000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(100.0, 100000000.0), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 100)),
    'inj_t': dict(label='注热温度', unit='K', group='注热水', range=(280.0, 450.0)),
    'inj_rate': dict(label='注入质量流量', unit='kg/s', group='注热水', range=(1e-09, 0.1), style='log'),
    'inj_time': dict(label='注热水时长', unit='s', group='注热水', range=(3600.0, 100000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：三层结构 + 生产井（兼注热水点，变相渗）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_min`` / ``z_max`` /
            ``upper`` / ``lower`` / ``p_well`` / ``inj_t`` / ``inj_time`` /
            ``time_years``）。

    Returns:
        callable: ``on_figure(fig)``。

    Created by hydrate-b, 2026-11-26.
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看注热 + 产气）')
        ax.axis('off')
        try:
            x_max = float(options['x_max'])
            z_min = float(options['z_min'])
            z_max = float(options['z_max'])
            upper = float(options['upper'])
            lower = float(options['lower'])
            p_well = float(options['p_well'])
            inj_t = float(options['inj_t'])
            inj_time = float(options['inj_time'])
            time_years = float(options['time_years'])
        except (KeyError, TypeError, ValueError):
            ax.text(0.5, 0.5, '参数不完整', ha='center', va='center',
                    transform=ax.transAxes)
            return
        layer_top = z_max - upper
        layer_bottom = z_min + lower
        if x_max <= 0 or z_min >= z_max or layer_top <= layer_bottom:
            ax.text(0.5, 0.5, '几何参数不完整', ha='center', va='center',
                    transform=ax.transAxes)
            return
        h = z_max - z_min
        ax.add_patch(Rectangle((0, z_min), x_max, h, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, layer_top), x_max, upper,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, layer_bottom), x_max, layer_top - layer_bottom,
                               facecolor='#f5e0d6', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_min), x_max, lower,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.text(x_max / 2, (layer_top + layer_bottom) / 2, '水合物层',
                ha='center', va='center', fontsize=9)
        ax.text(x_max / 2, layer_top + upper / 2, '上覆层', ha='center',
                va='center', fontsize=8, color='#555555')
        ax.text(x_max / 2, z_min + lower / 2, '下伏层', ha='center',
                va='center', fontsize=8, color='#555555')
        well_z = (z_min + z_max) / 2
        ax.plot([x_max / 2], [well_z], marker='o', markersize=9,
                color='#e05555')
        ax.text(x_max / 2, well_z, f' 井底 {p_well / 1e6:g} MPa',
                ha='left', va='center', fontsize=8, color='#e05555')
        ax.text(x_max / 2, well_z - h * 0.08,
                f' 注 {inj_t - 273.15:g}°C 热水 × {inj_time / 86400:g} 天',
                ha='left', va='center', fontsize=8, color='#c05000')
        ax.text(x_max / 2, layer_top - h * 0.16,
                ' 变相渗：kr 随水合物饱和度更新',
                ha='center', va='center', fontsize=8, color='#2e7d32')
        ax.text(x_max / 2, z_min - h * 0.04,
                f'x ∈ [0, {x_max:g}] m，z ∈ [{z_min:g}, {z_max:g}] m；'
                f'模拟 {time_years:g} 年',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.05, x_max * 1.45)
        ax.set_ylim(z_min - h * 0.12, z_max + h * 0.03)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出水合物层厚度、压降幅度与注热 / 模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``z_min`` / ``z_max`` / ``upper`` /
            ``lower`` / ``p_well`` / ``p_ref`` / ``inj_t`` / ``inj_rate`` /
            ``inj_time`` / ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by hydrate-b, 2026-11-26.
    """
    try:
        z_min = float(options['z_min'])
        z_max = float(options['z_max'])
        upper = float(options['upper'])
        lower = float(options['lower'])
        p_well = float(options['p_well'])
        p_ref = float(options['p_ref'])
        inj_t = float(options['inj_t'])
        inj_rate = float(options['inj_rate'])
        inj_time = float(options['inj_time'])
        time_years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    layer = z_max - z_min - upper - lower
    if layer <= 0 or p_well <= 0 or p_ref <= 0 or inj_rate <= 0:
        return ''
    return (f'水合物层厚 {layer:g} m；顶面压力 {p_ref / 1e6:g} MPa → 井底 '
            f'{p_well / 1e6:g} MPa；注 {inj_t - 273.15:g}°C 热水 '
            f'{inj_rate * 86400:g} kg/天 × {inj_time / 86400:g} 天，'
            f'总模拟 {time_years:g} 年')
