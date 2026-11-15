# ** desc = '驱替压力+毛管力共同作用下的油驱水：注入点1MPa初始压差驱动，采用sand_J毛管压力曲线，展示毛管力对驱替效率的影响'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '压力+毛管力的油驱水'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：注入点高压驱动、叠加毛管力，看驱替效率如何变化'
#
# 物理问题描述：
#   本模型模拟在驱替压力和毛管压力共同作用下的油驱水过程。
#   模型采用二维平面网格，区域范围0~30m x 0~30m。
#   左下角（x=0,y=0）为注入点，初始油饱和度高、压力高；
#   其余区域初始油饱和度低、水饱和度高、压力低。
#   通过初始压差驱动油向四周驱替水。
#   同时，模型考虑了毛管压力效应（使用sand_J毛管压力曲线），
#   展示了毛管力对驱替效率的影响。
#
# 建模技术要点：
#   1. 使用 create_cube 生成30x30平面网格
#   2. 左下角和右上角设置大体积单元作为定压边界
#   3. 注入点设置初始高压，形成驱替压差
#   4. 使用 capillary.add_setting 添加毛管压力曲线（sand_J型砂岩）
#   5. 初始饱和度在注入点附近设置为油富集
#   6. 总模拟时长很长（考虑毛管力效应后驱替速度减慢）
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jy（网格）、p_high / p_low（注入点与背景压力）、
#   s_oil_high / s_oil_low（注入点与背景油饱和度）、time_days（模拟时长）。

from zmlx import *

# 砂岩J的毛管压力曲线数据
# 第一列：Oil饱和度  第二列：Water压力 - Oil压力（即毛管压力Pc，单位Pa）
# 该曲线反映了油-水两相系统中，毛管压力随油饱和度变化的关系
sand_J = """0	757.5757576
0.011	1167.929293
0.0339	1849.747475
0.0806	2891.414141
0.2015	4595.959596
0.2934	7304.292929
0.3564	11691.91919
0.4365	18636.36364
0.5081	29008.83838
0.5789	46193.18182
0.6408	73257.57576
0.6923	117146.4646
0.7346	186887.6263
0.7477	290119.9495
0.7514	460871.2121
0.7541	732171.7172
0.7576	1154223.485
0.7634	1846483.586
0.7724	2888648.99
0.7867	4626369.949
0.8086	7346635.101
0.8561	12562297.98"""


def create(jx: int, jy: int, s=None,
           length=30.0, p_high=11e6, p_low=10e6,
           s_oil_high=0.9, s_oil_low=0.1,
           porosity=0.2, pore_modulus=100e6, temperature=280.0,
           perm=1.0e-14, dt_max=3600 * 24 * 7.0, v_out=1.0e8) -> Seepage:
    """
    创建考虑毛管力效应的油驱水模型。

    Args:
        jx: x方向的网格单元数量
        jy: y方向的网格单元数量
        s: 初始饱和度分布。若为None，则默认在注入点附近油饱和度较高，其余较低
        length: 区域边长，m。
        p_high: 注入点初始压力，Pa。
        p_low: 其余区域初始压力，Pa。
        s_oil_high: 注入点附近油饱和度。
        s_oil_low: 其余区域油饱和度。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        dt_max: 最大时间步长，s。
        v_out: 定压边界单元体积，m³。

    Returns:
        model: 渗流模型对象
    """
    # 生成二维平面网格，厚度1m
    mesh: SeepageMesh = create_cube(
        linspace(0, length, jx + 1),
        linspace(0, length, jy + 1), (-0.5, 0.5)
    )

    x0, x1 = mesh.get_pos_range(0)  # x方向坐标范围
    y0, y1 = mesh.get_pos_range(1)  # y方向坐标范围

    # 将左下角和右上角的单元体积设为极大值，模拟定压边界
    for cell in mesh.cells:
        x, y, z = cell.pos
        if abs(y - y1) < 0.1 and abs(x - x1) < 0.1:
            cell.vol = v_out  # 右上角：定压出口
        if abs(y - y0) < 0.1 and abs(x - x0) < 0.1:
            cell.vol = v_out  # 左下角：定压注入

    # 定义两种流体
    fluid_defs = [
        FluDef(den=50, vis=1.0e-2, name='oil'),
        FluDef(den=1000, vis=1.0e-3, name='water')
    ]

    if s is None:
        def s(x, y, z):
            if abs(x - x0) < 0.01 and abs(y - y0) < 0.01:
                return {'oil': s_oil_high, 'water': 1.0 - s_oil_high}  # 注入点
            else:
                return {'oil': s_oil_low, 'water': 1.0 - s_oil_low}  # 其他区域

    def p(x, y, z):
        """定义初始压力：注入点为高压（提供驱替动力），其余为低压。"""
        if abs(x - x0) < 0.01 and abs(y - y0) < 0.01:
            return p_high
        else:
            return p_low

    # 创建渗流模型（禁用密度/粘度/热传导更新以简化计算）
    model: Seepage = tfc.create(
        mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=p, temperature=temperature,
        s=s,
        perm=perm,
        disable_update_den=True,
        disable_update_vis=True,
        disable_ther=True,
        disable_heat_exchange=True,
        fludefs=fluid_defs
    )

    def get_idx(x, y, z):
        """定义不同区域所使用的毛管压力曲线ID（本模型全部使用同一曲线）。"""
        return 0

    # 添加毛管压力设置：油-水两相，使用sand_J曲线
    capillary.add_setting(model, fid0='water', fid1='oil', get_idx=get_idx,
                          data=[sand_J])
    # 设置最大时间步长
    tfc.set_dt_max(model, dt_max)
    return model


def show(model: Seepage, jx: int, jy: int):
    """
    在界面上显示模型的状态（压力和油饱和度云图）。

    Args:
        model: 渗流模型对象
        jx: x方向的网格单元数量
        jy: y方向的网格单元数量
    """
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jx, jy))
    p = tfc.get_p(model, shape=(jx, jy))
    s = tfc.get_v(model, 0, shape=(jx, jy)) / tfc.get_v(model, None, shape=(jx, jy))

    opts = dict(aspect='equal', xlabel='x/m', ylabel='y/m')
    obj = fig.auto_layout(
        fig.axes2(
            fig.contourf(x, y, p, cbar=dict(label='Pressure', shrink=0.7)),
            index=1,
            title='Pressure', **opts
        ),
        fig.axes2(
            fig.contourf(x, y, s, cbar=dict(label='Saturation', shrink=0.7), cmap='coolwarm'),
            index=2,
            title='oil saturation', **opts
        ),
        fig.suptitle(f'时间: {tfc.get_time(model, as_str=True)}'),
        fig.tight_layout(),
        aspect_ratio=1,
    )
    fig.show(obj, caption='模型状态')


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 左下角高压注入点 + 右上角定压出口.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``p_high`` / ``p_low`` /
            ``s_oil_high`` / ``s_oil_low``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看驱替与毛管效应）')
        ax.axis('off')

        length = float(options['length'])
        ax.add_patch(Rectangle((0, 0), length, length, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.plot([0], [0], marker='o', markersize=11, color='#e05555')
        ax.text(0, 0,
                f' 高压注入点\n {float(options["p_high"]) / 1e6:g} MPa，'
                f'油 {float(options["s_oil_high"]):g}',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.plot([length], [length], marker='s', markersize=9, color='#4575b4')
        ax.text(length, length,
                f'定压出口 {float(options["p_low"]) / 1e6:g} MPa ',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.text(length * 0.55, length * 0.4,
                f'背景：油 {float(options["s_oil_low"]):g}',
                ha='center', va='center', fontsize=9, color='#555555')
        ax.annotate('', xy=(length * 0.8, length * 0.8),
                    xytext=(length * 0.2, length * 0.2),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.6})
        ax.text(length / 2, -length * 0.06,
                f'{length:g} m × {length:g} m；{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.1, length * 1.08)
        ax.set_ylim(-length * 0.14, length * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出驱替压差与注入点/背景的油饱和度对比.

    Args:
        options: 参数字典（至少含 ``p_high`` / ``p_low`` / ``s_oil_high`` /
            ``s_oil_low`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_high = float(options['p_high'])
        p_low = float(options['p_low'])
        s_high = float(options['s_oil_high'])
        s_low = float(options['s_oil_low'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_low <= 0:
        return ''
    return (f'驱替压差 {(p_high - p_low) / 1e6:+.2f} MPa；'
            f'注入点油饱和度 {s_high:g}，背景 {s_low:g}；'
            f'模拟 {time_days:g} 天')


def main(jx=30, jy=30,
         length=30.0, p_high=11e6, p_low=10e6,
         s_oil_high=0.9, s_oil_low=0.1,
         porosity=0.2, pore_modulus=100e6, temperature=280.0,
         perm=1.0e-14, dt_max=3600 * 24 * 7.0, v_out=1.0e8,
         time_days=10000.0, folder=None, logger=print):
    """
    主函数：创建30x30网格的油驱水模型（考虑毛管力），模拟指定天数的驱替过程。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        length: 区域边长，m。
        p_high: 注入点初始压力，Pa。
        p_low: 其余区域初始压力，Pa。
        s_oil_high: 注入点附近油饱和度。
        s_oil_low: 其余区域油饱和度。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        dt_max: 最大时间步长，s。
        v_out: 定压边界单元体积，m³。
        time_days: 模拟时长，天。
        folder: 输出文件夹；None 时用示例目录下的默认输出目录。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        length: label=区域边长; unit=m; group=几何; range=1~1000
        p_high: label=注入点压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        p_low: label=背景压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        s_oil_high: label=注入点油饱和度; group=初始条件; range=0~1
        s_oil_low: label=背景油饱和度; group=初始条件; range=0~1
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        temperature: label=温度; unit=K; group=物性; range=250~400
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        v_out: label=定压单元体积; unit=m³; group=时间推进; style=log; range=1e3~1e12
        time_days: label=模拟时长; unit=天; group=时间推进; range=1~100000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if length <= 0:
        raise ValueError(f'区域边长必须为正，实际 {length}')
    if p_high <= 0 or p_low <= 0:
        raise ValueError(f'压力必须为正，实际 {p_high}, {p_low}')
    if not 0.0 <= s_oil_high <= 1.0 or not 0.0 <= s_oil_low <= 1.0:
        raise ValueError(f'油饱和度必须在 [0, 1]，实际 {s_oil_high}, {s_oil_low}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm <= 0 or temperature <= 0:
        raise ValueError('孔隙模量 / 渗透率 / 温度必须为正')
    if dt_max <= 0 or v_out <= 0:
        raise ValueError(f'最大步长 / 单元体积必须为正，实际 {dt_max}, {v_out}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    jx, jy = int(jx), int(jy)
    if folder is None:
        folder = opath('oil_disp_wat_cap')

    model = create(jx, jy, length=length, p_high=p_high, p_low=p_low,
                   s_oil_high=s_oil_high, s_oil_low=s_oil_low,
                   porosity=porosity, pore_modulus=pore_modulus,
                   temperature=temperature, perm=perm, dt_max=dt_max,
                   v_out=v_out)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（{length:g} m 见方），'
               f'注入点 {p_high / 1e6:g} MPa，背景 {p_low / 1e6:g} MPa，'
               f'模拟 {time_days:g} 天。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy),
              time_forward=time_days * 24 * 3600,
              folder=folder
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
