# ** desc = '毛管压力驱动的气-水渗吸：100m×100m区域中心圆形泥岩含气、外围四种砂岩含水，五种岩性毛管压力曲线不同'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '毛管压力渗吸（五种岩性）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心泥岩含气、外围四种砂岩含水，看毛管力驱动的气-水渗吸'
#
# 物理问题描述：
#   本模型模拟二维平面区域中，在毛管压力（毛细管力）驱动下的气-水两相渗吸过程。
#   模型区域为 100m x 100m 的正方形，中心有一个半径为20m的圆形泥岩区，
#   四周被四种不同类型的砂岩（sand_J, sand_K, sand_P, sand_T）包围。
#   初始时刻，中心区域含气饱和（Gas=1），外围区域含水饱和（Water=1）。
#   在毛管压力梯度驱动下，气体逐渐向四周扩散（即渗吸过程），
#   五种岩石具有不同的毛管压力曲线，展示了岩性对渗吸行为的影响。
#
# 建模技术要点：
#   1. 使用 create_cube 生成二维平面网格（100x100）
#   2. 通过 get_idx 函数为每个单元分配毛管压力曲线ID（根据空间位置）
#   3. 使用 capillary.add_setting 为每种岩石类型设置毛管压力曲线
#   4. 通过 capillary.iterate 单独进行毛管平衡迭代（不包含渗流计算）
#   5. 毛管压力数据格式：第一列为Gas饱和度，第二列为Gas压力-Water压力（即毛管压力Pc）
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jy（网格）、radius_mud（泥岩半径）、
#   radius_gas（含气区半径）、gas_x（含气区中心 x）、step_max / dt（推进控制）。

from zmlx import *

# 毛管压力曲线数据
# 第一列，Gas的饱和度  第二列, Gas压力-Water压力 (即毛管压力Pc，单位Pa)
mud = """0.007698294	1930020.672
0.0441305	4270730.329
0.087590542	14003815.37
0.131146363	23172141.89
0.186770428	38537645.32
0.236863215	65745613.48
0.4	97799554.5"""

# 砂岩J的毛管压力曲线数据（J型砂岩，细粒）
# 第一列，Gas的饱和度  第二列, Gas压力-Water压力 (单位Pa)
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

# 砂岩K的毛管压力曲线数据（K型砂岩，中等粒度）
# 第一列，Gas的饱和度  第二列, Gas压力-Water压力 (单位Pa)
sand_K = """0	1167.929293
0.0088	1849.747475
0.0533	2891.414141
0.2083	4595.959596
0.4296	7304.292929
0.5022	11616.16162
0.5762	18503.78788
0.6374	28857.32323
0.7001	46407.82828
0.7584	73522.72727
0.8099	116420.4545
0.8134	186628.7879
0.814	292859.8485
0.8143	459627.5253
0.8165	732253.7879
0.8183	1155707.071
0.8217	1846590.909
0.8273	2887904.04
0.8364	4623099.747
0.8504	7345050.505
0.8774	12570795.45"""

# 砂岩P的毛管压力曲线数据（P型砂岩，粗粒）
# 第一列，Gas的饱和度  第二列, Gas压力-Water压力 (单位Pa)
sand_P = """0	130170.4545
0.3064	315587.1212
0.4867	508428.0303
0.5329	638825.7576
0.5637	744002.5253
0.5945	929103.5354
0.6363	1241477.273
0.6913	1880555.556"""

# 砂岩T的毛管压力曲线数据（T型砂岩，过渡带）
# 第一列，Gas的饱和度  第二列, Gas压力-Water压力 (单位Pa)
sand_T = """0	10580.80808
0.0001	12689.39394
0.0003	18945.70707
0.0043	32752.52525
0.0063	65959.59596
0.0173	93686.86869
0.0586	127279.0404
0.2346	329785.3535
0.3088	504513.8889
0.3418	626376.2626
0.3721	758901.5152
0.4051	953219.697
0.4463	1248484.848
0.5068	1895265.152"""


def get_idx(x, y, z, radius=20.0):
    """
    定义在不同区域所使用的毛管压力曲线的ID（从0开始编号）。
    根据单元中心坐标(x, y, z)判断其所属的岩石类型区域：
        - 中心半径 radius 以内：泥岩（ID=0），毛管压力最高
        - 第二象限 (x<0, y>0)：sand_K（ID=2）
        - 第三象限 (x<0, y<0)：sand_J（ID=1）
        - 第四象限 (x>0, y<0)：sand_P（ID=3）
        - 第一象限 (x>0, y>0)：sand_T（ID=4）

    Args:
        x: 单元中心的x坐标 (m)
        y: 单元中心的y坐标 (m)
        z: 单元中心的z坐标 (m)
        radius: 中心泥岩区半径，m。

    Returns:
        毛管压力曲线ID（0~4的整数）
    """
    if point_distance((x, y, z), (0, 0, 0)) < radius:
        return 0  # 中心圆形泥岩区
    if x < 0:
        if y < 0:
            return 1  # 左下：sand_J区域
        else:
            return 2  # 左上：sand_K区域
    else:
        if y < 0:
            return 3  # 右下：sand_P区域
        else:
            return 4  # 右上：sand_T区域


def get_s(x, y, z, radius=20.0, gas_x=10.0, s_gas=1.0):
    """
    返回初始时刻的饱和度分布。
    在中间（默认中心偏右10m处）有一块半径为 radius 的圆形区域，初始为气体饱和；
    其余区域初始为水饱和。这种初始条件模拟了气体在泥岩中聚集，然后向四周砂岩
    渗吸扩散的物理过程。

    Args:
        x: 单元中心的x坐标 (m)
        y: 单元中心的y坐标 (m)
        z: 单元中心的z坐标 (m)
        radius: 含气区半径，m。
        gas_x: 含气区中心的 x 坐标，m。
        s_gas: 含气区的初始气饱和度（0~1）。

    Returns:
        dict: 包含初始饱和度的字典，如 {'gas': s_gas} 或 {'water': 1}
    """
    if point_distance((x, y, z), (gas_x, 0, 0)) < radius:
        return {'gas': s_gas}
    else:
        return {'water': 1}


def create(jx, jy, get_idx=None, get_s=None,
           porosity=0.2, pore_modulus=100e6, p_init=1e6, temperature=280.0,
           perm=1.0e-14, gas_den=50.0, gas_vis=1.0e-4,
           water_den=1000.0, water_vis=1.0e-3):
    """
    创建并返回给定网格精度的渗流模型。
    使用二维平面网格（范围：x方向 -50~50m，y方向 -50~50m），包含五种岩石类型。

    Args:
        jx: x方向上的网格单元数量
        jy: y方向上的网格单元数量
        get_idx: 毛管压力曲线 ID 函数 ``f(x, y, z) -> int``；None 用默认分区。
        get_s: 初始饱和度函数 ``f(x, y, z) -> dict``；None 用默认分布。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        gas_den: 气相密度，kg/m³。
        gas_vis: 气相粘度，Pa·s。
        water_den: 水相密度，kg/m³。
        water_vis: 水相粘度，Pa·s。

    Returns:
        Seepage: 渗流模型对象，包含网格、流体定义、毛管压力设置等
    """
    if get_idx is None:
        get_idx = lambda x, y, z: globals()['get_idx'](x, y, z)
    if get_s is None:
        get_s = lambda x, y, z: globals()['get_s'](x, y, z)

    # 定义两种流体：gas 和 water
    fludefs = [FluDef(den=gas_den, vis=gas_vis, name='gas'),
               FluDef(den=water_den, vis=water_vis, name='water')
               ]

    # 生成二维平面网格，z方向厚度为1m（-0.5~0.5）
    mesh = create_cube(
        linspace(-50, 50, jx + 1),
        linspace(-50, 50, jy + 1),
        (-0.5, 0.5))

    # 创建渗流模型
    model = tfc.create(
        mesh=mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=p_init, temperature=temperature, perm=perm, s=get_s, fludefs=fludefs
    )

    # 设置相对渗透率为线性关系（饱和度从0~1对应kr从0~1）
    model.set_kr(saturation=[0, 1], kr=[0, 1])

    # 添加毛管压力设置：为每种岩石类型（mud/sand_J/sand_K/sand_P/sand_T）指定毛管压力曲线
    capillary.add_setting(
        model, fid0='gas', fid1='water', get_idx=get_idx,
        data=[mud, sand_J, sand_K, sand_P, sand_T]
    )
    return model


def show(x, y, z, jx, jy, caption=None, cmap=None, label=None, title=None,
         radius_mud=20.0, gas_x=10.0):
    """
    在图形界面中显示模型的状态（使用plot2d绘制）。
    显示内容包括：云图（contourf）、岩石分区边界、区域标签等。

    Args:
        x: x坐标数组 (已展平)
        y: y坐标数组 (已展平)
        z: 待显示的物理量数组 (已展平)
        jx: x方向网格数量
        jy: y方向网格数量
        caption: 窗口标题
        cmap: 颜色映射方案
        label: 颜色条标签
        title: 子图标题
        radius_mud: 中心泥岩区半径，m（用于画圆形边界）。
        gas_x: 含气区中心 x 坐标，m（用于画含气区边界）。
    """
    angles = np.linspace(0, 2 * np.pi, 100)
    items = [
        item('contourf', np.reshape(x, [jx, jy]),
             np.reshape(y, [jx, jy]),
             np.reshape(z, [jx, jy]),
             cmap=cmap, cbar=dict(label=label)
             ),
        # 绘制中心泥岩区的圆形边界
        item('xy', radius_mud * np.cos(angles), radius_mud * np.sin(angles), 'r--'),
        # 绘制四个象限的分隔线（将外围分为四个砂岩区域）
        item('xy', [0, 0], [radius_mud, 50], 'r--'),
        item('xy', [0, 0], [-radius_mud, -50], 'r--'),
        item('xy', [radius_mud, 50], [0, 0], 'r--'),
        item('xy', [-radius_mud, -50], [0, 0], 'r--'),
        # 标注各区域岩石类型
        item('text', 0, 0, 'mud'),
        item('text', -30, -30, 'sand_J'),
        item('text', -30, 30, 'sand_K'),
        item('text', 30, -30, 'sand_P'),
        item('text', 30, 30, 'sand_T'),
    ]
    plot2d(*items, aspect='equal',
           xlabel='x', ylabel='y', caption=caption, tight_layout=True, title=title
           )


def solve(model: Seepage, jx, jy, get_idx=None, radius_mud=20.0,
          step_max=500, dt=1.0e5, show_every=20, logger=print):
    """
    求解给定的模型。这里仅演示毛管压力平衡过程（capillary.iterate），不包含渗流计算。
    若需要完整的渗流+化学耦合计算，应调用 seepage.iterate 或 tfc.solve。

    Args:
        model: 渗流模型对象
        jx: x方向网格单元数量
        jy: y方向网格单元数量
        get_idx: 毛管压力曲线 ID 函数 ``f(x, y, z) -> int``；None 用默认分区。
        radius_mud: 中心泥岩区半径，m（只用于画参考圆）。
        step_max: 毛管平衡迭代步数。
        dt: 每步的时间步长，s。
        show_every: 每隔多少步画一张饱和度图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。
    """
    idx_of = get_idx if get_idx is not None else (
        lambda x, y, z: globals()['get_idx'](x, y, z))

    x = tfc.get_x(model)  # 获取所有单元中心的x坐标
    y = tfc.get_y(model)  # 获取所有单元中心的y坐标
    z = tfc.get_z(model)  # 获取所有单元中心的z坐标

    # 显示各单元的岩石类型ID分布
    show(x, y, [idx_of(x[i], y[i], z[i]) for i in range(len(x))],
         jx, jy, caption='岩石ID', cmap='jet', radius_mud=radius_mud)

    v = tfc.get_v(model)  # 获取总孔隙体积

    def show_s(caption, title=None):
        """
        显示Gas饱和度云图的内嵌函数。
        """
        show(x, y, tfc.get_v(model, 0) / v, jx, jy,
             caption=caption, cmap='coolwarm',
             label='饱和度(Gas)', title=title, radius_mud=radius_mud
             )

    show_s('初始饱和度', title='饱和度(红色为Gas)')

    # 进行毛管压力平衡迭代
    for step in range(step_max):
        gui.break_point()  # GUI断点，允许用户暂停/继续
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        capillary.iterate(model, dt=dt)  # 执行一步毛管压力平衡迭代
        if step % show_every == 0:
            if logger is not None:
                logger(f'step = {step}/{step_max}')
            show_s('实时饱和度', title=f'饱和度(红色为Gas), step = {step}')


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心泥岩圆 + 四个砂岩象限.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius_mud`` /
            ``radius_gas`` / ``gas_x``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看毛管渗吸）')
        ax.axis('off')

        lx = 100.0  # 区域固定 100 m × 100 m（x/y 方向 -50~50）
        ax.add_patch(Rectangle((-lx / 2, -lx / 2), lx, lx, fill=False,
                               edgecolor='gray', lw=1.5))
        rm = float(options['radius_mud'])
        rg = float(options['radius_gas'])
        gx = float(options['gas_x'])
        ax.add_patch(Circle((0, 0), rm, fill=False, edgecolor='#a03030', lw=1.5))
        ax.text(0, 0, 'mud', ha='center', va='center', fontsize=9)
        if rg > 0:
            ax.add_patch(Circle((gx, 0), rg, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.0, alpha=0.35))
        # 四个象限的分隔线
        for xs, ys in (([0, 0], [rm, lx / 2]), ([0, 0], [-rm, -lx / 2]),
                       ([rm, lx / 2], [0, 0]), ([-rm, -lx / 2], [0, 0])):
            ax.plot(xs, ys, 'r--', lw=0.8)
        for tx, ty, name in ((-30, -30, 'sand_J'), (-30, 30, 'sand_K'),
                             (30, -30, 'sand_P'), (30, 30, 'sand_T')):
            ax.text(tx, ty, name, ha='center', va='center', fontsize=9)
        ax.text(0, -lx * 0.55,
                f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                f'泥岩 r = {rm:g} m；含气区 r = {rg:g} m（中心 x = {gx:g} m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.55, lx * 0.55)
        ax.set_ylim(-lx * 0.6, lx * 0.55)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出网格分辨率与含气区占比.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius_gas``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        rg = float(options['radius_gas'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jy <= 0 or rg < 0:
        return ''
    dx, dy = 100.0 / jx, 100.0 / jy
    text = f'单元尺寸 {dx:g} × {dy:g} m；含气区半径 {rg:g} m ≈ {rg / dx:.1f} 个单元'
    if rg > 0:
        text += f'；含气区占面积 {np.pi * rg ** 2 / 10000 * 100:.1f}%'
    return text


def main(jx=100, jy=100,
         radius_mud=20.0, radius_gas=20.0, gas_x=10.0, s_gas=1.0,
         porosity=0.2, pore_modulus=100e6, p_init=1e6, temperature=280.0,
         perm=1.0e-14, gas_den=50.0, gas_vis=1.0e-4,
         water_den=1000.0, water_vis=1.0e-3,
         step_max=500, dt=1.0e5, show_every=20, logger=print):
    """
    主函数：创建模型并启动求解。

    网格精度为 ``jx × jy``（默认100x100），中心泥岩半径 ``radius_mud``，
    含气区半径 ``radius_gas``（中心在 ``gas_x``），毛管平衡迭代 ``step_max`` 步。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        radius_mud: 中心泥岩区半径，m。
        radius_gas: 初始含气区半径，m。
        gas_x: 初始含气区中心的 x 坐标，m。
        s_gas: 含气区的初始气饱和度（0~1）。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        gas_den: 气相密度，kg/m³。
        gas_vis: 气相粘度，Pa·s。
        water_den: 水相密度，kg/m³。
        water_vis: 水相粘度，Pa·s。
        step_max: 毛管平衡迭代步数。
        dt: 每步时间步长，s。
        show_every: 每隔多少步画一张图。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=10~300
        jy: label=y 方向网格数; group=网格; range=10~300
        radius_mud: label=泥岩半径; unit=m; group=几何; range=0~50
        radius_gas: label=含气区半径; unit=m; group=几何; range=0~50
        gas_x: label=含气区中心 x; unit=m; group=几何; range=-50~50
        s_gas: label=含气区气饱和度; group=初始条件; range=0~1
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        temperature: label=温度; unit=K; group=物性; range=250~400
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        gas_den: label=气相密度; unit=kg/m³; group=流体; range=1~1000
        gas_vis: label=气相粘度; unit=Pa·s; group=流体; style=log; range=1e-6~1
        water_den: label=水相密度; unit=kg/m³; group=流体; range=500~1500
        water_vis: label=水相粘度; unit=Pa·s; group=流体; style=log; range=1e-6~1
        step_max: label=迭代步数; unit=步; group=时间推进; range=1~5000
        dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e2~1e8
        show_every: label=绘图间隔; unit=步; group=时间推进; range=1~100

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if radius_mud < 0 or radius_gas < 0:
        raise ValueError(f'半径不能为负，实际 {radius_mud}, {radius_gas}')
    if not -50.0 <= gas_x <= 50.0:
        raise ValueError(f'含气区中心 x 必须在 [-50, 50]，实际 {gas_x}')
    if not 0.0 <= s_gas <= 1.0:
        raise ValueError(f'含气区气饱和度必须在 [0, 1]，实际 {s_gas}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0:
        raise ValueError(f'孔隙模量必须为正，实际 {pore_modulus}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if temperature <= 0:
        raise ValueError(f'温度必须为正，实际 {temperature}')
    if p_init <= 0:
        raise ValueError(f'初始压力必须为正，实际 {p_init}')
    if gas_den <= 0 or gas_vis <= 0 or water_den <= 0 or water_vis <= 0:
        raise ValueError('流体密度和粘度必须为正')
    if step_max < 1:
        raise ValueError(f'迭代步数必须 >= 1，实际 {step_max}')
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    idx_func = lambda x, y, z: get_idx(x, y, z, radius_mud)
    s_func = lambda x, y, z: get_s(x, y, z, radius_gas, gas_x, s_gas)

    model = create(jx, jy, get_idx=idx_func, get_s=s_func,
                   porosity=porosity, pore_modulus=pore_modulus,
                   p_init=p_init, temperature=temperature, perm=perm,
                   gas_den=gas_den, gas_vis=gas_vis,
                   water_den=water_den, water_vis=water_vis)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（100 × 100 m），泥岩半径 {radius_mud:g} m，'
               f'含气区半径 {radius_gas:g} m，毛管平衡 {step_max} 步。')

    solve(model, jx, jy, get_idx=idx_func, radius_mud=radius_mud,
          step_max=step_max, dt=dt, show_every=show_every, logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
