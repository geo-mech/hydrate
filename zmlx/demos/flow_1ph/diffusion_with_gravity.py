# ** desc = '单相流+重力：高密度盐水在重力作用下下沉，同时盐度向四周扩散（无外部压差）'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '重力驱动的盐水下沉'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：盐组分密度高于水，高盐区在重力下下沉并向四周扩散'
#
# 【物理问题描述】
# 本模型与diffusion4（压力差+扩散）相比，不再设置外部压力差，而是增加了重力效应。
# 在30x20的二维矩形区域中，中心附近有一个初始高盐区（盐度0.5），盐的密度设为
# 2000 kg/m^3（高于水的密度1000 kg/m^3）。在重力作用下，高密度盐水会向下运移，
# 同时盐度通过分子扩散向四周传播。
#
# 【建模技术要点】
# 1. 增加了重力效应（g = [0, -10, 0]），考虑密度差驱动下的自然对流
# 2. 设置盐组分密度为2000 kg/m^3，高于水，使高盐区在重力作用下下沉
# 3. 不设外部压力差，流速完全由密度差和重力驱动
# 4. 使用add_face时显式传入dist参数（区别于之前的自动计算）
# 5. 绘制压力场和盐度场的演变
#
# 【可调参数】
# 全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
# 自动生成）。常用的是：jx / jy（网格，同时是区域边长）、diff（扩散系数）、
# s0（中心盐度）、radius（高盐区半径）、salt_den（盐组分密度）、gravity（重力）、
# step_max（总步数）。

from zmlx import *
from zmlx.tfc import diffusion


def set_cell(c: Seepage.CellData, x, y, v, p, s=0.0, dv_ratio=0.1,
             vis=1.0e-3, salt_den=2000.0):
    """
    设置一个Cell的属性

    配置单元格的位置、孔隙属性和流体组分信息。每个单元格包含水（组分0）
    和盐（组分1）两个组分，其中盐组分的密度可调（默认2000 kg/m^3）。

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例（组分1体积占总流体体积的比例），默认为0
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 dv_ratio*v。
        vis: 流体（水）的粘性，Pa·s。
        salt_den: 盐组分的密度，kg/m³（高于水的1000，产生重力驱动力）。
    """
    c.pos = [x, y, 0]
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    f = c.get_fluid(0)
    f.component_number = 2  # 此流体有两个组分：水和盐
    f.vis = vis
    fv = c.p2v(p)  # 根据当前压力计算流体体积
    f.get_component(0).vol = fv * (1 - s)
    f.get_component(1).den = salt_den  # 盐组分密度（重力驱动力来源）
    f.get_component(1).vol = fv * s  # 盐的体积


def add_cell(model: Seepage, x, y, v, p, s=0.0, dv_ratio=0.1,
             vis=1.0e-3, salt_den=2000.0):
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
        salt_den: 盐组分密度，kg/m³（含义见 :func:`set_cell`）
    """
    c = model.add_cell()
    set_cell(c, x, y, v, p, s, dv_ratio=dv_ratio, vis=vis, salt_den=salt_den)
    return c


def add_face(model: Seepage, i0, i1, area, dist, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    与之前版本不同，此版本显式传入dist参数而非在函数内自动计算。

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
    return face


def show(model: Seepage, jx, jy, time=None):
    """
    显示模型的压力场和盐度场

    分别绘制压力云图（MPa）和盐度云图，观察重力驱动下盐度分布的变化。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s
    """
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    p = np.reshape(cells.pre / 1e6, (jx, jy))
    s = np.reshape(as_numpy(model).fluids(0, 1).vol / as_numpy(model).fluids(0).vol, (jx, jy))

    items = [
        fig.axes2(
            fig.contourf(x, y, p, cbar={'label': 'Pressure/MPa', 'shrink': 0.7}),
            xlabel="x/m", ylabel="y/m", aspect='equal', title='流体压力'
        ),
        fig.axes2(
            fig.contourf(x, y, s, cbar={'label': 'Salt Ratio', 'shrink': 0.7}, cmap='coolwarm'),
            xlabel="x/m", ylabel="y/m", aspect='equal', title='盐度'
        ),
        fig.tight_layout(),
    ]
    if time is not None:
        items.append(fig.suptitle(f'时间：{time2str(time)}'))

    fig.show(
        fig.auto_layout(
            *items
        ),
        caption='压力与盐度'
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 中心高盐区 + 重力方向.

    只画模型长什么样（区域尺寸、高盐区位置与初始盐度、重力方向），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0`` / ``gravity``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力与盐度演化）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])
        g = float(options['gravity'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        if r0 > 0 and s0 > 0:
            ax.add_patch(Circle((lx / 2, ly / 2), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=2))
            ax.text(lx / 2, ly / 2, f'高盐区\ns = {s0:g}',
                    ha='center', va='center', fontsize=9, color='white',
                    zorder=3)

        # 重力方向：向下（负值）或向上（正值）
        if g != 0:
            arrow_end = ly * (0.12 if g < 0 else 0.88)
            ax.annotate('', xy=(lx * 0.86, arrow_end),
                        xytext=(lx * 0.86, ly * (0.88 if g < 0 else 0.12)),
                        arrowprops={'arrowstyle': '->', 'color': '#555555',
                                    'lw': 2.0})
            ax.text(lx * 0.9, ly * 0.5, f'g = {g:g}\n' + r'$\mathrm{m/s^2}$',
                    ha='left', va='center', fontsize=9, color='#555555')

        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.18, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出高盐区占比、浮力速度与特征扩散时间.

    只做量级提示，**不参与计算**：浮力驱动的达西速度按
    ``u ≈ K·Δρ·g/μ`` 估算（Δρ 取 ``s0·(salt_den-1000)``），扩散特征时间按
    ``t ≈ r²/d`` 估算。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``perm`` / ``diff`` /
            ``s0`` / ``radius`` / ``salt_den`` / ``gravity``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        perm = float(options['perm'])
        diff = float(options['diff'])
        s0 = float(options['s0'])
        r0 = float(options['radius'])
        salt_den = float(options['salt_den'])
        g = float(options['gravity'])
        vis = float(options['vis'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or perm <= 0 or diff <= 0 or s0 < 0 or r0 < 0 or vis <= 0:
        return ''

    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'高盐区占面积 {area_ratio * 100:.1f}%')
    if r0 > 0 and diff > 0:
        t_diff = r0 ** 2 / diff
        text += f'；扩散特征时间 r²/d ≈ {t_diff:.2e} s（{t_diff / 86400:.2f} 天）'
    delta_den = abs(s0 * (salt_den - 1000.0))
    if delta_den > 0 and abs(g) > 0:
        u = perm * delta_den * abs(g) / vis
        text += f'；浮力达西速度 ≈ {u:.2e} m/s'
        if r0 > 0 and u > 0:
            text += f'（穿过高盐区约 {r0 / u / 86400:.2f} 天）'
    return text


def main(jx=30, jy=20,
         perm=1.0e-15, diff=1.0e-9, salt_den=2000.0,
         dv_ratio=0.1, vis=1.0e-3,
         p_init=1.5e6, s0=0.5, radius=3.0,
         gravity=-10.0,
         step_max=300, dt=1.0, cfl_flow=0.2, cfl_diff=0.2,
         dt_max=1.0e9, show_every=10, logger=print):
    """
    主函数：创建重力驱动的盐度扩散模型并求解。

    在 ``jx × jy`` 的二维区域中，高密度盐水在重力作用下下沉，
    同时盐度向周围扩散，模拟盐水入侵等自然现象。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        perm: 渗透率，m²。
        diff: 盐在水中的分子扩散系数，m²/s。
        salt_den: 盐组分密度，kg/m³（水的密度为 1000）。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        p_init: 初始压力，Pa。
        s0: 中心高盐区的初始盐度（组分1体积分数）。
        radius: 中心高盐区半径，m（0 = 没有高盐区）。
        gravity: 重力加速度（y 方向分量），m/s²（负值向下）。
        step_max: 总迭代步数。
        dt: 初始时间步长，s（之后由渗流 / 扩散的推荐步长自适应）。
        cfl_flow: 渗流推荐步长用的 CFL 数。
        cfl_diff: 扩散推荐步长用的 CFL 数。
        dt_max: 步长上限，s。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=2~200
        jy: label=y 方向网格数; group=网格; range=2~200
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        diff: label=扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-6
        salt_den: label=盐组分密度; unit=kg/m³; group=物性; range=1000~5000
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        p_init: label=初始压力; unit=Pa; group=初始条件; style=log; range=1e5~1e7
        s0: label=中心盐度; group=初始条件; range=0~1
        radius: label=高盐区半径; unit=m; group=初始条件; range=0~50
        gravity: label=重力加速度 (y); unit=m/s²; group=初始条件; range=-100~100
        step_max: label=总步数; group=求解控制; range=1~10000
        dt: label=初始步长; unit=s; group=求解控制; style=log; range=1e-3~1e6
        cfl_flow: label=渗流 CFL 数; group=求解控制; range=0.01~2
        cfl_diff: label=扩散 CFL 数; group=求解控制; range=0.01~2
        dt_max: label=步长上限; unit=s; group=求解控制; style=log; range=1~1e12
        show_every: label=绘图间隔; unit=步; group=求解控制; range=1~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if diff <= 0:
        raise ValueError(f'扩散系数必须为正，实际 {diff}')
    if salt_den <= 0:
        raise ValueError(f'盐组分密度必须为正，实际 {salt_den}')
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
        raise ValueError(f'CFL 数必须为正，实际 {cfl_flow}, {cfl_diff}')
    if dt_max <= 0:
        raise ValueError(f'步长上限必须为正，实际 {dt_max}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    # 用户可能从界面传进来浮点的整型（如 30.0），统一成 int
    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 创建网格（z方向厚度1m）
    mesh = create_cube(x=linspace(0, jx, jx + 1), y=linspace(0, jy, jy + 1), z=[-0.5, 0.5])

    # 注册Face属性键，用于存储扩散过程的传导系数
    fa_g = model.reg_face_key('g')  # 盐度的传导系数

    # 添加Cell：中心附近半径 radius 范围内盐度 s0，其余为0
    center = [jx / 2, jy / 2, 0]
    for c1 in mesh.cells:
        s = s0 if get_distance(c1.pos, center) < radius else 0.0
        add_cell(model, x=c1.pos[0], y=c1.pos[1], v=c1.vol, p=p_init, s=s,
                 dv_ratio=dv_ratio, vis=vis, salt_den=salt_den)

    # 添加重力（y方向），驱动高密度盐水向下运移
    model.gravity = [0, gravity, 0]

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for f1 in mesh.faces:
        f2 = add_face(
            model, f1.cell_i0, f1.cell_i1, area=f1.area, dist=f1.dist,
            perm=perm
        )
        # 设置扩散传导系数：g = area * d / dist
        f2.set_attr(fa_g, f1.area * diff / f1.dist)

    # 添加扩散计算设置：组分1（盐）在组分0（水）中扩散
    diffusion.add_setting(model, flu0=[0, 1], flu1=[0], fa_g=fa_g, cfl=cfl_diff)

    # 固定色标范围：盐度只会在 [0, s0] 之间（扩散只会摊薄，不会变多）
    s_range = (0.0, float(s0)) if s0 > 0 else None

    if logger is not None:
        logger(f'{jx} × {jy} 网格（区域 {jx:g} × {jy:g} m），'
               f'盐密度 {salt_den:g} kg/m³，扩散系数 {diff:g} m²/s，'
               f'中心盐度 {s0:g}（半径 {radius:g} m），重力 {gravity:g} m/s²，'
               f'推进 {step_max} 步。')

    time = 0.0
    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        if logger is not None:
            logger(f'step = {step}/{step_max}, dt = {time2str(dt)}')
        time += dt

        # 渗流迭代
        model.iterate(dt=dt)
        dt1 = model.get_recommended_dt(previous_dt=dt, cfl=cfl_flow)

        # 扩散迭代
        diffusion.iterate(model, dt=dt, recommend_dt=True)
        dt2 = tfc.get_dt_next(model)

        # 取渗流和扩散推荐步长的较小值（并受 dt_max 限制）
        dt = min(dt1, dt2, dt_max)
        if step % show_every == 0:
            show(model, jx, jy, time=time)
    show(model, jx, jy, time=time)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
