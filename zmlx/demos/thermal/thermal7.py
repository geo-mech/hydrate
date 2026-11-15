# ** desc = '各向异性导热系数热传导：Tensor3定义xx=3、yy=0.1、zz=1 W/m·K，中心500K热源井模拟10年温度扩散，展示各向异性传播差异'
# ** highlight = '#fc4e2a'
# ** has_option = True
# ** caption = '各向异性导热系数'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：x/y 方向导热系数不同，热源温度场沿不同方向传播快慢不同'
#
# 二维各向异性导热系数下的热传导模拟。
#
# 物理问题：
#     在一个100m x 100m的二维方形区域内，岩体初始温度为400K。
#     导热系数使用Tensor3定义各向异性：
#         - xx = cond_x（x方向导热）
#         - yy = cond_y（y方向导热）
#         - zz = cond_z（z方向导热）
#     在中心设置一个高温井，模拟一定年限内的温度扩散过程。
#
# 关键技术：
#     - 使用 Tensor3 对象定义各向异性导热系数
#     - 展示了各向异性介质中热流沿不同方向传播速度的差异
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格）、
# cond_x / cond_y / cond_z（各向异性导热系数）、well_t（井温）、time_years。

from zmlx import *


def create(jx, jy,
           t_init=400.0, denc=1.0e6,
           cond_x=3.0, cond_y=0.1, cond_z=1.0,
           dt_max=3600 * 24 * 7.0):
    """
    创建各向异性导热系数的热传导模型。

    Args:
        jx: x 方向网格数
        jy: y 方向网格数
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        cond_x / cond_y / cond_z: x / y / z 方向的导热系数，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage对象：初始化后的热传导模型
    """
    return tfc.create(
        mesh=create_cube(
            np.linspace(-50, 50, jx + 1),  # x方向：-50m 到 50m
            np.linspace(-50, 50, jy + 1),  # y方向：-50m 到 50m
            (-0.5, 0.5)),                  # z方向：单层薄片
        temperature=t_init,
        denc=denc,
        heat_cond=Tensor3(xx=cond_x, yy=cond_y, zz=cond_z),  # 各向异性导热系数
        dt_max=dt_max,
    )


def backup_mc(model: Seepage):
    """备份所有单元格的 mc（热容）属性到 backup 字段。"""
    ca_mc = model.get_cell_key('mc')
    ca_backup = model.reg_cell_key('backup')
    cells = as_numpy(model).cells
    cells.set(ca_backup, cells.get(ca_mc))


def set_well(model, temp, poses, well_mc=1.0e10):
    """在指定位置设置恒温热源/冷源井。"""
    ca_t = model.get_cell_key('temperature')
    ca_mc = model.get_cell_key('mc')
    for x, y in poses:
        cell = model.get_nearest_cell(pos=[x, y, 0])
        if cell is None:
            raise ValueError('找不到井对应的单元格，请检查网格参数')
        cell.set_attr(ca_t, temp)
        cell.set_attr(ca_mc, well_mc)


def show(model: Seepage, jx, jy, caption=None, t_ref=300.0):
    """绘制温度场的填充等高线云图。"""
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jy, jx))
    t = tfc.get_ca(model, model.get_cell_key('temperature'), shape=(jx, jy)) - t_ref
    items = [item('contourf', x, y, t, cmap='coolwarm', cbar={'label': 'temperature (K)', 'shrink': 0.7})]
    plot(add_axes2, add_items, *items,
         xlabel="x/m", ylabel="y/m", title=f'Time = {tfc.get_time(model, as_str=True)}',
         tight_layout=True,
         caption=caption, aspect='equal')


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心热源 + 各方向导热系数.

    Args:
        options: 参数字典（至少含 ``cond_x`` / ``cond_y`` / ``cond_z`` / ``well_t``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看各向异性扩散）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        ax.plot([0], [0], marker='o', markersize=9, color='#e05555')
        ax.text(0, 0, f' {float(options["well_t"]):g} K', ha='left', va='center',
                fontsize=9, color='#e05555')
        # 方向箭头长度按导热系数示意（开方缩放）
        for (dx, dy), key, name in (((1, 0), 'cond_x', 'x'),
                                    ((0, 1), 'cond_y', 'y'),
                                    ((0, 0), 'cond_z', 'z')):
            k = float(options[key])
            length = 18.0 * (abs(k) ** 0.5) / 3 ** 0.5
            if dx or dy:
                ax.annotate('', xy=(dx * length, dy * length),
                            xytext=(0, 0),
                            arrowprops={'arrowstyle': '->', 'color': '#4575b4',
                                        'lw': 1.6})
                ax.text(dx * (length + 3), dy * (length + 3),
                        f'{name}: {k:g}', ha='left', va='bottom', fontsize=8,
                        color='#4575b4')
            else:
                ax.text(-45, -45, f'z: {k:g}（厚度方向）', ha='left',
                        va='bottom', fontsize=8, color='#4575b4')
        ax.text(0, -57, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                        f'{float(options["time_years"]):g} 年',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出各向异性比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``cond_x`` / ``cond_y`` / ``cond_z``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        kx = float(options['cond_x'])
        ky = float(options['cond_y'])
        kz = float(options['cond_z'])
    except (KeyError, TypeError, ValueError):
        return ''
    if kx <= 0 or ky <= 0 or kz <= 0:
        return ''
    return (f'导热系数 {kx:g} / {ky:g} / {kz:g} W/(m·K)；'
            f'Kx/Ky = {kx / ky:.1f}（x 方向传播最快）')


def main(jx=50, jy=50,
         t_init=400.0, denc=1.0e6,
         cond_x=3.0, cond_y=0.1, cond_z=1.0,
         well_t=500.0, well_mc=1.0e10,
         time_years=10.0, dt_max=3600 * 24 * 7.0, logger=print):
    """
    主函数：执行各向异性导热系数的热传导模拟。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        t_init: 初始温度，K。
        denc: 体积热容，J/(m³·K)。
        cond_x / cond_y / cond_z: x / y / z 方向的导热系数，W/(m·K)。
        well_t: 中心井温度，K。
        well_mc: 井点的体积热容，J/(m³·K)。
        time_years: 模拟时长，年。
        dt_max: 最大时间步长，s。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        t_init: label=初始温度; unit=K; group=温度; range=250~800
        well_t: label=井温; unit=K; group=温度; range=250~1000
        well_mc: label=井点热容; unit=J/(m³·K); group=温度; style=log; range=1e6~1e14
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e5~1e8
        cond_x: label=x 方向导热; unit=W/(m·K); group=各向异性; style=log; range=1e-3~100
        cond_y: label=y 方向导热; unit=W/(m·K); group=各向异性; style=log; range=1e-3~100
        cond_z: label=z 方向导热; unit=W/(m·K); group=各向异性; style=log; range=1e-3~100
        time_years: label=模拟时长; unit=年; group=时间推进; range=0.01~1000
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if t_init <= 0 or well_t <= 0:
        raise ValueError(f'温度必须为正，实际 {t_init}, {well_t}')
    if cond_x <= 0 or cond_y <= 0 or cond_z <= 0:
        raise ValueError(f'导热系数必须为正，实际 {cond_x}, {cond_y}, {cond_z}')
    if well_mc <= 0 or denc <= 0:
        raise ValueError('热容必须为正')
    if time_years <= 0 or dt_max <= 0:
        raise ValueError(f'时长 / 步长必须为正，实际 {time_years}, {dt_max}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, t_init=t_init, denc=denc,
                   cond_x=cond_x, cond_y=cond_y, cond_z=cond_z, dt_max=dt_max)
    backup_mc(model)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，K = ({cond_x:g}, {cond_y:g}, {cond_z:g}) W/(m·K)，'
               f'井温 {well_t:g} K，模拟 {time_years:g} 年。')

    # 在区域中心设置一个高温热源
    set_well(model, well_t, poses=[(0, 0)], well_mc=well_mc)
    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, caption='阶段1'),
              time_forward=3600 * 24 * 365 * time_years)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
