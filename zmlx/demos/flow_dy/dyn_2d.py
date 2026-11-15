# ** desc = '二维的模型，初始左下角位置的压力比较高，模拟这个压力波扩散-震荡的过程'
# ** highlight = '#fc8d59'
# ** has_option = True
# ** caption = '二维压力波扩散（2D）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左下角圆形高压区向四周扩散，看压力波的环状传播与震荡'
#
# 本案例构建了一个二维（2D）渗流动力学模型：
# 在单位正方形区域（[0,1]x[0,1]）内创建均匀网格，中心偏左下位置附近
# 半径为 radius 的圆形区域内初始压力较高（p_high），其余区域初始压力较低（p_low）。
# 模拟了高压区向低压区的压力波扩散和震荡过程。
# 与一维模型相比，二维模型能够展示压力波在空间中的各向同性传播，
# 呈现出以高压区为中心的环状波前扩散特征。
# 通过等值线图实时展示压力场的空间分布，可以直观地观察压力波的传播、反射和震荡。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# p_high / p_low（初始压力）、cx / cy / radius（高压区位置与半径）、
# cond（传导系数）、dt（时间步长）、n_step（步数）。

from zmlx import *


def set_cell(c: Seepage.Cell, p, v=1.0, dv=0.5):
    """
    设置单元格的孔隙属性和流体体积。

    Args:
        c: Seepage.Cell对象，待设置的单元格
        p: 初始压力值，用于计算初始流体体积
        v: 参考体积。
        dv: 压力变化 dp 对应的体积变化量。

    Returns:
        Seepage.Cell对象，方便链式调用
    """
    c.set_pore(p=1, v=v, dp=1, dv=dv)
    c.fluid_number = 1                    # 单相流体
    c.get_fluid(0).vol = c.p2v(p)         # 根据初始压力计算流体体积
    return c                               # 返回单元格对象，便于链式调用


def draw_sketch(options):
    """画出**模型设置示意图**：单位正方形 + 左下角的圆形高压区.

    Args:
        options: 参数字典（至少含 ``cx`` / ``cy`` / ``radius`` / ``p_high`` / ``p_low``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力波扩散）')
        ax.axis('off')
        ax.add_patch(Rectangle((0, 0), 1, 1, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.5))
        cx, cy = float(options['cx']), float(options['cy'])
        r = float(options['radius'])
        if r > 0:
            ax.add_patch(Circle((cx, cy), r, facecolor='#f6c9c9',
                                edgecolor='#a03030', lw=1.0))
            ax.text(cx, cy, f'{float(options["p_high"]):g}', ha='center',
                    va='center', fontsize=10, color='#a03030')
        ax.text(0.95, 0.95, f'背景 {float(options["p_low"]):g}', ha='right',
                va='top', fontsize=9, color='#4575b4')
        ax.text(0.5, -0.06, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                            f'dt = {float(options["dt"]):g}，{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(-0.16, 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出高压区占面积比与总模拟时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``radius`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r < 0:
        return ''
    return (f'高压区占面积 {np.pi * r * r * 100:.1f}%；'
            f'总模拟时间 {dt * n_step:g}')


def main(jx=50, jy=50,
         p_high=2.0, p_low=1.0,
         cx=0.4, cy=0.4, radius=0.2,
         v=1.0, dv=0.5, cond=0.1, k=1.0, s=1.0,
         dt=0.1, n_step=200, show_every=5, logger=print):
    """
    主函数：创建二维渗流模型，模拟压力波扩散和震荡过程。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        p_high: 高压区初始压力。
        p_low: 背景初始压力。
        cx: 高压区中心 x（0~1）。
        cy: 高压区中心 y（0~1）。
        radius: 高压区半径（0~1）。
        v: 单元格参考体积。
        dv: 压力变化 dp 对应的体积变化量。
        cond: 连接面的传导系数。
        k: 连接面的弹性系数。
        s: 连接面的惯性系数。
        dt: 时间步长。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        p_high: label=高压区压力; group=初始条件
        p_low: label=背景压力; group=初始条件
        cx: label=高压区中心 x; group=初始条件; range=0~1
        cy: label=高压区中心 y; group=初始条件; range=0~1
        radius: label=高压区半径; group=初始条件; range=0~1
        v: label=单元参考体积; group=孔隙; range=0.01~1000
        dv: label=体积变化量; group=孔隙; range=1e-6~10
        cond: label=传导系数; group=连接面; style=log; range=1e-4~1e4
        k: label=弹性系数; group=连接面; style=log; range=1e-4~1e4
        s: label=惯性系数; group=连接面; style=log; range=1e-4~1e4
        dt: label=时间步长; group=时间推进; style=log; range=1e-4~10
        n_step: label=迭代步数; group=时间推进; range=1~100000
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if v <= 0 or dv <= 0:
        raise ValueError(f'孔隙参数必须为正，实际 {v}, {dv}')
    if cond <= 0 or k <= 0 or s <= 0:
        raise ValueError(f'连接面参数必须为正，实际 {cond}, {k}, {s}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    jx, jy = int(jx), int(jy)
    n_step, show_every = int(n_step), int(show_every)

    model = Seepage()                      # 创建渗流模型实例
    # 创建矩形网格：x和y方向从0到1均匀划分，z方向很薄（二维近似）
    mesh = create_cube(
        x=linspace(0, 1, jx + 1), y=linspace(0, 1, jy + 1), z=(-0.5, 0.5)
    )
    for c in mesh.cells:                   # 遍历网格中的所有单元格
        x, y, z = c.pos
        cell = model.add_cell()
        # 半径 radius 的圆形区域内设高压，其余区域设低压
        p = p_high if point_distance([x, y], [cx, cy]) < radius else p_low
        set_cell(cell, p, v=v, dv=dv)
        cell.pos = [x, y, z]

    for f in mesh.faces:                   # 遍历网格中的所有面（连接关系）
        model.add_face(f.cell_i0, f.cell_i1).cond = cond

    ca_p = model.reg_cell_key('p')         # 压力
    fa_k = model.reg_face_key('k')         # 弹性系数
    fa_q = model.reg_face_key('q')         # 流量
    fa_s = model.reg_face_key('s')         # 惯性系数

    for f in model.faces:                  # 初始化动力学参数
        f.set_attr(fa_k, k)
        f.set_attr(fa_q, 0)
        f.set_attr(fa_s, s)

    # 获取网格节点的x坐标矩阵和y坐标矩阵（用于绘图时的坐标映射）
    x = tfc.get_x(model, shape=[jx, jy])
    y = tfc.get_y(model, shape=[jx, jy])

    if logger is not None:
        logger(f'{jx} × {jy} 网格，高压区（{cx:g}, {cy:g}）r = {radius:g}，'
               f'cond = {cond:g}，dt = {dt:g}，共 {n_step} 步。')

    for step in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=step)
        r = model.iterate(dt=dt, fa_s=fa_s, fa_q=fa_q, fa_k=fa_k, ca_p=ca_p)
        if logger is not None and (step % show_every == 0 or step == n_step - 1):
            logger(f'step = {step}/{n_step}, r = {r}')
        if step % show_every == 0 or step == n_step - 1:
            # 绘制压力场的填充等值线图，展示压力波在二维空间中的扩散情况
            plot(add_axes2, add_contourf, x, y, tfc.get_p(model, shape=[jx, jy]),
                 xlabel='x', ylabel='y',
                 cbar=dict(label='Pressure', shrink=0.8), aspect='equal',
                 tight_layout=True, caption='流体压力'
                 )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
