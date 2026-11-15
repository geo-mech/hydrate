# ** desc = '对于3m*1m的矩形的区域(在中间添加挖空区，计算挖空之后的位移变化)'
# ** highlight = '#fdae61'
# ** has_option = True
# ** caption = '有限元：中心挖空前后位移差'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心区域刚度折减前后各算一次，看位移场的变化量'
#
# 【详细说明】
# 本案例模拟一个矩形弹性体，计算中心区域材料弱化（模拟挖空）前后的位移场变化。
# 模型边界条件为：
#   - 左右边界：x方向位移固定（铰支）
#   - 底部边界：y方向位移固定（滑动支座）
#   - 每个节点施加向下的集中力（沿用原案例的载荷方式）
#
# 计算流程分为三个阶段：
#   1. 原始状态：所有单元杨氏模量为 ym，计算初始位移场
#   2. 挖空状态：将中心区域的杨氏模量折减为 ym_weak，重新计算位移场
#   3. 位移变化量：计算挖空前后位移场的差值，直观显示挖空区域的影响
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：尺寸 / 网格 / 材料 /
# 弱化区范围与刚度 / 载荷。

from zmlx import *
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def hint(options):
    """给出弱化区尺寸与刚度折减倍数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``weak_x0`` / ``weak_x1`` / ``weak_y0`` /
            ``weak_y1`` / ``ym`` / ``ym_weak``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x0 = float(options['weak_x0'])
        x1 = float(options['weak_x1'])
        y0 = float(options['weak_y0'])
        y1 = float(options['weak_y1'])
        ym = float(options['ym'])
        ymw = float(options['ym_weak'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x1 <= x0 or y1 <= y0 or ym <= 0 or ymw <= 0:
        return ''
    return (f'弱化区 {x1 - x0:g} × {y1 - y0:g} m；'
            f'E {ym:g} → {ymw:g} Pa（折减 {ym / ymw:.0f} 倍）')


def main(x_max=3.0, y_max=1.0, nx=100, ny=30,
         ym=1.0e9, ym_weak=1.0e7, mu=0.2, den=1000.0, thickness=1.0,
         weak_x0=1.3, weak_x1=1.7, weak_y0=0.4, weak_y1=0.6,
         load=1.0e2, tol=1.0e-30, logger=print):
    """
    主函数：模拟矩形弹性体中心挖空前后的位移场变化。

    Args:
        x_max: 矩形长度，m。
        y_max: 矩形高度，m。
        nx: x 方向网格划分数。
        ny: y 方向网格划分数。
        ym: 原始杨氏模量，Pa。
        ym_weak: 弱化区杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        weak_x0 / weak_x1 / weak_y0 / weak_y1: 弱化区范围，m。
        load: 每个节点向下的集中力，N。
        tol: 共轭梯度求解器容差。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        x_max: label=矩形长度; unit=m; group=几何; range=0.1~100
        y_max: label=矩形高度; unit=m; group=几何; range=0.1~100
        nx: label=x 网格数; group=网格; range=5~400
        ny: label=y 网格数; group=网格; range=5~200
        ym: label=原始杨氏模量; unit=Pa; group=材料; style=log; range=1e5~1e12
        ym_weak: label=弱化区杨氏模量; unit=Pa; group=材料; style=log; range=1e4~1e12
        mu: label=泊松比; group=材料; range=0~0.49
        den: label=密度; unit=kg/m³; group=材料; range=100~10000
        thickness: label=厚度; unit=m; group=材料; range=0.01~10
        weak_x0: label=弱化区 x 起点; unit=m; group=弱化区; range=0~100
        weak_x1: label=弱化区 x 终点; unit=m; group=弱化区; range=0~100
        weak_y0: label=弱化区 y 起点; unit=m; group=弱化区; range=0~100
        weak_y1: label=弱化区 y 终点; unit=m; group=弱化区; range=0~100
        load: label=节点向下集中力; unit=N; group=载荷; style=log; range=1e-3~1e9
        tol: label=求解容差; group=求解; style=log; range=1e-30~1e-6

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if x_max <= 0 or y_max <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {x_max}, {y_max}')
    if nx < 2 or ny < 2:
        raise ValueError(f'网格数必须 >= 2，实际 {nx}, {ny}')
    if ym <= 0 or ym_weak <= 0 or den <= 0 or thickness <= 0:
        raise ValueError('材料参数必须为正')
    if not 0.0 <= mu < 0.5:
        raise ValueError(f'泊松比必须在 [0, 0.5)，实际 {mu}')
    if not 0.0 <= weak_x0 < weak_x1 <= x_max or not 0.0 <= weak_y0 < weak_y1 <= y_max:
        raise ValueError('弱化区范围不合法')
    if load < 0 or tol <= 0:
        raise ValueError(f'载荷不能为负、容差必须为正，实际 {load}, {tol}')

    nx, ny = int(nx), int(ny)

    # Mesh的face的自定义属性的ID
    fa_ym = 0    # 杨氏模量 [Pa]
    fa_mu = 1    # 泊松比 [无量纲]
    fa_den = 2   # 密度 [kg/m^3]
    fa_h = 3     # 厚度 [m]

    def build(ym_map):
        """按给定的杨氏模量函数建网格、组装、施加边界与载荷并求解."""
        mesh = layered_triangles(0.0, x_max, nx, 0.0, y_max, ny, as_mesh=True)
        for face in mesh.faces:
            face.set_attr(fa_ym, ym_map(face))
            face.set_attr(fa_mu, mu)
            face.set_attr(fa_den, den)
            face.set_attr(fa_h, thickness)
        face_stiffs = compute_face_stiff2(mesh, fa_E=fa_ym, fa_mu=fa_mu,
                                          fa_h=fa_h)
        model = FemAlg.create2(mesh=mesh, fa_den=fa_den, fa_h=fa_h,
                               face_stiffs=face_stiffs)
        # 边界条件：左右固定 x，底部固定 y
        for i in range(mesh.node_number):
            x, y = mesh.get_node(i).pos[0], mesh.get_node(i).pos[1]
            if x < 0.01 or x > x_max - 0.01:
                model.set_mass(i * 2, model.get_mass(i * 2) * 1.0e20)
                continue
            if y < 0.01:
                model.set_mass(i * 2 + 1, model.get_mass(i * 2 + 1) * 1.0e20)
                continue
        # 载荷：每个节点施加向下的集中力（沿用原案例）
        for i in range(mesh.node_number):
            f = model.get_p2f(i * 2 + 1)
            f.c -= load
        model.iterate(dt=1, solver=ConjugateGradientSolver(tolerance=tol))
        return mesh, model

    # 阶段1：原始状态
    mesh, model = build(lambda face: ym)
    vx1 = [model.get_pos(i * 2) for i in range(mesh.node_number)]
    vy1 = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]

    # 阶段2：中心弱化
    def ym_of(face):
        x, y, z = face.pos
        if weak_x0 < x < weak_x1 and weak_y0 < y < weak_y1:
            return ym_weak
        return ym

    mesh2, model2 = build(ym_of)
    vx2 = [model2.get_pos(i * 2) for i in range(mesh2.node_number)]
    vy2 = [model2.get_pos(i * 2 + 1) for i in range(mesh2.node_number)]

    if logger is not None:
        logger(f'{nx} × {ny} 网格，E = {ym:g} Pa，弱化区 '
               f'[{weak_x0:g}, {weak_x1:g}] × [{weak_y0:g}, {weak_y1:g}] m，'
               f'E_weak = {ym_weak:g} Pa。')

    def on_figure(fig):
        """绘制挖空前后位移场的变化量。"""
        dx = [vx2[i] - vx1[i] for i in range(len(vx1))]  # x方向位移变化
        dy = [vy2[i] - vy1[i] for i in range(len(vy1))]  # y方向位移变化
        args = [fig, add_tricontourf, vx2, vy2]
        kwds = dict(aspect='equal', xlabel='x/m', ylabel='y/m', nrows=2, ncols=1)
        add_axes2(*args, dx, cbar=dict(label='dx/m'), title='x位移变化', index=1, **kwds)
        add_axes2(*args, dy, cbar=dict(label='dy/m'), title='y位移变化', index=2, **kwds)
        fig.tight_layout()

    plot(on_figure, caption='位移场的变化量')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
