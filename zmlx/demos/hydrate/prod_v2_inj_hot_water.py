# ** desc = '水合物开发：注热水 + 降压，固定相对渗透率。竖直二维剖面，先注 50°C 热水分解水合物，再降压产气。'
# ** highlight = '#00bfff'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"

from zmlx import Seepage, Tensor3, add_cell_face, gui, hydrate, tfc
from zmlx.seepage_meshes.hydrate import create_xz


def create(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
           upper=30.0, lower=30.0, s_hyd=0.4,
           p_well=3e6, p_ref=12e6, p_grad=1.0e4,
           t_ref=285.0, t_grad=0.04,
           perm_res=1.0e-14, perm_seal=1.0e-15,
           porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
           dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1, gravity_z=-10.0):
    """
    创建模型：竖直二维剖面，中心为水合物储层，上下被低渗透盖层/底层包围。
    采用固定相对渗透率曲线。

    Args:
        x_max: x 方向长度，m。
        z_min: z 方向最小值（模型底界），m。
        z_max: z 方向最大值（模型顶界），m。
        dx: x 方向网格步长，m。
        dz: z 方向网格步长，m。
        upper: 上覆层厚度，m。
        lower: 下伏层厚度，m。
        s_hyd: 水合物层初始水合物饱和度（其余为水）。
        p_well: 生产井井底压力，Pa。
        p_ref: z = 0 处的压力参考值，Pa（p = p_ref - z * p_grad）。
        p_grad: 静水压力梯度，Pa/m。
        t_ref: z = 0 处的温度参考值，K（T = t_ref - z * t_grad）。
        t_grad: 地温梯度，K/m。
        perm_res: 水合物层水平渗透率，m²（垂直方向取其 0.1 倍）。
        perm_seal: 上覆 / 下伏层水平渗透率，m²（垂直方向取其 0.3 倍）。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数（配合 ``check_dt`` 标签自动调整步长）。
        gravity_z: 重力加速度 z 分量，m/s²。

    Returns:
        Seepage: 创建完成的水合物模型。

    Modified by hydrate-b, 2026-11-26: 把原先写死在函数体里的几何 / 物性 / 边界 /
        时间步长提成签名参数（默认值与改前逐项一致）；水合物层上下界改由
        ``z_max - upper`` / ``z_min + lower`` 推导（默认仍是 -30 m / -70 m），
        井位取剖面中部（默认仍是 -50 m）。
    """
    # 创建竖直二维网格：x方向0~x_max, z方向z_min~z_max, 网格间距 dx/dz
    mesh = create_xz(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                     upper=upper, lower=lower)

    # 在剖面中部添加虚拟Cell/Face，用于连接生产井
    add_cell_face(mesh, pos=[0, 0, (z_min + z_max) / 2], offset=[0, 10, 0],
                  vol=1000, area=5, length=1)

    z0, z1 = mesh.get_pos_range(2)
    layer_top = z1 - upper       # 水合物层顶界
    layer_bottom = z0 + lower    # 水合物层底界

    def is_upper(x, y, z):
        """顶部边界"""
        return abs(z - z1) < 0.01

    def is_lower(x, y, z):
        """底部边界"""
        return abs(z - z0) < 0.01

    def is_prod(x, y, z):
        """生产井附近"""
        return abs(y - 10) < 0.1

    def get_s(x, y, z):
        """初始饱和度分布：储层含水合物，其余区域纯水"""
        if is_prod(x, y, z) or z > layer_top or z < layer_bottom:
            return {'h2o': 1}
        else:
            return {'h2o': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    def get_k(x, y, z):
        """渗透率分布：盖层/底层为低渗屏障，储层为高渗"""
        if z > layer_top or z < layer_bottom:
            return Tensor3(xx=perm_seal, yy=perm_seal, zz=0.3 * perm_seal)
        else:
            return Tensor3(xx=perm_res, yy=perm_res, zz=0.1 * perm_res)

    def get_p(x, y, z):
        """初始静水压力分布"""
        return p_ref - z * p_grad

    def get_t(x, y, z):
        """初始温度分布"""
        return t_ref - z * t_grad

    def get_denc(*pos):
        """岩石密度×比热：盖层/底层设为极大值以实现恒温边界"""
        return denc_bound if is_upper(*pos) or is_lower(*pos) else denc

    def get_fai(x, y, z):
        """孔隙度：顶部设为极大值以实现定压边界"""
        if is_upper(x, y, z):
            return 1.0e10
        else:
            return porosity

    def heat_cond(x, y, z):
        """导热系数：仅在井附近导热，防止热量通过虚拟Cell泄漏"""
        return 1.0 if abs(y) < 2 else 0.0

    # 创建水合物模型（包含 CH4、H2O、CH4水合物三相）
    model = hydrate.create(
        gravity=[0, 0, gravity_z],  # 重力方向（z轴负方向）
        dt_min=dt_min,              # 最小时间步长
        dt_max=dt_max,              # 最大时间步长
        cfl=cfl,                    # CFL 数（控制时间步长）
        mesh=mesh,                  # 计算网格
        porosity=get_fai,           # 孔隙度
        pore_modulus=100e6,         # 孔隙弹性模量
        denc=get_denc,              # 体积热容
        temperature=get_t,          # 初始温度
        p=get_p,                    # 初始压力
        s=get_s,                    # 初始饱和度
        perm=get_k,                 # 渗透率
        heat_cond=heat_cond,        # 导热系数
        prods=[{'index': mesh.cell_number - 1,  # 生产井设置在虚拟Cell上
                't': [0, 1e20],                   # 始终开启
                'p': [p_well, p_well]}]           # 井底流压
    )

    # 启用以CFL约束自动调整时间步长
    model.add_tag("check_dt")

    # 配置监控：记录生产井所在Cell的状态
    model.set_text(
        key='solve',
        text={'monitor': {'cell_ids': [model.cell_number - 1]}}
    )

    return model


def inj_hot_water(model: Seepage, time_forward=30.0 * 24 * 3600, folder=None,
                  inj_t=273.15 + 50, inj_rate=0.3 / (24 * 3600)):
    """
    注入热水阶段：关闭生产井的渗透性，在井位置注入热水。

    Args:
        model: 水合物模型
        time_forward: 注入持续时长（秒），默认 30 天
        folder: 自动保存目录（可选）
        inj_t: 注入热水的温度，K，默认 50°C
        inj_rate: 注入的质量流量，kg/s，默认 0.3 kg/天
    """
    # 获取虚拟Face，备份原始渗透率后关闭它（隔离井）
    virtual_face = model.get_face(-1)
    assert virtual_face is not None
    perm_backup = virtual_face.get_attr('perm')
    tfc.set_face(virtual_face, perm=0.0, heat_cond=0.0)

    # 获取虚拟Face一侧的Cell作为注入目标
    target_id = min(virtual_face.get_cell(0).index, virtual_face.get_cell(1).index)
    target_cell = model.get_cell(target_id)

    # 构造注入流体：热水（温度由 inj_t 给定）
    fa_t = model.get_flu_key('temperature')
    flu = target_cell.get_fluid(1).get_copy()  # 获取当前水相的副本
    flu.set_attr(fa_t, inj_t)                  # 设置为指定的注入温度

    # 添加注入井
    inj_n_backup = model.injector_number
    model.add_injector(
        cell=target_id, fluid_id=1, flu=flu,
        value=inj_rate
    )

    # 运行注入模拟
    t0 = tfc.get_time(model)
    time_max = t0 + time_forward
    hydrate.solve(model,
                  extra_plot=lambda: hydrate.show_2d_v2(model, yr=[-1, 1], dim0=0, dim1=2),
                  time_max=time_max, folder=folder)

    # 恢复：移除注入井，恢复虚拟Face的原始渗透率
    tfc.set_face(virtual_face, perm=perm_backup, heat_cond=0.0)
    model.injector_number = inj_n_backup
    tfc.set_dt(model, 1.0e-3)  # 重置时间步长，准备进入下一阶段


def gas_production(model: Seepage, folder=None, time_forward=3 * 365 * 24 * 3600):
    """
    降压生产阶段：打开生产井，通过 3MPa 的井底流压驱动气体产出。

    Args:
        model: 已完成注入的水合物模型
        time_forward: 生产持续时长（秒），默认 3 年
        folder: 自动保存目录（可选）
    """
    hydrate.solve(model,
                  extra_plot=lambda: hydrate.show_2d_v2(model, yr=[-1, 1], dim0=0, dim1=2),
                  time_forward=time_forward,
                  folder=folder)


def main(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
         upper=30.0, lower=30.0, s_hyd=0.4,
         p_well=3e6, p_ref=12e6, p_grad=1.0e4,
         t_ref=285.0, t_grad=0.04,
         perm_res=1.0e-14, perm_seal=1.0e-15,
         porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
         dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1, gravity_z=-10.0,
         inj_t=273.15 + 50, inj_rate=0.3 / (24 * 3600),
         inj_time=30.0 * 24 * 3600, prod_time=3.0 * 365 * 24 * 3600,
         folder=None, logger=print):
    """
    主流程：创建模型 → 注入热水 → 降压生产。

    Args:
        x_max: x 方向长度，m。
        z_min: z 方向最小值（模型底界），m。
        z_max: z 方向最大值（模型顶界），m。
        dx: x 方向网格步长，m。
        dz: z 方向网格步长，m。
        upper: 上覆层厚度，m。
        lower: 下伏层厚度，m。
        s_hyd: 水合物层初始水合物饱和度（其余为水）。
        p_well: 生产井井底压力，Pa。
        p_ref: z = 0 处的压力参考值，Pa。
        p_grad: 静水压力梯度，Pa/m。
        t_ref: z = 0 处的温度参考值，K。
        t_grad: 地温梯度，K/m。
        perm_res: 水合物层水平渗透率，m²。
        perm_seal: 上覆 / 下伏层水平渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数。
        gravity_z: 重力加速度 z 分量，m/s²。
        inj_t: 注入热水的温度，K。
        inj_rate: 注入的质量流量，kg/s。
        inj_time: 注热水时长，s。
        prod_time: 降压生产时长，s。
        folder: 结果保存目录；None 表示不写盘。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Modified by hydrate-b, 2026-11-26: 入口参数化 —— 把原 ``create()`` 里写死的
        几何 / 物性 / 边界 / 步长，以及 ``inj_hot_water()`` 的注入温度、注入流量
        提成签名参数（默认值逐项不变）；打印改走 ``logger``；``__main__`` 里原先的
        argparse 换成 ``gui.execute(main, close_after_done=False)``。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if x_max <= 0:
        raise ValueError(f'x 方向长度必须为正，实际 {x_max}')
    if z_min >= z_max:
        raise ValueError(f'z 范围不合法，实际 {z_min}, {z_max}')
    if dx <= 0 or dz <= 0:
        raise ValueError(f'网格步长必须为正，实际 dx={dx}, dz={dz}')
    if not 5 <= round(x_max / dx) + 1 <= 200:
        raise ValueError(f'x 方向网格数必须在 5~200，实际 {round(x_max / dx) + 1}')
    if upper < 0 or lower < 0 or upper + lower >= (z_max - z_min) * 0.9:
        raise ValueError(f'层厚不合法，实际 upper={upper}, lower={lower}, '
                         f'总厚 {z_max - z_min}')
    if not 0.0 <= s_hyd <= 1.0:
        raise ValueError(f'水合物饱和度必须在 [0, 1]，实际 {s_hyd}')
    if p_well <= 0 or p_ref <= 0 or p_grad <= 0:
        raise ValueError(f'压力相关参数必须为正，实际 {p_well}, {p_ref}, {p_grad}')
    if t_ref <= 0 or t_grad < 0:
        raise ValueError(f'温度相关参数不合法，实际 t_ref={t_ref}, t_grad={t_grad}')
    if perm_res <= 0 or perm_seal <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm_res}, {perm_seal}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if denc <= 0 or denc_bound <= 0:
        raise ValueError(f'体积热容必须为正，实际 {denc}, {denc_bound}')
    if dt_min <= 0 or dt_max <= 0 or dt_min > dt_max:
        raise ValueError(f'步长不合法，实际 dt_min={dt_min}, dt_max={dt_max}')
    if cfl <= 0:
        raise ValueError(f'CFL 数必须为正，实际 {cfl}')
    if inj_t <= 0 or inj_rate <= 0:
        raise ValueError(f'注入温度 / 注入流量必须为正，实际 {inj_t}, {inj_rate}')
    if inj_time <= 0 or prod_time <= 0:
        raise ValueError(f'阶段时长必须为正，实际 inj_time={inj_time}, '
                         f'prod_time={prod_time}')

    model = create(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                   upper=upper, lower=lower, s_hyd=s_hyd,
                   p_well=p_well, p_ref=p_ref, p_grad=p_grad,
                   t_ref=t_ref, t_grad=t_grad,
                   perm_res=perm_res, perm_seal=perm_seal,
                   porosity=porosity, denc=denc, denc_bound=denc_bound,
                   dt_min=dt_min, dt_max=dt_max, cfl=cfl,
                   gravity_z=gravity_z)
    if logger is not None:
        logger(f'{x_max:g} m × {z_max - z_min:g} m，水合物层 '
               f'{z_max - z_min - upper - lower:g} m 厚，'
               f'井底 {p_well / 1e6:g} MPa，注 {inj_t - 273.15:g}°C 热水 '
               f'{inj_rate * 86400:g} kg/天 × {inj_time / 86400:g} 天，'
               f'生产 {prod_time / 86400:g} 天。')
    inj_hot_water(model, folder=folder, time_forward=inj_time,
                  inj_t=inj_t, inj_rate=inj_rate)
    gas_production(model, folder=folder, time_forward=prod_time)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
