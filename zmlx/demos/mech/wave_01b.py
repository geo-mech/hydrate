# ** desc = '与wave_01相同物理问题（圆盘中部速度冲击产生应力波），改用zmlx.fem.xy高级API实现，对比两种API的建模差异'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例是wave_01.py的对应版本，模拟完全相同的物理问题
# （圆盘形网格，中部初始速度冲击，应力波传播），
# 但使用zmlx.fem.xy模块的高级API（xy.create_dyn）来实现。
#
# 对比wave_01.py和wave_01b.py可以看出：
#   1. 高级API（xy.create_dyn）大幅简化了建模代码
#   2. 高级API不需要显式创建ConjugateGradientSolver
#   3. 初始条件的施加方式在两种API中相同

from zmlx import DynSys, Mesh3, gui, np, plot
from zmlx.data import mesh_c10000 as data
from zmlx.fem import xy
from zmlx.plt import add_tricontourf
from zmlx.plt.on_figure import add_axes2


def main(xx=0.16, half_w=0.05, y_half=0.3, v0=1.0,
         ym=1.0e9, mu=0.2, den=1000.0, thickness=1.0,
         dt=1.0e-6, n_step=300, show_every=10, logger=print):
    """
    主函数：使用xy.create_dyn创建模型，模拟初始速度冲击下的应力波传播。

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
        logger: 打印函数，传 None 则不打印。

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

    # 获取面的数量，用于创建材料属性列表
    face_n = mesh.face_number

    # 使用xy.create_dyn高级API创建动力学系统
    model = xy.create_dyn(
        mesh=mesh, face_ym=[ym] * face_n, face_mu=[mu] * face_n,
        face_density=[den] * face_n,
        face_thickness=[thickness] * face_n
    )
    assert isinstance(model, DynSys)

    # 保存初始节点坐标（用于后续可视化）
    x0 = np.array([node.pos[0] for node in mesh.nodes])
    y0 = np.array([node.pos[1] for node in mesh.nodes])

    # 在圆盘中部施加初始速度冲击
    for node in mesh.nodes:
        assert isinstance(node, Mesh3.Node)
        x, y = node.pos[:2]
        if xx - half_w < x < xx + half_w and -y_half < y < y_half:
            v = -v0 if x < xx else v0
        else:
            v = 0
        model.set_vel(node.index * 2, v)  # 设置x方向初始速度

    def on_figure(fig):
        """绘制位移幅值云图的回调函数。"""
        dx = np.array([model.get_pos(i * 2) for i in range(mesh.node_number)])
        dy = np.array([model.get_pos(i * 2 + 1) for i in range(mesh.node_number)])
        dist = np.sqrt(dx ** 2 + dy ** 2)  # 位移幅值
        add_axes2(
            fig, add_tricontourf, x0, y0, dist,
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
        model.iterate(dt=dt)  # 使用默认求解器
        if i % show_every == 0 or i == n_step - 1:
            if logger is not None:
                logger(f'step = {i}/{n_step}')
            plot(on_figure, caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
