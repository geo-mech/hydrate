# ** desc = '各向异性导热系数热传导：Tensor3定义xx=3、yy=0.1、zz=1 W/m·K，中心500K热源井模拟10年温度扩散，展示各向异性传播差异'
# ** highlight = '#fc4e2a'
# ** style = "可统一写法：用 tfc.get_t 替代 get_ca(model.get_cell_key('temperature'))"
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

from zmlx import (
    Seepage,
    Tensor3,
    add_axes2,
    add_items,
    as_numpy,
    create_cube,
    gui,
    item,
    np,
    plot,
    tfc,
)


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
        logger: 打印函数，传 None 则不打印。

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
