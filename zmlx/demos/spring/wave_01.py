# ** desc = '质点-弹簧系统模拟应力波传播：圆盘中部带状区域施加相反初始速度(±1)，产生向两侧传播的弹性波'
# ** highlight = '#a6d854'
#
# 【详细说明】
# 本案例使用弹簧系统（SpringSys）模拟应力波传播，初始条件为速度冲击。
# 在圆盘中部（x≈x0）的带状区域施加相反的初始速度（左侧-v0、右侧+v0），
# 模拟一个向两侧传播的弹性波。与mech/wave_01.py的物理问题相同，
# 但采用弹簧系统而非有限元方法实现。
#
# 与spring/spring_sys.py的区别：
#   - 无固定边界（所有节点质量为1）
#   - 初始条件为速度冲击，而非初始应力
#   - 不施加速度阻尼，模拟无阻尼波传播

from zmlx import ConjugateGradientSolver, DynSys, SpringSys, gui, np, tricontourf
from zmlx.data import mesh_c10000 as data


def create_model(triangles, x, y,
                 x0=0.16, half_w=0.05, y_half=0.3, v0=1.0, k=1.0):
    """
    创建弹簧系统模型，施加初始速度冲击。

    Args:
        triangles: 三角形单元列表，每个单元由三个节点索引组成
        x: 所有节点的x坐标列表 [m]
        y: 所有节点的y坐标列表 [m]
        x0: 速度冲击带的中心 x 坐标，m。
        half_w: 冲击带在 x 方向的半宽，m。
        y_half: 冲击带在 y 方向的范围（|y| < y_half），m。
        v0: 初速度大小。
        k: 弹簧刚度。

    Returns:
        SpringSys: 构建好的弹簧系统模型（带初始速度）
    """
    model = SpringSys()
    virtual_nodes = []
    # 添加节点并施加初始速度
    for i in range(len(x)):
        # 在带状区域施加相反方向的速度
        if x0 - half_w < x[i] < x0 + half_w and -y_half < y[i] < y_half:
            v = -v0 if x[i] < x0 else v0  # 左侧向左、右侧向右
        else:
            v = 0  # 其他区域初始速度为零
        node = model.add_node(
            pos=(x[i], y[i], 0),
            vel=(v, 0, 0),  # 仅x方向有初始速度
            mass=1,          # 所有节点质量均为1（无固定边界）
            force=(0, 0, 0))
        virtual_nodes.append(model.add_virtual_node(node=node))
    # 在每条三角形边上添加弹簧
    for tri in triangles:
        links = ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
        for link in links:
            x0_, y0_, x1_, y1_ = x[link[0]], y[link[0]], x[link[1]], y[link[1]]
            dist = np.linalg.norm(np.array([x0_, y0_]) - np.array([x1_, y1_]))
            model.add_spring(
                virtual_nodes=[virtual_nodes[inode] for inode in link],
                len0=dist, k=k)  # 初始长度等于节点距离
    return model


def main(x0=0.16, half_w=0.05, y_half=0.3, v0=1.0, k=1.0,
         dt=0.1, n_step=300, show_every=10, logger=print):
    """
    主函数：创建弹簧系统模型并执行无阻尼波传播模拟。

    Args:
        x0: 速度冲击带中心 x，m。
        half_w: 冲击带 x 方向半宽，m。
        y_half: 冲击带 y 方向范围，m。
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
    if half_w <= 0 or y_half <= 0:
        raise ValueError(f'冲击带尺寸必须为正，实际 {half_w}, {y_half}')
    if v0 < 0:
        raise ValueError(f'初速度不能为负，实际 {v0}')
    if k <= 0:
        raise ValueError(f'弹簧刚度必须为正，实际 {k}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)

    model = create_model(data.tri, data.x, data.y,
                         x0=x0, half_w=half_w, y_half=y_half, v0=v0, k=k)
    if logger is not None:
        logger(f'{len(model.nodes)} 个质点，冲击带 x = {x0:g} ± {half_w:g} m，'
               f'±{v0:g} 初速度，推进 {n_step} 步。')

    # 保存初始节点位置
    p0 = np.array([node.pos for node in model.nodes])

    solver = ConjugateGradientSolver(tolerance=1.0e-20)
    dynsys = DynSys()

    # 时间推进
    for i in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=i)
        # 将z方向自由度置零，保持二维平面运动
        model.modify_pos(2, 0, 0)
        # 执行一个时间步的求解（不施加速度阻尼）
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
