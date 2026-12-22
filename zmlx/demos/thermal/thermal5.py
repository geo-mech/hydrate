# ** desc = '三阶段温度场模拟：四点500K高温井加热5年→移除热源自然扩散2年→300K低温井冷却5年，演示热容备份/恢复实现热源开关'
# ** highlight = '#fc4e2a'
# ** style = "可统一写法：用 tfc.get_t 替代 get_ca(model.get_cell_key('temperature'))"
#
# 本案例演示多阶段热传导模拟，包含加热、扩散和冷却三个连续阶段。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻全部为 400K。
# 阶段1（加热）：在四个位置设置高温井，通过极大热容固定井点温度，热量向周围扩散。
# 阶段2（扩散）：移除井点（恢复原始热容），让热量自然扩散。
# 阶段3（冷却）：在相同四个位置设置低温井，模拟冷却过程。
# 关键技巧：backup_mc() 保存热容数组 -> set_well() 修改热容固定温度 ->
# restore_mc() 恢复原始热容，实现"钉扎/释放"温度功能。

from zmlx import Seepage, add_axes3, add_items, as_numpy, create_cube, gui, item, np, plot, tfc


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
        logger: 打印函数，传 None 则不打印。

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
