# ** desc = '油页岩原位转化xz二维剖面：x[0,15]m、z[-30,30]m，x=15m处两个加热点共5kW加热5年，模拟干酪根热解、油气生成与运移'
# ** highlight = '#542788'
# ** has_option = True
# ** caption = '原位转化 xz 剖面（ICP）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：电加热干酪根热解，看温度、压力与油气饱和度演化'
#
# 本案例模拟油页岩原位转化（ICP）过程的二维xz剖面模型：
# 模型区域为x方向[0,x_max]m，z方向[-z_extent,z_extent]m，储层位于z方向
# [-reservoir_half, reservoir_half]m范围内。
# 初始条件下，储层内含干酪根（kg）、重油（ho）、轻油（lo）、甲烷（ch4）、水（h2o）等组分。
# 在x=x_max处设置两个加热点（z=±7.5m），总功率 power，加热时长为 years_heating，
# 总模拟时长 years_max。
# 在模型右下角添加了一个虚拟生产井（通过add_cell_face实现），用于流体产出。
# 与圆柱模型不同，本模型采用直角坐标网格，便于观察水平井或倾斜井情景。
# 通过icp框架（基于tfc的热-流-化学耦合）模拟干酪根热解、油气生成和运移的完整过程。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：years_heating / years_max
# （加热与总时长）、power（总功率）、dx / dz（网格）、p_init / temperature。

from zmlx import *


def create(years_heating=5.0, years_max=8.0, power=5e3,
           dx=0.5, dz=0.5, x_max=15.0, z_extent=30.0,
           reservoir_half=15.0,
           p_init=20e6, temperature=350.0, heat_cond=2.0,
           dt_max=3600.0 * 24.0 * 10.0):
    """
    创建原位转化xz二维模型。

    Args:
        years_heating: 加热时长（年）。
        years_max: 总计算时长（年）。
        power: 所有加热点的总功率，W。
        dx: x 方向网格步长，m。
        dz: z 方向网格步长，m。
        x_max: x 方向最大值，m。
        z_extent: z 方向范围（±z_extent），m。
        reservoir_half: 储层半厚（z 方向 ±reservoir_half），m。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage对象，配置完成的渗流-热-化学耦合模型
    """
    # 创建二维xz网格
    mesh = create_xz(x_min=0, dx=dx, x_max=x_max, y_min=-1, y_max=0,
                     z_min=-z_extent, dz=dz, z_max=z_extent)

    z_min, z_max = get_pos_range(mesh, 2)  # 获取网格在z方向的范围

    # 添加虚拟的cell和face用于生产（右上方大体积单元格作为虚拟生产井）
    add_cell_face(mesh, pos=[0, 0, 0], offset=[0, 10, 0],
                  vol=10000, area=1, length=1)

    def get_perm(x, y, z):                 # 渗透率：仅储层范围有渗透率
        return 1.0e-15 if -reservoir_half <= z <= reservoir_half else 0

    def get_s(x, y, z):                    # 初始饱和度分布
        if -reservoir_half <= z <= reservoir_half and y < 5:
            return {'ch4': 0.08, 'h2o': 0.04, 'lo': 0.08,
                    'ho': 0.2, 'kg': 0.6}
        else:
            return {'ch4': 1}              # 储层外围岩：纯甲烷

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

    # 定义加热点的位置（两个加热点分别位于储层上下部）
    v_pos = [[x_max, 1, -reservoir_half / 2],
             [x_max, 1, +reservoir_half / 2]]
    ca = tfc.cell_keys()                    # 获取tfc框架的单元格键定义
    # 定义加热器（以注入器的形式向单元格添加热量）
    injectors = [
        {'pos': pos, 'radi': 3, 'ca_mc': ca.mc,  # 位置、影响半径、质量/能量键
         'ca_t': ca.temperature,                   # 温度键
         'value': power / len(v_pos),              # 每个加热点分配的功率
         'opers': [[years_heating * 3600.0 * 24.0 * 365.0,  # 加热时长转换为秒
                    '0']],                                  # 加热结束后功率归零
         } for pos in v_pos]

    # 定义生产井：最后一个单元格（虚拟生产井）以恒定压力产出
    prods = [
        {'index': mesh.cell_number - 1,
         't': [0, 1e10],                   # 生产时间范围
         'p': [p_init, p_init]             # 生产井底压力
         }]

    # 用于求解器（solve）的选项
    solve = {
        'monitor': {'cell_ids': [mesh.cell_number - 1]},
        'time_max': 3600.0 * 24.0 * 365.0 * years_max,
    }

    # 创建模型（使用icp框架封装，自动配置流体定义和化学反应）
    model = icp.create(
        mesh=mesh,
        keys=ca.get_keys(),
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
        prods=prods,
        texts={'solve': solve},
    )
    return model


def draw_sketch(options):
    """画出**模型设置示意图**：xz 剖面 + 储层 + 加热点.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_extent`` /
            ``reservoir_half`` / ``power``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看 ICP 过程）')
        ax.axis('off')
        x_max = float(options['x_max'])
        z_ext = float(options['z_extent'])
        rh = float(options['reservoir_half'])
        ax.add_patch(Rectangle((0, -z_ext), x_max, 2 * z_ext, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, -rh), x_max, 2 * rh, facecolor='#e8d5f0',
                               edgecolor='#542788', lw=1.0, alpha=0.7))
        ax.text(x_max / 2, 0, '储层（干酪根 + 油 + 气 + 水）', ha='center',
                va='center', fontsize=8)
        for z in (-rh / 2, rh / 2):
            ax.plot([x_max], [z], marker='>', markersize=10, color='#e05555')
        ax.text(x_max, rh * 0.8,
                f'加热 {float(options["power"]) / 1e3:g} kW',
                ha='right', va='bottom', fontsize=9, color='#e05555')
        ax.text(x_max / 2, -z_ext - z_ext * 0.04,
                f'x ∈ [0, {x_max:g}] m，z ∈ ±{z_ext:g} m；'
                f'储层 ±{rh:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.08, x_max * 1.08)
        ax.set_ylim(-z_ext * 1.1, z_ext * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出加热功率密度与总模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``power`` / ``years_heating`` / ``years_max`` /
            ``x_max`` / ``z_extent``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        power = float(options['power'])
        yh = float(options['years_heating'])
        ym = float(options['years_max'])
        x_max = float(options['x_max'])
        z_ext = float(options['z_extent'])
    except (KeyError, TypeError, ValueError):
        return ''
    if power <= 0 or yh <= 0 or ym <= 0 or x_max <= 0:
        return ''
    vol = x_max * 2 * z_ext  # 剖面面积（厚度按 1 m）
    return (f'加热 {power / 1e3:g} kW × {yh:g} 年，总时长 {ym:g} 年；'
            f'剖面面积 {vol:g} m²（功率面密度约 {power / vol:.1f} W/m²）')


def main(years_heating=5.0, years_max=8.0, power=5e3,
         dx=0.5, dz=0.5, x_max=15.0, z_extent=30.0,
         reservoir_half=15.0,
         p_init=20e6, temperature=350.0, heat_cond=2.0,
         dt_max=3600.0 * 24.0 * 10.0, logger=print):
    """
    主函数：创建ICP xz二维模型并执行求解。

    Args:
        years_heating: 加热时长，年。
        years_max: 总模拟时长，年。
        power: 加热总功率，W。
        dx: x 方向网格步长，m。
        dz: z 方向网格步长，m。
        x_max: x 方向最大值，m。
        z_extent: z 方向范围（±z_extent），m。
        reservoir_half: 储层半厚，m。
        p_init: 初始压力，Pa。
        temperature: 初始温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        years_heating: label=加热时长; unit=年; group=时间; range=0.1~100
        years_max: label=总时长; unit=年; group=时间; range=0.1~200
        power: label=加热功率; unit=W; group=加热; style=log; range=100~1e7
        dx: label=x 网格步长; unit=m; group=网格; range=0.1~5
        dz: label=z 网格步长; unit=m; group=网格; range=0.1~5
        x_max: label=x 最大值; unit=m; group=几何; range=1~100
        z_extent: label=z 范围; unit=m; group=几何; range=5~100
        reservoir_half: label=储层半厚; unit=m; group=几何; range=1~50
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
    if dx <= 0 or dz <= 0:
        raise ValueError(f'网格步长必须为正，实际 {dx}, {dz}')
    if x_max <= 0 or z_extent <= 0:
        raise ValueError(f'几何范围必须为正，实际 {x_max}, {z_extent}')
    if not 0 < reservoir_half <= z_extent:
        raise ValueError(f'储层半厚必须在 (0, z_extent]，实际 {reservoir_half}')
    if p_init <= 0 or temperature <= 0 or heat_cond <= 0 or dt_max <= 0:
        raise ValueError('压力 / 温度 / 导热 / 步长必须为正')

    model = create(years_heating=years_heating, years_max=years_max,
                   power=power, dx=dx, dz=dz, x_max=x_max,
                   z_extent=z_extent, reservoir_half=reservoir_half,
                   p_init=p_init, temperature=temperature,
                   heat_cond=heat_cond, dt_max=dt_max)

    if logger is not None:
        logger(f'xz 剖面 {x_max:g} m × {2 * z_extent:g} m，加热 {power / 1e3:g} kW '
               f'× {years_heating:g} 年，总时长 {years_max:g} 年。')

    icp.solve(model=model,
              extra_plot=lambda: icp.show_xz(model, caption='当前状态',
                                             yr=[-3, 3], zr=[-15, 15]))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
