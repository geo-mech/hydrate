# ** desc = '实验室尺度CH4水合物降压分解：岩心长0.5m、半径0.1m、初始饱和度40%、285K/10MPa，一端3MPa背压，TFC耦合模拟3天'
# ** highlight = '#00bfff'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
"""
=============================================================
CH4水合物降压分解的实验室尺度数值模拟 (case_1)
=============================================================

物理问题:
    本模型模拟圆柱形岩心样品中甲烷水合物的降压分解过程。
    样品长0.5米，半径0.1米，初始水合物饱和度40%，初始温度285K，
    初始压力10MPa。通过在样品一端施加3MPa的背压，模拟降压开采过程。
    总模拟时长3天 (3 x 24 x 3600 秒)。

建模技术:
    - 采用柱坐标系网格 (create_cylinder)，通过swap_yz转换为标准坐标
    - 使用虚拟生产单元 (add_cell_face) 实现边界条件控制
    - 采用TFC (Thermal-Flow-Chemical) 耦合框架进行热-流-化多场耦合求解
    - 自适应时间步长: dt_min=1e-4, dt_max=10
    - 虚拟单元的导热系数设为0，避免热量从生产端异常传递
    - 虚拟生产单元以较大体积/面积降低流动阻力，配合恒定生产压力实现定压边界

关键参数:
    - 孔隙度: 0.3
    - 绝对渗透率: 1.0e-14 m^2 (约10 mD)
    - 孔隙模量: 100 MPa
    - 初始含水饱和度: 0.6, 初始水合物饱和度: 0.4

注意事项:
    此case不针对任何特定实验，仅用于说明实验室尺度水合物分解建模方法。
    since 2025-2-6
"""

from zmlx import add_cell_face, create_cylinder, gui, hydrate, np, swap_yz, tfc


def create(length=0.5, radius=0.1, jx=50, jr=10,
           porosity=0.3, perm=1.0e-14,
           s_hyd=0.4, temperature=285.0, p_init=10e6, p_prod=3e6,
           time_days=3.0, dt_min=1.0e-4, dt_max=10.0, cfl=0.1):
    """
    创建并配置实验室尺度CH4水合物降压分解的数值模型。

    该函数完成以下工作:
        1. 生成柱形网格 (轴向 jx 等分、径向 jr 等分)
        2. 添加虚拟生产单元，用于施加背压边界条件
        3. 定义初始饱和度、密度和热导率空间分布函数
        4. 调用 hydrate.create_kwargs 组装水合物模拟参数
        5. 创建 TFC 模型实例并设置求解器选项

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数（linspace 点数）。
        jr: 径向网格数（linspace 点数）。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_hyd: 初始水合物饱和度（其余为自由水）。
        temperature: 初始温度，K。
        p_init: 初始孔隙压力，Pa。
        p_prod: 生产端恒定压力（背压），Pa。
        time_days: 总模拟时长，天。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（体积变化相对容差）。

    Returns:
        model (tfc.Model): 配置完成的TFC耦合模型对象，可直接传入 tfc.solve() 求解

    注意:
        - 虚拟生产单元的体积和面积设置较大，以减小局部流动阻力
        - 上层边界 (is_upper) 取极大体积热容（1e20），使边界温度保持在初值

    Modified by DeepSeek, 2026-11-26: 把几何 / 物性 / 饱和度 / 温压 / 时长 /
        步长的常量提到签名里（默认值与改前逐项一致），供示例中心的参数界面使用。
    """
    # 创建柱坐标系网格: 轴向 jx 等分 (0~length), 径向 jr 等分 (0~radius)
    mesh = create_cylinder(x=np.linspace(0, length, jx),
                           r=np.linspace(0, radius, jr))
    # 交换Y和Z轴坐标，使柱体轴向与Z方向对齐 (便于后续边界处理)
    swap_yz(mesh)

    # 添加虚拟的cell和face用于生产 (位于偏移位置，大体积/面积以减小阻力)
    add_cell_face(mesh, pos=[0, 0, 0], offset=[0, 10, 0], vol=1000,
                  area=5, length=1)

    # 找到上下范围，从而去找到顶底的边界
    z_min, z_max = mesh.get_pos_range(2)

    # 判断是否为顶部边界 (Z方向最大处)
    def is_upper(x, y, z):
        return abs(z - z_max) < 0.0001

    # 判断是否为生产虚拟单元 (Y方向偏移10m处)
    def is_prod(x, y, z):
        return abs(y - 10) < 0.1

    # 定义初始饱和度分布: 生产单元全水，其余单元含自由水 + 水合物
    def get_s(x, y, z):
        if is_prod(x, y, z):
            return {'h2o': 1}
        else:
            return {'h2o': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    # 定义体积热容（密度×比热）：顶部边界取极大值（1e20），使边界温度保持在初值；内部 5e6 J/(m³·K)
    def denc(*pos):
        return 1e20 if is_upper(*pos) else 5e6

    # 定义热导率: 确保不会有热量通过用于生产的虚拟的cell传递过来.
    # abs(y)<2 为实体区域 (正常导热)，其余 (虚拟单元区域) 导热系数为0
    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    # 组装水合物模拟的关键字参数
    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0],       # 忽略重力 (实验室尺度，方向影响小)
        dt_min=dt_min,           # 最小时间步长 (秒)，捕捉快速动力学变化
        dt_max=dt_max,           # 最大时间步长 (秒)，提高计算效率
        cfl=cfl,                 # 体积变化相对容差，控制迭代精度
        mesh=mesh,               # 网格对象
        porosity=porosity,       # 孔隙度
        pore_modulus=100e6,      # 孔隙模量 (Pa)，控制孔隙压缩性
        denc=denc,               # 体积热容分布函数
        temperature=temperature,  # 初始温度 (K)
        p=p_init,                # 初始压力 (Pa)
        s=get_s,                 # 初始饱和度函数
        perm=perm,               # 绝对渗透率 (m^2)
        dist=0.001,              # 换热距离 (m)：取网格尺度的 1/10
        heat_cond=heat_cond,     # 热导率函数
        prods=[{'index': -1,      # 生产井: 连接最后一个单元 (虚拟单元)
                't': [0, 1e20],   # 时间序列 (从0到无穷大)
                'p': [p_prod, p_prod]}]  # 恒定生产压力
    )
    # 创建TFC耦合模型
    model = tfc.create(**kw)

    # 配置求解器选项
    model.set_text(
        key='solve',
        text={'monitor': {'cell_ids': [model.cell_number - 1]},  # 监控最后一个单元 (虚拟生产单元) 的状态
              'show_cells': {'dim0': 0,           # 沿轴向 (第0维) 显示剖面
                             'dim1': 2,            # 沿Z方向 (第2维) 显示剖面
                             'mask': tfc.get_cell_mask(
                                 model=model, yr=[-1, 1])},  # 仅显示Y在[-1,1]范围的单元格
              'time_max': time_days * 24 * 3600,   # 最大模拟时间 (秒)
              }
    )
    # 返回模型
    return model


def main(length=0.5, radius=0.1, jx=50, jr=10,
         porosity=0.3, perm=1.0e-14,
         s_hyd=0.4, temperature=285.0, p_init=10e6, p_prod=3e6,
         time_days=3.0, dt_min=1.0e-4, dt_max=10.0, cfl=0.1,
         logger=print):
    """
    case_1 的主入口函数：岩心尺度 CH4 水合物降压分解。

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数。
        jr: 径向网格数。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_hyd: 初始水合物饱和度。
        temperature: 初始温度，K。
        p_init: 初始孔隙压力，Pa。
        p_prod: 生产端背压，Pa。
        time_days: 总模拟时长，天。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26: 新增无参可调入口（原 demo 只有
        ``gui.execute(lambda: tfc.solve(create()))``）。
    """
    if length <= 0 or radius <= 0:
        raise ValueError(f'岩心尺寸必须为正，实际 {length} m, {radius} m')
    if int(jx) < 2 or int(jr) < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jr={jr}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if not 0.0 <= s_hyd < 1.0:
        raise ValueError(f'水合物饱和度必须在 [0, 1)，实际 {s_hyd}')
    if not 250.0 <= temperature <= 350.0:
        raise ValueError(f'初始温度必须在 [250, 350] K，实际 {temperature}')
    if p_init <= 0 or not 0 < p_prod < p_init:
        raise ValueError(f'压力不合法，实际 p_init={p_init}, p_prod={p_prod}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')
    if dt_min <= 0 or dt_max < dt_min or cfl <= 0:
        raise ValueError(
            f'步长 / CFL 不合法，实际 dt_min={dt_min}, dt_max={dt_max}, cfl={cfl}')

    jx, jr = int(jx), int(jr)
    model = create(length=length, radius=radius, jx=jx, jr=jr,
                   porosity=porosity, perm=perm, s_hyd=s_hyd,
                   temperature=temperature, p_init=p_init, p_prod=p_prod,
                   time_days=time_days, dt_min=dt_min, dt_max=dt_max, cfl=cfl)
    if logger is not None:
        logger(f'岩心 {length:g} m × r {radius:g} m，{jx} × {jr} 网格；'
               f'初始 {temperature:g} K / {p_init / 1e6:g} MPa，'
               f'背压 {p_prod / 1e6:g} MPa，模拟 {time_days:g} 天。')
    tfc.solve(model)


if __name__ == '__main__':
    # 创建并求解模型 (求解完毕后GUI窗口保持打开，便于查看结果)
    gui.execute(main, close_after_done=False)
