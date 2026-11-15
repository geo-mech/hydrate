# ** desc = '油水两相的产油产水过程模拟。模拟的是垂直于水平井的一个剖面。'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '水平井剖面产油产水'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：近井高温区 + 各向异性渗透率下的油水两相产液'
#
# 物理问题描述：
#   本模型模拟垂直于水平井剖面的油-水两相渗流及产油产水过程。
#   模型为二维垂直剖面，水平方向0~20m，垂直方向-5~5m。
#   左侧（x=0, y=0处）设置水平井，通过人工添加的大体积单元
#   模拟井筒，井底压力低于油藏压力，形成生产压差。
#   初始时，模型内部油饱和度、水饱和度可调（默认油0.6、水0.4）。
#   右侧（x=20m）设为定压边界。
#   模型同时考虑：
#     - 温度场非均匀分布（近井加热区高温蒸汽驱）
#     - 各向异性渗透率（水平 perm_h，垂直 perm_v）
#     - 重力作用
#     - 原油粘度随温度的动态变化（从oil_data.txt读取物性数据）
#
# 建模技术要点：
#   1. 使用 create_cube 生成网格后，通过 add_cell 和 add_face 添加井筒单元
#   2. 原油物性（密度、粘度随温压变化）从外部文件 oil_data.txt 读取
#   3. 温度场：近井区高温（默认423K），远井区低温（默认333K）
#   4. 各向异性渗透率：水平方向大于垂直方向（各向异性比可调）
#   5. 上下边界取极大体积热容（denc）以使边界温度保持在初值
#   6. 使用 mask 过滤掉井筒区域（y>5）再显示结果
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jz（网格）、p_res / p_well（油藏与井底压力）、
#   t_hot / t_far（温度场）、perm_h / perm_v（各向异性渗透率）、time_days。

from zmlx import *


def create_oil(t_min=274, t_max=423, p_min=2.0e6, p_max=99.0e6, name=None):
    """
    从数据文件创建原油的物性定义（密度、粘度随温度和压力变化）。

    Args:
        t_min: 最低温度 (K)，默认274K (1度)
        t_max: 最高温度 (K)，默认423K (150度)
        p_min: 最低压力 (Pa)，默认2.0MPa
        p_max: 最高压力 (Pa)，默认99.0MPa
        name: 流体名称

    Returns:
        FluDef: 原油物性定义对象
    """
    return from_file(
        fname=join_paths(os.path.dirname(__file__), 'oil_data.txt'),
        t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max,
        name=name, specific_heat=2000)


def create(jx=40, jz=20, s=None,
           porosity=0.2, pore_modulus=100e6,
           perm_h=2.0e-14, perm_v=2.0e-15,
           p_res=12e6, p_well=2e6,
           t_hot=423.0, t_far=333.0, hot_x=10.0, hot_half_z=3.0,
           well_area=0.1, v_well=1.0e10, v_out=1.0e8,
           boundary_denc=5.0e7, inner_denc=1.0e6,
           dt_max=3600 * 24 * 7.0, gravity_z=-9.81):
    """
    创建油-水两相水平井开采模型。

    Args:
        jx: 水平方向（x）的网格单元数量
        jz: 垂直方向（z）的网格单元数量
        s: 初始饱和度，默认为 (oil=0.6, water=0.4)
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm_h: 水平方向渗透率，m²。
        perm_v: 垂直方向渗透率，m²。
        p_res: 储层原始压力，Pa。
        p_well: 井底压力，Pa。
        t_hot: 近井高温区温度，K。
        t_far: 远井区温度，K。
        hot_x: 高温区的 x 范围（x < hot_x），m。
        hot_half_z: 高温区的 |z| 范围，m。
        well_area: 井筒连接面的面积，m²（调节产能）。
        v_well: 井筒单元体积，m³。
        v_out: 右侧定压边界单元体积，m³。
        boundary_denc: 上下边界的体积热容，J/(m³·K)。
        inner_denc: 内部体积热容，J/(m³·K)。
        dt_max: 最大时间步长，s。
        gravity_z: 重力加速度的 z 分量，m/s²。

    Returns:
        model: 渗流模型对象
    """
    if s is None:
        s = (0.6, 0.4)

    # 生成二维垂直剖面网格：水平0~20m，垂直-5~5m
    mesh = create_cube(
        x=linspace(0, 20, jx + 1),
        y=[-0.5, 0.5],
        z=linspace(-5, 5, jz + 1)
    )

    # 添加井筒单元（位于左侧外部 y=10m 处，大体积作为定压井筒）
    new_cell = mesh.add_cell(pos=[0, 10, 0], vol=v_well)
    # 将井筒单元与左侧中心单元连接（创建流体通道）
    cell = mesh.get_nearest_cell(pos=[0, 0, 0])
    mesh.add_face(cell, new_cell, dist=1.0,
                  area=well_area  # 矫正产能：通过面积调节控制产量
                  )
    x0, x1 = mesh.get_pos_range(0)
    # 右侧（x=20m）设为大体积单元，模拟定压边界
    for cell in mesh.cells:
        x, y, z = cell.pos
        if abs(x - x1) < 0.1:
            cell.vol = v_out  # 右侧恒定压力

    # 定义流体：oil（从数据文件读取物性）和 water（定密度1000 kg/m3）
    fludefs = [
        create_oil(name='oil'),
        FluDef(den=1000, vis=1.0e-3, name='water')
    ]

    def get_p(x, y, z):
        """
        定义初始压力分布：
          - 井筒区域（y>5）：井底流压（低压，形成生产压差）
          - 储层区域（y<=5）：原始地层压力
        均考虑静水压力梯度1e4 Pa/m。
        """
        if y > 5:
            return p_well - z * 1.0e4
        else:
            return p_res - z * 1.0e4

    def get_t(x, y, z):
        """
        定义温度场分布：
          - 近井区（x<hot_x, |z|<hot_half_z）：高温
          - 远井区：低温
        温度影响原油粘度，从而影响产能。
        """
        if abs(z) < hot_half_z and x < hot_x:
            return t_hot
        else:
            return t_far

    z0, z1 = mesh.get_pos_range(2)

    def denc(x, y, z):
        """上下边界取极大值以使边界温度保持在初值，内部区域为正常值。"""
        if abs(z - z0) < 0.01 or abs(z - z1) < 0.01:
            return boundary_denc
        else:
            return inner_denc

    # 创建渗流模型（各向异性渗透率 + 重力）
    model = tfc.create(
        mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=get_p, temperature=get_t,
        s=s,
        denc=denc,
        perm=Tensor3(xx=perm_h, yy=perm_h, zz=perm_v),
        disable_update_den=True,
        fludefs=fludefs,
        gravity=[0, 0, gravity_z],
    )
    # 设置最大时间步长
    tfc.set_dt_max(model, dt_max)
    return model


def show(model, jx, jz):
    """
    在界面上显示模型状态（压力、温度、油饱和度、油粘度）。

    Args:
        model: 渗流模型对象
        jx: 水平方向网格单元数量
        jz: 垂直方向网格单元数量
    """
    from zmlx.fig import contourf, axes2, plt_show, suptitle, tight_layout, auto_layout

    # 使用mask过滤掉井筒区域（y>5），只显示储层区域
    mask = tfc.get_y(model) < 5

    x = tfc.get_x(model, shape=(jx, jz), mask=mask)
    z = tfc.get_z(model, shape=(jx, jz), mask=mask)
    p = tfc.get_p(model, shape=(jx, jz), mask=mask)
    t = tfc.get_t(model, shape=(jx, jz), mask=mask)
    s = tfc.get_v(model, 0, shape=(jx, jz), mask=mask) / tfc.get_v(model, None, shape=(jx, jz), mask=mask)
    vis = tfc.as_numpy(model).fluids(0).vis[mask].reshape([jx, jz])

    # 四列并排显示：压力、温度、油饱和度、油粘度（对数坐标）
    opts = dict(aspect='equal', xlabel='x/m', ylabel='z/m')
    obj = auto_layout(
        axes2(
            contourf(x, z, p, cbar=dict(label='Pressure', shrink=0.7)),
            index=1,
            title='Pressure', **opts
        ),
        axes2(
            contourf(x, z, t, cbar=dict(label='Temperature', shrink=0.7, cmap='coolwarm')),
            index=2,
            title='Temperature', **opts
        ),
        axes2(
            contourf(x, z, s, cbar=dict(label='Saturation', shrink=0.7), cmap='coolwarm'),
            index=3,
            title='oil saturation', **opts
        ),
        axes2(
            contourf(x, z, np.log10(vis), cbar=dict(label='Viscosity', shrink=0.7), cmap='coolwarm'),
            index=4,
            title='oil viscosity', **opts
        ),
        suptitle(f'时间: {tfc.get_time(model, as_str=True)}'),
        tight_layout(),
        aspect_ratio=1,
    )
    plt_show(obj, caption='模型状态')


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 左侧水平井 + 近井高温区 + 右侧定压.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well`` / ``t_hot`` /
            ``t_far`` / ``hot_x`` / ``hot_half_z``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看产液过程）')
        ax.axis('off')

        # 储层剖面：x 0~20 m，z -5~5 m（按比例画成 2:1）
        ax.add_patch(Rectangle((0, -5), 20, 10, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        hx = min(float(options['hot_x']), 20.0)
        hz = min(float(options['hot_half_z']), 5.0)
        ax.add_patch(Rectangle((0, -hz), hx, 2 * hz, facecolor='#f6d5d5',
                               edgecolor='none', alpha=0.9))
        ax.text(hx / 2, 0, f'近井高温\n{float(options["t_hot"]):g} K',
                ha='center', va='center', fontsize=9, color='#a03030')
        ax.text((hx + 20) / 2, 0, f'远井 {float(options["t_far"]):g} K',
                ha='center', va='center', fontsize=9, color='#555555')
        # 井筒
        ax.plot([0], [5.8], marker='s', markersize=9, color='#e05555')
        ax.text(0, 6.2, f'井底 {float(options["p_well"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        # 右侧定压边界
        ax.plot([20, 20], [-5, 5], color='#4575b4', lw=3)
        ax.text(19.8, 5.4, f'定压 {float(options["p_res"]) / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.text(10, -6.5, f'20 m × 10 m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-1, 21)
        ax.set_ylim(-8, 8)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出生产压差与各向异性比.

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well`` / ``perm_h`` / ``perm_v``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_res = float(options['p_res'])
        p_well = float(options['p_well'])
        perm_h = float(options['perm_h'])
        perm_v = float(options['perm_v'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_res <= 0 or p_well <= 0 or perm_h <= 0 or perm_v <= 0:
        return ''
    return (f'生产压差 {abs(p_res - p_well) / 1e6:.2f} MPa；'
            f'各向异性比 K_h/K_v = {perm_h / perm_v:.1f}')


def main(jx=80, jz=40,
         porosity=0.2, pore_modulus=100e6,
         perm_h=2.0e-14, perm_v=2.0e-15,
         p_res=12e6, p_well=2e6,
         t_hot=423.0, t_far=333.0, hot_x=10.0, hot_half_z=3.0,
         s_oil=0.6, s_water=0.4,
         well_area=0.1, v_well=1.0e10, v_out=1.0e8,
         boundary_denc=5.0e7, inner_denc=1.0e6,
         dt_max=3600 * 24 * 7.0, time_days=1000.0,
         gravity_z=-9.81, logger=print):
    """
    主函数：创建水平井开采模型，模拟指定天数的产油产水过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm_h: 水平方向渗透率，m²。
        perm_v: 垂直方向渗透率，m²。
        p_res: 储层原始压力，Pa。
        p_well: 井底压力，Pa。
        t_hot: 近井高温区温度，K。
        t_far: 远井区温度，K。
        hot_x: 高温区的 x 范围，m。
        hot_half_z: 高温区的 |z| 范围，m。
        s_oil: 初始油饱和度。
        s_water: 初始水饱和度。
        well_area: 井筒连接面面积，m²。
        v_well: 井筒单元体积，m³。
        v_out: 右侧定压边界单元体积，m³。
        boundary_denc: 上下边界的体积热容，J/(m³·K)。
        inner_denc: 内部体积热容，J/(m³·K)。
        dt_max: 最大时间步长，s。
        time_days: 模拟时长，天。
        gravity_z: 重力加速度的 z 分量，m/s²。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=水平网格数; group=网格; range=10~300
        jz: label=垂直网格数; group=网格; range=10~200
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        perm_h: label=水平渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        perm_v: label=垂直渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        p_res: label=储层压力; unit=Pa; group=压力与温度; style=log; range=1e5~1e8
        p_well: label=井底压力; unit=Pa; group=压力与温度; style=log; range=1e5~1e8
        t_hot: label=近井温度; unit=K; group=压力与温度; range=280~600
        t_far: label=远井温度; unit=K; group=压力与温度; range=280~600
        hot_x: label=高温区 x 范围; unit=m; group=压力与温度; range=0~20
        hot_half_z: label=高温区半高; unit=m; group=压力与温度; range=0~5
        s_oil: label=初始油饱和度; group=初始条件; range=0~1
        s_water: label=初始水饱和度; group=初始条件; range=0~1
        well_area: label=井筒连接面积; unit=m²; group=井与边界; range=1e-4~100
        v_well: label=井筒单元体积; unit=m³; group=井与边界; style=log; range=1e3~1e14
        v_out: label=出口单元体积; unit=m³; group=井与边界; style=log; range=1e3~1e12
        boundary_denc: label=边界体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e10
        inner_denc: label=内部体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        time_days: label=模拟时长; unit=天; group=时间推进; range=1~10000
        gravity_z: label=重力加速度 (z); unit=m/s²; group=初始条件; range=-100~100

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jz < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jz={jz}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm_h <= 0 or perm_v <= 0:
        raise ValueError('孔隙模量 / 渗透率必须为正')
    if p_res <= 0 or p_well <= 0:
        raise ValueError(f'压力必须为正，实际 {p_res}, {p_well}')
    if p_well >= p_res:
        raise ValueError(f'井底压力必须低于储层压力，实际 {p_well} >= {p_res}')
    if not 0.0 <= s_oil <= 1.0 or not 0.0 <= s_water <= 1.0:
        raise ValueError(f'初始饱和度必须在 [0, 1]，实际 {s_oil}, {s_water}')
    if abs(s_oil + s_water - 1.0) > 1e-6:
        raise ValueError(f'油水饱和度之和必须为 1，实际 {s_oil + s_water}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, s=(s_oil, s_water),
                   porosity=porosity, pore_modulus=pore_modulus,
                   perm_h=perm_h, perm_v=perm_v,
                   p_res=p_res, p_well=p_well,
                   t_hot=t_hot, t_far=t_far, hot_x=hot_x,
                   hot_half_z=hot_half_z,
                   well_area=well_area, v_well=v_well, v_out=v_out,
                   boundary_denc=boundary_denc, inner_denc=inner_denc,
                   dt_max=dt_max, gravity_z=gravity_z)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，储层 {p_res / 1e6:g} MPa，井底 '
               f'{p_well / 1e6:g} MPa，模拟 {time_days:g} 天。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jz),
              time_forward=time_days * 24 * 3600)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
