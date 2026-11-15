# ** desc = '二维有限元应力波传播：圆盘形网格中部带状区域施加相反初始速度(±1)，模拟拉伸/压缩波向两侧传播'
# ** highlight = '#fdae61'
# ** has_option = True
# ** caption = '有限元应力波（圆盘）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：圆盘中部速度冲击，看位移波向两侧传播'
#
# 【详细说明】
# 本案例演示了二维有限元方法模拟应力波传播的完整过程。
# 使用来自mesh_c10000数据集的圆盘形网格，在圆盘中部（x≈xx）的带状区域
# 施加相反的初始速度（左侧-v0、右侧+v0），模拟一个向两侧传播的拉伸/压缩波。
#
# 关键技术细节：
#   1. 使用预定义的圆盘形三角形网格（约10000个单元）
#   2. 初始条件为速度冲击，而非力载荷或位移载荷
#   3. 极小的固定时间步长（dt=1e-6），满足CFL条件
#   4. 使用共轭梯度隐式求解器，保证数值稳定性
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：冲击带范围、v0、
# 材料参数、dt / n_step。

from zmlx import *
from zmlx.data import mesh_c10000 as data
from zmlx.fem.compute_face_stiff2 import compute_face_stiff2
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def hint(options):
    """给出冲击带范围与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``xx`` / ``half_w`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        xx = float(options['xx'])
        hw = float(options['half_w'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冲击带 x ∈ [{xx - hw:.3g}, {xx + hw:.3g}] m；'
            f'总推进 {dt * n:.3g}（{n} × {dt:g}）')


def main(xx=0.16, half_w=0.05, y_half=0.3, v0=1.0,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         dt=1.0e-6, n_step=300, show_every=10, logger=print):
    """
    主函数：使用预定义圆盘网格，模拟初始速度冲击下的应力波传播。

    Args:
        xx: 冲击带中心 x 坐标，m。
        half_w: 冲击带 x 方向半宽，m。
        y_half: 冲击带 y 方向范围（|y| < y_half），m。
        v0: 初速度大小。
        ym: 杨氏模量，Pa。
        mu: 泊松比。
        den: 密度，kg/m³。
        thickness: 厚度，m。
        dt: 时间步长，s。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        xx: label=冲击带中心 x; unit=m; group=初始条件; range=-0.4~0.4
        half_w: label=冲击带半宽; unit=m; group=初始条件; range=0.005~0.2
        y_half: label=冲击带 y 半宽; unit=m; group=初始条件; range=0.01~0.5
        v0: label=初速度; group=初始条件; range=0~10
        ym: label=杨氏模量; unit=Pa; group=材料; style=log; range=1e5~1e12
        mu: label=泊松比; group=材料; range=0~0.49
        den: label=密度; unit=kg/m³; group=材料; range=100~10000
        thickness: label=厚度; unit=m; group=材料; range=0.01~10
        dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e-9~1e-3
        n_step: label=迭代步数; group=时间推进; range=1~100000
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if half_w <= 0 or y_half <= 0:
        raise ValueError(f'冲击带尺寸必须为正，实际 {half_w}, {y_half}')
    if v0 < 0:
        raise ValueError(f'初速度不能为负，实际 {v0}')
    if ym <= 0 or den <= 0 or thickness <= 0:
        raise ValueError('材料参数必须为正')
    if not 0.0 <= mu < 0.5:
        raise ValueError(f'泊松比必须在 [0, 0.5)，实际 {mu}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)

    # 从预定义数据加载圆盘形三角形网格（z=0平面）
    mesh = data.get_mesh3(z=0)
    assert isinstance(mesh, Mesh3)

    # Mesh的face的自定义属性的ID
    fa_ym = 0    # 杨氏模量 [Pa]
    fa_mu = 1    # 泊松比 [无量纲]
    fa_den = 2   # 密度 [kg/m^3]
    fa_h = 3     # 厚度 [m]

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
    assert isinstance(model, DynSys)

    # 保存初始节点坐标（用于后续计算位移变化量）
    x0 = np.array([node.pos[0] for node in mesh.nodes])
    y0 = np.array([node.pos[1] for node in mesh.nodes])

    # 在圆盘中部施加初始速度冲击
    for node in mesh.nodes:
        assert isinstance(node, Mesh3.Node)
        x, y = node.pos[:2]
        if xx - half_w < x < xx + half_w and -y_half < y < y_half:
            v = -v0 if x < xx else v0  # 左侧向左、右侧向右，形成拉伸
        else:
            v = 0
        model.set_vel(node.index * 2, v)  # 设置x方向初始速度

    # 创建共轭梯度求解器
    solver = ConjugateGradientSolver(tolerance=1.0e-20)

    def on_figure(fig):
        """绘制位移幅值云图的回调函数。"""
        x1 = np.array([model.get_pos(idx * 2) for idx in range(mesh.node_number)])
        y1 = np.array([model.get_pos(idx * 2 + 1) for idx in range(mesh.node_number)])
        dx = x1 - x0
        dy = y1 - y0
        dist = np.sqrt(dx ** 2 + dy ** 2)  # 位移幅值
        add_axes2(
            fig, add_tricontourf, x1, y1, dist,
            cbar=dict(label='disp/m'), title='位移',
            aspect='equal', xlabel='x/m', ylabel='y/m'
        )
        fig.tight_layout()

    if logger is not None:
        logger(f'{mesh.node_number} 个节点，冲击带 x = {xx:g} ± {half_w:g} m，'
               f'±{v0:g} 初速度，推进 {n_step} 步。')

    # 时间推进
    for i in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=i)
        model.iterate(dt=dt, solver=solver)  # 推进一个时间步
        if i % show_every == 0 or i == n_step - 1:
            if logger is not None:
                logger(f'step = {i}/{n_step}')
            plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
