# ** desc = '点状冷源导热：50×50区域初始400K，中心(0,0)低温点300K以极大热容钉扎温度，模拟20年热量向冷源汇聚扩散'
# ** highlight = '#fc4e2a'
# ** has_option = True
# ** caption = '点状冷源导热'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：区域初始高温，中心一个恒温冷点，看热量向冷源汇聚'
#
# 本案例演示带点状冷源的热传导问题。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻全部为 400K，
# 在中心点设置一个低温点 (300K) 作为热汇。
# 该低温点具有极大的热容 (1e10)，使其温度在模拟期间几乎保持不变，
# 模拟总时长 20 年。
# 可视化方法：三维曲面图 (surf) + 等值线填充图 (contourf) 叠加显示。
# 关键技巧：通过 set_attr 修改 mc 属性可实现"钉扎"某个位置的温度。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# t_init / t_cold（初始与冷源温度）、cold_mc（冷源热容）、time_years。

from zmlx import *


def create(jx, jy,
           t_init=400.0, t_cold=300.0, cold_mc=1.0e10,
           cold_x=0.0, cold_y=0.0,
           denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, time_years=20.0):
    """
    创建带点状冷源的热传导模型。

    在方形区域内设置均匀初始温度，然后在指定位置设置一个低温点，
    并赋予其极大的热容，使其温度近似恒定，作为热汇吸收周围热量。

    Args:
        jx: x 方向单元数
        jy: y 方向单元数
        t_init: 区域初始温度，K。
        t_cold: 冷源温度，K。
        cold_mc: 冷源的体积热容，J/(m³·K)（取大值钉扎温度）。
        cold_x / cold_y: 冷源位置，m。
        denc: 背景体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        time_years: 模拟总时长，年。

    Returns:
        Seepage: 构建完成的模型对象
    """
    model = tfc.create(
        mesh=create_cube(
            np.linspace(-50, 50, jx + 1),  # x方向网格
            np.linspace(-50, 50, jy + 1),  # y方向网格
            (-0.5, 0.5)),                  # z方向仅1层
        temperature=t_init,
        denc=denc,
        heat_cond=heat_cond,
        dt_max=dt_max,
        texts={'solve': {'time_max': 3600 * 24 * 365 * time_years, }}
    )
    ca_t = model.get_cell_key('temperature')  # 温度属性键
    ca_mc = model.get_cell_key('mc')           # 热容属性键
    cell = model.get_nearest_cell(pos=[cold_x, cold_y, 0])  # 最接近冷源位置的单元格
    if cell is None:
        raise ValueError('找不到冷源对应的单元格，请检查网格参数')
    cell.set_attr(ca_t, t_cold)    # 冷源温度
    cell.set_attr(ca_mc, cold_mc)  # 极大热容，使温度几乎不变（热汇）
    return model


def show(model: Seepage, jx, jy, t_ref=300.0):
    """
    显示当前温度场（三维曲面 + 等值线叠加）。

    Args:
        model: Seepage 模型对象
        jx: x 方向单元数（用于重塑数据为网格形状）
        jy: y 方向单元数
        t_ref: 绘图时减去的参考温度，K。
    """
    x = tfc.get_x(model, shape=(jx, jy))        # 获取x坐标
    y = tfc.get_y(model, shape=(jy, jx))        # 获取y坐标
    t = tfc.get_ca(model, model.get_cell_key('temperature'), shape=(jx, jy)) - t_ref
    cmap = 'coolwarm'
    items = [item('surf', x, y, t * 100, t, cbar={'label': 'temperature (K)', 'shrink': 0.7}, cmap=cmap),
             item('contourf', x, y, t, cmap=cmap)
             ]
    plot(add_axes3, add_items, *items,
         xlabel="x/m", ylabel="y/m", title=f'Time = {tfc.get_time(model, as_str=True)}',
         tight_layout=True,
         caption='温度场')


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心冷源.

    Args:
        options: 参数字典（至少含 ``cold_x`` / ``cold_y`` / ``t_cold`` / ``t_init``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f6d5d5',
                               edgecolor='gray', lw=1.2))
        ax.text(-45, 45, f'{float(options["t_init"]):g} K', ha='left',
                va='top', fontsize=9, color='#a03030')
        ax.plot([float(options['cold_x'])], [float(options['cold_y'])],
                marker='o', markersize=10, color='#4575b4')
        ax.text(float(options['cold_x']), float(options['cold_y']),
                f' 冷源 {float(options["t_cold"]):g} K', ha='left', va='center',
                fontsize=9, color='#4575b4')
        ax.text(-45, -45, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                          f'{float(options["time_years"]):g} 年',
                ha='left', va='bottom', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-58, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出热扩散特征时间（纯提示，不参与计算）.

    距离取冷源到边界的距离，``t ≈ L²·ρc/K``。

    Args:
        options: 参数字典（至少含 ``denc`` / ``heat_cond`` / ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        denc = float(options['denc'])
        k = float(options['heat_cond'])
        years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if denc <= 0 or k <= 0 or years <= 0:
        return ''
    L = 50.0
    t = L * L * denc / k
    return (f'冷源到边界 50 m，特征扩散时间 L²·ρc/K ≈ {t:.2e} s'
            f'（{t / 86400 / 365:.1f} 年），模拟 {years:g} 年')


def main(jx=50, jy=50,
         t_init=400.0, t_cold=300.0, cold_mc=1.0e10,
         cold_x=0.0, cold_y=0.0,
         denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, time_years=20.0,
         logger=print):
    """
    主函数：创建冷源模型并启动求解。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        t_init: 区域初始温度，K。
        t_cold: 冷源温度，K。
        cold_mc: 冷源的体积热容，J/(m³·K)。
        cold_x / cold_y: 冷源位置，m。
        denc: 背景体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        time_years: 模拟总时长，年。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        t_init: label=初始温度; unit=K; group=温度; range=250~800
        t_cold: label=冷源温度; unit=K; group=温度; range=250~800
        cold_mc: label=冷源热容; unit=J/(m³·K); group=温度; style=log; range=1e6~1e14
        cold_x: label=冷源位置 x; unit=m; group=几何; range=-50~50
        cold_y: label=冷源位置 y; unit=m; group=几何; range=-50~50
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e5~1e8
        heat_cond: label=热导率; unit=W/(m·K); group=物性; range=0.1~20
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        time_years: label=模拟时长; unit=年; group=时间推进; range=0.01~1000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if t_init <= 0 or t_cold <= 0:
        raise ValueError(f'温度必须为正，实际 {t_init}, {t_cold}')
    if cold_mc <= 0 or denc <= 0 or heat_cond <= 0:
        raise ValueError('热容 / 热导率必须为正')
    if dt_max <= 0 or time_years <= 0:
        raise ValueError(f'步长 / 时长必须为正，实际 {dt_max}, {time_years}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, t_init=t_init, t_cold=t_cold, cold_mc=cold_mc,
                   cold_x=cold_x, cold_y=cold_y, denc=denc,
                   heat_cond=heat_cond, dt_max=dt_max, time_years=time_years)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，初始 {t_init:g} K，冷源 {t_cold:g} K，'
               f'模拟 {time_years:g} 年。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, t_ref=t_cold))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
