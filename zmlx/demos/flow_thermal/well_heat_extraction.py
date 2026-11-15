# ** desc = '井截面取热：二维储层中一口定压生产井，井单元按井径收缩与相邻单元连接；岩石热量经导热与对流补给井，统计采热功率；储层地质力学，教学，第二讲'
# ** highlight = '#e31a1c'
# ** has_option = True
# ** caption = '井截面取热'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心井持续取热，看岩石/流体温度下降与采热功率'
"""井截面取热（单文件版）.

由外部 ``thermal`` 案例的 ``geothermal/cases/case_02.py`` 整理而来，把网格、
流体、建模、功率统计和绘图都收进这一个文件。

几何
----
x–z 二维剖面（y 方向只有一层，厚度 1 m），区域为 ``[-half, half] × [-half, half]``；
井位于中心，取离中心最近的单元作为**井单元**。井筒是沿 y 方向的圆柱，直径
``well_d``；井单元与相邻单元的导流面积按井筒侧表面的 1/4 与网格面求等效面积，
再与两侧半格长度合成（与 thermal 案例一致）。

物理设置
--------
- 初始温度：井单元 ``t_well``，其余岩石 ``t_res``；
- 岩石：体积热容 ``rock_denc``、热导率 ``rock_heat_cond``；
- 井单元体积热容放大 ``1e6`` 倍，当作恒温储热体；
- 初始压力 ``p_init``、孔隙度 ``porosity``、单相水饱和；
- 岩石热量通过导热和流体对流持续补给井，井单元能量变化换算成采热功率。

输出
----
- 3D 结果图：2×2 四个场（岩石温度、流体温度、密度、流体 z0）同时贴在
  y=0 剖面上，并叠加井筒与热流箭头；
- 「采热功率 ~ 时间」曲线（纵轴按稳定段定标，起始瞬态尖峰仍画出）；
- 求解过程中按 ``show_every`` 步刷新，界面里显示为可关闭的标签页。

Created by DeepSeek, 2026-11-15.

Modified by DeepSeek, 2026-11-15: 结果图与示意图统一为 3D；四个场同时显示，
功率曲线仍单独显示。
"""

import ast
import math

import numpy as np

from zmlx import *

#: 井单元体积热容的放大倍数（当作恒温储热体）.
WELL_HEAT_CAPACITY_BOOST = 1.0e6


def equivalent_area(s0, s1):
    """计算线性变截面通道的**流体阻力等效面积**（对数平均面积）.

    Args:
        s0: 一端的流通面积，m²。
        s1: 另一端的流通面积，m²。

    Returns:
        float: 等效面积；任一面积非正时返回 ``0.0``，两面积相等时原样返回。

    Created by DeepSeek, 2026-11-15.
    """
    if s0 <= 0 or s1 <= 0:
        return 0.0
    if s0 == s1:
        return float(s0)
    return (s1 - s0) / math.log(s1 / s0)


def get_average_area(s1, l1, s2, l2):
    """两段串联通道的等效面积（按长度加权的调和平均）.

    Args:
        s1: 第一段的流通面积，m²。
        l1: 第一段的长度，m。
        s2: 第二段的流通面积，m²。
        l2: 第二段的长度，m。

    Returns:
        float: 等效面积；任一面积非正时返回 ``0.0``。

    Created by DeepSeek, 2026-11-15.
    """
    if s1 <= 0 or s2 <= 0:
        return 0.0
    return (l1 + l2) / (l1 / s1 + l2 / s2)


def create_mesh(jx, jz, half):
    """创建 x–z 二维剖面网格（y 方向只有一层）.

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        half: 区域半宽，m（x、z 范围都是 ``[-half, half]``）。

    Returns:
        SeepageMesh: 规则六面体网格。

    Created by DeepSeek, 2026-11-15.
    """
    return create_cube(
        x=linspace(-half, half, jx + 1),
        y=[-0.5, 0.5],
        z=linspace(-half, half, jz + 1),
    )


def create_model(jx, jz, half, well_d, t_res, t_well, p_init,
                 porosity, perm, rock_denc, rock_heat_cond,
                 dt_max, cfl):
    """建网格、收缩井单元连接面，并创建热-流耦合模型.

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        half: 区域半宽，m。
        well_d: 井筒直径，m。
        t_res: 储层初始温度，K。
        t_well: 井底初始温度，K。
        p_init: 初始压力，Pa。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        rock_denc: 岩石体积热容，J/(m³·K)。
        rock_heat_cond: 岩石热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        cfl: CFL 数。

    Returns:
        tuple: ``(model, well_index, well_pos)``。

    Created by DeepSeek, 2026-11-15.
    """
    mesh = create_mesh(jx=jx, jz=jz, half=half)
    well_cell = mesh.get_nearest_cell(pos=[0.0, 0.0, 0.0])
    well_pos = well_cell.pos

    # 井模型：井筒侧表面的 1/4 与网格面求等效面积，再与两侧半格长度合成
    for face in well_cell.faces:
        well_share = 0.25 * math.pi * well_d * 1.0
        s1 = equivalent_area(well_share, face.area)
        face.area = get_average_area(s1, 0.5, face.area, 0.5)

    def is_well_cell(x, y, z):
        """这个坐标是否落在井单元内。"""
        return point_distance(well_pos, [x, y, z]) < 1.0e-5

    def get_denc(x, y, z):
        """体积热容：井单元放大，当作恒温储热体。"""
        if is_well_cell(x, y, z):
            return rock_denc * WELL_HEAT_CAPACITY_BOOST
        return rock_denc

    def get_temp(x, y, z):
        """初始温度：井单元取井底温度，其余取储层温度。"""
        return t_well if is_well_cell(x, y, z) else t_res

    def get_dist(x, y, z):
        """流体与固体之间的换热距离，m。"""
        return 0.01 if is_well_cell(x, y, z) else 0.2

    model = tfc.create(
        mesh=mesh,
        fludefs=[h2o.create(t_min=272, t_max=340, p_min=1.0e6,
                            p_max=40.0e6, name='h2o')],
        porosity=porosity,
        p=p_init,
        s=1.0,
        perm=perm,
        temperature=get_temp,
        denc=get_denc,
        gravity=[0.0, 0.0, -10.0],
        dist=get_dist,
        heat_cond=rock_heat_cond,
        cfl=cfl,
        dt_max=dt_max,
    )

    # 记下单元 z 坐标，用于追踪流体运动
    tfc.set_fa(model, 0, 'z0', tfc.get_z(model))

    # 每一步更新采热功率
    tfc.step_iteration.add_setting(model, name='update_power', args=['@model'])

    well_index = model.get_nearest_cell(pos=well_pos).index
    model.set_text(key='well_cell_id', text=f'{well_index}')
    return model, well_index, well_pos


def update_power(model):
    """每一步统计井单元的能量变化，并累积到 ``time2pow``.

    能量按 ``e = T × mc`` 估计；与上一次记录做差：

    .. code-block:: text

        power = (e_now - e_prev) / (t_now - t_prev)

    首次调用只存值、不计算功率。

    Created by DeepSeek, 2026-11-15.
    """
    idx = int(model.get_text(key='well_cell_id'))
    cell = model.get_cell(idx)
    ca_t = model.get_cell_key(key='temperature')
    ca_mc = model.get_cell_key(key='mc')

    t1 = tfc.get_time(model)
    e1 = cell.get_attr(ca_t) * cell.get_attr(ca_mc)

    t0 = model.get_text(key='well_t')
    e0 = model.get_text(key='well_e')
    model.set_text(key='well_t', text=repr(t1))
    model.set_text(key='well_e', text=repr(e1))

    if len(t0) == 0 or len(e0) == 0:
        return
    t0 = float(t0)
    e0 = float(e0)
    if not t1 > t0:
        return

    text = model.get_text(key='time2pow')
    data = ast.literal_eval(text) if len(text) > 0 else []
    data.append([t1, (e1 - e0) / (t1 - t0)])
    model.set_text(key='time2pow', text=repr(data))


def read_power(model):
    """读取 ``time2pow`` 里累积的时间 / 功率数据.

    Returns:
        tuple: ``(times, powers)``，单位分别是 s 和 W；没有数据时返回两个空列表。

    Created by DeepSeek, 2026-11-15.
    """
    text = model.get_text(key='time2pow')
    if len(text) == 0:
        return [], []
    try:
        data = ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return [], []
    times = [float(item[0]) for item in data]
    powers = [float(item[1]) for item in data]
    return times, powers


def show_state(model, jx, jz, well_pos, caption='实时状态', circle_radius=2.0):
    """画 2×2 三维状态图：四个场同时贴在 y=0 剖面上.

    Args:
        model: 渗流模型。
        jx: x 方向网格数。
        jz: z 方向网格数。
        well_pos: 井单元位置。
        caption: 图标题。
        circle_radius: 井筒示意半径，m。

    Modified by DeepSeek, 2026-11-15: 从 2D 子图改为 3D：四个场分别贴在
        y=0 平面上，并叠加沿 y 的井筒和热流箭头。

    Modified by DeepSeek, 2026-11-15: 恢复四个场同时显示；用 2×2 3D 子图，
        并用 ``computed_zorder=False`` 保证井筒 / 箭头不被云图遮住。
    """
    def on_figure(fig):
        fig.clear()
        x = tfc.get_x(model, shape=[jx, jz])
        z = tfc.get_z(model, shape=[jx, jz])
        half = max(abs(float(x.min())), abs(float(x.max())))
        r_well = max(circle_radius, 0.04 * half)
        theta = np.linspace(0.0, 2.0 * np.pi, 48)
        y_cyl = np.linspace(0.3, 1.1, 2)
        theta2, y2 = np.meshgrid(theta, y_cyl)
        x_cyl = float(well_pos[0]) + r_well * np.cos(theta2)
        z_cyl = float(well_pos[2]) + r_well * np.sin(theta2)

        panels = [
            ('岩石温度', tfc.get_ca(model, 'temperature', shape=[jx, jz]),
             'coolwarm', 'T / K'),
            ('流体温度', tfc.get_fa(model, 0, 'temperature', shape=[jx, jz]),
             'coolwarm', 'T / K'),
            ('流体密度', tfc.get_den(model, 0, shape=[jx, jz]),
             'viridis', 'ρ / (kg/m$^3$)'),
            ('流体 z0', tfc.get_fa(model, 0, 'z0', shape=[jx, jz]),
             'viridis', 'z0 / m'),
        ]
        for i, (title, data, cmap_name, unit) in enumerate(panels):
            ax = fig.add_subplot(2, 2, i + 1, projection='3d')
            ax.computed_zorder = False

            vmin = float(np.nanmin(data))
            vmax = float(np.nanmax(data))
            if not vmax > vmin:
                vmax = vmin + 1.0
            obj = ax.contourf(x, data, z, levels=np.linspace(vmin, vmax, 41),
                              zdir='y', offset=0, cmap=cmap_name, zorder=1)
            cbar = fig.colorbar(obj, ax=ax, shrink=0.64, pad=0.02, aspect=18)
            cbar.ax.tick_params(labelsize=7)
            cbar.set_label(unit, fontsize=8)

            ax.plot_surface(x_cyl, y2, z_cyl, color='#4575b4',
                            edgecolor='#1f4e79', linewidth=0.2,
                            alpha=0.9, shade=True, zorder=10)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.quiver(float(well_pos[0]) + dx * 0.55 * half, 1.15,
                          float(well_pos[2]) + dz * 0.55 * half,
                          -dx * 0.42 * half, 0.0, -dz * 0.42 * half,
                          color='#222222', arrow_length_ratio=0.15,
                          lw=0.7, zorder=10)

            ax.set_xlim(-half, half)
            ax.set_ylim(-0.8, 1.6)
            ax.set_zlim(-half, half)
            ax.set_yticks([])
            ax.set_ylabel('')
            ax.set_box_aspect((1.0, 0.3, 1.0))
            ax.view_init(elev=22, azim=60)
            ax.invert_xaxis()
            ax.grid(False)
            ax.tick_params(labelsize=7, pad=0)
            for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
                axis.pane.set_alpha(0.05)
            if i // 2 == 1:
                ax.set_xlabel('x / m', fontsize=8)
            if i % 2 == 0:
                ax.set_zlabel('z / m', fontsize=8)
            ax.set_title(title, fontsize=9)

        fig.suptitle(f'{caption}  time = {tfc.get_time(model, as_str=True)}',
                     fontsize=10)
        fig.subplots_adjust(left=0.035, right=0.90, bottom=0.10,
                            top=0.88, wspace=0.10, hspace=0.20)

    plot(on_figure, caption=caption, clear=True)


def show_power(model, caption='采热功率'):
    """画「采热功率 ~ 时间」曲线（纵轴按稳定段定标）.

    Args:
        model: 渗流模型。
        caption: 图标题。

    Created by DeepSeek, 2026-11-15.
    """
    times, powers = read_power(model)
    if len(times) == 0:
        return

    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        years = [t / (86400.0 * 365.0) for t in times]
        ax.plot(years, powers, color='#e31a1c', lw=1.4)
        # 纵轴按稳定段定标；起始瞬态尖峰仍画出，但可能超出画面顶部
        after = 10.0 / 365.0
        values = [p for t, p in zip(years, powers) if t >= after] or powers
        if len(values) > 0 and max(values) > 0:
            ax.set_ylim(0, max(values) * 1.05)
        ax.set_xlabel('时间 / 年')
        ax.set_ylabel('功率 / W')
        ax.grid(True)
        ax.set_title(caption)
        fig.tight_layout()

    plot(on_figure, caption=caption, clear=True)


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


def main(jx=80, jz=80, half=50.0, well_d=0.2,
         t_res=320.0, t_well=280.0, p_init=5.0e6,
         porosity=0.2, perm=1.0e-12,
         rock_denc=2650.0 * 790.0, rock_heat_cond=3.0,
         time_days=3650.0, dt_max_days=7.0, cfl=0.5,
         show_every=20, logger=print):
    """建井截面取热模型并求解.

    **签名就是参数表**：默认 80×80 网格、100 m 见方剖面、井径 0.2 m，
    储层 320 K / 井 280 K，模拟 10 年；高渗工况 ``perm=1e-12``。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        half: 区域半宽，m。
        well_d: 井筒直径，m。
        t_res: 储层初始温度，K。
        t_well: 井底初始温度，K（须低于 ``t_res``）。
        p_init: 初始压力，Pa。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        rock_denc: 岩石体积热容，J/(m³·K)。
        rock_heat_cond: 岩石热导率，W/(m·K)。
        time_days: 模拟时长，天。
        dt_max_days: 最大时间步长，天。
        cfl: CFL 数。
        show_every: 每隔多少步刷新一次图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 网格数; group=网格; range=10~200
        jz: label=z 网格数; group=网格; range=10~200
        half: label=区域半宽; unit=m; group=网格; range=5~200
        well_d: label=井径; unit=m; group=井; range=0.01~2
        t_res: label=储层温度; unit=K; group=温度; range=272~340
        t_well: label=井底温度; unit=K; group=温度; range=272~340
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~4e7
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-10
        rock_denc: label=岩石体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        rock_heat_cond: label=岩石热导率; unit=W/(m·K); group=物性; range=0.01~100
        time_days: label=模拟时长; unit=天; group=时间推进; range=1~20000
        dt_max_days: label=最大步长; unit=天; group=时间推进; style=log; range=0.01~100
        cfl: label=CFL 数; group=时间推进; range=0.01~2
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~500

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-15.
    """
    if jx < 3 or jz < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jz={jz}')
    if half <= 0 or well_d <= 0:
        raise ValueError(f'half 和 well_d 必须为正，实际 {half}, {well_d}')
    if not 272.0 <= t_well < t_res <= 340.0:
        raise ValueError(f'需要 272 <= t_well < t_res <= 340，实际 '
                         f't_well={t_well}, t_res={t_res}')
    if not 1.0e6 <= p_init <= 40.0e6:
        raise ValueError(f'初始压力须在水的物性表 [1, 40] MPa 内，实际 {p_init}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0 or rock_denc <= 0 or not 0.01 <= rock_heat_cond <= 100.0:
        raise ValueError('渗透率 / 体积热容 / 热导率越界')
    if time_days <= 0 or dt_max_days <= 0 or cfl <= 0:
        raise ValueError('时间参数必须为正')
    if show_every < 1:
        raise ValueError(f'show_every 必须 >= 1，实际 {show_every}')

    jx, jz = int(jx), int(jz)
    model, well_index, well_pos = create_model(
        jx=jx, jz=jz, half=half, well_d=well_d,
        t_res=t_res, t_well=t_well, p_init=p_init,
        porosity=porosity, perm=perm,
        rock_denc=rock_denc, rock_heat_cond=rock_heat_cond,
        dt_max=dt_max_days * 86400.0, cfl=cfl)

    if logger is not None:
        logger(f'{jx} × {jz} 网格（半宽 {half:g} m），井径 {well_d:g} m；'
               f'储层 {t_res:g} K / 井 {t_well:g} K；'
               f'模拟 {time_days:g} 天，最大步长 {dt_max_days:g} 天。')

    def show_all():
        """求解过程中按间隔刷新状态图 / 功率曲线."""
        step = tfc.get_step(model)
        if step == 1 or step % show_every == 0:
            show_state(model, jx, jz, well_pos, caption='实时状态')
            show_power(model)

    tfc.solve(
        model,
        time_max=time_days * 86400.0,
        extra_plot=show_all,
        plot_gui_only=False,
        slots={'update_power': update_power},
    )

    if logger is not None:
        logger(f'完成：time = {tfc.get_time(model, as_str=True)}')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
