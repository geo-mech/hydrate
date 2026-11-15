# ** desc = '单相水自然对流：z=-1.5低密度体与z=+1.5高密度体在重力驱动下上下对流运移，模拟对流驱动的流体运动轨迹'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '单相水自然对流'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：单相水在重力下的自然对流，观察两个密度异常体的运移'
#
# 【物理问题描述】
# 本模型模拟单相流体（水）在重力作用下的自然对流过程。在初始状态下，模型区域中存在
# 两个密度异常体：一个低密度区（位于z=-1.5处）和一个高密度区（位于z=1.5处）。
# 在重力（g = -10 m/s^2，沿z方向）的作用下，低密度流体向上运移，高密度流体向下运移，
# 从而形成自然对流。
#
# 【建模技术要点】
# 1. 使用create_cube创建三维矩形网格（x方向-1~1m，z方向-2~2m，y方向厚度0.5m）
# 2. 通过tfc.create直接创建热-流-化耦合模型，设定孔隙度、渗透率、初始压力等
# 3. 在特定位置人工调整流体质量和密度，形成密度异常体
# 4. 通过标签'disable_update_den'、'disable_update_vis'、'disable_ther'禁用
#    密度更新、粘度更新和热力学计算，简化问题为纯流动问题
# 5. 设置流体Z0（z坐标）作为场变量，用于追踪流体的运动轨迹
#
# 【关键参数】
# 孔隙度: 0.2
# 渗透率: 1e-14 m^2 (约10 Darcy)
# 初始压力: 2e6 Pa (约20 atm)
# 饱和度: 1.0 (单相)
# 重力加速度: [0, 0, -10] m/s^2

from zmlx import *


def create(jx=50, jz=100, porosity=0.2, perm=1.0e-14, p=2.0e6, s=1.0,
           gravity=-10.0, cfl=0.5, low_z=-1.5, high_z=1.5, radius=0.3,
           low_factor=0.5, high_factor=1.5):
    """创建自然对流模型。

    该函数构建一个矩形区域模型，并在其中设置两个密度异常体（低密度和高密度），
    用于模拟重力驱动下的自然对流过程。

    Args:
        jx: x方向（水平方向）的网格单元数量。
        jz: z方向（垂直方向）的网格单元数量。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p: 初始压力，Pa。
        s: 初始饱和度。
        gravity: z方向重力加速度，m/s²（负值向下）。
        cfl: 体积变化相对容差。
        low_z: 低密度体中心的 z 坐标，m。
        high_z: 高密度体中心的 z 坐标，m。
        radius: 异常体半径，m。
        low_factor: 低密度体的密度/质量倍数。
        high_factor: 高密度体的密度/质量倍数。

    Returns:
        model: 所创建的Seepage模型对象。
    """
    # 创建矩形网格：x方向范围[-1, 1]，y方向厚度[-0.5, 0.5]，z方向范围[-2, 2]
    mesh = create_cube(
        x=linspace(-1, 1, jx + 1), y=[-0.5, 0.5], z=linspace(-2, 2, jz + 1)
    )
    # 使用tfc引擎创建渗流模型，设置孔隙介质和流体属性
    model = tfc.create(
        mesh=mesh, cfl=cfl,  # cfl: 体积变化相对容差
        fludefs=[FluDef(name='h2o')],  # 定义流体为水
        porosity=porosity,  # 孔隙度
        p=p, s=s,  # 初始压力、饱和度
        perm=perm,  # 渗透率
        gravity=[0, 0, gravity]  # z方向重力加速度（负号表示向下）
    )
    for cell in model.cells:  # 在 low_z / high_z 附近设置密度异常
        x, _, z = cell.pos
        flu = cell.get_fluid(0)
        # 低密度区：密度和质量同时按 low_factor 缩放
        if point_distance((x, z), (0, low_z)) < radius:
            flu.mass *= low_factor
            flu.den *= low_factor
        # 高密度区：密度和质量同时按 high_factor 缩放
        if point_distance((x, z), (0, high_z)) < radius:
            flu.mass *= high_factor
            flu.den *= high_factor
    # 设置流体的z坐标作为追踪场变量，用于观察流体运移轨迹
    tfc.set_fa(model, 0, 'z0', tfc.get_z(model))
    # 禁用密度更新、粘度更新和热力学计算，聚焦于纯流动问题
    model.add_tag('disable_update_den', 'disable_update_vis', 'disable_ther')
    return model


def fig_data(model, jx, jz, low_z=-1.5, high_z=1.5, radius=0.3):
    """生成模型当前状态的绘图数据。

    绘制两个子图：（1）密度分布；（2）流体Z0场（追踪流体来源）。
    同时在图上标记初始低密度区（红色虚线圆）和高密度区（黑色虚线圆）的位置。

    Args:
        model: Seepage模型对象。
        jx: x方向的网格单元数量。
        jz: z方向的网格单元数量。
        low_z: 低密度体中心的 z 坐标，m。
        high_z: 高密度体中心的 z 坐标，m。
        radius: 异常体半径，m。

    Returns:
        一个fig布局对象，包含两个子图和总标题。
    """
    # 生成圆形标记，用于显示低密度区和高密度区的初始位置
    angles = linspace(0, np.pi * 2, 100)
    c1 = fig.curve(np.cos(angles) * radius, np.sin(angles) * radius + high_z,
                   'k--')  # 高密度区标记（黑色虚线）
    c2 = fig.curve(np.cos(angles) * radius, np.sin(angles) * radius + low_z,
                   'r--')  # 低密度区标记（红色虚线）
    shape = [jx, jz]
    xy = [tfc.get_x(model, shape=shape), tfc.get_z(model, shape=shape)]
    # 密度分布云图
    f1 = fig.contourf(*xy, tfc.get_den(model, 0, shape=shape), cbar=dict(label='密度'))
    # 流体Z0场（追踪流体初始z位置的变化）
    f2 = fig.contourf(*xy, tfc.get_fa(model, 0, 'z0', shape=shape), cbar=dict(label='流体z0'))
    opts = dict(xlabel='x / m', ylabel='z / m', aspect='equal')
    return fig.auto_layout(
        fig.axes2(
            f1, c1, c2, title='密度', **opts
        ),
        fig.axes2(
            f2, c1, c2, title='流体Z0', **opts
        ),
        fig.suptitle(f'Model when time = {tfc.get_time(model, as_str=True)}'),
        aspect_ratio=0.5,
    )


def draw_sketch(options):
    """画出模型区域与两个密度异常体的位置（只画示意，不做计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``low_z`` / ``high_z`` /
            ``radius`` / ``low_factor`` / ``high_factor``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意：重力驱动下的两个密度异常体')
        # 模型区域：x ∈ [-1, 1]，z ∈ [-2, 2]
        ax.add_patch(Rectangle((-1, -2), 2, 4, fill=False,
                               edgecolor='gray', lw=1.5))
        low_z = float(options['low_z'])
        high_z = float(options['high_z'])
        radius = float(options['radius'])
        for z, factor, color, name in (
                (low_z, options['low_factor'], '#e05555', '低密度'),
                (high_z, options['high_factor'], '#4575b4', '高密度')):
            ax.add_patch(Circle((0, z), radius, facecolor=color, alpha=0.35,
                                edgecolor=color))
            ax.text(0, z, f'{name}\n× {factor:g}', ha='center', va='center',
                    fontsize=9)
        ax.text(-1.35, 2.28,
                f"jx = {options['jx']}，jz = {options['jz']}",
                ha='left', va='bottom', fontsize=9)
        ax.text(-1.35, 2.02,
                f"g = {options['gravity']:g} " + r'$\mathrm{m/s^2}$',
                ha='left', va='bottom', fontsize=9, color='gray')
        ax.set_xlim(-1.4, 1.4)
        ax.set_ylim(-2.4, 2.5)
        ax.set_aspect('equal')
        ax.axis('off')

    return on_figure


def main(jx=50, jz=100, time_days=500, porosity=0.2, perm=1.0e-14, p=2.0e6,
         s=1.0, gravity=-10.0, cfl=0.5, low_z=-1.5, high_z=1.5, radius=0.3,
         low_factor=0.5, high_factor=1.5):
    """主函数：创建模型、显示初始状态、求解并实时更新显示。

    默认 50x100 的网格分辨率、总模拟时间 500 天。每步迭代后更新绘图，观察密度异常体
    在重力作用下的运移过程。

    Args:
        jx: x方向网格数。
        jz: z方向网格数。
        time_days: 模拟时间，天。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p: 初始压力，Pa。
        s: 初始饱和度。
        gravity: z方向重力加速度，m/s²（负值向下）。
        cfl: 体积变化相对容差。
        low_z: 低密度体中心的 z 坐标，m。
        high_z: 高密度体中心的 z 坐标，m。
        radius: 异常体半径，m。
        low_factor: 低密度体的密度/质量倍数。
        high_factor: 高密度体的密度/质量倍数。

    Options:
        jx: label=x 网格数; group=网格; range=10~400
        jz: label=z 网格数; group=网格; range=10~800
        time_days: label=模拟时间; unit=天; group=时间; range=1~100000
        porosity: label=孔隙度; group=物性与求解; range=0.01~0.6
        perm: label=渗透率; unit=m²; group=物性与求解; style=log; range=1e-18~1e-12
        p: label=初始压力; unit=Pa; group=物性与求解; range=1e5~1e7
        s: label=初始饱和度; group=物性与求解; range=0~1
        gravity: label=重力加速度; unit=m/s²; group=物性与求解; range=-100~0
        cfl: label=CFL 数; group=物性与求解; range=0.1~2
        low_z: label=低密度体 z; unit=m; group=密度异常; range=-2~2
        high_z: label=高密度体 z; unit=m; group=密度异常; range=-2~2
        radius: label=异常体半径; unit=m; group=密度异常; range=0.05~1
        low_factor: label=低密度倍数; group=密度异常; range=0.1~1
        high_factor: label=高密度倍数; group=密度异常; range=1~3
    """
    model = create(jx, jz, porosity=porosity, perm=perm, p=p, s=s,
                   gravity=gravity, cfl=cfl, low_z=low_z, high_z=high_z,
                   radius=radius, low_factor=low_factor,
                   high_factor=high_factor)
    # 显示初始状态
    fig.show(fig_data(model, jx, jz, low_z=low_z, high_z=high_z,
                      radius=radius), caption='初始状态', clear=True)
    # 求解并实时显示最新状态（默认模拟时间 500 天）
    tfc.solve(model, time_max=3600 * 24 * time_days,
              extra_plot=lambda: fig.show(
                  fig_data(model, jx, jz, low_z=low_z, high_z=high_z,
                           radius=radius),
                  caption='最新状态', clear=True)
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
