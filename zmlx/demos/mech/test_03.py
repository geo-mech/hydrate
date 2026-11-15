# ** desc = '3m*1m的矩形区域：左侧固定，右侧受到面力作用(力的方向向左)。和上一个case的差异：设置较小的时间步长，计算动态的应力波传递的过程'
# ** highlight = '#fdae61'
# ** has_option = True
# ** caption = '有限元动态：应力波传播'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：小步长动态推进，看应力波从右侧向固定端传播与反射'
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
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：尺寸 / 网格 / 材料 /
# 载荷（load、load_dir）以及求解容差。

from zmlx import *
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.meshes.triangle import layered_triangles
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def draw_sketch(options):
    """画出**模型设置示意图**：矩形 + 左侧固定 + 右侧载荷.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``load`` / ``load_dir``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        x_max, y_max = float(options['x_max']), float(options['y_max'])
        ax.add_patch(Rectangle((0, 0), x_max, y_max, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        ax.plot([0, 0], [0, y_max], color='#4575b4', lw=4)
        ax.text(0, y_max * 1.04, '左侧固定', ha='left', va='bottom',
                fontsize=9, color='#4575b4')
        direction = str(options['load_dir'])
        dx, dy = {'down': (0, -1), 'up': (0, 1),
                  'left': (-1, 0), 'right': (1, 0)}.get(direction, (0, -1))
        ax.annotate('', xy=(x_max + dx * x_max * 0.1, y_max / 2 + dy * y_max * 0.3),
                    xytext=(x_max, y_max / 2),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 2})
        ax.text(x_max, y_max * 1.04, f'载荷 {float(options["load"]):g} N',
                ha='right', va='bottom', fontsize=9, color='#e05555')
        ax.text(x_max / 2, -y_max * 0.12,
                f'{x_max:g} m × {y_max:g} m；{int(options["nx"])} × {int(options["ny"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.12, x_max * 1.2)
        ax.set_ylim(-y_max * 0.3, y_max * 1.2)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格尺寸与载荷方向（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``nx`` / ``ny`` /
            ``load`` / ``load_dir``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        y_max = float(options['y_max'])
        nx = int(options['nx'])
        ny = int(options['ny'])
        load = float(options['load'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or y_max <= 0 or nx <= 0 or ny <= 0:
        return ''
    return (f'单元尺寸约 {x_max / nx:.3g} × {y_max / ny:.3g} m；'
            f'右侧总载荷 {load:g} N（方向 {options["load_dir"]}）')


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
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        x_max: label=矩形长度; unit=m; group=几何; range=0.1~100
        y_max: label=矩形高度; unit=m; group=几何; range=0.1~100
        nx: label=x 网格数; group=网格; range=2~300
        ny: label=y 网格数; group=网格; range=2~300
        ym: label=杨氏模量; unit=Pa; group=材料; style=log; range=1e5~1e12
        mu: label=泊松比; group=材料; range=0~0.49
        den: label=密度; unit=kg/m³; group=材料; range=100~10000
        thickness: label=厚度; unit=m; group=材料; range=0.01~10
        load: label=右侧载荷; unit=N; group=载荷; style=log; range=1~1e9
        load_dir: label=载荷方向; group=载荷
        tol: label=求解容差; group=求解; style=log; range=1e-30~1e-6
        dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e-8~1
        n_step: label=总步数; group=时间推进; range=1~100000
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~1000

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
