# ** desc = '静水压力场：50m水平管道施加x方向重力，初始2MPa均匀压力逐渐演化为线性静水压力梯度'
# ** highlight = '#999999'
# ** style = "可统一写法：用 tfc.get_p / tfc.get_x 替代 as_numpy(model).cells"
#
# 本示例模拟在重力作用下的静水压力场分布。
# 模型为50m长的水平管道，但施加了x方向的重力加速度（-10 m/s^2），
# 模拟在重力场中流体柱的压力分布。
# 流体为水（密度1000 kg/m^3，粘度1e-3 Pa·s），
# 渗透率1e-14 m^2，孔隙度0.2。
# 初始压力为2MPa，在重力作用下压力沿x轴呈线性梯度分布。
# 模拟时长30天，压力从初始均匀分布逐渐演化为静水压力梯度分布，
# 理论上压力梯度为ρg = 1000×10 = 10000 Pa/m。
# 本例展示了zmlx中重力项的处理方法，对于理解地下流体
# 在重力作用下的分布具有重要意义。

from zmlx import Seepage, as_numpy, create_cube, gui, h2o, np, plot_xy, tfc


def create(n=50, length=50.0, p_init=2.0e6, gravity_x=-10.0,
           porosity=0.2, pore_modulus=200.0e6, perm=1.0e-14, cfl=0.2,
           density=1000.0, viscosity=1.0e-3, time_days=30.0):
    """
    创建静水压力场模型。

    模型为沿x方向的细长管道，施加x方向重力加速度，
    模拟流体在重力作用下的静水压力分布。
    初始压力均匀为 ``p_init``，在重力作用下逐渐形成线性压力梯度。

    Args:
        n: x 方向节点数。
        length: 管道长度，m。
        p_init: 初始均匀压力，Pa。
        gravity_x: x 方向重力加速度，m/s²（负值指向 x 负方向）。
        porosity: 均匀孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm: 渗透率，m²。
        cfl: 时间步长的 CFL 限制。
        density: 水的常数密度，kg/m³。
        viscosity: 水的常数粘度，Pa·s。
        time_days: 求解终止时间，天。

    Returns:
        返回创建的Seepage模型对象。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 把节点数、管道长度、初始压力、重力加速度、
        孔隙度 / 孔隙模量 / 渗透率、CFL、水密度 / 粘度与求解时长提成带默认值的
        参数；默认值与改前逐项一致（50 / 50 m / 2 MPa / -10 m/s² / 0.2 /
        200 MPa / 1e-14 m² / 0.2 / 1000 kg/m³ / 1e-3 Pa·s / 30 天），并补
        ValueError 校验。
    """
    if n < 3:
        raise ValueError(f'节点数必须 >= 3，实际 {n}')
    if length <= 0:
        raise ValueError(f'管道长度必须为正，实际 {length}')
    if p_init <= 0:
        raise ValueError(f'初始压力必须为正，实际 {p_init}')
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
        z=[-0.5, 0.5])  # z方向：仅1个单元（一维问题）

    model = tfc.create(
        mesh=mesh,
        cfl=cfl,  # 体积相对变化率限制
        fludefs=[h2o.create(  # 使用水作为流体
            name='h2o',
            density=density,  # 密度 kg/m^3
            viscosity=viscosity)],  # 粘度 Pa·s
        porosity=porosity,  # 均匀孔隙度
        pore_modulus=pore_modulus,  # 孔隙模量 Pa
        p=p_init,  # 初始均匀压力
        s=1.0,  # 初始饱和度100%水
        perm=perm,  # 渗透率 m^2
        gravity=[gravity_x, 0, 0],  # x方向重力加速度
    )
    tfc.set_solve(model,
                  time_max=3600 * 24 * time_days  # 模拟总时长
                  )
    return model


def show_model(model: Seepage):
    """
    可视化静水压力沿x轴的分布曲线。

    提取各单元的压力值，绘制压力-位置关系图。
    稳态时压力应呈线性梯度分布，梯度为ρg。

    Args:
        model: 待可视化的Seepage渗流模型对象。
    """
    x = as_numpy(model).cells.x  # 提取所有单元的x坐标
    p = as_numpy(model).cells.pre  # 提取所有单元的压力值
    plot_xy(x=x, y=p, xlabel='x', ylabel='p')  # 绘制压力沿x轴的分布


def main(n=50, length=50.0, p_init=2.0e6, gravity_x=-10.0, porosity=0.2,
         pore_modulus=200.0e6, perm=1.0e-14, cfl=0.2, density=1000.0,
         viscosity=1.0e-3, time_days=30.0, logger=print):
    """
    主函数：创建静水压力模型并求解。

    使用tfc.solve进行瞬态求解，求解过程中实时显示压力分布曲线的演化。

    Args:
        n: x 方向节点数。
        length: 管道长度，m。
        p_init: 初始均匀压力，Pa。
        gravity_x: x 方向重力加速度，m/s²。
        porosity: 均匀孔隙度。
        pore_modulus: 孔隙模量，Pa。
        perm: 渗透率，m²。
        cfl: 时间步长的 CFL 限制。
        density: 水的常数密度，kg/m³。
        viscosity: 水的常数粘度，Pa·s。
        time_days: 求解终止时间，天。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Modified by DeepSeek, 2026-11-26: 全部参数透传给 create()，打印统一走 logger。
    """
    model = create(n=n, length=length, p_init=p_init, gravity_x=gravity_x,
                   porosity=porosity, pore_modulus=pore_modulus, perm=perm,
                   cfl=cfl, density=density, viscosity=viscosity,
                   time_days=time_days)
    if logger is not None:
        logger(f'静水压力场：{n} 个节点 / {length:g} m，'
               f'初始 {p_init / 1e6:g} MPa，重力 {gravity_x:g} m/s²，'
               f'模拟 {time_days:g} 天。')
    tfc.solve(
        model,
        extra_plot=lambda: show_model(model))  # 求解过程中实时显示压力分布


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
