# ** desc = '3m*1m的矩形区域：左侧固定，右侧受到面力作用(力的方向向左)。和上一个case的差异：设置较小的时间步长，计算动态的应力波传递的过程'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例与test_02.py模拟相同的物理问题（矩形弹性体，左侧固定，右侧受到向左的面力），
# 但采用不同的实现方式：使用zmlx.fem.xy模块的高级API（xy.create_dyn）来创建动力学模型，
# 避免了手动设置单元属性和计算刚度矩阵的步骤，使代码更加简洁。

from zmlx import gui, plot
from zmlx.fem import xy
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def main(x_max=3.0, y_max=1.0, nx=30, ny=10,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         load=1.0e3, load_dir='left',
         dt=1.0e-4, n_step=200, show_every=1, logger=print):
    """
    主函数：使用xy.create_dyn创建模型，施加边界条件和载荷、求解并可视化。

    Args:
        x_max: 矩形长度，m。
        y_max: 矩形高度，m。
        nx: x 方向网格划分数。
        ny: y 方向网格划分数。
        ym: 杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        load: 右侧边界的总载荷，N。
        load_dir: 载荷方向：'down' / 'up' / 'left' / 'right'。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if x_max <= 0 or y_max <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {x_max}, {y_max}')
    if nx < 2 or ny < 2:
        raise ValueError(f'网格数必须 >= 2，实际 {nx}, {ny}')
    if ym <= 0 or den <= 0 or thickness <= 0:
        raise ValueError('材料参数必须为正')
    if not 0.0 <= mu < 0.5:
        raise ValueError(f'泊松比必须在 [0, 0.5)，实际 {mu}')
    if load == 0:
        raise ValueError('载荷不能为 0')
    if load_dir not in ('down', 'up', 'left', 'right'):
        raise ValueError(f'载荷方向必须是 down/up/left/right，实际 {load_dir!r}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    nx, ny = int(nx), int(ny)
    sign = {'down': -1.0, 'up': 1.0, 'left': -1.0, 'right': 1.0}[load_dir]
    dof = 1 if load_dir in ('down', 'up') else 0

    # 生成结构化三角形网格
    mesh = layered_triangles(0.0, x_max, nx, 0.0, y_max, ny, as_mesh=True)

    # 获取面的数量，用于创建材料属性列表
    face_n = mesh.face_number

    # 使用xy.create_dyn高级API创建动力学系统（自动完成刚度计算与组装）
    model = xy.create_dyn(
        mesh=mesh, face_ym=[ym] * face_n, face_mu=[mu] * face_n,
        face_density=[den] * face_n,
        face_thickness=[thickness] * face_n
    )

    # 施加边界条件和载荷
    for i in range(mesh.node_number):
        x = mesh.get_node(i).pos[0]
        if x < 0.01:  # 左侧固定（质量放大）
            model.set_mass(i * 2, model.get_mass(i * 2) * 1.0e20)
            model.set_mass(i * 2 + 1, model.get_mass(i * 2 + 1) * 1.0e20)
        if x > x_max - 0.01:  # 右侧载荷
            f = model.get_p2f(i * 2 + dof)
            f.c += sign * load

    n_step, show_every = int(n_step), int(show_every)

    if logger is not None:
        logger(f'{nx} × {ny} 网格（{x_max:g} × {y_max:g} m），'
               f'E = {ym:g} Pa，右侧载荷 {load:g} N（{load_dir}）。')

    def on_figure(fig):
        """绘制位移场云图的回调函数。"""
        dx = [model.get_pos(i * 2) for i in range(mesh.node_number)]
        dy = [model.get_pos(i * 2 + 1) for i in range(mesh.node_number)]
        vx = [mesh.get_node(i).pos[0] for i in range(mesh.node_number)]
        vy = [mesh.get_node(i).pos[1] for i in range(mesh.node_number)]

        args = [fig, add_tricontourf, vx, vy]
        kwds = dict(aspect='equal', xlabel='x/m', ylabel='y/m', nrows=2, ncols=1)

        add_axes2(*args, dx, cbar=dict(label='dx/m'), title='x位移', index=1, **kwds)
        add_axes2(*args, dy, cbar=dict(label='dy/m'), title='y位移', index=2, **kwds)
        fig.tight_layout()

    for step in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=step)
        model.iterate(dt=dt)
        if step % show_every == 0 or step == n_step - 1:
            plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
