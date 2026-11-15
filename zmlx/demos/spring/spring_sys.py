# ** desc = '质点-弹簧系统模拟应力波传播：圆盘弹性体中心区域(r<0.2)弹簧初始拉伸1%模拟残余应力，外圈(r>0.48)节点固定'
# ** highlight = '#a6d854'
# ** has_option = True
# ** caption = '弹簧系统：残余应力波'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心区域弹簧预拉伸，外圈固定，看应力波如何传播'
#
# 【详细说明】
# 本案例使用弹簧系统（SpringSys）模拟应力波在圆盘形弹性体中的传播。
# 与基于有限元的方法（如wave_01.py）不同，本案例直接使用质点-弹簧模型：
#   1. 每个网格节点对应一个质点
#   2. 三角形网格的每条边对应一根弹簧
#   3. 通过add_spring和add_virtual_node构建弹性网络
#   4. 中心区域的弹簧初始长度拉伸，模拟残余应力
#   5. 外部区域的节点被固定（质量无穷大）
#   6. 每步施加一个速度衰减（阻尼）
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：fixed_r（固定边界半径）、
# stress_r / stretch（残余应力区与拉伸量）、damping（阻尼）、n_step（步数）。

from zmlx import *
from zmlx.data import mesh_c10000 as data


def create_model(triangles, x, y,
                 fixed_r=0.48, stress_r=0.2, stretch=1.01, k=1.0):
    """
    基于三角形网格创建弹簧系统模型。

    每个网格节点对应一个质点，每条三角形边对应一根弹簧。
    外部边界节点的质量设为无穷大以实现固定边界。
    中心区域的弹簧初始长度拉伸，模拟局部残余应力。

    Args:
        triangles: 三角形单元列表，每个单元由三个节点索引组成
        x: 所有节点的x坐标列表 [m]
        y: 所有节点的y坐标列表 [m]
        fixed_r: 固定边界半径，m（半径大于它的节点质量设为无穷大）。
        stress_r: 残余应力区半径，m。
        stretch: 残余应力区弹簧的初始长度倍数。
        k: 弹簧刚度。

    Returns:
        SpringSys: 构建好的弹簧系统模型
    """
    model = SpringSys()
    virtual_nodes = []
    for i in range(len(x)):
        # 边界附近质量设为无穷大（固定），内部质量设为1
        node = model.add_node(pos=(x[i], y[i], 0), vel=(0, 0, 0),
                              mass=1 if np.linalg.norm(
                                  [x[i], y[i]]) < fixed_r else 1.0e10,
                              force=(0, 0, 0))
        virtual_nodes.append(model.add_virtual_node(node=node))
    # 遍历每个三角形，在三条边上分别添加弹簧
    for tri in triangles:
        tri_x = (x[tri[0]] + x[tri[1]] + x[tri[2]]) / 3
        tri_y = (y[tri[0]] + y[tri[1]] + y[tri[2]]) / 3
        links = ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
        for link in links:
            x0, y0, x1, y1 = x[link[0]], y[link[0]], x[link[1]], y[link[1]]
            dist = np.linalg.norm(np.array([x0, y0]) - np.array([x1, y1]))
            spr = model.add_spring(
                virtual_nodes=[virtual_nodes[inode] for inode in link],
                len0=dist, k=k)
            # 中心区域的弹簧初始长度拉伸，模拟残余应力
            if np.linalg.norm([tri_x, tri_y]) < stress_r:
                spr.len0 *= stretch
    return model


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + 中心残余应力区 + 外圈固定边界.

    Args:
        options: 参数字典（至少含 ``stress_r`` / ``fixed_r`` / ``stretch``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        ax.add_patch(Circle((0, 0), float(options['fixed_r']), fill=False,
                            edgecolor='#4575b4', lw=2.0, linestyle='--'))
        ax.add_patch(Circle((0, 0), float(options['stress_r']),
                            facecolor='#e05555', edgecolor='none', alpha=0.5))
        ax.text(0, 0, f'预拉伸\n×{float(options["stretch"]):g}', ha='center',
                va='center', fontsize=9)
        ax.text(0, 0.53, '固定边界（质量→∞）', ha='center', va='bottom',
                fontsize=8, color='#4575b4')
        ax.text(0, -0.58, f'阻尼 {float(options["damping"]):g}，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.65)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出固定边界半径与残余应力区半径（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``fixed_r`` / ``stress_r`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        fr = float(options['fixed_r'])
        sr = float(options['stress_r'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if fr <= 0 or sr <= 0 or dt <= 0:
        return ''
    return (f'固定边界 r > {fr:g} m，残余应力区 r < {sr:g} m；'
            f'总推进 {dt * n:g}（{n} × {dt:g}）')


def main(fixed_r=0.48, stress_r=0.2, stretch=1.01, k=1.0,
         dt=0.1, n_step=500, damping=0.99, show_every=10, logger=print):
    """
    主函数：创建弹簧系统模型并执行动态松弛求解。

    Args:
        fixed_r: 固定边界半径，m。
        stress_r: 残余应力区半径，m。
        stretch: 残余应力区弹簧的初始长度倍数。
        k: 弹簧刚度。
        dt: 时间步长。
        n_step: 迭代步数。
        damping: 每步速度衰减因子（1 = 无阻尼）。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        fixed_r: label=固定边界半径; unit=m; group=几何; range=0.1~0.5
        stress_r: label=残余应力区半径; unit=m; group=几何; range=0.01~0.45
        stretch: label=初始拉伸倍数; group=物性; range=1~1.2
        k: label=弹簧刚度; group=物性; style=log; range=1e-3~1e3
        dt: label=时间步长; group=时间推进; style=log; range=1e-4~1
        n_step: label=迭代步数; group=时间推进; range=1~100000
        damping: label=速度衰减因子; group=时间推进; range=0.5~1
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if not 0.0 < fixed_r <= 0.5:
        raise ValueError(f'固定边界半径必须在 (0, 0.5]，实际 {fixed_r}')
    if stress_r <= 0:
        raise ValueError(f'残余应力区半径必须为正，实际 {stress_r}')
    if stretch < 1.0:
        raise ValueError(f'初始拉伸倍数必须 >= 1，实际 {stretch}')
    if k <= 0:
        raise ValueError(f'弹簧刚度必须为正，实际 {k}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')
    if not 0.0 < damping <= 1.0:
        raise ValueError(f'速度衰减因子必须在 (0, 1]，实际 {damping}')

    n_step, show_every = int(n_step), int(show_every)

    # 从预定义数据创建弹簧系统模型
    model = create_model(data.tri, data.x, data.y,
                         fixed_r=fixed_r, stress_r=stress_r,
                         stretch=stretch, k=k)
    if logger is not None:
        logger(f'{len(model.nodes)} 个质点，固定边界 r > {fixed_r:g} m，'
               f'残余应力区 r < {stress_r:g} m，推进 {n_step} 步。')

    # 保存初始节点位置（用于后续计算位移变化量）
    p0 = np.array([node.pos for node in model.nodes])

    solver = ConjugateGradientSolver(tolerance=1.0e-20)
    dynsys = DynSys()

    # 时间推进
    for i in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=i)
        # 将z方向自由度（索引2）的位置置零，保持二维平面运动
        model.modify_pos(2, 0, 0)
        model.iterate(dt=dt, solver=solver, dynsys=dynsys)
        # 每步速度衰减，模拟材料阻尼
        model.modify_vel(damping)
        if i % show_every == 0 or i == n_step - 1:
            if logger is not None:
                logger(f'step = {i}/{n_step}')
            # 计算每个节点的位移幅值并绘制云图
            dp = np.array([node.pos for node in model.nodes]) - p0
            tricontourf(x=data.x, y=data.y,
                        z=(dp[:, 0] ** 2 + dp[:, 1] ** 2) ** 0.5,
                        caption='位移场')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
