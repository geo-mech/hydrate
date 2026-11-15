# ** desc = '渗流动力学基础测试：两个单元格经一个面连接，压力差+流动惯性驱动流体往复震荡，验证惯性效应与压力波振荡'
# ** highlight = '#fc8d59'
# ** has_option = True
# ** caption = '两单元惯性震荡（0D）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：两个单元 + 一个连接面，看压力差与惯性驱动的往复震荡'
#
# 本案例演示了渗流动力学（流动惯性）的核心概念：
# 使用两个单元格（Cell）通过一个面（Face）连接，模拟压力差驱动下流体的往复震荡。
# 模型考虑了流体的可压缩性（通过pore设置）和流动惯性（通过face的k、q、s属性），
# 展示了在没有外部持续驱动时，系统由于压力差和惯性效应产生的振荡行为。
# 这是理解和验证渗流动力学算法的基础测试案例，与传统的稳态渗流不同，
# 动力学模式能够捕捉到压力波传播和流体惯性的瞬态效应。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：p0 / p1（初始压力）、
# cond（传导系数）、k / s（弹性 / 惯性系数）、dt（时间步长）、n_step（步数）。

from zmlx import *


def set_cell(c: Seepage.Cell, p, v=1.0, dv=0.5):
    """
    设置单元格的孔隙属性和流体体积。

    Args:
        c: Seepage.Cell对象，待设置的单元格
        p: 初始压力值，用于通过压力-体积关系计算初始流体体积
        v: 参考体积。
        dv: 压力变化 dp 对应的体积变化量。
    """
    c.set_pore(p=1, v=v, dp=1, dv=dv)
    c.fluid_number = 1                    # 单相流体
    c.get_fluid(0).vol = c.p2v(p)         # 根据初始压力计算流体体积


def draw_sketch(options):
    """画出**模型设置示意图**：两个控制体 + 中间的连接面.

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1`` / ``cond`` / ``k`` / ``s``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看震荡曲线）')
        ax.axis('off')
        for x, label, p, color in ((0.12, 'cell 0', options['p0'], '#e05555'),
                                   (0.62, 'cell 1', options['p1'], '#4575b4')):
            ax.add_patch(Rectangle((x, 0.3), 0.24, 0.4, facecolor=color,
                                   edgecolor='none', alpha=0.8))
            ax.text(x + 0.12, 0.5, f'{label}\np = {float(p):g}',
                    ha='center', va='center', color='white', fontsize=10)
        ax.plot([0.5, 0.5], [0.3, 0.7], color='gray', lw=4)
        ax.text(0.5, 0.78,
                f'cond = {float(options["cond"]):g}\n'
                f'k = {float(options["k"]):g}，s = {float(options["s"]):g}',
                ha='center', va='bottom', fontsize=9)
        ax.text(0.5, 0.16, f'dt = {float(options["dt"]):g}，'
                           f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """给出两单元的初始压差（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p0 = float(options['p0'])
        p1 = float(options['p1'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'初始压差 |p1 - p0| = {abs(p1 - p0):g}；'
            f'总模拟时间 {float(options["dt"]) * int(options["n_step"]):g}')


def main(p0=1.0, p1=2.0,
         v=1.0, dv=0.5,
         cond=1.0, k=1.0, s=1.0,
         dt=0.1, n_step=200, show_every=10, logger=print):
    """
    主函数：创建两个单元格和一个连接面，模拟压力差驱动下的流体震荡过程。

    Args:
        p0: 单元格 0 的初始压力。
        p1: 单元格 1 的初始压力。
        v: 单元格参考体积。
        dv: 压力变化 dp 对应的体积变化量（可压缩性）。
        cond: 连接面的传导系数。
        k: 连接面的弹性系数。
        s: 连接面的惯性系数。
        dt: 时间步长。
        n_step: 迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        p0: label=单元0 初始压力; group=初始条件
        p1: label=单元1 初始压力; group=初始条件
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
    if v <= 0 or dv <= 0:
        raise ValueError(f'孔隙参数必须为正，实际 {v}, {dv}')
    if cond <= 0 or k <= 0 or s <= 0:
        raise ValueError(f'连接面参数必须为正，实际 {cond}, {k}, {s}')
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if n_step < 1 or show_every < 1:
        raise ValueError(f'步数 / 绘图间隔必须 >= 1，实际 {n_step}, {show_every}')

    n_step, show_every = int(n_step), int(show_every)

    model = Seepage()                      # 创建渗流模型实例

    set_cell(model.add_cell(), p0, v=v, dv=dv)   # 第一个单元格
    set_cell(model.add_cell(), p1, v=v, dv=dv)   # 第二个单元格
    f = model.add_face(0, 1)               # 连接两个单元格
    f.cond = cond                          # 导流系数

    ca_p = model.reg_cell_key('p')         # 压力
    fa_k = model.reg_face_key('k')         # 弹性系数
    fa_q = model.reg_face_key('q')         # 流量
    fa_s = model.reg_face_key('s')         # 惯性系数

    f.set_attr(fa_k, k)                    # 弹性系数
    f.set_attr(fa_q, 0)                    # 初始化流量为0
    f.set_attr(fa_s, s)                    # 惯性系数

    c0 = model.get_cell(0)
    c1 = model.get_cell(1)
    f = model.get_face(0)

    vt = []                                 # 时间步序列
    vq = []                                 # 流量序列
    p0s = []                                # 单元格0压力序列
    p1s = []                                # 单元格1压力序列

    def show(fig):
        """绘图回调：流量和压力随时间的变化曲线。"""
        xy1 = item('xy', vt, vq)                                            # 流量
        xy2 = item('xy', vt, p0s, label='p0')                                # 单元0压力
        xy3 = item('xy', vt, p1s, label='p1')                                # 单元1压力
        add_axes2(fig, add_items, xy1, nrows=2, ncols=1, index=1, xlabel='step', ylabel='q')
        add_axes2(fig, add_items, xy2, xy3, item('legend'), nrows=2, ncols=1, index=2, xlabel='step', ylabel='p')

    if logger is not None:
        logger(f'两单元震荡：p0 = {p0:g}，p1 = {p1:g}，cond = {cond:g}，'
               f'dt = {dt:g}，共 {n_step} 步。')

    for step in range(n_step):
        gui.break_point()
        gui.progress(label='计算进度', val_range=[0, n_step], value=step)
        r = model.iterate(dt=dt, fa_s=fa_s, fa_q=fa_q, fa_k=fa_k, ca_p=ca_p)
        vt.append(step)
        vq.append(f.get_attr(fa_q))
        p0s.append(c0.pre)
        p1s.append(c1.pre)
        if step % show_every == 0 or step == n_step - 1:
            plot(show, caption='当前状态', tight_layout=True)
            if logger is not None:
                logger(f'step = {step}, r = {r}')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
