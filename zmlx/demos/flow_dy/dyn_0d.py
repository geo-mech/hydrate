# ** desc = '【底层写法】渗流动力学基础测试：两个单元格经一个面连接，压力差+流动惯性驱动流体往复震荡，验证惯性效应与压力波振荡'
# ** highlight = '#fc8d59'
# ** api = 'raw'
# ** legacy = "底层写法：惯性项暂无 tfc 封装（tfc.set_face 不碰 rate/inertia）"
#
# 本案例演示了渗流动力学（流动惯性）的核心概念：
# 使用两个单元格（Cell）通过一个面（Face）连接，模拟压力差驱动下流体的往复震荡。
# 模型考虑了流体的可压缩性（通过pore设置）和流动惯性（通过face的k、q、s属性），
# 展示了在没有外部持续驱动时，系统由于压力差和惯性效应产生的振荡行为。
# 这是理解和验证渗流动力学算法的基础测试案例，与传统的稳态渗流不同，
# 动力学模式能够捕捉到压力波传播和流体惯性的瞬态效应。

from zmlx import Seepage, add_axes2, add_items, gui, item, plot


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
        logger: 打印函数，传 None 则不打印。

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
