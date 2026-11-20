"""flow_thermal/well_heat_extraction.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '井截面取热'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////z5///++PX/8e7/8O3/7+z/7uz/7uv/7ur67+z+6uf74t/y2dfBmJh6MzNNOYKrAAADGElEQVR42t3Vz0/TYBgH8JdMjbKNsjiJBxP+BQiLIRnGA61imPGwiksGNzzJwUQvxosJG3nNLhjRzACRP0ADZBvZ0nc4QkkkfTsgBCPZu26cde3i0WStb7cZ1o5x1yW97Pvp8/T90bcA/N+/7vNT1TAGOseKYeg/mZUO6WfNMCrzwMH02hPzDzdN1TXQtSsJjDXtopeDNtYPABgWkAhjraCn2mz8A4ALQiEOwzbQXTVLV3pBFxbSkV3YBkBVU3PA4RfSeAxGjk0w/dAKVHBdwCEYMa9jOOcXEb5treBKR9BYA4jcokxw0tbCBaO0fBRzExNEJkhkn/e3gxAMonFMSIb1izBpa+GkwBfGRSz7xNDrSREmHtgAy8oykfBQ/iYdhQk+WkDJhUhR4IN4Ot/XAOtfrMAtJdEwfIf5Jph+uteSO6olJ9cYRQP4k+h7yVJhjz4kagKRDWcJzlnB6inwFjDBIjtvBf0NEBHYzU9E4kd24JoF/GKccA5x7IciUVgxJIynzgDBpRk6iwN53/Go55Yd/Gac9+gsZoKicjiYyCrqThtwYwn5QultTb2hqmQ8yb/SWkGNcfIsehLsva9olYLn6kgSHVpAhbkMIfIsK+qJUhu6s5glUs4C9DpQVJLx9m0XMM4m2TVbhYsUkEGPMKrMmPNAR6G2ApXxxiEauvtCxgonhuBkO/DFowG6m4qzm9foYgVSMGcDo/yijKUFga2vZmAjbq+QIkRmufpqHlGQ5O0VvmXYQHO5j2B0RMD7NrAF4fLf/cAhmXy1t9hKN8Gml8h46dkjawuFOWgAwZfPkhQ3smEbhcHsm4CnWx8v0PciQIHeCjQK6vNAHrNRcxSpmBWUmP1ImM7DW3NfUjCFE8AOcGMe6L4UY/gluKTWrOBE4gOh+hseIwng0gwdOFrAKlN+D6fo2YDCaB1cMWOgGVaQNgGUZ5txyai0tug3QeAlXgfOeqxYYwCYnnI6lj2NVfshSwF+04xLht5+Pms95caT07v1sw5wt1HWjFrH2OzRvLvzN0I/P6bnuaGvnP+JGviXP7B/AFWKHqlJz006AAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：中心井持续取热，看岩石/流体温度下降与采热功率'


import numpy as np


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──

WELL_HEAT_CAPACITY_BOOST = 1.0e6


OPTIONS = {
    'jx': dict(label='x 网格数', group='网格', range=(10, 200)),
    'jz': dict(label='z 网格数', group='网格', range=(10, 200)),
    'half': dict(label='区域半宽', unit='m', group='网格', range=(5, 200)),
    'well_d': dict(label='井径', unit='m', group='井', range=(0.01, 2)),
    't_res': dict(label='储层温度', unit='K', group='温度', range=(272, 340)),
    't_well': dict(label='井底温度', unit='K', group='温度', range=(272, 340)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 40000000.0), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'rock_denc': dict(label='岩石体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'rock_heat_cond': dict(label='岩石热导率', unit='W/(m·K)', group='物性', range=(0.01, 100)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(1, 20000)),
    'dt_max_days': dict(label='最大步长', unit='天', group='时间推进', range=(0.01, 100), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 500)),
}


def draw_sketch(options):
    """画出 3D 模型示意图：y=0 剖面 + 中心井筒 + 热流箭头.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``half`` / ``well_d`` /
            ``t_res`` / ``t_well`` / ``perm``）。

    Returns:
        callable: ``on_figure(fig)``。

    Modified by DeepSeek, 2026-11-15: 从 2D 示意图改为 3D（mplot3d）：
        画出 y=0 储层剖面、沿 y 的井筒和指向井的热流箭头。
    """
    def on_figure(fig):
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection

        fig.clear()
        ax = fig.add_subplot(1, 1, 1, projection='3d')
        fig.suptitle('井截面取热示意（3D）', y=0.985)

        half = float(options['half'])
        well_d = float(options['well_d'])
        r_well = max(2.0, 0.04 * half)

        # y=0 储层剖面
        plane = Poly3DCollection(
            [[(-half, 0, -half), (half, 0, -half),
              (half, 0, half), (-half, 0, half)]],
            facecolor='#fbe9e7', edgecolor='#8c2d2d',
            linewidths=1.2, alpha=0.65)
        ax.add_collection3d(plane)

        # 剖面网格（示意）
        n = 5
        for i in range(n + 1):
            t = -half + 2.0 * half * i / n
            ax.plot([-half, half], [0, 0], [t, t],
                    color='#d8a7a7', lw=0.6)
            ax.plot([t, t], [0, 0], [-half, half],
                    color='#d8a7a7', lw=0.6)

        # 井筒：沿 y 的圆柱（半径放大到可见）
        theta = np.linspace(0.0, 2.0 * np.pi, 48)
        yy = np.linspace(-0.5, 0.5, 2)
        theta2, y2 = np.meshgrid(theta, yy)
        x_cyl = r_well * np.cos(theta2)
        z_cyl = r_well * np.sin(theta2)
        ax.plot_surface(x_cyl, y2, z_cyl, color='#4575b4',
                        edgecolor='#1f4e79', linewidth=0.3,
                        alpha=0.9, shade=True)

        # 从四周指向井的热流箭头
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ax.quiver(dx * 0.58 * half, 0.15, dz * 0.58 * half,
                      -dx * 0.46 * half, 0.0, -dz * 0.46 * half,
                      color='#e05555', arrow_length_ratio=0.18, lw=1.5)

        ax.set_xlabel('x / m')
        ax.set_ylabel('y / m')
        ax.set_zlabel('z / m')
        ax.set_xlim(-half, half)
        ax.set_ylim(-0.8, 0.8)
        ax.set_zlim(-half, half)
        ax.set_yticks([])
        ax.set_box_aspect((1.0, 0.25, 1.0))
        ax.view_init(elev=22, azim=60)
        ax.invert_xaxis()
        ax.grid(False)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_alpha(0.05)

        fig.text(
            0.02, 0.93,
            '浅红平面：y=0 储层剖面\n'
            '蓝色圆柱：中心井（示意半径）\n'
            '红色箭头：热流方向\n'
            f'储层 {float(options["t_res"]):g} K；'
            f'井 {float(options["t_well"]):g} K\n'
            f'井径 {well_d:g} m；{int(options["jx"])} × {int(options["jz"])} 网格；'
            f'k = {float(options["perm"]):.1e} m^2',
            ha='left', va='top', fontsize=8, color='#8c2d2d',
            bbox=dict(boxstyle='round', facecolor='white',
                      alpha=0.82, edgecolor='#cccccc'))
        fig.subplots_adjust(left=0.03, right=0.97, bottom=0.08, top=0.88)

    return on_figure


def hint(options):
    """给出温差与模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``t_res`` / ``t_well`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by DeepSeek, 2026-11-15.
    """
    try:
        t_res = float(options['t_res'])
        t_well = float(options['t_well'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'储层-井温差 {t_res - t_well:g} K；模拟 {time_days:g} 天；'
            f'井单元体积热容放大 {WELL_HEAT_CAPACITY_BOOST:.0e} 倍')
