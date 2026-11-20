"""thermal/thermal4.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '四点冷源导热'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////85dj/4eD/3tT/18//09P/0M3/zMz/y8v+ycz/x8f6v8C5w8PClJWIiIseOJKkRTknAAABD0lEQVR42mNgGBqA8R1OcACsgOfqbhxg9QOIgkupodiBFUzB8g7sIBquoBwrqBjBCmbOxK+g0lF4Ol4FJfl/LPEqKP7/f8t0PAoqvf//fzgdrxX//x/Gq2Dy+X/43VBpbJiOPxymd1IQkpWIIJqOVcGUTLgCt+lYFJRZNsPc57zNAouC4vcwH7b5QwIDVUGlDTyUJ7///6Ucq4IjEAUT3///lo5pRcr//+YQK6bsh0QImoIpfk/cocFp/cYMiyMrk81gvpwijD2gZsBjZCUFiZZQZBGMboIJhlCSI5xoCSX78pI8AhmHYNYjmHlHYilXDlewaxV2kA1VcEEJB1CFKnh7FxeAKGA4gxMIDJF6GQA4KQZqlBpMYAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：四个恒温冷点同时吸热，看温度场的叠加演化'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    't_init': dict(label='初始温度', unit='K', group='温度', range=(250, 800)),
    't_cold': dict(label='冷源温度', unit='K', group='温度', range=(250, 800)),
    'cold_mc': dict(label='冷源热容', unit='J/(m³·K)', group='温度', range=(1000000.0, 100000000000000.0), style='log'),
    'cold_r': dict(label='冷源距中心', unit='m', group='几何', range=(1, 45)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'heat_cond': dict(label='热导率', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 四个冷源.

    Args:
        options: 参数字典（至少含 ``cold_r`` / ``t_cold`` / ``t_init``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f6d5d5',
                               edgecolor='gray', lw=1.2))
        ax.text(-45, 45, f'{float(options["t_init"]):g} K', ha='left',
                va='top', fontsize=9, color='#a03030')
        r = float(options['cold_r'])
        for x, y in ((-r, 0), (r, 0), (0, -r), (0, r)):
            ax.plot([x], [y], marker='o', markersize=9, color='#4575b4')
        ax.text(0, 0, f'冷源 {float(options["t_cold"]):g} K\n距中心 {r:g} m',
                ha='center', va='center', fontsize=9, color='#4575b4')
        ax.text(-45, -45, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                          f'{float(options["time_years"]):g} 年',
                ha='left', va='bottom', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-58, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出冷源间距与热扩散特征时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``cold_r`` / ``denc`` / ``heat_cond`` /
            ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['cold_r'])
        denc = float(options['denc'])
        k = float(options['heat_cond'])
        years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r < 0 or denc <= 0 or k <= 0 or years <= 0:
        return ''
    t = r * r * denc / k if r > 0 else 0.0
    return (f'冷源距中心 {r:g} m，相邻冷源间距 {np.hypot(r, r):.1f} m；'
            f'特征扩散时间 r²·ρc/K ≈ {t:.2e} s（{t / 86400 / 365:.1f} 年），'
            f'模拟 {years:g} 年')
