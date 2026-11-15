# ** desc = '质点-弹簧系统模拟多源波干涉：y轴上4个点源同时激发径向波，展示波场干涉图样'
# ** highlight = '#a6d854'
# ** has_option = True
# ** caption = '弹簧系统：多源波干涉'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：y 轴上多个点源同时激发，看波场如何相互干涉'
#
# 【详细说明】
# 本案例使用弹簧系统模拟从多个点源发出的径向波及其干涉。
# 在圆盘的y轴上设置 n_source 个点源（对称分布在 ±source_span 之间），
# 每个点源附近（半径 r < source_r）的节点上施加径向向外的初始速度，
# 模拟多个点源同时激发产生的波场干涉现象。
#
# 与spring/wave_02.py（单点源）的区别：
#   - wave_02.py：单个中心点源，产生对称的柱面波
#   - wave_03.py：多个点源沿 y 轴排列，产生复杂的干涉图样
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：n_source / source_span
# （点源数量与分布范围）、source_r（点源半径）、n_step（步数）。

from zmlx import *
from zmlx.data import mesh_c10000 as data


def source_points(n_source=4, source_span=0.3):
    """返回沿 y 轴对称分布的点源坐标列表（示意/建模型共用）."""
    ys = np.linspace(-source_span, source_span, max(int(n_source), 1))
    return [(0.0, float(y)) for y in ys]


def create_model(triangles, x, y,
                 n_source=4, source_span=0.3, source_r=0.05,
                 v0=1.0, k=1.0):
    """
    创建弹簧系统模型，施加多点源径向初始速度。

    Args:
        triangles: 三角形单元列表，每个单元由三个节点索引组成
        x: 所有节点的x坐标列表 [m]
        y: 所有节点的y坐标列表 [m]
        n_source: 点源数量。
        source_span: 点源在 y 轴上的分布范围（±source_span），m。
        source_r: 每个点源的半径，m。
        v0: 初速度大小。
        k: 弹簧刚度。

    Returns:
        SpringSys: 构建好的弹簧系统模型（带多点源初始速度）
    """
    model = SpringSys()
    virtual_nodes = []
    points = source_points(n_source, source_span)

    for i in range(len(x)):
        v = [0, 0, 0]
        # 检查当前节点是否在任意一个点源的激发范围内
        for cx, cy in points:
            r = max(get_distance([x[i], y[i]], [cx, cy]), 0.001)
            if r < source_r:
                # 施加径向向外的速度（从点源指向外）
                v = [v0 * (x[i] - cx) / r, v0 * (y[i] - cy) / r, 0]
        node = model.add_node(
            pos=(x[i], y[i], 0),
            vel=v,
            mass=1,
            force=(0, 0, 0))
        virtual_nodes.append(model.add_virtual_node(node=node))
    # 在每条三角形边上添加弹簧
    for tri in triangles:
        links = ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
        for link in links:
            x0, y0, x1, y1 = x[link[0]], y[link[0]], x[link[1]], y[link[1]]
            dist = np.linalg.norm(np.array([x0, y0]) - np.array([x1, y1]))
            model.add_spring(
                virtual_nodes=[virtual_nodes[inode] for inode in link],
                len0=dist, k=k)
    return model


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + y 轴上的多个点源.

    Args:
        options: 参数字典（至少含 ``n_source`` / ``source_span`` / ``source_r``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看干涉图样）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        r = float(options['source_r'])
        for cx, cy in source_points(options['n_source'], options['source_span']):
            ax.add_patch(Circle((cx, cy), r, facecolor='#e05555',
                                edgecolor='none'))
        ax.text(0, -0.58, f'{int(options["n_source"])} 个点源，'
                          f'y ∈ ±{float(options["source_span"]):g} m，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出点源间距与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_source`` / ``source_span`` / ``dt`` /
            ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n = int(options['n_source'])
        span = float(options['source_span'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n < 1 or span < 0 or dt <= 0:
        return ''
    spacing = (2 * span / (n - 1)) if n > 1 else 0.0
    return (f'{n} 个点源，相邻间距 {spacing:.3g} m；'
            f'总推进 {dt * n_step:g}（{n_step} × {dt:g}）')


def main(n_source=4, source_span=0.3, source_r=0.05, v0=1.0, k=1.0,
         dt=0.1, n_step=150, show_every=10, logger=print):
    """
    主函数：创建弹簧系统模型并执行多点源波传播模拟。

    Args:
        n_source: 点源数量。
        source_span: 点源在 y 轴上的分布范围（±source_span），m。
        source_r: 每个点源的半径，m。
        v0: 初速度大小。
        k: 弹簧刚度。
        dt: 时间步长。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        n_source: label=点源数量; group=初始条件; range=1~20
        source_span: label=点源分布范围; unit=m; group=初始条件; range=0.01~0.45
        source_r: label=点源半径; unit=m; group=初始条件; range=0.005~0.2
        v0: label=初速度; group=初始条件; range=0~10
        k: label=弹簧刚度; group=物性; style=log; range=1e-3~1e3
        dt: label=时间步长; group=时间推进; style=log; range=1e-4~1
        n_step: label=迭代步数; group=时间推进; range=1~100000
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if n_source < 1:
        raise ValueError(f'点源数量必须 >= 1，实际 {n_source}')
    if source_span <= 0 or source_r <= 0:
        raise ValueError(f'点源分布 / 半径必须为正，实际 {source_span}, {source_r}')
    if v0 < 0:
        raise ValueError(f'初速度不能为负，实际 {v0}')
    if k <= 0:
        raise ValueError(f'弹簧刚度必须为正，实际 {k}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_source, n_step, show_every = int(n_source), int(n_step), int(show_every)

    model = create_model(data.tri, data.x, data.y,
                         n_source=n_source, source_span=source_span,
                         source_r=source_r, v0=v0, k=k)
    if logger is not None:
        logger(f'{len(model.nodes)} 个质点，{n_source} 个点源，'
               f'分布 ±{source_span:g} m，推进 {n_step} 步。')

    # 保存初始节点位置
    p0 = np.array([node.pos for node in model.nodes])

    solver = ConjugateGradientSolver(tolerance=1.0e-20)
    dynsys = DynSys()

    # 时间推进
    for i in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=i)
        model.modify_pos(2, 0, 0)  # 保持二维平面运动
        model.iterate(dt=dt, solver=solver, dynsys=dynsys)
        if i % show_every == 0 or i == n_step - 1:
            if logger is not None:
                logger(f'step = {i}/{n_step}')
            # 计算位移幅值并绘制云图
            dp = np.array([node.pos for node in model.nodes]) - p0
            tricontourf(
                x=data.x, y=data.y,
                z=(dp[:, 0] ** 2 + dp[:, 1] ** 2) ** 0.5,
                caption='位移场', tight_layout=True
            )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
