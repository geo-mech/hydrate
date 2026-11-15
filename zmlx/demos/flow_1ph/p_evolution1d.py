# ** desc = '两端固定压力，计算不同时刻地压力的分布（计算结果为多条曲线）'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '一维压力演化曲线'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：一维柱体左端定压、右端定压，看压力分布如何随时间趋于稳态'
#
# 【物理问题描述】
# 本模型模拟一维达西渗流中压力随时间演化的过程。在长度为20m的一维柱体中，
# 左端固定压力2MPa，右端固定压力1MPa，初始时刻内部压力均为1MPa。
# 随着时间推移，压力从左向右逐渐传播，最终达到稳态线性分布。在10个不同时刻
# 记录压力分布，形成一组由初始到稳态的演化曲线族。
#
# 【建模技术要点】
# 1. 一维21个单元格：左端和右端为大体积边界Cell，中间19个为内部Cell
# 2. 使用model.iterate(dt=1e6)逐时间步推进
# 3. 使用tfc.get_p(model)获取所有单元格的压力值
# 4. 使用旧版plot/add_axes2/add_items/item API，在同一坐标轴上绘制多条不同
#    时刻的压力分布曲线，清晰展示压力场从不稳态到稳态的演化过程
# 5. 使用item('legend')添加图例
#
# 【可调参数】
# 全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
# 自动生成）。常用的是：n_cell（网格数）、p_left / p_right（两端压力）、
# perm（渗透率）、dt（时间步长）、n_step（记录的时刻数）。

from zmlx import *


def add_cell(model: Seepage, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    注意：此版本不显式设置位置，位置由后续的Face连接关系隐含确定。

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        v: 单元的体积，m3（设为极大值1e6可实现定压边界）
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 dv_ratio*v）。
        vis: 流体（水）的粘性，Pa·s。
    """
    c = model.add_cell()
    # 设置孔隙属性：参考压力1MPa，参考体积v，压力变化范围1MPa对应体积变化dv_ratio*v
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    # 根据当前压力计算流体体积
    c.get_fluid(0).vol = c.p2v(p)
    c.get_fluid(0).vis = vis


def add_face(model: Seepage, i0, i1, area, dist, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    显式传入dist参数计算传导系数。

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        i0: 第一个单元的索引
        i1: 第二个单元的索引
        area: 流动的横截面积，m2
        dist: 单元之间的距离，m
        perm: 渗透率，单位：m2
    """
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def draw_sketch(options):
    """画出**模型设置示意图**：一维柱体 + 两端定压边界 + 中间初始压力.

    只画模型长什么样（长度、网格数、两端压力），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``p_left`` / ``p_right`` / ``p_init``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力演化曲线）')
        ax.axis('off')

        n = max(int(options['n_cell']), 2)
        ax.add_patch(Rectangle((0, 0.4), 1.0, 0.2, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0.4), 0.06, 0.2, facecolor='#e05555',
                               edgecolor='none'))
        ax.add_patch(Rectangle((0.94, 0.4), 0.06, 0.2, facecolor='#4575b4',
                               edgecolor='none'))
        ax.text(0.03, 0.72, f'左端 {float(options["p_left"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#e05555')
        ax.text(0.97, 0.72, f'右端 {float(options["p_right"]) / 1e6:g} MPa',
                ha='center', va='bottom', fontsize=9, color='#4575b4')
        ax.text(0.5, 0.5, f'内部初始 {float(options["p_init"]) / 1e6:g} MPa\n'
                           f'{n} 个单元', ha='center', va='center', fontsize=9,
                color='#333333')
        ax.annotate('', xy=(0.9, 0.3), xytext=(0.1, 0.3),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(0.5, 0.24, '压力从左向右传播，最终趋于稳态', ha='center',
                va='top', fontsize=9, color='gray')
        ax.text(0.5, 0.1, f'总记录 {int(options["n_step"])} 个时刻，'
                           f'每步 dt = {float(options["dt"]):g} s',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(0, 0.95)

    return on_figure


def hint(options):
    """按当前参数估计压力扩散到稳态所需时间与当前推进的总时间.

    一维压力扩散的特征时间按 ``t ≈ L²·μ·c/K`` 估算，其中
    ``c = dv_ratio/1e6`` 是单位体积的孔隙压缩系数。只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``perm`` / ``vis`` / ``dv_ratio`` /
            ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    t_total = dt * n_step
    return (f'特征扩散时间 L²·μ·c/K ≈ {t_char:.2e} s（{t_char / 86400:.2f} 天）；'
            f'当前推进 {t_total:.2e} s（约 {t_total / t_char:.2f} 个特征时间）')


def main(length=20.0, n_cell=21,
         p_left=2.0e6, p_right=1.0e6, p_init=1.0e6,
         perm=1.0e-15, area=1.0, vis=1.0e-3,
         v_bound=1.0e6, v_inner=1.0, dv_ratio=0.1,
         dt=1.0e6, n_step=10, logger=print):
    """
    主函数：创建一维压力演化模型并求解。

    构建一维 ``n_cell`` 个网格的模型，两端定压（``p_left`` 和 ``p_right``），
    每步迭代 ``dt`` 秒，记录 ``n_step`` 个不同时刻的压力分布，
    绘制从初始到稳态的演化曲线族。

    Args:
        length: 一维柱体长度，m。
        n_cell: 网格数（含两端定压边界单元）。
        p_left: 左端固定压力，Pa。
        p_right: 右端固定压力，Pa。
        p_init: 内部单元初始压力，Pa。
        perm: 渗透率，m²。
        area: 流动横截面积，m²。
        vis: 流体（水）粘性，Pa·s。
        v_bound: 两端边界单元体积，m³（取极大值实现定压）。
        v_inner: 内部单元体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        dt: 每步迭代的时间步长，s。
        n_step: 记录的时刻数（= 迭代步数）。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        length: label=柱体长度; unit=m; group=网格; range=1~1000
        n_cell: label=网格数; unit=个; group=网格; range=3~500
        p_left: label=左端压力; unit=Pa; group=边界与初始; style=log; range=1e5~1e8
        p_right: label=右端压力; unit=Pa; group=边界与初始; style=log; range=1e5~1e8
        p_init: label=内部初始压力; unit=Pa; group=边界与初始; style=log; range=1e5~1e8
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        area: label=横截面积; unit=m²; group=物性; range=1e-4~1e4
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        v_bound: label=边界单元体积; unit=m³; group=体积; style=log; range=1~1e12
        v_inner: label=内部单元体积; unit=m³; group=体积; range=1e-6~1e6
        dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e-2~1e10
        n_step: label=记录时刻数; unit=个; group=时间推进; range=1~200

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if length <= 0:
        raise ValueError(f'柱体长度必须为正，实际 {length}')
    if n_cell < 3:
        raise ValueError(f'网格数必须 >= 3，实际 {n_cell}')
    for name, value in (('p_left', p_left), ('p_right', p_right), ('p_init', p_init)):
        if value <= 0:
            raise ValueError(f'{name} 必须为正，实际 {value}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if area <= 0:
        raise ValueError(f'横截面积必须为正，实际 {area}')
    if vis <= 0:
        raise ValueError(f'流体粘性必须为正，实际 {vis}')
    if v_bound <= 0 or v_inner <= 0:
        raise ValueError(f'单元体积必须为正，实际 {v_bound}, {v_inner}')
    if dv_ratio <= 0:
        raise ValueError(f'孔隙刚度系数必须为正，实际 {dv_ratio}')
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if n_step < 1:
        raise ValueError(f'记录时刻数必须 >= 1，实际 {n_step}')

    # 界面可能传来浮点整型，统一成 int
    n_cell, n_step = int(n_cell), int(n_step)

    model = Seepage()

    # 添加一列Cell。其中第一个和最后一个Cell的体积设置为极大值 (v_bound)，从而确保它的压力
    # 在流体流动的过程中，不会发生显著的变化.
    vx = linspace(0, length, n_cell)  # 位置数组
    for i in range(n_cell):
        if i == 0:
            add_cell(model, v=v_bound, p=p_left, dv_ratio=dv_ratio, vis=vis)
        elif i + 1 == n_cell:
            add_cell(model, v=v_bound, p=p_right, dv_ratio=dv_ratio, vis=vis)
        else:
            add_cell(model, v=v_inner, p=p_init, dv_ratio=dv_ratio, vis=vis)

    # 在Cell之间添加Face，连接相邻单元
    dist = length / (n_cell - 1)
    for idx in range(1, model.cell_number):
        add_face(model, idx - 1, idx, area=area, dist=dist, perm=perm)

    if logger is not None:
        logger(f'{n_cell} 个单元（长度 {length:g} m），左端 {p_left / 1e6:g} MPa，'
               f'右端 {p_right / 1e6:g} MPa，初始 {p_init / 1e6:g} MPa，'
               f'推进 {n_step} 步 × {time2str(dt)}。')

    items = []
    # 迭代n_step步，每步记录压力分布曲线
    for step in range(n_step):
        # 在当前时刻添加压力分布曲线（压力单位转换为MPa）
        items.append(item('xy', vx, tfc.get_p(model) / 1e6, label=f'step={step}'))
        # 执行一步渗流迭代
        model.iterate(dt=dt)

    # 在同一坐标图中绘制所有时刻的压力分布曲线
    plot(add_axes2, add_items, *items, item('legend'),
         xlabel="x/m", ylabel="p/MPa", title='Pressure',
         caption='压力分布', tight_layout=True)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
