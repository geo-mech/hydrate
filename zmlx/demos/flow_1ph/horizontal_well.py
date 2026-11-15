# ** desc = '水平井案例：y=0 平面内 x=-5~5, z=0 的水平井段通过多个 Face 连接到 y=10 的大体积井单元；每个面用 thermal 等效面积法（井筒 πd·Δx 与网格面 Δx·Δz 合成），演示扁平压力场/泄油区；储层地质力学，教学，第二讲'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '水平井模型：扁平压力场与泄油区'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：x=-5~5 的水平井段通过多个井面连到 y=10 井单元，看压力场如何沿水平段铺开'
"""水平井模型（**无热耦合**）：二维储层 + 一条平面内的水平井段.

本案例由外部 ``geothermal`` 的「井截面取热」案例改写而来：几何与单相渗流
保留，去掉所有温度 / 热容 / 导热相关设置。

教学用途
--------
这是「水平井」案例：水平段沿 x 展布，泄油区 / 压力场是**扁的**，不是圆形的；
压力场沿水平段铺开，而不是像垂直井那样围绕一个点。井指数 / 连接面积也由
水平段的长度和井径共同决定。

几何与井模型
------------
x–z 二维剖面（y 方向只有一层，厚度 1 m），区域为 ``[-half, half] × [-half, half]``；
平面内的储层单元**保持原样**，不做任何面积收缩。

井不再是一个点，而是 **x–z 平面内的一条水平线段**：默认 ``x ∈ [-5, 5]``、
``z = 0``，可以用 ``well_x0`` / ``well_x1`` / ``well_z`` 自定义。线段穿过的每个
储层单元都通过一个 Face 连接到 ``y = 10`` 处的**大体积井单元**（体积 ``v_well``）。

每个连接面的面积**不是**把总井面简单均分，而是沿用 thermal 案例的等效面积法：
对井线穿过的每个单元，取该单元内的井筒侧表面 ``s_well = πd·Δx`` 与单元朝
y 方向的网格面 ``s_grid = Δx·Δz``，先求线性变截面的等效面积，再与两侧各半格
长度合成：

.. code-block:: text

    s1    = equivalent_area(s_well, s_grid)
    A_face = get_average_area(s1, 0.5, s_grid, 0.5)

其中 ``Δx`` / ``Δz`` 是网格单元在 x / z 方向的宽度（y 方向层厚 1 m）。
这样每个面的面积同时考虑了井径、井段长度和网格面大小，而不是只按井径分配。
井单元位于 y=10，不在 y=0 平面内，因此绘图时把它屏蔽掉，只画真实的平面单元，
并在平面上画出这条井线。

边界与初始状态
--------------
- 储层和四周定压边界：20 MPa；
- 井单元：10 MPa（定压生产井）；井单元体积很大，压力在流动中近似不变；
- 四周边界单元的孔隙度放大到 ``POROSITY_FIXED``（数值技巧），保持定压；
- 初始时刻除井单元外全场 20 MPa，开井后压力从井线向外传播，形成压力漏斗；
- 流体为液态水，单相饱和，无温度场（``disable_ther`` / ``disable_heat_exchange``）。

输出
----
3D 结果图：在 y=0 平面上用 ``contourf`` 贴压力云图，叠加水平段、y=10 井单元
及多个连接面。不画产量曲线。

用法
----
GUI：在「帮助 → 示例」里选 ``flow_1ph/horizontal_well``，点「打开界面」改参数。

命令行::

    python zmlx/demos/flow_1ph/horizontal_well.py
    python zmlx/demos/flow_1ph/horizontal_well.py --no-gui

⚠️ 从参数界面运行时，界面会传 ``logger=None``；勾选「打印每步进度」
（``verbose``）后 step 日志才会 ``print`` 到右侧控制台。脚本直跑默认
``logger=print``，会正常打印。

Created by DeepSeek, 2026-11-15.

Modified by DeepSeek, 2026-11-15: 井改为 y=10 的独立大体积单元，通过单个 Face
连接中心单元；绘图屏蔽井单元，只画 y=0 平面。

Modified by DeepSeek, 2026-11-15: 井从单个中心单元改为 x–z 平面内的水平线段，
井线穿过的每个储层单元各用一个 Face 连接 y=10 的井单元；每个面的面积按
thermal 案例的等效面积法（``πd·Δx`` 与 ``Δx·Δz`` 合成），绘图同时画出井线。

Modified by DeepSeek, 2026-11-15: 新增 ``verbose`` 开关；界面运行且
``logger=None`` 时，只有勾选它才打印每步进度。

Modified by DeepSeek, 2026-11-15: 压力场默认色表由 ``RdYlBu_r`` 改为
``coolwarm``。

Modified by DeepSeek, 2026-11-15: 结果图改为 3D，在 y=0 平面上贴压力云图；
示意图与结果图共用水平段 / 井单元 / 连接面几何。
"""

import math

from zmlx import create_cube, gui, h2o, linspace, plot, tfc

#: 四周定压边界单元的孔隙度放大倍数（**数值技巧，不是物理孔隙度**）.
#:
#: 孔隙度决定单元孔隙体积；把它放大到 1e12 后，同样的流量引起的压力变化可以
#: 忽略，于是边界在求解过程中保持定压。井单元不用它 —— 井单元的体积由
#: ``v_well`` 直接放大。它和外部取热案例里「把体积热容放大 1e6 倍来保持温度」
#: 是同一个思路，只不过这里保持的是压力。
POROSITY_FIXED = 1.0e12


def equivalent_area(s0, s1):
    """计算线性变截面通道的**流体阻力等效面积**（对数平均面积）.

    假设通道长 ``L``、流通面积从 ``s0`` 线性变到 ``s1``，满足
    ``dp = dL / s``；等效面积取 ``(s1 - s0) / ln(s1 / s0)``。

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

    等效面积 ``(l1 + l2) / (l1/s1 + l2/s2)``；长度只取比例，绝对长度没有意义。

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
        SeepageMesh: 规则六面体网格，单元数 ``jx * jz``。

    Created by DeepSeek, 2026-11-15.
    """
    return create_cube(
        x=linspace(-half, half, jx + 1),
        y=[-0.5, 0.5],
        z=linspace(-half, half, jz + 1),
    )


def create_model(jx, jz, half, well_d, well_x0, well_x1, well_z,
                 p_res, p_well, porosity, perm, v_well, dt_ini, dt_max):
    """建平面网格，在 y=10 加井单元，并把井线穿过的每个单元连到井单元.

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        half: 区域半宽，m。
        well_d: 井筒直径，m。
        well_x0: 井线起点 x，m。
        well_x1: 井线终点 x，m（须大于 ``well_x0``）。
        well_z: 井线所在的 z，m；取离它最近的网格行。
        p_res: 储层与边界压力，Pa。
        p_well: 井底压力，Pa。
        porosity: 储层孔隙度（四周边界另有放大值）。
        perm: 渗透率，m²。
        v_well: 井单元体积，m³（取大值使井压近似不变）。
        dt_ini: 初始时间步长，s。
        dt_max: 最大时间步长，s。

    Returns:
        tuple: ``(model, well_pos, well_line)`` —— 模型、井单元位置
        ``[(x0+x1)/2, 10, z_well]``、井线 ``(x0, x1, z_well)``。

    Modified by DeepSeek, 2026-11-15: 井从单个中心单元改为 x–z 平面内的水平
        线段；井线穿过的每个单元各用一个 Face 连到 y=10 的大体积井单元；
        每个面的面积按 thermal 案例的等效面积法，由 ``s_well = πd·Δx`` 与
        ``s_grid = Δx·Δz`` 合成，而不是把总井面简单均分。
    """
    mesh = create_mesh(jx=jx, jz=jz, half=half)
    plane_cells = list(mesh.cells)

    x_min = min(cell.pos[0] for cell in plane_cells)
    x_max = max(cell.pos[0] for cell in plane_cells)
    z_min = min(cell.pos[2] for cell in plane_cells)
    z_max = max(cell.pos[2] for cell in plane_cells)
    tol = 1.0e-6

    # 井线所在的那一行：取离 well_z 最近的网格行
    z_rows = sorted({round(cell.pos[2], 9) for cell in plane_cells})
    z_well = min(z_rows, key=lambda z: abs(z - well_z))
    selected = [cell for cell in plane_cells
                if well_x0 - tol <= cell.pos[0] <= well_x1 + tol
                and abs(cell.pos[2] - z_well) < tol]
    if len(selected) == 0:
        raise ValueError(f'井线 x=[{well_x0}, {well_x1}], z={well_z} 没有选中任何单元')

    # 井单元放在 y=10，与平面内的真实储层单元分开
    well_pos = [(well_x0 + well_x1) / 2.0, 10.0, z_well]
    well_cell = mesh.add_cell(pos=well_pos, vol=v_well)

    # 每个连接面的面积沿用 thermal 案例的等效面积法：
    #   s_well = πd·Δx（该单元内井筒侧表面）
    #   s_grid = Δx·Δz（单元朝 y 方向的网格面）
    # 先求线性变截面等效面积，再与两侧各半格长度合成。
    dx = 2.0 * half / jx
    dz = 2.0 * half / jz
    grid_area = dx * dz
    # 连接面的 dist 取 1 m：它只用于把面积换算成导流系数，和 y=10 的几何距离无关
    for cell in selected:
        well_share = math.pi * well_d * dx
        s1 = equivalent_area(well_share, grid_area)
        face_area = get_average_area(s1, 0.5, grid_area, 0.5)
        mesh.add_face(cell, well_cell, dist=1.0, area=face_area)

    def is_well(x, y, z):
        """y=10 处的井单元；用 y > 5 与 y=0 平面内的真实单元区分。"""
        return y > 5.0

    def is_boundary(x, y, z):
        """这个坐标是否落在四周定压边界单元内。"""
        return (abs(x - x_min) < tol or abs(x - x_max) < tol
                or abs(z - z_min) < tol or abs(z - z_max) < tol)

    def get_p(x, y, z):
        """初始压力：井单元取井底压力，其余取储层压力。"""
        return p_well if is_well(x, y, z) else p_res

    def get_porosity(x, y, z):
        """四周边界用放大孔隙度，普通储层和井单元用给定孔隙度。"""
        if is_boundary(x, y, z):
            return POROSITY_FIXED
        return porosity

    fludefs = [h2o.create(t_min=272, t_max=340, p_min=1.0e6,
                          p_max=40.0e6, name='h2o')]
    model = tfc.create(
        mesh=mesh,
        fludefs=fludefs,
        porosity=get_porosity,
        p=get_p,
        s=1.0,
        perm=perm,
        gravity=[0.0, 0.0, -10.0],
        disable_ther=True,
        disable_heat_exchange=True,
        cfl=0.5,
        dt_ini=dt_ini,
        dt_max=dt_max,
    )
    return model, well_pos, (well_x0, well_x1, z_well)


def _draw_well_geometry(ax, x0, x1, z0):
    """在 3D 轴上画水平段、y=10 井单元和多个连接面（示意）.

    Args:
        ax: 3D axes。
        x0: 水平段起点 x，m。
        x1: 水平段终点 x，m。
        z0: 水平段所在 z，m。

    Returns:
        float: 井单元顶面的 y 坐标，供设置坐标范围。

    Created by DeepSeek, 2026-11-15.
    """
    xc = (x0 + x1) / 2.0
    y_well = 10.0
    box = max(1.2, 0.18 * (x1 - x0))
    y_lo = y_well - box / 2.0
    y_hi = y_well + box / 2.0
    # 与云图同在 y=0；用较高 zorder 避免被云图遮住
    y_line = 0.0

    # 平面内的水平段
    ax.plot([x0, x1], [y_line, y_line], [z0, z0], color='#1f4e79', lw=4,
            solid_capstyle='round', zorder=10)

    # y=10 处的大体积井单元：立方体
    ax.bar3d(xc - box / 2.0, y_lo, z0 - box / 2.0,
             box, box, box, color='#fde0dd',
             edgecolor='#e05555', alpha=0.85, linewidth=1.2, zorder=10)

    # 多个连接面（示意：抽 5 条）
    for i in range(5):
        x = x0 + (x1 - x0) * (i + 0.5) / 5.0
        ax.plot([x, xc], [y_line, y_lo], [z0, z0], '--',
                color='#e05555', lw=1.0, zorder=10)
    return y_hi


def draw_result(model, jx, jz, well_line,
                press_scale=1e6, press_unit='MPa',
                cmap_name='coolwarm'):
    """画 3D 结果：y=0 平面压力云图 + 水平段 + y=10 井单元.

    Args:
        model: 渗流模型。
        jx: x 方向网格数。
        jz: z 方向网格数。
        well_line: 井线 ``(x0, x1, z)``，画在压力场上。
        press_scale: 压力换算系数，默认 MPa。
        press_unit: 压力单位标签。
        cmap_name: 压力场色表，默认 ``coolwarm``。

    Modified by DeepSeek, 2026-11-15: 井单元移到 y=10 后不再参与平面绘图；
        用 ``y < 5`` 的 mask 过滤井单元，并在平面上叠加井线。

    Modified by DeepSeek, 2026-11-15: 默认色表由 ``RdYlBu_r`` 改为 ``coolwarm``。

    Modified by DeepSeek, 2026-11-15: 结果图改为 3D：在 y=0 平面上用
        ``contourf(..., zdir='y', offset=0)`` 贴压力云图，并复用示意图的
        水平段 / 井单元 / 连接面几何。
    """
    mask = tfc.get_y(model) < 5.0
    x = tfc.get_x(model, shape=[jx, jz], mask=mask)
    z = tfc.get_z(model, shape=[jx, jz], mask=mask)
    p = tfc.get_p(model, shape=[jx, jz], mask=mask)
    x0, x1, z0 = well_line

    def kernel(fig):
        """往一张 figure 里画（每次调用都先清空，标签页复用时不叠图）。"""
        fig.clear()
        ax = fig.add_subplot(1, 1, 1, projection='3d')
        # zdir='y' 会把参数重排成 (zs, xs, ys)；这里要得到
        # 平面坐标 (x, z) + 标量 p，所以按 (x, p, z) 传入。
        obj = ax.contourf(x, p / press_scale, z, levels=40,
                          zdir='y', offset=0, cmap=cmap_name, zorder=1)
        cbar = fig.colorbar(obj, ax=ax, shrink=0.7, pad=0.08)
        cbar.set_label(f'p / {press_unit}')

        y_hi = _draw_well_geometry(ax, x0, x1, z0)

        ax.set_xlabel('x / m')
        ax.set_ylabel('y / m')
        ax.set_zlabel('z / m')
        ax.set_xlim(float(x.min()), float(x.max()))
        ax.set_ylim(-1.5, y_hi + 2.5)
        ax.set_zlim(float(z.min()), float(z.max()))
        ax.set_yticks([0, 10.0])
        ax.set_box_aspect((1.0, 0.8, 1.0))
        ax.view_init(elev=22, azim=60)
        ax.invert_xaxis()
        ax.grid(False)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_alpha(0.05)

        fig.text(
            0.02, 0.97,
            '压力云图：y=0 储层平面\n'
            '深蓝线：平面内水平段\n'
            '红色立方体：y=10 井单元\n'
            '红虚线：多个连接 Face',
            ha='left', va='top', fontsize=8, color='#1f4e79',
            bbox=dict(boxstyle='round', facecolor='white',
                      alpha=0.82, edgecolor='#cccccc'))
        fig.suptitle('水平井模型：y=0 平面压力云图')
        fig.tight_layout()

    plot(kernel, caption='水平井模型', clear=True)


def draw_sketch(options):
    """画出 3D 模型示意图：y=0 平面 + 水平段 + y=10 井单元.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``half`` / ``well_d`` /
            ``well_x0`` / ``well_x1`` / ``well_z`` / ``p_res`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    Modified by DeepSeek, 2026-11-15: 示意图改为「y=0 平面 + 平面内井线 +
        独立井单元」，用多条虚线表示井线各单元与井单元之间的多个连接面。

    Modified by DeepSeek, 2026-11-15: 从 2D 示意图改为 3D（mplot3d）：
        画出 y=0 储层平面、平面内水平段、y=10 井单元及多个连接面。
    """
    def on_figure(fig):
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection

        fig.clear()
        ax = fig.add_subplot(1, 1, 1, projection='3d')
        ax.set_title('水平井模型示意（3D）')

        half = float(options['half'])
        x0 = float(options['well_x0'])
        x1 = float(options['well_x1'])
        z0 = float(options['well_z'])
        y_well = 10.0

        # y=0 平面（真实储层单元）
        plane = Poly3DCollection(
            [[(-half, 0, -half), (half, 0, -half),
              (half, 0, half), (-half, 0, half)]],
            facecolor='#dbe7f3', edgecolor='#4575b4',
            linewidths=1.2, alpha=0.75)
        ax.add_collection3d(plane)

        # 平面网格（示意，5 × 5）
        n = 5
        for i in range(n + 1):
            t = -half + 2.0 * half * i / n
            ax.plot([-half, half], [0, 0], [t, t],
                    color='#9bb7d4', lw=0.6)
            ax.plot([t, t], [0, 0], [-half, half],
                    color='#9bb7d4', lw=0.6)

        y_hi = _draw_well_geometry(ax, x0, x1, z0)

        # 坐标轴
        ax.set_xlabel('x / m')
        ax.set_ylabel('y / m')
        ax.set_zlabel('z / m')
        ax.set_xlim(-half, half)
        ax.set_ylim(-1.5, y_hi + 2.5)
        ax.set_zlim(-half, half)
        ax.set_yticks([0, y_well])
        ax.set_box_aspect((1.0, 0.8, 1.0))
        ax.view_init(elev=22, azim=60)
        ax.invert_xaxis()
        ax.grid(False)
        for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
            axis.pane.set_alpha(0.05)

        fig.text(
            0.02, 0.97,
            '浅蓝平面：y=0 储层单元\n'
            '深蓝线：平面内水平段\n'
            '红色立方体：y=10 井单元\n'
            '红虚线：多个连接 Face\n'
            f'四周定压 {options["p_res"] / 1e6:g} MPa；'
            f'井底 {options["p_well"] / 1e6:g} MPa\n'
            f'井径 {options["well_d"]:g} m；'
            f'{options["jx"]} × {options["jz"]} 网格',
            ha='left', va='top', fontsize=8, color='#1f4e79',
            bbox=dict(boxstyle='round', facecolor='white',
                      alpha=0.82, edgecolor='#cccccc'))
        fig.tight_layout()

    return on_figure


def hint(options):
    """提示井线长度、连接单元数，以及每个连接面的等效面积.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``half`` / ``well_d`` /
            ``well_x0`` / ``well_x1``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Modified by DeepSeek, 2026-11-15: 井改为平面线段后，按 thermal 案例的
        等效面积法提示单面面积：``s_well = πd·Δx`` 与 ``s_grid = Δx·Δz``
        先求等效面积，再与半格长度合成。
    """
    try:
        jx = int(options['jx'])
        jz = int(options['jz'])
        half = float(options['half'])
        well_d = float(options['well_d'])
        well_x0 = float(options['well_x0'])
        well_x1 = float(options['well_x1'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or half <= 0 or well_d <= 0 or well_x1 <= well_x0:
        return ''

    dx = 2.0 * half / jx
    dz = 2.0 * half / jz
    n_face = 0
    for i in range(jx):
        xc = -half + dx * (i + 0.5)
        if well_x0 - 1.0e-9 <= xc <= well_x1 + 1.0e-9:
            n_face += 1
    if n_face == 0:
        return f'井线 x=[{well_x0:g}, {well_x1:g}] 没有选中任何单元'

    grid_area = dx * dz
    well_share = math.pi * well_d * dx
    s1 = equivalent_area(well_share, grid_area)
    face_area = get_average_area(s1, 0.5, grid_area, 0.5)
    return (f'井线 L = {well_x1 - well_x0:g} m，连接 {n_face} 个单元；'
            f'单面等效面积 A ≈ {face_area:.4g} m²'
            f'（井段 πd·Δx = {well_share:.4g} m²，'
            f'网格面 Δx·Δz = {grid_area:.4g} m²）')


def main(jx=21, jz=21, half=10.0, well_d=0.2,
         well_x0=-5.0, well_x1=5.0, well_z=0.0,
         p_res=20.0e6, p_well=10.0e6,
         porosity=0.2, perm=1.0e-15, v_well=1.0e10,
         n_step=100, dt_ini=1.0, dt_max=3600.0 * 24.0,
         show_every=20, verbose=False, logger=print,
         press_scale=1e6, press_unit='MPa',
         cmap_name='coolwarm'):
    """建模型、逐步推进，最后画 y=0 平面的压力场.

    **签名就是参数表**：默认 21×21 网格、10 m 半宽、井径 0.2 m；井线默认
    ``x=-5~5, z=0``，储层/边界 20 MPa，井底 10 MPa；井单元在 y=10，
    体积 1e10 m³，隐式推进 100 步（步长自适应，上限 1 天）。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        half: 区域半宽，m。
        well_d: 井筒直径，m。
        well_x0: 井线起点 x，m。
        well_x1: 井线终点 x，m（须大于 ``well_x0``）。
        well_z: 井线所在的 z，m；取离它最近的网格行。
        p_res: 储层与四周定压边界压力，Pa。
        p_well: 井底压力，Pa（须低于 ``p_res``，本案例演示生产井）。
        porosity: 储层孔隙度。
        perm: 渗透率，m²。
        v_well: 井单元体积，m³（取大值使井压近似不变）。
        n_step: 迭代步数。
        dt_ini: 初始时间步长，s。
        dt_max: 最大时间步长，s。
        show_every: 每隔多少步打印一次进度。
        verbose: 是否打印每步进度；从参数界面运行时界面会传 ``logger=None``，
            只有勾选这个开关才会 ``print`` 到控制台。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。
        press_scale: 压力换算系数，默认 MPa。
        press_unit: 压力单位标签。
        cmap_name: 压力场色表。

    Options:
        jx: label=x 网格数; group=网格; range=5~200
        jz: label=z 网格数; group=网格; range=5~200
        half: label=区域半宽; unit=m; group=网格; range=0.5~100
        well_d: label=井径; unit=m; group=井; range=0.01~2
        well_x0: label=井线起点 x; unit=m; group=井; range=-100~100
        well_x1: label=井线终点 x; unit=m; group=井; range=-100~100
        well_z: label=井线 z; unit=m; group=井; range=-100~100
        p_res: label=储层/边界压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        p_well: label=井底压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        v_well: label=井单元体积; unit=m³; group=井; style=log; range=1e3~1e14
        n_step: label=迭代步数; group=时间推进; range=1~1000
        dt_ini: label=初始步长; unit=s; group=时间推进; style=log; range=1e-2~1e6
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e2~1e8
        show_every: label=日志间隔; unit=步; group=时间推进; range=1~100
        verbose: label=打印每步进度; group=时间推进
        press_scale: hide
        press_unit: hide
        cmap_name: hide

    Raises:
        ValueError: 网格 / 区域 / 井径 / 井线 / 压力 / 体积 / 时间步长等参数越界。

    Modified by DeepSeek, 2026-11-15: 井改为 y=10 的独立大体积单元（``v_well``），
        通过单个井面连接到中心单元；绘图只取 y=0 平面。

    Modified by DeepSeek, 2026-11-15: 井改为 x–z 平面内的线段
        ``well_x0~well_x1, z=well_z``，线段穿过的每个单元各用一个 Face
        连接到 y=10 的井单元；绘图叠加井线。

    Modified by DeepSeek, 2026-11-15: 新增 ``verbose`` 开关；界面运行且
        ``logger=None`` 时，勾选后才会把每步进度 ``print`` 到控制台。

    Modified by DeepSeek, 2026-11-15: 压力场默认色表由 ``RdYlBu_r`` 改为
        ``coolwarm``。
    """
    if jx < 3 or jz < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jz={jz}')
    if half <= 0 or well_d <= 0:
        raise ValueError(f'half 和 well_d 必须为正，实际 {half}, {well_d}')
    if not well_x0 < well_x1:
        raise ValueError(f'需要 well_x0 < well_x1，实际 {well_x0}, {well_x1}')
    if not (-half <= well_x0 and well_x1 <= half):
        raise ValueError(f'井线 x 范围必须落在 [-{half}, {half}] 内，'
                         f'实际 [{well_x0}, {well_x1}]')
    if not -half <= well_z <= half:
        raise ValueError(f'井线 z 必须落在 [-{half}, {half}] 内，实际 {well_z}')
    if not 0 < p_well < p_res:
        raise ValueError(f'需要 0 < p_well < p_res（生产井），实际 '
                         f'p_well={p_well}, p_res={p_res}')
    if not 0 < porosity < 1:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if v_well <= 0:
        raise ValueError(f'井单元体积必须为正，实际 {v_well}')
    if n_step < 1:
        raise ValueError(f'n_step 必须 >= 1，实际 {n_step}')
    if dt_ini <= 0 or dt_max <= 0:
        raise ValueError(f'时间步长必须为正，实际 dt_ini={dt_ini}, dt_max={dt_max}')
    if show_every < 1:
        raise ValueError(f'show_every 必须 >= 1，实际 {show_every}')

    model, well_pos, well_line = create_model(
        jx=jx, jz=jz, half=half, well_d=well_d,
        well_x0=well_x0, well_x1=well_x1, well_z=well_z,
        p_res=p_res, p_well=p_well, porosity=porosity, perm=perm,
        v_well=v_well, dt_ini=dt_ini, dt_max=dt_max)

    def log(msg):
        """输出进度：脚本直跑用 logger；界面里由 verbose 决定是否 print。

        Created by DeepSeek, 2026-11-15.
        """
        if logger is not None:
            logger(msg)
        elif verbose:
            print(msg)

    log(f'{jx} × {jz} 网格（半宽 {half:g} m），井径 {well_d:g} m；'
        f'井线 x={well_line[0]:g}~{well_line[1]:g}, '
        f'z={well_line[2]:g}；井单元 {well_pos}，体积 {v_well:g} m³；'
        f'储层/边界 {p_res / press_scale:g} {press_unit}，'
        f'井底 {p_well / press_scale:g} {press_unit}')

    for step in range(n_step):
        tfc.iterate(model)
        if (step + 1) % show_every == 0 or step == n_step - 1:
            log(f'step {step + 1}/{n_step}: '
                f't = {tfc.get_time(model) / 86400:.3f} d')

    log(f'完成：{n_step} 步，t = {tfc.get_time(model) / 86400:.3f} d')

    draw_result(model, jx, jz, well_line,
                press_scale=press_scale, press_unit=press_unit,
                cmap_name=cmap_name)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
