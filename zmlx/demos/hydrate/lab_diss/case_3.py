# ** desc = 'CH4水合物降压分解（气相饱和版）：孔隙初始为甲烷气(0.6)+水合物(0.4)、无自由水相，276.15K/4MPa条件下模拟分解'
# ** highlight = '#00bfff'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
"""
=============================================================
CH4水合物降压分解的实验室尺度数值模拟 (case_3 - 气相饱和条件)
=============================================================

物理问题:
    在case_2的基础上，将初始孔隙流体由水饱和改为甲烷气饱和。
    样品几何不变 (长0.5米，半径0.1米)。初始状态: 孔隙中充满甲烷气
    (ch4=0.6) 和甲烷水合物 (ch4_hydrate=0.4)，无自由水相。
    初始温度276.15K，初始压力4MPa，生产压力0.3MPa，模拟时长3天。

建模技术:
    - 柱坐标系网格 + swap_yz变换
    - 虚拟生产单元实现边界控制
    - TFC热-流-化耦合求解框架
    - 自适应时间步长 (dt_min=1e-4, dt_max=10)

与case_2的区别:
    - 初始饱和度: {h2o: 0.6, ch4_hydrate: 0.4} -> {ch4: 0.6, ch4_hydrate: 0.4}
    - 孔隙中无水相存在，仅为气相和水合物相
    - 该条件模拟气藏中水合物分解的初期行为

关键参数:
    - 孔隙度: 0.3, 渗透率: 1.0e-14 m^2
    - 温度: 276.15K (3°C), 压力: 4MPa

物理意义:
    模拟不含自由水的含气水合物储层在降压过程中的分解行为，
    考察气相饱和度对分解速率和传热传质的影响。

注意事项:
    此case不针对任何特定实验，仅用于说明实验室尺度水合物分解建模方法。
    since 2025-2-6
"""

from zmlx import add_cell_face, create_cylinder, gui, hydrate, np, swap_yz, tfc


def create(length=0.5, radius=0.1, jx=50, jr=10,
           porosity=0.3, perm=1.0e-14,
           s_hyd=0.4, temperature=273.15 + 3.0, p_init=4e6, p_prod=0.3e6,
           time_days=3.0, dt_min=1.0e-4, dt_max=10.0, cfl=0.1):
    """
    创建并配置实验室尺度CH4水合物降压分解的数值模型 (气相饱和条件)。

    本函数与 case_2 结构相同，但初始饱和度改为甲烷气饱和而非水饱和:
        - 初始: ch4 + ch4_hydrate (孔隙中无自由水相)
        - 展示框架处理不同初始流体分布的能力
        - 模拟气藏中不含自由水情况下的水合物分解行为

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数（linspace 点数）。
        jr: 径向网格数（linspace 点数）。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_hyd: 初始水合物饱和度（其余为甲烷气）。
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
        - 气相饱和条件下，水合物分解后释放的气体可自由流动
        - 由于无水相存在，相对渗透率行为和毛细管压力与水饱和情况不同
        - 该场景对应于低含水饱和度的天然气水合物藏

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

    # 定义初始饱和度: 虚拟单元全水，其余单元为甲烷气 + 水合物 (无水相)
    def get_s(x, y, z):
        if is_prod(x, y, z):
            return {'h2o': 1}
        else:
            return {'ch4': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    # 定义体积热容（密度×比热）：顶部边界取极大值（1e20），使边界温度保持在初值；内部 5e6 J/(m³·K)
    def denc(*pos):
        return 1e20 if is_upper(*pos) else 5e6

    # 定义热导率: 确保不会有热量通过用于生产的虚拟的cell传递过来.
    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    # 组装水合物模拟的关键字参数
    kw = hydrate.create_kwargs(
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
        s=get_s,                  # 初始饱和度函数 (气相饱和)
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
    case_3 的主入口函数：气相饱和条件下的 CH4 水合物降压分解。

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
               f'气相饱和（无自由水），初始 {temperature:g} K / {p_init / 1e6:g} MPa，'
               f'背压 {p_prod / 1e6:g} MPa，模拟 {time_days:g} 天。')
    tfc.solve(model)


if __name__ == '__main__':
    # 创建并求解模型 (GUI窗口保持打开)
    gui.execute(main, close_after_done=False)
