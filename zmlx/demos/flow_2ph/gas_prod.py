# ** desc = '天然气藏降压开采：起伏地形背斜构造（水平50m、垂直30m），构造高部位生产井井底3MPa，模拟气-水两相过程'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '气藏降压开采（背斜）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：背斜顶部定压生产，看气-水两相如何向井筒流动'
#
# 物理问题描述：
#   本模型模拟天然气藏通过降压开采（生产井）的开发过程。
#   模型为二维垂直剖面，区域范围：水平方向-50~50m（起伏地形），
#   垂直方向-15~15m（含地形起伏）。
#   初始时，上半部分（z>0）为纯气饱和，下半部分（z<0）为纯水饱和，
#   模拟气藏的气-水两相分布特征。
#   模型在构造高部位设置一口生产井，井底压力低于气藏初始压力，
#   通过压差驱动气体向井筒流动。模拟1年的开采过程。
#
# 建模技术要点：
#   1. 使用 create_cube 生成网格后，通过余弦函数对z坐标施加地形起伏
#      （模拟背斜构造），使气体聚集于构造高部位
#   2. 生产井设置在构造最高部位（中心附近）
#   3. 使用 NearestNDInterpolator 建立各向异性渗透率场：
#      - 水平方向（x方向）渗透率：perm_h
#      - 垂直方向（z方向）渗透率：perm_v（低一个数量级，模拟层理效应）
#   4. 生产井区域采用大孔隙度（1e6）和低压（p_well）实现定压生产边界
#   5. 左右边界（|x|>49）设为大孔隙度，模拟定压补给边界
#   6. 设置 dt_min=1s 和 cfl=0.1 控制时间步长自适应调整
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jz（网格）、p_res / p_well（地层与井底压力）、
#   perm_h / perm_v（各向异性渗透率）、time_days（模拟时长）。

import math

from scipy.interpolate import NearestNDInterpolator

from zmlx import *


def create(jx, jz,
           perm_h=1.0e-14, perm_v=1.0e-15,
           topo_amp=15.0, topo_period=50.0,
           porosity=0.3, pore_modulus=100e6, denc=5e6, temperature=285.0,
           p_res=10e6, p_well=3e6, interface_z=0.0,
           dt_min=1.0, dt_max=24 * 3600 * 5.0, cfl=0.1,
           boundary_x=49.0, well_radius=0.1):
    """
    创建天然气藏降压开采模型。

    Args:
        jx: 水平方向（x）的网格单元数量
        jz: 垂直方向（z）的网格单元数量
        perm_h: 水平方向渗透率，m²。
        perm_v: 垂直方向渗透率，m²（模拟层理效应）。
        topo_amp: 地形起伏幅度，m。
        topo_period: 地形起伏的余弦周期参数，m。
        porosity: 储层孔隙度。
        pore_modulus: 孔隙模量，Pa。
        denc: 体积热容，J/(m³·K)。
        temperature: 温度，K。
        p_res: 原始地层压力，Pa。
        p_well: 生产井井底压力，Pa。
        interface_z: 初始气-水界面高度，m（高于它纯气，低于它纯水）。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: 时间步长自适应 CFL 数。
        boundary_x: |x| 超过它视为定压补给边界，m。
        well_radius: 生产井判定半径，m。

    Returns:
        model: 渗流模型对象，包含地形起伏、各向异性渗透率、生产井等
    """
    # 生成初始矩形网格：水平-50~50m，垂直-15~15m
    mesh = create_cube(
        x=np.linspace(-50, 50, jx + 1),
        y=[-0.5, 0.5],
        z=np.linspace(-15, 15, jz + 1)
    )

    # 计算每个面的渗透率（各向异性）：
    # 面法线方向为 x（垂直面）用 perm_v，法线为 z（水平面）用 perm_h
    perms = []
    for face in mesh.faces:
        x0, y0, z0 = face.get_cell(0).pos
        x1, y1, z1 = face.get_cell(1).pos
        if abs(x0 - x1) < 1.0e-3:
            perms.append(perm_v)
        else:
            perms.append(perm_h)

    # 对网格施加地形起伏：z方向按余弦函数变化，模拟背斜构造
    for cell in mesh.cells:
        x, y, z = cell.pos
        dz = math.cos(x * math.pi / topo_period) * topo_amp
        cell.pos = [x, y, z + dz]

    # 使用最近邻插值建立渗透率函数
    points = np.array([face.pos for face in mesh.faces])
    interp = NearestNDInterpolator(points, perms)

    def get_perm(*pos):
        """返回给定位置的各向异性渗透率（通过插值）。"""
        return interp(pos)

    # 在构造高部位（中心附近）设置生产井
    center = mesh.get_nearest_cell(pos=[0, 0, 20]).pos

    def is_prod(*pos):
        """判断给定位置是否为生产井区域。"""
        return point_distance(pos, center) < well_radius

    def porosity_fn(*pos):
        """生产井区域和左右边界设为1e6（大孔隙度作为定压边界），其他区域为背景孔隙度。"""
        return 1e6 if is_prod(*pos) or abs(pos[0]) > boundary_x else porosity

    def pressure(*pos):
        """生产井区域为井底压力，其他区域为原始地层压力。"""
        return p_well if is_prod(*pos) else p_res

    # 定义流体：gas（使用NIST物性的CH4）和 water（定密度1000 kg/m3）
    gas = create_ch4(name='gas')
    wat = FluDef(den=1000.0, vis=1.0e-3, specific_heat=4200, name='wat')

    fludefs = [gas, wat]

    def get_s(*pos):
        """定义初始饱和度：界面以上为纯气，以下为纯水。"""
        if pos[2] > interface_z:
            return {'gas': 1}
        else:
            return {'wat': 1}

    # 创建渗流模型
    model = tfc.create(
        mesh=mesh,
        fludefs=fludefs,
        porosity=porosity_fn,
        pore_modulus=pore_modulus,
        denc=denc,
        temperature=temperature,
        p=pressure,
        s=get_s,
        perm=get_perm,
        dt_min=dt_min, dt_max=dt_max, cfl=cfl,
    )
    return model


def show(model: Seepage, jx, jz, folder=None):
    """
    在界面上显示模型状态，包括压力云图和水饱和度云图。

    Args:
        model: 渗流模型对象
        jx: 水平方向网格单元数量
        jz: 垂直方向网格单元数量
        folder: 保存图片的文件夹路径（若不为None，则保存图片）
    """
    def on_figure(figure):
        figure.suptitle(f'Model when time = {tfc.get_time(model, as_str=True)}')
        layout = AutoFigLayout(figure, 2, 1.3, xlabel='x/m', ylabel='z/m', aspect='equal')
        shape = [jx, jz]
        x = tfc.get_x(model, shape=shape)
        y = tfc.get_z(model, shape=shape)
        p = tfc.get_p(model, shape=shape) / 1e6  # 压力转换为MPa显示
        v = tfc.get_v(model, shape=shape)
        s = tfc.get_v(model, shape=shape, fid=1) / v  # 水饱和度
        args = [add_contourf, x, y]
        layout.add_axes2(*args, p, title='压力 (MPa)', cbar=dict(label='Pressure', shrink=0.5))
        layout.add_axes2(*args, s, title='水饱和度', cbar=dict(label='Saturation', shrink=0.5))

    fname = make_fname(time=tfc.get_time(model) / (3600 * 24), folder=folder, ext='jpg', unit='d')
    plot(on_figure, caption=f'Seepage({model.handle_str})', clear=True, fname=fname, tight_layout=True)


def draw_sketch(options):
    """画出**模型设置示意图**：背斜构造 + 气/水分布 + 顶部生产井.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``topo_amp`` /
            ``interface_z`` / ``p_res`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Polygon

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看开采过程）')
        ax.axis('off')

        amp = float(options['topo_amp'])
        # 区域 x: -50~50, z: -15~15，再叠加余弦起伏
        xs = np.linspace(-50, 50, 200)
        top = 15 + amp * np.cos(xs * np.pi / 50)
        bottom = np.full_like(xs, -15)
        # 气区（上半）：用浅红填充；水区（下半）：浅蓝
        ax.fill_between(xs, -5, top, color='#f6d5d5')
        ax.fill_between(xs, bottom, -5, color='#d5e3f6')
        ax.plot(xs, top, color='gray', lw=1.2)
        ax.plot(xs, bottom, color='gray', lw=1.2)
        ax.plot([-50, 50], [-5, -5], 'k--', lw=0.8)
        ax.text(0, 22, '气', ha='center', va='center', fontsize=11, color='#a03030')
        ax.text(0, -12, '水', ha='center', va='center', fontsize=11, color='#4575b4')
        ax.plot([0], [15 + amp], marker='v', markersize=12, color='#e05555')
        ax.text(0, 15 + amp, f' 生产井\n {float(options["p_well"]) / 1e6:g} MPa',
                ha='left', va='top', fontsize=9, color='#e05555')
        ax.text(-48, 18, f'地层压力 {float(options["p_res"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#555555')
        ax.text(0, -20,
                f'水平 100 m × 垂直 30 m（起伏 ±{amp:g} m）；'
                f'{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-55, 55)
        ax.set_ylim(-26, 34)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出生产压差与井底压力对应的压降幅度.

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_res = float(options['p_res'])
        p_well = float(options['p_well'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_res <= 0 or p_well <= 0:
        return ''
    return (f'生产压差 {abs(p_res - p_well) / 1e6:.2f} MPa'
            f'（地层 {p_res / 1e6:g} MPa，井底 {p_well / 1e6:g} MPa）')


def main(jx=100, jz=30,
         perm_h=1.0e-14, perm_v=1.0e-15,
         topo_amp=15.0, topo_period=50.0,
         porosity=0.3, pore_modulus=100e6, denc=5e6, temperature=285.0,
         p_res=10e6, p_well=3e6, interface_z=0.0,
         dt_min=1.0, dt_max=24 * 3600 * 5.0, cfl=0.1,
         boundary_x=49.0, well_radius=0.1,
         time_days=365.0, folder=None, logger=print):
    """
    主函数：创建气藏模型，求解指定时长的降压开采过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        perm_h: 水平方向渗透率，m²。
        perm_v: 垂直方向渗透率，m²。
        topo_amp: 地形起伏幅度，m。
        topo_period: 地形起伏的余弦周期参数，m。
        porosity: 储层孔隙度。
        pore_modulus: 孔隙模量，Pa。
        denc: 体积热容，J/(m³·K)。
        temperature: 温度，K。
        p_res: 原始地层压力，Pa。
        p_well: 生产井井底压力，Pa。
        interface_z: 初始气-水界面高度，m。
        dt_min: 最小时间步长，s。
        dt_max: 最大时间步长，s。
        cfl: 时间步长自适应 CFL 数。
        boundary_x: 定压补给边界位置，m。
        well_radius: 生产井判定半径，m。
        time_days: 模拟时长，天。
        folder: 输出文件夹路径（若不为None，则保存过程图片）。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=水平网格数; group=网格; range=10~300
        jz: label=垂直网格数; group=网格; range=10~200
        perm_h: label=水平渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        perm_v: label=垂直渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        topo_amp: label=地形起伏幅度; unit=m; group=几何; range=1~50
        topo_period: label=地形周期参数; unit=m; group=几何; range=10~200
        porosity: label=储层孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        temperature: label=温度; unit=K; group=物性; range=250~400
        p_res: label=地层压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        p_well: label=井底压力; unit=Pa; group=压力; style=log; range=1e5~1e8
        interface_z: label=气-水界面; unit=m; group=初始条件; range=-15~15
        dt_min: label=最小步长; unit=s; group=时间推进; style=log; range=1e-3~1e6
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        cfl: label=CFL 数; group=时间推进; range=0.01~2
        boundary_x: label=定压边界位置; unit=m; group=边界; range=10~50
        well_radius: label=生产井半径; unit=m; group=边界; range=0.01~2
        time_days: label=模拟时长; unit=天; group=时间推进; range=1~10000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 3 or jz < 3:
        raise ValueError(f'网格数必须 >= 3，实际 jx={jx}, jz={jz}')
    if perm_h <= 0 or perm_v <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm_h}, {perm_v}')
    if topo_amp <= 0 or topo_period <= 0:
        raise ValueError(f'地形参数必须为正，实际 {topo_amp}, {topo_period}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if p_res <= 0 or p_well <= 0:
        raise ValueError(f'压力必须为正，实际 {p_res}, {p_well}')
    if p_well >= p_res:
        raise ValueError(f'井底压力必须低于地层压力，实际 {p_well} >= {p_res}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')
    if dt_min <= 0 or dt_max <= 0 or dt_min > dt_max:
        raise ValueError(f'步长不合法，实际 {dt_min}, {dt_max}')
    if cfl <= 0:
        raise ValueError(f'CFL 必须为正，实际 {cfl}')
    if not 0.0 < boundary_x < 50.0:
        raise ValueError(f'定压边界位置必须在 (0, 50)，实际 {boundary_x}')

    jx, jz = int(jx), int(jz)
    fig_folder = os.path.join(folder, 'all_figures') if folder is not None else None
    model = create(jx, jz, perm_h=perm_h, perm_v=perm_v,
                   topo_amp=topo_amp, topo_period=topo_period,
                   porosity=porosity, pore_modulus=pore_modulus, denc=denc,
                   temperature=temperature, p_res=p_res, p_well=p_well,
                   interface_z=interface_z, dt_min=dt_min, dt_max=dt_max,
                   cfl=cfl, boundary_x=boundary_x, well_radius=well_radius)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，地层 {p_res / 1e6:g} MPa，井底 '
               f'{p_well / 1e6:g} MPa，模拟 {time_days:g} 天。')

    tfc.solve(
        model,
        folder=folder,
        time_unit='d',
        extra_plot=lambda: show(model, jx, jz, fig_folder),
        time_forward=time_days * 3600 * 24
    )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
