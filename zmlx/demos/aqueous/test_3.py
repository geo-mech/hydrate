# ** desc = '对流+扩散综合效应（垂直剖面版）：左上/右下浓度异常区，扩散系数增大至1e-7 m²/s，重力沿z轴，更贴近实际地质重力对流情景'
# ** highlight = '#1a9641'
#
# 本案例与test_2.py类似，但采用了不同的几何布局和扩散参数。在垂直二维剖面
# （x方向宽2m，z方向高4m）中设置左上和右下两个初始浓度异常区。相比于test_2.py，
# 扩散系数默认增大为1.0e-7 m^2/s（增大两个数量级），从而使扩散效应更加显著。
# 同时，本案例中重力方向沿z轴（垂直向下），更贴近实际地质模型中重力驱动
# 对流的物理情景。模型同样禁用粘度和温度更新，聚焦于对流-扩散耦合过程。

from zmlx import (
    AutoFigLayout,
    Seepage,
    add_tricontourf,
    create_aqueous,
    create_cube,
    diffusion,
    fig,
    gui,
    linspace,
    np,
    plot_on_figure,
    point_distance,
    tfc,
)


def create(jx, jz,
           radius=0.3,
           x_low=-0.5, z_low=-1.5, x_high=0.5, z_high=1.5,
           co2_low=0.0, co2_high=0.1, co2_bg=0.05,
           porosity=0.2, p=2e6, perm=1.0e-14,
           diff=1.0e-7, cfl=0.5, diff_cfl=0.2,
           gravity_z=-10.0):
    """
    创建渗流模型，包含对流和扩散两种传质机制

    在垂直二维剖面中设置两个圆形异常区（左上低 CO2 / 右下高 CO2）。
    由于密度差和重力作用驱动对流，同时 CO2 扩散促使浓度均匀化。

    Args:
        jx: x方向网格数
        jz: z方向网格数
        radius: 两个圆形异常区的半径，m。
        x_low / z_low: 左侧（低 CO2）异常区中心，m。
        x_high / z_high: 右侧（高 CO2）异常区中心，m。
        co2_low: 低浓度区的 CO2 质量分数。
        co2_high: 高浓度区的 CO2 质量分数。
        co2_bg: 背景 CO2 质量分数。
        porosity: 孔隙度。
        p: 初始压力，Pa。
        perm: 渗透率，m²。
        diff: CO2 扩散系数，m²/s。
        cfl: 流动 CFL 数。
        diff_cfl: 扩散 CFL 数。
        gravity_z: 重力加速度的 z 分量，m/s²。

    Returns:
        model: Seepage对象，包含对流和扩散设置
    """
    # 创建二维垂直剖面网格
    mesh = create_cube(
        x=linspace(-1, 1, jx + 1), y=[-0.5, 0.5], z=linspace(-2, 2, jz + 1)
    )
    # 定义水溶液，含CO2组分
    fludefs = [create_aqueous(co2=[0.1, 1.1])]

    def get_s(x, y, z):
        """设置初始 CO2 浓度分布."""
        # 左侧低 CO2（高密度）
        if point_distance((x, z), (x_low, z_low)) < radius:
            return dict(h2o=1.0 - co2_low, co2=co2_low)
        # 右侧高 CO2（低密度，驱动对流上升）
        elif point_distance((x, z), (x_high, z_high)) < radius:
            return dict(h2o=1.0 - co2_high, co2=co2_high)
        # 背景区域
        else:
            return dict(h2o=1.0 - co2_bg, co2=co2_bg)

    # 创建TFC模型
    model = tfc.create(
        mesh=mesh,
        cfl=cfl,
        fludefs=fludefs,
        s=get_s,
        use_mass=True,
        porosity=porosity,
        p=p,
        perm=perm,
        gravity=[0, 0, gravity_z]
    )
    # 添加CO2扩散设置
    diffusion.add_setting(model, 'co2', 'liq', d=diff, cfl=diff_cfl)

    # 记录每个单元的z坐标作为辅助场量（用于分析运移路径）
    if np is not None:
        tfc.set_fa(model, 0, 'z0', tfc.get_z(model))
    # 禁用粘度和温度更新（仅关注对流-扩散过程）
    model.add_tag('disable_update_vis', 'disable_ther')
    return model


def show(model: Seepage, caption=None,
         radius=0.3,
         x_low=-0.5, z_low=-1.5, x_high=0.5, z_high=1.5):
    """
    可视化模型状态：密度场、流体组分和CO2浓度分布

    Args:
        model: Seepage对象
        caption: 窗口标题
        radius: 圆形异常区半径，m（用于画参考线）。
        x_low / z_low: 低浓度区中心。
        x_high / z_high: 高浓度区中心。
    """
    assert np is not None, 'numpy is not imported'

    # 绘制圆形标记，指示初始异常区位置
    angles = linspace(0, np.pi * 2, 100)
    c1 = fig.curve(np.cos(angles) * radius + x_high,
                   np.sin(angles) * radius + z_high, 'k--')
    c2 = fig.curve(np.cos(angles) * radius + x_low,
                   np.sin(angles) * radius + z_low, 'r--')

    def f(figure):
        """绘图回调函数"""
        assert np is not None, 'numpy is not imported'
        figure.suptitle(f'Model when time = {tfc.get_time(model, as_str=True)}')
        x = tfc.get_x(model)
        y = tfc.get_z(model)
        x0, x1, y0, y1 = float(np.min(x)), float(np.max(x)), float(np.min(y)), float(np.max(y))
        # 创建自动布局，3个子图，保持纵横比
        layout = AutoFigLayout(figure, 3, (x1 - x0) / (y1 - y0), xlabel='x / m', ylabel='z / m',
                               aspect='equal')
        # 子图1：密度分布
        ax = layout.add_axes2(add_tricontourf, x, y, tfc.get_den(model, 0), cbar=dict(label='密度'),
                              title='密度')
        fig.add_to_axes(ax, c1, c2)
        # 子图2：流体组分辅助场量z0
        ax = layout.add_axes2(add_tricontourf, x, y, tfc.get_fa(model, 0, 'z0'), cbar=dict(label='流体z0'),
                              title='流体Z0')
        fig.add_to_axes(ax, c1, c2)
        # 子图3：CO2浓度分布
        ax = layout.add_axes2(add_tricontourf, x, y, tfc.get_c(model, 'co2', 'liq'),
                              cbar=dict(label='co2浓度'),
                              title='co2浓度')
        fig.add_to_axes(ax, c1, c2)

    if caption is None:
        caption = f"Seepage({model.handle_str})"
    plot_on_figure(f, caption=caption, clear=True, tight_layout=True)


def main(jx=50, jz=100,
         radius=0.3,
         x_low=-0.5, z_low=-1.5, x_high=0.5, z_high=1.5,
         co2_low=0.0, co2_high=0.1, co2_bg=0.05,
         porosity=0.2, p_init=2e6, perm=1.0e-14,
         diff=1.0e-7, cfl=0.5, diff_cfl=0.2,
         time_days=2000.0, gravity_z=-10.0, logger=print):
    """
    主函数：创建模型，显示初始状态，然后求解并实时更新图形

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        radius: 异常区半径，m。
        x_low / z_low: 低 CO2 异常区中心，m。
        x_high / z_high: 高 CO2 异常区中心，m。
        co2_low: 低浓度区 CO2 质量分数。
        co2_high: 高浓度区 CO2 质量分数。
        co2_bg: 背景 CO2 质量分数。
        porosity: 孔隙度。
        p_init: 初始压力，Pa。
        perm: 渗透率，m²。
        diff: CO2 扩散系数，m²/s。
        cfl: 流动 CFL 数。
        diff_cfl: 扩散 CFL 数。
        time_days: 模拟时长，天。
        gravity_z: 重力加速度的 z 分量，m/s²。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jz < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jz={jz}')
    if radius <= 0:
        raise ValueError(f'异常区半径必须为正，实际 {radius}')
    for name, value in (('co2_low', co2_low), ('co2_high', co2_high),
                        ('co2_bg', co2_bg)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f'{name} 必须在 [0, 1]，实际 {value}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_init <= 0 or perm <= 0 or diff <= 0:
        raise ValueError('压力 / 渗透率 / 扩散系数必须为正')
    if cfl <= 0 or diff_cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}, {diff_cfl}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, radius=radius,
                   x_low=x_low, z_low=z_low, x_high=x_high, z_high=z_high,
                   co2_low=co2_low, co2_high=co2_high, co2_bg=co2_bg,
                   porosity=porosity, p=p_init, perm=perm,
                   diff=diff, cfl=cfl, diff_cfl=diff_cfl,
                   gravity_z=gravity_z)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，扩散系数 {diff:g} m²/s，'
               f'模拟 {time_days:g} 天。')

    show(model, caption='初始状态', radius=radius,
         x_low=x_low, z_low=z_low, x_high=x_high, z_high=z_high)
    tfc.solve(model, time_max=3600 * 24 * time_days,
              extra_plot=lambda: show(model, caption='最新状态', radius=radius,
                                      x_low=x_low, z_low=z_low,
                                      x_high=x_high, z_high=z_high))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
