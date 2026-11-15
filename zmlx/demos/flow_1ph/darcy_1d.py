# ** desc = '一维达西渗流：20 m 柱体左端 2MPa 右端 1MPa，稳态压力沿程线性分布，数值流量与达西定律理论解对比验证'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '一维达西渗流：压力分布'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：一维稳态压力分布，对比数值流量与达西定律理论解'
"""一维达西渗流：稳态压力分布 + 达西定律验证。

模型
----
长度 ``length`` 的一维多孔介质柱体，两端定压（``p_left`` / ``p_right``），按
``n_cell`` 个节点均匀离散；首尾单元体积取 ``v_bound``（远大于内部单元的
``v_inner``）以近似定压，内部单元初始压力取 ``p_right``。

先做一次隐式推进（``model.iterate``）到稳态并画压力沿程分布；再推进一步，由左端
边界单元的流体体积变化得到数值流量，与达西定律

    Q = area * perm * dp / (vis * length)

的理论值对比。

默认参数（20 m、dp = 1 MPa、perm = 1e-15 m²、area = 1 m²、vis = 1e-3 Pa·s、
dt = 1e8 s）下，一步输运体积的理论值为

    dv = area * perm * dp * dt / (vis * length) = 5 m³

数值解约 5.02 m³（第一步隐式推进尚未完全到稳态），两者相对误差约 0.3%。

参数界面：在「帮助 → 示例」里选 ``flow_1ph/darcy_1d`` → 「打开界面」；等价命令
``gui.show_demo_view('flow_1ph/darcy_1d.py')``。
"""

from zmlx import *


def add_cell(model: Seepage, x, v, p, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        v: 单元的体积，m3（设为极大值1e6可实现定压边界）
        p: 单元的压力，Pa
        vis: 流体的粘性系数，Pa.s（默认 1e-3，水）
    """
    c = model.add_cell()
    c.pos = [x, 0, 0]
    # 设置孔隙属性：参考压力1MPa，参考体积v，压力变化范围1MPa，对应体积变化0.1*v
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * 0.1)
    c.fluid_number = 1
    # 根据压力计算流体体积（使用孔隙压缩性关系）
    c.get_fluid(0).vol = c.p2v(p)
    c.get_fluid(0).vis = vis


def add_face(model: Seepage, i0, i1, area, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    根据两个单元之间的距离、流动横截面积和渗透率计算传导系数。
    传导系数公式：cond = area * perm / dist

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        i0: 第一个单元的索引
        i1: 第二个单元的索引
        area: 流动的横截面积，m2
        perm: 渗透率，单位：m2
    """
    dist = get_distance(model.get_cell(i0).pos, model.get_cell(i1).pos)
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def show_pressure(model: Seepage, *, press_scale=1e6, press_unit='MPa',
                  color='#4575b4'):
    """
    显示模型中所有Cell的压力分布

    将压力数据转换为MPa单位并绘制压力沿程分布曲线。

    Args:
        model: 渗流模型，Seepage类的对象
        press_scale: 纵轴换算系数（默认换算为 MPa）。
        press_unit: 纵轴单位标签。
        color: 曲线颜色。
    """
    x = as_numpy(model).cells.x
    p = as_numpy(model).cells.pre / press_scale
    fig.show(
        fig.axes2(
            fig.curve(x, p, color=color),
            xlabel='x / m', ylabel=f'p / {press_unit}',
            title='一维稳态压力分布',
        ),
        caption='压力分布'
    )


def _check_params(length, n_cell, p_left, p_right, perm, area, vis,
                  v_inner, v_bound, dt):
    """检查并规整数值参数（全部 SI），返回 ``(length, n_cell, ...)``.

    Raises:
        ValueError: 网格数不是 ≥ 2 的整数，或任一物理量不为正。
    """
    try:
        length, p_left, p_right, perm, area, vis, v_inner, v_bound, dt = (
            float(x) for x in (length, p_left, p_right, perm, area, vis,
                               v_inner, v_bound, dt))
        n_cell_int = int(n_cell)
    except (TypeError, ValueError):
        raise ValueError('参数必须是数字（n_cell 为整数）') from None
    if n_cell_int != n_cell or n_cell_int < 2:
        raise ValueError(f'n_cell 必须是 ≥ 2 的整数，当前是 {n_cell!r}')
    for name, value in (('length', length), ('p_left', p_left),
                        ('p_right', p_right), ('perm', perm), ('area', area),
                        ('vis', vis), ('v_inner', v_inner),
                        ('v_bound', v_bound), ('dt', dt)):
        if value <= 0:
            raise ValueError(f'{name} 必须大于 0，当前是 {value!r}')
    return length, n_cell_int, p_left, p_right, perm, area, vis, v_inner, v_bound, dt


def main(length=20.0, n_cell=21,
         p_left=2e6, p_right=1e6,
         perm=1.0e-15, area=1.0, vis=1.0e-3,
         v_inner=1.0, v_bound=1.0e6, dt=1.0e8,
         press_scale=1e6, press_unit='MPa', color='#4575b4',
         logger=print):
    """
    主函数：创建一维达西渗流模型并验证达西定律。

    按 ``n_cell`` 个节点均匀离散长度为 ``length`` 的柱体，两端定压（``p_left`` /
    ``p_right``）；先隐式推进一次到稳态并画压力分布，再推进一步，用左端边界单元的
    流体体积变化与达西定律理论值对比验证。

    **签名就是参数表**：参数名与默认值在这里定义，``logger`` 由参数界面自动跳过
    （可调用对象不进表单）。

    Args:
        length: 柱体长度，m。
        n_cell: 网格节点数（含两端，≥ 2）。
        p_left: 左端边界压力，Pa。
        p_right: 右端边界压力，Pa（也是内部单元的初始压力）。
        perm: 渗透率，m²。
        area: 横截面积，m²。
        vis: 流体粘性，Pa·s。
        v_inner: 内部单元体积，m³。
        v_bound: 边界单元体积，m³（取大值近似定压）。
        dt: 时间步长，s（推进两次，第二次用来计量流量）。
        press_scale: 纵轴换算系数（默认换算为 MPa）。
        press_unit: 纵轴单位标签。
        color: 压力曲线的颜色。
        logger: 打印函数；传 None 则不打印（参数界面就是这么调的）。

    Options:
        length: label=模型长度; unit=m; group=模型设置; range=1~1000
        n_cell: label=网格数; group=模型设置; range=2~201
        p_left: label=左端压力; unit=Pa; group=边界条件; range=1e4~2e7
        p_right: label=右端压力; unit=Pa; group=边界条件; range=1e4~2e7
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        area: label=横截面积; unit=m²; group=物性; range=0.01~100
        vis: label=流体粘度; unit=Pa·s; group=物性; style=log; range=1e-5~1
        v_inner: label=内部单元体积; unit=m³; group=数值设置; range=0.01~1e6
        v_bound: label=边界单元体积; unit=m³; group=数值设置; range=1~1e9
        dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e3~1e12
        press_scale: hide
        press_unit: hide
        color: hide

    Raises:
        ValueError: 参数不合法（网格数 < 2，或任一物理量不为正）。
    """
    length, n_cell, p_left, p_right, perm, area, vis, v_inner, v_bound, dt = \
        _check_params(length, n_cell, p_left, p_right, perm, area, vis,
                      v_inner, v_bound, dt)

    model = Seepage()

    # 添加一列Cell。其中第一个和最后一个Cell的体积设置为极大值 (v_bound)，从而确保它的
    # 压力在流体流动的过程中，不会发生显著的变化.
    xs = linspace(0, length, n_cell)
    for i, x in enumerate(xs):
        if i == 0:  # 左端边界：定压
            add_cell(model, x=x, v=v_bound, p=p_left, vis=vis)
        elif i == n_cell - 1:  # 右端边界：定压
            add_cell(model, x=x, v=v_bound, p=p_right, vis=vis)
        else:  # 内部单元格：体积 v_inner，初始压力取右端压力
            add_cell(model, x=x, v=v_inner, p=p_right, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for i in range(1, model.cell_number):
        add_face(model, i - 1, i, area=area, perm=perm)

    # 迭代到给定时间之后的状态（一次隐式迭代基本达到稳态）
    model.iterate(dt=dt)

    # 绘图：绘制压力分布
    show_pressure(model, press_scale=press_scale, press_unit=press_unit,
                  color=color)

    # 实际输运的流体的体积（通过对比两个时间步左端边界的流体体积变化计算流量）
    v0 = model.get_cell(0).fluid_vol
    model.iterate(dt=dt)
    v1 = model.get_cell(0).fluid_vol
    dv = abs(v1 - v0)

    # 按照达西定律计算，理论上输运的流体的体积为：
    # dv = area * perm * dp * dt / (length * vis)
    dp = abs(p_left - p_right)
    dv_theory = area * perm * dp * dt / (length * vis)

    if logger is not None:
        logger(f'输运的流体的体积为：{dv:.2f} m3')
        logger(f'根据达西定律计算，理论上输运的流体的体积为：{dv_theory:.2f} m3')
        if dv_theory > 0:
            logger(f'相对误差：{abs(dv - dv_theory) / dv_theory * 100:.2f}%')


def draw_sketch(options):
    """画出**模型设置示意图**：一维柱体 + 两端定压 + 几何 / 物性标注.

    只画模型长什么样，**不做任何计算** —— 参数界面打开时调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``length`` / ``n_cell`` / ``p_left`` /
            ``p_right`` / ``perm`` / ``area`` / ``vis``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        length = float(options['length'])
        n_cell = int(float(options['n_cell']))
        p_left = float(options['p_left'])
        p_right = float(options['p_right'])
        perm = float(options['perm'])
        area = float(options['area'])
        vis = float(options['vis'])

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力分布）')
        ax.axis('off')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

        # 柱体：左端 0.15 → 右端 0.85
        ax.add_patch(Rectangle((0.15, 0.38), 0.7, 0.24,
                               facecolor='#dbe9f6', edgecolor='#4575b4',
                               linewidth=1.5))

        # 网格线：太多就只画 20 条，避免糊成一片
        n_line = min(n_cell, 20)
        for i in range(1, n_line):
            x = 0.15 + 0.7 * i / n_line
            ax.plot([x, x], [0.38, 0.62], color='#4575b4', lw=0.5, alpha=0.5)

        # 两端定压（竖线 + 压力标注）
        for x, p, label, align, offset in (
                (0.15, p_left, '左端', 'right', -0.02),
                (0.85, p_right, '右端', 'left', 0.02)):
            ax.plot([x, x], [0.30, 0.70], color='#333333', lw=3)
            ax.text(x + offset, 0.76, f'{label}\np = {p / 1e6:g} MPa',
                    ha=align, va='bottom', fontsize=9)

        # 流动方向
        ax.annotate('', xy=(0.72, 0.50), xytext=(0.28, 0.50),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 2})
        ax.text(0.50, 0.52, 'Q', color='#e05555', ha='center', va='bottom')

        # 几何 / 物性标注（上标用 mathtext：中文默认字体没有 ² / ³ 字形）
        ax.text(0.50, 0.22,
                f'L = {length:g} m    n = {n_cell}\n'
                f'A = {area:g} ' + r'$\mathrm{m^2}$' + '    '
                f'K = {perm:g} ' + r'$\mathrm{m^2}$' + '    '
                r'$\mu$' + f' = {vis:g} Pa·s',
                ha='center', va='top', fontsize=9)

    return on_figure


def hint(options):
    """按当前参数给出**理论流量 / 每步输运体积**（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``p_left`` / ``p_right`` /
            ``perm`` / ``area`` / ``vis`` / ``dt`` / ``v_bound``）。

    Returns:
        str: 一行提示；参数缺项 / 无法转成数字 / 非正时返回空串。
    """
    try:
        length = float(options['length'])
        dp = abs(float(options['p_left']) - float(options['p_right']))
        perm = float(options['perm'])
        area = float(options['area'])
        vis = float(options['vis'])
        dt = float(options['dt'])
        v_bound = float(options['v_bound'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or perm <= 0 or area <= 0 or vis <= 0 or dt <= 0:
        return ''
    q = area * perm * dp / (vis * length)
    dv = q * dt
    text = (f'理论流量 Q ≈ {q:.3g} m³/s；'
            f'每步（dt = {dt:g} s）输运约 {dv:.3g} m³')
    if v_bound > 0 and dv > 0.01 * v_bound:
        text += f'；⚠️ 边界体积偏小（dv / v_bound ≈ {dv / v_bound:.1%}）'
    return text


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
