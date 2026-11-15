# ** desc = '非均匀导热系数热传导：随机场划分高热导区(1 W/m·K)与近绝热区(0.0001 W/m·K)，两口500K热源井加热100年+自然扩散20年'
# ** highlight = '#fc4e2a'
# ** has_option = True
# ** caption = '非均匀导热系数（随机场）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：随机场的导热系数差异下，两口热源井的加热与自然扩散'
#
# 二维非均匀导热系数下的热传导模拟。
#
# 物理问题：
#     在一个100m x 100m的二维方形区域内，岩体初始温度为400K。
#     利用load_igg()生成一个随机场函数，定义非均匀导热系数：
#         - 场函数值 > threshold 的区域，导热系数为 cond_hot（高热导区）
#         - 场函数值 <= threshold 的区域，导热系数为 cond_cold（近绝热区）
#     在 (0,-well_y) 和 (0,well_y) 位置设置两口热源井，温度为 well_t。
#     阶段1：热源井持续加热，观察热量在非均匀介质中的传播路径。
#     阶段2：移除热源井（恢复mc属性），观察热量自发扩散。
#
# 关键技术：
#     - 使用 tfc.create() 创建热传导模型
#     - 通过备份和恢复 mc（热容）属性来实现热源井的"开关"
#     - 高分辨率网格以清晰显示非均匀导热的影响
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# cond_hot / cond_cold（高/低导热系数）、well_t / well_y（热源井）、两阶段时长。

from zmlx import *


def create(jx, jy,
           t_init=400.0, denc=1.0e6,
           cond_hot=1.0, cond_cold=1.0e-4, threshold=0.5,
           dt_max=3600 * 24 * 7.0):
    """
    创建非均匀导热系数的热传导模型。

    Args:
        jx: x 方向网格数
        jy: y 方向网格数
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        cond_hot: 高热导区的导热系数，W/(m·K)。
        cond_cold: 近绝热区的导热系数，W/(m·K)。
        threshold: 随机场的分界阈值。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage对象：初始化后的热传导模型
    """
    # 利用load_igg生成一个随机场，用于定义非均匀导热系数
    f = load_igg(xmin=-50, xmax=50, ymin=-50, ymax=50)

    def heat_cond(x, y, z):
        """根据空间位置返回导热系数值。"""
        return cond_hot if f(x, y) > threshold else cond_cold

    return tfc.create(
        mesh=create_cube(
            np.linspace(-50, 50, jx + 1),  # x方向网格节点
            np.linspace(-50, 50, jy + 1),  # y方向网格节点
            (-0.5, 0.5)),                  # z方向薄层
        temperature=t_init,
        denc=denc,
        heat_cond=heat_cond,               # 非均匀导热系数函数
        dt_max=dt_max,
    )


def backup_mc(model: Seepage):
    """备份所有单元格的 mc（热容）属性到 backup 字段。"""
    ca_mc = model.get_cell_key('mc')
    ca_backup = model.reg_cell_key('backup')
    cells = as_numpy(model).cells
    cells.set(ca_backup, cells.get(ca_mc))


def restore_mc(model: Seepage):
    """从 backup 字段恢复 mc（热容）属性。"""
    ca_mc = model.get_cell_key('mc')
    ca_backup = model.get_cell_key('backup')
    cells = as_numpy(model).cells
    cells.set(ca_mc, cells.get(ca_backup))


def set_well(model, temp, poses, well_mc=1.0e10):
    """在指定位置设置恒温热源井。"""
    ca_t = model.get_cell_key('temperature')
    ca_mc = model.get_cell_key('mc')
    for x, y in poses:
        cell = model.get_nearest_cell(pos=[x, y, 0])
        if cell is None:
            raise ValueError('找不到井对应的单元格，请检查网格参数')
        cell.set_attr(ca_t, temp)      # 设置目标温度
        cell.set_attr(ca_mc, well_mc)  # 极大热容，使温度几乎不变


def show(model: Seepage, jx, jy, caption=None, t_ref=300.0):
    """绘制温度场的云图。"""
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jy, jx))
    t = tfc.get_ca(model, model.get_cell_key('temperature'), shape=(jx, jy)) - t_ref
    items = [item('contourf', x, y, t, cmap='coolwarm', cbar={'label': 'temperature (K)', 'shrink': 0.7})]
    plot(add_axes2, add_items, *items,
         xlabel="x/m", ylabel="y/m", title=f'Time = {tfc.get_time(model, as_str=True)}',
         tight_layout=True,
         caption=caption, aspect='equal')


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 两口热源井.

    Args:
        options: 参数字典（至少含 ``well_y`` / ``well_t`` / ``cond_hot`` /
            ``cond_cold``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        wy = float(options['well_y'])
        for y in (-wy, wy):
            ax.plot([0], [y], marker='o', markersize=9, color='#e05555')
            ax.text(2, y, f'井 {float(options["well_t"]):g} K', ha='left',
                    va='center', fontsize=9, color='#e05555')
        ax.text(-45, 45, f'K高 = {float(options["cond_hot"]):g} W/(m·K)\n'
                         f'K低 = {float(options["cond_cold"]):g} W/(m·K)',
                ha='left', va='top', fontsize=8, color='#555555')
        ax.text(0, -57, f'导热系数由随机场划分；{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出两阶段总时长与导热系数对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``heat_years`` / ``diffuse_years`` /
            ``cond_hot`` / ``cond_cold``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        h = float(options['heat_years'])
        d = float(options['diffuse_years'])
        kh = float(options['cond_hot'])
        kc = float(options['cond_cold'])
    except (KeyError, TypeError, ValueError):
        return ''
    if h <= 0 or d < 0 or kc <= 0:
        return ''
    return (f'高/低导热比 {kh / kc:.0f}；加热 {h:g} 年 + 扩散 {d:g} 年 '
            f'= {h + d:g} 年')


def main(jx=100, jy=100,
         t_init=400.0, denc=1.0e6,
         cond_hot=1.0, cond_cold=1.0e-4, threshold=0.5,
         well_t=500.0, well_y=45.0, well_mc=1.0e10,
         heat_years=100.0, diffuse_years=20.0,
         dt_max=3600 * 24 * 7.0, logger=print):
    """
    主函数：执行两阶段热传导模拟。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        cond_hot: 高热导区的导热系数，W/(m·K)。
        cond_cold: 近绝热区的导热系数，W/(m·K)。
        threshold: 随机场的分界阈值。
        well_t: 热源井温度，K。
        well_y: 两口井的 y 坐标（±well_y），m。
        well_mc: 井点的体积热容，J/(m³·K)。
        heat_years: 加热阶段时长，年。
        diffuse_years: 自然扩散阶段时长，年。
        dt_max: 最大时间步长，s。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=10~300
        jy: label=y 方向网格数; group=网格; range=10~300
        t_init: label=初始温度; unit=K; group=温度; range=250~800
        well_t: label=热源井温; unit=K; group=温度; range=250~1000
        well_y: label=井位 ±y; unit=m; group=井; range=1~49
        well_mc: label=井点热容; unit=J/(m³·K); group=井; style=log; range=1e6~1e14
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e5~1e8
        cond_hot: label=高导热系数; unit=W/(m·K); group=物性; style=log; range=1e-3~100
        cond_cold: label=低导热系数; unit=W/(m·K); group=物性; style=log; range=1e-6~1
        threshold: label=随机场阈值; group=物性; range=0~1
        heat_years: label=加热时长; unit=年; group=阶段; range=0.01~1000
        diffuse_years: label=扩散时长; unit=年; group=阶段; range=0~1000
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if t_init <= 0 or well_t <= 0:
        raise ValueError(f'温度必须为正，实际 {t_init}, {well_t}')
    if cond_hot <= 0 or cond_cold <= 0:
        raise ValueError(f'导热系数必须为正，实际 {cond_hot}, {cond_cold}')
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f'阈值必须在 [0, 1]，实际 {threshold}')
    if not 0.0 < well_y < 50.0:
        raise ValueError(f'井位必须在 (0, 50)，实际 {well_y}')
    if heat_years <= 0 or diffuse_years < 0:
        raise ValueError(f'阶段时长不合法，实际 {heat_years}, {diffuse_years}')
    if dt_max <= 0:
        raise ValueError(f'最大步长必须为正，实际 {dt_max}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, t_init=t_init, denc=denc,
                   cond_hot=cond_hot, cond_cold=cond_cold,
                   threshold=threshold, dt_max=dt_max)
    backup_mc(model)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，高/低导热 {cond_hot:g}/{cond_cold:g} W/(m·K)，'
               f'井温 {well_t:g} K；加热 {heat_years:g} 年 + 扩散 {diffuse_years:g} 年。')

    set_well(model, well_t, poses=[(0, -well_y), (0, well_y)], well_mc=well_mc)
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段1'),
              time_forward=3600 * 24 * 365 * heat_years)

    restore_mc(model)
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段2'),
              time_forward=3600 * 24 * 365 * diffuse_years)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
