# ** desc = '一注一采与压降漏斗：注水井（左）3 MPa、生产井（右）1 MPa，初始/边界 2 MPa，压力场呈现注水井周围的高压隆起与生产井周围的压降漏斗；储层地质力学，教学，第二讲'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '一注一采与压降漏斗'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左注（3 MPa）右采（1 MPa），初始/边界 2 MPa，看压力场与压降漏斗'
#
# 【物理问题描述】
# 本模型模拟一注一采：40x40 的二维区域中，四周边界（也是初始压力）固定 2 MPa，
# 左侧注水井 3 MPa、右侧生产井 1 MPa。注水井周围压力升高、生产井周围形成压降
# 漏斗，二者叠加形成压力场 —— 这是储层模拟最基本的一张图。
#
# 【建模技术要点】
# 1. 与 pressure.py 类似，但有两个定压井：一个注水（高压）、一个生产（低压）
# 2. 通过体积极大（1e6）的 Cell 实现定压边界（以及定压井）
# 3. 使用 model.iterate（而非 tfc.iterate_flow）进行迭代
# 4. 使用 calc_recommended_dt 自动推荐下一步长
# 5. 用二维填充等值线（contourf）画压力场，颜色映射 RdYlBu_r（蓝→白→黄→红）
# 6. 绘图直接用 zmlx.ui.plot 的 kernel 方式，不再走 add_axes3/add_items/item
#
# 【可调参数】
# 全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
# 自动生成）。常用的是：jx / jy（网格）、p_bound（边界/初始压力）、p_well1（注水井）、
# p_well2（生产井）、well1_x / well1_y / well2_x / well2_y（两口井的相对位置）、
# perm、dt、step_max。
#
# Modified by DeepSeek, 2026-11-15: 井底压力拆成 p_well1（注水，默认 3 MPa）/
# p_well2（生产，默认 1 MPa）；默认井位改为左右对称（y=0.5）；初始/边界 2 MPa。
# Modified by DeepSeek, 2026-11-15: 绘图改为二维填充等值线（contourf + RdYlBu_r），
# 不再使用 pressure_items / add_axes3。
# Modified by DeepSeek, 2026-11-15: 推荐步长改用 calc_recommended_dt，迭代参数改用
# cfl，去掉 get_recommended_dt / dv_rela 的弃用警告。

from zmlx import *


def set_cell(c: Seepage.CellData, x, y, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 dv_ratio*v）。
        vis: 流体（水）的粘性，Pa·s。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    # 设置孔隙属性
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    # 根据当前压力计算流体体积
    c.get_fluid(0).vol = c.p2v(p)
    c.get_fluid(0).vis = vis


def add_cell(model: Seepage, x, y, v, p, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        dv_ratio: 孔隙刚度系数（含义见 :func:`set_cell`）
        vis: 流体粘性，Pa·s（含义见 :func:`set_cell`）
    """
    c = model.add_cell()
    set_cell(c, x, y, v, p, dv_ratio=dv_ratio, vis=vis)


def add_face(model: Seepage, i0, i1, area, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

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


def draw_field(model: Seepage, jx, jy, step, wells,
               press_scale=1e6, press_unit='MPa'):
    """画二维压力场：填充等值线（``contourf``）+ 注采井标记.

    Args:
        model: 渗流模型。
        jx: x 方向网格数。
        jy: y 方向网格数。
        step: 当前步数（用于标题）。
        wells: 每个井的 ``(x, y, p, label, marker, color)``。
        press_scale: 压力换算系数，默认换算为 MPa。
        press_unit: 压力单位标签。

    Created by DeepSeek, 2026-11-15.
    """
    x = np.reshape(as_numpy(model).cells.x, (jx, jy))
    y = np.reshape(as_numpy(model).cells.y, (jx, jy))
    p = np.reshape(as_numpy(model).cells.pre / press_scale, (jx, jy))

    def kernel(fig):
        """往一张 figure 里画（每次调用都先清空，标签页复用时不叠图）。"""
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        obj = ax.contourf(x, y, p, levels=40, cmap='RdYlBu_r')
        cbar = fig.colorbar(obj, ax=ax, shrink=0.85, pad=0.03)
        cbar.set_label(f'压力 / {press_unit}')

        for wx, wy, wp, label, marker, color in wells:
            ax.plot([wx], [wy], marker=marker, markersize=9, color=color,
                    markeredgecolor='white', markeredgewidth=1.2,
                    linestyle='none')
            dx = jx * 0.02
            ha = 'left'
            if wx > jx * 0.75:
                dx, ha = -dx, 'right'
            ax.text(wx + dx, wy,
                    f'{label}\n{wp / press_scale:g} {press_unit}',
                    ha=ha, va='center', fontsize=9, color=color)

        ax.set_xlabel('x/m')
        ax.set_ylabel('y/m')
        ax.set_aspect('equal')
        ax.set_title(f'一注一采压力场, step = {step}')
        fig.tight_layout()

    plot(kernel, caption='压力场', clear=True)


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 四周定压边界 + 左注水井 / 右生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_bound`` / ``p_well1`` /
            ``p_well2`` / ``well1_x`` / ``well1_y`` / ``well2_x`` /
            ``well2_y``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 两口井分别按注水井（红圆）与生产井
        （蓝倒三角）显示各自压力，不再共用一个 ``p_well``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看一注一采压力场）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        ax.add_patch(Rectangle((0, 0), lx, ly, facecolor='#dbe7f3',
                               edgecolor='#4575b4', lw=3))

        for ix, iy, p, name, marker, color in (
                (options['well1_x'], options['well1_y'], options['p_well1'],
                 '注水井', 'o', '#e05555'),
                (options['well2_x'], options['well2_y'], options['p_well2'],
                 '生产井', 'v', '#1f4e79')):
            wx, wy = float(ix) * lx, float(iy) * ly
            ax.plot([wx], [wy], marker=marker, markersize=10, color=color,
                    markeredgecolor='white', markeredgewidth=1.2)
            ax.text(wx + lx * 0.02, wy, f'{name}\n{float(p) / 1e6:g} MPa',
                    ha='left', va='center', fontsize=9, color=color)
        ax.text(lx / 2, ly * 0.93,
                f'四周定压/初始 {float(options["p_bound"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#4575b4')
        ax.text(lx / 2, -ly * 0.07,
                f'jx = {options["jx"]}，jy = {options["jy"]}；左注右采',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.08, lx * 1.08)
        ax.set_ylim(-ly * 0.16, ly * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出注采压力、两井间距、扩散特征时间与初始步长.

    特征时间按 ``t ≈ L²·μ·c/K`` 估算（L 取区域半宽，``c = dv_ratio/1e6``）。
    只做量级提示，**不参与计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_well1`` / ``p_well2`` /
            ``well1_x`` / ``well1_y`` / ``well2_x`` / ``well2_y`` / ``perm`` /
            ``vis`` / ``dv_ratio`` / ``dt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 提示里补注水井 / 生产井各自压力；
        初始 dt 改为 1 s 后不再用 ``dt*step_max`` 估算总时间（dt 会自适应放大），
        只报初始 dt 与步数。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        p_well1 = float(options['p_well1'])
        p_well2 = float(options['p_well2'])
        perm = float(options['perm'])
        vis = float(options['vis'])
        dv_ratio = float(options['dv_ratio'])
        dt = float(options['dt'])
        step_max = int(options['step_max'])
        dx = (float(options['well2_x']) - float(options['well1_x'])) * jx
        dy = (float(options['well2_y']) - float(options['well1_y'])) * jy
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 1 or jy <= 1 or perm <= 0 or vis <= 0 or dv_ratio <= 0 or dt <= 0:
        return ''
    dist = np.hypot(dx, dy)
    length = min(jx, jy) / 2.0
    t_char = length ** 2 * vis * (dv_ratio / 1e6) / perm
    return (f'注水井 {p_well1 / 1e6:g} MPa / 生产井 {p_well2 / 1e6:g} MPa；'
            f'两井间距 {dist:.1f} m（区域半宽 {length:g} m）；'
            f'压力扩散特征时间 L²·μ·c/K ≈ {t_char:.2e} s'
            f'（{t_char / 86400:.2f} 天）；初始 dt = {dt:g} s，共 {step_max} 步'
            f'（dt 自适应放大）')


def main(jx=40, jy=40,
         p_bound=2.0e6, p_well1=3.0e6, p_well2=1.0e6,
         well1_x=0.3, well1_y=0.5, well2_x=0.7, well2_y=0.5,
         perm=1.0e-15, area=1.0,
         v_bound=1.0e6, v_inner=1.0, dv_ratio=0.1, vis=1.0e-3,
         dt=1.0, dv_rela=0.5, step_max=50, show_every=1, logger=print):
    """
    主函数：创建一注一采压力场模型并求解。

    模拟 ``jx × jy`` 区域中，四周定压/初始 ``p_bound``、左注水井 ``p_well1``、
    右生产井 ``p_well2`` 时的压力场：注水井周围高压隆起，生产井周围形成压降
    漏斗，二者叠加。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        p_bound: 四周边界压力（同时是内部初始压力），Pa。
        p_well1: 注水井压力（高压），Pa。
        p_well2: 生产井压力（低压），Pa。
        well1_x: 注水井的 x 相对位置（0~1，乘以 jx）。
        well1_y: 注水井的 y 相对位置（0~1，乘以 jy）。
        well2_x: 生产井的 x 相对位置（0~1，乘以 jx）。
        well2_y: 生产井的 y 相对位置（0~1，乘以 jy）。
        perm: 渗透率，m²。
        area: 流动横截面积，m²。
        v_bound: 定压单元体积，m³（取极大值实现定压）。
        v_inner: 内部单元体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        dt: 初始时间步长，s（之后自适应）。
        dv_rela: 体积变化相对容差（也用作推荐步长的 CFL 数）。
        step_max: 总迭代步数。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~200
        jy: label=y 方向网格数; group=网格; range=5~200
        p_bound: label=边界/初始压力; unit=Pa; group=边界与井; style=log; range=1e5~1e8
        p_well1: label=注水井压力; unit=Pa; group=边界与井; style=log; range=1e5~1e8
        p_well2: label=生产井压力; unit=Pa; group=边界与井; style=log; range=1e5~1e8
        well1_x: label=注水井 x 相对位置; group=井位; range=0~1
        well1_y: label=注水井 y 相对位置; group=井位; range=0~1
        well2_x: label=生产井 x 相对位置; group=井位; range=0~1
        well2_y: label=生产井 y 相对位置; group=井位; range=0~1
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        area: label=横截面积; unit=m²; group=物性; range=1e-4~1e4
        dv_ratio: label=孔隙刚度系数; group=物性; range=1e-3~1
        vis: label=流体粘性; unit=Pa·s; group=物性; style=log; range=1e-5~1e-1
        v_bound: label=定压单元体积; unit=m³; group=体积; style=log; range=1~1e12
        v_inner: label=内部单元体积; unit=m³; group=体积; range=1e-6~1e6
        dt: label=初始步长; unit=s; group=时间推进; style=log; range=1e-2~1e12
        dv_rela: label=体积变化容差; group=时间推进; range=0.01~2
        step_max: label=总步数; group=时间推进; range=1~2000
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~100

    Raises:
        ValueError: 任一参数越界。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 井底压力由单个 ``p_well`` 拆成
        ``p_well1``（注水，默认 3 MPa）/ ``p_well2``（生产，默认 1 MPa）；默认井位
        改为左右对称（``well1_y = well2_y = 0.5``）；初始/边界仍为 2 MPa。
        Modified by DeepSeek, 2026-11-15: 初始步长 ``dt`` 默认 1e9 → **1** s
        （之后仍由 ``calc_recommended_dt`` 自适应放大）。
        Modified by DeepSeek, 2026-11-15: 去掉 ``get_recommended_dt`` /
        ``dv_rela`` 的弃用用法，改用 ``calc_recommended_dt(prev_dt, prev_cfl,
        target_cfl=...)`` 与 ``iterate(..., cfl=...)``。
        Modified by DeepSeek, 2026-11-15: 绘图改为二维填充等值线（``contourf``，
        ``RdYlBu_r``），不再使用 ``pressure_items`` / ``add_axes3``。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jy < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jy={jy}')
    if p_bound <= 0 or p_well1 <= 0 or p_well2 <= 0:
        raise ValueError(f'压力必须为正，实际 p_bound={p_bound}, '
                         f'p_well1={p_well1}, p_well2={p_well2}')
    if not 0.0 <= well1_x <= 1.0 or not 0.0 <= well1_y <= 1.0:
        raise ValueError(
            f'注水井相对位置必须在 [0, 1]，实际 ({well1_x}, {well1_y})')
    if not 0.0 <= well2_x <= 1.0 or not 0.0 <= well2_y <= 1.0:
        raise ValueError(
            f'生产井相对位置必须在 [0, 1]，实际 ({well2_x}, {well2_y})')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if area <= 0:
        raise ValueError(f'横截面积必须为正，实际 {area}')
    if v_bound <= 0 or v_inner <= 0:
        raise ValueError(f'单元体积必须为正，实际 {v_bound}, {v_inner}')
    if dv_ratio <= 0:
        raise ValueError(f'孔隙刚度系数必须为正，实际 {dv_ratio}')
    if vis <= 0:
        raise ValueError(f'流体粘性必须为正，实际 {vis}')
    if dt <= 0:
        raise ValueError(f'初始步长必须为正，实际 {dt}')
    if dv_rela <= 0:
        raise ValueError(f'体积变化容差必须为正，实际 {dv_rela}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 添加Cell。其中边界Cell的体积设置为无穷大(v_bound)，从而确保它的压力
    # 在流体流动的过程中，不会发生显著的变化.
    for ix in range(jx):
        for iy in range(jy):
            # 边界上的Cell体积设为极大值，保持 p_bound 不变
            if ix == 0 or ix == jx - 1 or iy == 0 or iy == jy - 1:
                add_cell(model, x=ix, y=iy, v=v_bound, p=p_bound,
                         dv_ratio=dv_ratio, vis=vis)
            else:
                add_cell(model, x=ix, y=iy, v=v_inner, p=p_bound,
                         dv_ratio=dv_ratio, vis=vis)

    # 注水井（高压，左侧）与生产井（低压，右侧）
    cent = model.get_nearest_cell(pos=[jx * well1_x, jy * well1_y, 0])
    set_cell(cent, x=None, y=None, v=v_bound, p=p_well1,
             dv_ratio=dv_ratio, vis=vis)

    cent = model.get_nearest_cell(pos=[jx * well2_x, jy * well2_y, 0])
    set_cell(cent, x=None, y=None, v=v_bound, p=p_well2,
             dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for ix in range(jx):
        for iy in range(jy):
            idx = iy + ix * jy  # 一维索引（按列主序存储）
            if ix < jx - 1:
                # 添加x方向的Face
                add_face(model, idx, idx + jy, area=area, perm=perm)
            if iy < jy - 1:
                # 添加y方向的Face
                add_face(model, idx, idx + 1, area=area, perm=perm)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，边界/初始 {p_bound / 1e6:g} MPa，'
               f'注水井 {p_well1 / 1e6:g} MPa、生产井 {p_well2 / 1e6:g} MPa，'
               f'推进 {step_max} 步。')

    wells = [
        (jx * well1_x, jy * well1_y, p_well1, '注水井', 'o', '#e05555'),
        (jx * well2_x, jy * well2_y, p_well2, '生产井', 'v', '#1f4e79'),
    ]

    # 迭代并且绘图显示
    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        # 执行一步渗流迭代
        r = model.iterate(dt=dt, cfl=dv_rela)
        if logger is not None:
            logger(f'step = {step}/{step_max}, dt = {r.get("dt")}')
        # 根据前一步的 dt / cfl 自动推荐下一步长
        dt = calc_recommended_dt(prev_dt=r.get('dt'),
                                 prev_cfl=r.get('cfl'),
                                 target_cfl=dv_rela)
        if step % show_every != 0 and step != step_max - 1:
            continue
        # 画当前压力场（二维填充等值线；contourf 的色条与 PPT 一致）
        draw_field(model, jx, jy, step, wells)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
