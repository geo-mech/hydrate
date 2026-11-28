# ** desc = '对于2m*2m的区域，在中间的一个小矩形区域内，添加流体压力'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例是test_06.py的对应版本，模拟完全相同的物理问题
# （方形弹性体，中心区域施加流体压力），
# 但使用zmlx.fem.xy模块的高级API（xy.create_dyn）来实现。
#
# 对比test_06.py（低级API）和test_06b.py（高级API）可以看出：
#   1. 高级API（xy.create_dyn）将材料属性设置和系统组装合并为一行
#   2. 高级API不需要显式创建ConjugateGradientSolver
#   3. 载荷施加方式（alg_xy.add_face_pressure）在两种API中相同

from zmlx import Mesh3, gui, plot
from zmlx.fem import alg_xy, xy
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def main(x_max=1.0, y_max=1.0, nx=50, ny=60,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         zone=0.2, pressure=1.0e6, logger=print):
    """
    主函数：使用xy.create_dyn创建模型，模拟流体压力引起的变形。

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
        logger: 打印函数，传 None 则不打印。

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

    nx, ny = int(nx), int(ny)

    # 生成方形网格
    mesh = layered_triangles(-x_max, x_max, nx, -y_max, y_max, ny, as_mesh=True)
    assert isinstance(mesh, Mesh3)

    # 获取面的数量，用于创建材料属性列表
    face_n = mesh.face_number

    # 使用xy.create_dyn高级API创建动力学系统
    model = xy.create_dyn(
        mesh=mesh, face_ym=[ym] * face_n, face_mu=[mu] * face_n,
        face_density=[den] * face_n,
        face_thickness=[thickness] * face_n
    )

    # 在中心小区域的每个三角形面上施加流体压力
    for face in mesh.faces:
        assert isinstance(face, Mesh3.Face)
        x, y = face.pos[:2]
        if abs(x) < zone and abs(y) < zone:
            alg_xy.add_face_pressure(model, mesh, face.index,
                                     pressure=pressure, thick=thickness)

    # 执行静态求解（使用默认求解器）
    model.iterate(dt=1)

    if logger is not None:
        logger(f'{nx} × {ny} 网格（{2 * x_max:g} × {2 * y_max:g} m），'
               f'中心 |x|,|y| < {zone:g} m 受 {pressure:g} Pa。')

    def on_figure(fig):
        """绘制位移场云图的回调函数。"""
        dx = [model.get_pos(i * 2) for i in range(mesh.node_number)]
        dy = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]
        vx = [mesh.get_node(i).pos[0] for i in range(mesh.node_number)]
        vy = [mesh.get_node(i).pos[1] for i in range(mesh.node_number)]

        args = [fig, add_tricontourf, vx, vy]
        kwds = dict(aspect='equal', xlabel='x/m', ylabel='y/m', nrows=1, ncols=2)

        add_axes2(*args, dx, cbar=dict(label='dx/m'), title='x位移', index=1, **kwds)
        add_axes2(*args, dy, cbar=dict(label='dy/m'), title='y位移', index=2, **kwds)

    plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
