# ** desc = '水平二维水合物降压开采：矩形储层初始水合物饱和度0.4、压力10MPa、温度285K，中心生产井井底流压3MPa降压产气'
# ** highlight = '#00bfff'
#
# 物理问题描述：
#   本模型模拟水平方向（x-y平面）二维天然气水合物藏的开采过程。
#   储层为一个矩形区域，初始水合物饱和度为0.4，初始压力10 MPa，
#   初始温度285 K。采用降压开采方式，在模型中心设置一口生产井，
#   井底流压维持在3 MPa。
#
# 建模方法：
#   使用create_cube构建二维矩形网格（x-y平面），z方向仅1层薄网格。
#   通过add_cell_face在中心添加一个虚拟的大体积cell模拟生产井，
#   该cell的z > 1，具有固定的低压（3 MPa）。边界cell设置极高的
#   孔隙度（1e6）和热容量（1e20）以固定边界压力（10 MPa）和
#   温度（285 K）。生产井cell同样设置高孔隙度以模拟井筒的大容积。
#   重力设置为零（水平二维模型），CFL数为0.1以保证数值稳定性。
#
# 关键参数说明：
#   网格：x方向[-70, 70]范围内70个网格，y方向[-50, 50]范围内50个网格
#   初始水合物饱和度：0.4（储层区域）
#   初始压力：10 MPa，生产压力：3 MPa
#   初始温度：285 K
#   渗透率：1e-14 m^2
#   孔隙度：0.3（储层区域）
#   模拟时间步长：最小1秒，最大10天

from zmlx import Seepage, add_cell_face, create_cube, gui, hydrate, is_headless, np


def create(jx=70, jy=50, x_max=70.0, y_max=50.0, s_hyd=0.4,
           p_res=10e6, p_well=3e6, t_res=285.0,
           perm=1.0e-14, porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
           dt_min=1.0, dt_max=24.0 * 3600 * 10, cfl=0.1):
    """
    创建水平方向二维的水合物降压开采模型。

    Args:
        jx: x 方向的网格单元数。
        jy: y 方向的网格单元数。
        x_max: x 方向的半宽（模型在 x 方向取 [-x_max, x_max]），m。
        y_max: y 方向的半宽（模型在 y 方向取 [-y_max, y_max]），m。
        s_hyd: 储层的初始水合物饱和度。
        p_res: 储层初始压力，Pa。
        p_well: 生产井井底压力，Pa。
        t_res: 初始温度，K。
        perm: 储层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（极大值以固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数，控制数值稳定性。

    Returns:
        Seepage: 创建完成的渗流模型，可用于后续的求解计算。

    Modified by hydrate-b, 2026-11-26: 把原先写死在函数体里的水合物饱和度 / 压力 /
        温度 / 渗透率 / 孔隙度 / 热容 / 时间步长提成签名参数（默认值与改前逐项一致）；
        ``xr`` / ``yr`` 两个范围元组换成 ``x_max`` / ``y_max`` 半宽（默认仍是
        ±70 m / ±50 m，与改前 main 传的范围相同）。
    """
    assert np is not None
    jx, jy = int(jx), int(jy)
    # 创建二维矩形网格（z方向仅1层，厚度2m）
    mesh = create_cube(x=np.linspace(-x_max, x_max, jx + 1),
                       y=np.linspace(-y_max, y_max, jy + 1), z=(-1, 1))

    # 添加虚拟的cell和face用于生产（位于中心，z > 1，模拟井筒）
    add_cell_face(mesh, pos=[0, 0, 0], offset=[0, 0, 5], vol=1.0e6,
                  area=5, length=1)

    # 获取网格在x和y方向的范围，用于识别边界单元
    x0, x1 = mesh.get_pos_range(0)
    y0, y1 = mesh.get_pos_range(1)

    def boundary(x, y, z):
        """判断是否为边界单元（位于网格四周边界上）"""
        return abs(x - x0) < 1e-3 or abs(x - x1) < 1e-3 or abs(
            y - y0) < 1e-3 or abs(y - y1) < 1e-3

    def is_prod(x, y, z):
        """判断是否为生产井单元（z > 1的虚拟cell）"""
        return z > 1

    def get_s(*args):
        """
        设置各区域的初始饱和度。
        生产井区域：纯水；储层区域：含水 + 水合物 s_hyd
        """
        if is_prod(*args):
            return {'h2o': 1}
        else:
            return {'h2o': 1, 'ch4_hydrate': s_hyd}

    def heat_cond(x, y, z):
        """设置热导率：储层区域1.0，生产井区域0.0（防止热量从井筒传入）"""
        return 1.0 if abs(z) < 1 else 0.0

    # 调用hydrate.create组装完整的渗流模型
    return hydrate.create(
        gravity=[0, 0, 0],       # 水平二维模型，忽略重力
        mesh=mesh,
        # 边界和生产井的孔隙度设为大值以固定压力/温度条件
        porosity=lambda *args: 1e6 if boundary(*args) or is_prod(*args) else porosity,
        pore_modulus=100e6,      # 孔隙模量 100 MPa
        denc=lambda *args: denc_bound if boundary(*args) else denc,  # 边界取极大体积热容以固定温度
        temperature=t_res,       # 初始温度
        p=lambda *args: p_well if is_prod(*args) else p_res,  # 生产井低压，储层初始压力
        s=get_s,
        perm=perm,               # 储层渗透率
        heat_cond=heat_cond,
        dt_min=dt_min,           # 最小时间步长
        dt_max=dt_max,           # 最大时间步长
        cfl=cfl                  # CFL数，控制数值稳定性
    )


def show(model: Seepage, jx, jy, caption=None):
    """
    显示模型的二维云图。

    Args:
        model: 渗流模型
        jx (int): x方向网格数
        jy (int): y方向网格数
        caption (str, optional): 图像标题
    """
    hydrate.show_2d_v2(model, shape=(jx, jy), dim0=0, dim1=1, zr=[-1, 1], caption=caption)


def main(jx=70, jy=50, x_max=70.0, y_max=50.0, s_hyd=0.4,
         p_res=10e6, p_well=3e6, t_res=285.0,
         perm=1.0e-14, porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
         dt_min=1.0, dt_max=24.0 * 3600 * 10, cfl=0.1, logger=print,
         step_max=None):
    """
    主函数：创建模型并启动求解（没有时间上限，算到用户停止）。

    Args:
        jx: x 方向的网格单元数。
        jy: y 方向的网格单元数。
        x_max: x 方向的半宽（模型在 x 方向取 [-x_max, x_max]），m。
        y_max: y 方向的半宽（模型在 y 方向取 [-y_max, y_max]），m。
        s_hyd: 储层的初始水合物饱和度。
        p_res: 储层初始压力，Pa。
        p_well: 生产井井底压力，Pa。
        t_res: 初始温度，K。
        perm: 储层渗透率，m²。
        porosity: 储层孔隙度。
        denc: 储层体积热容，J/(m³·K)。
        denc_bound: 边界体积热容（极大值以固定温度边界），J/(m³·K)。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: CFL 数，控制数值稳定性。
        logger: 打印函数，传 None 则不打印。
        step_max: 最多推进多少步；默认 None。界面模式下不限制（由用户点停止），
            无头模式（``--no-gui``）自动用有限步数（当前为 20），
            否则没有用户能停止，会因缺少终止条件而报错。

    Raises:
        ValueError: 任一参数越界。

    Modified by hydrate-b, 2026-11-26: 入口参数化（几何 / 物性 / 边界 / 步长），
        默认值与改前 ``create(70, 50, xr=[-70, 70], yr=[-50, 50])`` 逐项一致；
        打印改走 ``logger``。

    Modified by DeepSeek, 2026-12-15: 新增 ``step_max=None`` 参数；无头模式下自动
    使用 20 步作为终止条件（v1.9.60 起无头 solve 无终止条件会抛 ValueError，
    这个 demo 原先因此失败）。界面模式下仍不限制，行为不变。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if x_max <= 0 or y_max <= 0:
        raise ValueError(f'模型范围必须为正，实际 x_max={x_max}, y_max={y_max}')
    if not 0.0 <= s_hyd <= 1.0:
        raise ValueError(f'水合物饱和度必须在 [0, 1]，实际 {s_hyd}')
    if p_res <= 0 or p_well <= 0:
        raise ValueError(f'压力必须为正，实际 p_res={p_res}, p_well={p_well}')
    if t_res <= 0:
        raise ValueError(f'初始温度必须为正，实际 {t_res}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if denc <= 0 or denc_bound <= 0:
        raise ValueError(f'体积热容必须为正，实际 denc={denc}, denc_bound={denc_bound}')
    if dt_min <= 0 or dt_max <= 0 or dt_min > dt_max:
        raise ValueError(f'步长不合法，实际 dt_min={dt_min}, dt_max={dt_max}')
    if cfl <= 0:
        raise ValueError(f'CFL 数必须为正，实际 {cfl}')

    jx, jy = int(jx), int(jy)
    model = create(jx=jx, jy=jy, x_max=x_max, y_max=y_max, s_hyd=s_hyd,
                   p_res=p_res, p_well=p_well, t_res=t_res,
                   perm=perm, porosity=porosity, denc=denc,
                   denc_bound=denc_bound, dt_min=dt_min, dt_max=dt_max,
                   cfl=cfl)
    if logger is not None:
        logger(f'{jx} × {jy} 网格（{2 * x_max:g} m × {2 * y_max:g} m），'
               f'储层 {p_res / 1e6:g} MPa → 井底 {p_well / 1e6:g} MPa，'
               f'水合物饱和度 {s_hyd:g}，初始温度 {t_res:g} K。')
    # 启动求解，每个时间步后调用show函数显示更新后的状态
    if step_max is None and is_headless():
        step_max = 20
    solve_kwargs = {'extra_plot': lambda: show(model, jx, jy)}
    if step_max is not None:
        solve_kwargs['step_max'] = step_max
    hydrate.solve(model, **solve_kwargs)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
