# ** desc = '质点-弹簧系统模拟柱面波：圆盘中心节点施加径向向外初始速度，从点源发出对称径向波'
# ** highlight = '#a6d854'
# ** has_option = True
# ** caption = '弹簧系统：柱面波（点源）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心点源径向初速度，看柱面波从中心均匀扩散'
#
# 【详细说明】
# 本案例使用弹簧系统模拟从圆盘中心向外传播的径向波。
# 初始条件：在圆盘中心（半径 r < source_r）的节点上施加径向向外的初始速度，
# 模拟一个从中心点源发出的球面波（在二维圆盘中为柱面波）。
#
# 与spring/wave_01.py的区别：
#   - wave_01.py：速度冲击呈带状分布（x方向），产生平面波
#   - wave_02.py：速度冲击呈径向分布（从中心向外），产生柱面波
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：source_r（点源半径）、
# v0（初速度）、n_step（步数）。

from zmlx import *
from zmlx.data import mesh_c10000 as data


def create_model(triangles, x, y, source_r=0.05, v0=1.0, k=1.0):
    """
    创建弹簧系统模型，施加径向向外的初始速度。

    Args:
        triangles: 三角形单元列表，每个单元由三个节点索引组成
        x: 所有节点的x坐标列表 [m]
        y: 所有节点的y坐标列表 [m]
        source_r: 点源半径，m（半径内的节点获得径向初速度）。
        v0: 初速度大小。
        k: 弹簧刚度。

    Returns:
        SpringSys: 构建好的弹簧系统模型（带径向初始速度）
    """
    model = SpringSys()
    virtual_nodes = []
    # 添加节点并施加径向初始速度
    for i in range(len(x)):
        r = max(get_distance([x[i], y[i]], [0, 0]), 0.001)  # 到原点的距离
        if r < source_r:
            # 速度向量 = 径向单位向量 × v0
            v = [v0 * x[i] / r, v0 * y[i] / r, 0]
        else:
            v = [0, 0, 0]  # 其他区域初始速度为零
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
    """画出**模型设置示意图**：圆盘 + 中心点源 + 径向波前.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``v0``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看柱面波）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        r = float(options['source_r'])
        ax.add_patch(Circle((0, 0), r, facecolor='#e05555', edgecolor='none'))
        for ang in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            ax.annotate('', xy=(0.45 * np.cos(ang), 0.45 * np.sin(ang)),
                        xytext=(r * np.cos(ang), r * np.sin(ang)),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 0.8})
        ax.text(0, -0.58, f'点源 r < {r:g} m，初速度 {float(options["v0"]):g}；'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出点源半径与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['source_r'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or dt <= 0:
        return ''
    return f'点源半径 {r:g} m；总推进 {dt * n:g}（{n} × {dt:g}）'


def main(source_r=0.05, v0=1.0, k=1.0,
         dt=0.1, n_step=200, show_every=10, logger=print):
    """
    主函数：创建弹簧系统模型并执行径向波传播模拟。

    Args:
        source_r: 点源半径，m。
        v0: 初速度大小。
        k: 弹簧刚度。
        dt: 时间步长。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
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
    if source_r <= 0:
        raise ValueError(f'点源半径必须为正，实际 {source_r}')
    if v0 < 0:
        raise ValueError(f'初速度不能为负，实际 {v0}')
    if k <= 0:
        raise ValueError(f'弹簧刚度必须为正，实际 {k}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)

    model = create_model(data.tri, data.x, data.y,
                         source_r=source_r, v0=v0, k=k)
    if logger is not None:
        logger(f'{len(model.nodes)} 个质点，点源 r < {source_r:g} m，'
               f'初速度 {v0:g}，推进 {n_step} 步。')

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
