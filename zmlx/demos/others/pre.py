# ** desc = '天然气储层降压开采：100m×100m正方形区域，中心生产井井底3MPa、边界10MPa恒压，模拟10天压力降低漏斗从井点向外传播'
# ** highlight = '#999999'
# ** style = "可统一写法：用 tfc.set_solve 替代 tfc.set_text(model, solve=...)"
#
# 本示例模拟天然气储层在降压开发过程中形成的压力降低漏斗。
# 模型为100m×100m的二维正方形区域，采用100×100的均匀网格剖分。
# 初始储层压力为10MPa，在生产井处（中心）将压力降至3MPa进行开采。
# 边界处设置为恒压边界（大孔隙体积法），模拟无限大储层或
# 注水井保持压力的效果。
# 模拟时长为10天，使用CH4（甲烷）作为流体组分，展示了单相气体
# 在压力梯度驱动下向生产井流动的过程，以及压力降从井点向四周
# 逐渐传播所形成的漏斗状压力分布。

from zmlx import create_ch4, create_cube, gui, np, opath, point_distance, tfc


def create(n=100, p_init=10e6, p_well=3e6, perm=1.0e-15, porosity=0.3,
           temperature=285.0, dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1,
           time_days=10.0):
    """
    创建一个天然气降压开采的压力漏斗模型。

    模型采用均匀网格覆盖100m×100m的区域（-50m~50m）。
    在生产井位置（中心点）设置低压，边界保持初始压力，
    模拟气体在压力梯度驱动下向井流动的过程。

    边界条件：使用大孔隙体积法（孔隙度设为1e6）固定边界压力。
    生产井：同样使用大孔隙体积法固定低压，模拟定压生产。

    Args:
        n: x / y 方向的网格节点数（两个方向都取 n 个节点）。
        p_init: 初始 / 边界压力，Pa。
        p_well: 生产井井底压力，Pa。
        perm: 渗透率，m²。
        porosity: 内部孔隙度。
        temperature: 初始温度，K。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（时间步长控制）。
        time_days: 模拟总时长，天。

    Returns:
        Seepage: 创建的 Seepage 模型对象，包含网格、流体定义、边界条件和生产井设置。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 网格 / 压力 / 渗透率 / 孔隙度 / 温度 /
        步长控制 / 模拟时长提到签名里，默认值与改前逐项一致（100 个网格节点、
        10 MPa / 3 MPa、1e-15 m²、0.3、285 K、1 s ~ 1 天、CFL 0.1、10 天）。
    """
    if n < 3:
        raise ValueError(f'每方向网格节点数必须 >= 3，实际 {n}')
    if p_init <= 0 or p_well <= 0:
        raise ValueError(f'压力必须为正，实际 p_init={p_init}, p_well={p_well}')
    if p_well > p_init:
        raise ValueError(f'井底压力不能高于初始压力，实际 {p_well} > {p_init}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if temperature <= 0:
        raise ValueError(f'温度必须为正，实际 {temperature}')
    if dt_min <= 0 or dt_max < dt_min:
        raise ValueError(f'时间步长不合法，实际 dt_min={dt_min}, dt_max={dt_max}')
    if cfl <= 0:
        raise ValueError(f'CFL 数必须为正，实际 {cfl}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    mesh = create_cube(
        x=np.linspace(-50, 50, n),  # x方向：-50到50m
        y=np.linspace(-50, 50, n),  # y方向：-50到50m
        z=(-1, 1))  # z方向厚度2m，构成二维平面模型

    x_min, x_max = mesh.get_pos_range(0)  # 获取x方向坐标范围
    y_min, y_max = mesh.get_pos_range(1)  # 获取y方向坐标范围

    def boundary(x, y, z):
        """判断单元格是否位于模型边界"""
        return abs(x - x_min) < 1e-3 or abs(x - x_max) < 1e-3 or abs(
            y - y_min) < 1e-3 or abs(y - y_max) < 1e-3

    center = mesh.get_nearest_cell(pos=[0, 0, 0]).pos

    def is_prod(*args):
        assert len(args) == 3
        return point_distance(args, center) < 0.1

    def porosity_func(*args):
        """定义孔隙度：边界和生产井处设为极大值以固定压力"""
        return 1e6 if boundary(*args) or is_prod(*args) else porosity

    def denc(*args):
        """定义热容量（J/(m^3·K)）：边界处极大值以固定温度"""
        return 1e20 if boundary(*args) else 5e6

    def pressure(*args):
        return p_well if is_prod(*args) else p_init

    # 创建模型
    model = tfc.create(
        mesh=mesh,
        fludefs=[create_ch4(name='ch4')],  # 使用CH4（甲烷）作为流体组分
        porosity=porosity_func,  # 函数定义：边界/生产井处大孔隙固定压力
        pore_modulus=100e6,  # 孔隙模量100MPa
        denc=denc,  # 热容量分布（边界处固定温度）
        temperature=temperature,  # 初始温度
        p=pressure,  # 初始压力分布函数
        s={'ch4': 1},  # 初始饱和度：100%甲烷
        perm=perm,  # 渗透率
        dt_min=dt_min, dt_max=dt_max, cfl=cfl,  # 时间步长控制
    )
    # 用于solve的选项
    tfc.set_text(
        model,
        solve=dict(
            show_cells=dict(  # 绘图设置：显示xy平面
                dim0=0, dim1=1, show_t=False, show_s=False  # 不显示温度和饱和度
            ),
            time_max=time_days * 3600 * 24,  # 模拟总时长
        )
    )
    return model


def main(n=100, p_init=10e6, p_well=3e6, perm=1.0e-15, porosity=0.3,
         temperature=285.0, dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1,
         time_days=10.0, folder=None, logger=print):
    """
    主函数：创建降压开采压力漏斗模型并求解，结果写入文件夹。

    Args:
        n: x / y 方向的网格节点数。
        p_init: 初始 / 边界压力，Pa。
        p_well: 生产井井底压力，Pa。
        perm: 渗透率，m²。
        porosity: 内部孔隙度。
        temperature: 初始温度，K。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（时间步长控制）。
        time_days: 模拟总时长，天。
        folder: 结果保存目录；None 表示用默认目录 ``opath('pressure_funnel')``。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26（由原 ``__main__`` 里的 lambda 改成具名入口）:
        ``main`` 可无参调用，create 的可调参数全部透传；默认结果目录与时间单位
        （天）与改前一致，额外暴露 ``folder`` 以便换目录。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if int(n) < 3:
        raise ValueError(f'每方向网格节点数必须 >= 3，实际 {n}')
    if float(time_days) <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days} 天')

    model = create(n=int(n), p_init=p_init, p_well=p_well, perm=perm,
                   porosity=porosity, temperature=temperature,
                   dt_min=dt_min, dt_max=dt_max, cfl=cfl,
                   time_days=time_days)
    if folder is None:
        folder = opath('pressure_funnel')  # 结果保存到'pressure_funnel'文件夹
    if logger is not None:
        logger(f'{int(n)} × {int(n)} 网格节点；边界 {p_init / 1e6:g} MPa、'
               f'井底 {p_well / 1e6:g} MPa；K = {perm:g} m²；'
               f'模拟 {time_days:g} 天；结果目录 {folder}')
    tfc.solve(model, folder=folder, time_unit='d')  # 时间显示单位设为天


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
