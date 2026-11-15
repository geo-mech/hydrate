# ** desc = '二维随机网格上的两相驱替：50×50网格约100m×100m区域，注入井恒定速率注入高密度流体驱替原有低密度流体，模拟1年压力场与饱和度场演化'
# ** highlight = '#999999'
# ** has_option = True
# ** caption = '二维两相驱替（随机网格）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心注入高密度流体驱替轻质相，看压力与饱和度场'
#
# 本示例模拟二维平面区域内两相流驱替过程，在具有一定随机性的网格上模拟
# 流体注入驱替。模型区域约为 size_x × size_y 的矩形，采用 n×n 的网格剖分，
# 网格尺寸略有随机变化以模拟真实地质条件的非均匀性。
# 边界设置固定压力（大孔隙体积法模拟恒压边界），内部设置一口注入井
# 以恒定速率注入高密度流体（流体1），驱替初始存在于孔隙中的
# 低密度流体（流体0）。模拟忽略密度/粘度更新和热效应，仅关注
# 两相流动过程。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：n / size_x / size_y
# （网格与区域）、q_inj（注入速率）、perm（渗透率）、time_days（模拟时长）、
# seed（随机种子：-1 表示每次随机）。

from zmlx import *


def create(n=50, size_x=100.0, size_y=100.0,
           porosity=0.2, pore_modulus=100e6,
           p_init=1e6, temperature=280.0, perm=1.0e-14,
           q_inj=1.0e-5, inj_x=40.0, inj_y=40.0,
           size_jitter=0.2, vis_jitter=0.5, seed=-1,
           dt_max=3600 * 24.0):
    """
    创建一个具有随机性的两相流模型。

    随机性体现在：网格尺寸在一定范围内随机变化，两种流体的粘度也具有一定
    随机性，以及注入井的位置在给定点附近随机偏移。这模拟了地质条件的非均质性。

    Args:
        n: 每个方向的网格数（节点数）。
        size_x / size_y: 区域尺寸，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注入速率（体积流量），m³/s。
        inj_x / inj_y: 注入井基准位置，m（会在 size_jitter 范围内随机偏移）。
        size_jitter: 区域尺寸的随机幅度（0.2 表示 ±20%）。
        vis_jitter: 流体粘度的随机幅度。
        seed: 随机种子；负数表示每次随机（保持原有行为）。
        dt_max: 最大时间步长，s。

    Returns:
        返回创建的Seepage模型对象，包含网格、流体定义、边界条件和注入井。
    """
    import random
    rng = random.Random(seed if seed is not None and seed >= 0 else None)

    def jitter(base, amp):
        return base * (1.0 + amp * rng.uniform(-1.0, 1.0))

    mesh = create_cube(
        np.linspace(0, jitter(size_x, size_jitter), n),  # x方向长度随机
        np.linspace(0, jitter(size_y, size_jitter), n),  # y方向长度随机
        (-0.5, 0.5))  # z方向仅1个单元厚度，构成二维平面模型

    # 获得Mesh的坐标范围
    x0, x1 = mesh.get_pos_range(0)
    y0, y1 = mesh.get_pos_range(1)

    # 固定边界位置的压力（通过赋予极大孔隙体积来模拟恒压边界条件）
    for cell in mesh.cells:
        x, y, z = cell.pos
        if abs(x - x0) < 0.1 or abs(x - x1) < 0.1 or abs(y - y0) < 0.1 or abs(
                y - y1) < 0.1:
            cell.vol = 1.0e8  # 大孔隙体积 -> 压力几乎不变，相当于Dirichlet边界

    model = tfc.create(
        mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=p_init, temperature=temperature,
        s=(1, 0), perm=perm,
        disable_update_den=True,  # 禁用密度更新（简化计算，假设不可压缩）
        disable_update_vis=True,  # 禁用粘度更新（假设粘度恒定）
        disable_ther=True,  # 禁用热力学计算（等温假设）
        disable_heat_exchange=True,  # 禁用热交换（忽略温度效应）
        fludefs=[
            FluDef(den=50, vis=1.0e-4 * jitter(1.0, vis_jitter),
                   name='flu0'),  # 流体0：低密度，模拟轻质相
            FluDef(den=1000, vis=1.0e-3 * jitter(1.0, vis_jitter),
                   name='flu1')]  # 流体1：高密度，模拟水相
    )

    cell = model.get_nearest_cell(
        (jitter(inj_x, size_jitter), jitter(inj_y, size_jitter), 0))
    model.add_injector(fluid_id=1, flu=cell.get_fluid(1),
                       pos=cell.pos,
                       radi=0.1, opers=[(0, q_inj)])
    tfc.set_dt_max(model, dt_max)

    # 返回最终的模型
    return model


def show_model(model: Seepage):
    """
    可视化模型的当前状态（压力场和饱和度场）。

    Args:
        model: 待可视化的Seepage渗流模型对象。
    """
    x = tfc.get_cell_pos(model, dim=0)  # 提取所有单元的x坐标
    y = tfc.get_cell_pos(model, dim=1)  # 提取所有单元的y坐标
    p = tfc.get_cell_pre(model)  # 提取所有单元的压力值
    s = tfc.get_cell_fv(model, fid=1) / tfc.get_cell_fv(model)  # 流体1的饱和度

    def on_figure(figure):
        layout = AutoLayout(figure, 2, subplot_aspect_ratio=1.0, xlabel='x', ylabel='y', aspect='equal')
        layout.add_axes2(add_tricontourf, x, y, p, title='Pressure',
                         cbar=dict(label='Pressure')
                         )
        layout.add_axes2(add_tricontourf, x, y, s, title='Saturation',
                         cbar=dict(label='Saturation')
                         )
        figure.suptitle(f'Model when time = {tfc.get_time(model, as_str=True)}')

    plot(on_figure, caption=f'Seepage({model.handle_str})', clear=True)


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 四周定压 + 中心注入井.

    Args:
        options: 参数字典（至少含 ``size_x`` / ``size_y`` / ``inj_x`` /
            ``inj_y`` / ``q_inj``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看驱替）')
        ax.axis('off')
        sx, sy = float(options['size_x']), float(options['size_y'])
        ax.add_patch(Rectangle((0, 0), sx, sy, facecolor='#e8f0f8',
                               edgecolor='#4575b4', lw=2))
        ax.plot([float(options['inj_x'])], [float(options['inj_y'])],
                marker='o', markersize=10, color='#e05555')
        ax.text(float(options['inj_x']), float(options['inj_y']),
                f' 注入 q = {float(options["q_inj"]):g} m³/s', ha='left',
                va='center', fontsize=9, color='#e05555')
        ax.text(sx / 2, sy * 0.94, '四周定压', ha='center', va='top',
                fontsize=9, color='#4575b4')
        ax.text(sx / 2, -sy * 0.04,
                f'{sx:g} m × {sy:g} m；{int(options["n"])} × {int(options["n"])} 网格'
                f'；种子 {int(options["seed"])}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-sx * 0.05, sx * 1.05)
        ax.set_ylim(-sy * 0.12, sy * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出注入孔隙体积倍数与随机参数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``size_x`` / ``size_y`` / ``porosity`` /
            ``q_inj`` / ``time_days`` / ``seed``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        sx = float(options['size_x'])
        sy = float(options['size_y'])
        porosity = float(options['porosity'])
        q = float(options['q_inj'])
        days = float(options['time_days'])
        seed = int(options['seed'])
    except (KeyError, TypeError, ValueError):
        return ''
    if sx <= 0 or sy <= 0 or porosity <= 0 or days <= 0:
        return ''
    v = sx * sy * porosity
    injected = q * days * 86400
    return (f'孔隙体积 ≈ {v:.3g} m³；{days:g} 天注入 {injected:.3g} m³ '
            f'≈ {injected / v:.2f} 倍；随机种子 {"每次随机" if seed < 0 else seed}')


def main(n=50, size_x=100.0, size_y=100.0,
         porosity=0.2, pore_modulus=100e6,
         p_init=1e6, temperature=280.0, perm=1.0e-14,
         q_inj=1.0e-5, inj_x=40.0, inj_y=40.0,
         size_jitter=0.2, vis_jitter=0.5, seed=-1,
         time_days=365.0, dt_max=3600 * 24.0, folder=None, logger=print):
    """
    主函数：创建模型并启动瞬态求解。

    Args:
        n: 每个方向的网格数。
        size_x / size_y: 区域尺寸，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注入速率，m³/s。
        inj_x / inj_y: 注入井基准位置，m。
        size_jitter: 区域尺寸的随机幅度。
        vis_jitter: 流体粘度的随机幅度。
        seed: 随机种子；负数表示每次随机。
        time_days: 求解终止时间，天。
        dt_max: 最大时间步长，s。
        folder: 输出文件夹；None 时用示例目录下的默认输出目录。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        n: label=每方向网格数; group=网格; range=10~200
        size_x: label=x 方向尺寸; unit=m; group=几何; range=1~1000
        size_y: label=y 方向尺寸; unit=m; group=几何; range=1~1000
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        temperature: label=温度; unit=K; group=物性; range=250~400
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        q_inj: label=注入速率; unit=m³/s; group=注入; style=log; range=1e-10~1e-1
        inj_x: label=注入井 x; unit=m; group=注入; range=0~1000
        inj_y: label=注入井 y; unit=m; group=注入; range=0~1000
        size_jitter: label=尺寸随机幅度; group=随机; range=0~0.8
        vis_jitter: label=粘度随机幅度; group=随机; range=0~0.8
        seed: label=随机种子 (-1=随机); group=随机; range=-1~1000000
        time_days: label=模拟时长; unit=天; group=时间推进; range=0.1~10000
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if n < 3:
        raise ValueError(f'网格数必须 >= 3，实际 {n}')
    if size_x <= 0 or size_y <= 0:
        raise ValueError(f'区域尺寸必须为正，实际 {size_x}, {size_y}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_init <= 0 or perm <= 0 or q_inj <= 0:
        raise ValueError('压力 / 渗透率 / 注入速率必须为正')
    if not 0.0 <= size_jitter < 1.0 or not 0.0 <= vis_jitter < 1.0:
        raise ValueError(f'随机幅度必须在 [0, 1)，实际 {size_jitter}, {vis_jitter}')
    if time_days <= 0 or dt_max <= 0:
        raise ValueError(f'时长 / 步长必须为正，实际 {time_days}, {dt_max}')

    n = int(n)
    if folder is None:
        folder = opath('liq_inj')

    model = create(n=n, size_x=size_x, size_y=size_y,
                   porosity=porosity, pore_modulus=pore_modulus,
                   p_init=p_init, temperature=temperature, perm=perm,
                   q_inj=q_inj, inj_x=inj_x, inj_y=inj_y,
                   size_jitter=size_jitter, vis_jitter=vis_jitter,
                   seed=int(seed), dt_max=dt_max)

    if logger is not None:
        logger(f'{n} × {n} 网格（约 {size_x:g} × {size_y:g} m），'
               f'注入 {q_inj:g} m³/s，模拟 {time_days:g} 天。')

    tfc.solve(
        model, folder=folder,
        time_max=time_days * 3600 * 24,
        extra_plot=lambda: show_model(model),
    )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
