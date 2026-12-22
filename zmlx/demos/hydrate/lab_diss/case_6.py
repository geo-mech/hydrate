# ** desc = '【参考】实验室尺度的co2水合物分解过程模拟 (仅供参考) 基于case_2的微调'
# ** highlight = '#00bfff'
# ** legacy = "基于 lab_diss/case_2.py 微调，仅作参考"
"""
=============================================================
CO2水合物降压分解的实验室尺度数值模拟 (case_6)
=============================================================

物理问题:
    在case_2的基础上，将甲烷水合物替换为CO2水合物。
    样品几何不变 (长0.5米，半径0.1米)。初始状态: 孔隙中含自由水
    (h2o=0.6) 和CO2水合物 (co2_hydrate=0.4)。初始温度276.15K，
    初始压力4MPa，生产压力0.3MPa，模拟时长3天。

建模技术:
    - 柱坐标系网格 + swap_yz变换
    - 虚拟生产单元实现边界控制
    - TFC热-流-化耦合求解框架
    - 通过 has_co2=True 启用CO2流体体系
    - 自适应时间步长 (dt_min=1e-4, dt_max=10)

与case_2的区别:
    - 水合物类型: CH4水合物 -> CO2水合物
    - 通过 hydrate.create_kwargs(has_co2=True) 启用CO2体系
    - CO2水合物的相平衡条件和热力学性质与CH4水合物不同
    - 展示了框架处理不同气体水合物的灵活性

关键参数:
    - 孔隙度: 0.3, 渗透率: 1.0e-14 m^2
    - 温度: 276.15K, 压力: 4MPa (初始) / 0.3MPa (生产)

物理意义:
    CO2水合物的研究在碳捕集与封存 (CCS) 领域具有重要应用。
    通过对比CH4和CO2水合物的分解行为，可评估CO2-CH4置换开采的可行性。

注意事项:
    此case不针对任何特定实验，仅用于说明实验室尺度水合物分解建模方法。
    since 2025-3-20
"""

from zmlx import add_cell_face, create_cylinder, gui, hydrate, np, swap_yz, tfc


def create(length=0.5, radius=0.1, jx=50, jr=10,
           porosity=0.3, perm=1.0e-14,
           s_hyd=0.4, temperature=273.15 + 3.0, p_init=4e6, p_prod=0.3e6,
           time_days=3.0, dt_min=1.0e-4, dt_max=10.0, cfl=0.1):
    """
    创建并配置实验室尺度CO2水合物降压分解的数值模型。

    本函数基于case_2 (CH4水合物分解) 进行改造，将水合物类型从
    CH4水合物替换为CO2水合物。几何参数、温压条件和生产策略不变。
    展示了同一框架处理不同气体水合物类型的灵活性。

    与case_2的关键区别:
        - 通过 hydrate.create_kwargs(has_co2=True) 启用CO2流体体系
        - 初始水合物饱和度: co2_hydrate (而非 ch4_hydrate)
        - CO2水合物的相平衡曲线和热力学参数与CH4水合物不同

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数（linspace 点数）。
        jr: 径向网格数（linspace 点数）。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_hyd: 初始 CO2 水合物饱和度（其余为自由水）。
        temperature: 初始温度，K。
        p_init: 初始孔隙压力，Pa。
        p_prod: 生产端恒定压力（背压），Pa。
        time_days: 总模拟时长，天。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（体积变化相对容差）。

    Returns:
        model (tfc.Model): 配置完成的TFC耦合模型对象

    注意:
        - CO2水合物在相同温压条件下比CH4水合物更稳定
        - 该模型可用于对比分析CO2和CH4水合物分解行为的差异

    Modified by DeepSeek, 2026-11-26: 把几何 / 物性 / 饱和度 / 温压 / 时长 /
        步长的常量提到签名里（默认值与改前逐项一致），供示例中心的参数界面使用。
    """
    # 创建柱坐标系网格: 轴向 jx 等分 (0~length), 径向 jr 等分 (0~radius)
    mesh = create_cylinder(x=np.linspace(0, length, jx),
                           r=np.linspace(0, radius, jr))
    # 交换Y和Z轴坐标，使柱体轴向与Z方向对齐
    swap_yz(mesh)

    # 添加虚拟的cell和face用于生产 (大体积/面积以减小局部流动阻力)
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

    # 定义初始饱和度: 虚拟单元全水，其余单元含自由水 + CO2水合物
    def get_s(x, y, z):
        if is_prod(x, y, z):
            return {'h2o': 1}
        else:
            return {'h2o': 1.0 - s_hyd, 'co2_hydrate': s_hyd}

    # 定义体积热容（密度×比热）：顶部边界取极大值（1e20），使边界温度保持在初值；内部 5e6 J/(m³·K)
    def denc(*pos):
        return 1e20 if is_upper(*pos) else 5e6

    # 定义热导率: 确保不会有热量通过用于生产的虚拟的cell传递过来.
    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    # 组装水合物模拟的关键字参数
    kw = hydrate.create_kwargs(
        has_co2=True,             # 启用CO2流体体系 (区别于CH4体系)
        gravity=[0, 0, 0],        # 忽略重力影响
        dt_min=dt_min,            # 最小时间步长 (秒)
        dt_max=dt_max,            # 最大时间步长 (秒)
        cfl=cfl,                  # 体积变化相对容差
        mesh=mesh,                # 网格对象
        porosity=porosity,        # 孔隙度
        pore_modulus=100e6,       # 孔隙模量 (Pa)
        denc=denc,                # 体积热容分布函数
        temperature=temperature,  # 初始温度 (K)
        p=p_init,                 # 初始压力 (Pa)
        s=get_s,                  # 初始饱和度函数 (含CO2水合物)
        perm=perm,                # 绝对渗透率 (m^2)
        dist=0.001,               # 换热距离 (m)：取网格尺度的 1/10
        heat_cond=heat_cond,      # 热导率函数
        prods=[{'index': -1,      # 生产井: 连接最后一个单元
                't': [0, 1e20],   # 从0时刻到无穷大持续生产
                'p': [p_prod, p_prod]}]  # 恒定生产压力
    )
    # 创建TFC耦合模型 (忽略重力相关警告)
    model = tfc.create(**kw,
                       warnings_ignored={'gravity'})

    # 配置求解器选项
    model.set_text(
        key='solve',
        text={'monitor': {'cell_ids': [model.cell_number - 1]},  # 监控虚拟生产单元的状态
              'show_cells': {'dim0': 0,           # 沿轴向显示剖面
                             'dim1': 2,            # 沿Z方向显示剖面
                             'mask': tfc.get_cell_mask(
                                 model=model, yr=[-1, 1])},  # Y∈[-1,1]范围内的单元格
              'time_max': time_days * 24 * 3600,   # 最大模拟时间 (秒)
              }
    )

    # 返回模型
    return model


def main(length=0.5, radius=0.1, jx=50, jr=10,
         porosity=0.3, perm=1.0e-14,
         s_hyd=0.4, temperature=273.15 + 3.0, p_init=4e6, p_prod=0.3e6,
         time_days=3.0, dt_min=1.0e-4, dt_max=10.0, cfl=0.1,
         logger=print):
    """
    case_6 的主入口函数：实验室尺度 CO2 水合物降压分解。

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数。
        jr: 径向网格数。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_hyd: 初始 CO2 水合物饱和度。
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
        logger(f'CO2 水合物，岩心 {length:g} m × r {radius:g} m，{jx} × {jr} 网格；'
               f'初始 {temperature:g} K / {p_init / 1e6:g} MPa，'
               f'背压 {p_prod / 1e6:g} MPa，模拟 {time_days:g} 天。')
    tfc.solve(model)


if __name__ == '__main__':
    # 创建并求解模型 (GUI窗口保持打开)
    gui.execute(main, close_after_done=False)
