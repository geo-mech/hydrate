# ** desc = '【底层写法】瞬态导热：方形区域中心半径30m高温区(380K)向四周280K低温区传导扩散，迭代500步，用tricontourf展示温度场随时间演化'
# ** highlight = '#fc4e2a'
# ** api = 'raw'
# ** legacy = "底层写法：与 thermal2.py 构成同一问题的两种写法"
#
# 本案例演示二维热传导问题，使用低层 Seepage API 直接操作单元格属性和面属性。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻中心有一个半径 30m 的
# 高温区(380K)，周围为低温区(280K)。高温区的热量随时间向四周传导扩散。
# 模型参数：热容 mc = 1.0e6 * 单元体积 (J/K)，热导率 g_heat = 面积 / 长度 (W/K)，
# 时间步长 dt = 1.0e6，共迭代 500 步。
# 可视化方法：使用三角网格等值线填充图 (tricontourf) 展示温度分布。
#
from zmlx import Seepage, create_cube, gui, np, point_distance, tfc, tricontourf


class CellAttrs:
    """
    定义单元格的属性索引。
    这些类属性作为枚举值，在 set_attr / get_attr 中标识对应的物理字段。
        temperature: 温度字段索引 (0)，单位 K
        mc: 热容字段索引 (1)，即质量乘以比热容，单位 J/K
    """
    temperature = 0  # 温度属性索引
    mc = 1           # 热容属性索引


class FaceAttrs:
    """
    定义面的属性索引。
        g_heat: 热传导系数索引 (0)，表示该面上单位温差下的热流量，单位 W/K
    """
    g_heat = 0  # 热传导系数属性索引


def create(jx=50, jy=50, size=100.0, t_hot=380.0, t_cold=280.0, radius=30.0,
           denc=1.0e6, heat_cond=1.0, thickness=1.0):
    """
    创建热传导模型。

    构建 jx × jy 的方形网格（范围 -size/2 ~ size/2），中心半径 radius 的圆
    区域内设置高温 t_hot，其余区域 t_cold。每个单元的热容
    mc = denc * 单元体积，每个面的热导率 g_heat = 面积 * heat_cond / 长度。

    Args:
        jx: x 方向网格点数（>= 2）。
        jy: y 方向网格点数（>= 2）。
        size: 方形区域边长，m。
        t_hot: 中心高温区温度，K。
        t_cold: 外围低温区温度，K。
        radius: 高温区半径，m。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        thickness: z 方向厚度（单层网格），m。

    Returns:
        Seepage: 构建完成的模型对象

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 把原来写死的网格数 / 区域尺寸 / 高低温 /
        半径 / 体积热容 / 热导率 / 厚度提成参数，默认值与改前逐项一致。
    """
    if jx < 2 or jy < 2:
        raise ValueError(f'网格点数必须 >= 2，实际 {jx}, {jy}')
    if size <= 0 or thickness <= 0:
        raise ValueError(f'区域边长 / 厚度必须为正，实际 {size}, {thickness}')
    if radius <= 0:
        raise ValueError(f'高温区半径必须为正，实际 {radius}')
    if t_hot <= 0 or t_cold <= 0:
        raise ValueError(f'温度必须为正，实际 {t_hot}, {t_cold}')
    if denc <= 0 or heat_cond <= 0:
        raise ValueError(f'热容 / 热导率必须为正，实际 {denc}, {heat_cond}')

    jx, jy = int(jx), int(jy)
    model = Seepage()
    mesh = create_cube(
        np.linspace(-size / 2.0, size / 2.0, jx),
        np.linspace(-size / 2.0, size / 2.0, jy),
        (-thickness / 2.0, thickness / 2.0))

    for c in mesh.cells:
        cell = model.add_cell()
        cell.pos = c.pos
        cell.set_attr(CellAttrs.temperature,
                      t_hot if point_distance(c.pos, (0, 0, 0)) < radius
                      else t_cold)  # 距离中心 radius 内为 t_hot，其余为 t_cold
        cell.set_attr(CellAttrs.mc, denc * c.vol)

    for f in mesh.faces:
        face = model.add_face(
            model.get_cell(f.link[0]),
            model.get_cell(f.link[1]))
        face.set_attr(FaceAttrs.g_heat, f.area * heat_cond / f.length)

    return model


def show(model):
    """
    显示当前温度场。

    使用三角网格等值线填充图 (tricontourf) 展示温度分布。
    横轴为 x 方向位置 (m)，纵轴为 y 方向位置 (m)，颜色表示温度值 (K)。

    Args:
        model: Seepage 模型对象
    """
    tricontourf(tfc.get_x(model), tfc.get_y(model),
                tfc.get_ca(model, CellAttrs.temperature),
                caption='temperature',
                xlabel='x (m)', ylabel='y (m)', clabel='temperature (K)')


def solve(model, dt=1.0e6, step_max=500, show_every=50, logger=print):
    """
    执行热传导迭代求解。

    共迭代 step_max 步，每步时间步长 dt；每 show_every 步显示一次当前温度场
    并输出迭代信息。

    Args:
        model: Seepage 模型对象。
        dt: 时间步长，s。
        step_max: 总迭代步数。
        show_every: 每隔多少步显示一次温度场。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: dt / step_max / show_every 不合法。

    Modified by DeepSeek, 2026-11-26: 把写死的步长 1.0e6 / 500 步 / 每 50 步
        显示提成参数；打印改为受 logger 控制。默认行为与改前一致。
    """
    if dt <= 0:
        raise ValueError(f'时间步长必须为正，实际 {dt}')
    if step_max < 1 or show_every < 1:
        raise ValueError(f'步数 / 显示间隔不合法，实际 {step_max}, {show_every}')

    step_max, show_every = int(step_max), int(show_every)
    for step in range(step_max):
        gui.break_point()                                               # 允许GUI在每一步中断（用于调试/步进）
        r = model.iterate_thermal(
            dt=dt, ca_t=CellAttrs.temperature,                          # 温度属性索引
            ca_mc=CellAttrs.mc,                                         # 热容属性索引
            fa_g=FaceAttrs.g_heat)                                      # 热传导系数属性索引
        if step % show_every == 0:                                      # 每 show_every 步显示并输出状态
            show(model)
            if logger is not None:
                logger(f'step = {step}, r = {r}')


def main(jx=50, jy=50, size=100.0, t_hot=380.0, t_cold=280.0, radius=30.0,
         denc=1.0e6, heat_cond=1.0, thickness=1.0,
         dt=1.0e6, step_max=500, show_every=50, logger=print):
    """
    主函数：方形区域中心高温区向四周的瞬态热传导。

    Args:
        jx: x 方向网格点数。
        jy: y 方向网格点数。
        size: 方形区域边长，m。
        t_hot: 中心高温区温度，K。
        t_cold: 外围低温区温度，K。
        radius: 高温区半径，m。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        thickness: z 方向厚度（单层网格），m。
        dt: 时间步长，s。
        step_max: 总迭代步数。
        show_every: 每隔多少步显示一次温度场。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    model = create(
        jx=jx, jy=jy, size=size, t_hot=t_hot, t_cold=t_cold, radius=radius,
        denc=denc, heat_cond=heat_cond, thickness=thickness)
    solve(model, dt=dt, step_max=step_max, show_every=show_every,
          logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)  # 通过命令行参数 --no-gui 可禁用图形界面
