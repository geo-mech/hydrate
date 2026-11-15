# ** desc = '质点-弹簧系统模拟应力波传播：圆盘中部带状区域施加相反初始速度(±1)，产生向两侧传播的弹性波'
# ** highlight = '#a6d854'
# ** has_option = True
# ** caption = '弹簧系统：平面波（速度冲击）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中部带状区域左右反向初速度，看平面波向两侧传播'
#
# 【详细说明】
# 本案例使用弹簧系统（SpringSys）模拟应力波传播，初始条件为速度冲击。
# 在圆盘中部（x≈x0）的带状区域施加相反的初始速度（左侧-v0、右侧+v0），
# 模拟一个向两侧传播的弹性波。与mech/wave_01.py的物理问题相同，
# 但采用弹簧系统而非有限元方法实现。
#
# 与spring/spring_sys.py的区别：
#   - 无固定边界（所有节点质量为1）
#   - 初始条件为速度冲击，而非初始应力
#   - 不施加速度阻尼，模拟无阻尼波传播
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：x0 / half_w / y_half
# （速度冲击带的范围）、v0（初速度）、n_step（步数）。

from zmlx import *
from zmlx.data import mesh_c10000 as data


def create_model(triangles, x, y,
                 x0=0.16, half_w=0.05, y_half=0.3, v0=1.0, k=1.0):
    """
    创建弹簧系统模型，施加初始速度冲击。

    Args:
        triangles: 三角形单元列表，每个单元由三个节点索引组成
        x: 所有节点的x坐标列表 [m]
        y: 所有节点的y坐标列表 [m]
        x0: 速度冲击带的中心 x 坐标，m。
        half_w: 冲击带在 x 方向的半宽，m。
        y_half: 冲击带在 y 方向的范围（|y| < y_half），m。
        v0: 初速度大小。
        k: 弹簧刚度。

    Returns:
        SpringSys: 构建好的弹簧系统模型（带初始速度）
    """
    model = SpringSys()
    virtual_nodes = []
    # 添加节点并施加初始速度
    for i in range(len(x)):
        # 在带状区域施加相反方向的速度
        if x0 - half_w < x[i] < x0 + half_w and -y_half < y[i] < y_half:
            v = -v0 if x[i] < x0 else v0  # 左侧向左、右侧向右
        else:
            v = 0  # 其他区域初始速度为零
        node = model.add_node(
            pos=(x[i], y[i], 0),
            vel=(v, 0, 0),  # 仅x方向有初始速度
            mass=1,          # 所有节点质量均为1（无固定边界）
            force=(0, 0, 0))
        virtual_nodes.append(model.add_virtual_node(node=node))
    # 在每条三角形边上添加弹簧
    for tri in triangles:
        links = ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
        for link in links:
            x0_, y0_, x1_, y1_ = x[link[0]], y[link[0]], x[link[1]], y[link[1]]
            dist = np.linalg.norm(np.array([x0_, y0_]) - np.array([x1_, y1_]))
            model.add_spring(
                virtual_nodes=[virtual_nodes[inode] for inode in link],
                len0=dist, k=k)  # 初始长度等于节点距离
    return model


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + 中部的速度冲击带.

    Args:
        options: 参数字典（至少含 ``x0`` / ``half_w`` / ``y_half`` / ``v0``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        x0, hw, yh = (float(options['x0']), float(options['half_w']),
                      float(options['y_half']))
        ax.add_patch(Rectangle((x0 - hw, -yh), 2 * hw, 2 * yh,
                               facecolor='#e8d5f0', edgecolor='#542788',
                               lw=1.0))
        ax.annotate('', xy=(x0 - hw - 0.08, 0), xytext=(x0, 0),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 1.5})
        ax.annotate('', xy=(x0 + hw + 0.08, 0), xytext=(x0, 0),
                    arrowprops={'arrowstyle': '->', 'color': '#4575b4', 'lw': 1.5})
        ax.text(x0, 0.05, f'±{float(options["v0"]):g}', ha='center',
                va='bottom', fontsize=9)
        ax.text(0, -0.58, f'{int(options["n_step"])} 步，dt = {float(options["dt"]):g}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出冲击带范围与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x0`` / ``half_w`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x0 = float(options['x0'])
        hw = float(options['half_w'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冲击带 x ∈ [{x0 - hw:.3g}, {x0 + hw:.3g}] m，左右反向；'
            f'总推进 {dt * n:g}（{n} × {dt:g}）')


def main(x0=0.16, half_w=0.05, y_half=0.3, v0=1.0, k=1.0,
         dt=0.1, n_step=300, show_every=10, logger=print):
    """
    主函数：创建弹簧系统模型并执行无阻尼波传播模拟。

    Args:
        x0: 速度冲击带中心 x，m。
        half_w: 冲击带 x 方向半宽，m。
        y_half: 冲击带 y 方向范围，m。
        v0: 初速度大小。
        k: 弹簧刚度。
        dt: 时间步长。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        x0: label=冲击带中心 x; unit=m; group=初始条件; range=-0.4~0.4
        half_w: label=冲击带半宽; unit=m; group=初始条件; range=0.005~0.2
        y_half: label=冲击带 y 半宽; unit=m; group=初始条件; range=0.01~0.5
        v0: label=初速度; group=初始条件; range=0~10
        k: label=弹簧刚度; group=物性; style=log; range=1e-3~1e3
        dt: label=时间步长; group=时间推进; style=log; range=1e-4~1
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
    if k <= 0:
        raise ValueError(f'弹簧刚度必须为正，实际 {k}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)

    model = create_model(data.tri, data.x, data.y,
                         x0=x0, half_w=half_w, y_half=y_half, v0=v0, k=k)
    if logger is not None:
        logger(f'{len(model.nodes)} 个质点，冲击带 x = {x0:g} ± {half_w:g} m，'
               f'±{v0:g} 初速度，推进 {n_step} 步。')

    # 保存初始节点位置
    p0 = np.array([node.pos for node in model.nodes])

    solver = ConjugateGradientSolver(tolerance=1.0e-20)
    dynsys = DynSys()

    # 时间推进
    for i in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=i)
        # 将z方向自由度置零，保持二维平面运动
        model.modify_pos(2, 0, 0)
        # 执行一个时间步的求解（不施加速度阻尼）
        model.iterate(dt=dt, solver=solver, dynsys=dynsys)
        if i % show_every == 0 or i == n_step - 1:
            if logger is not None:
                logger(f'step = {i}/{n_step}')
            # 计算位移幅值并绘制云图
            dp = np.array([node.pos for node in model.nodes]) - p0
            tricontourf(
                x=data.x, y=data.y,
                z=(dp[:, 0] ** 2 + dp[:, 1] ** 2) ** 0.5,
                caption='位移场', tight_layout=True
            )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
