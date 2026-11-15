# ** desc = '对流+扩散综合效应（水平面版）：二维平面两个不同CO2浓度圆区，密度差驱动对流的同时CO2组分扩散(1e-9 m²/s)'
# ** highlight = '#1a9641'
# ** has_option = True
# ** caption = '对流 + 扩散（水平面）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：两个 CO2 浓度异常区，密度差驱动对流、组分同时扩散'
#
# 本案例模拟密度差驱动下的对流与扩散综合效应。在二维水平（xy）平面中设置两个
# 不同CO2浓度的圆形区域，由于浓度差导致密度差异，在重力作用下驱动流体运移。
# 同时，模型中还添加了CO2组分的扩散设置，从而同时考虑对流和扩散两种传质机制。
# 主要用于演示tfc求解器中扩散模块的启用方法以及多组分输运的可视化。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# radius（异常区半径）、co2 三个区的浓度、diff（扩散系数）、step_max（步数）。

from zmlx import *


def show(model: Seepage, jx, jy, time=None):
    """
    显示模型的CO2浓度分布

    Args:
        model: 渗流模型，Seepage类的对象
        jx: 单元的数量，x方向
        jy: 单元的数量，y方向
        time: 模拟的时间，单位：s
    """
    assert np is not None, 'numpy is not imported'

    # 将模型单元数据转为numpy数组并按网格形状重塑
    cells = as_numpy(model).cells
    x = np.reshape(cells.x, (jx, jy))
    y = np.reshape(cells.y, (jx, jy))
    # 获取CO2在液相中的浓度，并重塑为二维矩阵
    c = tfc.get_c(model, 'co2', 'liq', shape=[jx, jy])

    # 使用填充等值线展示CO2浓度分布
    fig.show(
        fig.axes2(
            fig.contourf(
                x, y, c, cmap='coolwarm',
                cbar={'label': 'CO2 Concentration', 'shrink': 0.7},
            ),
            title=f'CO2浓度分布. 时间={time2str(time)}', xlabel="x/m", ylabel="y/m",
            aspect='equal'
        ),
        fig.tight_layout(),
        caption='浓度分布'
    )


def draw_sketch(options):
    """画出**模型设置示意图**：矩形平面 + 两个 CO2 浓度异常圆区.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` /
            ``co2_bottom`` / ``co2_top`` / ``co2_bg``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流-扩散）')
        ax.axis('off')
        jx, jy = float(options['jx']), float(options['jy'])
        ax.add_patch(Rectangle((0, 0), jx, jy, fill=False,
                               edgecolor='gray', lw=1.5))
        r = float(options['radius'])
        ax.add_patch(Circle((jx * 0.3, jy * 0.3), r, facecolor='#4575b4',
                            edgecolor='none', alpha=0.7))
        ax.text(jx * 0.3, jy * 0.3, f'co2={float(options["co2_bottom"]):g}',
                ha='center', va='center', fontsize=8, color='white')
        ax.add_patch(Circle((jx * 0.7, jy * 0.7), r, facecolor='#e05555',
                            edgecolor='none', alpha=0.7))
        ax.text(jx * 0.7, jy * 0.7, f'co2={float(options["co2_top"]):g}',
                ha='center', va='center', fontsize=8, color='white')
        ax.text(jx / 2, jy * 0.5, f'背景 co2={float(options["co2_bg"]):g}',
                ha='center', va='center', fontsize=9, color='#555555')
        ax.text(jx / 2, -jy * 0.06, f'{int(jx)} × {int(jy)} 网格，'
                                    f'半径 {r:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-jx * 0.05, jx * 1.05)
        ax.set_ylim(-jy * 0.12, jy * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出圆形异常区的扩散特征时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``radius`` / ``diff``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        diff = float(options['diff'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or diff <= 0:
        return ''
    t = r * r / diff
    return f'扩散特征时间 r²/d ≈ {t:.2e} s（{t / 86400:.2f} 天）'


def main(jx=50, jy=50,
         radius=3.0,
         co2_bottom=0.0, co2_top=0.1, co2_bg=0.05,
         porosity=0.2, p_init=1.5e6, perm=1.0e-14,
         diff=1.0e-9, cfl=0.5, diff_cfl=0.2,
         dt=10.0, dt_max=1.0e10, step_max=100,
         gravity_y=-1.0, logger=print):
    """
    主函数：创建模型、运行、绘制结果

    在二维平面上设置初始CO2浓度不均匀分布：两个圆形区域分别具有
    低/高 CO2 浓度，背景为中间浓度。由于密度差和重力作用形成对流，
    同时CO2的分子扩散促使浓度均匀化。

    Args:
        jx: x 方向网格数（同时是区域边长，m；单元边长 1 m）。
        jy: y 方向网格数（同时是区域边长，m）。
        radius: 两个圆形异常区的半径，m。
        co2_bottom: 左下圆形区的 CO2 质量分数。
        co2_top: 右上圆形区的 CO2 质量分数。
        co2_bg: 背景 CO2 质量分数。
        porosity: 孔隙度。
        p_init: 初始压力，Pa。
        perm: 渗透率，m²。
        diff: CO2 在液相中的扩散系数，m²/s。
        cfl: 流动 CFL 数。
        diff_cfl: 扩散 CFL 数。
        dt: 初始时间步长，s。
        dt_max: 最大时间步长，s。
        step_max: 最大求解步数。
        gravity_y: 重力加速度的 y 分量，m/s²。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        radius: label=异常区半径; unit=m; group=初始条件; range=0.5~20
        co2_bottom: label=左下区 CO2 浓度; group=初始条件; range=0~1
        co2_top: label=右上区 CO2 浓度; group=初始条件; range=0~1
        co2_bg: label=背景 CO2 浓度; group=初始条件; range=0~1
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-10
        diff: label=扩散系数; unit=m²/s; group=物性; style=log; range=1e-12~1e-5
        cfl: label=流动 CFL 数; group=时间推进; range=0.01~2
        diff_cfl: label=扩散 CFL 数; group=时间推进; range=0.01~2
        dt: label=初始步长; unit=s; group=时间推进; style=log; range=1e-2~1e6
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1~1e12
        step_max: label=最大步数; group=时间推进; range=1~10000
        gravity_y: label=重力加速度 (y); unit=m/s²; group=初始条件; range=-100~100

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if radius <= 0:
        raise ValueError(f'异常区半径必须为正，实际 {radius}')
    for name, value in (('co2_bottom', co2_bottom), ('co2_top', co2_top),
                        ('co2_bg', co2_bg)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f'{name} 必须在 [0, 1]，实际 {value}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_init <= 0 or perm <= 0 or diff <= 0:
        raise ValueError('压力 / 渗透率 / 扩散系数必须为正')
    if cfl <= 0 or diff_cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}, {diff_cfl}')
    if dt <= 0 or dt_max <= 0 or step_max < 1:
        raise ValueError(f'步长 / 步数不合法，实际 {dt}, {dt_max}, {step_max}')

    jx, jy = int(jx), int(jy)
    step_max = int(step_max)

    # 创建二维矩形网格（xy平面，z方向厚度1m）
    mesh = create_cube(
        x=linspace(0, jx, jx + 1),
        y=linspace(0, jy, jy + 1),
        z=[-0.5, 0.5]
    )

    # 定义流体：水溶液，含 CO2 组分
    fludefs = [create_aqueous(co2=[0.1, 1.1])]

    def get_s(x, y, z):
        """根据坐标设置初始 CO2 浓度分布（两个圆形异常区 + 背景）。"""
        # 左下圆形区域
        if get_distance([x, y], [jx * 0.3, jy * 0.3]) < radius:
            return dict(h2o=1.0 - co2_bottom, co2=co2_bottom)
        # 右上圆形区域
        elif get_distance([x, y], [jx * 0.7, jy * 0.7]) < radius:
            return dict(h2o=1.0 - co2_top, co2=co2_top)
        # 背景区域
        else:
            return dict(h2o=1.0 - co2_bg, co2=co2_bg)

    # 创建TFC耦合模型
    model = tfc.create(
        mesh=mesh,
        cfl=cfl,
        fludefs=fludefs,
        s=get_s,
        use_mass=True,
        porosity=porosity,
        p=p_init,
        perm=perm,
        gravity=[0, gravity_y, 0]
    )
    # 添加CO2扩散设置
    diffusion.add_setting(model, 'co2', 'liq', d=diff, cfl=diff_cfl)

    # 设置初始时间步长和最大时间步长
    tfc.set_dt(model, dt)
    tfc.set_dt_max(model, dt_max)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，异常区半径 {radius:g} m，扩散系数 {diff:g} m²/s，'
               f'最多 {step_max} 步。')

    # 求解，每一步后更新图形显示
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, time=tfc.get_time(model)),
              step_max=step_max)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
