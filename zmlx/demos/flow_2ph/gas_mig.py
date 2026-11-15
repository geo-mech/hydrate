# ** desc = '天然气浮力运移成藏：二维垂直剖面300m×500m，深部半径50m气源纯CH4饱和，6年内气体在浮力作用下向上运移聚集成藏'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '天然气浮力运移成藏'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：深部气源在浮力下向上运移，看 6 年后的聚集形态'
#
# 物理问题描述：
#   本模型模拟天然气（CH4）在浮力作用下从深层气源向上运移并聚集成藏的过程。
#   模型为二维垂直剖面，区域范围：水平方向0~300m，垂直方向-500m~0m（地表为0）。
#   在深部（source_z）有一个半径为 source_r 的圆形气源区，初始为纯CH4饱和，
#   其余区域初始为纯水（H2O）饱和。由于CH4密度远小于水，在浮力作用下
#   CH4向上运移，模拟6年的天然气运移成藏过程。
#
# 建模技术要点：
#   1. 使用 create_cube 生成二维垂直剖面网格
#   2. 初始地温梯度：地表温度 + 地温梯度 × 深度
#   3. 初始压力梯度：地表压力 + 静水压力梯度 × 深度
#   4. 气源区设置高孔隙度（1.0）以提供充足的气源
#   5. 考虑重力作用（gravity=(0,0,-10)）
#   6. 上下边界取极大体积热容（denc=1e20），使边界温度保持在初值
#   7. 使用 NIST 物性参数（create_ch4, create_h2o）计算流体密度和粘度随温压的变化
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jz（网格）、source_x / source_z / source_r（气源）、
#   perm（渗透率）、time_years（模拟时长）。

from zmlx import *


def create(jx, jz,
           length=300.0, height=500.0,
           source_x=150.0, source_z=-500.0, source_r=50.0,
           porosity=0.1, source_porosity=1.0, perm=1.0e-14,
           t_surface=300.15, t_grad=0.0443,
           p_surface=15e6, p_grad=1.0e4,
           heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
           dt_max=3600 * 24 * 30.0, gravity=(0, 0, -10),
           time_years=6.0):
    """
    创建天然气运移成藏模拟模型。

    Args:
        jx: 水平方向（x）的网格单元数量
        jz: 垂直方向（z）的网格单元数量
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        source_x: 气源中心的 x 坐标，m。
        source_z: 气源中心的 z 坐标，m。
        source_r: 气源半径，m。
        porosity: 背景孔隙度。
        source_porosity: 气源区孔隙度（取大值提供充足气源）。
        perm: 渗透率，m²。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m（温度 = t_surface + t_grad × (-z)）。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界的体积热容（取极大值以固定边界温度）。
        dt_max: 最大时间步长，s。
        gravity: 重力加速度向量，m/s²。
        time_years: 求解设置里的总模拟时长，年。

    Returns:
        model: 渗流模型对象，包含网格、温压场、物性参数等
    """
    # 生成二维垂直剖面网格
    mesh = create_cube(
        x=linspace(0, length, jx + 1),
        y=(-0.5, 0.5),
        z=linspace(-height, 0, jz + 1)
    )

    def get_t(x, y, z):
        """定义地温梯度函数。"""
        return t_surface - t_grad * z

    def get_p(x, y, z):
        """定义初始压力场（静水压力梯度）。"""
        return p_surface - p_grad * z

    def is_gas_region(x, y, z):
        """判断给定坐标是否属于气源区。"""
        return get_distance([x, y, z], [source_x, 0, source_z]) < source_r

    def get_s(x, y, z):
        """定义初始饱和度：气源区为纯CH4，其他区域为纯H2O。"""
        if is_gas_region(x, y, z):
            return {'ch4': 1}
        else:
            return {'h2o': 1}

    z0, z1 = mesh.get_pos_range(2)  # 获取z方向的最小和最大坐标

    def get_denc(x, y, z):
        """上下边界取极大值，使边界温度保持在初值；内部区域设为正常值。"""
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return denc_bound
        else:
            return denc

    def get_k(x, y, z):
        """均匀渗透率分布。"""
        return perm

    def get_porosity(x, y, z):
        """气源区孔隙度更大（确保有充足的气体供应），其余区域为背景孔隙度。"""
        if is_gas_region(x, y, z):
            return source_porosity
        else:
            return porosity

    # 创建渗流模型
    model = tfc.create(
        mesh, porosity=get_porosity, pore_modulus=100e6,
        denc=get_denc, dist=0.1,
        temperature=get_t, p=get_p, s=get_s,
        perm=get_k, heat_cond=heat_cond,
        fludefs=[create_ch4(name='ch4'),       # CH4流体：使用NIST物性参数
                 create_h2o(name='h2o')],       # H2O流体：使用NIST物性参数
        dt_max=dt_max, gravity=gravity
    )

    # 设置求解参数：模拟总时长
    model.set_text(
        key='solve',
        text={'time_max': time_years * 3600 * 24 * 365, }
    )

    return model


def show(model, jx, jz, source_x=150.0, source_z=-500.0, source_r=50.0):
    """
    在界面上显示模型状态（压力、CH4饱和度、H2O饱和度）。

    Args:
        model: 渗流模型对象
        jx: 水平方向网格单元数量
        jz: 垂直方向网格单元数量
        source_x: 气源中心的 x 坐标，m（用于画气源边界）。
        source_z: 气源中心的 z 坐标，m。
        source_r: 气源半径，m。
    """
    def on_figure(fig):
        x = tfc.get_x(model, shape=(jx, jz))
        z = tfc.get_z(model, shape=(jx, jz))
        p = tfc.get_p(model, shape=(jx, jz))
        v0 = tfc.get_v(model, fid=0, shape=(jx, jz))
        v1 = tfc.get_v(model, fid=1, shape=(jx, jz))
        v = v0 + v1
        angles = np.linspace(0, np.pi, 100)

        # 三列并排显示：压力、CH4饱和度、H2O饱和度
        layout = AutoLayout(fig, 3, subplot_aspect_ratio=0.6, aspect='equal', xlabel='x/m', ylabel='z/m')
        ax = layout.add_axes2(add_contourf, x, z,
                              p, cbar=dict(label='p', shrink=0.6), title='pressure', cmap='coolwarm')
        ax.plot(source_x + source_r * np.cos(angles),
                source_z + source_r * np.sin(angles), 'k--')  # 气源区边界

        ax = layout.add_axes2(add_contourf, x, z,
                              v0 / v, cbar=dict(label='s0', shrink=0.6), title='ch4 saturation')
        ax.plot(source_x + source_r * np.cos(angles),
                source_z + source_r * np.sin(angles), 'r--')

        ax = layout.add_axes2(add_contourf, x, z,
                              v1 / v, cbar=dict(label='s1', shrink=0.6), title='h2o saturation')
        ax.plot(source_x + source_r * np.cos(angles),
                source_z + source_r * np.sin(angles), 'r--')

    plot(on_figure, caption=f'Seepage({model.handle_str})', suptitle=f'时间: {tfc.get_time(model, as_str=True)}',
         tight_layout=True)


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 深部气源 + 浮力方向.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        sx = float(options['source_x'])
        sz = float(options['source_z'])
        sr = float(options['source_r'])
        ax.add_patch(Rectangle((0, 0), length, height, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.annotate('', xy=(length * 0.92, height * 0.25),
                    xytext=(length * 0.92, height * 0.85),
                    arrowprops={'arrowstyle': '->', 'color': '#555555',
                                'lw': 2.0})
        ax.text(length * 0.95, height * 0.55, '浮力', ha='left', va='center',
                fontsize=9, color='#555555')
        if sr > 0:
            ax.add_patch(Circle((sx, sz + height), sr, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.0, alpha=0.6))
            ax.text(sx, sz + height, '气源', ha='center', va='center',
                    fontsize=9, color='white')
        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；{int(options["jx"])} × {int(options["jz"])} 网格；'
                f'气源 r = {sr:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.12)
        ax.set_ylim(-height * 0.1, height * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计气源区占剖面面积比与网格分辨率.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``length`` / ``height`` /
            ``source_r``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jz = float(options['jz'])
        length = float(options['length'])
        height = float(options['height'])
        sr = float(options['source_r'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or length <= 0 or height <= 0 or sr < 0:
        return ''
    text = (f'单元 {length / jx:.1f} × {height / jz:.1f} m；'
            f'气源占剖面面积 {np.pi * sr ** 2 / (length * height) * 100:.2f}%')
    return text


def main(jx=60, jz=100,
         length=300.0, height=500.0,
         source_x=150.0, source_z=-500.0, source_r=50.0,
         porosity=0.1, source_porosity=1.0, perm=1.0e-14,
         t_surface=300.15, t_grad=0.0443,
         p_surface=15e6, p_grad=1.0e4,
         heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
         dt_max=3600 * 24 * 30.0, time_years=6.0,
         gravity_z=-10.0, logger=print):
    """
    主函数：创建气体运移模型，求解指定年限的运移成藏过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        source_x: 气源中心的 x 坐标，m。
        source_z: 气源中心的 z 坐标，m。
        source_r: 气源半径，m。
        porosity: 背景孔隙度。
        source_porosity: 气源区孔隙度（取大值提供充足气源）。
        perm: 渗透率，m²。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界的体积热容（取极大值固定边界温度）。
        dt_max: 最大时间步长，s。
        time_years: 模拟时长，年。
        gravity_z: 重力加速度的 z 分量，m/s²（负值向下）。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=水平网格数; group=网格; range=5~200
        jz: label=垂直网格数; group=网格; range=5~300
        length: label=水平长度; unit=m; group=几何; range=10~2000
        height: label=垂直高度; unit=m; group=几何; range=10~3000
        source_x: label=气源中心 x; unit=m; group=气源; range=0~2000
        source_z: label=气源中心 z; unit=m; group=气源; range=-3000~0
        source_r: label=气源半径; unit=m; group=气源; range=1~500
        porosity: label=背景孔隙度; group=物性; range=0.01~0.6
        source_porosity: label=气源区孔隙度; group=物性; range=0.01~1
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        t_surface: label=地表温度; unit=K; group=温压场; range=250~350
        t_grad: label=地温梯度; unit=K/m; group=温压场; range=0~0.2
        p_surface: label=地表压力; unit=Pa; group=温压场; style=log; range=1e5~1e8
        p_grad: label=静水压力梯度; unit=Pa/m; group=温压场; range=1000~20000
        heat_cond: label=热传导系数; unit=W/(m·K); group=物性; range=0.1~10
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        denc_bound: label=边界体积热容; unit=J/(m³·K); group=物性; style=log; range=1e6~1e24
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        time_years: label=模拟时长; unit=年; group=时间推进; range=0.1~1000
        gravity_z: label=重力加速度 (z); unit=m/s²; group=初始条件; range=-100~100

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jz < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jz={jz}')
    if length <= 0 or height <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {length}, {height}')
    if not 0.0 <= source_x <= length:
        raise ValueError(f'气源中心 x 必须在 [0, length]，实际 {source_x}')
    if not -height <= source_z <= 0:
        raise ValueError(f'气源中心 z 必须在 [-height, 0]，实际 {source_z}')
    if source_r <= 0:
        raise ValueError(f'气源半径必须为正，实际 {source_r}')
    if not 0.0 < porosity < 1.0 or not 0.0 < source_porosity <= 1.0:
        raise ValueError(f'孔隙度不合法，实际 {porosity}, {source_porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if t_grad < 0 or p_grad < 0:
        raise ValueError(f'梯度不能为负，实际 {t_grad}, {p_grad}')
    if time_years <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_years}')
    if dt_max <= 0:
        raise ValueError(f'最大步长必须为正，实际 {dt_max}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, length=length, height=height,
                   source_x=source_x, source_z=source_z, source_r=source_r,
                   porosity=porosity, source_porosity=source_porosity,
                   perm=perm, t_surface=t_surface, t_grad=t_grad,
                   p_surface=p_surface, p_grad=p_grad,
                   heat_cond=heat_cond, denc=denc, denc_bound=denc_bound,
                   dt_max=dt_max, gravity=(0, 0, gravity_z),
                   time_years=time_years)

    if logger is not None:
        logger(f'{jx} × {jz} 网格（{length:g} × {height:g} m），'
               f'气源 ({source_x:g}, {source_z:g}) r = {source_r:g} m，'
               f'模拟 {time_years:g} 年。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jz,
                                             source_x, source_z, source_r))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
