# ** desc = '【旧写法】二维多孔介质压降漏斗：40×40区域四周边界2MPa、中心井点1MPa，流体向井汇流，3D曲面图展示漏斗状压力场形成与演化'
# ** highlight = '#4575b4'
# ** legacy = "手搭 Seepage + tfc.iterate_flow；推荐 tfc.create + tfc.solve（参考 flow_1ph/cylinder.py）"
#
# 【物理问题描述】
# 本模型模拟二维多孔介质中压力降漏斗的形成和演化过程。在40x40的正方形区域中，
# 四周边界固定压力2MPa，中心一点固定压力1MPa（模拟生产井）。由于中心压力低于
# 四周，流体从四周向中心汇流，形成以中心为最低点的压力降漏斗。
#
# 【建模技术要点】
# 1. 通过设置体积极大（1e6 m^3）的Cell来实现定压边界条件
# 2. 四周所有Cell（ix=0或ix=39或iy=0或iy=39）都设为定压边界
# 3. 中心一个Cell设为定压低压（1MPa），模拟生产井
# 4. 使用3D曲面图（surf）显示压力分布的三维形态，直观展示漏斗形状
# 5. 使用旧版plot/add_axes3/add_items/item API（与新式fig API不同）
# 6. 使用tfc.set_dt和tfc.set_cfl设置迭代控制参数
# 7. 使用tfc.iterate_flow进行渗流迭代

from zmlx import Seepage, add_axes3, add_items, as_numpy, get_distance, gui, item, np, plot, tfc


def set_cell(c: Seepage.CellData, x, y, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3（设为极大值可实现定压边界）
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 dv_ratio*v）。
        vis: 流体（水）的粘性，Pa·s。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    # 设置孔隙属性：参考压力1MPa，参考体积v，压力变化范围1MPa对应体积变化dv_ratio*v
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    # 根据当前压力计算流体体积
    c.get_fluid(0).vol = c.p2v(p)
    c.get_fluid(0).vis = vis


def add_cell(model: Seepage, x, y, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（含义见 :func:`set_cell`）
        vis: 流体粘性，Pa·s（含义见 :func:`set_cell`）
    """
    c = model.add_cell()
    set_cell(c, x, y, v, p, dv_ratio=dv_ratio, vis=vis)


def add_face(model: Seepage, i0, i1, area, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        i0: 第一个单元的索引
        i1: 第二个单元的索引
        area: 流动的横截面积，m2
        perm: 渗透率，单位：m2
    """
    dist = get_distance(model.get_cell(i0).pos, model.get_cell(i1).pos)
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def pressure_items(model: Seepage, jx, jy):
    """
    生成压力分布的三维可视化数据

    使用曲面图显示压力场的空间分布，z轴为压力值（经缩放和偏移处理），
    颜色映射为压力值，可以直观地看到压降漏斗的三维形态。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向

    Returns:
        list: 包含曲面图和等值线图的绘图项列表
    """
    x = np.reshape(as_numpy(model).cells.x, (jx, jy))
    y = np.reshape(as_numpy(model).cells.y, (jx, jy))
    p = np.reshape(as_numpy(model).cells.pre / 1e6, (jx, jy))
    # 曲面图：z轴 = p*20 - 15（将压力映射到适当的z范围，增强漏斗视觉效果）
    return [item('surf', x, y, p * 20 - 15, p, cbar={'label': 'Pressure/MPa', 'shrink': 0.7}),
            item('contourf', x, y, p)
            ]


def main(jx=40, jy=40,
         p_bound=2.0e6, p_well=1.0e6,
         perm=1.0e-15, area=1.0,
         v_bound=1.0e6, v_inner=1.0, dv_ratio=0.1, vis=1.0e-3,
         dt=1.0e9, cfl=0.5, step_max=50, show_every=1, logger=print):
    """
    主函数：创建模型、运行、绘制结果

    模拟 ``jx × jy`` 区域中，四周定压 ``p_bound``、中心定压 ``p_well`` 时
    压力降漏斗的形成过程。每 ``show_every`` 步更新三维曲面图。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        p_bound: 四周边界压力，Pa。
        p_well: 中心井点压力，Pa。
        perm: 渗透率，m²。
        area: 流动横截面积，m²。
        v_bound: 定压单元体积，m³（取极大值实现定压）。
        v_inner: 内部单元体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        dt: 初始时间步长，s（之后自适应）。
        cfl: 体积变化相对容差（CFL）。
        step_max: 总迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jy < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jy={jy}')
    if p_bound <= 0 or p_well <= 0:
        raise ValueError(f'压力必须为正，实际 p_bound={p_bound}, p_well={p_well}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if area <= 0:
        raise ValueError(f'横截面积必须为正，实际 {area}')
    if v_bound <= 0 or v_inner <= 0:
        raise ValueError(f'单元体积必须为正，实际 {v_bound}, {v_inner}')
    if dv_ratio <= 0:
        raise ValueError(f'孔隙刚度系数必须为正，实际 {dv_ratio}')
    if vis <= 0:
        raise ValueError(f'流体粘性必须为正，实际 {vis}')
    if dt <= 0:
        raise ValueError(f'初始步长必须为正，实际 {dt}')
    if cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 添加Cell。其中边界Cell的体积设置为无穷大(v_bound)，从而确保它的压力
    # 在流体流动的过程中，不会发生显著的变化.
    for ix in range(jx):
        for iy in range(jy):
            # 在四个边上，体积设为极大值，保持 p_bound 不变
            if ix == 0 or ix == jx - 1 or iy == 0 or iy == jy - 1:
                add_cell(model, x=ix, y=iy, v=v_bound, p=p_bound,
                         dv_ratio=dv_ratio, vis=vis)
            else:
                add_cell(model, x=ix, y=iy, v=v_inner, p=p_bound,
                         dv_ratio=dv_ratio, vis=vis)

    # 将中心的Cell体积设为极大值，压力设为 p_well（模拟生产井）
    cent = model.get_nearest_cell(pos=[jx / 2, jy / 2, 0])
    set_cell(cent, x=None, y=None, v=v_bound, p=p_well,
             dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for ix in range(jx):
        for iy in range(jy):
            idx = iy + ix * jy  # 一维索引（按列主序存储）
            if ix < jx - 1:
                # 添加x方向的Face
                add_face(model, idx, idx + jy, area=area, perm=perm)
            if iy < jy - 1:
                # 添加y方向的Face
                add_face(model, idx, idx + 1, area=area, perm=perm)

    # 迭代并且绘图显示
    tfc.set_dt(model, dt)  # 设置初始时间步长
    tfc.set_cfl(model, cfl)  # 设置体积变化相对容差
    if logger is not None:
        logger(f'{jx} × {jy} 网格，边界 {p_bound / 1e6:g} MPa，'
               f'井底 {p_well / 1e6:g} MPa，推进 {step_max} 步。')

    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        # 执行一步渗流迭代，自动推荐步长并检查稳定性
        tfc.iterate_flow(model, recommend_dt=True, check_dt=True, modify_dt=True)
        if logger is not None:
            logger(f'step = {step}/{step_max}, dt = {tfc.get_dt(model, True)}')
        if step % show_every != 0 and step != step_max - 1:
            continue
        # 生成绘图项并显示
        items = pressure_items(model, jx, jy)
        plot(add_axes3, add_items, *items,
             xlabel="x/m", ylabel="y/m",
             title=f'Pressure Distribution, step = {step}',
             aspect='equal', tight_layout=True,
             caption='压力场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
