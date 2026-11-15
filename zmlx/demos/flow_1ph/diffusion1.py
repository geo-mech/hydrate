# ** desc = '单相渗流+盐度分子扩散：中心高盐区在浓度梯度下 Fick 扩散，渗流与扩散交替迭代求解'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '盐度扩散：中心高盐区'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心高盐区的盐度向四周扩散，可调网格 / 扩散系数 / 初始盐度与步长'
#
# 【物理问题描述】
# 本模型在单相流体渗流的基础上，添加了盐度（溶质）组分的扩散过程。在二维正方形
# 区域中，初始时刻在中心（半径 radius 范围内）存在一个盐度为 s0 的高盐区，其余
# 区域盐度为 0。随着时间推移，盐度通过分子扩散作用逐渐向四周传播。
#
# 【建模技术要点】
# 1. 基于Seepage底层API手动构建模型，每个Cell包含一个流体（水）和两个组分（水和盐）
# 2. 组分0代表纯水，组分1代表盐，盐度定义为组分1体积与总体积之比
# 3. 使用Face上的自定义属性（'g'）存储扩散传导系数，计算公式：g = area * d / dist
# 4. 调用diffusion.add_setting和diffusion.iterate进行扩散过程的计算
# 5. 扩散计算与达西流动计算交替进行（先渗流后扩散），时间步取两者最小值
# 6. Cell体积不变（不设大体积边界），因此所有单元压力会缓慢均衡
#
# 【可调参数】
# 全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
# 自动生成）。常用的是：jx / jy（网格，同时是区域边长）、diff（扩散系数）、
# s0（中心盐度）、radius（高盐区半径）、step_max（总步数）。

from zmlx import *


def set_cell(c: Seepage.CellData, x, y, v, p, s=0.0, dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    该函数配置单个单元格的位置、孔隙属性、流体及组分信息。
    每个单元格包含一种流体（水），该流体包含两个组分：
    组分0（纯水）和组分1（盐），盐度由组分1的体积分数定义。

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例（组分1体积占总流体体积的比例），默认为0
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 dv_ratio*v，
            即孔隙刚度 k = dv_ratio*v/1e6（m3/Pa）。越小越"硬"，
            压力重新平衡得越慢。
        vis: 流体（水）的粘性，Pa·s。影响达西流动的快慢。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    # 设置孔隙属性：参考压力1MPa，参考体积v，体积模量由dp/dv定义
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1  # 每个单元格包含一种流体
    f = c.get_fluid(0)
    f.component_number = 2  # 此流体有两个组分：水（组分0）和盐（组分1）
    f.vis = vis  # 流体粘性
    fv = c.p2v(p)  # 根据当前压力计算流体所占的孔隙体积
    f.get_component(0).vol = fv * (1 - s)  # 纯水的体积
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

    根据两个单元之间的距离和渗透率计算流动传导系数。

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
    显示模型的盐度分布

    根据网格形状将一维数据重塑为二维数组，绘制盐度（组分1体积分数）的云图。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s（用于标题显示）
        s_range: 色标的固定范围 (vmin, vmax)（可选）。固定之后，动画过程中颜色与
            数值的对应不随当前极值漂移；给 None 则按当前数据自动取值。
    """
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    # 计算盐度：组分1体积 / 总流体体积
    s = np.reshape(as_numpy(model).fluids(0, 1).vol / as_numpy(model).fluids(0).vol, (jx, jy))

    opts = {}
    if s_range is not None:
        # ⚠️ 只给 vmin/vmax 不够：contourf 的**层级**仍按当前数据极值取，色标会跟着
        #    数据漂移（实测最后一帧停在 0.090 而不是 0.100）。显式给 levels 才固定。
        vmin, vmax = float(s_range[0]), float(s_range[1])
        opts['vmin'] = vmin
        opts['vmax'] = vmax
        opts['levels'] = np.linspace(vmin, vmax, 11)

    fig.show(
        fig.axes2(
            fig.contourf(x, y, s, cbar={'label': 'Salt Ratio', 'shrink': 0.7},
                         cmap='coolwarm', **opts),
            title=f'盐度. 时间={time2str(time)}',
            xlabel="x/m", ylabel="y/m", aspect='equal'
        ),
        fig.tight_layout(),
        caption='盐度分布'
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心高盐区 + 扩散方向.

    只画模型长什么样（区域尺寸、网格数量、高盐区位置与初始盐度），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看盐度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        if r0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=2))
            ax.text(lx / 2, ly / 2, f'初始盐度\ns = {s0:g}',
                    ha='center', va='center', fontsize=9, color='white',
                    zorder=3)
            # 扩散方向：从中心指向四个方向的箭头
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.annotate(
                    '', xy=(lx / 2 + dx * (r0 + lx * 0.2),
                            ly / 2 + dy * (r0 + ly * 0.2)),
                    xytext=(lx / 2 + dx * r0, ly / 2 + dy * r0),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.4})

        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.18, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出区域尺度、高盐区占比、特征扩散时间与网格 Fourier 数.

    只做量级提示，**不参与计算**。特征扩散时间按 ``t ≈ r²/d`` 估算（圆斑扩散到
    自身尺度所需的时间）；网格 Fourier 数 ``d·dt/dx²`` 用来判断当前步长是否足够
    分辨扩散 —— 远小于 1 时扩散在单步内几乎不发生。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``diff`` / ``radius`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        diff = float(options['diff'])
        r0 = float(options['radius'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or diff <= 0 or dt <= 0 or r0 < 0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'高盐区占面积 {area_ratio * 100:.1f}%')
    if r0 > 0:
        t_char = r0 ** 2 / diff
        text += f'；特征扩散时间 r²/d ≈ {t_char:.2e} s（{t_char / 86400:.2f} 天）'
    text += f'；dt = {dt:g} s 时网格 Fourier 数 d·dt/dx² ≈ {diff * dt:.1e}'
    return text


def main(jx=40, jy=40,
         perm=1.0e-15, diff=1.0e-9, dv_ratio=0.1, vis=1.0e-3,
         p_init=1.5e6, s0=0.1, radius=3.0,
         step_max=100, dt=1.0, cfl_flow=0.1, cfl_diff=0.2,
         dt_max=1.0e9, show_every=10, logger=print):
    """
    主函数：创建带溶质扩散的单相渗流模型并求解。

    构建二维正方形模型（默认 40×40，单元边长 1 m），中心半径 ``radius`` 的区域内
    初始盐度为 ``s0``，模拟渗流和盐度扩散的耦合过程，每 ``show_every`` 步显示一次
    盐度分布。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        perm: 渗透率，m²。
        diff: 盐在水中的分子扩散系数，m²/s（沉积物中典型值 1e-9）。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        p_init: 初始压力，Pa。
        s0: 中心高盐区的初始盐度（组分1体积分数）。
        radius: 中心高盐区半径，m（0 = 没有高盐区）。
        step_max: 总迭代步数。
        dt: 初始时间步长，s（之后由渗流 / 扩散的推荐步长自适应）。
        cfl_flow: 渗流推荐步长用的 CFL 数（越小越保守）。
        cfl_diff: 扩散推荐步长用的 CFL 数（越小越保守）。
        dt_max: 步长上限，s。
        show_every: 每隔多少步画一张盐度云图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=2~200
        jy: label=y 方向网格数; group=网格; range=2~200
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        diff: label=扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-6
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        p_init: label=初始压力; unit=Pa; group=初始条件; style=line; range=1e5~1e7
        s0: label=中心盐度; group=初始条件; range=0~1
        radius: label=高盐区半径; unit=m; group=初始条件; range=0~50
        step_max: label=总步数; group=求解控制; range=1~10000
        dt: label=初始步长; unit=s; group=求解控制; style=log; range=1e-3~1e6
        cfl_flow: label=渗流 CFL 数; group=求解控制; range=0.01~2
        cfl_diff: label=扩散 CFL 数; group=求解控制; range=0.01~2
        dt_max: label=步长上限; unit=s; group=求解控制; style=log; range=1~1e12
        show_every: label=绘图间隔; unit=步; group=求解控制; range=1~1000

    Raises:
        ValueError: 任一参数越界（网格数、渗透率、扩散系数、盐度、步长等）。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if diff <= 0:
        raise ValueError(f'扩散系数必须为正，实际 {diff}')
    if dv_ratio <= 0:
        raise ValueError(f'孔隙刚度系数必须为正，实际 {dv_ratio}')
    if vis <= 0:
        raise ValueError(f'流体粘性必须为正，实际 {vis}')
    if p_init <= 0:
        raise ValueError(f'初始压力必须为正，实际 {p_init}')
    if not 0.0 <= s0 <= 1.0:
        raise ValueError(f'中心盐度必须在 [0, 1] 之间，实际 {s0}')
    if radius < 0:
        raise ValueError(f'高盐区半径不能为负，实际 {radius}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if dt <= 0:
        raise ValueError(f'初始步长必须为正，实际 {dt}')
    if cfl_flow <= 0 or cfl_diff <= 0:
        raise ValueError(f'CFL 数必须为正，实际 cfl_flow={cfl_flow}, cfl_diff={cfl_diff}')
    if dt_max <= 0:
        raise ValueError(f'步长上限必须为正，实际 {dt_max}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    # 用户可能从界面传进来浮点的整型（如 40.0），统一成 int
    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 创建SeepageMesh网格（z方向厚度1m；x/y 方向的单元边长恒为 1m）
    mesh = create_cube(
        x=linspace(0, jx, jx + 1),
        y=linspace(0, jy, jy + 1),
        z=[-0.5, 0.5])

    # 注册Face属性键，用于存储扩散过程中的传导系数
    fa_g = model.reg_face_key('g')

    # 添加Cell：中心半径 radius 范围内盐度 s0，其余区域盐度为0
    center = [jx / 2, jy / 2, 0]
    for c1 in mesh.cells:
        if get_distance(c1.pos, center) < radius:
            s = s0
        else:
            s = 0.0
        add_cell(model, x=c1.pos[0], y=c1.pos[1], v=c1.vol, p=p_init, s=s,
                 dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for f1 in mesh.faces:
        f2 = add_face(
            model, f1.cell_i0, f1.cell_i1, area=f1.area,
            perm=perm
        )
        # 设置扩散传导系数：g = area * d / dist（类比达西传导系数）
        f2.set_attr(fa_g, f1.area * diff / f1.dist)

    # 添加扩散计算设置：组分1（盐）在组分0（水）中扩散
    diffusion.add_setting(model, flu0=[0, 1], flu1=[0], fa_g=fa_g, cfl=cfl_diff)

    # 固定色标范围：盐度只会在 [0, s0] 之间（扩散只会摊薄，不会变多）
    s_range = (0.0, float(s0)) if s0 > 0 else None

    if logger is not None:
        logger(f'{jx} × {jy} 网格（区域 {jx:g} × {jy:g} m），'
               f'扩散系数 {diff:g} m²/s，中心盐度 {s0:g}（半径 {radius:g} m），'
               f'推进 {step_max} 步。')

    time = 0.0
    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        if logger is not None:
            logger(f'step = {step}/{step_max}, dt = {time2str(dt)}')
        time += dt

        # 渗流迭代（达西流动）
        model.iterate(dt=dt)
        dt1 = model.get_recommended_dt(previous_dt=dt, cfl=cfl_flow)

        # 扩散迭代（溶质扩散）
        diffusion.iterate(model, dt=dt, recommend_dt=True)
        dt2 = tfc.get_dt_next(model)

        # 取渗流和扩散推荐步长中的较小值作为下一步长（并受 dt_max 限制）
        dt = min(dt1, dt2, dt_max)
        if step % show_every == 0:
            show(model, jx, jy, time=time, s_range=s_range)
    show(model, jx, jy, time=time, s_range=s_range)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
