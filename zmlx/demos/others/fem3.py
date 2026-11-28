# ** desc = '三维有限元静力分析：立方体块体内部中心圆柱区域沿垂直方向施加一对力偶，模拟剪切载荷下的弹性变形，共轭梯度法求解位移场'
# ** highlight = '#999999'

# 本案例演示三维有限元（FEM）模型的创建、加载和求解。
# 物理问题：一个三维块体在内部沿垂直方向施加一对力偶（在中心圆柱区域内的
# 垂直链路上加载相反的力），模拟剪切或扭转作用下的弹性变形响应。
# 建模方法：使用Mesh3模块创建三维立方体网格，通过create3函数建立有限元模型，
# 在特定区域内沿垂直方向施加大小相等、方向相反的节点力（形成力偶），
# 使用共轭梯度法（ConjugateGradientSolver）求解静力平衡问题。
# 位移结果通过等值线图展示，反映力偶作用下的变形模式。

from zmlx import ConjugateGradientSolver, Mesh3, contourf, gui, np
from zmlx.fem.create3 import create3


def create_mesh(n_div=20):
    """
    创建三维有限元网格。

    生成一个厚度方向很薄（x方向-0.5~0.5）的立方体网格，
    在y和z方向范围均为-50~50，每个方向分别剖分为 ``n_div`` 份，
    形成 ``(n_div + 1)² × 2`` 个节点，用于模拟准二维的平面应变问题。

    Args:
        n_div: y / z 方向的剖分数（每方向 100 m 等分）。

    Returns:
        Mesh3: 三维网格对象。

    Raises:
        ValueError: 剖分数小于 2。

    Modified by DeepSeek, 2026-11-26: 把 y / z 方向的剖分数提成参数（默认 20，
        对应原来的 dy = dz = 5 m、每方向 21 个节点，网格与改前完全一致）。
    """
    if int(n_div) < 2:
        raise ValueError(f'y / z 方向剖分数必须 >= 2，实际 {n_div}')
    n_div = int(n_div)
    return Mesh3.create_cube(x1=-0.5, y1=-50, z1=-50,
                             x2=+0.5, y2=+50, z2=+50,
                             dx=1, dy=100 / n_div, dz=100 / n_div)


def create(mesh, load=0.1, load_radius=10.0):
    """
    根据网格创建有限元模型，并在中心圆柱区域施加力偶载荷。

    在网格中查找垂直方向（z方向）的链路，若链路位于中心半径 ``load_radius``
    以内的圆柱区域，则在该链路两端节点沿z方向施加大小相等、方向相反的节点力
    （形成力偶）。具体地，对z坐标较小的节点施加向下的力（负z方向），
    对z坐标较大的节点施加向上的力（正z方向），模拟扭转载荷。

    Args:
        mesh: 三维网格对象 (Mesh3)。
        load: 每个加载节点上的力偶幅值，N。
        load_radius: 中心圆柱加载区域的半径，m。

    Returns:
        FEModel: 加载完成的有限元模型。

    Raises:
        ValueError: 载荷为 0 或加载半径非正。

    Modified by DeepSeek, 2026-11-26: 把力偶幅值（原写死的 0.1）与加载圆柱半径
        （原写死的 10 m）提成参数，默认值与改前一致；判定与加载公式未改。
    """
    if load == 0:
        raise ValueError('力偶幅值不能为 0')
    if load_radius <= 0:
        raise ValueError(f'加载圆柱半径必须为正，实际 {load_radius}')

    assert isinstance(mesh, Mesh3)
    model = create3(mesh)  # 基于网格创建有限元模型

    # 遍历网格中所有的链路（连接两个相邻节点的边）
    for link in mesh.links:
        assert isinstance(link, Mesh3.Link)
        x0, y0, z0 = link.get_node(0).pos
        x1, y1, z1 = link.get_node(1).pos
        # 仅处理垂直方向（z方向）的链路
        if abs(z0 - z1) > 0.5:
            # 检查链路是否位于中心圆柱区域内（半径 load_radius 以内）
            if (z0 ** 2 + y0 ** 2) ** 0.5 < load_radius:
                i0 = link.get_node(0).index
                i1 = link.get_node(1).index
                # 在链路两端施加大小相等、方向相反的z方向力
                if z0 < z1:
                    # 下端节点施加向下的力（-z方向）
                    p2f = model.get_p2f(i0 * 3 + 2)
                    p2f.c = p2f.c - load
                    # 上端节点施加向上的力（+z方向）
                    p2f = model.get_p2f(i1 * 3 + 2)
                    p2f.c = p2f.c + load
                else:
                    # 同上，根据z坐标大小判断方向
                    p2f = model.get_p2f(i0 * 3 + 2)
                    p2f.c = p2f.c + load
                    p2f = model.get_p2f(i1 * 3 + 2)
                    p2f.c = p2f.c - load
    return model


def show(model, mesh, caption=None):
    """
    显示有限元模型的位移结果。

    提取所有节点的z方向位移，并与初始z坐标比较得到位移增量，
    绘制z方向位移的等值线图，直观展示模型的变形特征。

    参数:
        model: 有限元模型对象
        mesh: 三维网格对象 (Mesh3)
        caption: 图形标题（可选）

    Modified by DeepSeek, 2026-11-26: 等值线图的网格边长由写死的 21 改为按
        ``mesh.node_number / 2`` 反算（默认 20 剖分时仍是 21×21，与改前一致），
        这样改剖分数后 reshape 不再错位。
    """
    assert isinstance(mesh, Mesh3)
    if gui.exists():
        vy = []  # 存储y坐标
        vz = []  # 存储z坐标
        dz = []  # 存储z方向位移增量
        for node_id in range(int(mesh.node_number / 2)):
            vy.append(model.get_pos(node_id * 3 + 1))  # 节点y方向位置
            vz.append(model.get_pos(node_id * 3 + 2))  # 节点z方向位置
            z0 = mesh.get_node(node_id).pos[2]  # 初始z坐标
            dz.append(model.get_pos(node_id * 3 + 2) - z0)  # z方向位移
        # 绘制等值线图（每层为 (n_div + 1) × (n_div + 1) 的节点）
        n_side = int(round((mesh.node_number / 2) ** 0.5))
        contourf(x=np.reshape(vy, [n_side, n_side]),
                 y=np.reshape(vz, [n_side, n_side]),
                 z=np.reshape(dz, [n_side, n_side]), caption=caption,
                 aspect='equal')


def solve(model, mesh, tolerance=1.0e-20, dt=1000.0, n_step=2, logger=None):
    """
    求解有限元模型。

    使用共轭梯度法求解器进行 ``n_step`` 个时间步的静力平衡求解，
    每步后显示位移结果。

    Args:
        model: 有限元模型对象。
        mesh: 三维网格对象 (Mesh3)。
        tolerance: 共轭梯度求解器的容差。
        dt: 每个时间步的步长，s。
        n_step: 求解步数。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 容差 / 步长 / 步数非法。

    Modified by DeepSeek, 2026-11-26: 把求解器容差（原 1e-20）、时间步长
        （原 1000 s）与步数（原固定 2 步）提成参数；默认值与改前逐项一致
        （容差 1e-20 / 1000 s / 2 步，图标题仍是 step0、step1）。
    """
    if tolerance <= 0:
        raise ValueError(f'共轭梯度容差必须为正，实际 {tolerance}')
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if int(n_step) < 1:
        raise ValueError(f'求解步数必须 >= 1，实际 {n_step}')

    # 创建高精度的共轭梯度求解器
    solver = ConjugateGradientSolver(tolerance=tolerance)
    for step in range(int(n_step)):
        model.iterate(dt=dt, solver=solver)  # 静力平衡求解
        show(model, mesh, caption=f'step{step}')
        if logger is not None:
            logger(f'有限元求解：step {step + 1}/{int(n_step)} 完成（dt = {dt:g} s）。')


def main(n_div=20, load=0.1, load_radius=10.0, tolerance=1.0e-20,
         dt=1000.0, n_step=2, logger=print):
    """
    主函数：执行三维有限元模拟。

    创建网格、构建并加载模型，然后进行静力求解。

    Args:
        n_div: y / z 方向的剖分数（100 m 等分）。
        load: 每个加载节点上的力偶幅值，N。
        load_radius: 中心圆柱加载区域的半径，m。
        tolerance: 共轭梯度求解器的容差。
        dt: 每个时间步的步长，s。
        n_step: 求解步数。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26: 原入口 ``execute(gui_mode=True,
        close_after_done=False)`` 在函数体里嵌套 gui.execute；仓库内没有其它
        模块 import 它，故改为 ``main`` 并直接建模 / 求解，脚本入口统一由
        ``if __name__`` 的 gui.execute 负责。参数默认值与改前一致：20 剖分
        （21×21 节点）、力偶 0.1 N、加载半径 10 m、容差 1e-20、dt = 1000 s、
        2 步。
    """
    mesh = create_mesh(n_div=n_div)
    model = create(mesh=mesh, load=load, load_radius=load_radius)
    if logger is not None:
        logger(f'三维有限元：{int(n_div)} 剖分 / {mesh.node_number} 节点，'
               f'力偶 ±{load:g} N（半径 {load_radius:g} m）。')
    solve(model, mesh, tolerance=tolerance, dt=dt, n_step=n_step,
          logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
