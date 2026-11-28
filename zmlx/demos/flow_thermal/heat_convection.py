# ** desc = '热-流耦合自然对流：矩形区域左上低温区(280K)、右下高温区(320K)引起密度差异，重力驱动对流，关闭热传导仅考虑对流传热'
# ** highlight = '#e31a1c'
#
# 本案例模拟了密度差异驱动下的自然对流（Natural Convection）过程：
# 在一个矩形区域内（x方向[-0.6,0.6]，z方向[-1,1]），水作为单相流体充满孔隙介质。
# 在左上角附近有一个低温区，右下角附近有一个高温区，其余区域为环境温度。
# 温度差异导致水的密度发生变化（高温区密度低、低温区密度高），
# 在重力场（z方向）的作用下，高密度流体下沉、低密度流体上浮，形成自然对流。
# 同时，模型关闭了热传导（添加标记'disable_ther'），仅考虑对流传热机制，
# 更加清晰地展示了流体流动对温度场的影响。添加了z0辅助变量用于追踪流体运动。

from zmlx import (
    add_axes2,
    add_items,
    create_cube,
    gui,
    h2o,
    item,
    linspace,
    np,
    plot,
    point_distance,
    tfc,
)


def create(jx, jz,
           t_low=280.0, t_high=320.0, t_ambient=300.0,
           low_x=-0.1, low_z=0.5, high_x=0.1, high_z=-0.5,
           r_low=0.2, r_high=0.2,
           porosity=0.2, p=5e6, perm=1.0e-12,
           denc=1.0e6, denc_bound=1.0e20, cfl=0.5,
           t_min=272.0, t_max=340.0, p_min=1e6, p_max=40e6,
           gravity_z=-10.0):
    """
    创建自然对流模型。

    Args:
        jx: x方向的网格数量
        jz: z方向的网格数量
        t_low: 低温区温度，K。
        t_high: 高温区温度，K。
        t_ambient: 环境温度，K。
        low_x / low_z: 低温区中心坐标，m。
        high_x / high_z: 高温区中心坐标，m。
        r_low / r_high: 低温 / 高温区半径，m。
        porosity: 孔隙度。
        p: 初始压力，Pa。
        perm: 渗透率，m²。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 冷热区的体积热容（取极大值当作恒温边界）。
        cfl: 孔隙体积的相对变化容差。
        t_min / t_max: 水的物性表温度范围，K。
        p_min / p_max: 水的物性表压力范围，Pa。
        gravity_z: 重力加速度的 z 分量，m/s²。

    Returns:
        Seepage对象，配置好的渗流-热耦合模型
    """
    # 创建矩形网格：x方向[-0.6,0.6]，z方向[-1,1]，y方向厚度很薄（二维近似）
    mesh = create_cube(
        x=linspace(-0.6, 0.6, jx + 1), y=[-0.5, 0.5], z=linspace(-1, 1, jz + 1)
    )

    def is_region1(x, y, z):
        """判断是否在左上角低温区域。"""
        return point_distance([x, z], [low_x, low_z]) < r_low

    def is_region2(x, y, z):
        """判断是否在右下角高温区域。"""
        return point_distance([x, z], [high_x, high_z]) < r_high

    def get_denc(x, y, z):
        """冷热区用极大的体积热容模拟恒温边界，其他区域用正常值。"""
        return denc_bound if is_region1(x, y, z) or is_region2(x, y, z) else denc

    def get_temp(x, y, z):
        """初始温度分布：冷区 t_low，热区 t_high，其余 t_ambient。"""
        if is_region1(x, y, z):
            return t_low
        if is_region2(x, y, z):
            return t_high
        else:
            return t_ambient

    def dist(x, y, z):
        """获取换热距离（此处统一返回 1.0 m）"""
        return 1.0

    # 使用tfc（热-流-化学耦合）框架创建模型
    model = tfc.create(
        mesh=mesh, cfl=cfl,
        fludefs=[h2o.create(t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max,
                            name='h2o')],
        porosity=porosity,
        p=p, s=1.0,
        perm=perm,
        temperature=get_temp, denc=get_denc,
        gravity=[0, 0, gravity_z],
        dist=dist,
    )

    model.add_tag('disable_ther')  # 禁用热传导机制，仅保留对流传热
    tfc.set_fa(model, 0, 'z0', tfc.get_z(model))  # 辅助变量 z0（单元格 z 坐标）
    return model


def show(model, jx, jz, caption=None,
         low_x=-0.1, low_z=0.5, high_x=0.1, high_z=-0.5,
         r_low=0.2, r_high=0.2):
    """
    显示模型的当前状态：温度分布、密度分布和辅助变量z0分布。

    Args:
        model: Seepage对象，要显示的模型
        jx: x方向网格数量
        jz: z方向网格数量
        caption: 图形的标题
        low_x / low_z / r_low: 低温区位置与半径。
        high_x / high_z / r_high: 高温区位置与半径。
    """
    def on_figure(figure):
        from zmlx.plt import calculate_subplot_layout
        nrows, ncols = calculate_subplot_layout(3, 0.6, fig=figure)
        opts = dict(nrows=nrows, ncols=ncols, xlabel='x', ylabel='z', aspect='equal')
        x = tfc.get_x(model, shape=[jx, jz])
        z = tfc.get_z(model, shape=[jx, jz])
        args = ['contourf', x, z, ]

        # 绘制两个圆形区域的边界参考线
        angles = linspace(0, np.pi * 2, 100)
        c1 = item('xy', r_high * np.cos(angles) + high_x,
                  r_high * np.sin(angles) + high_z, 'r--')  # 高温区
        c2 = item('xy', r_low * np.cos(angles) + low_x,
                  r_low * np.sin(angles) + low_z, 'k--')    # 低温区

        temp = item(*args, tfc.get_fa(model, 0, 'temperature', shape=[jx, jz]),
                    cbar=dict(label='温度', shrink=0.6))
        den = item(*args, tfc.get_den(model, 0, shape=[jx, jz]),
                   cbar=dict(label='密度', shrink=0.6))
        z0 = item(*args, tfc.get_fa(model, 0, 'z0', shape=[jx, jz]),
                  cbar=dict(label='z0', shrink=0.6))

        add_axes2(figure, add_items, temp, c1, c2, title='流体温度', index=1, **opts)
        add_axes2(figure, add_items, den, c1, c2, title='密度', index=2, **opts)
        add_axes2(figure, add_items, z0, c1, c2, title='流体z0', index=3, **opts)

    plot(on_figure, caption=caption, clear=True, tight_layout=True,
         suptitle=f'time = {tfc.get_time(model, as_str=True)}'
         )


def main(jx=60, jz=100,
         t_low=280.0, t_high=320.0, t_ambient=300.0,
         low_x=-0.1, low_z=0.5, high_x=0.1, high_z=-0.5,
         r_low=0.2, r_high=0.2,
         porosity=0.2, p_init=5e6, perm=1.0e-12,
         denc=1.0e6, denc_bound=1.0e20, cfl=0.5,
         time_days=500.0, gravity_z=-10.0, logger=print):
    """
    主函数：创建自然对流模型并执行求解。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        t_low: 低温区温度，K。
        t_high: 高温区温度，K。
        t_ambient: 环境温度，K。
        low_x / low_z: 低温区中心坐标，m。
        high_x / high_z: 高温区中心坐标，m。
        r_low / r_high: 低温 / 高温区半径，m。
        porosity: 孔隙度。
        p_init: 初始压力，Pa。
        perm: 渗透率，m²。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 冷热区的体积热容（恒温边界）。
        cfl: 孔隙体积的相对变化容差。
        time_days: 模拟时长，天。
        gravity_z: 重力加速度的 z 分量，m/s²。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jz < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jz={jz}')
    if t_low <= 0 or t_high <= 0 or t_ambient <= 0:
        raise ValueError(f'温度必须为正，实际 {t_low}, {t_high}, {t_ambient}')
    if r_low <= 0 or r_high <= 0:
        raise ValueError(f'冷热区半径必须为正，实际 {r_low}, {r_high}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_init <= 0 or perm <= 0:
        raise ValueError(f'压力 / 渗透率必须为正，实际 {p_init}, {perm}')
    if denc <= 0 or denc_bound <= 0:
        raise ValueError(f'体积热容必须为正，实际 {denc}, {denc_bound}')
    if cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, t_low=t_low, t_high=t_high, t_ambient=t_ambient,
                   low_x=low_x, low_z=low_z, high_x=high_x, high_z=high_z,
                   r_low=r_low, r_high=r_high,
                   porosity=porosity, p=p_init, perm=perm,
                   denc=denc, denc_bound=denc_bound, cfl=cfl,
                   gravity_z=gravity_z)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，冷区 {t_low:g} K / 热区 {t_high:g} K，'
               f'模拟 {time_days:g} 天。')

    show(model, jx, jz, caption='初始状态',
         low_x=low_x, low_z=low_z, high_x=high_x, high_z=high_z,
         r_low=r_low, r_high=r_high)
    tfc.solve(model, time_max=3600 * 24 * time_days,
              extra_plot=lambda: show(model, jx, jz, caption='实时状态',
                                      low_x=low_x, low_z=low_z,
                                      high_x=high_x, high_z=high_z,
                                      r_low=r_low, r_high=r_high))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
