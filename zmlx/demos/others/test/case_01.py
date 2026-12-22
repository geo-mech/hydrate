# ** desc = '【旧版本】一维达西渗流：50m管道左端3MPa、右端1MPa，模拟30天压力场达稳态线性分布，验证达西定律与求解器稳定性'
# ** highlight = '#999999'
# ** legacy = "与 flow_1ph/darcy_1d.py 同类；保留供对照"
#
# 本示例模拟一维达西流动，展示在恒定压差驱动下
# 多孔介质中压力沿流动方向的分布规律。
# 模型为50m长的一维流动管道（截面1m×1m），采用50个网格剖分。
# 左端压力3MPa，右端压力1MPa，形成2MPa的驱动压差。
# 流体为水（密度1000 kg/m^3，粘度1e-3 Pa·s），
# 渗透率1e-14 m^2，孔隙度0.2。
# 模拟时长30天，足够让压力场达到稳态（线性分布）。
# 结果绘制压力沿x轴的分布曲线，理论上应为一条直线，
# 验证达西定律的正确性和求解器的稳定性。

from zmlx import Seepage, as_numpy, create_cube, gui, h2o, np, plot_xy, tfc


def create(n=50, length=50.0, p_left=3.0e6, p_right=1.0e6,
           porosity=0.2, pore_modulus=200.0e6, perm=1.0e-14, cfl=0.2,
           density=1000.0, viscosity=1.0e-3, time_days=30.0):
    """
    创建一维达西流动模型。

    模型为沿x方向的细长管道（长度 ``length``，截面1m×1m），
    两端分别施加 ``p_left`` / ``p_right`` 的恒定压力，模拟达西流动。
    沿x方向均匀剖分为 ``n`` 个节点。

    Args:
        n: x 方向节点数。
        length: 管道长度，m。
        p_left: 左半部分（x < 0）的初始压力，Pa（大孔隙固定压力边界）。
        p_right: 右半部分（x > 0）的初始压力，Pa。
        porosity: 内部孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm: 渗透率，m²。
        cfl: 时间步长的 CFL 限制。
        density: 水的常数密度，kg/m³。
        viscosity: 水的常数粘度，Pa·s。
        time_days: 求解终止时间，天。

    Returns:
        返回创建的Seepage模型对象，包含网格、流体定义和边界条件。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 把节点数、管道长度、两端压力、孔隙度 /
        孔隙模量 / 渗透率、CFL、水密度 / 粘度与求解时长提成带默认值的参数；默认值
        与改前逐项一致（50 / 50 m / 3 MPa / 1 MPa / 0.2 / 200 MPa / 1e-14 m² /
        0.2 / 1000 kg/m³ / 1e-3 Pa·s / 30 天），并补 ValueError 校验。
    """
    if n < 3:
        raise ValueError(f'节点数必须 >= 3，实际 {n}')
    if length <= 0:
        raise ValueError(f'管道长度必须为正，实际 {length}')
    if p_left <= 0 or p_right <= 0:
        raise ValueError(f'边界压力必须为正，实际 {p_left}, {p_right}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm <= 0:
        raise ValueError(f'孔隙模量 / 渗透率必须为正，实际 {pore_modulus}, {perm}')
    if cfl <= 0:
        raise ValueError(f'CFL 数必须为正，实际 {cfl}')
    if not 900.0 <= density <= 1100.0:
        raise ValueError(f'水的密度必须在 [900, 1100] kg/m³，实际 {density}')
    if not 1.0e-5 <= viscosity <= 1.0e-2:
        raise ValueError(f'水的粘度必须在 [1e-5, 1e-2] Pa·s，实际 {viscosity}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    mesh = create_cube(
        x=np.linspace(-0.5 * length, 0.5 * length, n),  # 沿 x 方向的一维管道
        y=[-0.5, 0.5],  # y方向：仅1个单元
        z=[-0.5, 0.5])  # z方向：仅1个单元（形成一维流动通道）
    x_min, x_max = mesh.get_pos_range(0)

    def get_fai(x, y, z):
        """定义孔隙度：两端设极大值以固定压力边界条件"""
        return 1.0e10 if abs(x - x_max) < 0.1 or abs(x - x_min) < 0.1 else porosity

    def get_p(x, y, z):
        """定义初始压力：左半部分与右半部分各取边界压力"""
        return p_left if x < 0 else p_right

    model = tfc.create(
        mesh=mesh,
        cfl=cfl,  # 体积相对变化率限制（时间步长控制）
        fludefs=[h2o.create(name='h2o',  # 使用水作为流体
                            density=density,  # 密度 kg/m^3
                            viscosity=viscosity)],  # 粘度 Pa·s
        porosity=get_fai,  # 函数定义：两端大孔隙固定压力
        pore_modulus=pore_modulus,  # 孔隙模量 Pa
        p=get_p,  # 初始压力分布
        s=1.0,  # 初始饱和度：100%水
        perm=perm  # 渗透率 m^2
    )
    tfc.set_solve(
        model,
        time_max=3600 * 24 * time_days  # 模拟总时长
    )
    return model


def show_model(model: Seepage):
    """
    可视化压力沿x轴的分布曲线。

    提取各单元的压力值，绘制压力-位置关系图。
    对于一维达西流动，稳态时压力应呈线性分布。

    Args:
        model: 待可视化的Seepage渗流模型对象。
    """
    x = as_numpy(model).cells.x  # 提取所有单元的x坐标
    p = as_numpy(model).cells.pre  # 提取所有单元的压力值
    plot_xy(x=x, y=p, xlabel='x', ylabel='p')  # 绘制压力沿x轴的分布


def main(n=50, length=50.0, p_left=3.0e6, p_right=1.0e6, porosity=0.2,
         pore_modulus=200.0e6, perm=1.0e-14, cfl=0.2, density=1000.0,
         viscosity=1.0e-3, time_days=30.0, logger=print):
    """
    主函数：创建一维达西流动模型并求解。

    使用tfc.solve进行瞬态求解，求解过程中实时显示压力分布曲线，
    验证达西定律。

    Args:
        n: x 方向节点数。
        length: 管道长度，m。
        p_left: 左半部分的初始压力，Pa。
        p_right: 右半部分的初始压力，Pa。
        porosity: 内部孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm: 渗透率，m²。
        cfl: 时间步长的 CFL 限制。
        density: 水的常数密度，kg/m³。
        viscosity: 水的常数粘度，Pa·s。
        time_days: 求解终止时间，天。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Modified by DeepSeek, 2026-11-26: 改为直接调用 tfc.solve（不再在函数体里
        嵌套 gui.execute），全部参数透传给 create()，打印统一走 logger。
    """
    model = create(n=n, length=length, p_left=p_left, p_right=p_right,
                   porosity=porosity, pore_modulus=pore_modulus, perm=perm,
                   cfl=cfl, density=density, viscosity=viscosity,
                   time_days=time_days)
    if logger is not None:
        logger(f'一维达西流动：{n} 个节点 / {length:g} m，'
               f'{p_left / 1e6:g} MPa → {p_right / 1e6:g} MPa，'
               f'模拟 {time_days:g} 天。')
    tfc.solve(model,
              extra_plot=lambda: show_model(model))  # 求解过程中实时显示压力分布


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
