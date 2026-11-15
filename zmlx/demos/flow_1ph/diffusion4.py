# ** desc = '压力对流与盐度扩散同时作用：中心高盐区在分子扩散与对角压差(0.3MPa)驱动的对流传输共同影响下演化'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '盐度对流-扩散：对角压差'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心高盐区在扩散 + 对角压差对流下演化，可调压差 / 扩散系数 / 网格'
"""单相渗流 + 盐度分子扩散：对流与扩散同时作用。

模型
----
二维正方形区域（``jx × jy`` 个单元，单元边长 1 m），中心半径 ``radius`` 内初始
盐度 ``s0``，其余为 0。区域对角两端设置**固定压力边界**（体积 ``v_bound`` 的极大
单元）：(0, 0) 为高压 ``p_init + d_pre/2``，(jx, jy) 为低压 ``p_init - d_pre/2``，
由此产生沿对角线的定向流动。

盐度同时受两种输运机制影响：浓度梯度驱动的分子扩散（系数 ``diff``）和压力梯度
驱动的对流传质。渗流用 ``tfc.iterate_flow``（自动推荐步长、``cfl_flow``），扩散用
``diffusion.iterate``；最大步长由 ``tfc.set_dt_max`` 限制。

默认参数：40 × 40 m、中心盐度 0.1（半径 3 m）、压差 0.3 MPa、扩散系数
1e-9 m²/s、渗透率 1e-15 m²、推进到 ``time_max = 1.7768e9`` s
（约 56.3 年，接近原 300 步的实测终点 1.776826e9 s）。压差越大，对流越占主导
（``Péclet ≈ perm·Δp/(vis·diff)``，默认约 300）。

与 ``diffusion1`` 的区别：``diffusion1`` 只有扩散；本案例额外加了对角压差，
用来对比「扩散 vs 对流」两种输运。

参数界面：在「帮助 → 示例」里选 ``flow_1ph/diffusion4`` → 「打开界面」；等价命令
``gui.show_demo_view('flow_1ph/diffusion4.py')``。
"""

from zmlx import *


def set_cell(c: Seepage.CellData, x, y, v, p, s=0.0,
             dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    配置单元格的位置、孔隙属性和流体组分信息。每个单元格包含水和盐两个组分。

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例（组分1体积占总流体体积的比例），默认为0
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 dv_ratio*v。
        vis: 流体（水）的粘性，Pa·s。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    f = c.get_fluid(0)
    f.component_number = 2  # 此流体有两个组分：水和盐
    f.vis = vis
    fv = c.p2v(p)  # 根据当前压力计算流体体积
    f.get_component(0).vol = fv * (1 - s)
    f.get_component(1).vol = fv * s  # 盐的体积


def add_cell(model: Seepage, x, y, v, p, s=0.0, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例，默认为0
        dv_ratio: 孔隙刚度系数（含义见 :func:`set_cell`）
        vis: 流体粘性，Pa·s（含义见 :func:`set_cell`）
    """
    c = model.add_cell()
    set_cell(c, x, y, v, p, s, dv_ratio=dv_ratio, vis=vis)
    return c


def add_face(model: Seepage, i0, i1, area, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    根据单元间距离计算流动传导系数。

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
    return face


def show(model: Seepage, jx, jy, time=None, s_range=None):
    """
    显示模型的压力场和盐度场

    绘制两个子图：（1）压力分布云图（MPa）；（2）盐度分布云图。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s（用于总标题）
        s_range: 盐度色标的固定范围 (vmin, vmax)（可选）。固定之后，动画过程中
            颜色与数值的对应不随当前极值漂移；给 None 则按当前数据自动取值。
    """
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    p = np.reshape(cells.pre / 1e6, (jx, jy))
    s = np.reshape(as_numpy(model).fluids(0, 1).vol / as_numpy(model).fluids(0).vol, (jx, jy))

    opts = {}
    if s_range is not None:
        vmin, vmax = float(s_range[0]), float(s_range[1])
        opts['vmin'] = vmin
        opts['vmax'] = vmax
        opts['levels'] = np.linspace(vmin, vmax, 30)

    fig.show(
        fig.auto_layout(
            fig.axes2(
                fig.contourf(x, y, p, cbar={'label': 'Pressure/MPa', 'shrink': 0.7}),
                xlabel="x/m", ylabel="y/m", aspect='equal', title='流体压力'
            ),
            fig.axes2(
                fig.contourf(x, y, s, cbar={'label': 'Salt Ratio', 'shrink': 0.7},
                             cmap='coolwarm', **opts),
                xlabel="x/m", ylabel="y/m", aspect='equal', title='盐度'
            ),
        ),
        fig.suptitle(f'时间：{time2str(time)}'),
        fig.tight_layout(),
        caption='压力和盐度分布',
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心盐斑 + 对角压差与流向.

    只画模型长什么样（区域尺寸、盐斑初始浓度、两个定压角点的压力），**不做计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0`` /
            ``p_init`` / ``d_pre``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力 / 盐度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        p_init = float(options['p_init'])
        d_pre = float(options['d_pre'])
        p_high = p_init + d_pre * 0.5
        p_low = p_init - d_pre * 0.5

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        # 对角流向：高压角 (0,0) → 低压角 (jx,jy)
        ax.annotate('', xy=(lx * 0.86, ly * 0.86),
                    xytext=(lx * 0.14, ly * 0.14),
                    arrowprops={'arrowstyle': '-|>', 'color': '#555555',
                                'lw': 1.4, 'ls': '--'})
        # Δp 标注放在左上角空白处（对角线中点会压到中心盐斑）
        ax.text(lx * 0.22, ly * 0.86,
                f'Δp = {d_pre / 1e6:g} MPa', ha='center', va='center',
                fontsize=9, color='#555555')

        # 中心盐斑
        if r0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=3))
            ax.text(lx / 2, ly / 2, f's = {s0:g}', ha='center', va='center',
                    fontsize=8, color='white', fontweight='bold', zorder=4)

        # 两个定压角点
        ax.text(lx * 0.02, ly * 0.02,
                f'(0, 0) 高压\n{p_high / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=8, color='#a03030')
        ax.text(lx * 0.98, ly * 0.98,
                f'(jx, jy) 低压\n{p_low / 1e6:g} MPa',
                ha='right', va='top', fontsize=8, color='#2b5d8a')

        ax.text(lx / 2, -ly * 0.06,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        if r0 > 0:
            ax.text(lx / 2, -ly * 0.15,
                    f'中心盐度 s = {s0:g}，半径 r = {r0:g} m',
                    ha='center', va='top', fontsize=9, color='#a03030')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.24, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出盐斑占比、Péclet 数、对流 / 扩散特征时间与 Fourier 数.

    只做量级提示，**不参与计算**：

    - Péclet 数 ``Pe = perm·Δp / (vis·diff)``：远大于 1 表示对流占主导；
    - 对流穿越时间 ``t_flow = L / v``，其中对角线长度 ``L = hypot(jx, jy)``、
      达西速度 ``v = perm·Δp / (vis·L)``；
    - 特征扩散时间 ``t_diff = r² / diff``；
    - 网格 Fourier 数 ``diff·dt / dx²``（单元边长 1 m）。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``vis`` / ``diff`` /
            ``d_pre`` / ``radius`` / ``s0`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        diff = float(options['diff'])
        d_pre = float(options['d_pre'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or perm <= 0 or vis <= 0 or diff <= 0 or dt <= 0:
        return ''
    if d_pre < 0 or r0 < 0 or not 0.0 <= s0 <= 1.0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = f'区域 {lx:g} × {ly:g} m；盐斑占面积 ≈ {area_ratio * 100:.1f}%'
    pe = perm * d_pre / (vis * diff)
    text += f'；Péclet ≈ {pe:.3g}（{"对流主导" if pe > 1 else "扩散主导"}）'
    if pe > 1:
        length = np.hypot(lx, ly)
        t_flow = length ** 2 * vis / (perm * d_pre)
        text += f'；对流穿越时间 ≈ {t_flow:.2e} s'
    if r0 > 0:
        text += f'；特征扩散时间 r²/d ≈ {r0 ** 2 / diff:.2e} s'
    text += f'；dt = {dt:g} s 时 Fourier ≈ {diff * dt:.1e}'
    return text


def main(jx=40, jy=40,
         perm=1.0e-15, diff=1.0e-9, dv_ratio=0.1, vis=1.0e-3,
         p_init=1.5e6, s0=0.1, radius=3.0, d_pre=0.3e6,
         v_bound=1.0e6,
         time_max=1.7768e9, dt=1.0, cfl_flow=0.2, cfl_diff=0.2,
         dt_max=1.0e9, show_every=10, logger=print):
    """
    主函数：创建对流-扩散耦合模型并求解。

    在 ``jx × jy`` 的二维区域中，同时存在压力梯度驱动的对流传质和浓度梯度
    驱动的分子扩散，模拟盐度在两种输运机制共同作用下的时空演变。

    **签名就是参数表**：参数名与默认值在这里定义，``logger`` 由参数界面自动跳过
    （可调用对象不进表单）。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        perm: 渗透率，m²。
        diff: 盐在水中的分子扩散系数，m²/s。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        p_init: 初始 / 平均压力，Pa。
        s0: 中心高盐区的初始盐度（组分 1 体积分数）。
        radius: 中心高盐区半径，m（0 = 没有高盐区）。
        d_pre: 对角压差，Pa（(0,0) 比 (jx,jy) 高这么多）。
        v_bound: 两个定压角点的单元体积，m³（取大值近似定压）。
        time_max: 总模拟时间，s。循环推进到该时刻为止；最后一步的步长会被截断，
            保证恰好停在 ``time_max``。
        dt: 初始时间步长，s（之后由 ``tfc`` / 扩散的推荐步长自适应）。
        cfl_flow: 渗流推荐步长用的 CFL 数（越小越保守）。
        cfl_diff: 扩散推荐步长用的 CFL 数（越小越保守）。
        dt_max: 步长上限，s。
        show_every: 每隔多少步画一张压力 / 盐度云图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=2~200
        jy: label=y 方向网格数; group=网格; range=2~200
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        diff: label=扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-6
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        p_init: label=平均压力; unit=Pa; group=初始条件; style=line; range=1e5~1e7
        s0: label=中心盐度; group=初始条件; range=0~1
        radius: label=高盐区半径; unit=m; group=初始条件; range=0~50
        d_pre: label=对角压差; unit=Pa; group=初始条件; style=line; range=0~2e6
        v_bound: label=定压单元体积; unit=m³; group=数值设置; range=1e3~1e9
        time_max: label=总模拟时间; unit=s; group=求解控制; style=log; range=1e6~1e12
        dt: label=初始步长; unit=s; group=求解控制; style=log; range=1e-3~1e6
        cfl_flow: label=渗流 CFL 数; group=求解控制; range=0.01~2
        cfl_diff: label=扩散 CFL 数; group=求解控制; range=0.01~2
        dt_max: label=步长上限; unit=s; group=求解控制; style=log; range=1~1e12
        show_every: label=绘图间隔; unit=步; group=求解控制; range=1~1000

    Raises:
        ValueError: 任一参数越界（网格数、扩散系数、盐度、压差、总模拟时间、步长等）。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    for name, value in (('渗透率', perm), ('扩散系数', diff),
                        ('孔隙刚度系数', dv_ratio), ('流体粘性', vis),
                        ('平均压力', p_init), ('初始步长', dt),
                        ('步长上限', dt_max), ('定压单元体积', v_bound),
                        ('总模拟时间', time_max)):
        if value <= 0:
            raise ValueError(f'{name}必须为正，实际 {value}')
    if not 0.0 <= s0 <= 1.0:
        raise ValueError(f'中心盐度必须在 [0, 1] 之间，实际 {s0}')
    if radius < 0:
        raise ValueError(f'高盐区半径不能为负，实际 {radius}')
    if d_pre < 0:
        raise ValueError(f'对角压差不能为负，实际 {d_pre}')
    if d_pre >= 2 * p_init:
        raise ValueError(
            f'对角压差必须小于 2 倍平均压力（否则低压角点会变成非正压力），'
            f'实际 d_pre={d_pre}, p_init={p_init}')
    if cfl_flow <= 0 or cfl_diff <= 0:
        raise ValueError(f'CFL 数必须为正，实际 cfl_flow={cfl_flow}, cfl_diff={cfl_diff}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    # 用户可能从界面传进来浮点的整型（如 40.0），统一成 int
    jx, jy = int(jx), int(jy)
    show_every = int(show_every)

    model = Seepage()

    # 创建网格（z方向厚度1m；x/y 方向的单元边长恒为 1m）
    mesh = create_cube(
        x=linspace(0, jx, jx + 1),
        y=linspace(0, jy, jy + 1),
        z=[-0.5, 0.5])

    # 注册Face属性键，用于存储扩散过程的传导系数
    fa_g = model.reg_face_key('g')

    # 添加Cell：中心半径 radius 范围内盐度 s0，其余为0
    center = [jx / 2, jy / 2, 0]
    for c1 in mesh.cells:
        if get_distance(c1.pos, center) < radius:
            s = s0
        else:
            s = 0.0
        add_cell(model, x=c1.pos[0], y=c1.pos[1], v=c1.vol, p=p_init, s=s,
                 dv_ratio=dv_ratio, vis=vis)

    # 设置对角压力差，产生定向流动
    p_high = p_init + d_pre * 0.5
    p_low = p_init - d_pre * 0.5
    # 在 (0,0) 设置固定高压边界（体积极大，维持压力不变）
    c = model.get_nearest_cell(pos=[0, 0, 0])
    set_cell(c, x=None, y=None, v=v_bound, p=p_high, s=0.0,
             dv_ratio=dv_ratio, vis=vis)
    # 在 (jx,jy) 设置固定低压边界（体积极大，维持压力不变）
    c = model.get_nearest_cell(pos=[jx, jy, 0])
    set_cell(c, x=None, y=None, v=v_bound, p=p_low, s=0.0,
             dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for f1 in mesh.faces:
        f2 = add_face(
            model, f1.cell_i0, f1.cell_i1, area=f1.area,
            perm=perm
        )
        # 设置扩散传导系数：g = area * diff / dist
        f2.set_attr(fa_g, f1.area * diff / f1.dist)

    # 添加扩散计算设置：组分1（盐）在组分0（水）中扩散
    diffusion.add_setting(model, flu0=[0, 1], flu1=[0], fa_g=fa_g, cfl=cfl_diff)

    # 固定盐度色标范围：盐度只会在 [0, s0] 之间（扩散 / 对流只会摊薄，不会变多）
    s_range = (0.0, float(s0)) if s0 > 0 else None

    # 最大时间步长限制
    tfc.set_dt_max(model, dt_max)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（区域 {jx:g} × {jy:g} m），'
               f'中心盐度 {s0:g}（半径 {radius:g} m），'
               f'对角压差 {d_pre / 1e6:g} MPa，扩散系数 {diff:g} m2/s，'
               f'推进到 t = {time_max:g} s。')

    time = 0.0
    step = 0
    while time < time_max:
        # 进度按**时间比例**显示（time_max 可能很大，不能直接塞进进度条的最大值）
        gui.progress(label='计算进度', val_range=[0, 100],
                     value=int(100.0 * time / time_max))
        if logger is not None:
            logger(f'step = {step}, time = {time2str(time)}, '
                   f'dt = {time2str(dt)}')
        # 最后一步截断到 time_max，保证恰好停在那里
        dt = min(dt, time_max - time)
        time += dt

        # 渗流迭代（使用 tfc 引擎，自动推荐步长）
        tfc.iterate_flow(model, dt=dt, recommend_dt=True, cfl=cfl_flow)
        # 扩散迭代
        diffusion.iterate(model, dt=dt, recommend_dt=True)
        # 获取推荐步长
        dt = tfc.get_dt_next(model)
        if step % show_every == 0:
            show(model, jx, jy, time=time, s_range=s_range)
        step += 1
        # 防御：推荐步长必须为正，否则会一直卡在同一时刻
        if not dt > 0:
            if logger is not None:
                logger('推荐步长非正，提前结束')
            break
    show(model, jx, jy, time=time, s_range=s_range)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
