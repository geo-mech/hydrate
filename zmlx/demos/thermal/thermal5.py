# ** desc = '三阶段温度场模拟：四点500K高温井加热5年→移除热源自然扩散2年→300K低温井冷却5年，演示热容备份/恢复实现热源开关'
# ** highlight = '#fc4e2a'
# ** has_option = True
# ** caption = '三阶段加热-扩散-冷却'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：四点热源加热 → 撤掉热源扩散 → 低温井冷却'
#
# 本案例演示多阶段热传导模拟，包含加热、扩散和冷却三个连续阶段。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻全部为 400K。
# 阶段1（加热）：在四个位置设置高温井，通过极大热容固定井点温度，热量向周围扩散。
# 阶段2（扩散）：移除井点（恢复原始热容），让热量自然扩散。
# 阶段3（冷却）：在相同四个位置设置低温井，模拟冷却过程。
# 关键技巧：backup_mc() 保存热容数组 -> set_well() 修改热容固定温度 ->
# restore_mc() 恢复原始热容，实现"钉扎/释放"温度功能。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# 井温、井位距离、三个阶段的时长。

from zmlx import *


def create(jx, jy,
           t_init=400.0, denc=1.0e6, heat_cond=1.0,
           dt_max=3600 * 24 * 7.0):
    """
    创建基础热传导模型（不设置任何井/边界条件）。

    Args:
        jx: x 方向单元数
        jy: y 方向单元数
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage: 构建完成的模型对象
    """
    return tfc.create(
        mesh=create_cube(
            np.linspace(-50, 50, jx + 1),  # x方向网格
            np.linspace(-50, 50, jy + 1),  # y方向网格
            (-0.5, 0.5)),                  # z方向仅1层
        temperature=t_init,
        denc=denc,
        heat_cond=heat_cond,
        dt_max=dt_max,
    )


def backup_mc(model: Seepage):
    """
    备份所有单元的热容 (mc) 属性到 'backup' 字段。

    Args:
        model: Seepage 模型对象
    """
    ca_mc = model.get_cell_key('mc')         # 获取热容属性键
    ca_backup = model.reg_cell_key('backup')  # 注册/获取备份字段键
    cells = as_numpy(model).cells             # 将单元格数据转为NumPy数组
    cells.set(ca_backup, cells.get(ca_mc))    # 将mc的值复制到backup字段


def restore_mc(model: Seepage):
    """
    从 'backup' 字段恢复所有单元的热容 (mc) 属性。

    Args:
        model: Seepage 模型对象
    """
    ca_mc = model.get_cell_key('mc')
    ca_backup = model.get_cell_key('backup')
    cells = as_numpy(model).cells
    cells.set(ca_mc, cells.get(ca_backup))


def set_well(model, temp, poses, well_mc=1.0e10):
    """
    在指定位置设置井（温度钉扎点）。

    Args:
        model: Seepage 模型对象
        temp: 井的目标温度 (K)
        poses: 井的位置列表，每个元素为 (x, y) 坐标
        well_mc: 井点的体积热容，J/(m³·K)（取大值钉扎温度）。
    """
    ca_t = model.get_cell_key('temperature')
    ca_mc = model.get_cell_key('mc')
    for x, y in poses:
        cell = model.get_nearest_cell(pos=[x, y, 0])
        if cell is None:
            raise ValueError('找不到井对应的单元格，请检查网格参数')
        cell.set_attr(ca_t, temp)    # 设置井点温度
        cell.set_attr(ca_mc, well_mc)  # 极大热容，使温度被"钉扎"


def show(model: Seepage, jx, jy, caption=None, t_ref=300.0):
    """
    显示当前温度场。

    Args:
        model: Seepage 模型对象
        jx: x 方向单元数
        jy: y 方向单元数
        caption: 图形标题（用于区分不同模拟阶段）
        t_ref: 绘图时减去的参考温度，K。
    """
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jy, jx))
    t = tfc.get_ca(model, model.get_cell_key('temperature'), shape=(jx, jy)) - t_ref
    cmap = 'coolwarm'
    items = [item('surf', x, y, t * 100, t, cbar={'label': 'temperature (K)', 'shrink': 0.7}, cmap=cmap),
             item('contourf', x, y, t, cmap=cmap)
             ]
    plot(add_axes3, add_items, *items,
         xlabel="x/m", ylabel="y/m", title=f'Time = {tfc.get_time(model, as_str=True)}',
         tight_layout=True,
         caption=caption)


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 四个井位 + 三阶段时间轴.

    Args:
        options: 参数字典（至少含 ``well_r`` / ``t_hot`` / ``t_cold`` /
            ``heat_years`` / ``diffuse_years`` / ``cool_years``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看三阶段温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        r = float(options['well_r'])
        for x, y in ((-r, 0), (r, 0), (0, -r), (0, r)):
            ax.plot([x], [y], marker='o', markersize=8, color='#e05555')
        ax.text(0, 0, f'井距中心 {r:g} m', ha='center', va='center',
                fontsize=9, color='#555555')
        ax.text(0, -57,
                f'① 加热 {float(options["heat_years"]):g} 年（{float(options["t_hot"]):g} K）→ '
                f'② 扩散 {float(options["diffuse_years"]):g} 年 → '
                f'③ 冷却 {float(options["cool_years"]):g} 年（{float(options["t_cold"]):g} K）',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出三阶段总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``heat_years`` / ``diffuse_years`` /
            ``cool_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        h = float(options['heat_years'])
        d = float(options['diffuse_years'])
        c = float(options['cool_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if h <= 0 or d < 0 or c <= 0:
        return ''
    return f'三阶段总时长 {h + d + c:g} 年（{h:g} + {d:g} + {c:g}）'


def main(jx=50, jy=50,
         t_init=400.0, denc=1.0e6, heat_cond=1.0,
         well_r=20.0, well_mc=1.0e10,
         t_hot=500.0, t_cold=300.0,
         heat_years=5.0, diffuse_years=2.0, cool_years=5.0,
         dt_max=3600 * 24 * 7.0, logger=print):
    """
    主函数：执行三阶段热传导模拟。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        well_r: 四个井到中心的距离，m。
        well_mc: 井点的体积热容，J/(m³·K)。
        t_hot: 加热阶段井温，K。
        t_cold: 冷却阶段井温，K。
        heat_years: 加热阶段时长，年。
        diffuse_years: 自然扩散阶段时长，年。
        cool_years: 冷却阶段时长，年。
        dt_max: 最大时间步长，s。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        t_init: label=初始温度; unit=K; group=温度; range=250~800
        t_hot: label=加热井温; unit=K; group=温度; range=250~1000
        t_cold: label=冷却井温; unit=K; group=温度; range=250~800
        well_r: label=井距中心; unit=m; group=井; range=1~45
        well_mc: label=井点热容; unit=J/(m³·K); group=井; style=log; range=1e6~1e14
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e5~1e8
        heat_cond: label=热导率; unit=W/(m·K); group=物性; range=0.1~20
        heat_years: label=加热时长; unit=年; group=阶段; range=0.01~1000
        diffuse_years: label=扩散时长; unit=年; group=阶段; range=0~1000
        cool_years: label=冷却时长; unit=年; group=阶段; range=0.01~1000
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if t_init <= 0 or t_hot <= 0 or t_cold <= 0:
        raise ValueError(f'温度必须为正，实际 {t_init}, {t_hot}, {t_cold}')
    if not 0.0 < well_r < 50.0:
        raise ValueError(f'井距中心必须在 (0, 50)，实际 {well_r}')
    if well_mc <= 0 or denc <= 0 or heat_cond <= 0:
        raise ValueError('热容 / 热导率必须为正')
    if heat_years <= 0 or cool_years <= 0 or diffuse_years < 0:
        raise ValueError(f'阶段时长不合法，实际 {heat_years}, {diffuse_years}, {cool_years}')
    if dt_max <= 0:
        raise ValueError(f'最大步长必须为正，实际 {dt_max}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, t_init=t_init, denc=denc,
                   heat_cond=heat_cond, dt_max=dt_max)
    backup_mc(model)                                                    # 备份原始热容

    poses = [(-well_r, 0), (well_r, 0), (0, -well_r), (0, well_r)]
    if logger is not None:
        logger(f'{jx} × {jy} 网格，井距中心 {well_r:g} m；'
               f'加热 {heat_years:g} 年 → 扩散 {diffuse_years:g} 年 → '
               f'冷却 {cool_years:g} 年。')

    set_well(model, t_hot, poses, well_mc)                              # 阶段1：高温井
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段1'),
              time_forward=3600 * 24 * 365 * heat_years)

    restore_mc(model)                                                   # 释放井点约束
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段2'),
              time_forward=3600 * 24 * 365 * diffuse_years)

    set_well(model, t_cold, poses, well_mc)                             # 阶段3：低温井
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段3'),
              time_forward=3600 * 24 * 365 * cool_years)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
