# ** desc = '【测试】竖直方向二维的水合物开发过程（并行地执行多个模型，用于测试）'
# ** highlight = '#00bfff'
# ** legacy = "并行推进测试；实际案例见 hydrate/prod_v2.py"
#
# 物理问题描述：
#   与prod_v2.py相同的竖直方向二维水合物降压开采模型。
#   本文件的主要目的是演示并行计算能力：同时创建多个相同模型的副本，
#   利用线程池(ThreadPool)并行推进各模型的时间步迭代，以提高计算效率。
#
# 建模方法：
#   使用create_xz创建竖直剖面网格（x方向0~50m，z方向-100~0m），
#   包含上覆层、水合物层、下伏层三层结构。
#   生产井位于y=10处，井底流压3 MPa。
#   核心差异：在main函数中通过model.get_copy()创建多个模型副本，
#   在solve函数中使用ThreadPool并行地一次迭代所有模型，
#   并使用GuiIterator控制迭代循环和可视化更新。
#
# 关键参数说明：
#   并行模型数：n_copy（默认10个完全相同模型的副本）
#   线程池：ThreadPool用于并行执行tfc.iterate
#   迭代控制：GuiIterator，外层循环最多step_max步（默认1000）
#   cfl=0.1：相对体积变化限制，用于自适应时间步长控制
#   其他参数与prod_v2.py相同

from zmlx import ThreadPool, add_cell_face, get_gui_iter, gui, hydrate, tfc
from zmlx.scen.hydrate import show_2d_v2
from zmlx.seepage_meshes.hydrate import create_xz


def create(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
           upper=30.0, lower=30.0, s_hyd=0.4,
           p_well=3e6, p_ref=10e6, p_grad=1.0e4,
           t_ref=285.0, t_grad=0.04,
           perm_res=1.0e-14, perm_seal=1.0e-15,
           porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
           dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1, gravity_z=-10.0):
    """
    创建竖直方向二维的水合物降压开采模型。

    模型包含上覆层、水合物层、下伏层三层结构，生产井位于剖面中部。
    压力/温度随深度线性增加，初始水合物饱和度由 ``s_hyd`` 给定。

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
        perm_res: 水合物层渗透率，m²。
        perm_seal: 上覆 / 下伏层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数，用于自适应时间步长控制。
        gravity_z: 重力加速度 z 分量，m/s²。

    Returns:
        Seepage: 创建完成的渗流模型。

    Modified by hydrate-b, 2026-11-26: 把原先写死在函数体里的几何 / 物性 / 边界 /
        时间步长提成签名参数（默认值与改前逐项一致）；水合物层上下界改由
        ``z_max - upper`` / ``z_min + lower`` 推导（默认仍是 -30 m / -70 m）。
    """
    # 创建竖直剖面网格
    mesh = create_xz(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                     upper=upper, lower=lower)

    # 添加虚拟的cell和face用于生产（位于剖面中部，模拟水平井筒）
    add_cell_face(mesh, pos=[0, 0, (z_min + z_max) / 2], offset=[0, 10, 0],
                  vol=1000, area=5, length=1)

    # 找到上下范围，从而去找到顶底的边界
    z0, z1 = mesh.get_pos_range(2)
    layer_top = z1 - upper       # 水合物层顶界
    layer_bottom = z0 + lower    # 水合物层底界

    def is_upper(x, y, z):
        """判断是否为顶部边界cell（z接近z1）"""
        return abs(z - z1) < 0.01

    def is_lower(x, y, z):
        """判断是否为底部边界cell（z接近z0）"""
        return abs(z - z0) < 0.01

    def is_prod(x, y, z):
        """判断是否为生产井cell（y接近10）"""
        return abs(y - 10) < 0.1

    def get_s(x, y, z):
        """
        设置各区域的初始饱和度。
        生产井、上覆层、下伏层为纯水；水合物层含 s_hyd 水合物。
        """
        if is_prod(x, y, z) or z > layer_top or z < layer_bottom:
            return {'h2o': 1}
        else:
            return {'h2o': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    def get_k(x, y, z):
        """
        设置渗透率。
        上覆层和下伏层为低渗透隔层；水合物层为储层。
        """
        if z > layer_top or z < layer_bottom:
            return perm_seal
        else:
            return perm_res

    def get_p(x, y, z):
        """设置初始压力（随深度增加）"""
        return p_ref - z * p_grad

    def get_t(x, y, z):
        """设置初始温度（随深度增加）"""
        return t_ref - z * t_grad

    def get_denc(*pos):
        """设置密度乘比热容：边界为大值以固定温度边界条件"""
        return denc_bound if is_upper(*pos) or is_lower(*pos) else denc

    def get_fai(x, y, z):
        """
        设置孔隙度。
        顶部边界设为大值以固定压力边界条件（定压边界）。
        """
        if is_upper(x, y, z):  # 顶部固定压力
            return 1.0e10
        else:
            return porosity

    def heat_cond(x, y, z):  # 确保不会有热量通过用于生产的虚拟的cell传递过来.
        """
        设置热导率。
        生产井附近区域（|y|<2）为1.0，其余区域为0.0，
        防止热量通过虚拟生产井cell传导。
        """
        return 1.0 if abs(y) < 2 else 0.0

    # 关键词 — 组装完整模型
    model = hydrate.create(
        gravity=[0, 0, gravity_z],  # z方向重力加速度
        dt_min=dt_min,              # 最小时间步长
        dt_max=dt_max,              # 最大时间步长
        cfl=cfl,                    # 相对体积变化限制，用于自适应时间步长
        mesh=mesh,
        porosity=get_fai,
        pore_modulus=100e6,         # 孔隙模量 100 MPa
        denc=get_denc,
        temperature=get_t,
        p=get_p,
        s=get_s,
        perm=get_k,
        heat_cond=heat_cond,
        # 生产井定义：最后一个cell作为生产井，设定恒压
        prods=[{'index': mesh.cell_number - 1,
                't': [0, 1e20], 'p': [p_well, p_well]}]
    )

    # 用于solve的选项
    model.set_text(
        key='solve',
        text={'monitor': {'cell_ids': [model.cell_number - 1]},
              'time_max': 3 * 365 * 24 * 3600,  # 模拟3年
              }
    )
    # 返回模型
    return model


def solve(*models, step_max=1000, logger=print):
    """
    并行求解多个模型的时间步迭代。

    使用ThreadPool线程池同时对多个模型执行tfc.iterate，
    并通过GuiIterator控制迭代步进和可视化更新。
    外层循环最多 ``step_max`` 步，每一步都显示所有模型的当前状态。

    Args:
        *models: 可变数量的Seepage模型实例（需要同时迭代的多个模型副本）。
        step_max: 外层迭代的最大步数，默认 1000。
        logger: 打印函数，传 None 则不打印。

    Modified by hydrate-b, 2026-11-26: 把原先写死的 1000 步循环上限提成
        ``step_max`` 参数，打印改走 ``logger``。
    """
    # 创建线程池用于并行计算
    pool = ThreadPool()

    def iterate():
        """对传入的所有模型同时执行一步迭代（使用线程池并行）"""
        tfc.iterate(*models, pool=pool)

    def show_x():
        """显示所有模型当前状态的二维云图"""
        for model in models:
            show_2d_v2(model, yr=[-1, 1], dim0=0, dim1=2)

    # GuiIterator封装了迭代和显示逻辑
    it = get_gui_iter(iterate, show_x)
    for step in range(step_max):
        it()  # 执行一步迭代并更新显示
        if logger is not None:
            logger(f'step = {step}')


def main(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
         upper=30.0, lower=30.0, s_hyd=0.4,
         p_well=3e6, p_ref=10e6, p_grad=1.0e4,
         t_ref=285.0, t_grad=0.04,
         perm_res=1.0e-14, perm_seal=1.0e-15,
         porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
         dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1, gravity_z=-10.0,
         n_copy=10, step_max=1000, logger=print):
    """
    主函数：创建模型并启动并行求解。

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
        perm_res: 水合物层渗透率，m²。
        perm_seal: 上覆 / 下伏层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数。
        gravity_z: 重力加速度 z 分量，m/s²。
        n_copy: 并行计算的模型副本数，默认 10。
        step_max: 外层迭代的最大步数，默认 1000。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Modified by hydrate-b, 2026-11-26: 入口参数化 —— 把原 ``create()`` 里写死的
        几何 / 物性 / 边界 / 步长提成签名参数，副本数与迭代步数也提成参数
        （默认值与改前逐项一致：10 个副本、1000 步）。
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
    if n_copy < 1 or step_max < 1:
        raise ValueError(f'副本数与步数必须 >= 1，实际 n_copy={n_copy}, '
                         f'step_max={step_max}')

    model = create(x_max=x_max, z_min=z_min, z_max=z_max, dx=dx, dz=dz,
                   upper=upper, lower=lower, s_hyd=s_hyd,
                   p_well=p_well, p_ref=p_ref, p_grad=p_grad,
                   t_ref=t_ref, t_grad=t_grad,
                   perm_res=perm_res, perm_seal=perm_seal,
                   porosity=porosity, denc=denc, denc_bound=denc_bound,
                   dt_min=dt_min, dt_max=dt_max, cfl=cfl,
                   gravity_z=gravity_z)
    # 创建多个模型副本用于并行计算
    models = [model.get_copy() for i in range(int(n_copy))]
    if logger is not None:
        logger(f'{x_max:g} m × {z_max - z_min:g} m，水合物层 '
               f'{z_max - z_min - upper - lower:g} m 厚，井底 '
               f'{p_well / 1e6:g} MPa；{int(n_copy)} 个副本并行推进 '
               f'{int(step_max)} 步。')
    solve(*models, step_max=int(step_max), logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
