# ** desc = '一维的振动问题。初始时刻，右侧给一个瞬时的位移1，计算这个位移传递的过程'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例模拟一维弹性杆的振动问题，使用100个质点通过弹簧连接组成一维链。
# 初始时刻，尾部（第99个节点）被施加单位位移（pos=1），首尾固定（质量无穷大）。
# 在释放后，位移波沿弹簧链传播，形成复杂的振动模态。
#
# 涉及的建模技术：
#   1. 使用DynSys创建100自由度的一维质点-弹簧系统
#   2. 通过create_lexpr创建中心差分格式的刚度矩阵（[i,-2]表示二阶导数离散化）
#   3. 每个时间步施加0.999的速度衰减系数，模拟材料阻尼
#   4. 使用ConjugateGradientSolver进行隐式时间推进
#   5. 总模拟2000步，步长dt=0.2，观察波的传播和反射

from zmlx import ConjugateGradientSolver, DynSys, create_lexpr, gui, plot_xy


def create(size=100, disp=1.0):
    """
    创建一维质点-弹簧链（首尾固定）。

    每个节点与自身刚度为 -2、与左右邻居刚度为 1（中心差分格式）；
    首尾节点的质量放大到 1e10 以实现固定边界，尾部节点给初始位移。

    Args:
        size: 自由度数（质点数，>= 2）。
        disp: 尾部节点的初始位移，m。

    Returns:
        DynSys: 一维质点-弹簧动力学系统。

    Raises:
        ValueError: 质点数 / 初始位移不合法。

    Created by DeepSeek, 2026-11-26: 从原 ``test_1`` 中拆出建模部分，并把写死的
        节点数 100 与尾部初始位移 1 提成参数（默认值与改前逐项一致）。
    """
    if size < 2:
        raise ValueError(f'质点数必须 >= 2，实际 {size}')
    if disp == 0:
        raise ValueError('尾部初始位移不能为 0（否则没有初始扰动）')

    size = int(size)
    # 创建动力学系统，设置 size 个自由度（节点数）
    model = DynSys()
    model.size = size

    # 初始化所有节点的位置、速度、质量
    for i in range(model.size):
        model.set_pos(i, 0)       # 初始位置均为0
        model.set_vel(i, 0)       # 初始速度均为0
        model.set_mas(i, 1)       # 质量设为1

        # 创建刚度矩阵的稀疏表达式：中心差分格式
        # [i, -2] 表示该节点与自身的连接系数为-2
        model.get_p2f(i).clone(create_lexpr([i, -2]))
        if i > 0:
            model.get_p2f(i).add(i - 1, 1)   # 与左侧邻居的弹性系数为1
        if i + 1 < model.size:
            model.get_p2f(i).add(i + 1, 1)   # 与右侧邻居的弹性系数为1

    # 首尾的质量设置为无穷大，用以固定边界
    model.set_mas(0, 1e10)
    model.set_mas(-1, 1e10)
    model.set_pos(-1, disp)  # 将尾部设置一个不同的位移（初始扰动）
    return model


def solve(model, dt=0.2, n_step=2000, damping=0.999, show_every=20,
          logger=print):
    """
    求解过程：隐式时间推进，每步施加阻尼。

    每步速度乘以 ``damping``，模拟材料的内阻尼效应，使系统逐渐趋于平衡；
    每 ``show_every`` 步更新一次位移曲线可视化。

    Args:
        model: 一维质点-弹簧动力学系统。
        dt: 时间步长，s。
        n_step: 总步数。
        damping: 每步的速度衰减系数（0 < damping <= 1）。
        show_every: 每隔多少步打印 / 绘制一次。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: dt / n_step / damping / show_every 不合法。

    Created by DeepSeek, 2026-11-26: 从原 ``test_1`` 的 ``solve`` 闭包拆出，并把
        写死的 dt=0.2、2000 步、阻尼 0.999、每 20 步输出提成参数，打印改为受
        ``logger`` 控制（默认行为与改前一致）。
    """
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if n_step < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {n_step}')
    if not 0 < damping <= 1:
        raise ValueError(f'速度衰减系数必须在 (0, 1]，实际 {damping}')
    if show_every < 1:
        raise ValueError(f'输出间隔必须 >= 1，实际 {show_every}')

    n_step, show_every = int(n_step), int(show_every)
    solver = ConjugateGradientSolver()
    for step in range(n_step):
        gui.break_point()
        model.iterate(dt=dt, solver=solver)
        # 每步乘以 damping 实现速度衰减（相当于施加粘性阻尼）
        for idx in range(model.size):
            model.set_vel(idx, model.get_vel(idx) * damping)
        if step % show_every == 0:
            if logger is not None:
                logger(f'step = {step}')
            x = list(range(model.size))
            y = [model.get_pos(idx) for idx in range(model.size)]
            plot_xy(x, y)  # 绘制位移曲线


def main(size=100, disp=1.0, dt=0.2, n_step=2000, damping=0.999,
         show_every=20, logger=print):
    """
    主函数：一维弹性杆的位移波传播。

    Args:
        size: 质点（自由度）数。
        disp: 尾部节点的初始位移，m。
        dt: 时间步长，s。
        n_step: 总步数。
        damping: 每步的速度衰减系数（0 < damping <= 1）。
        show_every: 每隔多少步打印 / 绘制一次。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    model = create(size=size, disp=disp)
    solve(model, dt=dt, n_step=n_step, damping=damping,
          show_every=show_every, logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
