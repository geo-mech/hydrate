# ** desc = '油页岩原位转化圆柱模型：柱坐标网格（z[-15,15]m、r[0,50]m），中心竖直井电加热50kW，热-流-化学耦合模拟干酪根热解10年'
# ** highlight = '#542788'
# ** has_option = True
# ** caption = '原位转化圆柱模型（ICP）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心竖直井电加热，看干酪根热解与油气生成'
#
# 本案例模拟油页岩或重油的原位转化（In-situ Conversion Process, ICP）过程：
# 在圆柱形区域内，通过竖直井进行电加热，使干酪根（kerogen）热解转化为油气。
# 模型采用柱坐标网格（径向r和竖直z），储层范围为 z ∈ [-reservoir_half, reservoir_half]，
# r ∈ [0, r_max]。
# 初始条件下，储层内包含干酪根（kg）、重油（ho）、轻油（lo）、甲烷（ch4）、水（h2o）等组分。
# 加热井位于圆柱中心（r=0），在 z ∈ ±heating_half 范围内均匀加热，总功率 power。
# 通过tfc（热-流-化学）耦合框架模拟热传导、流体流动和化学反应（干酪根热解）的耦合过程。
# 展示了温度场、压力场和各组分饱和度随时间的演化。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：years_heating / years_max
# （加热与总时长）、power（总功率）、r_max / z_extent（几何）、p_init / temperature。

from zmlx import *


def create(years_heating=10.0, years_max=10.0, power=50e3,
           r_max=50.0, z_extent=40.0, reservoir_half=15.0,
           n_reservoir=31, heating_half=10.0,
           p_init=20e6, temperature=350.0, heat_cond=2.0,
           dt_max=3600.0 * 24.0 * 5.0):
    """
    创建原位转化圆柱模型。

    Args:
        years_heating: 加热时长（年）。
        years_max: 总计算时长（年）。
        power: 电加热器的总功率，W。
        r_max: 径向最大半径，m。
        z_extent: 竖直方向范围（±z_extent），m。
        reservoir_half: 储层半厚（z ∈ ±reservoir_half），m。
        n_reservoir: 储层范围内的竖直网格节点数。
        heating_half: 加热段范围（z ∈ ±heating_half），m。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage对象，配置完成的渗流-热-化学耦合模型
    """
    from zmlx.seepage_meshes.cylinder import create_vertical_cylinder

    # 在半径方向的网格节点（从井中心向外逐渐变疏，节省计算量）
    vr = [0.0]
    dr = 1.0
    while vr[-1] < r_max:
        vr.append(vr[-1] + dr)
        dr += 0.1                           # 网格间距逐渐增大（近井区域分辨率更高）
    vr = sorted(vr)

    # 在竖直方向的网格节点（储层内部均匀，外部逐渐变疏）
    vz = np.linspace(-reservoir_half, reservoir_half, int(n_reservoir)).tolist()
    dz = 1.0
    while max(vz) < z_extent:               # 向上延伸
        vz.append(max(vz) + dz)
        dz += 0.2
    dz = 1.0
    while min(vz) > -z_extent:              # 向下延伸
        vz.append(min(vz) - dz)
        dz += 0.2
    vz = sorted(vz)

    # 创建竖直圆柱网格
    mesh = create_vertical_cylinder(z=vz, r=vr)

    z_min, z_max = get_pos_range(mesh, 2)  # 获取网格在z方向的范围

    def get_perm(x, y, z):                 # 渗透率：仅储层范围有渗透率
        return 1.0e-15 if -reservoir_half <= z <= reservoir_half else 0

    def get_s(x, y, z):                    # 初始饱和度分布
        if -reservoir_half <= z <= reservoir_half and y < 5:
            return {'ch4': 0.08, 'h2o': 0.04, 'lo': 0.08,
                    'ho': 0.2, 'kg': 0.6}
        else:
            return {'ch4': 1}              # 储层外：纯甲烷

    def get_denc(x, y, z):                 # 体积热容
        if abs(z - z_min) < 0.1 or abs(z - z_max) < 0.1:  # 上下边界恒温
            return 1e20
        else:
            return 4e6

    def get_porosity(x, y, z):             # 孔隙度分布
        return 0.3 if -reservoir_half <= z <= reservoir_half else 0.01

    # 渗透率曲线（用于计算相对渗透率随饱和度的变化）
    gr = create_krf(faic=0.02, n=3.0, k_max=100, s_max=2.0,
                    count=500, as_interp=True)

    # 默认的相对渗透率曲线（用于未明确指定的流体组合）
    default_kr = create_krf(faic=0.05, n=2.0, count=300,
                            as_interp=True)

    # 设置竖直井加热的范围，找到涉及的单元格
    heating_cell_ids = []
    for z in np.linspace(-heating_half, heating_half, 100):
        c = mesh.get_nearest_cell(pos=[0, 0, z])
        if c.index not in heating_cell_ids:
            heating_cell_ids.append(c.index)

    v_pos = [mesh.get_cell(i).pos for i in heating_cell_ids]

    ca = tfc.cell_keys()                    # 获取tfc框架的单元格键定义
    # 定义加热器（以注入器的形式向单元格添加热量）
    injectors = [
        {'pos': pos, 'radi': 3, 'ca_mc': ca.mc,  # 位置、影响半径、质量/能量键
         'ca_t': ca.temperature,                   # 温度键
         'value': power / len(v_pos),              # 每个加热单元格分配的功率
         'opers': [[years_heating * 3600.0 * 24.0 * 365.0,
                    '0']],
         } for pos in v_pos]

    # 用于求解器（solve）的选项
    solve = {
        'time_max': 3600.0 * 24.0 * 365.0 * years_max,
    }

    # 创建模型
    model = tfc.create(
        mesh=mesh,
        keys=ca.get_keys(),
        fludefs=icp.create_fludefs(),
        reactions=icp.create_reactions(temp_max=1000),
        porosity=get_porosity,
        pore_modulus=100e6,
        p=p_init,
        temperature=temperature,
        denc=get_denc,
        s=get_s,
        perm=get_perm,
        heat_cond=heat_cond,
        dist=0.2,
        has_solid=False,
        dt_max=dt_max,
        gravity=[0, 0, -10],
        gr=gr,
        default_kr=default_kr,
        injectors=injectors,
        texts={'solve': solve},
    )
    return model


def show(model: Seepage):
    """
    显示模型的当前状态：温度、压力和各组分饱和度的空间分布。

    Args:
        model: Seepage对象，要显示的模型
    """
    def on_figure(figure):
        from zmlx.plt import calculate_subplot_layout
        n_rows, n_cols = calculate_subplot_layout(8, subplot_aspect_ratio=0.5, fig=figure)
        opts = dict(ncols=n_cols, nrows=n_rows, xlabel='x', ylabel='z', aspect='equal')
        mask = get_cell_mask(model=model, xr=[0, 30], zr=[-20, 20])
        x = tfc.get_x(model, mask=mask)
        z = tfc.get_z(model, mask=mask)
        args = ['tricontourf', x, z, ]

        # 子图1：温度分布
        t = tfc.get_t(model, mask=mask)
        add_axes2(figure, add_items, item(*args, t, cbar=dict(label='温度', shrink=0.6), cmap='coolwarm'),
                  title='温度', index=1, **opts)
        # 子图2：压力分布
        p = tfc.get_p(model, mask=mask)
        add_axes2(figure, add_items, item(*args, p, cbar=dict(label='压力', shrink=0.6), cmap='jet'),
                  title='压力', index=2, **opts)
        # 子图3-8：各组分饱和度分布
        v = tfc.get_v(model, mask=mask)       # 总流体体积
        index = 3
        for fid in ['kg', 'ho', 'lo', 'ch4', 'h2o', 'steam', ]:
            s = tfc.get_v(model, mask=mask, fid=fid) / v
            add_axes2(figure, add_items, item(*args, s, cbar=dict(label=f'{fid}饱和度', shrink=0.6)),
                      title=f'{fid}饱和度', index=index, **opts)
            index += 1

    plot(on_figure, caption=f'model({model.handle})', clear=True, tight_layout=True,
         suptitle=f'time = {tfc.get_time(model, as_str=True)}'
         )


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱剖面（r-z）+ 储层 + 中心加热井.

    Args:
        options: 参数字典（至少含 ``r_max`` / ``z_extent`` /
            ``reservoir_half`` / ``heating_half`` / ``power``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看 ICP 过程）')
        ax.axis('off')
        r_max = float(options['r_max'])
        z_ext = float(options['z_extent'])
        rh = float(options['reservoir_half'])
        hh = float(options['heating_half'])
        ax.add_patch(Rectangle((0, -z_ext), r_max, 2 * z_ext, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, -rh), r_max, 2 * rh, facecolor='#e8d5f0',
                               edgecolor='#542788', lw=1.0, alpha=0.7))
        ax.plot([0, 0], [-hh, hh], color='#e05555', lw=3)
        ax.text(r_max * 0.06, hh, f'加热井 {float(options["power"]) / 1e3:g} kW',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.text(r_max / 2, 0, '储层（干酪根 + 油 + 气 + 水）', ha='center',
                va='center', fontsize=8)
        ax.text(r_max / 2, -z_ext - z_ext * 0.04,
                f'r ∈ [0, {r_max:g}] m，z ∈ ±{z_ext:g} m；'
                f'储层 ±{rh:g} m，加热段 ±{hh:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-r_max * 0.06, r_max * 1.08)
        ax.set_ylim(-z_ext * 1.1, z_ext * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出加热段长度与总模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``power`` / ``heating_half`` /
            ``years_heating`` / ``years_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        power = float(options['power'])
        hh = float(options['heating_half'])
        yh = float(options['years_heating'])
        ym = float(options['years_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if power <= 0 or hh <= 0 or yh <= 0 or ym <= 0:
        return ''
    return (f'加热段长 {2 * hh:g} m，功率 {power / 1e3:g} kW '
            f'（约 {power / (2 * hh):.0f} W/m）；加热 {yh:g} 年，总时长 {ym:g} 年')


def main(years_heating=10.0, years_max=10.0, power=50e3,
         r_max=50.0, z_extent=40.0, reservoir_half=15.0,
         n_reservoir=31, heating_half=10.0,
         p_init=20e6, temperature=350.0, heat_cond=2.0,
         dt_max=3600.0 * 24.0 * 5.0, logger=print):
    """
    主函数：创建ICP圆柱模型并执行求解。

    Args:
        years_heating: 加热时长，年。
        years_max: 总模拟时长，年。
        power: 加热总功率，W。
        r_max: 径向最大半径，m。
        z_extent: 竖直方向范围（±z_extent），m。
        reservoir_half: 储层半厚，m。
        n_reservoir: 储层范围内的竖直网格节点数。
        heating_half: 加热段范围（±heating_half），m。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        years_heating: label=加热时长; unit=年; group=时间; range=0.1~100
        years_max: label=总时长; unit=年; group=时间; range=0.1~200
        power: label=加热功率; unit=W; group=加热; style=log; range=100~1e7
        r_max: label=径向最大半径; unit=m; group=几何; range=5~200
        z_extent: label=z 范围; unit=m; group=几何; range=5~100
        reservoir_half: label=储层半厚; unit=m; group=几何; range=1~50
        n_reservoir: label=储层节点数; unit=个; group=网格; range=5~200
        heating_half: label=加热段半长; unit=m; group=加热; range=0.5~50
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        temperature: label=初始温度; unit=K; group=物性; range=250~800
        heat_cond: label=热传导系数; unit=W/(m·K); group=物性; range=0.1~20
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if years_heating <= 0 or years_max <= 0:
        raise ValueError(f'时长必须为正，实际 {years_heating}, {years_max}')
    if power <= 0:
        raise ValueError(f'加热功率必须为正，实际 {power}')
    if r_max <= 0 or z_extent <= 0:
        raise ValueError(f'几何范围必须为正，实际 {r_max}, {z_extent}')
    if not 0 < reservoir_half <= z_extent:
        raise ValueError(f'储层半厚必须在 (0, z_extent]，实际 {reservoir_half}')
    if not 0 < heating_half <= reservoir_half:
        raise ValueError(f'加热段半长必须在 (0, reservoir_half]，实际 {heating_half}')
    if n_reservoir < 2:
        raise ValueError(f'储层节点数必须 >= 2，实际 {n_reservoir}')
    if p_init <= 0 or temperature <= 0 or heat_cond <= 0 or dt_max <= 0:
        raise ValueError('压力 / 温度 / 导热 / 步长必须为正')

    model = create(years_heating=years_heating, years_max=years_max,
                   power=power, r_max=r_max, z_extent=z_extent,
                   reservoir_half=reservoir_half,
                   n_reservoir=int(n_reservoir), heating_half=heating_half,
                   p_init=p_init, temperature=temperature,
                   heat_cond=heat_cond, dt_max=dt_max)

    if logger is not None:
        logger(f'圆柱 r ≤ {r_max:g} m、z ∈ ±{z_extent:g} m，加热 '
               f'{power / 1e3:g} kW × {years_heating:g} 年，总时长 {years_max:g} 年。')

    tfc.solve(model=model, extra_plot=lambda: show(model))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
