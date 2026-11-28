"""hydrate/prod_v2_electric_heating.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物电加热 + 降压开采'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///+z///q6urk4N3g4ODj39zV4ujc3Ny43f+42PW42PS13PzPzs6z1vbAx8yxhowd0okwAAAAlUlEQVR42mNgoBLgO4MEjmNRcB5ZwXksCs4oIQE9LArOqbvAgTtWBSoIBS6jCmip4IyqMQKQZcLZ3rsIsA+bgq6ZcDCrb1ArWLVqJV4FsxoFd+JVsKL/v/RKfAoW/v//Ea+CGYQUEDRhxX4CbgD6opOycBj0sYmcJvcPTL4YVUA1BeqEIotgjVNDoM7ie4cE3jCMPAAAKzBc3Ew19wcAAAAASUVORK5CYII='
# ** tip = '填参数后计算：先以恒功率电加热分解水合物，再降压生产 3 年'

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
    'power': dict(label='电加热功率', unit='W', group='电加热', range=(10.0, 100000.0), style='log'),
    'heat_time': dict(label='电加热时长', unit='s', group='电加热', range=(3600.0, 100000000.0), style='log'),
    'prod_time': dict(label='降压生产时长', unit='s', group='时间推进', range=(3600.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：三层结构 + 生产井（兼电加热点）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_min`` / ``z_max`` /
            ``upper`` / ``lower`` / ``p_well`` / ``power`` / ``heat_time``）。

    Returns:
        callable: ``on_figure(fig)``。

    Created by hydrate-b, 2026-11-26.
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看加热 + 产气）')
        ax.axis('off')
        try:
            x_max = float(options['x_max'])
            z_min = float(options['z_min'])
            z_max = float(options['z_max'])
            upper = float(options['upper'])
            lower = float(options['lower'])
            p_well = float(options['p_well'])
            power = float(options['power'])
            heat_time = float(options['heat_time'])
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
                               facecolor='#cfe3f5', edgecolor='none'))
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
                f' 电加热 {power:g} W × {heat_time / 86400:g} 天',
                ha='left', va='center', fontsize=8, color='#d98c00')
        ax.text(x_max / 2, z_min - h * 0.04,
                f'x ∈ [0, {x_max:g}] m，z ∈ [{z_min:g}, {z_max:g}] m；'
                f'水合物层 {layer_top - layer_bottom:g} m 厚',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.05, x_max * 1.45)
        ax.set_ylim(z_min - h * 0.12, z_max + h * 0.03)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出水合物层厚度、压降幅度与加热 / 生产时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``z_min`` / ``z_max`` / ``upper`` /
            ``lower`` / ``p_well`` / ``p_ref`` / ``power`` / ``heat_time`` /
            ``prod_time``）。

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
        power = float(options['power'])
        heat_time = float(options['heat_time'])
        prod_time = float(options['prod_time'])
    except (KeyError, TypeError, ValueError):
        return ''
    layer = z_max - z_min - upper - lower
    if layer <= 0 or p_well <= 0 or p_ref <= 0 or power <= 0:
        return ''
    return (f'水合物层厚 {layer:g} m；顶面压力 {p_ref / 1e6:g} MPa → 井底 '
            f'{p_well / 1e6:g} MPa；电加热 {power:g} W × '
            f'{heat_time / 86400:g} 天，然后生产 {prod_time / 86400:g} 天')
