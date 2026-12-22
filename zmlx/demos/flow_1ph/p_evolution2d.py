# ** desc = '【旧写法】二维渗流压力场演化：30×20矩形区域，左上2MPa注入端与右下1MPa采出端之间，50步迭代模拟压力场从初始1.5MPa演化至稳态'
# ** highlight = '#4575b4'
# ** legacy = "手搭 Seepage + model.iterate；推荐 tfc.create + tfc.solve（参考 flow_2ph/gravity.py）"
#
# 【物理问题描述】
# 本模型模拟二维渗流中压力场随时间的演化过程。在30x20的矩形区域中，
# 左上角(0,0)固定压力2MPa（注入端），右下角(29,19)固定压力1MPa（采出端），
# 内部初始压力为1.5MPa。通过50步迭代，模拟压力场从初始状态逐渐演化为
# 稳态分布的过程。本模型与p_evolution1d的区别在于：
# 1. 从一维扩展到二维
# 2. 增加了迭代步数（从10步增加到50步）
# 3. 使用云图而非曲线展示压力分布
# 4. 不在边界设置大体积Cell（所有Cell体积相同），而是把两个角点单元设成大体积
#
# 【建模技术要点】
# 1. 二维30x20网格，两个对角位置设置固定压力边界
# 2. 使用model.iterate进行迭代，并记录返回信息（推荐时间步长等）
# 3. 使用tfc.get_x/get_y/get_p获取网格坐标和压力数据
# 4. 使用云图（contourf）显示压力场的空间分布
# 5. 使用旧版plot/add_axes2/add_items/item API进行可视化

from zmlx import Seepage, add_axes2, add_items, gui, item, plot, tfc


def set_cell(c: Seepage.CellData, x, y, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3（设为极大值可实现定压边界）
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 dv_ratio*v）。
        vis: 流体（水）的粘性，Pa·s。
    """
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


def add_face(model: Seepage, i0, i1, area, dist, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        i0: 第一个单元的索引
        i1: 第二个单元的索引
        area: 流动的横截面积，m2
        dist: 单元之间的距离，m
        perm: 渗透率，单位：m2
    """
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def main(jx=30, jy=20,
         p_high=2.0e6, p_low=1.0e6, p_init=1.5e6,
         perm=1.0e-15, area=1.0,
         v_bound=1.0e6, v_inner=1.0, dv_ratio=0.1, vis=1.0e-3,
         dt=1.0e6, step_max=50, show_every=1, logger=print):
    """
    主函数：创建二维压力演化模型并求解。

    在 ``jx × jy`` 的二维区域中，对角设置高压和低压边界，模拟
    ``step_max`` 步迭代过程中压力场从初始状态到稳态的逐步演化。
    每 ``show_every`` 步绘制压力云图，展示压力传播的过程。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        p_high: 左上角（注入端）固定压力，Pa。
        p_low: 右下角（采出端）固定压力，Pa。
        p_init: 内部单元初始压力，Pa。
        perm: 渗透率，m²。
        area: 流动横截面积，m²。
        v_bound: 两个定压角点单元的体积，m³（取极大值实现定压）。
        v_inner: 内部单元体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        dt: 每步迭代的时间步长，s。
        step_max: 总迭代步数。
        show_every: 每隔多少步画一张压力云图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jy < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jy={jy}')
    for name, value in (('p_high', p_high), ('p_low', p_low), ('p_init', p_init)):
        if value <= 0:
            raise ValueError(f'{name} 必须为正，实际 {value}')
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
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 添加所有Cell，初始压力均为 p_init
    for ix in range(jx):
        for iy in range(jy):
            add_cell(model, x=ix, y=iy, v=v_inner, p=p_init,
                     dv_ratio=dv_ratio, vis=vis)

    # 设置对角位置的固定压力边界（通过将体积极大化实现）
    # 左上角(0,0)固定为高压（注入端）
    set_cell(model.get_cell(0), x=0, y=0, v=v_bound, p=p_high,
             dv_ratio=dv_ratio, vis=vis)
    # 右下角(jx-1, jy-1)固定为低压（采出端）
    set_cell(model.get_cell(-1), x=jx - 1, y=jy - 1, v=v_bound, p=p_low,
             dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for ix in range(jx):
        for iy in range(jy):
            idx = iy + ix * jy  # 一维索引（按列主序存储）
            if ix < jx - 1:
                # 添加x方向的Face
                add_face(model, idx, idx + jy, area=area, dist=1.0, perm=perm)
            if iy < jy - 1:
                # 添加y方向的Face
                add_face(model, idx, idx + 1, area=area, dist=1.0, perm=perm)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，对角定压 {p_high / 1e6:g} / {p_low / 1e6:g} MPa，'
               f'初始 {p_init / 1e6:g} MPa，推进 {step_max} 步。')

    # 迭代并且绘图显示
    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        # 执行一步渗流迭代，并返回迭代信息
        r = model.iterate(dt=dt)
        if logger is not None:
            logger(f'step = {step}/{step_max}, r = {r}')

        if step % show_every != 0 and step != step_max - 1:
            continue

        # 获取网格坐标和压力数据（按二维形状重塑）
        x = tfc.get_x(model, shape=[jx, jy])
        y = tfc.get_y(model, shape=[jx, jy])
        p = tfc.get_p(model, shape=[jx, jy]) / 1e6

        # 绘制压力云图
        plot(add_axes2, add_items,
             item('contourf', x, y, p, cbar={'label': 'Pressure/MPa', 'shrink': 0.7}),
             xlabel="x/m", ylabel="y/m", title=f'Pressure, step = {step}',
             aspect='equal', tight_layout=True,
             caption='压力场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
