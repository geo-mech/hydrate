# ** desc = '两种溶质(A/B)扩散+重力联合作用：扩散系数1e-9与2e-9的溶质分置对角位置，同时考虑重力引起的垂向密度分层'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '双溶质扩散：A/B + 重力'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：溶质 A / B 各自扩散并受重力分层影响，可调位置、扩散系数与重力'
"""两种溶质（A / B）扩散 + 重力联合作用。

模型
----
二维正方形区域（``jx × jy`` 个单元，单元边长 1 m），每个单元一种流体、三个组分
（水 / 溶质 A / 溶质 B）。溶质 A 位于 (``fx_a``, ``fy_a``) 比例处、溶质 B 位于
(``fx_b``, ``fy_b``) 处，各自半径 ``radius`` 内初始浓度分别为 ``s_a`` / ``s_b``。

两种溶质用**不同的扩散系数**（``d_a`` / ``d_b``，默认 1e-9 / 2e-9 m²/s）各建一条
扩散设置；扩散系数写在 Face 的 ``area`` / ``length`` 属性上，由扩散模块按
``d * area / length`` 计算传导系数。另设 ``gravity``（默认 10 m/s²，沿 -y）参与
达西流动，用于观察密度差异引起的垂向分层。

默认参数：40 × 40 m、A 在 (0.3, 0.3)、B 在 (0.7, 0.7)、半径 3 m、初始浓度各 0.1、
重力 10 m/s²、推进 100 步。

与 ``diffusion2`` 的区别：``diffusion2`` 是**同一种溶质**的两个斑块；本案例是**两种
不同溶质**（不同扩散系数），并额外开启了重力。

参数界面：在「帮助 → 示例」里选 ``flow_1ph/diffusion3`` → 「打开界面」；等价命令
``gui.show_demo_view('flow_1ph/diffusion3.py')``。
"""

from zmlx import *


def set_cell(c: Seepage.CellData, x, y, v, p, s=None,
             dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    每个单元格包含一种流体，该流体有三个组分：水（组分0）、溶质A（组分1）和溶质B（组分2）。
    溶质浓度由各自的体积分数定义。

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 两种溶质的浓度列表[s0, s1]，默认为None（等价于[0.0, 0.0]）
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 dv_ratio*v。
        vis: 流体（水）的粘性，Pa·s。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    f = c.get_fluid(0)
    f.component_number = 3  # 此流体有3个组分：水、溶质A、溶质B
    f.vis = vis
    fv = c.p2v(p)  # 根据当前压力计算流体体积
    if s is None:
        s = [0.0, 0.0]
    f.get_component(0).vol = fv * (1 - s[0] - s[1])  # 水的体积
    f.get_component(1).vol = fv * s[0]  # 溶质A的体积
    f.get_component(2).vol = fv * s[1]  # 溶质B的体积


def add_cell(model: Seepage, x, y, v, p, s=None, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 两种溶质的浓度列表，默认为None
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
    显示两种溶质的浓度分布

    分别绘制溶质A（组分1）和溶质B（组分2）的浓度云图，便于对比两种
    扩散速率不同的溶质在相同时间内的扩散范围差异。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s（用于标题显示）
        s_range: 两种溶质共用的色标范围 (vmin, vmax)（可选）。固定之后两张图的
            颜色可以直接对比，且动画过程中不随当前极值漂移；给 None 则各自自动取值。
    """
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    # 计算溶质A浓度（组分1）与溶质B浓度（组分2）
    s1 = np.reshape(as_numpy(model).fluids(0, 1).vol / as_numpy(model).fluids(0).vol, (jx, jy))
    s2 = np.reshape(as_numpy(model).fluids(0, 2).vol / as_numpy(model).fluids(0).vol, (jx, jy))

    opts = {}
    if s_range is not None:
        # ⚠️ 只给 vmin/vmax 不够：contourf 的层级仍按当前数据极值取，显式给 levels 才固定。
        vmin, vmax = float(s_range[0]), float(s_range[1])
        opts['vmin'] = vmin
        opts['vmax'] = vmax
        opts['levels'] = np.linspace(vmin, vmax, 11)

    fig.show(
        fig.auto_layout(
            fig.axes2(
                fig.contourf(
                    x, y, s1, cbar={'label': '浓度', 'shrink': 0.7},
                    cmap='coolwarm', **opts
                ),
                title='溶质 A', xlabel="x/m", ylabel="y/m", aspect='equal'
            ),
            fig.axes2(
                fig.contourf(
                    x, y, s2, cbar={'label': '浓度', 'shrink': 0.7},
                    cmap='coolwarm', **opts
                ),
                title='溶质 B', xlabel="x/m", ylabel="y/m", aspect='equal'
            ),
            fig.tight_layout(),
            fig.suptitle(f'时间：{time2str(time)}'),
        ),
        caption='溶质浓度分布'
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 两个不同溶质的斑块 + 重力方向.

    只画模型长什么样（区域尺寸、A/B 的位置与初始浓度），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s_a`` / ``s_b`` /
            ``d_a`` / ``d_b`` / ``gravity`` 与四个比例 ``fx_a`` / ``fy_a`` /
            ``fx_b`` / ``fy_b``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看浓度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s_a = float(options['s_a'])
        s_b = float(options['s_b'])
        d_a = float(options['d_a'])
        d_b = float(options['d_b'])
        gravity = float(options['gravity'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        centers = (
            (float(options['fx_a']) * lx, float(options['fy_a']) * ly,
             'A', '#e05555', s_a),
            (float(options['fx_b']) * lx, float(options['fy_b']) * ly,
             'B', '#4575b4', s_b),
        )
        for cx, cy, label, color, conc in centers:
            if r0 <= 0:
                continue
            ax.add_patch(Circle((cx, cy), r0, facecolor=color,
                                edgecolor='#333333', lw=0.8, alpha=0.85,
                                zorder=2))
            # 斑块半径小（默认 3 m = 区域的 7.5%），圆内只标 A / B
            ax.text(cx, cy, label, ha='center', va='center',
                    fontsize=10, color='white', fontweight='bold', zorder=3)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.annotate(
                    '', xy=(cx + dx * (r0 + lx * 0.05),
                            cy + dy * (r0 + ly * 0.05)),
                    xytext=(cx + dx * r0, cy + dy * r0),
                    arrowprops={'arrowstyle': '->', 'color': color,
                                'lw': 1.0, 'alpha': 0.7})

        # 两个斑块中心之间画一条虚线，标出中心距
        if r0 > 0:
            (x_a, y_a, _, _, _), (x_b, y_b, _, _, _) = centers
            ax.plot([x_a, x_b], [y_a, y_b], ls='--', lw=0.8, color='gray',
                    zorder=0)
            dist = np.hypot(x_b - x_a, y_b - y_a)
            ax.text((x_a + x_b) / 2, (y_a + y_b) / 2 + ly * 0.06,
                    f'中心距 = {dist:.1f} m', ha='center', va='bottom',
                    fontsize=8, color='gray')

        # 重力方向（-y）
        if gravity > 0:
            gx = lx * 0.95
            ax.annotate('', xy=(gx, ly * 0.18), xytext=(gx, ly * 0.50),
                        arrowprops={'arrowstyle': '->', 'color': '#333333',
                                    'lw': 1.6})
            ax.text(gx + lx * 0.02, ly * 0.34,
                    f'g = {gravity:g}\n' + r'$\mathrm{m/s^2}$',
                    ha='left', va='center', fontsize=8)

        ax.text(lx / 2, -ly * 0.06,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        if r0 > 0:
            ax.text(lx / 2, -ly * 0.15,
                    f'A：s = {s_a:g}，d = {d_a:g} ' + r'$\mathrm{m^2/s}$'
                    + f'；B：s = {s_b:g}，d = {d_b:g} '
                    + r'$\mathrm{m^2/s}$' + f'；半径 r = {r0:g} m',
                    ha='center', va='top', fontsize=8, color='#333333')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.26, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出斑块占比、中心距、特征扩散时间与网格 Fourier 数.

    只做量级提示，**不参与计算**。特征时间按 ``r²/d`` 估算；网格 Fourier 数
    ``d·dt/dx²``（单元边长 1 m）用来判断当前步长是否足够分辨扩散。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``d_a`` / ``d_b`` /
            ``radius`` / ``dt`` / ``gravity`` 与四个比例）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        d_a = float(options['d_a'])
        d_b = float(options['d_b'])
        r0 = float(options['radius'])
        dt = float(options['dt'])
        fx_a = float(options['fx_a'])
        fy_a = float(options['fy_a'])
        fx_b = float(options['fx_b'])
        fy_b = float(options['fy_b'])
        gravity = float(options['gravity'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or d_a <= 0 or d_b <= 0 or dt <= 0 or r0 < 0:
        return ''
    if gravity < 0:
        return ''
    if not (0.0 <= fx_a <= 1.0 and 0.0 <= fy_a <= 1.0
            and 0.0 <= fx_b <= 1.0 and 0.0 <= fy_b <= 1.0):
        return ''

    centers_dist = np.hypot((fx_b - fx_a) * lx, (fy_b - fy_a) * ly)
    area_ratio = np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'A / B 各占面积 ≈ {area_ratio * 100:.1f}%'
            f'（中心距 {centers_dist:.1f} m）')
    if r0 > 0:
        t_a = r0 ** 2 / d_a
        t_b = r0 ** 2 / d_b
        text += f'；特征时间 A / B ≈ {t_a:.2e} / {t_b:.2e} s'
    if 0 < centers_dist < 2 * r0:
        text += '；⚠️ 两斑块重叠（重叠区按 if/elif 只保留先判定的溶质 A）'
    text += f'；Fourier A / B ≈ {d_a * dt:.1e} / {d_b * dt:.1e}'
    if gravity > 0:
        text += f'；重力 {gravity:g} m/s²（-y）'
    return text


def main(jx=40, jy=40,
         perm=1.0e-15, dv_ratio=0.1, vis=1.0e-3,
         d_a=1.0e-9, d_b=2.0e-9,
         p_init=1.5e6, s_a=0.1, s_b=0.1,
         fx_a=0.3, fy_a=0.3, fx_b=0.7, fy_b=0.7, radius=3.0,
         gravity=10.0,
         step_max=100, dt=1.0, cfl_flow=0.2, cfl_diff=0.2,
         dt_max=1.0e9, show_every=10, logger=print):
    """
    主函数：创建双溶质扩散模型并求解。

    在 ``jx × jy`` 的二维区域中，两种不同扩散速率的溶质分别位于不同位置，
    模拟它们各自扩散的过程，展示扩散系数差异对传输距离的影响；同时开启重力，
    观察密度差异引起的垂向分层。每 ``show_every`` 步显示一次浓度分布。

    **签名就是参数表**：参数名与默认值在这里定义，``logger`` 由参数界面自动跳过
    （可调用对象不进表单）。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        perm: 渗透率，m²。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        d_a: 溶质 A 的扩散系数，m²/s。
        d_b: 溶质 B 的扩散系数，m²/s（默认是 A 的两倍）。
        p_init: 初始压力，Pa。
        s_a: 溶质 A 斑块的初始浓度（组分 1 体积分数）。
        s_b: 溶质 B 斑块的初始浓度（组分 2 体积分数）。
        fx_a: 溶质 A 斑块中心的 x 位置（占区域边长的比例，0~1）。
        fy_a: 溶质 A 斑块中心的 y 位置（占区域边长的比例，0~1）。
        fx_b: 溶质 B 斑块中心的 x 位置（占区域边长的比例，0~1）。
        fy_b: 溶质 B 斑块中心的 y 位置（占区域边长的比例，0~1）。
        radius: 高浓度斑块半径，m（0 = 没有斑块）。
        gravity: 重力加速度，m/s²（沿 -y；0 = 关闭重力）。
        step_max: 总迭代步数。
        dt: 初始时间步长，s（之后由渗流 / 扩散的推荐步长自适应）。
        cfl_flow: 渗流推荐步长用的 CFL 数（越小越保守）。
        cfl_diff: 扩散推荐步长用的 CFL 数（越小越保守）。
        dt_max: 步长上限，s。
        show_every: 每隔多少步画一张浓度云图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=2~200
        jy: label=y 方向网格数; group=网格; range=2~200
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        d_a: label=溶质A扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-6
        d_b: label=溶质B扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-6
        p_init: label=初始压力; unit=Pa; group=初始条件; style=line; range=1e5~1e7
        s_a: label=溶质A初始浓度; group=初始条件; range=0~1
        s_b: label=溶质B初始浓度; group=初始条件; range=0~1
        fx_a: label=A 斑块 x 比例; group=初始条件; range=0~1
        fy_a: label=A 斑块 y 比例; group=初始条件; range=0~1
        fx_b: label=B 斑块 x 比例; group=初始条件; range=0~1
        fy_b: label=B 斑块 y 比例; group=初始条件; range=0~1
        radius: label=斑块半径; unit=m; group=初始条件; range=0~50
        gravity: label=重力加速度; unit=m/s²; group=重力; range=0~30
        step_max: label=总步数; group=求解控制; range=1~10000
        dt: label=初始步长; unit=s; group=求解控制; style=log; range=1e-3~1e6
        cfl_flow: label=渗流 CFL 数; group=求解控制; range=0.01~2
        cfl_diff: label=扩散 CFL 数; group=求解控制; range=0.01~2
        dt_max: label=步长上限; unit=s; group=求解控制; style=log; range=1~1e12
        show_every: label=绘图间隔; unit=步; group=求解控制; range=1~1000

    Raises:
        ValueError: 任一参数越界（网格数、扩散系数、浓度、斑块位置、重力、步长等）。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    for name, value in (('渗透率', perm), ('孔隙刚度系数', dv_ratio),
                        ('流体粘性', vis), ('溶质A扩散系数', d_a),
                        ('溶质B扩散系数', d_b), ('初始压力', p_init),
                        ('初始步长', dt), ('步长上限', dt_max)):
        if value <= 0:
            raise ValueError(f'{name}必须为正，实际 {value}')
    if not 0.0 <= s_a <= 1.0:
        raise ValueError(f'溶质A初始浓度必须在 [0, 1] 之间，实际 {s_a}')
    if not 0.0 <= s_b <= 1.0:
        raise ValueError(f'溶质B初始浓度必须在 [0, 1] 之间，实际 {s_b}')
    if s_a + s_b > 1.0:
        raise ValueError(f'两种溶质的初始浓度之和不能超过 1，实际 {s_a} + {s_b}')
    for name, value in (('fx_a', fx_a), ('fy_a', fy_a),
                        ('fx_b', fx_b), ('fy_b', fy_b)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f'{name} 必须在 [0, 1] 之间，实际 {value}')
    if radius < 0:
        raise ValueError(f'斑块半径不能为负，实际 {radius}')
    if gravity < 0:
        raise ValueError(f'重力加速度不能为负，实际 {gravity}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if cfl_flow <= 0 or cfl_diff <= 0:
        raise ValueError(f'CFL 数必须为正，实际 cfl_flow={cfl_flow}, cfl_diff={cfl_diff}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    # 用户可能从界面传进来浮点的整型（如 40.0），统一成 int
    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 创建网格（z方向厚度1m；x/y 方向的单元边长恒为 1m）
    mesh = create_cube(
        x=linspace(0, jx, jx + 1),
        y=linspace(0, jy, jy + 1),
        z=[-0.5, 0.5])

    # 注册Face属性键，分别存储面积和距离信息供扩散模块使用
    fa_s = model.reg_face_key('area')   # 流动横截面积
    fa_l = model.reg_face_key('length')  # 单元间距离

    # 添加Cell：溶质A在(fx_a,fy_a)附近，溶质B在(fx_b,fy_b)附近
    center_a = [fx_a * jx, fy_a * jy, 0]
    center_b = [fx_b * jx, fy_b * jy, 0]
    for c1 in mesh.cells:
        if get_distance(c1.pos, center_a) < radius:
            s0, s1 = s_a, 0.0  # 仅溶质A
        elif get_distance(c1.pos, center_b) < radius:
            s0, s1 = 0.0, s_b  # 仅溶质B
        else:
            s0, s1 = 0.0, 0.0
        add_cell(model, x=c1.pos[0], y=c1.pos[1], v=c1.vol, p=p_init,
                 s=[s0, s1], dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for f1 in mesh.faces:
        f2 = add_face(
            model, f1.cell_i0, f1.cell_i1, area=f1.area,
            perm=perm
        )
        f2.set_attr(fa_s, f1.area)  # 存储Face的横截面积
        f2.set_attr(fa_l, f1.dist)  # 存储Face对应的单元间距离

    # 分别为两种溶质添加扩散设置（使用不同的扩散系数）
    diffusion.add_setting(model, flu0=[0, 1], flu1=[0], d=d_a,
                          cfl=cfl_diff, fa_s=fa_s, fa_l=fa_l)  # 溶质A
    diffusion.add_setting(model, flu0=[0, 2], flu1=[0], d=d_b,
                          cfl=cfl_diff, fa_s=fa_s, fa_l=fa_l)  # 溶质B
    # 重力（-y 方向），考虑密度差异引起的分层；gravity=0 即关闭
    model.gravity = [0, -gravity, 0]

    # 两种溶质共用色标范围，两张图的颜色可以直接对比
    s_max = max(float(s_a), float(s_b))
    s_range = (0.0, s_max) if s_max > 0 else None

    if logger is not None:
        logger(f'{jx} × {jy} 网格（区域 {jx:g} × {jy:g} m），'
               f'A/B 扩散系数 {d_a:g} / {d_b:g} m2/s，'
               f'初始浓度 {s_a:g} / {s_b:g}，重力 {gravity:g} m/s2，'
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

        # 扩散迭代（两种溶质同时扩散）
        diffusion.iterate(model, dt=dt, recommend_dt=True)
        dt2 = tfc.get_dt_next(model)

        # 取建议步长最小值（并受 dt_max 限制）
        dt = min(dt1, dt2, dt_max)
        if step % show_every == 0:
            show(model, jx, jy, time=time, s_range=s_range)
    show(model, jx, jy, time=time, s_range=s_range)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
