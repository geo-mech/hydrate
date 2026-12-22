# ** desc = '【旧写法】单相流盐度扩散：两个高盐斑块（左下与右上）在浓度梯度下同时向外扩散，展示多源扩散的叠加过程'
# ** highlight = '#4575b4'
# ** legacy = "手搭 Seepage + diffusion.iterate；推荐 tfc.create + diffusion.add_setting + tfc.solve（参考 aqueous/test_2.py）"
"""单相渗流 + 盐度分子扩散：**两个**高盐斑块同时向四周扩散。

模型
----
二维正方形区域（``jx × jy`` 个单元，单元边长 1 m），两个半径 ``radius`` 的高盐区
分别位于区域边长的 (``fx0``, ``fy0``) 与 (``fx1``, ``fy1``) 比例处，初始盐度
``s0``（组分 1 体积占流体总体积的比例），其余区域盐度为 0。盐度在浓度梯度下按
Fick 定律扩散；渗流与扩散交替迭代，步长取两者推荐值的较小者。

与 ``diffusion1`` 的区别
------------------------
``diffusion1`` 是**单个**中心高盐区；本案例是**两个**独立源项，可以观察两个斑块的
扩散前沿相遇 / 叠加。斑块位置用**占区域边长的比例**给出，所以改网格数时位置会
自动跟着缩放（默认 40 × 40 m 时即 (12, 12) 与 (28, 28) m）。

默认参数：40 × 40 m、两个斑块在 (0.3, 0.3) 与 (0.7, 0.7)、半径 3 m、初始盐度 0.1、
扩散系数 1e-9 m²/s、推进 100 步。

"""

from zmlx import (
    Seepage,
    as_numpy,
    create_cube,
    diffusion,
    fig,
    get_distance,
    gui,
    linspace,
    np,
    tfc,
    time2str,
)


def set_cell(c: Seepage.CellData, x, y, v, p, s=0.0, dv_ratio=0.1, vis=1.0e-3):
    """
    设置一个Cell的属性

    配置单个单元格的位置、孔隙属性、流体及组分信息。
    每个单元格包含一种流体（水），该流体包含两个组分：
    组分0（纯水）和组分1（盐），盐度由组分1的体积分数定义。

    Args:
        c: 要设置属性的Cell对象（Seepage.CellData类型）
        x: 单元的位置，x坐标（单位：m），若为None则不设置位置
        y: 单元的位置，y坐标（单位：m），若为None则不设置位置
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例（组分1体积占总流体体积的比例），默认为0
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 dv_ratio*v，
            即孔隙刚度 k = dv_ratio*v/1e6（m3/Pa）。
        vis: 流体（水）的粘性，Pa·s。
    """
    if x is not None and y is not None:
        c.pos = [x, y, 0]
    # 设置孔隙属性：参考压力1MPa，参考体积v，压力变化范围1MPa对应体积变化dv_ratio*v
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    f = c.get_fluid(0)
    f.component_number = 2  # 此流体有两个组分：水（组分0）和盐（组分1）
    f.vis = vis
    fv = c.p2v(p)  # 根据当前压力和孔隙压缩性计算流体体积
    f.get_component(0).vol = fv * (1 - s)
    f.get_component(1).vol = fv * s  # 盐的体积


def add_cell(model: Seepage, x, y, v, p, s=0.0, dv_ratio=0.1, vis=1.0e-3):
    """
    在一个渗流模型中(Seepage)，添加一个流体的控制单元(Seepage.Cell)

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        x: 单元的位置，x坐标（单位：m）
        y: 单元的位置，y坐标（单位：m）
        v: 单元的体积，m3
        p: 单元的压力，Pa
        s: 盐度的比例，默认为0
        dv_ratio: 孔隙刚度系数（含义见 :func:`set_cell`）
        vis: 流体粘性，Pa·s（含义见 :func:`set_cell`）
    """
    c = model.add_cell()
    set_cell(c, x, y, v, p, s, dv_ratio=dv_ratio, vis=vis)
    return c


def add_face(model: Seepage, i0, i1, area, perm):
    """
    在一个渗流模型中(Seepage)，添加一个流体的流动面(Seepage.Face)

    根据单元间距离计算流动传导系数。

    Args:
        model: 需要添加单元的模型，Seepage类的对象
        i0: 第一个单元的索引
        i1: 第二个单元的索引
        area: 流动的横截面积，m2
        perm: 渗透率，单位：m2
    """
    dist = get_distance(model.get_cell(i0).pos, model.get_cell(i1).pos)
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist
    return face


def show(model: Seepage, jx, jy, time=None, s_range=None):
    """
    显示模型的盐度分布

    将模型数据重塑为二维数组，绘制盐度云图。

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s（用于标题显示）
        s_range: 色标的固定范围 (vmin, vmax)（可选）。固定之后，动画过程中颜色与
            数值的对应不随当前极值漂移；给 None 则按当前数据自动取值。
    """
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    # 计算盐度：组分1体积 / 总流体体积
    s = np.reshape(as_numpy(model).fluids(0, 1).vol / as_numpy(model).fluids(0).vol, (jx, jy))

    opts = {}
    if s_range is not None:
        # ⚠️ 只给 vmin/vmax 不够：contourf 的**层级**仍按当前数据极值取，色标会跟着
        #    数据漂移；显式给 levels 才固定。
        vmin, vmax = float(s_range[0]), float(s_range[1])
        opts['vmin'] = vmin
        opts['vmax'] = vmax
        opts['levels'] = np.linspace(vmin, vmax, 11)

    fig.show(
        fig.axes2(
            fig.contourf(x, y, s, cbar={'label': 'Salt Ratio', 'shrink': 0.7},
                         cmap='coolwarm', **opts),
            title=f'盐度. 时间={time2str(time)}', xlabel="x/m", ylabel="y/m",
            aspect='equal'
        ),
        fig.tight_layout(),
        caption='盐度分布'
    )


def main(jx=40, jy=40,
         perm=1.0e-15, diff=1.0e-9, dv_ratio=0.1, vis=1.0e-3,
         p_init=1.5e6, s0=0.1,
         fx0=0.3, fy0=0.3, fx1=0.7, fy1=0.7, radius=3.0,
         step_max=100, dt=1.0, cfl_flow=0.2, cfl_diff=0.2,
         dt_max=1.0e9, show_every=10, logger=print):
    """
    主函数：创建两个扩散源的盐度扩散模型并求解。

    在 ``jx × jy`` 的二维区域中设置两个初始高盐斑块，模拟盐度在孔隙水中的扩散，
    观察两个扩散源各自的演变及相互影响；每 ``show_every`` 步显示一次盐度分布。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长恒为 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        perm: 渗透率，m²。
        diff: 盐在水中的分子扩散系数，m²/s（沉积物中典型值 1e-9）。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 对应的体积变化比例）。
        vis: 流体（水）粘性，Pa·s。
        p_init: 初始压力，Pa。
        s0: 高盐斑块的初始盐度（组分 1 体积分数）。
        fx0: 斑块 1 的 x 位置（占区域边长的比例，0~1）。
        fy0: 斑块 1 的 y 位置（占区域边长的比例，0~1）。
        fx1: 斑块 2 的 x 位置（占区域边长的比例，0~1）。
        fy1: 斑块 2 的 y 位置（占区域边长的比例，0~1）。
        radius: 高盐斑块半径，m（0 = 没有高盐区）。
        step_max: 总迭代步数。
        dt: 初始时间步长，s（之后由渗流 / 扩散的推荐步长自适应）。
        cfl_flow: 渗流推荐步长用的 CFL 数（越小越保守）。
        cfl_diff: 扩散推荐步长用的 CFL 数（越小越保守）。
        dt_max: 步长上限，s。
        show_every: 每隔多少步画一张盐度云图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界（网格数、扩散系数、盐度、斑块位置、步长等）。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    for name, value in (('渗透率', perm), ('扩散系数', diff),
                        ('孔隙刚度系数', dv_ratio), ('流体粘性', vis),
                        ('初始压力', p_init), ('初始步长', dt),
                        ('步长上限', dt_max)):
        if value <= 0:
            raise ValueError(f'{name}必须为正，实际 {value}')
    if not 0.0 <= s0 <= 1.0:
        raise ValueError(f'初始盐度必须在 [0, 1] 之间，实际 {s0}')
    for name, value in (('fx0', fx0), ('fy0', fy0), ('fx1', fx1), ('fy1', fy1)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f'{name} 必须在 [0, 1] 之间，实际 {value}')
    if radius < 0:
        raise ValueError(f'斑块半径不能为负，实际 {radius}')
    if step_max < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if cfl_flow <= 0 or cfl_diff <= 0:
        raise ValueError(f'CFL 数必须为正，实际 cfl_flow={cfl_flow}, cfl_diff={cfl_diff}')
    if show_every < 1:
        raise ValueError(f'绘图间隔必须 >= 1，实际 {show_every}')

    # 用户可能从界面传进来浮点的整型（如 40.0），统一成 int
    jx, jy = int(jx), int(jy)
    step_max, show_every = int(step_max), int(show_every)

    model = Seepage()

    # 创建SeepageMesh网格（z方向厚度1m；x/y 方向的单元边长恒为 1m）
    mesh = create_cube(
        x=linspace(0, jx, jx + 1),
        y=linspace(0, jy, jy + 1),
        z=[-0.5, 0.5])

    # 注册Face属性键，用于存储扩散过程的传导系数
    fa_g = model.reg_face_key('g')  # 盐度的传导系数

    # 两个高盐斑块的中心（位置是区域边长的比例）
    centers = ([fx0 * jx, fy0 * jy, 0], [fx1 * jx, fy1 * jy, 0])
    for c1 in mesh.cells:
        if any(get_distance(c1.pos, c) < radius for c in centers):
            s = s0
        else:
            s = 0.0
        add_cell(model, x=c1.pos[0], y=c1.pos[1], v=c1.vol, p=p_init, s=s,
                 dv_ratio=dv_ratio, vis=vis)

    # 在这些Cell之间，添加Face，用于描述流体在这些Cell之间的流动
    for f1 in mesh.faces:
        f2 = add_face(
            model, f1.cell_i0, f1.cell_i1, area=f1.area,
            perm=perm
        )
        # 设置扩散传导系数：g = area * diff / dist（类比达西传导系数）
        f2.set_attr(fa_g, f1.area * diff / f1.dist)

    # 添加扩散计算设置：组分1（盐）在组分0（水）中扩散
    diffusion.add_setting(model, flu0=[0, 1], flu1=[0], fa_g=fa_g, cfl=cfl_diff)

    # 固定色标范围：盐度只会在 [0, s0] 之间（扩散只会摊薄，不会变多）
    s_range = (0.0, float(s0)) if s0 > 0 else None

    if logger is not None:
        logger(f'{jx} × {jy} 网格（区域 {jx:g} × {jy:g} m），'
               f'扩散系数 {diff:g} m2/s，两个斑块盐度 {s0:g}（半径 {radius:g} m），'
               f'推进 {step_max} 步。')

    time = 0.0
    for step in range(step_max):
        gui.progress(label='计算进度', val_range=[0, step_max], value=step)
        if logger is not None:
            logger(f'step = {step}/{step_max}, dt = {time2str(dt)}')
        time += dt

        # 渗流迭代（达西流动）
        model.iterate(dt=dt)
        dt1 = model.get_recommended_dt(previous_dt=dt, cfl=cfl_flow)

        # 扩散迭代（溶质扩散）
        diffusion.iterate(model, dt=dt, recommend_dt=True)
        dt2 = tfc.get_dt_next(model)

        # 取渗流和扩散推荐步长中的较小值作为下一步长（并受 dt_max 限制）
        dt = min(dt1, dt2, dt_max)
        if step % show_every == 0:
            show(model, jx, jy, time=time, s_range=s_range)
    show(model, jx, jy, time=time, s_range=s_range)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
