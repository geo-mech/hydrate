# ** desc = '圆柱坐标气-水-油三相驱替：初始气油各50%，左侧恒定流量注水驱动混合物向右侧定压边界流动，展示三相流动行为差异'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '圆柱三相驱替'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：注水驱动气-油混合物，看三相在圆柱模型中的流动差异'
#
# 物理问题描述：
#   本模型在圆柱坐标系中模拟气-水-油三相流驱替过程。
#   模型为一维径向流（轴向对称），长度1m，半径0.25m。
#   左侧（x=0处）以恒定流量注入水（流体ID=1），
#   右侧（x=1处）设置为定压流出边界。
#   初始时模型内部为气-油各占50%（gas=0.5, oil=0.5），
#   水从左侧注入后驱动气-油混合物向右运动，三种流体在
#   孔隙介质中表现出不同的流动行为。
#   三相流模拟比两相流更复杂，需要考虑各相之间的相互作用。
#
# 建模技术要点：
#   1. 使用 create_cylinder 生成圆柱坐标系网格
#   2. 定义三种流体（gas/water/oil），密度和粘度各不相同
#   3. 右侧大体积单元作为定压边界（体积可调）
#   4. 通过 add_injector 在左侧注入水（恒定流量）
#   5. 关闭密度更新、粘度更新、热传导和热交换以简化计算
#   6. 显示各相饱和度云图（Gas和Oil）以及压力云图
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jy（网格）、length / r_max（几何）、q_inj（注水量）、
#   perm（渗透率）、s_gas / s_oil（初始饱和度）、time_forward（模拟时长）。

from zmlx import *


def create(jx: int, jy: int, s=None,
           length=1.0, r_max=0.25,
           porosity=0.2, pore_modulus=100e6, p_init=1e6, temperature=280.0,
           perm=1.0e-14, q_inj=1.0e-6, dt_max=3600 * 24.0, v_out=1.0e8,
           gas_den=100.0, gas_vis=1.0e-4,
           oil_den=800.0, oil_vis=1.0e-2,
           water_den=1000.0, water_vis=1.0e-3) -> Seepage:
    """
    创建圆柱坐标系下的三相（气-水-油）驱替模型。

    Args:
        jx: x方向（轴向）的网格单元数量
        jy: y方向（径向）的网格单元数量
        s: 初始饱和度分布。若为None，默认气-水-油各占1/3
        length: 轴向长度，m。
        r_max: 径向半径，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注水流量，m³/s。
        dt_max: 最大时间步长，s。
        v_out: 右侧定压边界单元体积，m³。
        gas_den / gas_vis: 气相密度（kg/m³）和粘度（Pa·s）。
        oil_den / oil_vis: 油相密度和粘度。
        water_den / water_vis: 水相密度和粘度。

    Returns:
        model: 渗流模型对象
    """
    # 生成圆柱网格
    mesh: SeepageMesh = create_cylinder(
        x=linspace(0, length, jx + 1),
        r=linspace(0, r_max, jy + 1)
    )

    x0, x1 = mesh.get_pos_range(0)  # 获取x方向坐标范围
    y0, y1 = mesh.get_pos_range(1)  # 获取y方向（径向）坐标范围

    # 将右侧（x最大处）的单元体积设为极大值，模拟定压边界
    for cell in mesh.cells:
        x, y, z = cell.pos
        if abs(x - x1) < 0.0001:
            cell.vol = v_out

    # 定义三种流体
    fluid_defs = [
        FluDef(den=gas_den,  vis=gas_vis, name='gas'),
        FluDef(den=water_den, vis=water_vis, name='water'),
        FluDef(den=oil_den,  vis=oil_vis, name='oil'),
    ]

    if s is None:
        s = {'water': 0.333, 'oil': 0.333, 'gas': 0.333}

    # 创建渗流模型（禁用密度/粘度/热传导更新以加速计算）
    model: Seepage = tfc.create(
        mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=p_init, temperature=temperature,
        s=s,
        perm=perm,
        disable_update_den=True,
        disable_update_vis=True,
        disable_ther=True,
        disable_heat_exchange=True,
        fludefs=fluid_defs
    )

    # 查找注入位置的单元：左侧底部（x最小，y<径向一半）
    ca_vol = model.get_cell_key('vol')
    all_vol = 0
    cells_inj = []
    for c in model.cells:
        if abs(c.x - x0) < 0.001 and c.y < y1 * 0.5:
            cells_inj.append(c)
            all_vol += c.get_attr(ca_vol)

    # 以恒定流量注入水（流体ID=1），按体积比例分配
    for cell in cells_inj:
        model.add_injector(
            fluid_id=1,
            flu=cell.get_fluid(1),
            pos=cell.pos,
            radi=0.1,
            opers=[(0, q_inj * cell.get_attr(ca_vol) / all_vol)]
        )

    # 设置最大时间步长
    tfc.set_dt_max(model, dt_max)
    return model


def show(model: Seepage, jx: int, jy: int):
    """
    在界面上显示模型的状态。
    显示三个子图：压力分布云图、Gas饱和度云图、Oil饱和度云图。

    Args:
        model: 渗流模型对象
        jx: x方向（轴向）网格单元数量
        jy: y方向（径向）网格单元数量
    """
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jx, jy))
    p = tfc.get_p(model, shape=(jx, jy))
    s0 = tfc.get_v(model, 0, shape=(jx, jy)) / tfc.get_v(model, None, shape=(jx, jy))
    s2 = tfc.get_v(model, 2, shape=(jx, jy)) / tfc.get_v(model, None, shape=(jx, jy))

    def on_figure(figure):
        layout = AutoFigLayout(figure, 3, subplot_aspect_ratio=4.0, xlabel='x/m', ylabel='r/m', aspect='equal')
        layout.add_axes2(
            add_contourf, x, y, p, cbar=dict(label='Pressure', shrink=0.7), title='Pressure'
        )
        layout.add_axes2(
            add_contourf, x, y, s0, cbar=dict(label='Saturation', shrink=0.7), cmap='coolwarm', title='Gas Saturation'
        )
        layout.add_axes2(
            add_contourf, x, y, s2, cbar=dict(label='Saturation', shrink=0.7), cmap='coolwarm', title='Oil Saturation'
        )

    plot(on_figure, caption=f'Seepage({model.handle_str})', tight_layout=True)


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱截面（轴向 × 径向）+ 左侧注水 + 右侧定压.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``r_max`` / ``q_inj`` /
            ``s_gas`` / ``s_oil``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看三相驱替）')
        ax.axis('off')

        length = float(options['length'])
        r_max = float(options['r_max'])
        ax.add_patch(Rectangle((0, 0), length, r_max, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0), length * 0.06, r_max * 0.5,
                               facecolor='#4575b4', edgecolor='none'))
        ax.text(length * 0.03, r_max * 0.55, '注水', ha='center', va='bottom',
                fontsize=9, color='#4575b4')
        ax.plot([length], [r_max / 2], marker='>', markersize=12,
                color='#e05555')
        ax.annotate('', xy=(length * 0.9, r_max * 0.25),
                    xytext=(length * 0.12, r_max * 0.25),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(length / 2, r_max * 0.32,
                f'初始：气 {float(options["s_gas"]):g}，油 {float(options["s_oil"]):g}',
                ha='center', va='bottom', fontsize=9, color='#555555')
        ax.text(length / 2, -r_max * 0.12,
                f'轴向 {length:g} m × 径向 {r_max:g} m；'
                f'{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.08, length * 1.08)
        ax.set_ylim(-r_max * 0.22, r_max * 1.15)

    return on_figure


def hint(options):
    """按当前参数估计注入孔隙体积倍数与初始饱和度合计.

    Args:
        options: 参数字典（至少含 ``length`` / ``r_max`` / ``porosity`` /
            ``q_inj`` / ``time_forward`` / ``s_gas`` / ``s_oil``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        r_max = float(options['r_max'])
        porosity = float(options['porosity'])
        q_inj = float(options['q_inj'])
        time_forward = float(options['time_forward'])
        s_gas = float(options['s_gas'])
        s_oil = float(options['s_oil'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or r_max <= 0 or porosity <= 0 or time_forward <= 0:
        return ''
    pore_volume = np.pi * r_max ** 2 * length * porosity
    injected = q_inj * time_forward
    s_water = 1.0 - s_gas - s_oil
    text = (f'孔隙体积 ≈ {pore_volume:.3g} m³；模拟 {time_forward:.3g} s 注入 '
            f'{injected:.3g} m³ ≈ {injected / pore_volume:.2f} 倍孔隙体积')
    if s_water < 0:
        text += '；⚠️ 初始气+油饱和度已超过 1，水饱和度将为负'
    return text


def main(jx=100, jy=30,
         length=1.0, r_max=0.25,
         porosity=0.2, pore_modulus=100e6, p_init=1e6, temperature=280.0,
         perm=1.0e-14, q_inj=1.0e-6, time_forward=2.0 * 3600,
         s_gas=0.5, s_oil=0.5, dt_max=3600 * 24.0, v_out=1.0e8,
         gas_den=100.0, gas_vis=1.0e-4,
         oil_den=800.0, oil_vis=1.0e-2,
         water_den=1000.0, water_vis=1.0e-3, logger=print):
    """
    主函数：创建圆柱三相模型（默认初始为气-油各50%），求解指定时长的驱替过程。

    Args:
        jx: x 方向（轴向）网格数。
        jy: y 方向（径向）网格数。
        length: 轴向长度，m。
        r_max: 径向半径，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注水流量，m³/s。
        time_forward: 模拟时长，s。
        s_gas: 初始气饱和度（0~1）。
        s_oil: 初始油饱和度（0~1；其余为水）。
        dt_max: 最大时间步长，s。
        v_out: 右侧定压边界单元体积，m³。
        gas_den / gas_vis: 气相密度（kg/m³）和粘度（Pa·s）。
        oil_den / oil_vis: 油相密度和粘度。
        water_den / water_vis: 水相密度和粘度。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=轴向网格数; group=网格; range=5~300
        jy: label=径向网格数; group=网格; range=3~200
        length: label=轴向长度; unit=m; group=几何; range=0.01~100
        r_max: label=径向半径; unit=m; group=几何; range=0.01~10
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        temperature: label=温度; unit=K; group=物性; range=250~400
        q_inj: label=注水流量; unit=m³/s; group=注入与边界; style=log; range=1e-9~1e-2
        s_gas: label=初始气饱和度; group=初始条件; range=0~1
        s_oil: label=初始油饱和度; group=初始条件; range=0~1
        time_forward: label=模拟时长; unit=s; group=时间推进; style=log; range=1~1e9
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1~1e8
        v_out: label=出口单元体积; unit=m³; group=注入与边界; style=log; range=1e3~1e12
        gas_den: label=气相密度; unit=kg/m³; group=流体; range=1~2000
        gas_vis: label=气相粘度; unit=Pa·s; group=流体; style=log; range=1e-6~10
        oil_den: label=油相密度; unit=kg/m³; group=流体; range=1~2000
        oil_vis: label=油相粘度; unit=Pa·s; group=流体; style=log; range=1e-5~10
        water_den: label=水相密度; unit=kg/m³; group=流体; range=500~1500
        water_vis: label=水相粘度; unit=Pa·s; group=流体; style=log; range=1e-6~1

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if length <= 0 or r_max <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {length}, {r_max}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm <= 0 or p_init <= 0 or temperature <= 0:
        raise ValueError('孔隙模量 / 渗透率 / 压力 / 温度必须为正')
    if q_inj <= 0:
        raise ValueError(f'注水流量必须为正，实际 {q_inj}')
    if time_forward <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_forward}')
    if not 0.0 <= s_gas <= 1.0 or not 0.0 <= s_oil <= 1.0:
        raise ValueError(f'初始饱和度必须在 [0, 1]，实际 {s_gas}, {s_oil}')
    if s_gas + s_oil > 1.0:
        raise ValueError(f'初始气+油饱和度不能超过 1，实际 {s_gas + s_oil}')
    if dt_max <= 0 or v_out <= 0:
        raise ValueError(f'最大步长 / 出口体积必须为正，实际 {dt_max}, {v_out}')
    if gas_den <= 0 or gas_vis <= 0 or oil_den <= 0 or oil_vis <= 0:
        raise ValueError('流体密度和粘度必须为正')

    jx, jy = int(jx), int(jy)
    s = {'gas': s_gas, 'oil': s_oil, 'water': 1.0 - s_gas - s_oil}

    model = create(jx, jy, s=s, length=length, r_max=r_max,
                   porosity=porosity, pore_modulus=pore_modulus,
                   p_init=p_init, temperature=temperature, perm=perm,
                   q_inj=q_inj, dt_max=dt_max, v_out=v_out,
                   gas_den=gas_den, gas_vis=gas_vis,
                   oil_den=oil_den, oil_vis=oil_vis,
                   water_den=water_den, water_vis=water_vis)

    if logger is not None:
        logger(f'{jx} × {jy} 圆柱网格（{length:g} m × {r_max:g} m），'
               f'注水 {q_inj:g} m³/s，模拟 {time2str(time_forward)}。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy),
              time_forward=time_forward)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
