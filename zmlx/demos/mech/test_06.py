# ** desc = '对于2m*2m的区域，在中间的一个小矩形区域内，添加流体压力'
# ** highlight = '#fdae61'
# ** has_option = True
# ** caption = '有限元：中心流体压力'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心小区域施加流体压力，看弹性体膨胀变形'
#
# 【详细说明】
# 本案例模拟一个方形弹性体，在中心一个小区域（|x|、|y| < zone）内
# 施加流体压力，计算弹性体的变形响应。
#
# 该问题模拟了水力压裂或流体注入导致地层膨胀的物理过程：
#   - 中心区域的流体压力使单元面受到法向压力
#   - 弹性体在内部压力作用下发生膨胀变形
#   - 通过alg_xy.add_face_pressure在三角形面上施加压力载荷
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：尺寸 / 网格 / 材料 /
# 压力区范围与压力值。

from zmlx import *
from zmlx.fem import alg_xy
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def hint(options):
    """给出网格尺寸与加压区占比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``nx`` / ``zone`` / ``pressure``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        nx = int(options['nx'])
        zone = float(options['zone'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or nx <= 0 or zone <= 0:
        return ''
    return (f'单元尺寸约 {2 * x_max / nx:.3g} m；加压区 |x|,|y| < {zone:g} m，'
            f'压力 {float(options["pressure"]):g} Pa')


def main(x_max=1.0, y_max=1.0, nx=50, ny=60,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         zone=0.2, pressure=1.0e6, tol=1.0e-30, logger=print):
    """
    主函数：模拟在方形弹性体中心区域施加流体压力引起的变形。

    Args:
        x_max: 半宽（x ∈ [-x_max, x_max]），m。
        y_max: 半高（y ∈ [-y_max, y_max]），m。
        nx: x 方向网格划分数。
        ny: y 方向网格划分数。
        ym: 杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        zone: 加压区半宽（|x|、|y| < zone），m。
        pressure: 流体压力，Pa。
        tol: 共轭梯度求解器容差。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        x_max: label=半宽 x; unit=m; group=几何; range=0.05~50
        y_max: label=半高 y; unit=m; group=几何; range=0.05~50
        nx: label=x 网格数; group=网格; range=5~300
        ny: label=y 网格数; group=网格; range=5~300
        ym: label=杨氏模量; unit=Pa; group=材料; style=log; range=1e5~1e12
        mu: label=泊松比; group=材料; range=0~0.49
        den: label=密度; unit=kg/m³; group=材料; range=100~10000
        thickness: label=厚度; unit=m; group=材料; range=0.01~10
        zone: label=加压区半宽; unit=m; group=载荷; range=0.01~50
        pressure: label=流体压力; unit=Pa; group=载荷; style=log; range=1~1e9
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
    if zone <= 0:
        raise ValueError(f'加压区半宽必须为正，实际 {zone}')
    if tol <= 0:
        raise ValueError(f'求解容差必须为正，实际 {tol}')

    nx, ny = int(nx), int(ny)

    # Mesh的face的自定义属性的ID
    fa_ym = 0    # 杨氏模量 [Pa]
    fa_mu = 1    # 泊松比 [无量纲]
    fa_den = 2   # 密度 [kg/m^3]
    fa_h = 3     # 厚度 [m]

    # 生成方形网格
    mesh = layered_triangles(-x_max, x_max, nx, -y_max, y_max, ny, as_mesh=True)
    assert isinstance(mesh, Mesh3)

    # 设置所有单元的材料属性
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

    # 在中心小区域的每个三角形面上施加流体压力
    for face in mesh.faces:
        assert isinstance(face, Mesh3.Face)
        x, y = face.pos[:2]
        if abs(x) < zone and abs(y) < zone:
            # 在三角形面上施加均匀压力，转换为等效节点力
            alg_xy.add_face_pressure(model, mesh, face.index,
                                     pressure=pressure, thick=thickness)

    # 执行静态求解
    solver = ConjugateGradientSolver(tolerance=tol)
    model.iterate(dt=1, solver=solver)

    if logger is not None:
        logger(f'{nx} × {ny} 网格（{2 * x_max:g} × {2 * y_max:g} m），'
               f'中心 |x|,|y| < {zone:g} m 受 {pressure:g} Pa。')

    def on_figure(fig):
        """绘制位移场云图的回调函数。"""
        vx = [model.get_pos(i * 2) for i in range(mesh.node_number)]
        vy = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]
        dx = [vx[i] - mesh.get_node(i).pos[0] for i in range(mesh.node_number)]
        dy = [vy[i] - mesh.get_node(i).pos[1] for i in range(mesh.node_number)]

        args = [fig, add_tricontourf, vx, vy]
        kwds = dict(aspect='equal', xlabel='x/m', ylabel='y/m', nrows=1, ncols=2)

        add_axes2(*args, dx, cbar=dict(label='dx/m'), title='x位移', index=1, **kwds)
        add_axes2(*args, dy, cbar=dict(label='dy/m'), title='y位移', index=2, **kwds)

    plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
