"""hydrate/prod_v2_parallel.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物降压开采（多副本并行）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///+z///v7+/n5+fk4Nzg4ODj39vQ4uvc3uC42/m42PW42PK41/Sz1/fKzdCvnKiIX9CiAAAA5UlEQVR42mNgoBZg/Y8AP7Ap4HsUCgPB77AqeIxQ8J6ggjgCCl6wEjIhPgC/gnccTQQUsCoRMmHQKkiDgWQcCjpgoBm7gpt3YeDmPewKTq2CgpM0VbBmF34Fq0/Oxq/gpLTgKXwK1sz8/18an4LV8v//SxFSMPMUPivkCFix6uD7j3PwKlgzUZJAQJ3eQ/O4wKuAUIIhmOQeu8CAMw4FrUMh6w0JBR0EFDwyMoYCI6wKOJCqg3/YFDBwMCPYzFgV2DXD7DB+ik0Bg56REgwoGGFTwKGAYD/CpoDpxTsYePGAYRSQCgCRrWQ5shjIDAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：多个相同模型副本用线程池并行推进，看并行计算能力'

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
    'n_copy': dict(label='并行副本数', group='并行', range=(1, 64)),
    'step_max': dict(label='迭代步数上限', group='并行', range=(1, 100000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：三层结构 + 生产井 + 并行副本.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_min`` / ``z_max`` /
            ``upper`` / ``lower`` / ``p_well`` / ``n_copy`` / ``step_max``）。

    Returns:
        callable: ``on_figure(fig)``。

    Created by hydrate-b, 2026-11-26.
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」并行推进）')
        ax.axis('off')
        try:
            x_max = float(options['x_max'])
            z_min = float(options['z_min'])
            z_max = float(options['z_max'])
            upper = float(options['upper'])
            lower = float(options['lower'])
            p_well = float(options['p_well'])
            n_copy = int(options['n_copy'])
            step_max = int(options['step_max'])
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
        # 后面几个半透明的副本，示意「并行推进」
        for i in range(2, 0, -1):
            ax.add_patch(Rectangle((i * x_max * 0.08, z_min - i * h * 0.05),
                                   x_max, h, fill=False, edgecolor='#bbbbbb',
                                   lw=0.8))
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
        well_z = (z_min + z_max) / 2
        ax.plot([x_max / 2], [well_z], marker='o', markersize=9,
                color='#e05555')
        ax.text(x_max / 2, well_z, f' 井底 {p_well / 1e6:g} MPa',
                ha='left', va='center', fontsize=8, color='#e05555')
        ax.text(x_max / 2, layer_top - h * 0.12,
                f' {n_copy} 个副本并行，最多 {step_max} 步',
                ha='center', va='center', fontsize=8, color='#4575b4')
        ax.text(x_max / 2, z_min - h * 0.16,
                f'x ∈ [0, {x_max:g}] m，z ∈ [{z_min:g}, {z_max:g}] m；'
                f'水合物层 {layer_top - layer_bottom:g} m 厚',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.05, x_max * 1.4)
        ax.set_ylim(z_min - h * 0.28, z_max + h * 0.03)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出水合物层厚度、副本数与每步网格规模（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``z_min`` / ``z_max`` / ``upper`` /
            ``lower`` / ``x_max`` / ``dx`` / ``n_copy`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by hydrate-b, 2026-11-26.
    """
    try:
        z_min = float(options['z_min'])
        z_max = float(options['z_max'])
        upper = float(options['upper'])
        lower = float(options['lower'])
        x_max = float(options['x_max'])
        dx = float(options['dx'])
        n_copy = int(options['n_copy'])
        step_max = int(options['step_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    layer = z_max - z_min - upper - lower
    if layer <= 0 or dx <= 0:
        return ''
    jx = round(x_max / dx) + 1
    return (f'水合物层厚 {layer:g} m；{n_copy} 个副本并行 × 最多 {step_max} 步；'
            f'x 方向约 {jx} 个单元（每步同时推进 {n_copy} 个模型）')
