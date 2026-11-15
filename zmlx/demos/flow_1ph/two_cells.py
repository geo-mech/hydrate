# ** desc = '单相渗流最简案例：两个弹性控制体经一个流通面相连，用完全显式格式推进，对比 zmlx 隐式求解；演示显式格式的稳定性（dt < k·vis/cond 单调收敛，接近则等幅振荡，超过则发散）；储层地质力学，教学，第二讲'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '两控制体渗流：显式 vs 隐式'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：两控制体单相渗流，对比显式格式与隐式求解的稳定性'
"""单相渗流最简案例：两个弹性控制体（两个单元）的**完全显式**时间推进。

用于演示显式格式的稳定性 —— 什么时候正确，什么时候振荡乃至发散。

模型
----
两个体积相同、孔隙刚度相同的控制体，经一个流通界面相连：

- 单元压力随内部流体体积**线性**变化，斜率即孔隙刚度 ``k = dv/dp``；
- 界面流量按达西定律：``q = cond * dp / vis``，其中 ``cond = area*perm/dist``；
- 初始时刻两单元压力不同，此后靠显式步进把压力拉平。

每个时间步：

1. 用**步首**压差算流量；
2. 乘以 ``dt`` 得到这一步搬运的体积；
3. 修改两个单元的流体体积；
4. 由体积经孔隙刚度反算新压力，进入下一步。

稳定性（本案例的知识点）
------------------------
两单元刚度相同时，压差（等价地，体积差）严格满足
``dv^{n+1} = (1 - 2*omega) * dv^n``，其中 ``omega = k*cond*dt/vis``。
于是行为完全由这一个无量纲数决定：

=====================  ====================  ==========================
``omega`` 范围         行为                  临界步长关系
=====================  ====================  ==========================
``< 0.5``              单调收敛              ``dt < k*vis/cond``
``0.5 <= omega < 1``   振荡但衰减            ``dt < 2*k*vis/cond``
``omega == 1``         等幅振荡，不收敛      （临界点）
``> 1``                振荡放大，直至发散    无上限
=====================  ====================  ==========================

临界步长就是 ``k*vis/cond``。默认参数（``k = dv_ratio*v/1e6 = 1e-7`` m³/Pa、
``vis = 1e-3`` Pa·s、``cond = area*perm/dist = 1e-15`` m³）下它是 ``1e5`` s：
``dt = 1e4`` s（ω = 0.1）平缓收敛到 1.5 MPa，``5e4`` s（ω = 0.5）**一步**就到
1.5 MPa（衰减因子恰好为 0，是无振荡的特例），``1e5`` s 等幅振荡，再大则体积变负。

⚠️ 隐式格式没有这个限制：``explicit=False`` 时改调 ``model.iterate(dt)``（zmlx
自带的解方程方案），**任何** ``dt`` 都稳定 —— 这就是本案例要对比的两种做法。

课堂演示建议
------------
改一个参数、看一次曲线，四个 ``dt`` 就够了（其余保持默认）：

============================  ==================  ===================================
``dt`` / s                    现象                课堂提示
============================  ==================  ===================================
``1e4``（ω = 0.1，默认）       平滑逼近 1.5 MPa    「这档是对的」
``5e4``（ω = 0.5）            一步停在 1.5 MPa    「无振荡的特例：衰减因子恰好为 0」
``1e5``（ω = 1）              等幅振荡，永不收敛  「临界点：误差既不放大也不衰减」
``1.2e5``（ω = 1.2）          第 10 步体积变负    「超过临界步长，格式不可用」
============================  ==================  ===================================

最后把 ``explicit`` 改成 ``False``、``dt`` 改成 ``1e6`` 再算一遍：同样的大步长，
隐式解照样收敛 —— 稳定性的代价是每步要解一个方程（这里只有两个未知数，还看不出来；
网格一多就是「每步解一个大型线性方程组」）。

用法
----
GUI 模式（默认）—— 在「帮助 → 示例」里选 ``flow_1ph/two_cells``，或直接跑::

    python zmlx/demos/flow_1ph/two_cells.py

无头模式（只算并打印每步数据，图存到文件）::

    python zmlx/demos/flow_1ph/two_cells.py --no-gui

脚本（``main`` 的签名就是参数表）::

    from zmlx.demos.flow_1ph.two_cells import main
    main(dt=1e4)                      # ω=0.1：平缓收敛到 1.5 MPa（默认）
    main(dt=5e4)                      # ω=0.5：一步就停在 1.5 MPa
    main(dt=1e5)                      # ω=1：等幅振荡，永不收敛
    main(dt=1.2e5, n_step=10)         # ω=1.2：第 10 步体积变负，抛 ValueError
    main(dt=1e6, explicit=False)      # 隐式：任何步长都稳定

**参数界面**（不用改源码）：在「帮助 → 示例」的右侧栏面板里选中
``flow_1ph/two_cells``，点「打开界面」；等价命令是 ``gui.show_demo_view('flow_1ph/two_cells.py')``
（所有示例共用这一条命令）。界面只负责改参数 / 看示意图 / 看脚本，
示意图与提示来自本模块的 :func:`draw_sketch` / :func:`hint`；点「开始计算」后调的就是
同一个 :func:`main`，图由 :func:`draw_curves` 用 :func:`zmlx.ui.plot` 画到**中间**的
标签页（复用同名页）。

启动时会打印一次 ``omega`` 与临界步长，方便课堂上边改参数边对照。

模块由 5 个核心函数 + 2 个界面可选钩子组成，没有模块级常量：

- :func:`add_cell` / :func:`add_face`：建模的两块砖；
- :func:`iterate`：推进一步（本案例的知识点：显式格式什么时候发散）；
- :func:`draw_curves`：**所有绘图逻辑**；
- :func:`main`：把上面四样串起来的完整入口；
- :func:`draw_sketch` / :func:`hint`：参数界面的示意图 / 提示（可选，不参与计算）。

单位一律 SI：压力 Pa、体积 m³、时间 s、粘性 Pa·s、渗透率 m²。
"""

from zmlx import Seepage, add_curve2, add_legend, gui, plot


def add_cell(model: Seepage, v, p, vis=1.0e-3, dv_ratio=0.1):
    """在模型中添加一个单流体控制单元。

    Args:
        model: 目标渗流模型。
        v: 单元体积，m³。
        p: 单元初始压力，Pa。
        vis: 流体粘性，Pa·s。
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 ``dv_ratio*v``，
            即孔隙刚度 ``k = dv_ratio*v/1e6``（m³/Pa）。越大越"软"，临界步长越大。
    """
    c = model.add_cell()
    # 参考压力 1 MPa，该点体积为 v，压差 1 MPa 对应体积变化 dv_ratio*v
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    c.get_fluid(0).vol = c.p2v(p)  # 按初始压力设置流体体积
    c.get_fluid(0).vis = vis


def add_face(model: Seepage, i0, i1, area, dist, perm):
    """在两个控制单元之间添加流通面，并显式设置传导系数。

    Args:
        model: 目标渗流模型。
        i0: 第一个单元的索引。
        i1: 第二个单元的索引。
        area: 流动横截面积，m²。
        dist: 两单元之间的距离，m。
        perm: 渗透率，m²。
    """
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def iterate(model: Seepage, dt):
    """做一次完全显式的渗流时间步。

    用**步首**的压力差算出这一步的输运体积，直接修改两个单元的流体体积。
    新压力不需要手动设置：``Cell.pre`` 由核内按体积与孔隙刚度实时算出。

    Args:
        model: 只含两个单元和一个连接面的渗流模型。
        dt: 时间步长，s。

    Returns:
        float: 这一步从单元 0 流向单元 1 的流体体积，m³（正值为 0 → 1）。

    Raises:
        ValueError: 一步搬走的体积超过单元储量，即格式已发散。
    """
    c0: Seepage.Cell = model.get_cell(0)
    c1: Seepage.Cell = model.get_cell(1)
    f0 = c0.get_fluid(0)
    f1 = c1.get_fluid(0)

    face: Seepage.Face = model.get_face(0)
    vis = (f0.vis + f1.vis) / 2
    dv = face.cond * (c0.pre - c1.pre) * dt / vis  # 达西流量 × dt

    # 显式格式不限制单步搬运量；与其让核内断言失败，不如给出带物理含义的提示
    if f0.vol - dv <= 0 or f1.vol + dv <= 0:
        # 临界步长 = 孔隙刚度 × 粘性 / 传导系数，取值全部来自模型本身
        dt_max = c0.k * vis / face.cond
        raise ValueError(
            f'dt={dt:g} s 已超出显式格式的稳定范围（dt < {dt_max:g} s 才收敛），'
            f'单元内流体体积将变为负值，格式已发散')

    f0.vol -= dv
    f1.vol += dv
    return dv


def draw_curves(t, p0, p1, dt=1.0e4,
                time_scale=3.6e6, time_unit='h',
                press_scale=1e6, press_unit='MPa',
                color0='#e05555', color1='#4575b4'):
    """画出两单元的压力演化（**所有绘图逻辑都在这里**）.

    落到哪里：

    - **有界面** → 交给 :func:`zmlx.ui.plot`：复用（或新建）同名标签页来画 ——
      参数界面**不接收曲线**，点完「开始计算」后它就不再参与绘图；
    - **无界面** → :func:`zmlx.ui.plot` 把图存成文件（``--no-gui`` 那条路）。

    Args:
        t: 时间序列，s。
        p0: 单元 0 的压力序列，Pa。
        p1: 单元 1 的压力序列，Pa。
        dt: 时间步长，s（只用于子图标题）。
        time_scale: 横轴换算系数，默认换算为小时。
        time_unit: 横轴单位标签。
        press_scale: 纵轴换算系数，默认换算为 MPa。
        press_unit: 纵轴单位标签。
        color0: 单元 0 的曲线颜色。
        color1: 单元 1 的曲线颜色。
    """
    caption = '两控制体渗流：显式 vs 隐式'

    tm = [x / time_scale for x in t]
    pm0 = [x / press_scale for x in p0]
    pm1 = [x / press_scale for x in p1]

    def kernel(fig):
        """往一张 figure 里画（每次调用都先清空，标签页复用时不叠图）。"""
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        add_curve2(ax, tm, pm0, color=color0, label='cell 0')
        add_curve2(ax, tm, pm1, color=color1, label='cell 1')
        if len(tm) > 0:
            # 两单元等刚度等粘性，体积守恒 → 最终压力为初值平均
            p_mean = (pm0[0] + pm1[0]) / 2
            ax.axhline(p_mean, color='gray', ls='--', lw=1,
                       label=f'steady = {p_mean:.3f} {press_unit}')
        ax.set_xlabel(f't / {time_unit}')
        ax.set_ylabel(f'p / {press_unit}')
        ax.set_title(f'Explicit two cells (dt = {dt:.1e} s)')
        ax.grid(True)
        add_legend(ax)

    # 图交给 zmlx 的标准绘图入口：有界面时复用（或新建）**中间**的同名标签页，
    # 无界面时存成文件。参数界面（zmlx/scen/demo_center）只改参数，不接收曲线。
    plot(kernel, caption=caption, clear=True)


def main(dt=1.0e4, n_step=20,
         p0=2e6, p1=1e6, v=1.0,
         dv_ratio=0.1, vis=1.0e-3,
         perm=1.0e-15, area=1.0, dist=1.0,
         explicit=True,
         logger=print,
         time_scale=3.6e6, time_unit='h',
         press_scale=1e6, press_unit='MPa',
         color0='#e05555', color1='#4575b4'):
    """建模型、逐步推进、每步绘图的完整演示入口。

    **签名就是参数表**：参数名与默认值在这里定义。

    ``explicit`` 决定怎么推进一步，这是本案例要对比的两种做法：

    - ``True``（默认）：用本模块的 :func:`iterate` **完全显式**推进。
      临界步长 ``k*vis/cond = 1e5`` s：``dt`` 小于它单调收敛，接近它振荡不衰减，
      再大则体积变负、抛 :class:`ValueError`；
    - ``False``：交给 ``model.iterate(dt)`` —— **zmlx 自带的隐式方案**（解方程），
      任何 ``dt`` 都稳定，不会发散。

    每步调一次 :func:`draw_curves` 画当前历史（开局先画一帧初值）。

    Args:
        dt: 时间步长，s。
        n_step: 迭代步数。
        p0: 单元 0 的初始压力，Pa。
        p1: 单元 1 的初始压力，Pa。
        v: 两个单元的体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 ``dv_ratio*v``）。
        vis: 流体粘性，Pa·s。
        perm: 界面渗透率，m²。
        area: 界面横截面积，m²。
        dist: 两单元之间的距离，m。
        explicit: 是否用**完全显式**格式推进。``False`` 时改调
            ``model.iterate(dt)``（zmlx 的隐式方案），任何步长都稳定。
        logger: 每步信息的打印函数，传 None 则不打印（含开头的稳定性提示）。
        time_scale: 横轴换算系数，默认换算为小时。
        time_unit: 横轴单位标签。
        press_scale: 纵轴换算系数，默认换算为 MPa。
        press_unit: 纵轴单位标签。
        color0: 单元 0 的曲线颜色。
        color1: 单元 1 的曲线颜色。

    Options:
        dt: label=时间步长 dt; unit=s; group=时间推进
        n_step: label=迭代步数; group=时间推进
        p0: label=单元0 初始压力; unit=Pa; group=模型参数
        p1: label=单元1 初始压力; unit=Pa; group=模型参数
        v: label=单元体积; unit=m³; group=模型参数
        dv_ratio: label=孔隙刚度系数; group=模型参数
        vis: label=流体粘性; unit=Pa·s; group=流体与界面
        perm: label=界面渗透率; unit=m²; group=流体与界面
        area: label=界面面积; unit=m²; group=流体与界面
        dist: label=界面距离; unit=m; group=流体与界面
        explicit: label=显式格式; group=求解格式
        time_scale: hide
        time_unit: hide
        press_scale: hide
        press_unit: hide
        color0: hide
        color1: hide

    Raises:
        ValueError: 步长超出稳定范围，见 :func:`iterate`。
    """
    # ── 建模型：两个控制体 + 一个连接面 ──────────────────────────
    model = Seepage()
    add_cell(model, v=v, p=p0, vis=vis, dv_ratio=dv_ratio)
    add_cell(model, v=v, p=p1, vis=vis, dv_ratio=dv_ratio)
    add_face(model, 0, 1, area=area, dist=dist, perm=perm)

    # ── 开算之前说清楚这一步稳不稳（纯提示，不参与计算）───────────
    if logger is not None:
        cond = model.get_face(0).cond
        if not explicit:
            logger('隐式求解（model.iterate）：任何 dt 都稳定 —— 这是本案例的对照组')
        elif cond > 0:
            dt_max = model.get_cell(0).k * vis / cond   # 临界步长 k*vis/cond
            omega = dt / dt_max
            # 先判等幅：dt 直接填临界步长时，浮点会让 omega 落在 1 的邻域里
            if abs(omega - 1) < 1e-9:
                state = '等幅振荡，不收敛'
            elif omega < 0.5:
                state = '单调收敛'
            elif omega < 1:
                state = '振荡但衰减'
            else:
                state = '振荡放大，直至发散'
            logger(f'显式格式：dt = {dt:g} s，临界步长约 {dt_max:g} s，'
                   f'omega = {omega:.3g} → {state}')
        else:
            logger('界面传导系数为 0：两单元不连通，不会有任何流动')

    # ── 推进：显式 or 隐式 ──────────────────────────────────────
    style = dict(time_scale=time_scale, time_unit=time_unit,
                 press_scale=press_scale, press_unit=press_unit,
                 color0=color0, color1=color1)

    def step():
        """推进一步：``explicit`` 用本模块的显式格式，否则交给 zmlx 解方程."""
        if explicit:
            iterate(model, dt=dt)      # 自己算：可能振荡、发散
        else:
            model.iterate(dt=dt)       # zmlx 隐式求解：任何步长都稳

    t = [0.0]
    p0s = [model.get_cell(0).pre]
    p1s = [model.get_cell(1).pre]
    draw_curves(t, p0s, p1s, dt, **style)   # 第 0 帧：初值与稳态线

    for i in range(n_step):
        gui.break_point()          # 允许工具栏的「暂停 / 停止」在此生效
        step()
        t.append(dt * (i + 1))
        p0s.append(model.get_cell(0).pre)
        p1s.append(model.get_cell(1).pre)

        if logger is not None:
            logger(f'step {i + 1}/{n_step}: '
                   f'p0 = {p0s[-1] / press_scale:.6g}, '
                   f'p1 = {p1s[-1] / press_scale:.6g} {press_unit}')

        draw_curves(t, p0s, p1s, dt, **style)


def _rectangle(x, y, width, height, color):
    """造一个示意图里的方块（表示一个控制体）.

    Args:
        x: 左下角横坐标（示意图用的是 0~1 的相对坐标）。
        y: 左下角纵坐标。
        width: 宽度。
        height: 高度。
        color: 填充色。

    Returns:
        matplotlib.patches.Rectangle: 可直接 ``ax.add_patch``。
    """
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), width, height, facecolor=color, edgecolor='none')


def draw_sketch(options):
    """画出**模型设置示意图**：两个控制体 + 中间的流通界面.

    只画模型长什么样（单元初压、界面参数），**不做任何计算** —— 参数界面打开时
    调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1`` / ``v`` / ``perm`` / ``area`` /
            ``dist``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力演化）')
        ax.axis('off')

        # 两个控制体：方块 + 初压标注
        for x, label, pre, color in ((0.15, 'cell 0', options['p0'], '#e05555'),
                                     (0.65, 'cell 1', options['p1'], '#4575b4')):
            ax.add_patch(_rectangle(x, 0.3, 0.2, 0.4, color))
            ax.text(x + 0.1, 0.5, f'{label}\np = {pre / 1e6:g} MPa',
                    ha='center', va='center', color='white')
            # ⚠️ 用 mathtext 写上标：中文默认字体（SimHei）没有 ³ / ² 字形
            ax.text(x + 0.1, 0.24,
                    f'v = {options["v"]:g} ' + r'$\mathrm{m^3}$',
                    ha='center', va='top')

        # 中间的界面：一条竖线 + 参数标注
        ax.plot([0.5, 0.5], [0.3, 0.7], color='gray', lw=3)
        ax.annotate(f'K = {options["perm"]:g} ' + r'$\mathrm{m^2}$' + '\n'
                    f'A = {options["area"]:g} ' + r'$\mathrm{m^2}$' + '\n'
                    f'L = {options["dist"]:g} m',
                    xy=(0.5, 0.7), xytext=(0.5, 0.85),
                    ha='center', va='bottom', fontsize=9,
                    arrowprops={'arrowstyle': '->', 'color': 'gray'})

        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """按当前参数给出**临界步长**的量级提示（纯提示，不参与计算）.

    显式格式的稳定上限是 ``k*vis/cond``，其中孔隙刚度 ``k = dv_ratio*v/1e6``、
    传导系数 ``cond = area*perm/dist``。``dt`` 小于它时曲线单调收敛，接近它开始振荡，
    超过它振幅放大直至体积变负。

    ⚠️ **隐式模式下没有这个限制**（``model.iterate`` 解方程，任何步长都稳定），
    所以改用复选框状态决定提示措辞。

    Args:
        options: 参数字典（至少含 ``dt`` / ``dv_ratio`` / ``v`` / ``area`` / ``perm`` /
            ``dist`` / ``vis`` / ``explicit``）。

    Returns:
        str: 一行提示；参数不合法（刚度 / 传导系数 / 粘性非正）时返回空串。
    """
    k = options['dv_ratio'] * options['v'] / 1e6
    cond = options['area'] * options['perm'] / options['dist'] \
        if options['dist'] > 0 else 0.0
    if k <= 0 or cond <= 0 or options['vis'] <= 0:
        return ''
    critical = k * options['vis'] / cond
    if not options['explicit']:
        return (f'隐式求解（zmlx model.iterate）：任何 dt 都稳定，'
                f'（仅供参考：显式临界步长约 {critical:g} s）')
    omega = options['dt'] / critical
    return (f'临界步长约 {critical:g} s'
            f'（dt = {options["dt"]:g} s，ω ≈ {omega:.3g}）')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
