# ** desc = '二维有限元模型(两个三角形有两个顶点固定，另外两个顶点振动过程)'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例演示了如何使用二维有限元方法模拟弹性体的自由振动。
# 模型由两个三角形单元拼成一个四边形区域，共有4个节点：
#   - 自由度 0、1、3（节点0 的 x/y、节点1 的 y）的质量被放大（固定约束）
#   - 自由度 6（节点3 的 x，坐标为 (1.5, 1)）施加一个初始位移 0.2，随后释放
# 系统在弹性恢复力作用下发生持续振动，验证有限元动力学求解器的正确性。
#
# 涉及的建模技术：
#   1. 使用Mesh3创建三角形网格（节点、连杆、面）
#   2. 通过compute_face_stiff2计算每个三角形单元的刚度矩阵
#   3. 使用FemAlg.create2组装动力学系统（DynSys）
#   4. 通过ConjugateGradientSolver（共轭梯度求解器）进行迭代求解

from zmlx import ConjugateGradientSolver, FemAlg, Mesh3, gui, tricontourf
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2


class FaceKeys:
    """
    存储在每个三角形面（Face）上的自定义属性索引。

    这些索引用于通过set_attr/get_attr在Mesh3的Face对象上存取物理参数。
    """
    ym = 0    # 杨氏模量 (Young's modulus) [Pa]
    mu = 1    # 泊松比 (Poisson's ratio) [无量纲]
    den = 2   # 密度 (Density) [kg/m^3]
    h = 3     # 厚度 (Thickness) [m]


def create_mesh(ym=1.0, mu=0.2, den=1.0, thickness=1.0):
    """
    创建一个由两个三角形单元组成的二维网格。

    网格包含4个节点，坐标分别为(0,0)、(1,0)、(0.5,1)、(1.5,1)，
    两个三角形共用中间一条边，构成一个四边形区域。

    Args:
        ym: 杨氏模量，Pa（默认 1.0，与本案例的无量纲单位制一致）。
        mu: 泊松比，无量纲。
        den: 密度，kg/m³。
        thickness: 厚度，m。

    Returns:
        Mesh3: 创建好的二维三角形网格对象

    Raises:
        ValueError: 材料参数越界。

    Modified by DeepSeek, 2026-11-26: 把原来写死的杨氏模量 / 泊松比 / 密度 /
        厚度提成参数，默认值与改前逐项一致。
    """
    if ym <= 0 or den <= 0 or thickness <= 0:
        raise ValueError(f'ym / den / thickness 必须为正，实际 {ym}, {den}, {thickness}')
    if not 0.0 <= mu < 0.5:
        raise ValueError(f'泊松比必须在 [0, 0.5)，实际 {mu}')

    mesh = Mesh3()

    # 添加4个节点，每个节点由三维坐标(x, y, z)定义（z=0表示平面问题）
    nodes = [mesh.add_node(*pos) for pos in
             [(0, 0, 0), (1, 0, 0), (0.5, 1, 0), (1.5, 1, 0)]]

    # 添加连杆（Link）和三角形面（Face）
    # 每个三角形由三条边（Link）围成，两个三角形共用节点1-2的边
    for triangle in [(0, 1, 2), (1, 2, 3)]:
        n0 = nodes[triangle[0]]
        n1 = nodes[triangle[1]]
        n2 = nodes[triangle[2]]
        mesh.add_face([mesh.add_link([n0, n1]), mesh.add_link([n1, n2]),
                       mesh.add_link([n2, n0])])

    # 为每个三角形面设置材料属性（杨氏模量、泊松比、密度、厚度）
    for face in mesh.faces:
        face.set_attr(FaceKeys.ym, ym)
        face.set_attr(FaceKeys.mu, mu)
        face.set_attr(FaceKeys.den, den)
        face.set_attr(FaceKeys.h, thickness)

    return mesh


def create(mesh, disp=0.2, logger=print):
    """
    根据给定的Mesh3网格创建动力学有限元模型（DynSys）。

    本函数计算每个三角形面的刚度矩阵，组装动力学系统，
    并通过放大某些自由度的质量来实现位移边界条件。

    Args:
        mesh: Mesh3对象，包含节点、连杆和面的拓扑及属性。
        disp: 自由度 6（节点3 的 x 方向，节点坐标为 (1.5, 1)）的初始位移，m。
        logger: 打印函数，传 None 则不打印。

    Returns:
        DynSys: 组装的动力学系统，包含质量矩阵、刚度矩阵和初始位移

    Raises:
        ValueError: disp 为 0（没有初始扰动）。

    Modified by DeepSeek, 2026-11-26: 把初始位移 0.2 提成参数 ``disp``、打印改为
        受 ``logger`` 控制；默认行为与改前一致。
    """
    if disp == 0:
        raise ValueError('初始位移不能为 0（否则不会起振）')

    # 基于每个三角形的杨氏模量、泊松比和厚度，计算单元刚度矩阵
    face_stiffs = compute_face_stiff2(mesh, fa_E=FaceKeys.ym, fa_mu=FaceKeys.mu,
                                      fa_h=FaceKeys.h)
    if logger is not None:
        logger(f'{face_stiffs}')

    # 使用FemAlg.create2组装全局动力学系统
    # 该方法将单元刚度矩阵组装到全局系统，并根据面密度和厚度计算节点质量
    model = FemAlg.create2(mesh=mesh, fa_den=FaceKeys.den, fa_h=FaceKeys.h,
                           face_stiffs=face_stiffs)

    # 将自由度 0、1、3（节点0 的 x/y、节点1 的 y）的质量放大1e20倍，
    # 近似实现固定位移边界条件（质量无穷大的自由度几乎不发生位移）
    for dof in [0, 1, 3]:
        model.set_mass(dof, model.get_mass(dof) * 1.0e20)

    # 修改自由度 6（节点3 的 x 方向，节点坐标为 (1.5, 1)）的初始位置，
    # 打破平衡状态，这样系统将在弹性恢复力作用下开始振动
    dof = 3 * 2  # 节点3 的 x 方向自由度（每个节点有 x 和 y 两个自由度）
    model.set_pos(dof, model.get_pos(dof) + disp)

    return model


def show(model, mesh):
    """
    绘制当前时刻的位移场云图。

    计算每个节点相对于初始位置的x方向位移，并以三角形等值线图显示。

    Args:
        model: DynSys动力学系统对象
        mesh: Mesh3网格对象，用于获取节点初始坐标
    """
    if gui.exists():
        vx = [model.get_pos(i * 2) for i in range(mesh.node_number)]
        vy = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]
        dx = [vx[i] - mesh.get_node(i).pos[0] for i in range(mesh.node_number)]
        tricontourf(x=vx, y=vy, z=dx, caption='x位移', clabel='displacement x')


def solve(model, mesh, dt=0.1, n_step=5000, show_every=20, logger=print):
    """
    对动力学模型进行时域推进求解。

    使用共轭梯度法隐式求解每个时间步的静力平衡方程，
    采用固定时间步长进行推进。

    Args:
        model: DynSys动力学系统对象。
        mesh: Mesh3网格对象（用于绘图）。
        dt: 时间步长，s。
        n_step: 总推进步数。
        show_every: 每隔多少步更新一次位移场图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: dt / n_step / show_every 不合法。

    Modified by DeepSeek, 2026-11-26: 把写死的 dt=0.1、5000 步、每 20 步绘图提成
        参数；打印改为受 ``logger`` 控制。默认行为与改前一致。
    """
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if n_step < 1 or show_every < 1:
        raise ValueError(f'步数 / 绘图间隔不合法，实际 {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)
    # 创建共轭梯度求解器，设置较高的收敛精度
    solver = ConjugateGradientSolver(tolerance=1.0e-15)
    for step in range(n_step):
        gui.break_point()         # 检查GUI中断请求
        if logger is not None:
            logger(f'step = {step}')
        model.iterate(dt=dt, solver=solver)  # 推进一个时间步
        if step % show_every == 0:
            show(model, mesh)     # 每隔 show_every 步更新一次可视化


def main(ym=1.0, mu=0.2, den=1.0, thickness=1.0, disp=0.2,
         dt=0.1, n_step=5000, show_every=20, logger=print):
    """
    主函数：二维三角形网格上的自由振动。

    Args:
        ym: 杨氏模量，Pa。
        mu: 泊松比，无量纲。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        disp: 节点3（坐标 (1.5, 1)，自由度 6）x 方向的初始位移，m。
        dt: 时间步长，s。
        n_step: 总推进步数。
        show_every: 每隔多少步更新一次位移场图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    mesh = create_mesh(ym=ym, mu=mu, den=den, thickness=thickness)
    model = create(mesh=mesh, disp=disp, logger=logger)
    solve(model, mesh, dt=dt, n_step=n_step, show_every=show_every,
          logger=logger)


def execute(gui_mode=True, close_after_done=False):
    """
    程序主入口（旧接口，等价于以默认参数调用 :func:`main`）。

    Args:
        gui_mode: 是否启用GUI模式。
        close_after_done: 求解完成后是否自动关闭窗口。

    Modified by DeepSeek, 2026-11-26: 内部改为调用参数化入口 ``main``（取消在函数
        内部嵌套 ``gui.execute`` 的旧写法）；外部 ``fem2.execute()`` 仍可继续使用。
    """
    gui.execute(main, close_after_done=close_after_done,
                disable_gui=not gui_mode)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
