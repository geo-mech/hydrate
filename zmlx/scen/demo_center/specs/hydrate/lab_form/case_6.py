"""``hydrate/lab_form/case_6.py`` 的界面配置。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '实验室尺度：CO2 水合物合成（持续注气）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////v0///p8Pfb7//X5/XM3O/J3PDG3PLG2ezF2e+oyOWetMecm5p0d3oHJYHCvY4RAAAAXElEQVR42mNgGAWjYOQBnv94wQEGhtRQCJi3ejcGeByGZJScqjE6MHmAbJed5yp0UIWiQM6zHB1EjCrAqmAmOshCVaDiggFQ42LPGQyAooD3LiY4MJpfRsEowAYAL0jL1PyRCRIAAAAASUVORK5CYII='
# ** tip = '填参数后计算：276.15 K / 1 MPa 岩心中持续注入 CO2 气，驱动 CO2 水合物生成'

OPTIONS = {
    'length': dict(label='岩心长度', unit='m', group='几何', range=(0.05, 5.0)),
    'radius': dict(label='岩心半径', unit='m', group='几何', range=(0.01, 1.0)),
    'jx': dict(label='轴向网格数', group='网格', range=(5, 500)),
    'jr': dict(label='径向网格数', group='网格', range=(2, 100)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.05, 0.6)),
    'perm': dict(label='绝对渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-11)),
    's_w': dict(label='初始自由水饱和度', group='初始条件', range=(0.0, 0.9)),
    'temperature': dict(label='初始温度', unit='K', group='初始条件',
                        range=(250.0, 350.0)),
    'p_init': dict(label='初始压力', unit='Pa', group='初始条件',
                   style='log', range=(1.0e5, 5.0e7)),
    'inject_rate': dict(label='注气速率', unit='m³/s', group='注入',
                        style='log', range=(1.0e-10, 1.0e-3)),
    'time_hours': dict(label='模拟时长', unit='小时', group='时间推进',
                       range=(0.1, 240.0)),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进',
                   style='log', range=(1.0e-8, 1.0)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进',
                   style='log', range=(1.0e-4, 3600.0)),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.01, 2.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱岩心的轴向剖面 + 注气端.

    Args:
        options: 参数字典（至少含 ``length`` / ``radius`` / ``porosity`` /
            ``s_w`` / ``temperature`` / ``p_init`` / ``inject_rate`` /
            ``jx`` / ``jr``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看合成过程）')
        ax.axis('off')
        try:
            L = float(options['length'])
            R = float(options['radius'])
            jx = int(options['jx'])
            jr = int(options['jr'])
            porosity = float(options['porosity'])
            s_w = float(options['s_w'])
            temperature = float(options['temperature'])
            p_init = float(options['p_init'])
            inject_rate = float(options['inject_rate'])
        except (KeyError, TypeError, ValueError):
            L, R = 0.5, 0.1
            jx, jr, porosity, s_w = 50, 10, 0.3, 0.6
            temperature, p_init, inject_rate = 276.15, 1e6, 1e-6

        # 岩心轴向剖面：x 为轴向，y 为径向（-R ~ R）
        ax.add_patch(Rectangle((0, -R), L, 2 * R, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.axhline(R, color='#2b6cb0', lw=1.8)
        ax.text(L * 0.5, R * 1.12, '定温边界（极大热容）', ha='center',
                va='bottom', fontsize=8, color='#2b6cb0')

        # 注气端（原点）
        ax.annotate('', xy=(L * 0.06, 0), xytext=(-L * 0.12, 0),
                    arrowprops={'arrowstyle': '->', 'color': '#c0392b', 'lw': 2.0})
        ax.text(-L * 0.15, 0, f'注气端\n{inject_rate:.2g} m³/s', ha='right',
                va='center', fontsize=8, color='#c0392b')
        ax.text(L * 0.55, 0, f'含水 + CO2 气岩心\nφ={porosity:g}，s_w={s_w:g}',
                ha='center', va='center', fontsize=9)
        ax.text(L * 0.5, -R * 1.35,
                f'L={L:g} m，R={R:g} m；{jx} × {jr} 网格\n'
                f'{temperature:g} K / {p_init / 1e6:g} MPa',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-L * 0.45, L * 1.1)
        ax.set_ylim(-R * 1.9, R * 1.9)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出注入总量 / 孔隙体积比与网格规模（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``radius`` / ``porosity`` /
            ``inject_rate`` / ``time_hours``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        L = float(options['length'])
        R = float(options['radius'])
        porosity = float(options['porosity'])
        inject_rate = float(options['inject_rate'])
        time_hours = float(options['time_hours'])
    except (KeyError, TypeError, ValueError):
        return ''
    if L <= 0 or R <= 0 or porosity <= 0 or inject_rate <= 0 or time_hours <= 0:
        return ''
    import math

    pore = math.pi * R * R * L * porosity
    injected = inject_rate * time_hours * 3600.0
    return (f'注入总量 ≈ {injected * 1e3:.3g} L，孔隙体积 ≈ {pore * 1e3:.3g} L '
            f'（约 {injected / pore:.2g} 倍孔隙体积）')
