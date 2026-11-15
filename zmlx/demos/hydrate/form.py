# ** desc = '纵向二维。浮力作用下气体运移、水合物成藏过程模拟（在模型的中间设置高渗透率的通道）'
# ** highlight = '#00bfff'
# ** has_option = True
# ** caption = '水合物成藏：高渗通道'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：气源在浮力下向上运移，中部高渗通道成为优先通道'
#
# 物理问题描述：本模型模拟甲烷气体（CH4）在浮力作用下向上运移并在适宜条件下
# 形成水合物的成藏过程。模型中心位置（source_x, source_z）存在一个半径为 source_r 的
# 初始气源区，该区域设置为纯CH4气相。模型中部设置了一条高渗透率通道
# （宽 channel_width，渗透率 perm_channel），模拟断裂带或高渗透层对气体运移的优先通道作用。
# 建模方法：采用纵向二维模型（x-z平面），使用hydrate.create()函数建立
# 热-流-化耦合模型。模型考虑抑制剂（盐分）的影响和CH4在水中的溶解。
# 边界条件：四周为封闭边界；上下边界另取极大体积热容（denc_bound）以固定温度。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jz（网格）、
# 气源位置与半径、通道宽度与渗透率、step_max（求解步数）。

from zmlx import *


def create(jx=150, jz=250,
           length=300.0, height=500.0,
           source_x=150.0, source_z=100.0, source_r=50.0,
           channel_x=150.0, channel_width=40.0,
           perm_channel=1.0e-13, perm_matrix=1.0e-15,
           porosity=0.1, denc=1.0e6, denc_bound=1.0e20,
           t_surface=300.15, t_grad=0.0443,
           p_surface=15e6, p_grad=1.0e4,
           heat_cond=2.0):
    """
    创建含高渗透率通道的甲烷水合物成藏模型。

    Args:
        jx: x方向网格数。
        jz: z方向网格数。
        length: 模型 x 方向长度，m。
        height: 模型 z 方向高度，m（z 从 0 到 height）。
        source_x / source_z / source_r: 初始气源区中心与半径。
        channel_x: 高渗通道中心 x 坐标，m。
        channel_width: 高渗通道宽度，m。
        perm_channel: 通道渗透率，m²。
        perm_matrix: 围岩渗透率，m²。
        porosity: 孔隙度。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界的体积热容（固定温度）。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。

    Returns:
        Seepage: 创建的水合物成藏模型对象。
    """
    assert np is not None
    mesh = create_cube(  # 创建矩形网格
        x=np.linspace(0, length, jx + 1),
        y=(-0.5, 0.5),  # y方向厚度为1m
        z=np.linspace(0, height, jz + 1))

    def get_t(x, y, z):  # 初始温度分布（地温梯度）
        return t_surface - t_grad * z

    def get_p(x, y, z):  # 初始压力分布（静水压力）
        return p_surface - p_grad * z

    def is_gas_region(x, y, z):  # 判断是否在初始气源区内
        return get_distance((x, z), (source_x, source_z)) < source_r

    def get_s(*pos):  # 初始饱和度：气源区为纯CH4，其余为纯水
        return {'ch4': 1} if is_gas_region(*pos) else {'h2o': 1}

    z0, z1 = mesh.get_pos_range(2)  # 获取z方向的范围

    def get_denc(x, y, z):  # 体积热容
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return denc_bound  # 上下边界取极大体积热容，固定温度
        else:
            return denc  # 土体体积热容

    def get_k(x, y, z):  # 渗透率分布：中部高渗通道
        if abs(x - channel_x) < channel_width / 2:
            return perm_channel  # 高渗通道（模拟断裂或高渗透层）
        else:
            return perm_matrix  # 围岩低渗透率

    def get_porosity(*pos):  # 均匀孔隙度
        return porosity

    model = hydrate.create(
        has_inh=True,  # 存在抑制剂（盐分）
        has_ch4_in_liq=True,  # CH4可溶解于液相
        gravity=[0, 0, -10],  # 重力加速度
        mesh=mesh,
        porosity=get_porosity,
        pore_modulus=100e6,  # 孔隙体积模量
        denc=get_denc,
        dist=0.1,  # 换热距离 (m)
        temperature=get_t, p=get_p, s=get_s,
        perm=get_k, heat_cond=heat_cond
    )
    return model


def show(model: Seepage, jx, jz, caption=None,
         source_x=150.0, source_z=100.0, source_r=50.0,
         channel_x=150.0, channel_width=40.0, height=500.0):
    """
    显示甲烷水合物成藏模型的可视化结果。

    Args:
        model: 水合物模型对象。
        jx: x方向网格数。
        jz: z方向网格数。
        caption: 图表标题。
        source_x / source_z / source_r: 初始气源区（用于画参考线）。
        channel_x / channel_width: 高渗通道（用于画参考线）。
        height: 模型高度，m（用于画通道参考线）。
    """
    assert np is not None
    angles = np.linspace(0, np.pi * 2, 100)
    c1 = item('xy', np.cos(angles) * source_r + source_x,
              np.sin(angles) * source_r + source_z, 'r--', linewidth=0.5)
    x0 = channel_x - channel_width / 2
    x1 = channel_x + channel_width / 2
    c2 = item('xy', [x0, x0], [height * 0.02, height * 0.98], 'k--', linewidth=0.5)
    c3 = item('xy', [x1, x1], [height * 0.02, height * 0.98], 'k--', linewidth=0.5)
    hydrate.show_2d_v2(
        model, dim0=0, dim1=2, shape=[jx, jz], caption=caption, other_items=[c1, c2, c3]
    )


def draw_sketch(options):
    """画出**模型设置示意图**：纵向剖面 + 气源 + 高渗通道.

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r`` / ``channel_x`` / ``channel_width``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')
        L, H = float(options['length']), float(options['height'])
        ax.add_patch(Rectangle((0, 0), L, H, fill=False, edgecolor='gray', lw=1.2))
        cx = float(options['channel_x'])
        cw = float(options['channel_width'])
        ax.add_patch(Rectangle((cx - cw / 2, 0), cw, H, facecolor='#d9e8f5',
                               edgecolor='#4575b4', lw=1.0, alpha=0.7))
        ax.text(cx, H * 0.04, '高渗通道', ha='center', va='bottom', fontsize=8,
                color='#4575b4')
        ax.add_patch(Circle((float(options['source_x']), float(options['source_z'])),
                            float(options['source_r']), facecolor='#e05555',
                            edgecolor='none', alpha=0.7))
        ax.text(float(options['source_x']), float(options['source_z']), '气源',
                ha='center', va='center', fontsize=9, color='white')
        ax.text(L / 2, -H * 0.04, f'{L:g} m × {H:g} m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-L * 0.05, L * 1.05)
        ax.set_ylim(-H * 0.1, H * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格分辨率与气源/通道尺度对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``jx`` / ``jz`` /
            ``source_r`` / ``channel_width``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        L = float(options['length'])
        H = float(options['height'])
        jx = float(options['jx'])
        jz = float(options['jz'])
        sr = float(options['source_r'])
        cw = float(options['channel_width'])
    except (KeyError, TypeError, ValueError):
        return ''
    if L <= 0 or H <= 0 or jx <= 0 or jz <= 0:
        return ''
    return (f'单元 {L / jx:.2f} × {H / jz:.2f} m；气源半径 {sr:g} m '
            f'≈ {sr / (L / jx):.0f} 个单元；通道宽 {cw:g} m')


def main(jx=150, jz=250,
         length=300.0, height=500.0,
         source_x=150.0, source_z=100.0, source_r=50.0,
         channel_x=150.0, channel_width=40.0,
         perm_channel=1.0e-13, perm_matrix=1.0e-15,
         porosity=0.1, denc=1.0e6, denc_bound=1.0e20,
         t_surface=300.15, t_grad=0.0443,
         p_surface=15e6, p_grad=1.0e4,
         heat_cond=2.0, step_max=10000, logger=print):
    """
    主函数：创建高渗通道模型并执行求解。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        length: 模型 x 方向长度，m。
        height: 模型 z 方向高度，m。
        source_x / source_z / source_r: 初始气源区中心与半径。
        channel_x: 高渗通道中心 x，m。
        channel_width: 高渗通道宽度，m。
        perm_channel: 通道渗透率，m²。
        perm_matrix: 围岩渗透率，m²。
        porosity: 孔隙度。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界体积热容，J/(m³·K)。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        step_max: 最大求解步数。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=20~400
        jz: label=z 方向网格数; group=网格; range=20~600
        length: label=模型长度; unit=m; group=几何; range=10~2000
        height: label=模型高度; unit=m; group=几何; range=10~3000
        source_x: label=气源中心 x; unit=m; group=气源; range=0~2000
        source_z: label=气源中心 z; unit=m; group=气源; range=0~3000
        source_r: label=气源半径; unit=m; group=气源; range=1~500
        channel_x: label=通道中心 x; unit=m; group=通道; range=0~2000
        channel_width: label=通道宽度; unit=m; group=通道; range=1~500
        perm_channel: label=通道渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-11
        perm_matrix: label=围岩渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-11
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e4~1e8
        denc_bound: label=边界体积热容; unit=J/(m³·K); group=物性; style=log; range=1e6~1e24
        t_surface: label=地表温度; unit=K; group=温压场; range=250~350
        t_grad: label=地温梯度; unit=K/m; group=温压场; range=0~0.2
        p_surface: label=地表压力; unit=Pa; group=温压场; style=log; range=1e5~1e8
        p_grad: label=静水压力梯度; unit=Pa/m; group=温压场; range=1000~20000
        heat_cond: label=热传导系数; unit=W/(m·K); group=物性; range=0.1~10
        step_max: label=最大步数; group=求解; range=1~100000

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jz < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jz={jz}')
    if length <= 0 or height <= 0:
        raise ValueError(f'几何尺寸必须为正，实际 {length}, {height}')
    if source_r <= 0 or channel_width <= 0:
        raise ValueError(f'气源半径 / 通道宽度必须为正，实际 {source_r}, {channel_width}')
    if perm_channel <= 0 or perm_matrix <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm_channel}, {perm_matrix}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if step_max < 1:
        raise ValueError(f'最大步数必须 >= 1，实际 {step_max}')

    jx, jz = int(jx), int(jz)
    step_max = int(step_max)
    model = create(jx, jz, length=length, height=height,
                   source_x=source_x, source_z=source_z, source_r=source_r,
                   channel_x=channel_x, channel_width=channel_width,
                   perm_channel=perm_channel, perm_matrix=perm_matrix,
                   porosity=porosity, denc=denc, denc_bound=denc_bound,
                   t_surface=t_surface, t_grad=t_grad,
                   p_surface=p_surface, p_grad=p_grad, heat_cond=heat_cond)

    if logger is not None:
        logger(f'{jx} × {jz} 网格（{length:g} × {height:g} m），'
               f'气源 r = {source_r:g} m，通道宽 {channel_width:g} m，'
               f'最多 {step_max} 步。')

    hydrate.solve(model=model, extra_plot=lambda: show(
        model, jx, jz, source_x=source_x, source_z=source_z, source_r=source_r,
        channel_x=channel_x, channel_width=channel_width, height=height),
        step_max=step_max)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
