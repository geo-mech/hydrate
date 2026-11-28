# ** desc = '气-水重力分异：300m×500m垂直剖面初始CH4与H2O均匀混合(各50%)，100年内气体上浮、水下沉，最终气上水下分层平衡'
# ** highlight = '#d73027'
#
# 物理问题描述：
#   本模型模拟在重力作用下，气-水两相在孔隙介质中的重力分异（分层）过程。
#   模型为二维垂直剖面，区域范围：水平方向0~300m，垂直方向-500m~0m。
#   初始时，CH4和H2O均匀混合（各占50%），由于CH4密度远小于水，
#   在重力作用下CH4逐渐向上运移聚集在顶部，H2O向下运移聚集在底部，
#   最终形成气在上、水在下的重力平衡状态。
#   模拟时间100年，观察气水完全分离的过程。
#
# 建模技术要点：
#   1. 使用 create_cube 生成垂直剖面网格（30x100）
#   2. 初始均匀饱和度：CH4=50%, H2O=50%
#   3. 考虑重力加速度 gravity=(0,0,-10)
#   4. 使用 NIST 物性参数（create_ch4, create_h2o）精确计算密度
#   5. 最大时间步长设为1年，总模拟时长100年

from zmlx import add_axes2, add_contourf, create_ch4, create_cube, create_h2o, gui, np, plot, tfc


def create(jx, jz, s=None,
           length=300.0, height=500.0,
           porosity=0.1, perm=1.0e-15, p_init=10e6, temperature=280.0,
           heat_cond=2.0, denc=1.0e6, dt_max=3600 * 24 * 365.0,
           gravity=(0, 0, -10)):
    """
    创建重力分异模型。

    Args:
        jx: 水平方向（x）的网格单元数量
        jz: 垂直方向（z）的网格单元数量
        s: 初始饱和度分布。若为None，默认CH4和H2O各占50%
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 体积热容，J/(m³·K)。
        dt_max: 最大时间步长，s。
        gravity: 重力加速度向量，m/s²。

    Returns:
        model: 渗流模型对象
    """
    # 生成二维垂直剖面网格
    mesh = create_cube(
        x=np.linspace(0, length, jx + 1),
        y=(-0.5, 0.5),
        z=np.linspace(-height, 0, jz + 1)
    )
    if s is None:
        s = {'ch4': 0.5, 'h2o': 0.5}

    # 创建渗流模型
    model = tfc.create(
        mesh, porosity=porosity, pore_modulus=100e6,
        denc=denc,
        temperature=temperature,
        p=p_init,
        s=s,
        perm=perm,
        heat_cond=heat_cond,
        fludefs=[create_ch4(name='ch4'),
                 create_h2o(name='h2o')],
        dt_max=dt_max,
        gravity=gravity)

    return model


def show(model, jx, jz, caption=None):
    """
    在界面上显示模型状态（压力、CH4饱和度、H2O饱和度）。

    Args:
        model: 渗流模型对象
        jx: 水平方向网格单元数量
        jz: 垂直方向网格单元数量
        caption: 窗口标题
    """
    def on_figure(fig):
        args = [fig, add_contourf, tfc.get_x(model, shape=(jx, jz)), tfc.get_z(model, shape=(jx, jz))]
        p = tfc.get_p(model, shape=(jx, jz))
        v = tfc.get_v(model, shape=(jx, jz))
        s0 = tfc.get_v(model, fid=0, shape=(jx, jz)) / v
        s1 = tfc.get_v(model, fid=1, shape=(jx, jz)) / v
        opts = dict(aspect='equal', xlabel='x/m', ylabel='z/m', nrows=1, ncols=3)
        add_axes2(*args, p, cbar=dict(label='pressure', shrink=0.7), title='pressure', index=1, cmap='coolwarm', **opts)
        add_axes2(*args, s0, cbar=dict(label='ch4 saturation', shrink=0.7), title='ch4 saturation', index=2, **opts)
        add_axes2(*args, s1, cbar=dict(label='h2o saturation', shrink=0.7), title='h2o saturation', index=3, **opts)
        fig.suptitle(f'时间: {tfc.get_time(model, as_str=True)}')

    plot(on_figure, caption=caption, tight_layout=True)


def main(jx=30, jz=100,
         length=300.0, height=500.0,
         porosity=0.1, perm=1.0e-15, p_init=10e6, temperature=280.0,
         heat_cond=2.0, denc=1.0e6,
         s_ch4=0.5, time_years=100.0, dt_max=3600 * 24 * 365.0,
         gravity_z=-10.0, logger=print):
    """
    主函数：创建重力分异模型（初始均匀混合），
    先显示初始状态，然后模拟指定年限的重力分异过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 体积热容，J/(m³·K)。
        s_ch4: 初始 CH4 饱和度（其余为 H2O）。
        time_years: 模拟时长，年。
        dt_max: 最大时间步长，s。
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
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if p_init <= 0 or temperature <= 0:
        raise ValueError(f'压力 / 温度必须为正，实际 {p_init}, {temperature}')
    if heat_cond <= 0 or denc <= 0:
        raise ValueError(f'热传导 / 体积热容必须为正，实际 {heat_cond}, {denc}')
    if not 0.0 <= s_ch4 <= 1.0:
        raise ValueError(f'初始 CH4 饱和度必须在 [0, 1]，实际 {s_ch4}')
    if time_years <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_years}')
    if dt_max <= 0:
        raise ValueError(f'最大步长必须为正，实际 {dt_max}')

    jx, jz = int(jx), int(jz)
    s = {'ch4': s_ch4, 'h2o': 1.0 - s_ch4}
    time_forward = time_years * 3600 * 24 * 365

    model = create(jx, jz, s=s, length=length, height=height,
                   porosity=porosity, perm=perm, p_init=p_init,
                   temperature=temperature, heat_cond=heat_cond, denc=denc,
                   dt_max=dt_max, gravity=(0, 0, gravity_z))

    if logger is not None:
        logger(f'{jx} × {jz} 网格（{length:g} × {height:g} m），'
               f'初始 CH4 {s_ch4:g}，模拟 {time_years:g} 年。')

    show(model, jx, jz, caption='初始状态')
    tfc.solve(model, extra_plot=lambda: show(model, jx, jz, caption='当前状态'),
              time_forward=time_forward
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
