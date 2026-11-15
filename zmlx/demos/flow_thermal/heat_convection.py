# ** desc = '热-流耦合自然对流：矩形区域左上低温区(280K)、右下高温区(320K)引起密度差异，重力驱动对流，关闭热传导仅考虑对流传热'
# ** highlight = '#e31a1c'
# ** has_option = True
# ** caption = '热-流自然对流'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：冷区下沉、热区上升，看密度差驱动的自然对流'
#
# 本案例模拟了密度差异驱动下的自然对流（Natural Convection）过程：
# 在一个矩形区域内（x方向[-0.6,0.6]，z方向[-1,1]），水作为单相流体充满孔隙介质。
# 在左上角附近有一个低温区，右下角附近有一个高温区，其余区域为环境温度。
# 温度差异导致水的密度发生变化（高温区密度低、低温区密度高），
# 在重力场（z方向）的作用下，高密度流体下沉、低密度流体上浮，形成自然对流。
# 同时，模型关闭了热传导（添加标记'disable_ther'），仅考虑对流传热机制，
# 更加清晰地展示了流体流动对温度场的影响。添加了z0辅助变量用于追踪流体运动。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jz（网格）、
# t_low / t_high / t_ambient（温度）、r_low / r_high（冷热区半径）、
# perm（渗透率）、time_days（模拟时长）。

from zmlx import *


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


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 冷热两个圆形区域 + 对流方向.

    Args:
        options: 参数字典（至少含 ``t_low`` / ``t_high`` / ``low_x`` /
            ``low_z`` / ``high_x`` / ``high_z`` / ``r_low`` / ``r_high``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看对流）')
        ax.axis('off')
        ax.add_patch(Rectangle((-0.6, -1), 1.2, 2, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Circle((float(options['low_x']), float(options['low_z'])),
                            float(options['r_low']), facecolor='#4575b4',
                            edgecolor='none', alpha=0.7))
        ax.text(float(options['low_x']), float(options['low_z']),
                f'{float(options["t_low"]):g} K\n冷', ha='center', va='center',
                fontsize=8, color='white')
        ax.add_patch(Circle((float(options['high_x']), float(options['high_z'])),
                            float(options['r_high']), facecolor='#e05555',
                            edgecolor='none', alpha=0.8))
        ax.text(float(options['high_x']), float(options['high_z']),
                f'{float(options["t_high"]):g} K\n热', ha='center', va='center',
                fontsize=8, color='white')
        ax.annotate('', xy=(-0.45, -0.7), xytext=(-0.45, 0.7),
                    arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 1.6})
        ax.text(-0.52, 0, '冷的下沉', rotation=90, ha='right', va='center',
                fontsize=8, color='#4575b4')
        ax.annotate('', xy=(0.45, 0.7), xytext=(0.45, -0.7),
                    arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 1.6})
        ax.text(0.52, 0, '热的上升', rotation=90, ha='left', va='center',
                fontsize=8, color='#e05555')
        ax.text(0, -1.12, f'{int(options["jx"])} × {int(options["jz"])} 网格；'
                          f'环境 {float(options["t_ambient"]):g} K',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.75, 0.75)
        ax.set_ylim(-1.25, 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出冷热温差与当前模拟总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``t_low`` / ``t_high`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        t_low = float(options['t_low'])
        t_high = float(options['t_high'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冷热温差 {abs(t_high - t_low):g} K；模拟 {time_days:g} 天')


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
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jz: label=z 方向网格数; group=网格; range=5~300
        t_low: label=低温区温度; unit=K; group=温度; range=250~600
        t_high: label=高温区温度; unit=K; group=温度; range=250~600
        t_ambient: label=环境温度; unit=K; group=温度; range=250~600
        low_x: label=冷区中心 x; unit=m; group=冷热区; range=-0.6~0.6
        low_z: label=冷区中心 z; unit=m; group=冷热区; range=-1~1
        high_x: label=热区中心 x; unit=m; group=冷热区; range=-0.6~0.6
        high_z: label=热区中心 z; unit=m; group=冷热区; range=-1~1
        r_low: label=冷区半径; unit=m; group=冷热区; range=0.01~1
        r_high: label=热区半径; unit=m; group=冷热区; range=0.01~1
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-10
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        denc_bound: label=边界体积热容; unit=J/(m³·K); group=物性; style=log; range=1e6~1e24
        cfl: label=CFL 数; group=时间推进; range=0.01~2
        time_days: label=模拟时长; unit=天; group=时间推进; range=0.1~100000
        gravity_z: label=重力加速度 (z); unit=m/s²; group=初始条件; range=-100~100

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
