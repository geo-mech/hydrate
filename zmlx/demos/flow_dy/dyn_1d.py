# ** desc = '一维的模型，初始一端的压力比较高，计算此压力的传递和震荡过程'
# ** highlight = '#fc8d59'
# ** has_option = True
# ** caption = '一维压力波传递（1D）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左侧一段高压、右侧低压，看压力波如何传播并震荡'
#
# 本案例构建了一个一维（1D）渗流动力学模型：
# 沿一条直线排列30个单元格，左侧10个单元格初始压力较高（2.0），右侧20个单元格初始压力较低（1.0）。
# 模拟了在压力差驱动下，压力波从高压区间向低压区间传播和震荡的过程。
# 与传统的扩散方程不同，动力学模型考虑了惯性效应，因此压力传播过程中会出现震荡现象，
# 类似于弹性波在介质中的传播。这对于理解非稳态渗流、水击效应等物理现象具有重要意义。
# 通过绘制所有单元格的压力分布和所有面的流量分布，可以直观地观察压力波的传播和演化。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：n_cell（网格数）、
# n_high（左侧高压单元数）、p_high / p_low（初始压力）、cond（传导系数）、
# dt（时间步长）、n_step（步数）。

from zmlx import *


def set_cell(c: Seepage.Cell, p, v=1.0, dv=0.5):
    """
    设置单元格的孔隙属性和流体体积。

    Args:
        c: Seepage.Cell对象，待设置的单元格
        p: 初始压力值，用于计算初始流体体积
        v: 参考体积。
        dv: 压力变化 dp 对应的体积变化量。
    """
    c.set_pore(p=1, v=v, dp=1, dv=dv)
    c.fluid_number = 1                    # 单相流体
    c.get_fluid(0).vol = c.p2v(p)         # 根据初始压力计算流体体积


def draw_sketch(options):
    """画出**模型设置示意图**：一维链 + 左侧高压段.

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``n_high`` / ``p_high`` / ``p_low``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力波传播）')
        ax.axis('off')
        n = max(int(options['n_cell']), 2)
        n_high = max(0, min(int(options['n_high']), n))
        frac = n_high / n
        ax.add_patch(Rectangle((0.05, 0.4), 0.9, 0.2, facecolor='#dbe7f3',
                               edgecolor='gray'))
        if frac > 0:
            ax.add_patch(Rectangle((0.05, 0.4), 0.9 * frac, 0.2,
                                   facecolor='#f6c9c9', edgecolor='none'))
        ax.text(0.05 + 0.9 * frac / 2, 0.5, f'{n_high} 个\n{float(options["p_high"]):g}',
                ha='center', va='center', fontsize=9, color='#a03030')
        ax.text(0.05 + 0.9 * (frac + 1) / 2, 0.5, f'{n - n_high} 个\n{float(options["p_low"]):g}',
                ha='center', va='center', fontsize=9, color='#4575b4')
        ax.annotate('', xy=(0.92, 0.3), xytext=(0.08, 0.3),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(0.5, 0.22, '压力波向右传播并震荡', ha='center', va='top',
                fontsize=9, color='gray')
        ax.text(0.5, 0.1, f'{n} 个单元，dt = {float(options["dt"]):g}，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """给出总模拟时间与总单元数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n_cell = int(options['n_cell'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'{n_cell} 个单元、{n_cell - 1} 个连接面；'
            f'总模拟时间 {dt * n_step:g}（{n_step} 步 × {dt:g}）')


def main(n_cell=30, n_high=10,
         p_high=2.0, p_low=1.0,
         v=1.0, dv=0.5, cond=0.1, k=1.0, s=1.0,
         dt=0.1, n_step=2000, show_every=10, logger=print):
    """
    主函数：创建一维渗流模型，模拟压力波传播和震荡过程。

    Args:
        n_cell: 一维链的单元数。
        n_high: 左侧初始高压的单元数。
        p_high: 高压段初始压力。
        p_low: 低压段初始压力。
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
        n_cell: label=单元数; group=网格; range=3~500
        n_high: label=左侧高压单元数; group=初始条件; range=0~500
        p_high: label=高压段压力; group=初始条件
        p_low: label=低压段压力; group=初始条件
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
    if n_cell < 2:
        raise ValueError(f'单元数必须 >= 2，实际 {n_cell}')
    if not 0 <= n_high <= n_cell:
        raise ValueError(f'高压单元数必须在 [0, n_cell]，实际 {n_high}')
    if v <= 0 or dv <= 0:
        raise ValueError(f'孔隙参数必须为正，实际 {v}, {dv}')
    if cond <= 0 or k <= 0 or s <= 0:
        raise ValueError(f'连接面参数必须为正，实际 {cond}, {k}, {s}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'步长 / 步数 / 绘图间隔不合法，实际 {dt}, {n_step}, {show_every}')

    n_cell, n_high = int(n_cell), int(n_high)
    n_step, show_every = int(n_step), int(show_every)

    model = Seepage()                      # 创建渗流模型实例

    for idx in range(n_cell):              # 创建一维单元链
        # 左侧 n_high 个单元为高压，其余为低压
        set_cell(model.add_cell(), p_high if idx < n_high else p_low, v=v, dv=dv)

    for idx in range(1, model.cell_number):  # 相邻单元之间创建连接面
        f = model.add_face(idx - 1, idx)
        f.cond = cond

    ca_p = model.reg_cell_key('p')         # 压力
    fa_k = model.reg_face_key('k')         # 弹性系数
    fa_q = model.reg_face_key('q')         # 流量
    fa_s = model.reg_face_key('s')         # 惯性系数

    for f in model.faces:                  # 初始化动力学参数
        f.set_attr(fa_k, k)
        f.set_attr(fa_q, 0)
        f.set_attr(fa_s, s)

    def add_curves(fig):
        """绘图回调：压力分布和流量分布。"""
        add_axes2(fig, add_curve2, list(range(model.cell_number)), as_numpy(model).cells.pre,
                  nrows=2, ncols=1, index=1, xlabel='x', ylabel='pressure', title='pressure')
        add_axes2(fig, add_curve2, list(range(model.face_number)), as_numpy(model).faces.get_attr(fa_q),
                  nrows=2, ncols=1, index=2, xlabel='x', ylabel='flow rate', title='flow rate')

    if logger is not None:
        logger(f'{n_cell} 个单元，左侧 {n_high} 个高压（{p_high:g}），'
               f'其余 {p_low:g}；cond = {cond:g}，dt = {dt:g}，共 {n_step} 步。')

    for step in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=step)
        r = model.iterate(dt=dt, fa_s=fa_s, fa_q=fa_q, fa_k=fa_k, ca_p=ca_p)
        if step % show_every == 0 or step == n_step - 1:
            plot(add_curves, caption='当前状态', tight_layout=True)
            if logger is not None:
                logger(f'step = {step}/{n_step}, r = {r}')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
