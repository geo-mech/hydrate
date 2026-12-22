# ** desc = '【旧版本】毛管压力驱动的气-水两相运移：100m×100m区域中心圆形泥岩区被四种砂岩包围，五种岩性采用不同毛管压力曲线，模拟流体在毛管力下的再分布'
# ** highlight = '#999999'
# ** legacy = "与 flow_2ph/capillary.py 重复（同 5 条毛管曲线）；以该文件为准"

# 本案例演示毛管力驱动下的两相流（气-水）在多孔介质中的运移过程。
# 物理问题：在一个100m x 100m的二维区域中，初始状态存在两种不同的饱和度分布，
# 在毛管压力的作用下，流体逐渐发生运移和再分布。模型中使用了五种不同的毛管压力
# 曲线（分别对应泥岩和四种砂岩），模拟不同岩性区域中差异化的毛管驱动效应。
# 建模方法：使用tfc（热-流-化学耦合）框架创建渗流模型，通过capillary模块设置
# 毛管压力曲线，并采用迭代方法模拟流体在毛管力驱动下的缓慢运移过程。

from zmlx import FluDef, Seepage, capillary, create_cube, gui, np, point_distance, tfc, tricontourf

# ---------- 毛管压力曲线数据（5种岩性），格式：饱和度 <Tab> 毛管压力(Pa) ----------
# 数据来源为实验测量或经验公式计算，每条曲线定义了一种岩性的毛管压力-饱和度关系。
# 曲线编号0-4分别对应不同的岩性区域。

# 泥岩的毛管压力曲线（曲线ID: 0）
mud = """0.007698294	1930020.672
0.0441305	4270730.329
0.087590542	14003815.37
0.131146363	23172141.89
0.186770428	38537645.32
0.236863215	65745613.48
0.4	97799554.5"""

# 砂岩J的毛管压力曲线（曲线ID: 1）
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

# 砂岩K的毛管压力曲线（曲线ID: 2）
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

# 砂岩P的毛管压力曲线（曲线ID: 3）
sand_P = """0	130170.4545
0.3064	315587.1212
0.4867	508428.0303
0.5329	638825.7576
0.5637	744002.5253
0.5945	929103.5354
0.6363	1241477.273
0.6913	1880555.556"""

# 砂岩T的毛管压力曲线（曲线ID: 4）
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
    获取指定位置处的毛管压力曲线ID（从0开始编号）。

    将二维平面划分为5个区域，每个区域使用不同的毛管压力曲线：
    - 以(50,50)为中心、半径 ``radius`` 以内的圆形区域使用曲线0（泥岩）
    - 其余四个象限分别使用曲线1-4（四种不同类型的砂岩）

    Args:
        x: 位置的 x 坐标，m。
        y: 位置的 y 坐标，m。
        z: 位置的 z 坐标，m。
        radius: 中心圆形（泥岩）区域的半径，m。

    Returns:
        int: 毛管压力曲线索引 (0~4)。

    Modified by DeepSeek, 2026-11-26: 圆心半径（原写死 20）提成参数 ``radius``，
        默认值与改前一致；docstring 改成 Google 风格。
    """
    if point_distance((x, y, z), (50, 50, 0)) < radius:
        return 0  # 中心圆形区域：使用泥岩的毛管压力曲线
    if x < 50:
        if y < 50:
            return 1  # 左下象限：使用砂岩J曲线
        else:
            return 2  # 左上象限：使用砂岩K曲线
    else:
        if y < 50:
            return 3  # 右下象限：使用砂岩P曲线
        else:
            return 4  # 右上象限：使用砂岩T曲线


def get_s(x, y, z, radius=20.0):
    """
    定义初始饱和度分布。

    以(60,50)为中心、半径 ``radius`` 以内为水的聚集区域（初始含水饱和度为1），
    其余区域为气的聚集区域（初始含气饱和度为1）。

    Args:
        x: 位置的 x 坐标，m。
        y: 位置的 y 坐标，m。
        z: 位置的 z 坐标，m。
        radius: 含水区（圆形）半径，m。

    Returns:
        tuple: 两个流体的饱和度向量 (气饱和度, 水饱和度)。

    Modified by DeepSeek, 2026-11-26: 含水区半径（原写死 20）提成参数 ``radius``，
        默认值与改前一致；docstring 改成 Google 风格。
    """
    return (0, 1) if point_distance((x, y, z), (60, 50, 0)) < radius else (1, 0)


def create(n=100, radius=20.0, porosity=0.2, perm=1.0e-14,
           p_init=1.0e6, temperature=280.0):
    """
    创建毛管力驱动渗流模型。

    构建一个100m x 100m的二维网格模型，包含气、水两种流体，
    并设定5个不同区域采用不同的毛管压力曲线，以模拟非均质介质中
    毛管力驱动的两相流运移过程。

    Args:
        n: 每方向的网格单元数（网格节点数为 n + 1）。
        radius: 中心泥岩圆区与含水圆区的半径，m。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。

    Returns:
        Seepage: 创建好的渗流模型对象。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 网格数 / 圆区半径 / 孔隙度 / 渗透率 /
        初始压力 / 温度提到签名里，默认值与改前逐项一致（含 101 个节点、
        r = 20 m、0.2 / 1e-14 / 1e6 / 280）。
    """
    if n < 2:
        raise ValueError(f'每方向网格数必须 >= 2，实际 {n}')
    if radius <= 0:
        raise ValueError(f'圆区半径必须为正，实际 {radius}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if p_init <= 0 or temperature <= 0:
        raise ValueError(f'初始压力 / 温度必须为正，实际 {p_init}, {temperature}')

    # 定义两种流体：气体（低密度、低粘度）和水（高密度、高粘度）
    fludefs = [FluDef(den=50, vis=1.0e-4, name='gas'),
               FluDef(den=1000, vis=1.0e-3, name='water')
               ]

    def get_idx_at(x, y, z):  # 绑定半径后的岩性分区回调
        return get_idx(x, y, z, radius)

    def get_s_at(x, y, z):  # 绑定半径后的初始饱和度回调
        return get_s(x, y, z, radius)

    # 创建100x100的均匀网格，z方向仅一层（二维模拟）
    mesh = create_cube(np.linspace(0, 100, n + 1),
                       np.linspace(0, 100, n + 1),
                       (-0.5, 0.5))
    model = tfc.create(
        mesh=mesh,
        porosity=porosity, pore_modulus=100e6,
        p=p_init, temperature=temperature, perm=perm, s=get_s_at,
        fludefs=fludefs
    )
    # 设置相对渗透率为线性关系（端点值），简化计算
    model.set_kr(saturation=[0, 1], kr=[0, 1])
    # 添加毛管压力设置：指定水相和气相，以及5条不同的毛管压力曲线
    capillary.add_setting(model, fid0='water', fid1='gas', get_idx=get_idx_at,
                          data=[mud, sand_J, sand_K, sand_P, sand_T])
    return model


def show(x, y, z, caption=None):
    """
    绘制云图显示二维标量场分布。

    参数:
        x: x坐标数组
        y: y坐标数组
        z: 标量值数组（绘制为颜色填充）
        caption: 图形标题（可选）
    """
    tricontourf(x, y, z, caption=caption, gui_only=True)


def solve(model: Seepage, radius=20.0, dt=1.0e5, step_max=2000, show_every=30,
          logger=print):
    """
    求解毛管力驱动的渗流过程。

    基于毛细管力驱动的两相流迭代，在 ``step_max`` 个时间步内模拟流体运移，
    每隔 ``show_every`` 步输出当前的饱和度分布。

    Args:
        model: 要求解的渗流模型（Seepage 对象）。
        radius: 中心泥岩圆区与含水圆区的半径，m（只用于初始状态绘图）。
        dt: 单个毛管力时间步的步长，s。
        step_max: 迭代总步数。
        show_every: 每隔多少步输出一次饱和度分布。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: ``dt`` / ``step_max`` / ``show_every`` 不是正数。

    Modified by DeepSeek, 2026-11-26: 把原写死的时间步长 1e5 s、2000 步、
        每 30 步输出提到签名里（默认值与改前一致），打印改走 ``logger``；
        圆区半径 ``radius`` 作为参数传入初始状态绘图。
    """
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    step_max, show_every = int(step_max), int(show_every)
    if step_max < 1:
        raise ValueError(f'迭代步数必须 >= 1，实际 {step_max}')
    if show_every < 1:
        raise ValueError(f'输出间隔必须 >= 1，实际 {show_every}')
    # 获取网格节点的x和y坐标
    x = tfc.get_x(model)
    y = tfc.get_y(model)

    # 显示初始的岩性分区
    show(x, y, [get_idx(x[i], y[i], 0, radius) for i in range(len(x))],
         caption='岩石ID')
    # 显示初始的水饱和度分布
    show(x, y, [get_s(x[i], y[i], 0, radius)[1] for i in range(len(x))],
         caption='初始饱和度')

    # 迭代求解：毛管力驱动流体缓慢运移
    for step in range(step_max):
        gui.break_point()  # 检查GUI中断请求
        capillary.iterate(model, dt=dt)  # 执行一个毛管力时间步
        if step % show_every == 0:
            if logger is not None:
                logger(f'step = {step}')
            show(x, y, tfc.get_v(model, 1), caption='饱和度')  # 显示第1种流体（水）的饱和度


def main(n=100, radius=20.0, porosity=0.2, perm=1.0e-14, p_init=1.0e6,
         temperature=280.0, dt=1.0e5, step_max=2000, show_every=30,
         logger=print):
    """
    主函数：创建毛管力驱动渗流模型并迭代求解。

    Args:
        n: 每方向的网格单元数（网格节点数为 n + 1）。
        radius: 中心泥岩圆区与含水圆区的半径，m。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。
        dt: 单个毛管力时间步的步长，s。
        step_max: 迭代总步数。
        show_every: 每隔多少步输出一次饱和度分布。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26（由原 ``execute`` 改名并参数化）:
        入口改为可直接无参调用的 ``main``，网格 / 圆区半径 / 物性 / 时间步长 /
        迭代步数 / 输出间隔提到签名里，默认值与改前逐项一致。
    """
    if int(step_max) < 1:
        raise ValueError(f'迭代步数必须 >= 1，实际 {step_max}')
    model = create(n=n, radius=radius, porosity=porosity, perm=perm,
                   p_init=p_init, temperature=temperature)
    if logger is not None:
        logger(f'{int(n)} × {int(n)} 网格（{int(n) * int(n)} 个单元），'
               f'圆区 r = {radius:g} m，K = {perm:g} m²，'
               f'步长 {dt:g} s × {int(step_max)} 步。')
    solve(model, radius=radius, dt=dt, step_max=step_max,
          show_every=show_every, logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
