"""thermal/geothermal.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '井筒-储层耦合地热开发'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+/////+D/8s/858j338D138D1377z38Dx3r7w27/p2MG/xcaPsMyNiINDQWOiazUZAAAArUlEQVR42mNgGAWjgBbg7F0MgKrgPyYg0QTKAd87dPAQVYH86t27T+/evWc3DGx/g2aCirGJs7GxibGxsYsxiOmErsBq5sztM2d2d86cvqtzZvXymZsxFKSlbk1Liw5LS90Rlpa1LG0RpoIMmIK0tKillCkIS4teRrEJFLuBUl/gUpCGZAW53mwDKWjdEZERvbQNQ4GKiQsEOAOxiYszenTzY6So36NlwSgYrgAATCTmYzAsSaAAAAAASUVORK5CYII='
# ** tip = '填参数后计算：冷水经 1D 井筒注入 2D 圆柱储层，交替耦合求解并输出功率/出口温度曲线'


OPTIONS = {
    'rate_inj': dict(label='注入速率', unit='m³/s', group='井筒',
                     style='log', range=(1.0e-7, 1.0e-3)),
    'temp_inj': dict(label='注入水温', unit='K', group='井筒', range=(280.0, 400.0)),
    'heat_cond': dict(label='等效导热系数', unit='W/(m·K)', group='井筒',
                      range=(0.1, 20.0)),
    'dist': dict(label='流固换热距离', unit='m', group='井筒',
                 style='log', range=(1.0e-4, 1.0)),
    'res_temp': dict(label='储层初始温度', unit='K', group='储层',
                     range=(300.0, 600.0)),
    'res_denc': dict(label='储层体积热容 ρc', unit='J/(m³·K)', group='储层',
                     style='log', range=(1.0e6, 1.0e7)),
    'res_forward': dict(label='每次耦合前推时长', unit='s', group='求解控制',
                        style='log', range=(3600.0, 365 * 24 * 3600.0)),
    'time_max': dict(label='模拟总时长', unit='s', group='求解控制',
                     style='log', range=(3600.0, 100 * 365 * 24 * 3600.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：1D 井筒 + 2D 圆柱储层（x 轴向、r 径向）.

    Args:
        options: 参数字典（至少含 ``temp_inj`` / ``res_temp`` / ``rate_inj``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看功率与出口温度）')
        ax.axis('off')
        try:
            temp_inj = float(options['temp_inj'])
            res_temp = float(options['res_temp'])
            rate_inj = float(options['rate_inj'])
        except (KeyError, TypeError, ValueError):
            temp_inj, res_temp, rate_inj = 323.15, 473.15, 2.0e-4

        # 储层：2D 圆柱，x = 轴向 0~100 m，r = 径向 0~50 m
        ax.add_patch(Rectangle((0, 0), 100, 50, facecolor='#f6e8d5',
                               edgecolor='gray', lw=1.2))
        for x in (20, 40, 60, 80):
            ax.plot([x, x], [0, 50], color='0.85', lw=0.6, ls='--')
        ax.text(50, -10,
                f'2D 圆柱储层：x = 0~100 m，r = 0~50 m；'
                f'初始 {res_temp - 273.15:.0f} °C，ρc 见参数',
                ha='center', va='top', fontsize=9, color='gray')

        # 井筒：1D，0~100 m
        ax.plot([0, 100], [62, 62], color='#4575b4', lw=4)
        ax.annotate('', xy=(8, 62), xytext=(-6, 62),
                    arrowprops={'arrowstyle': '->', 'color': '#2166ac', 'lw': 2})
        ax.text(-8, 62, f'注入 {temp_inj - 273.15:.0f} °C\n{rate_inj:.2g} m³/s',
                ha='right', va='center', fontsize=9, color='#2166ac')
        ax.annotate('', xy=(106, 62), xytext=(92, 62),
                    arrowprops={'arrowstyle': '->', 'color': '#b2182b', 'lw': 2})
        ax.text(108, 62, '产出热水', ha='left', va='center', fontsize=9,
                color='#b2182b')
        ax.text(50, 68, '1D 井筒（0~100 m）', ha='center', va='bottom',
                fontsize=9, color='#4575b4')

        # 储层向井筒的换热方向
        for x in (10, 30, 50, 70, 90):
            ax.annotate('', xy=(x, 55), xytext=(x, 46),
                        arrowprops={'arrowstyle': '->', 'color': '#c0392b',
                                    'lw': 1.0})
        ax.set_xlim(-38, 132)
        ax.set_ylim(-22, 76)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出井筒置换时间、耦合次数与储层热扩散时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``rate_inj`` / ``res_denc`` / ``heat_cond`` /
            ``res_forward`` / ``time_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        rate_inj = float(options['rate_inj'])
        res_denc = float(options['res_denc'])
        k = float(options['heat_cond'])
        res_forward = float(options['res_forward'])
        time_max = float(options['time_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if rate_inj <= 0 or res_denc <= 0 or k <= 0 or res_forward <= 0 \
            or time_max <= 0:
        return ''
    # 井筒体积约 100 个 1 m 单元 × 0.01 m² = 1 m³
    well_time = 1.0 / rate_inj
    n_couple = time_max / res_forward
    t_res = 50.0 * 50.0 * res_denc / k
    return (f'井筒置换一遍 ≈ {well_time:.3g} s（{well_time / 3600:.2f} h）；'
            f'耦合 {n_couple:.0f} 次；储层径向热扩散特征时间 '
            f'r²·ρc/K ≈ {t_res / 86400 / 365:.1f} 年')
