# ** desc = '【底层写法】一维的模型，初始一端的压力比较高，计算此压力的传递和震荡过程'
# ** highlight = '#fc8d59'
# ** api = 'raw'
# ** legacy = "底层写法：惯性项暂无 tfc 封装（tfc.set_face 不碰 rate/inertia）"
#
# 本案例构建了一个一维（1D）渗流动力学模型：
# 沿一条直线排列30个单元格，左侧10个单元格初始压力较高（2.0），右侧20个单元格初始压力较低（1.0）。
# 模拟了在压力差驱动下，压力波从高压区间向低压区间传播和震荡的过程。
# 与传统的扩散方程不同，动力学模型考虑了惯性效应，因此压力传播过程中会出现震荡现象，
# 类似于弹性波在介质中的传播。这对于理解非稳态渗流、水击效应等物理现象具有重要意义。
# 通过绘制所有单元格的压力分布和所有面的流量分布，可以直观地观察压力波的传播和演化。

from zmlx import Seepage, add_axes2, add_curve2, as_numpy, gui, plot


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
        logger: 打印函数，传 None 则不打印。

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
