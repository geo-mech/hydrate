# ** desc = '质点-弹簧系统模拟柱面波：圆盘中心节点施加径向向外初始速度，从点源发出对称径向波'
# ** highlight = '#a6d854'
#
# 【详细说明】
# 本案例使用弹簧系统模拟从圆盘中心向外传播的径向波。
# 初始条件：在圆盘中心（半径 r < source_r）的节点上施加径向向外的初始速度，
# 模拟一个从中心点源发出的球面波（在二维圆盘中为柱面波）。
#
# 与spring/wave_01.py的区别：
#   - wave_01.py：速度冲击呈带状分布（x方向），产生平面波
#   - wave_02.py：速度冲击呈径向分布（从中心向外），产生柱面波

from zmlx import ConjugateGradientSolver, DynSys, SpringSys, get_distance, gui, np, tricontourf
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
        logger: 打印函数，传 None 则不打印。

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
