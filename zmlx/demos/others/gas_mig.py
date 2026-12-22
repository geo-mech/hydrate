# ** desc = '【旧版本】纵向二维气体运移成藏：300m×500m剖面，深部400m处半径50m甲烷气藏，中心40m宽高渗通道（渗透率100倍），气体在浮力下向上运移聚集'
# ** highlight = '#999999'
# ** legacy = "与 flow_2ph/gas_mig.py 重复（本文件多一条高渗通道）；以该文件为准"

# 本案例模拟甲烷气体在浮力驱动下从深部向上运移并在浅层聚集成藏的过程。
# 物理问题：在一个300m宽、500m深的二维纵向剖面中，初始状态下水完全饱和，
# 在深度400m处有一个初始甲烷气藏（半径50m）。由于甲烷密度远小于水的密度，
# 气体在浮力作用下向上运移。模型中存在高渗透通道（中心宽度40m，渗透率100倍
# 于周围地层），气体优先沿高渗通道运移。温度随深度变化（地温梯度约0.0443 K/m），
# 压力为静水压力分布。顶部和底部边界的高热容设置用于维持边界温度恒定。
# 建模方法：使用tfc（热-流-化学）耦合框架，建立二维纵向剖面模型，
# 包含CH4和H2O两种流体，考虑重力、渗透率非均质性和热传导效应。
# 模拟结果可展示气体运移路径、聚集位置和饱和度分布随时间的变化。

from zmlx import create_ch4, create_cube, create_h2o, get_distance, gui, linspace, tfc


def create(jx=150, jz=250,
           length=300.0, height=500.0,
           source_x=150.0, source_z=-400.0, source_r=50.0,
           channel_x=150.0, channel_w=20.0,
           perm=1.0e-15, channel_perm=1.0e-13, porosity=0.1,
           t_surface=300.15, t_grad=0.0443,
           p_surface=15e6, p_grad=1.0e4,
           heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
           dt_max=3600 * 24.0, step_max=10000):
    """
    创建浮力驱动气体运移模型。

    构建一个300m宽、500m深的二维纵向剖面，在深度400m处设置初始甲烷气藏。
    中心区域设置高渗透率通道模拟断层或高渗层，周围为低渗透率基质。
    温度和压力按地温梯度和静水压力分布初始化。

    Args:
        jx: x 方向网格节点数（单元数 = jx - 1）。
        jz: z 方向网格节点数（单元数 = jz - 1）。
        length: x 方向长度，m（0 ~ length）。
        height: z 方向高度，m（剖面从 -height ~ 0，地表为 0）。
        source_x: 气藏中心的 x 坐标，m。
        source_z: 气藏中心的 z 坐标，m。
        source_r: 气藏半径，m。
        channel_x: 高渗通道中心的 x 坐标，m。
        channel_w: 高渗通道半宽，m（|x - channel_x| < channel_w 为通道，总宽 2 × channel_w）。
        perm: 基质渗透率，m²。
        channel_perm: 高渗通道渗透率，m²。
        porosity: 孔隙度。
        t_surface: 地表（z = 0）温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表（z = 0）压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 顶 / 底边界的体积热容（取极大值以固定边界温度），J/(m³·K)。
        dt_max: 最大时间步长，s。
        step_max: 求解设置里的最大步数。

    Returns:
        Seepage: 创建好的渗流模型对象。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 网格 / 几何 / 气藏 / 高渗通道 / 物性 /
        温压场 / 步长控制全部提到签名里，默认值与改前逐项一致（150 × 250 个
        网格节点、气源 (150, 0, -400) r = 50 m、通道 |x - 150| < 20 m、
        1e-15 / 1e-13 m²、300.15 K / 0.0443 K/m、15 MPa / 1e4 Pa/m、1 天）。
    """
    if jx < 2 or jz < 2:
        raise ValueError(f'网格节点数必须 >= 2，实际 jx={jx}, jz={jz}')
    if length <= 0 or height <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {length}, {height}')
    if not 0.0 <= source_x <= length or not -height <= source_z <= 0:
        raise ValueError(
            f'气藏中心必须在模型内，实际 ({source_x}, {source_z})')
    if source_r <= 0:
        raise ValueError(f'气藏半径必须为正，实际 {source_r}')
    if channel_w < 0:
        raise ValueError(f'高渗通道半宽不能为负，实际 {channel_w}')
    if perm <= 0 or channel_perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}, {channel_perm}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if t_grad < 0 or p_grad < 0:
        raise ValueError(f'温度 / 压力梯度不能为负，实际 {t_grad}, {p_grad}')
    if heat_cond <= 0:
        raise ValueError(f'热传导系数必须为正，实际 {heat_cond}')
    if dt_max <= 0 or step_max < 0:
        raise ValueError(f'时间步长 / 步数不合法，实际 {dt_max}, {step_max}')

    # 创建网格：x方向0~300m（150个节点），y方向仅1层（二维），z方向-500~0m（250个节点）
    mesh = create_cube(
        x=linspace(0, length, jx),
        y=(-0.5, 0.5),
        z=linspace(-height, 0, jz)
    )

    def get_t(x, y, z):
        """
        定义温度随深度的分布（地温梯度）。
        地表温度t_surface，随深度增加温度升高，梯度t_grad。
        """
        return t_surface - t_grad * z

    def get_p(x, y, z):
        """
        定义初始压力分布（静水压力）。
        地表压力p_surface，按p_grad随深度增加。
        """
        return p_surface - p_grad * z

    def get_s(x, y, z):
        """
        定义初始饱和度分布。
        以(source_x, 0, source_z)为中心、半径source_r范围内初始为纯甲烷，
        其余区域为纯水。
        """
        if get_distance((x, y, z), (source_x, 0, source_z)) < source_r:
            return {'ch4': 1}  # 初始气藏区域：纯甲烷
        else:
            return {'h2o': 1}  # 其他区域：纯水

    z0, z1 = mesh.get_pos_range(2)  # 获取z方向范围

    def get_denc(x, y, z):
        """
        定义体积热容分布。
        顶部和底部边界处设置极高热容以稳定边界温度，内部为正常值。
        """
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return denc_bound  # 边界极高热容，维持恒温
        else:
            return denc  # 内部正常热容

    def get_k(x, y, z):
        """
        定义渗透率分布。
        中心区域（距channel_x小于channel_w）为高渗透率通道（模拟断层），
        其余区域为低渗透基质。
        """
        if abs(x - channel_x) < channel_w:
            return channel_perm  # 中心高渗通道
        else:
            return perm  # 周围低渗基质

    # 创建tfc耦合模型
    model = tfc.create(
        mesh, porosity=porosity, pore_modulus=100e6,
        denc=get_denc, dist=0.1,
        temperature=get_t, p=get_p, s=get_s,
        perm=get_k, heat_cond=heat_cond,
        fludefs=[create_ch4(name='ch4'),  # 定义甲烷流体（含真实物性参数）
                 create_h2o(name='h2o')],  # 定义水流体（含真实物性参数）
        dt_max=dt_max, gravity=(0, 0, -10))  # 最大时间步长，重力加速度-10m/s2

    # 设置求解选项：显示x-z剖面上的单元信息，设置最大迭代步数
    model.set_text(
        key='solve',
        text={'show_cells': {'dim0': 0, 'dim1': 2},  # 显示x(0)和z(2)方向的剖面
              'step_max': step_max,
              }
    )

    return model


def main(jx=150, jz=250,
         length=300.0, height=500.0,
         source_x=150.0, source_z=-400.0, source_r=50.0,
         channel_x=150.0, channel_w=20.0,
         perm=1.0e-15, channel_perm=1.0e-13, porosity=0.1,
         t_surface=300.15, t_grad=0.0443,
         p_surface=15e6, p_grad=1.0e4,
         heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
         dt_max=3600 * 24.0, step_max=10000, logger=print):
    """
    主函数：创建气体运移模型并求解（可视化由模型的 show_cells 设置负责）。

    Args:
        jx: x 方向网格节点数（单元数 = jx - 1）。
        jz: z 方向网格节点数（单元数 = jz - 1）。
        length: x 方向长度，m。
        height: z 方向高度，m（剖面从 -height ~ 0）。
        source_x: 气藏中心的 x 坐标，m。
        source_z: 气藏中心的 z 坐标，m。
        source_r: 气藏半径，m。
        channel_x: 高渗通道中心的 x 坐标，m。
        channel_w: 高渗通道半宽，m（总宽 2 × channel_w）。
        perm: 基质渗透率，m²。
        channel_perm: 高渗通道渗透率，m²。
        porosity: 孔隙度。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 顶 / 底边界的体积热容，J/(m³·K)。
        dt_max: 最大时间步长，s。
        step_max: 最大步数。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26（由原 ``__main__`` 里的 lambda 改成具名入口）:
        ``main`` 是可无参调用的入口，create 的可调参数全部透传，默认值与改前一致；
        求解仍用 ``tfc.solve(create(...))``，不写结果目录。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if int(jx) < 2 or int(jz) < 2:
        raise ValueError(f'网格节点数必须 >= 2，实际 jx={jx}, jz={jz}')
    if int(step_max) < 1:
        raise ValueError(f'最大步数必须 >= 1，实际 {step_max}')

    jx, jz = int(jx), int(jz)
    model = create(
        jx=jx, jz=jz, length=length, height=height,
        source_x=source_x, source_z=source_z, source_r=source_r,
        channel_x=channel_x, channel_w=channel_w,
        perm=perm, channel_perm=channel_perm, porosity=porosity,
        t_surface=t_surface, t_grad=t_grad,
        p_surface=p_surface, p_grad=p_grad,
        heat_cond=heat_cond, denc=denc, denc_bound=denc_bound,
        dt_max=dt_max, step_max=int(step_max))
    if logger is not None:
        logger(f'{jx} × {jz} 网格节点（{jx - 1} × {jz - 1} 个单元）；'
               f'气藏 ({source_x:g}, {source_z:g}) r = {source_r:g} m；'
               f'通道 |x - {channel_x:g}| < {channel_w:g} m；'
               f'K = {perm:g} / {channel_perm:g} m²；最多 {int(step_max)} 步。')
    tfc.solve(model)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
