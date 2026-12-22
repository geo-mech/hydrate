# ** desc = '含隔挡层的气体运移成藏：-250~-200m深度设置低渗透隔挡层（毛管压力最大5MPa），模拟气体遇封盖层发生侧向运移和聚集'
# ** highlight = '#d73027'
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
#
# 物理问题描述：
#   本模型模拟在含隔挡层（盖层）的情况下，天然气在浮力作用下运移和聚集的过程。
#   模型为二维垂直剖面，与 gas_mig.py 类似，但在 -250m~-200m 深度处
#   增加了一个低渗透隔挡层（区域为 x:0~200m, z:-250~-200m）。
#   该隔挡层具有高毛管压力（最大 pc_max），可有效阻止CH4向上运移，
#   模拟天然气在遇到封盖层后发生侧向运移和聚集的成藏过程。
#
# 建模技术要点：
#   1. 与 gas_mig.py 相同的温压场、气源区和网格设置
#   2. 通过 get_region_id 识别隔挡层区域（ID=1）和普通区域（ID=0）
#   3. 使用 capillary.add_setting 设置不同区域的毛管压力：
#      - 普通区域：毛管压力为0（无毛管力效应）
#      - 隔挡层区域：毛管压力最大 pc_max（高排驱压力，封堵效果好）
#   4. 在图上用红色矩形标注隔挡层位置

from zmlx import (
    AutoLayout,
    add_contourf,
    capillary,
    create_ch4,
    create_cube,
    create_h2o,
    get_distance,
    gui,
    linspace,
    np,
    plot,
    tfc,
)


def create(jx, jz,
           length=300.0, height=500.0,
           source_x=150.0, source_z=-500.0, source_r=50.0,
           seal_x0=0.0, seal_x1=200.0, seal_z0=-250.0, seal_z1=-200.0,
           pc_max=5.0e6,
           porosity=0.1, source_porosity=1.0, perm=1.0e-14,
           t_surface=300.15, t_grad=0.0443,
           p_surface=15e6, p_grad=1.0e4,
           heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
           dt_max=3600 * 24 * 30.0, gravity=(0, 0, -10),
           time_years=6.0):
    """
    创建含隔挡层的天然气运移成藏模型。

    Args:
        jx: 水平方向（x）的网格单元数量
        jz: 垂直方向（z）的网格单元数量
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        source_x / source_z / source_r: 气源中心与半径。
        seal_x0 / seal_x1 / seal_z0 / seal_z1: 隔挡层范围，m。
        pc_max: 隔挡层的最大毛管压力，Pa。
        porosity: 背景孔隙度。
        source_porosity: 气源区孔隙度。
        perm: 渗透率，m²。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界的体积热容。
        dt_max: 最大时间步长，s。
        gravity: 重力加速度向量，m/s²。
        time_years: 求解设置里的总模拟时长，年。

    Returns:
        model: 渗流模型对象
    """
    # 生成二维垂直剖面网格
    mesh = create_cube(
        x=linspace(0, length, jx + 1),
        y=(-0.5, 0.5),
        z=linspace(-height, 0, jz + 1)
    )

    def get_region_id(x, y, z):
        """定义不同区域的毛管压力曲线ID：隔挡层返回1，其余返回0。"""
        return 1 if seal_x0 <= x <= seal_x1 and seal_z0 <= z <= seal_z1 else 0

    def get_t(x, y, z):
        """定义地温梯度函数。"""
        return t_surface - t_grad * z

    def get_p(x, y, z):
        """定义初始压力场（静水压力梯度）。"""
        return p_surface - p_grad * z

    def is_gas_region(x, y, z):
        """判断气源区。"""
        return get_distance([x, y, z], [source_x, 0, source_z]) < source_r

    def get_s(x, y, z):
        """定义初始饱和度：气源区为纯CH4，其他区域为纯H2O。"""
        if is_gas_region(x, y, z):
            return {'ch4': 1}
        else:
            return {'h2o': 1}

    z0, z1 = mesh.get_pos_range(2)

    def get_denc(x, y, z):
        """上下边界取极大值以使边界温度保持在初值，内部区域为正常值。"""
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return denc_bound
        else:
            return denc

    def get_k(x, y, z):
        """均匀渗透率。"""
        return perm

    def get_porosity(x, y, z):
        """气源区孔隙度更大（充足气源），其余为背景孔隙度。"""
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
        fludefs=[create_ch4(name='ch4'),
                 create_h2o(name='h2o')],
        dt_max=dt_max, gravity=gravity
    )

    # 设置毛管压力：
    #   区域ID=0（普通砂岩）：毛管压力为0（不产生毛管效应）
    #   区域ID=1（隔挡层）：毛管压力从0到 pc_max（高排驱压力，阻止气体通过）
    capillary.add_setting(
        model, fid0='ch4', fid1='h2o', get_idx=get_region_id,
        data=[[[0, 1], [0, 1]],           # 普通区域：毛管压力≈0
              [[0, 1], [0, pc_max]]       # 隔挡层：毛管压力最大 pc_max
              ]
    )

    # 设置求解参数：模拟总时长
    model.set_text(
        key='solve',
        text={'time_max': time_years * 3600 * 24 * 365, }
    )

    return model


def show(model, jx, jz,
         source_x=150.0, source_z=-500.0, source_r=50.0,
         seal_x0=0.0, seal_x1=200.0, seal_z0=-250.0, seal_z1=-200.0):
    """
    在界面上显示模型状态，用红色矩形标注隔挡层位置。

    Args:
        model: 渗流模型对象
        jx: 水平方向网格单元数量
        jz: 垂直方向网格单元数量
        source_x / source_z / source_r: 气源中心与半径（用于画边界）。
        seal_x0 / seal_x1 / seal_z0 / seal_z1: 隔挡层范围，m。
    """
    def on_figure(figure):
        x = tfc.get_x(model, shape=(jx, jz))
        z = tfc.get_z(model, shape=(jx, jz))
        p = tfc.get_p(model, shape=(jx, jz))
        v0 = tfc.get_v(model, fid=0, shape=(jx, jz))
        v1 = tfc.get_v(model, fid=1, shape=(jx, jz))
        v = v0 + v1

        def add_rect(ax):
            """在图上绘制隔挡层边界矩形和气源区半圆。"""
            ax.plot([seal_x0, seal_x1, seal_x1, seal_x0],
                    [seal_z0, seal_z0, seal_z1, seal_z1], color='r', linewidth=1)
            angles = np.linspace(0, np.pi, 100)
            ax.plot(source_x + source_r * np.cos(angles),
                    source_z + source_r * np.sin(angles), 'r--')

        layout = AutoLayout(figure, 3, subplot_aspect_ratio=0.6, aspect='equal', xlabel='x/m', ylabel='z/m')
        ax = layout.add_axes2(add_contourf, x, z,
                              p, cbar=dict(label='p', shrink=0.6), title='pressure', cmap='coolwarm')
        add_rect(ax)

        ax = layout.add_axes2(add_contourf, x, z,
                              v0 / v, cbar=dict(label='s0', shrink=0.6), title='ch4 saturation')
        add_rect(ax)

        ax = layout.add_axes2(add_contourf, x, z,
                              v1 / v, cbar=dict(label='s1', shrink=0.6), title='h2o saturation')
        add_rect(ax)

    plot(on_figure, caption=f'Seepage({model.handle_str})', suptitle=f'时间: {tfc.get_time(model, as_str=True)}',
         tight_layout=True)


def main(jx=60, jz=100,
         length=300.0, height=500.0,
         source_x=150.0, source_z=-500.0, source_r=50.0,
         seal_x0=0.0, seal_x1=200.0, seal_z0=-250.0, seal_z1=-200.0,
         pc_max=5.0e6,
         porosity=0.1, source_porosity=1.0, perm=1.0e-14,
         t_surface=300.15, t_grad=0.0443,
         p_surface=15e6, p_grad=1.0e4,
         heat_cond=2.0, denc=1.0e6, denc_bound=1.0e20,
         dt_max=3600 * 24 * 30.0, time_years=6.0,
         gravity_z=-10.0, logger=print):
    """
    主函数：创建含隔挡层运移模型，求解指定年限的运移成藏过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        source_x / source_z / source_r: 气源中心与半径。
        seal_x0 / seal_x1 / seal_z0 / seal_z1: 隔挡层范围，m。
        pc_max: 隔挡层的最大毛管压力，Pa。
        porosity: 背景孔隙度。
        source_porosity: 气源区孔隙度。
        perm: 渗透率，m²。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 内部体积热容，J/(m³·K)。
        denc_bound: 上下边界的体积热容。
        dt_max: 最大时间步长，s。
        time_years: 模拟时长，年。
        gravity_z: 重力加速度的 z 分量，m/s²（负值向下）。
        logger: 打印函数，传 None 则不打印。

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
    if not 0.0 <= seal_x0 < seal_x1 <= length:
        raise ValueError(f'隔挡层 x 范围不合法，实际 {seal_x0}, {seal_x1}')
    if not -height <= seal_z0 < seal_z1 <= 0:
        raise ValueError(f'隔挡层 z 范围不合法，实际 {seal_z0}, {seal_z1}')
    if pc_max <= 0:
        raise ValueError(f'最大毛管压力必须为正，实际 {pc_max}')
    if not 0.0 < porosity < 1.0 or not 0.0 < source_porosity <= 1.0:
        raise ValueError(f'孔隙度不合法，实际 {porosity}, {source_porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if time_years <= 0 or dt_max <= 0:
        raise ValueError(f'模拟时长 / 最大步长必须为正，实际 {time_years}, {dt_max}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, length=length, height=height,
                   source_x=source_x, source_z=source_z, source_r=source_r,
                   seal_x0=seal_x0, seal_x1=seal_x1,
                   seal_z0=seal_z0, seal_z1=seal_z1, pc_max=pc_max,
                   porosity=porosity, source_porosity=source_porosity,
                   perm=perm, t_surface=t_surface, t_grad=t_grad,
                   p_surface=p_surface, p_grad=p_grad,
                   heat_cond=heat_cond, denc=denc, denc_bound=denc_bound,
                   dt_max=dt_max, gravity=(0, 0, gravity_z),
                   time_years=time_years)

    if logger is not None:
        logger(f'{jx} × {jz} 网格，气源 r = {source_r:g} m，'
               f'隔挡层 z ∈ [{seal_z0:g}, {seal_z1:g}] m，'
               f'最大毛管压力 {pc_max / 1e6:g} MPa，模拟 {time_years:g} 年。')

    tfc.solve(model, extra_plot=lambda: show(
        model, jx, jz, source_x, source_z, source_r,
        seal_x0, seal_x1, seal_z0, seal_z1))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
