# ** desc = '四点冷源导热：thermal3扩展为四个低温点(300K)钉扎温度，对比单冷源与多冷源温度场演化差异，模拟20年'
# ** highlight = '#fc4e2a'
# ** style = "可统一写法：用 tfc.get_t 替代 get_ca(model.get_cell_key('temperature'))"
#
# 本案例演示多个点状冷源的热传导问题（thermal3.py 的扩展）。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻全部为 400K，
# 在四个位置（±cold_r 的 x/y 轴上）设置低温点 (300K) 作为热汇。
# 每个低温点具有极大的热容 (1e10)，使其温度在模拟期间几乎保持不变。
# 模拟总时长 20 年。
# 可视化方法：三维曲面图 (surf) + 等值线填充图 (contourf) 叠加显示。
# 目的：对比单冷源与多冷源的温度场演化差异。

from zmlx import Seepage, add_axes3, add_items, create_cube, gui, item, np, plot, tfc


def create(jx, jy,
           t_init=400.0, t_cold=300.0, cold_mc=1.0e10, cold_r=20.0,
           denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, time_years=20.0):
    """
    创建带四个点状冷源的热传导模型。

    Args:
        jx: x 方向单元数
        jy: y 方向单元数
        t_init: 区域初始温度，K。
        t_cold: 冷源温度，K。
        cold_mc: 每个冷源的体积热容，J/(m³·K)（取大值钉扎温度）。
        cold_r: 冷源到中心的距离，m。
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
    for x, y in [(-cold_r, 0), (cold_r, 0), (0, -cold_r), (0, cold_r)]:
        cell = model.get_nearest_cell(pos=[x, y, 0])
        if cell is None:
            raise ValueError('找不到冷源对应的单元格，请检查网格参数')
        cell.set_attr(ca_t, t_cold)    # 冷源温度
        cell.set_attr(ca_mc, cold_mc)  # 极大热容，起到热汇作用
    return model


def show(model: Seepage, jx, jy, t_ref=300.0):
    """
    显示当前温度场（三维曲面 + 等值线叠加）。

    Args:
        model: Seepage 模型对象
        jx: x 方向单元数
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


def main(jx=50, jy=50,
         t_init=400.0, t_cold=300.0, cold_mc=1.0e10, cold_r=20.0,
         denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, time_years=20.0,
         logger=print):
    """
    主函数：创建四个冷源的模型并启动求解。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        t_init: 区域初始温度，K。
        t_cold: 冷源温度，K。
        cold_mc: 每个冷源的体积热容，J/(m³·K)。
        cold_r: 冷源到中心的距离，m。
        denc: 背景体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        time_years: 模拟总时长，年。
        logger: 打印函数，传 None 则不打印。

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
    if cold_r <= 0 or cold_r >= 50:
        raise ValueError(f'冷源距中心必须在 (0, 50)，实际 {cold_r}')
    if dt_max <= 0 or time_years <= 0:
        raise ValueError(f'步长 / 时长必须为正，实际 {dt_max}, {time_years}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, t_init=t_init, t_cold=t_cold, cold_mc=cold_mc,
                   cold_r=cold_r, denc=denc, heat_cond=heat_cond,
                   dt_max=dt_max, time_years=time_years)

    if logger is not None:
        logger(f'{jx} × {jy} 网格，初始 {t_init:g} K，四个冷源 {t_cold:g} K，'
               f'距中心 {cold_r:g} m，模拟 {time_years:g} 年。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, t_ref=t_cold))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
