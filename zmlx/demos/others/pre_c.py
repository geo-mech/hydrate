# ** desc = '天然气储层降压开采（圆形径向网格版）：约10000单元圆盘网格模拟径向流动，井点附近加密，更精确捕捉近井压力梯度'
# ** highlight = '#999999'
# ** style = "可统一写法：用 tfc.set_solve 替代 tfc.set_text(model, solve=...)"
#
# 本示例模拟天然气储层降压开发过程中的压力降低漏斗，
# 与pre.py不同，本示例使用圆形网格（径向网格），更好地模拟
# 径向流动特征。网格由create_c10000函数生成（约10000个单元的圆盘形网格），
# 并通过seepage_mesh_rescale缩放到合适尺寸。
# 生产井位于圆盘中心，以3MPa定压生产；边界保持10MPa初始压力。
# 圆形网格的优势在于：网格分布更符合径向流动的物理特征，
# 在井点附近网格更密，可以更精确地捕捉近井地带的压力梯度。

from zmlx import (
    create_c10000,
    create_ch4,
    get_norm,
    gui,
    opath,
    point_distance,
    seepage_mesh_rescale,
    tfc,
)


def create(scale=50.0, p_init=10e6, p_well=3e6, perm=1.0e-15, porosity=0.3,
           temperature=285.0, dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1,
           time_days=10.0):
    """
    创建一个圆形天然气降压开采的压力漏斗模型。

    使用create_c10000生成约10000个单元的圆盘形网格，然后缩放到合适尺寸。
    生产井位于圆盘中心，以定压生产；边界（圆盘外缘）保持初始压力。
    圆形网格更符合径向流动的几何特征，能更精确模拟近井地带的压力分布。

    Args:
        scale: 网格缩放系数（半径 ≈ scale 米）。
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
        Seepage: 创建的 Seepage 模型对象，包含圆形网格、流体定义和边界条件。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 网格缩放 / 压力 / 渗透率 / 孔隙度 / 温度 /
        步长控制 / 模拟时长提到签名里，默认值与改前逐项一致（scale 50、10 MPa /
        3 MPa、1e-15 m²、0.3、285 K、1 s ~ 1 天、CFL 0.1、10 天）。
    """
    if scale <= 0:
        raise ValueError(f'网格缩放系数必须为正，实际 {scale}')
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

    mesh = create_c10000(z=0)  # 生成约10000个单元的圆盘形网格（z=0平面）
    seepage_mesh_rescale(mesh, factor=scale)  # 将网格放大，使半径达到约 scale 米

    r_max = 0
    # 计算网格中所有单元的最大径向距离（即圆盘半径）
    for cell in mesh.cells:
        r_max = max(r_max, get_norm(cell.pos))

    def boundary(x, y, z):
        """判断单元是否位于圆盘外缘边界"""
        return abs(r_max - get_norm([x, y])) < 1

    center = mesh.get_nearest_cell(pos=[0, 0, 0]).pos

    def is_prod(*args):
        assert len(args) == 3
        return point_distance(args, center) < 0.1

    def porosity_func(*args):
        """定义孔隙度：边界和生产井处设极大值以固定压力"""
        return 1e6 if boundary(*args) or is_prod(*args) else porosity

    def denc(*args):
        """定义热容量：边界处设极大值以固定温度"""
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
            show_cells=dict(
                dim0=0, dim1=1, show_t=False, show_s=False  # 显示xy平面，不显示温/饱和度
            ),
            time_max=time_days * 3600 * 24,  # 模拟总时长
        )
    )
    return model


def main(scale=50.0, p_init=10e6, p_well=3e6, perm=1.0e-15, porosity=0.3,
         temperature=285.0, dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1,
         time_days=10.0, folder=None, logger=print):
    """
    主函数：创建圆形网格的降压开采压力漏斗模型并求解，结果写入文件夹。

    Args:
        scale: 网格缩放系数（半径 ≈ scale 米）。
        p_init: 初始 / 边界压力，Pa。
        p_well: 生产井井底压力，Pa。
        perm: 渗透率，m²。
        porosity: 内部孔隙度。
        temperature: 初始温度，K。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（时间步长控制）。
        time_days: 模拟总时长，天。
        folder: 结果保存目录；None 表示用默认目录 ``opath('pressure_funnel_circular')``。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26（由原 ``__main__`` 里的 lambda 改成具名入口）:
        ``main`` 可无参调用，create 的可调参数全部透传；默认结果目录与改前一致
        （不传 ``time_unit``，沿用默认的年），额外暴露 ``folder`` 以便换目录。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if float(scale) <= 0:
        raise ValueError(f'网格缩放系数必须为正，实际 {scale}')
    if float(time_days) <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days} 天')

    model = create(scale=scale, p_init=p_init, p_well=p_well, perm=perm,
                   porosity=porosity, temperature=temperature,
                   dt_min=dt_min, dt_max=dt_max, cfl=cfl,
                   time_days=time_days)
    if folder is None:
        # 结果保存到'pressure_funnel_circular'
        folder = opath('pressure_funnel_circular')
    if logger is not None:
        logger(f'圆盘网格（半径约 {scale:g} m）；边界 {p_init / 1e6:g} MPa、'
               f'井底 {p_well / 1e6:g} MPa；K = {perm:g} m²；'
               f'模拟 {time_days:g} 天；结果目录 {folder}')
    tfc.solve(model, folder=folder)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
