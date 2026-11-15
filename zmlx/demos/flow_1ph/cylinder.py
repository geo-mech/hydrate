# ** desc = '单相流，两端固定压力，计算压力场 (在计算区域的中间，设置了一个不渗透的区域)'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '二维绕流：圆形不渗透障碍'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左右定压的二维区域中，流体绕过中心圆形不渗透障碍的压力场'
#
# 【物理问题描述】
# 本模型模拟一个二维矩形多孔介质区域中的单相渗流问题。区域左侧（x=0）固定压力3MPa，
# 右侧（x=100）固定压力1MPa，上下边界无流动。在区域中心（50,25）处有一个半径为15的
# 不渗透圆形区域（渗透率为0），流体只能绕行通过。模型用于研究存在障碍物时的压力场分布。
#
# 【建模技术要点】
# 1. 使用create_cube创建100x50的矩形网格，z方向厚度1m
# 2. 使用tfc.create直接创建模型，通过函数方式定义孔隙度、初始压力、渗透率的空间分布
# 3. 在左右边界设置极大孔隙度（1e10），替代传统的定压边界条件
# 4. 在中心圆形区域设置渗透率为0，形成不渗透障碍
# 5. 流体属性使用h2o模块创建，密度1000kg/m^3，粘度1.0e-3 Pa.s
# 6. 使用tfc.solve自动求解稳态压力场
#
# 【关键参数】
# 孔隙度: 边界区域 1e10（等效定压边界），内部 0.2
# 渗透率: 内部 1e-14 m^2，障碍物区域 0
# 孔隙模量: 200e6 Pa
# 流体: 水（密度1000 kg/m^3，粘度 1e-3 Pa.s）
# 边界压力: 左侧 3MPa，右侧 1MPa

from zmlx import *

#: 计算区域的固定几何：x ∈ [0, :data:`DOMAIN_LX`]，y ∈ [0, :data:`DOMAIN_LY`]，
#: z 方向厚度 :data:`DOMAIN_LZ`（二维问题，厚度固定为 1 m）。
#:
#: ⚠️ 区域尺寸**不做成参数**：本案例的知识点是「圆形障碍如何改变绕流形态」，
#: 区域一旦可变，障碍坐标（``obs_x`` / ``obs_y`` / ``obs_r``）的含义就要跟着变，
#: 参数表会变得难以理解。需要换尺寸的，直接改这三个常量。
DOMAIN_LX = 100.0
DOMAIN_LY = 50.0
DOMAIN_LZ = 1.0


def create(jx=100, jy=50, p_left=3.0e6, p_right=1.0e6, p_init=2.0e6,
           porosity=0.2, perm=1.0e-14, pore_modulus=2.0e8, vis=1.0e-3,
           obs_x=50.0, obs_y=25.0, obs_r=15.0, cfl=0.2):
    """创建存在不渗透障碍物的二维渗流模型。

    构建一个左右两侧定压、上下无流动的矩形多孔介质区域，
    并在区域中心设置一个圆形不渗透障碍物。

    Args:
        jx: x方向（水平方向）的网格单元数量。
        jy: y方向（垂直方向）的网格单元数量。
        p_left: 左边界（x = 0）的固定压力，Pa。
        p_right: 右边界（x = 100 m）的固定压力，Pa。
        p_init: 内部单元（含障碍物内部）的初始压力，Pa。
        porosity: 内部区域的孔隙度（左右两列会被改成 1e10 作定压边界）。
        perm: 内部区域的渗透率，m²（障碍物内部为 0）。
        pore_modulus: 孔隙模量，Pa。
        vis: 流体粘性，Pa·s。
        obs_x: 圆形不渗透障碍的圆心 x 坐标，m。
        obs_y: 圆形不渗透障碍的圆心 y 坐标，m。
        obs_r: 圆形不渗透障碍的半径，m（0 = 无障碍）。
        cfl: 体积变化相对容差。

    Returns:
        model: 所创建的Seepage模型对象。

    Raises:
        ValueError: 障碍半径 / 孔隙度 / 渗透率 / 孔隙模量 / 粘性超出物理合理范围。
    """
    # ── 参数体检：宁可在这里报一条清楚的话，也不要让内核给出看不懂的断言 ──
    if obs_r < 0:
        raise ValueError(f'障碍半径必须 >= 0，实际是 {obs_r}')
    if not 0 < porosity < 1:
        raise ValueError(f'孔隙度必须在 (0, 1) 之间，实际是 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须 > 0，实际是 {perm}')
    if pore_modulus <= 0:
        raise ValueError(f'孔隙模量必须 > 0，实际是 {pore_modulus}')
    if vis <= 0:
        raise ValueError(f'流体粘性必须 > 0，实际是 {vis}')

    # 创建矩形网格：x范围0~100m，y范围0~50m，z方向厚度1m
    mesh = create_cube(x=linspace(0, DOMAIN_LX, jx + 1),
                       y=linspace(0, DOMAIN_LY, jy + 1),
                       z=[0, DOMAIN_LZ])
    x_min, x_max = mesh.get_pos_range(0)  # 单元中心坐标的范围（不是区域边界）
    # 判定「最外一列单元」的容差：单元中心恰好落在 x_min / x_max 上
    tol = 1.0e-6

    # 定义孔隙度的空间分布：左右边界（最外一列）孔隙度极大（等效定压边界），内部为设定值
    def get_fai(x, y, z):
        if x - x_min < tol or x_max - x < tol:
            return 1.0e10
        return porosity

    # 定义初始压力的空间分布：左边界 p_left，右边界 p_right，内部 p_init
    def get_p(x, y, z):
        if x - x_min < tol:
            return p_left
        if x_max - x < tol:
            return p_right
        return p_init

    # 定义渗透率的空间分布：圆形障碍内部为 0（不渗透），其余为设定值
    def get_k(x, y, z):
        if obs_r > 0 and get_distance([x, y], [obs_x, obs_y]) < obs_r:
            return 0
        return perm

    # 使用tfc引擎创建渗流模型
    model = tfc.create(mesh=mesh, cfl=cfl,
                       fludefs=[h2o.create(name='h2o', density=1000.0,
                                           viscosity=vis)],
                       porosity=get_fai, pore_modulus=pore_modulus,
                       p=get_p, s=1.0, perm=get_k
                       )
    return model


def fig_data(model, jx, jy, obs_x=50.0, obs_y=25.0, obs_r=15.0,
             p_range=(1.0e6, 3.0e6), n_level=9):
    """生成模型压力场的绘图数据。

    绘制压力分布云图，并把不渗透障碍物的位置用黑色虚线圆标出来。

    Args:
        model: Seepage模型对象。
        jx: x方向的网格单元数量。
        jy: y方向的网格单元数量。
        obs_x: 障碍物圆心 x 坐标，m。
        obs_y: 障碍物圆心 y 坐标，m。
        obs_r: 障碍物半径，m。
        p_range: 色标的压力范围 ``(最低, 最高)``，Pa。**固定下来**（而不是每帧取
            当前极值），动画过程中颜色与数值的对应关系才不会漂。
        n_level: 云图的等值线层数。

    Returns:
        一个fig.axes2对象，包含压力云图和障碍物标记。
    """
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jx, jy))
    p = tfc.get_p(model, shape=(jx, jy)) / 1e6  # Pa → MPa（图上一律用 MPa）
    lo, hi = p_range[0] / 1e6, p_range[1] / 1e6
    if not hi > lo:
        hi = lo + 1.0e-6
    items = [
        fig.contourf(x, y, p, levels=np.linspace(lo, hi, max(2, int(n_level))),
                     cbar=dict(label='压力 / MPa', shrink=0.7), cmap='coolwarm')
    ]
    if obs_r > 0:
        # 生成圆形标记，显示不渗透障碍物的边界
        angles = np.linspace(0, 2 * np.pi, 100)
        items.append(fig.curve(obs_x + obs_r * np.cos(angles),
                               obs_y + obs_r * np.sin(angles), 'k--'))
    return fig.axes2(
        *items,
        aspect='equal', xlabel='x / m', ylabel='y / m',
        title=f'压力场（t = {tfc.get_time(model, as_str=True)}）'
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 左右定压边界 + 中心圆形障碍.

    只画模型长什么样（边界压力、障碍位置、网格数量），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_left`` / ``p_right`` /
            ``obs_x`` / ``obs_y`` / ``obs_r``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力场）')
        ax.axis('off')

        # 计算区域：x ∈ [0, 100]，y ∈ [0, 50]
        ax.add_patch(Rectangle((0, 0), DOMAIN_LX, DOMAIN_LY, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        # 左右定压边界：两条加粗的竖线 + 压力标注
        ax.plot([0, 0], [0, DOMAIN_LY], color='#4575b4', lw=5, zorder=2)
        ax.plot([DOMAIN_LX, DOMAIN_LX], [0, DOMAIN_LY], color='#e05555', lw=5,
                zorder=2)
        ax.text(-1, DOMAIN_LY + 1.5,
                f'左端定压 {options["p_left"] / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#4575b4')
        ax.text(DOMAIN_LX + 1, DOMAIN_LY + 1.5,
                f'右端定压 {options["p_right"] / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#e05555')

        # 中心的不渗透障碍：实心灰圆 + 标注
        obs_x = float(options['obs_x'])
        obs_y = float(options['obs_y'])
        obs_r = float(options['obs_r'])
        if obs_r > 0:
            ax.add_patch(Circle((obs_x, obs_y), obs_r, facecolor='#cccccc',
                                edgecolor='#666666', lw=1.2, zorder=3))
            ax.text(obs_x, obs_y,
                    f'不渗透\nr = {obs_r:g} m',
                    ha='center', va='center', fontsize=9, zorder=4)

        # 绕流方向：从左到右的两条箭头（避开障碍）
        for y0 in (DOMAIN_LY * 0.15, DOMAIN_LY * 0.85):
            ax.annotate('', xy=(DOMAIN_LX * 0.9, y0),
                        xytext=(DOMAIN_LX * 0.1, y0),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})

        # 网格数量标注（区域下方，避开左右边界压力）
        ax.text(DOMAIN_LX / 2, -2.5,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（单元 {DOMAIN_LX / max(1, int(options["jx"])):g} × '
                f'{DOMAIN_LY / max(1, int(options["jy"])):g} m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-8, DOMAIN_LX + 8)
        ax.set_ylim(-9, DOMAIN_LY + 11)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出网格分辨率、障碍遮挡比例与理论达西流量（纯提示，不参与计算）.

    理论流量按**无障碍**的矩形区域估算：

    ``Q = K * A * dp / (mu * L)``，其中 ``A = 50 m * 1 m``、``L = 100 m``。
    实际流量会更小 —— 障碍挡住了这部分过流断面，流体必须绕行。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_left`` / ``p_right`` /
            ``obs_r``）。

    Returns:
        str: 一行提示；参数不合法（网格数 / 半径非正）时返回空串。
    """
    jx = int(options['jx'])
    jy = int(options['jy'])
    obs_r = float(options['obs_r'])
    if jx <= 0 or jy <= 0 or obs_r < 0:
        return ''
    dp = abs(float(options['p_left']) - float(options['p_right']))
    # 网格分辨率：两个方向的单元边长
    dx = DOMAIN_LX / jx
    dy = DOMAIN_LY / jy
    # 障碍占计算区域面积的比例（体积占比，二维下即面积占比）
    area_ratio = np.pi * obs_r ** 2 / (DOMAIN_LX * DOMAIN_LY) if obs_r > 0 else 0.0
    text = f'网格 {dx:g} × {dy:g} m；障碍占区域面积 {area_ratio * 100:.1f}%'
    # 理论达西流量：内部渗透率取自参数表（障碍区为 0，这里只做量级参考）
    perm = options.get('perm')
    vis = options.get('vis')
    if perm is not None and vis is not None and vis > 0:
        q = perm * (DOMAIN_LY * DOMAIN_LZ) * dp / (vis * DOMAIN_LX)
        text += f'；无障碍时理论流量 {q:.1e} m³/s（{q * 86400:.2f} m³/d）'
    return text


def main(jx=100, jy=50,
         p_left=3.0e6, p_right=1.0e6, p_init=2.0e6,
         porosity=0.2, perm=1.0e-14, pore_modulus=2.0e8, vis=1.0e-3,
         obs_x=50.0, obs_y=25.0, obs_r=15.0,
         time_days=30.0, cfl=0.2,
         logger=print):
    """主函数：创建模型、求解稳态压力场并实时显示。

    默认 100x50 的网格分辨率（单元 1 m × 1 m）、总模拟时间 30 天。求解过程中每画一帧
    就更新一次压力云图，可以看着压力场从初值逐步过渡到「绕过障碍物」的稳态分布。

    Args:
        jx: x方向（水平方向）网格数。
        jy: y方向（垂直方向）网格数。
        p_left: 左端固定压力，Pa。
        p_right: 右端固定压力，Pa。
        p_init: 内部初始压力，Pa。
        porosity: 内部孔隙度。
        perm: 内部渗透率，m²。
        pore_modulus: 孔隙模量，Pa。
        vis: 流体粘性，Pa·s。
        obs_x: 障碍物圆心 x 坐标，m。
        obs_y: 障碍物圆心 y 坐标，m。
        obs_r: 障碍物半径，m（0 = 无障碍）。
        time_days: 最大模拟时间，天。
        cfl: 体积变化相对容差。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 网格数; group=网格; range=10~400
        jy: label=y 网格数; group=网格; range=10~400
        p_left: label=左端压力; unit=Pa; group=边界条件; style=line; range=1e5~1e7
        p_right: label=右端压力; unit=Pa; group=边界条件; style=line; range=1e5~1e7
        p_init: label=初始压力; unit=Pa; group=边界条件; style=line; range=1e5~1e7
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=line; range=1e6~1e10
        vis: label=流体粘性; unit=Pa·s; group=物性; style=line; range=1e-5~1e-1
        obs_x: label=障碍圆心 x; unit=m; group=障碍物; range=0~100
        obs_y: label=障碍圆心 y; unit=m; group=障碍物; range=0~50
        obs_r: label=障碍半径; unit=m; group=障碍物; range=0~40
        time_days: label=最大模拟时间; unit=天; group=求解控制; decimals=1; range=1~10000
        cfl: label=CFL 数; group=求解控制; range=0.05~2
    """
    model = create(jx=jx, jy=jy, p_left=p_left, p_right=p_right, p_init=p_init,
                   porosity=porosity, perm=perm, pore_modulus=pore_modulus,
                   vis=vis, obs_x=obs_x, obs_y=obs_y, obs_r=obs_r, cfl=cfl)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（单元 {DOMAIN_LX / jx:g} × {DOMAIN_LY / jy:g} m），'
               f'压差 {(p_left - p_right) / 1e6:g} MPa，'
               f'障碍半径 {obs_r:g} m；求解 {time_days:g} 天。')

    # 求解稳态压力场，并在求解过程中实时更新压力云图
    # 色标范围取「边界压力 + 初始压力」的极值：这是整个过程中压力可能出现的区间
    p_range = (min(p_left, p_right, p_init), max(p_left, p_right, p_init))
    tfc.solve(model, time_max=3600 * 24 * time_days,
              extra_plot=lambda: fig.show(
                  fig_data(model, jx, jy, obs_x=obs_x, obs_y=obs_y, obs_r=obs_r,
                           p_range=p_range),
                  caption='模型状态', clear=True)
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
