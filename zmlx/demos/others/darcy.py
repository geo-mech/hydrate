# ** desc = '验证达西定律：直立水柱在纯重力驱动下自顶向底渗流，追踪流体运移时间，数值结果与达西定律理论解对比'
# ** highlight = '#999999'
# ** has_option = True
# ** caption = '达西定律验证（重力驱动）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：水柱在重力下自顶向底渗流，底部检测到示踪流体即停止'
#
# 本案例模拟单相流体在纯重力驱动下的垂向渗流过程，用于验证达西定律的正确性。
# 物理问题：充满水的直立柱体，顶部和底部保持高渗透性（模拟开放边界），
# 流体在重力作用下从顶部向底部渗流。通过标记流体注入时间，追踪流体运移时间。
# 理论估算：基于达西定律 Q = dp*k*S/(L*mu)，压差dp由水柱重力产生，
# 模型结果与理论估算一致，验证了达西定律和重力驱动流的正确实现。
# 建模方法：使用tfc框架建立垂向渗流模型，在顶部和底部设置极高的孔隙度
# （模拟开放边界条件），通过追踪流体属性记录运移时间。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：nx / nz（网格）、
# width / height（柱体尺寸）、perm（渗透率）、step_max（最大步数）。

from zmlx import *

# 最大时间步数，超过此值强制停止迭代（模块级常量，保持原有行为）
STEP_MAX = 100000000


def create(nx=10, nz=100, width=1.0, height=1.0,
           porosity=0.2, perm=1.0e-14, p_init=2e6, gravity_z=-10.0):
    """
    创建重力驱动单相渗流模型。

    Args:
        nx: x 方向网格数（点数）。
        nz: z 方向网格数（点数）。
        width: x 方向宽度，m。
        height: z 方向高度，m。
        porosity: 内部孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        gravity_z: 重力加速度 z 分量，m/s²。

    Returns:
        Seepage: 创建好的渗流模型对象
    """
    # 创建细长柱体网格
    mesh = create_cube(
        x=linspace(-width / 2, width / 2, nx), y=[-0.5, 0.5],
        z=linspace(-height / 2, height / 2, nz)
    )
    z_min, z_max = get_pos_range(mesh, 2)

    # 定义孔隙度分布：顶部和底部边界处设为极大值以模拟开放边界
    def porosity_fn(*pos):
        if abs(pos[2] - z_min) < 1.0e-4 or abs(pos[2] - z_max) < 1.0e-4:
            return 1.0e10  # 开放边界：极高的孔隙度
        else:
            return porosity  # 内部正常孔隙度

    model = tfc.create(
        mesh=mesh, cfl=0.5,
        fludefs=[FluDef(name='h2o')],
        porosity=porosity_fn,
        p=p_init, s=1.0,  # 初始压力，完全饱和
        perm=perm,
        gravity=[0, 0, gravity_z]
    )
    # 禁用流体密度更新、粘度更新和温度计算，保持流体物性恒定
    model.add_tag('disable_update_den', 'disable_update_vis', 'disable_ther')

    # 注册一个流体属性键用于存储流体"时间"标记
    key = model.reg_flu_key('time')
    top_ids = []
    btm_ids = []

    # 遍历所有单元，初始化时间标记，并记录顶部和底部单元的ID
    for cell in model.cells:
        assert isinstance(cell, Seepage.Cell)
        cell.get_fluid(0).set_attr(key, 0)  # 初始化时间标记为0
        if abs(cell.z - z_max) < 1.0e-4:
            top_ids.append(cell.index)  # 记录顶部单元的索引
        if abs(cell.z - z_min) < 1.0e-4:
            btm_ids.append(cell.index)  # 记录底部单元的索引

    # 添加迭代步骤回调：在每个迭代步后设置顶部流体的时间标记
    step_iteration.add_setting(
        model, start=0, step=1, stop=999999999, name='set_fluid_time',
        args=['@model', top_ids, btm_ids, key]
    )
    return model


def set_fluid_time(model, top_ids, btm_ids, key):
    """
    在每个迭代步中更新流体的时间标记，并检测流体是否到达底部。

    Args:
        model: 渗流模型对象
        top_ids: 顶部单元的索引列表
        btm_ids: 底部单元的索引列表
        key: 流体时间属性的键
    """
    time = tfc.get_time(model)  # 获取当前模拟时间
    # 更新顶部单元的流体时间标记为当前模拟时间（标识新注入的流体）
    for idx in top_ids:
        model.get_cell(idx).get_fluid(0).set_attr(key, time)
    # 检查底部单元中是否有流体到达（时间标记非零）
    value = 0
    for idx in btm_ids:
        value += model.get_cell(idx).get_fluid(0).get_attr(key)
    # 如果有流体到达底部，则结束计算
    if value > 1.0e-4:
        tfc.set_step(model, STEP_MAX * 2)


def show(model):
    """
    显示当前的流体时间标记分布云图。

    Args:
        model: 渗流模型对象
    """
    title = f'Time = {tfc.get_time(model, as_str=True)}'
    x = as_numpy(model).cells.x
    z = as_numpy(model).cells.z
    # 获取流体的时间标记值，反映流体从顶部注入后经过的时间
    time = as_numpy(model).fluids(0).get_attr(model.get_flu_key('time'))
    tricontourf(
        x, z, time, caption='流体time', title=title)


def draw_sketch(options):
    """画出**模型设置示意图**：直立水柱 + 顶/底开放边界 + 重力.

    Args:
        options: 参数字典（至少含 ``nx`` / ``nz`` / ``perm`` / ``gravity_z``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看示踪流体运移）')
        ax.axis('off')
        ax.add_patch(Rectangle((0.35, 0.05), 0.3, 0.9, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.text(0.5, 0.95, '顶部开放边界', ha='center', va='bottom',
                fontsize=8, color='#4575b4')
        ax.text(0.5, 0.04, '底部开放边界（检测示踪剂）', ha='center',
                va='top', fontsize=8, color='#4575b4')
        ax.annotate('', xy=(0.5, 0.12), xytext=(0.5, 0.85),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 1.6})
        ax.text(0.56, 0.5, f'g = {float(options["gravity_z"]):g} m/s²',
                ha='left', va='center', fontsize=8, color='#e05555')
        ax.text(0.5, -0.02,
                f'{int(options["nx"])} × {int(options["nz"])} 网格；'
                f'K = {float(options["perm"]):g} m²',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.12, 1.05)

    return on_figure


def hint(options):
    """按达西定律估算穿透时间（纯提示，不参与计算）.

    ``Q = Δp·k·S/(L·μ)``，其中 Δp 取水柱重力 ``ρgL``，穿透时间
    ``t = V/Q``（V 为孔隙体积）。

    Args:
        options: 参数字典（至少含 ``width`` / ``height`` / ``porosity`` /
            ``perm`` / ``gravity_z``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        width = float(options['width'])
        height = float(options['height'])
        porosity = float(options['porosity'])
        perm = float(options['perm'])
        g = abs(float(options['gravity_z']))
    except (KeyError, TypeError, ValueError):
        return ''
    if width <= 0 or height <= 0 or porosity <= 0 or perm <= 0 or g <= 0:
        return ''
    # 用水的密度 1000 kg/m³、粘度 1e-3 Pa·s
    q = 1000.0 * g * height * perm * (width * 1.0) / (height * 1.0e-3)
    v = width * height * porosity
    t = v / q
    return (f'达西流量 Q ≈ {q:.2e} m³/s，孔隙体积 ≈ {v:.2g} m³；'
            f'理论穿透时间 ≈ {t:.2e} s（{t / 86400:.2f} 天）')


def main(nx=10, nz=100, width=1.0, height=1.0,
         porosity=0.2, perm=1.0e-14, p_init=2e6, gravity_z=-10.0,
         step_max=STEP_MAX, logger=print):
    """
    主函数：创建并求解重力驱动渗流模型。

    Args:
        nx: x 方向网格数。
        nz: z 方向网格数。
        width: x 方向宽度，m。
        height: z 方向高度，m。
        porosity: 内部孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        gravity_z: 重力加速度 z 分量，m/s²。
        step_max: 最大迭代步数。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        nx: label=x 方向网格数; group=网格; range=3~100
        nz: label=z 方向网格数; group=网格; range=5~500
        width: label=x 方向宽度; unit=m; group=几何; range=0.1~100
        height: label=z 方向高度; unit=m; group=几何; range=0.1~100
        porosity: label=内部孔隙度; group=物性; range=0.01~0.6
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-10
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        gravity_z: label=重力加速度 (z); unit=m/s²; group=物性; range=-100~100
        step_max: label=最大步数; group=求解; range=1~1e9

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if nx < 3 or nz < 5:
        raise ValueError(f'网格数太小，实际 nx={nx}, nz={nz}')
    if width <= 0 or height <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {width}, {height}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0 or p_init <= 0:
        raise ValueError(f'渗透率 / 压力必须为正，实际 {perm}, {p_init}')
    if step_max < 1:
        raise ValueError(f'最大步数必须 >= 1，实际 {step_max}')

    nx, nz = int(nx), int(nz)
    step_max = int(step_max)
    model = create(nx=nx, nz=nz, width=width, height=height,
                   porosity=porosity, perm=perm, p_init=p_init,
                   gravity_z=gravity_z)

    if logger is not None:
        logger(f'{nx} × {nz} 网格（{width:g} × {height:g} m），'
               f'K = {perm:g} m²，最多 {step_max} 步。')

    tfc.solve(model, step_max=step_max,
              extra_plot=lambda: show(model),
              slots={'set_fluid_time': set_fluid_time}
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
