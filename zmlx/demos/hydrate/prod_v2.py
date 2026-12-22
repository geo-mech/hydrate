# ** desc = '竖直二维水合物降压开采：上覆层-水合物层-下伏层三层结构，生产井井底流压3MPa，模拟水合物分解产气过程'
# ** highlight = '#00bfff'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
#
# 物理问题描述：
#   本模型模拟竖直方向（x-z剖面）二维天然气水合物藏的开采过程。
#   模型包含三个地层：上覆层、水合物层、下伏层。初始水合物仅存在于水合物层，
#   饱和度为 s_hyd。采用降压开采，生产井位于模型中部（y方向偏移10m处），
#   井底流压 p_well。压力随深度线性增加，温度也随深度线性增加。
#
# 建模方法：
#   使用create_xz创建竖直剖面网格。
#   通过add_cell_face在y方向偏移10m处添加虚拟大体积cell模拟生产井。
#   上覆层和下伏层渗透率较低（作为隔层），水合物层渗透率较高。
#   边界设置为高孔隙度/极大体积热容以固定 P/T。重力设置为z方向。

from zmlx import add_cell_face, gui, hydrate
from zmlx.seepage_meshes.hydrate import create_xz


def create(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
           upper=30.0, lower=30.0, s_hyd=0.4,
           p_well=3e6, p_ref=10e6, p_grad=1.0e4,
           t_ref=285.0, t_grad=0.04,
           perm_res=1.0e-14, perm_seal=1.0e-15,
           porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
           time_years=3.0, dt_min=1.0, dt_max=24 * 3600.0,
           cfl=0.1, gravity_z=-10.0):
    """
    创建竖直方向二维的水合物降压开采模型。

    Args:
        x_max: x 方向最大值，m。
        z_min / z_max: z 方向范围，m。
        dx / dz: 网格步长，m。
        upper: 上覆层厚度，m。
        lower: 下伏层厚度，m。
        s_hyd: 水合物层初始水合物饱和度（其余为水）。
        p_well: 生产井井底压力，Pa。
        p_ref / p_grad: 压力参考值与静水压力梯度（p = p_ref - z*p_grad）。
        t_ref / t_grad: 温度参考值与地温梯度（T = t_ref - z*t_grad）。
        perm_res: 水合物层渗透率，m²。
        perm_seal: 上/下伏层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（固定温度），J/(m³·K)。
        time_years: 模拟时长，年。
        dt_min / dt_max: 时间步长范围，s。
        cfl: CFL 数。
        gravity_z: 重力加速度 z 分量，m/s²。

    Returns:
        Seepage: 创建完成的渗流模型，包含求解配置信息
    """
    # 创建竖直剖面网格（upper/lower 指定上覆层、下伏层厚度）
    mesh = create_xz(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                     upper=upper, lower=lower)

    # 添加虚拟的cell和face用于生产（位于 y=10 处，模拟水平井筒）
    add_cell_face(mesh, pos=[0, 0, (z_min + z_max) / 2], offset=[0, 10, 0],
                  vol=1000, area=5, length=1)

    z0, z1 = mesh.get_pos_range(2)
    # 水合物层的上下边界（上覆层底界 / 下伏层顶界）
    layer_top = z_max - upper
    layer_bottom = z_min + lower

    def is_upper(x, y, z):
        """判断是否为顶部边界cell（z接近z1）"""
        return abs(z - z1) < 0.01

    def is_lower(x, y, z):
        """判断是否为底部边界cell（z接近z0）"""
        return abs(z - z0) < 0.01

    def is_prod(x, y, z):
        """判断是否为生产井cell（y接近10）"""
        return abs(y - 10) < 0.1

    def in_reservoir(x, y, z):
        """判断是否在水合物层范围内。"""
        return layer_bottom <= z <= layer_top

    def get_s(x, y, z):
        """设置各区域的初始饱和度。"""
        if is_prod(x, y, z) or not in_reservoir(x, y, z):
            return {'h2o': 1}
        else:
            return {'h2o': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    def get_k(x, y, z):
        """设置渗透率：上/下伏层为隔层，水合物层为储层。"""
        return perm_res if in_reservoir(x, y, z) else perm_seal

    def get_p(x, y, z):
        """设置初始压力（随深度线性增加）。"""
        return p_ref - z * p_grad

    def get_t(x, y, z):
        """设置初始温度（随深度线性增加）。"""
        return t_ref - z * t_grad

    def denc_fn(*pos):
        """设置体积热容：边界为大值以固定温度边界条件。"""
        return denc_bound if is_upper(*pos) or is_lower(*pos) else denc

    def get_fai(x, y, z):
        """设置孔隙度：顶部边界设大值以固定压力边界条件。"""
        if is_upper(x, y, z):
            return 1.0e10
        else:
            return porosity

    def heat_cond(x, y, z):
        """设置热导率：仅在虚拟生产井附近允许传热，其余为0。"""
        return 1.0 if abs(y) < 2 else 0.0

    # 关键词 — 组装完整模型
    model = hydrate.create(
        gravity=[0, 0, gravity_z],
        dt_min=dt_min,
        dt_max=dt_max,
        cfl=cfl,
        mesh=mesh,
        porosity=get_fai,
        pore_modulus=100e6,
        denc=denc_fn,
        temperature=get_t,
        p=get_p,
        s=get_s,
        perm=get_k,
        heat_cond=heat_cond,
        # 生产井：最后一个 cell 作为生产井，恒压
        prods=[{'index': mesh.cell_number - 1,
                't': [0, 1e20], 'p': [p_well, p_well]}]
    )
    # 用于 solve 的选项
    model.set_text(
        key='solve',
        text={'monitor': {'cell_ids': [model.cell_number - 1]},
              'time_max': time_years * 365 * 24 * 3600,
              }
    )
    return model


def main(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
         upper=30.0, lower=30.0, s_hyd=0.4,
         p_well=3e6, p_ref=10e6, p_grad=1.0e4,
         t_ref=285.0, t_grad=0.04,
         perm_res=1.0e-14, perm_seal=1.0e-15,
         porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
         time_years=3.0, dt_min=1.0, dt_max=24 * 3600.0,
         cfl=0.1, gravity_z=-10.0, logger=print):
    """
    主函数：创建竖直二维水合物模型并启动求解过程。

    Args:
        x_max: x 方向最大值，m。
        z_min / z_max: z 方向范围，m。
        dx / dz: 网格步长，m。
        upper: 上覆层厚度，m。
        lower: 下伏层厚度，m。
        s_hyd: 水合物层初始水合物饱和度。
        p_well: 生产井井底压力，Pa。
        p_ref / p_grad: 压力参考值与静水压力梯度。
        t_ref / t_grad: 温度参考值与地温梯度。
        perm_res: 水合物层渗透率，m²。
        perm_seal: 上/下伏层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容，J/(m³·K)。
        time_years: 模拟时长，年。
        dt_min / dt_max: 时间步长范围，s。
        cfl: CFL 数。
        gravity_z: 重力加速度 z 分量，m/s²。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if x_max <= 0:
        raise ValueError(f'x 方向长度必须为正，实际 {x_max}')
    if z_min >= z_max:
        raise ValueError(f'z 范围不合法，实际 {z_min}, {z_max}')
    if dx <= 0 or dz <= 0:
        raise ValueError(f'网格步长必须为正，实际 {dx}, {dz}')
    if upper < 0 or lower < 0 or upper + lower >= z_max - z_min:
        raise ValueError(f'层厚不合法，实际 upper={upper}, lower={lower}, 总厚 {z_max - z_min}')
    if not 0.0 <= s_hyd <= 1.0:
        raise ValueError(f'水合物饱和度必须在 [0, 1]，实际 {s_hyd}')
    if p_well <= 0 or p_ref <= 0:
        raise ValueError(f'压力必须为正，实际 {p_well}, {p_ref}')
    if perm_res <= 0 or perm_seal <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm_res}, {perm_seal}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if time_years <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_years}')
    if dt_min <= 0 or dt_max <= 0 or dt_min > dt_max:
        raise ValueError(f'步长不合法，实际 {dt_min}, {dt_max}')

    model = create(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                   upper=upper, lower=lower, s_hyd=s_hyd,
                   p_well=p_well, p_ref=p_ref, p_grad=p_grad,
                   t_ref=t_ref, t_grad=t_grad,
                   perm_res=perm_res, perm_seal=perm_seal,
                   porosity=porosity, denc=denc, denc_bound=denc_bound,
                   time_years=time_years, dt_min=dt_min, dt_max=dt_max,
                   cfl=cfl, gravity_z=gravity_z)

    if logger is not None:
        logger(f'{x_max:g} m × {z_max - z_min:g} m，井底 {p_well / 1e6:g} MPa，'
               f'水合物饱和度 {s_hyd:g}，模拟 {time_years:g} 年。')

    hydrate.solve(model, extra_plot=lambda: hydrate.show_2d_v2(
        model, yr=[-1, 1], dim0=0, dim1=2))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
