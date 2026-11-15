# ** desc = '对于3m*1m的矩形的区域，划分三角形网格 (在顶部1<x<2的范围内，添加分布力的载荷)'
# ** highlight = '#fdae61'
# ** has_option = True
# ** caption = '有限元：顶部局部分布载荷'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左右铰支、底部滑动，顶部中间一段受均布压力'
#
# 【详细说明】
# 本案例模拟一个矩形弹性体，采用较密的网格。
#   1. 左侧和右侧边界：固定x方向位移（铰支）
#   2. 底部边界：固定y方向位移（滑动支座）
#   3. 顶部边界在 load_x0 < x < load_x1 范围内施加向下的分布力
#   4. 分布力通过alg_xy.add_link_force施加在边界连杆（Link）上，
#      力的大小与连杆长度成正比，实现均匀压力载荷
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：尺寸 / 网格 / 载荷
# 范围与压力值。

from zmlx import *
from zmlx.fem import alg_xy
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def hint(options):
    """给出网格尺寸与顶部加载范围（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``nx`` / ``load_x0`` /
            ``load_x1`` / ``pressure``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        nx = int(options['nx'])
        x0 = float(options['load_x0'])
        x1 = float(options['load_x1'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or nx <= 0 or x1 <= x0:
        return ''
    return (f'单元宽度约 {x_max / nx:.3g} m；顶部加载 x ∈ [{x0:g}, {x1:g}] m '
            f'（{x1 - x0:g} m），压强 {float(options["pressure"]):g} Pa')


def main(x_max=3.0, y_max=1.0, nx=100, ny=30,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         load_x0=1.0, load_x1=2.0, pressure=1.0e6,
         tol=1.0e-30, logger=print):
    """
    主函数：使用精细网格模拟矩形弹性体在局部分布载荷下的变形。

    Args:
        x_max: 矩形长度，m。
        y_max: 矩形高度，m。
        nx: x 方向网格划分数。
        ny: y 方向网格划分数。
        ym: 杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        load_x0 / load_x1: 顶部加载的 x 范围，m。
        pressure: 顶部均布压力，Pa。
        tol: 共轭梯度求解器容差。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        x_max: label=矩形长度; unit=m; group=几何; range=0.1~100
        y_max: label=矩形高度; unit=m; group=几何; range=0.1~100
        nx: label=x 网格数; group=网格; range=5~400
        ny: label=y 网格数; group=网格; range=5~200
        ym: label=杨氏模量; unit=Pa; group=材料; style=log; range=1e5~1e12
        mu: label=泊松比; group=材料; range=0~0.49
        den: label=密度; unit=kg/m³; group=材料; range=100~10000
        thickness: label=厚度; unit=m; group=材料; range=0.01~10
        load_x0: label=加载起点 x; unit=m; group=载荷; range=0~100
        load_x1: label=加载终点 x; unit=m; group=载荷; range=0~100
        pressure: label=顶部压力; unit=Pa; group=载荷; style=log; range=1~1e9
        tol: label=求解容差; group=求解; style=log; range=1e-30~1e-6

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if x_max <= 0 or y_max <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {x_max}, {y_max}')
    if nx < 2 or ny < 2:
        raise ValueError(f'网格数必须 >= 2，实际 {nx}, {ny}')
    if ym <= 0 or den <= 0 or thickness <= 0 or pressure <= 0:
        raise ValueError('材料参数 / 压力必须为正')
    if not 0.0 <= mu < 0.5:
        raise ValueError(f'泊松比必须在 [0, 0.5)，实际 {mu}')
    if not 0.0 <= load_x0 < load_x1 <= x_max:
        raise ValueError(f'加载范围不合法，实际 [{load_x0}, {load_x1}]')
    if tol <= 0:
        raise ValueError(f'求解容差必须为正，实际 {tol}')

    nx, ny = int(nx), int(ny)

    # Mesh的face的自定义属性的ID
    fa_ym = 0    # 杨氏模量 [Pa]
    fa_mu = 1    # 泊松比 [无量纲]
    fa_den = 2   # 密度 [kg/m^3]
    fa_h = 3     # 厚度 [m]

    # 生成较密的三角形网格
    mesh = layered_triangles(0.0, x_max, nx, 0.0, y_max, ny, as_mesh=True)

    # 为每个三角形单元设置材料属性
    for face in mesh.faces:
        face.set_attr(fa_ym, ym)
        face.set_attr(fa_mu, mu)
        face.set_attr(fa_den, den)
        face.set_attr(fa_h, thickness)

    # 计算每个三角形单元的刚度矩阵
    face_stiffs = compute_face_stiff2(
        mesh, fa_E=fa_ym, fa_mu=fa_mu,
        fa_h=fa_h)

    # 组装全局动力学系统
    model = FemAlg.create2(
        mesh=mesh, fa_den=fa_den, fa_h=fa_h,
        face_stiffs=face_stiffs)

    # 施加边界条件（通过放大质量固定特定自由度）
    for i in range(mesh.node_number):
        x, y = mesh.get_node(i).pos[0], mesh.get_node(i).pos[1]
        if x < 0.01 or x > x_max - 0.01:  # 左右：固定 x 方向位移（铰支）
            model.set_mass(i * 2, model.get_mass(i * 2) * 1.0e20)
            continue
        if y < 0.01:  # 底部：固定 y 方向位移（滑动支座）
            model.set_mass(i * 2 + 1, model.get_mass(i * 2 + 1) * 1.0e20)
            continue

    # 在顶部加载范围内，通过边界连杆施加向下的分布力
    for link in mesh.links:
        assert isinstance(link, Mesh3.Link)
        if link.face_number == 1:  # 只考虑只有1个相邻面的边界连杆
            x, y = link.pos[0], link.pos[1]
            if load_x0 < x < load_x1 and y > y_max - 0.01:
                # 力的大小与连杆长度成正比（均匀压力）
                alg_xy.add_link_force(model, mesh, link.index,
                                      [0, -pressure * link.length])

    # 执行静态求解
    solver = ConjugateGradientSolver(tolerance=tol)
    model.iterate(dt=1, solver=solver)

    if logger is not None:
        logger(f'{nx} × {ny} 网格（{x_max:g} × {y_max:g} m），'
               f'顶部 {load_x0:g}~{load_x1:g} m 受 {pressure:g} Pa 均布压力。')

    def on_figure(fig):
        """绘制位移场云图的回调函数。"""
        vx = [model.get_pos(i * 2) for i in range(mesh.node_number)]
        vy = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]
        dx = [vx[i] - mesh.get_node(i).pos[0] for i in range(mesh.node_number)]
        dy = [vy[i] - mesh.get_node(i).pos[1] for i in range(mesh.node_number)]

        args = [fig, add_tricontourf, vx, vy]
        kwds = dict(aspect='equal', xlabel='x/m', ylabel='y/m', nrows=2, ncols=1)

        add_axes2(*args, dx, cbar=dict(label='dx/m'), title='x位移', index=1, **kwds)
        add_axes2(*args, dy, cbar=dict(label='dy/m'), title='y位移', index=2, **kwds)
        fig.tight_layout()

    plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
