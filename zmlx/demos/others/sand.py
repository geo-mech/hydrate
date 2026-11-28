# ** desc = '含砂流体流动：50m×50m区域100×100网格，左下角3MPa注入井，水携砂运移与沉积，压力梯度控制固砂-悬浮砂转化（注：仍在测试中）'
# ** highlight = '#999999'
#
# 本示例模拟含砂流体在多孔介质中的流动过程，涉及三种组分：
#   - 水（h2o）：载液
#   - 悬浮砂（flu_sand）：随水流运移的固体颗粒
#   - 固体砂（sol_sand）：沉积在孔隙中的固体骨架
# 模型为50m×50m的二维区域，采用100×100网格剖分。
# 在左下角设置注入井（3MPa注入），其余区域初始压力1MPa，
# 初始饱和度：水90%，固体砂10%。
# 本模型使用sand_config模块定义砂的启动-运移-沉积过程，
# 通过压力梯度控制砂从固相到悬浮相的转化，模拟出砂现象。
# 注意：本示例仍在测试中，功能尚未完全完成。

from zmlx import (
    FluDef,
    Interp1,
    Seepage,
    as_numpy,
    create_cube,
    gui,
    np,
    sand_config,
    tfc,
    tricontourf,
)


def create(n=100, size=50.0, porosity=0.2, perm=1.0e-14,
           p_init=1.0e6, p_inj=3.0e6, cfl=0.2, pore_modulus=200.0e6,
           s_sol=0.1, time_years=30.0):
    """
    创建一个含砂流体流动模型。

    模型为 ``size`` × ``size`` 的二维区域（厚度 1 m），左下角设置注水井
    （``p_inj`` 注入），其余区域初始压力 ``p_init``。包含三种组分：水、
    悬浮砂和固体沉积砂。使用sand_config模块处理砂的启动（固相→悬浮相）和
    运移过程。

    注水驱动孔隙水流动，当压力梯度超过临界值时，固体砂启动进入
    悬浮状态并随水流运移。通过自定义属性i0和i1控制各组分
    的启动特性。

    Args:
        n: 每个方向的网格数（节点数）。
        size: 区域边长，m（x / y 方向范围均为 0 ~ size）。
        porosity: 内部孔隙度（边界与注入井处用大孔隙固定压力）。
        perm: 渗透率，m²。
        p_init: 其余区域的初始压力，Pa。
        p_inj: 左下角注入井的初始压力，Pa。
        cfl: 时间步长的 CFL 限制。
        pore_modulus: 孔隙模量，Pa。
        s_sol: 初始固体砂饱和度（水为 ``1 - s_sol``）。
        time_years: 求解终止时间，年。

    Returns:
        返回创建的Seepage模型对象。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 把网格数、区域尺寸、孔隙度 / 渗透率 /
        孔隙模量、初始压力与注入压力、CFL、初始固体砂饱和度与求解时长提成带
        默认值的参数；默认值与改前逐项一致（100×100 网格 / 50 m / 0.2 /
        1e-14 m² / 1 MPa / 3 MPa / 0.2 / 200 MPa / 0.1 / 30 年），并补
        ValueError 校验。物理公式与砂启动曲线未改。
    """
    if n < 3:
        raise ValueError(f'网格数必须 >= 3，实际 {n}')
    if size <= 0:
        raise ValueError(f'区域边长必须为正，实际 {size}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if p_init <= 0 or p_inj <= 0:
        raise ValueError(f'初始压力 / 注入压力必须为正，实际 {p_init}, {p_inj}')
    if cfl <= 0:
        raise ValueError(f'CFL 数必须为正，实际 {cfl}')
    if pore_modulus <= 0:
        raise ValueError(f'孔隙模量必须为正，实际 {pore_modulus}')
    if not 0.0 <= s_sol < 1.0:
        raise ValueError(f'固体砂饱和度必须在 [0, 1)，实际 {s_sol}')
    if time_years <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_years}')

    mesh = create_cube(x=np.linspace(0, size, n),  # x方向：0~size
                       y=np.linspace(0, size, n),  # y方向：0~size
                       z=[0, 1])  # z方向厚度1m

    # 所有流体组分的定义
    fludefs = [FluDef.create(defs=[
        FluDef(den=1000, vis=0.001, specific_heat=1000, name='h2o'),  # 水：密度1000，粘度0.001
        FluDef(den=1000, vis=0.001, specific_heat=1000,
               name='flu_sand')],  # 悬浮砂：密度1000，粘度与水相同
        name='flu'),  # 流体相（包含水和悬浮砂两种组分）
        FluDef(den=1000, vis=1e30, specific_heat=1000,
               name='sol_sand')  # 固体沉积砂：极高粘度，不发生流动
    ]

    x_min, x_max = mesh.get_pos_range(0)  # x方向坐标范围
    y_min, y_max = mesh.get_pos_range(0)  # y方向坐标范围

    def get_fai(x, y, z):
        """定义孔隙度：边界和注入井处设极大值固定压力"""
        if abs(x - x_max) < 0.1 or abs(y - y_max) < 0.1:
            return 1e10  # 上/右边界：大孔隙固定压力
        if abs(x - x_min) < 0.1 and abs(y - y_min) < 0.1:
            return 1e10  # 左下角注入井位置：大孔隙固定压力
        else:
            return porosity  # 正常孔隙度

    def get_p(x, y, z):
        """定义初始压力：注入井处取注入压力，其余区域取初始压力"""
        if abs(x - x_min) < 0.1 and abs(y - y_min) < 0.1:
            return p_inj  # 左下角注入井
        else:
            return p_init  # 其余区域

    def get_k(x, y, z):
        return perm

    def get_s(x, y, z):
        """定义初始饱和度：水与固体砂按 s_sol 分配"""
        return {'h2o': 1.0 - s_sol, 'sol_sand': s_sol}

    model = tfc.create(mesh=mesh, cfl=cfl,
                       fludefs=fludefs,
                       porosity=get_fai, pore_modulus=pore_modulus,
                       p=get_p, s=get_s, perm=get_k,
                       has_solid=True  # 启用固体相支持，追踪固体沉积
                       )

    tfc.set_solve(model,
                  show_cells={'dim0': 0, 'dim1': 1, 'show_t': False},  # 显示xy平面，不显示温度
                  time_max=3600 * 24 * 365 * time_years  # 模拟总时长
                  )

    # 添加压力梯度到饱和度变化率的映射曲线（砂启动函数）
    x = [0, 0.01e6, 0.03e6, 0.1e6]  # 压力梯度阈值（Pa/m）
    y0 = [0, 0.0, 0.0, 0.1]  # 曲线0：固相→悬浮相转化率
    y1 = [0, 0.0001, 0.001, 0.2]  # 曲线1：悬浮相浓度变化率

    model.set_curve(index=0, curve=Interp1(x=x, y=y0))  # 设置曲线0（用于组分0的启动）
    model.set_curve(index=1, curve=Interp1(x=x, y=y1))  # 设置曲线1（用于组分1的启动）

    idx = model.reg_cell_key('i0')  # 注册自定义属性'i0'（控制组分0的启动参数）
    for cell in model.cells:
        assert isinstance(cell, Seepage.Cell)
        x, y, z = cell.pos
        if abs(x - x_min) > 0.1 or abs(y - y_min) > 0.1:
            cell.set_attr(index=idx, value=0)  # 除注入井附近外，属性i0=0

    idx = model.reg_cell_key('i1')  # 注册自定义属性'i1'（控制组分1的启动参数）
    for cell in model.cells:
        assert isinstance(cell, Seepage.Cell)
        x, y, z = cell.pos
        if abs(x - x_min) > 0.1 or abs(y - y_min) > 0.1:
            cell.set_attr(index=idx, value=1)  # 除注入井附近外，属性i1=1

    # 配置砂运移模型：指定固体砂、悬浮砂的组分名称，
    # 以及控制砂启动的自定义属性键
    sand_config.add_setting(model,
                            sol_sand='sol_sand', flu_sand='flu_sand',
                            ca_i0='i0', ca_i1='i1')

    return model


def show_gradient(model: Seepage):
    """
    可视化模型中的压力梯度分布。

    提取各单元的压力梯度值，绘制等值线图，
    用于分析砂启动的驱动力分布。

    Args:
        model: 待可视化的Seepage渗流模型对象。
    """
    x = as_numpy(model).cells.x  # 提取所有单元的x坐标
    y = as_numpy(model).cells.y  # 提取所有单元的y坐标
    v = sand_config.get_gradient(model, fluid=[0])  # 计算流体相的压力梯度
    tricontourf(x, y, v, caption='gradient')  # 绘制梯度等值线图


def update_sand(*args, **kwargs):
    """
    自定义砂运移更新函数。

    在tfc迭代循环中被调用，用于在每个时间步更新砂的启动、运移和沉积。
    调用sand_config.iterate执行具体的砂运移计算逻辑。

    Args:
        *args: 传递给sand_config.iterate的位置参数。
        **kwargs: 传递给sand_config.iterate的关键字参数。
    """
    print('my update sand')  # 调试输出，提示砂更新正在进行
    sand_config.iterate(*args, **kwargs)  # 执行实际的砂运移计算


def main(n=100, size=50.0, porosity=0.2, perm=1.0e-14,
         p_init=1.0e6, p_inj=3.0e6, cfl=0.2, pore_modulus=200.0e6,
         s_sol=0.1, time_years=30.0, logger=print):
    """
    主函数：创建模型并运行含砂流动模拟。

    在tfc.solve的slots中注册自定义的update_sand函数，
    替换默认的砂更新逻辑。同时注册extra_plot以实时显示
    压力梯度分布。

    Args:
        n: 每个方向的网格数（节点数）。
        size: 区域边长，m。
        porosity: 内部孔隙度。
        perm: 渗透率，m²。
        p_init: 其余区域的初始压力，Pa。
        p_inj: 左下角注入井的初始压力，Pa。
        cfl: 时间步长的 CFL 限制。
        pore_modulus: 孔隙模量，Pa。
        s_sol: 初始固体砂饱和度。
        time_years: 求解终止时间，年。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 原入口 ``test_1()`` 无参数；改为 ``main``，
        参数透传给 create()（默认值与改前逐项一致：100×100 网格 / 50 m / 0.2 /
        1e-14 m² / 1 MPa / 3 MPa / 0.2 / 200 MPa / 0.1 / 30 年），打印统一走
        logger。tfc.solve 的 slots / extra_plot 配置未改。
    """
    model = create(n=n, size=size, porosity=porosity, perm=perm,
                   p_init=p_init, p_inj=p_inj, cfl=cfl,
                   pore_modulus=pore_modulus, s_sol=s_sol,
                   time_years=time_years)

    if logger is not None:
        logger(f'含砂流动：{n} × {n} 网格（{size:g} × {size:g} m），'
               f'{p_inj / 1e6:g} MPa 注入 / {p_init / 1e6:g} MPa 初始，'
               f'模拟 {time_years:g} 年。')

    def extra_plot():
        show_gradient(model)  # 求解过程中实时显示压力梯度

    tfc.solve(model,
              extra_plot=extra_plot,  # 每步迭代后回调
              slots={'update_sand': update_sand}  # 注册自定义砂更新函数
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
