# ** desc = '一维质点-弹簧链的松弛问题：11个质点弹簧连接、首尾固定，尾部初始位移1，逐步释放内部应力使系统达到平衡'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例演示了一维松弛问题的动力学求解过程。
# 模型由11个质点通过弹簧连接构成一维链（每个质点与左右邻居相连），
# 首尾质点被固定（质量设为无穷大），尾部（最后一个质点）初始位移设为1，
# 在松弛过程中，通过逐步释放内部应力使系统达到平衡状态。
#
# 涉及的建模技术：
#   1. 使用DynSys创建一维质点-弹簧动力学系统
#   2. 通过create_lexpr创建刚度矩阵的稀疏表达式
#   3. 使用ConjugateGradientSolver进行隐式时间推进
#   4. 在每个时间步手动将速度置零（阻尼），实现准静态松弛
#   5. 通过修改p2f（节点力）施加额外的内部应力调整

from zmlx import ConjugateGradientSolver, DynSys, create_lexpr, gui, plot_xy


def create(size=11, disp=1.0):
    """
    创建一维质点-弹簧链（首尾固定）。

    每个节点与自身刚度为 -2、与左右邻居刚度为 1（中心差分格式）；
    首尾节点的质量放大到 1e10 以实现固定边界，尾部节点给初始位移。

    Args:
        size: 质点数（>= 4）。
        disp: 尾部节点的初始位移，m。

    Returns:
        DynSys: 一维质点-弹簧动力学系统。

    Raises:
        ValueError: 质点数 / 初始位移不合法。

    Created by DeepSeek, 2026-11-26: 从原 ``test_1`` 中拆出建模部分，并把写死的
        节点数 11 与尾部初始位移 1 提成参数（默认值与改前逐项一致）。
    """
    if size < 4:
        raise ValueError(f'质点数必须 >= 4，实际 {size}')
    if disp == 0:
        raise ValueError('尾部初始位移不能为 0（否则没有初始扰动）')

    size = int(size)
    # 创建动力学系统
    model = DynSys()
    model.size = size

    # 初始化所有节点的位置、速度、质量
    for i in range(model.size):
        model.set_pos(i, 0)       # 初始位置均为0
        model.set_vel(i, 0)       # 初始速度均为0
        model.set_mas(i, 1)       # 质量设为1

        # 创建刚度矩阵的稀疏表达式：每个节点与自身连接，刚度为-2
        # 这是中心差分格式的离散化
        model.get_p2f(i).clone(create_lexpr([i, -2]))
        if i > 0:
            model.get_p2f(i).add(i - 1, 1)   # 与左侧邻居连接，刚度1
        if i + 1 < model.size:
            model.get_p2f(i).add(i + 1, 1)   # 与右侧邻居连接，刚度1

    # 首尾的质量设置为无穷大，用以固定
    model.set_mas(0, 1e10)
    model.set_mas(-1, 1e10)
    model.set_pos(-1, disp)  # 将尾部设置一个不同的位移（初始扰动）
    return model


def solve(model, dt=5.0, n_step=20, weak_factor=0.95, logger=print):
    """
    松弛求解过程。

    每个时间步用共轭梯度求解器隐式求解，步后将所有节点速度置零（完全阻尼），
    实现准静态松弛；同时对中间两个单元施加额外的应力调整（刚度折减），
    模拟局部材料弱化效应。

    Args:
        model: 一维质点-弹簧动力学系统。
        dt: 时间步长，s。
        n_step: 总步数。
        weak_factor: 中间两个单元的刚度折减系数（0 < weak_factor <= 1）。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: dt / n_step / weak_factor 不合法。

    Created by DeepSeek, 2026-11-26: 从原 ``test_1`` 的 ``solve`` 闭包拆出，并把
        写死的 dt=5、20 步、刚度折减 0.95 提成参数，打印改为受 ``logger`` 控制
        （默认行为与改前一致）。
    """
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if n_step < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {n_step}')
    if not 0 < weak_factor <= 1:
        raise ValueError(f'刚度折减系数必须在 (0, 1]，实际 {weak_factor}')
    if model.size < 7:
        raise ValueError(
            f'弱化单元固定为索引 4、5，需要至少 7 个节点，实际 {model.size}')

    n_step = int(n_step)
    # 各个单元的额外的内力（初始为零）
    inner_force = [0] * (model.size - 1)

    solver = ConjugateGradientSolver()
    for step in range(n_step):
        if logger is not None:
            logger(f'step = {step}')
        model.iterate(dt=dt, solver=solver)
        # 每个时间步后将所有节点速度置零，实现完全阻尼的准静态松弛
        for idx in range(model.size):
            model.set_vel(idx, 0)
        # 绘制当前时刻的位移曲线
        x = list(range(model.size))
        y = [model.get_pos(idx) for idx in range(model.size)]
        plot_xy(x, y)

        # 在中间两个单元（索引4和5）施加额外的应力调整
        # 通过修改节点力（p2f）实现：计算当前单元应力与目标应力的差值
        for idx in range(4, 6):
            # 当前单元应力 = 位移差 × weak_factor（刚度折减）
            force = (model.get_pos(idx + 1) - model.get_pos(idx)) * weak_factor
            d_force = force - inner_force[idx]
            # 将多余的力施加到相邻节点上（作用力与反作用力）
            model.get_p2f(idx).c -= d_force
            model.get_p2f(idx + 1).c += d_force
            inner_force[idx] = force


def main(size=11, disp=1.0, dt=5.0, n_step=20, weak_factor=0.95,
         logger=print):
    """
    主函数：一维质点-弹簧链的准静态松弛。

    Args:
        size: 质点数（>= 7；弱化单元固定在索引 4、5）。
        disp: 尾部节点的初始位移，m。
        dt: 时间步长，s。
        n_step: 总步数。
        weak_factor: 中间两个单元的刚度折减系数（0 < weak_factor <= 1）。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    model = create(size=size, disp=disp)
    solve(model, dt=dt, n_step=n_step, weak_factor=weak_factor,
          logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
