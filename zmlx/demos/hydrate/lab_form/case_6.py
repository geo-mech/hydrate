# ** desc = '实验室尺度CO2水合物合成：注入气体由甲烷替换为CO2，276.15K/1MPa持续注入驱动水合物生成反应'
# ** highlight = '#00bfff'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
"""
=============================================================
CO2水合物合成的实验室尺度数值模拟 (case_6)
=============================================================

物理问题:
    在case_2 (CH4水合物合成) 的基础上，将注入气体从甲烷替换为CO2。
    样品几何不变 (长0.5米，半径0.1米)。初始状态: 孔隙中含自由水
    (h2o=0.6) 和CO2气体 (co2=0.4)。温度276.15K，初始压力1MPa。
    以1.0e-6 m^3/s的速率持续注入CO2气体，驱动CO2水合物生成反应。
    总模拟时长10小时。

建模技术:
    - 柱坐标系网格 (create_cylinder) + swap_yz坐标变换
    - TFC热-流-化耦合求解框架
    - 通过 has_co2=True 启用CO2流体体系和对应的水合物相平衡
    - 注入CO2气体，流体类型为 'insitu' (就地流体)
    - 自适应时间步长: dt_min=1e-4, dt_max=10

与case_2 (CH4合成) 的区别:
    - 注入气体: CH4 -> CO2
    - 初始气相: ch4=0.4 -> co2=0.4
    - 通过 has_co2=True 启用CO2体系
    - CO2水合物的生成条件与CH4水合物不同

关键参数:
    - 孔隙度: 0.3, 渗透率: 1.0e-14 m^2
    - 温度: 276.15K (3°C), 压力: 1MPa
    - 注入速率: 1.0e-6 m^3/s (CO2气体)

物理意义:
    CO2水合物合成在碳捕集与封存 (CCS)、海水淡化和蓄冷技术等领域
    具有广阔的应用前景。通过CO2水合物生成，可将CO2以固体形式固定在
    沉积物孔隙中，实现永久封存。

注意事项:
    此case不针对任何特定实验，仅用于说明实验室尺度水合物合成建模方法。
"""

from zmlx import create_cylinder, gui, hydrate, np, swap_yz, tfc


def create(length=0.5, radius=0.1, jx=50, jr=10,
           porosity=0.3, perm=1.0e-14,
           s_w=0.6, temperature=273.15 + 3.0, p_init=1e6,
           inject_rate=1.0e-6, time_hours=10.0,
           dt_min=1.0e-4, dt_max=10.0, cfl=1.0):
    """
    创建并配置实验室尺度CO2水合物合成的数值模型。

    本函数基于 lab_form/case_2.py (CH4水合物合成) 改造而来，
    将注入气体从甲烷替换为CO2。通过 has_co2=True 启用CO2流体体系。
    展示了同一框架处理不同气体水合物合成的灵活性。

    与case_2 (CH4合成) 的关键区别:
        - 注入流体: CH4 -> CO2
        - 初始气相: ch4 -> co2
        - 通过 has_co2=True 启用CO2体系和相平衡

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数（linspace 点数）。
        jr: 径向网格数（linspace 点数）。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_w: 初始自由水饱和度（其余为 CO2 气体）。
        temperature: 初始温度，K。
        p_init: 初始孔隙压力，Pa。
        inject_rate: CO2 气体注入速率，m³/s。
        time_hours: 总模拟时长，小时。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（体积变化相对容差）。

    Returns:
        model (tfc.Model): 配置完成的TFC耦合模型对象

    注意:
        - CO2水合物的生成条件 (相平衡温度-压力) 与CH4水合物不同
        - 在相同温压条件下，CO2水合物更易生成 (相平衡温度更高)
        - 该模型可用于研究CO2地质封存中的水合物生成行为

    Modified by DeepSeek, 2026-11-26: 把几何 / 物性 / 饱和度 / 温压 / 注入速率 /
        时长 / 步长的常量提到签名里（默认值与改前逐项一致），供示例中心的参数界面使用。
    """
    # 创建柱坐标系网格: 轴向 jx 等分 (0~length), 径向 jr 等分 (0~radius)
    mesh = create_cylinder(x=np.linspace(0, length, jx),
                           r=np.linspace(0, radius, jr))
    # 交换Y和Z轴坐标，使柱体轴向与Z方向对齐
    swap_yz(mesh)

    # 找到上下范围，从而去找到顶底的边界
    z_min, z_max = mesh.get_pos_range(2)

    # 判断是否为顶部边界 (Z方向最大处)
    def is_upper(x, y, z):
        return abs(z - z_max) < 0.0001

    # 定义初始饱和度: 孔隙中含自由水 + CO2气体 (CO2水合物生成的前驱状态)
    def get_s(x, y, z):
        return {'h2o': s_w, 'co2': 1.0 - s_w}

    # 定义体积热容（密度×比热）：顶部边界取极大值（1e20），使边界温度保持在初值；内部 5e6 J/(m³·K)
    def denc(*pos):
        return 1e20 if is_upper(*pos) else 5e6

    # 定义热导率函数 (保留与分解模拟一致的接口)
    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    # 组装水合物模拟的关键字参数
    kw = hydrate.create_kwargs(
        has_co2=True,             # 启用CO2流体体系 (区别于CH4体系)
        gravity=[0, 0, 0],        # 忽略重力影响
        dt_min=dt_min,            # 最小时间步长 (秒)
        dt_max=dt_max,            # 最大时间步长 (秒)
        cfl=cfl,                  # 体积变化相对容差 (适应注入导致的体积膨胀)
        mesh=mesh,                # 网格对象
        porosity=porosity,        # 孔隙度
        pore_modulus=100e6,       # 孔隙模量 (Pa)
        denc=denc,                # 体积热容分布函数
        temperature=temperature,  # 初始温度 (K)
        p=p_init,                 # 初始压力 (Pa)
        s=get_s,                  # 初始饱和度函数 (含CO2气体)
        perm=perm,                # 绝对渗透率 (m^2)
        dist=0.001,               # 换热距离 (m)：取网格尺度的 1/10
        heat_cond=heat_cond,      # 热导率函数
    )
    # 创建TFC耦合模型 (忽略重力相关警告)
    model = tfc.create(**kw,
                       warnings_ignored={'gravity'})

    # 添加注气井: 持续注入CO2气体驱动CO2水合物生成
    tfc.add_injector(
        model, data=dict(
            flu='insitu',          # 流体类型: 采用地层温度的原位流体
            fluid_id='co2',        # 注入流体组分: CO2
            value=inject_rate,     # 注入速率 (m^3/s)
            pos=[0, 0, 0],         # 注入位置: 坐标原点
        ))

    # 配置求解器选项
    model.set_text(
        key='solve',
        text={'show_cells': {'dim0': 0,     # 沿轴向 (第0维) 显示云图剖面
                             'dim1': 2       # 沿Z方向 (第2维) 显示剖面
                             },
              'time_max': time_hours * 3600,  # 最大模拟时间 (秒)
              }
    )
    # 返回模型
    return model


def main(length=0.5, radius=0.1, jx=50, jr=10,
         porosity=0.3, perm=1.0e-14,
         s_w=0.6, temperature=273.15 + 3.0, p_init=1e6,
         inject_rate=1.0e-6, time_hours=10.0,
         dt_min=1.0e-4, dt_max=10.0, cfl=1.0,
         logger=print):
    """
    lab_form/case_6 的主入口函数：CO2 水合物合成（持续注 CO2 气）。

    Args:
        length: 岩心轴向长度，m。
        radius: 岩心半径，m。
        jx: 轴向网格数。
        jr: 径向网格数。
        porosity: 孔隙度。
        perm: 绝对渗透率，m²。
        s_w: 初始自由水饱和度。
        temperature: 初始温度，K。
        p_init: 初始孔隙压力，Pa。
        inject_rate: CO2 气体注入速率，m³/s。
        time_hours: 总模拟时长，小时。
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
    if not 0.0 <= s_w < 1.0:
        raise ValueError(f'自由水饱和度必须在 [0, 1)，实际 {s_w}')
    if not 250.0 <= temperature <= 350.0:
        raise ValueError(f'初始温度必须在 [250, 350] K，实际 {temperature}')
    if p_init <= 0:
        raise ValueError(f'初始压力必须为正，实际 {p_init}')
    if inject_rate <= 0:
        raise ValueError(f'注入速率必须为正，实际 {inject_rate}')
    if time_hours <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_hours}')
    if dt_min <= 0 or dt_max < dt_min or cfl <= 0:
        raise ValueError(
            f'步长 / CFL 不合法，实际 dt_min={dt_min}, dt_max={dt_max}, cfl={cfl}')

    jx, jr = int(jx), int(jr)
    model = create(length=length, radius=radius, jx=jx, jr=jr,
                   porosity=porosity, perm=perm, s_w=s_w,
                   temperature=temperature, p_init=p_init,
                   inject_rate=inject_rate, time_hours=time_hours,
                   dt_min=dt_min, dt_max=dt_max, cfl=cfl)
    if logger is not None:
        logger(f'CO2 合成，岩心 {length:g} m × r {radius:g} m，{jx} × {jr} 网格；'
               f'注气 {inject_rate:.2g} m³/s（共 {inject_rate * time_hours * 3600:.3g} m³），'
               f'初始 {temperature:g} K / {p_init / 1e6:g} MPa，模拟 {time_hours:g} 小时。')
    tfc.solve(model)


if __name__ == '__main__':
    # 创建并求解模型 (GUI窗口保持打开)
    gui.execute(main, close_after_done=False)
