# ** desc = '3m*1m的矩形区域：左侧固定，右侧受到面力作用(力的方向向左)。和上一个case的差异：设置较小的时间步长，计算动态的应力波传递的过程'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例与test_02.py模拟相同的物理设置（左侧固定，右侧受到向左的力），
# 但采用动态求解策略：使用很小的固定时间步长，推进若干步，
# 从而捕捉应力波从右侧向左侧传播的瞬态过程。
#
# 与test_02.py的静态求解不同，动态求解能够展示弹性体中应力波传播的完整过程：
#   - 载荷在右侧边界突然施加时产生压缩波
#   - 压缩波沿x方向向左传播，到达固定边界后发生反射
#   - 通过观察不同时刻的位移场，可以直观理解波的传播和反射现象
#   1. 使用layered_triangles生成结构化三角形网格
#   2. 通过compute_face_stiff2计算每个单元的刚度矩阵
#   3. 使用FemAlg.create2组装全局刚度矩阵和质量矩阵
#   4. 通过放大节点质量实现固定位移边界条件
#   5. 通过修改节点力（p2f）施加外力荷载
#   6. 使用ConjugateGradientSolver一次性求解静态平衡

from zmlx import ConjugateGradientSolver, FemAlg, gui, plot
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def main(x_max=3.0, y_max=1.0, nx=30, ny=10,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         load=1.0e3, load_dir='left', tol=1.0e-20,
         dt=1.0e-4, n_step=200, show_every=1, logger=print):
    """
    主函数：创建网格、组装模型、施加边界条件和载荷、求解并可视化。

    Args:
        x_max: 矩形长度，m。
        y_max: 矩形高度，m。
        nx: x 方向网格划分数。
        ny: y 方向网格划分数。
        ym: 杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        load: 右侧边界的总载荷（集中力），N。
        load_dir: 载荷方向：'down' / 'up' / 'left' / 'right'。
        tol: 共轭梯度求解器容差。
        dt: 动态推进的时间步长，s。
        n_step: 总推进步数。
        show_every: 每隔多少步画一张图。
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
    if tol <= 0:
        raise ValueError(f'求解容差必须为正，实际 {tol}')
    if load_dir not in ('down', 'up', 'left', 'right'):
        raise ValueError(f'载荷方向必须是 down/up/left/right，实际 {load_dir!r}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    nx, ny = int(nx), int(ny)
    sign = {'down': -1.0, 'up': 1.0, 'left': -1.0, 'right': 1.0}[load_dir]
    dof = 1 if load_dir in ('down', 'up') else 0  # 1 = y 方向，0 = x 方向

    # 生成结构化三角形网格
    mesh = layered_triangles(0.0, x_max, nx, 0.0, y_max, ny, as_mesh=True)

    # Mesh的face的自定义属性的ID
    fa_ym = 0    # 杨氏模量 [Pa]
    fa_mu = 1    # 泊松比 [无量纲]
    fa_den = 2   # 密度 [kg/m^3]
    fa_h = 3     # 厚度 [m]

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

    # 施加边界条件和载荷
    for i in range(mesh.node_number):
        x = mesh.get_node(i).pos[0]
        if x < 0.01:  # 左侧所有 node：增大质量，固定位移
            model.set_mass(i * 2, model.get_mass(i * 2) * 1.0e20)
            model.set_mass(i * 2 + 1, model.get_mass(i * 2 + 1) * 1.0e20)
        if x > x_max - 0.01:  # 右侧所有 node：施加集中力
            f = model.get_p2f(i * 2 + dof)
            f.c += sign * load

    # 创建共轭梯度求解器（用于静态/动态隐式推进）
    solver = ConjugateGradientSolver(tolerance=tol)

    if logger is not None:
        logger(f'{nx} × {ny} 网格（{x_max:g} × {y_max:g} m），'
               f'E = {ym:g} Pa，右侧载荷 {load:g} N（{load_dir}）。')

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

    n_step, show_every = int(n_step), int(show_every)
    for step in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=step)
        model.iterate(dt=dt, solver=solver)
        if step % show_every == 0 or step == n_step - 1:
            plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
