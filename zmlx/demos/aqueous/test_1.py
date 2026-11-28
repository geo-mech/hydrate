# ** desc = '重力驱动CO2对流：垂直二维剖面(宽2m、高4m)底部纯水区与顶部高CO2浓度区，密度差在重力下驱动对流，实时绘制密度/浓度场'
# ** highlight = '#1a9641'
#
# 本案例模拟重力驱动下的CO2对流现象。在垂直二维剖面中，上下两侧分别设置低密度和高密度
# 区（通过CO2浓度差异实现密度差），在重力作用下形成对流。模型采用热-流-化学（TFC）耦合
# 框架，仅启用流体流动模块（通过标签禁用热传导更新）。主要演示tfc模块的求解器功能，
# 以及利用matplotlib进行实时可视化，包括密度场、流体组分和CO2浓度分布图的绘制。

from zmlx import (
    AutoFigLayout,
    Seepage,
    add_tricontourf,
    create_aqueous,
    create_cube,
    fig,
    gui,
    linspace,
    np,
    plot_on_figure,
    point_distance,
    tfc,
)


def create(jx, jz,
           radius=0.3, bottom_z=-1.5, top_z=1.5,
           co2_bottom=0.0, co2_top=0.1, co2_bg=0.05,
           porosity=0.2, p=2e6, perm=1.0e-14, cfl=0.5,
           gravity_z=-10.0, co2_min=0.1, co2_max=1.1):
    """
    创建重力驱动对流的渗流模型

    在垂直剖面（x方向宽2m，z方向高4m）中，设置三个初始区域：
      底部圆形区域（中心 (0, bottom_z)，半径 radius）：纯水（h2o=1.0）
      顶部圆形区域（中心 (0, top_z)，半径 radius）：高CO2浓度
      背景区域：中等CO2浓度
    由于密度差和重力驱动，形成对流运动。

    Args:
        jx: x方向的网格单元数
        jz: z方向的网格单元数
        radius: 顶部/底部圆形区域的半径，m。
        bottom_z: 底部纯水区的中心 z，m。
        top_z: 顶部高 CO2 区的中心 z，m。
        co2_bottom: 底部区的 CO2 质量分数。
        co2_top: 顶部区的 CO2 质量分数。
        co2_bg: 背景区的 CO2 质量分数。
        porosity: 孔隙度。
        p: 初始压力，Pa。
        perm: 渗透率，m²。
        cfl: CFL 数。
        gravity_z: 重力加速度的 z 分量，m/s²。
        co2_min / co2_max: 水溶液物性表里的 CO2 浓度范围。

    Returns:
        model: Seepage对象，配置好的渗流模型
    """
    # 创建二维矩形网格：x范围[-1,1]，y厚度0.5m，z范围[-2,2]
    mesh = create_cube(
        x=linspace(-1, 1, jx + 1), y=[-0.5, 0.5], z=linspace(-2, 2, jz + 1)
    )
    # 定义流体：水溶液，含CO2组分
    fludefs = [create_aqueous(co2=[co2_min, co2_max])]

    def get_s(x, y, z):
        """根据空间坐标返回初始组分分布."""
        # 底部圆形区域：纯水（高密度区）
        if point_distance((x, z), (0, bottom_z)) < radius:
            return dict(h2o=1.0 - co2_bottom, co2=co2_bottom)
        # 顶部圆形区域：高CO2浓度（低密度区，驱动对流）
        elif point_distance((x, z), (0, top_z)) < radius:
            return dict(h2o=1.0 - co2_top, co2=co2_top)
        # 背景区域：中等CO2浓度
        else:
            return dict(h2o=1.0 - co2_bg, co2=co2_bg)

    # 创建TFC耦合模型
    model = tfc.create(
        mesh=mesh,
        cfl=cfl,
        fludefs=fludefs,
        s=get_s,  # 初始流体组分分布函数
        use_mass=True,  # 使用质量填充
        porosity=porosity,
        p=p,
        perm=perm,
        gravity=[0, 0, gravity_z]
    )
    # 记录每个单元的z坐标作为辅助场量（可用于分析流体运移路径）
    if np is not None:
        tfc.set_fa(model, 0, 'z0', tfc.get_z(model))
    # 禁用粘度和温度更新（本案例仅关注密度驱动对流）
    model.add_tag('disable_update_vis', 'disable_ther')
    return model


def show(model: Seepage, caption=None,
         radius=0.3, bottom_z=-1.5, top_z=1.5):
    """
    使用matplotlib可视化当前模型状态，绘制密度场、流体组分和CO2浓度分布

    Args:
        model: Seepage渗流模型对象
        caption: 窗口标题，默认为模型句柄字符串
        radius / bottom_z / top_z: 初始圆形区的位置与半径（用于画参考线）。
    """
    assert np is not None, 'numpy is not imported'

    # 绘制两个圆形指示标记：标记初始高低浓度区域的边界
    angles = linspace(0, np.pi * 2, 100)
    c1 = fig.curve(np.cos(angles) * radius, np.sin(angles) * radius + top_z, 'k--')
    c2 = fig.curve(np.cos(angles) * radius, np.sin(angles) * radius + bottom_z, 'r--')

    def f(figure):
        """绘图回调函数，在figure上绘制三个子图"""
        assert np is not None, 'numpy is not imported'
        figure.suptitle(f'Model when time = {tfc.get_time(model, as_str=True)}')
        x = tfc.get_x(model)  # 获取所有单元x坐标
        y = tfc.get_z(model)  # 获取所有单元z坐标（二维剖面）
        x0, x1, y0, y1 = float(np.min(x)), float(np.max(x)), float(np.min(y)), float(np.max(y))
        # 创建自动布局，3个子图，保持纵横比与实际区域一致
        layout = AutoFigLayout(figure, 3, (x1 - x0) / (y1 - y0), xlabel='x / m', ylabel='z / m',
                               aspect='equal')
        # 子图1：流体密度分布
        ax = layout.add_axes2(add_tricontourf, x, y, tfc.get_den(model, 0), cbar=dict(label='密度'),
                              title='密度')
        fig.add_to_axes(ax, c1, c2)  # 叠加初始区域标记
        # 子图2：流体组分辅助场量z0（反映运移路径）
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
         radius=0.3, bottom_z=-1.5, top_z=1.5,
         co2_bottom=0.0, co2_top=0.1, co2_bg=0.05,
         porosity=0.2, p_init=2e6, perm=1.0e-14, cfl=0.5,
         time_days=2000.0, gravity_z=-10.0, logger=print):
    """
    主函数：创建模型，显示初始状态，然后求解并在过程中实时更新图形。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        radius: 顶部/底部圆形区半径，m。
        bottom_z: 底部纯水区中心 z，m。
        top_z: 顶部高 CO2 区中心 z，m。
        co2_bottom: 底部区 CO2 质量分数。
        co2_top: 顶部区 CO2 质量分数。
        co2_bg: 背景 CO2 质量分数。
        porosity: 孔隙度。
        p_init: 初始压力，Pa。
        perm: 渗透率，m²。
        cfl: CFL 数。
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
        raise ValueError(f'圆形区半径必须为正，实际 {radius}')
    for name, value in (('co2_bottom', co2_bottom), ('co2_top', co2_top),
                        ('co2_bg', co2_bg)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f'{name} 必须在 [0, 1]，实际 {value}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_init <= 0 or perm <= 0:
        raise ValueError(f'压力 / 渗透率必须为正，实际 {p_init}, {perm}')
    if cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, radius=radius, bottom_z=bottom_z, top_z=top_z,
                   co2_bottom=co2_bottom, co2_top=co2_top, co2_bg=co2_bg,
                   porosity=porosity, p=p_init, perm=perm, cfl=cfl,
                   gravity_z=gravity_z)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，底部 co2 = {co2_bottom:g}，'
               f'顶部 co2 = {co2_top:g}，模拟 {time_days:g} 天。')

    show(model, caption='初始状态', radius=radius, bottom_z=bottom_z, top_z=top_z)
    tfc.solve(model, time_max=3600 * 24 * time_days,
              extra_plot=lambda: show(model, caption='最新状态', radius=radius,
                                      bottom_z=bottom_z, top_z=top_z))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
