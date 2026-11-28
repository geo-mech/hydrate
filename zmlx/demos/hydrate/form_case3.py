# ** desc = '纵向二维。浮力作用下气体运移、水合物成藏过程模拟（在模型的顶部设置盖层）'
# ** highlight = '#00bfff'
"""
物理问题描述：本模型模拟甲烷气体在浮力作用下向上运移并被盖层（caprock）阻挡
后在盖层下方形成水合物藏的过程。初始气源区位于底部（x=150m, z=10m），
半径为50m的圆形区域。模型顶部设置了由余弦曲线定义的盖层边界，盖层以上渗透率为0
（完全封闭），模拟天然盖层的封堵作用。
建模方法：采用纵向二维模型（x-z平面），盖层边界由余弦函数定义：
z = cos((x-150)*pi*0.5/150) * 80 + 350。盖层以下渗透率1e-15 m²，
盖层以上渗透率为0（完全不渗透），模拟致密盖层对气体运移的阻挡作用。
气源区孔隙度0.5，围岩孔隙度0.1。
关键参数：最大模拟时间100年，时间步长限制为30天。
"""

from zmlx import Seepage, create_cube, get_distance, gui, hydrate, item, np


def create(jx=150, jz=250,
           length=300.0, height=500.0,
           source_x=150.0, source_z=10.0, source_r=50.0,
           perm=1.0e-15,
           porosity_source=0.5, porosity_matrix=0.1,
           t_surface=300.15, t_grad=0.0443,
           p_surface=16e6, p_grad=1.0e4,
           cap_amp=80.0, cap_z=350.0,
           heat_cond=2.0, dt_max=3600 * 24 * 30):
    """
    创建含余弦盖层（caprock）的甲烷水合物成藏模型。

    构建一个纵向二维模型，初始气源区位于底部（默认 z=10m），
    模型顶部设置了由余弦曲线定义的完全封闭盖层，
    研究气体被盖层阻挡后在盖层下方形成水合物藏的动态过程。

    盖层定义：z = cos((x - length/2) * pi * 0.5 / (length/2)) * cap_amp + cap_z
    即盖层高度在x方向呈拱形变化，中央最高、两端最低（默认 300 m 宽时
    等价于 z = cos((x-150)*pi*0.5/150) * 80 + 350）。

    Args:
        jx: x方向网格数。
        jz: z方向网格数。
        length: 模型 x 方向长度，m。
        height: 模型 z 方向高度，m（z 从 0 到 height）。
        source_x / source_z / source_r: 初始气源区中心与半径，m。
        perm: 盖层以下地层的渗透率，m²。
        porosity_source: 气源区孔隙度。
        porosity_matrix: 围岩孔隙度。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        cap_amp: 盖层余弦曲线的振幅，m。
        cap_z: 盖层余弦曲线的基准高度，m。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage: 创建的含盖层水合物成藏模型对象。

    Modified by DeepSeek, 2026-11-26: 把几何 / 物性 / 温压场 / 盖层形状 / 步长的
        常量提到签名里，供示例中心的参数界面使用；默认值与改前逐项一致。
    """
    assert np is not None
    mesh = create_cube(  # 创建矩形网格，模型范围：x=0~length, z=0~height
        x=np.linspace(0, length, jx + 1),
        y=(-0.5, 0.5),
        z=np.linspace(0, height, jz + 1))

    def get_t(x, y, z):  # 初始温度：按地温梯度计算
        return t_surface - t_grad * z

    def get_p(x, y, z):  # 初始压力：静水压力分布
        return p_surface - p_grad * z

    def is_gas_region(x, y, z):  # 判断是否在初始气源区内
        return get_distance((x, z), (source_x, source_z)) < source_r  # 圆形区域

    def get_s(*pos):  # 初始饱和度：气源区为纯CH4，其余为纯水
        return {'ch4': 1} if is_gas_region(*pos) else {'h2o': 1}

    z0, z1 = mesh.get_pos_range(2)  # 获取z方向范围

    def get_denc(x, y, z):  # 体积热容，单位J/(m^3*K)
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return 1.0e20  # 边界取极大体积热容，使边界温度保持在初值
        else:
            return 1.0e6

    def get_porosity(*pos):  # 非均匀孔隙度
        return porosity_source if is_gas_region(*pos) else porosity_matrix

    def get_k(x, y, z):  # 渗透率分布：余弦盖层以上为0（不渗透）
        if z < np.cos((x - length / 2) * np.pi * 0.5 / (length / 2)) * cap_amp + cap_z:
            return perm  # 盖层以下：低渗透率
        else:
            return 0.0  # 盖层以上：完全不渗透（caprock封闭）

    model = hydrate.create(
        has_inh=True,  # 存在抑制剂（盐分）
        has_ch4_in_liq=True,  # CH4可溶于液相
        gravity=[0, 0, -10],  # 重力加速度，单位m/s²
        mesh=mesh,
        porosity=get_porosity,
        pore_modulus=100e6,  # 孔隙体积模量，单位Pa
        denc=get_denc,
        dist=0.1,
        temperature=get_t, p=get_p, s=get_s,
        perm=get_k, heat_cond=heat_cond, dt_max=dt_max  # 最大时间步长
    )
    return model


def show(model: Seepage, jx, jz, caption=None, length=300.0,
         source_x=150.0, source_z=10.0, source_r=50.0,
         cap_amp=80.0, cap_z=350.0):
    """
    显示含盖层水合物成藏模型的可视化结果。

    在模型上叠加显示初始气源区半圆形边界（红色虚线）
    和余弦盖层曲线（黑色虚线），直观展示盖层对气体运移的阻挡效果。

    参数:
        model (Seepage): 水合物模型对象。
        jx (int): x方向网格数。
        jz (int): z方向网格数。
        caption (str, optional): 图表标题。
        length: 模型 x 方向长度，m。
        source_x / source_z / source_r: 初始气源区中心与半径，m。
        cap_amp / cap_z: 盖层余弦曲线的振幅与基准高度，m。
    """
    assert np is not None
    angles = np.linspace(0, np.pi, 100)
    c1 = item('xy', np.cos(angles) * source_r + source_x,
              np.sin(angles) * source_r + source_z, 'r--')  # 初始气源区边界
    vx = np.linspace(length / 30.0, length * 29.0 / 30.0, 100)
    vy = np.cos((vx - length / 2) * np.pi * 0.5 / (length / 2)) * cap_amp + cap_z  # 余弦盖层曲线
    c2 = item('xy', vx, vy, 'k--')  # 盖层边界
    hydrate.show_2d_v2(
        model, dim0=0, dim1=2, shape=[jx, jz], caption=caption, other_items=[c1, c2]
    )


def main(jx=50, jz=100, time_years=100.0,
         perm=1.0e-15, porosity_source=0.5, porosity_matrix=0.1,
         source_r=50.0, cap_amp=80.0, cap_z=350.0,
         dt_max_days=30.0, logger=print):
    """
    form_case3.py 的主入口函数：创建含余弦盖层模型并求解。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        time_years: 最长模拟时间，年。
        perm: 盖层以下地层的渗透率，m²。
        porosity_source: 气源区孔隙度。
        porosity_matrix: 围岩孔隙度。
        source_r: 初始气源区半径，m。
        cap_amp: 盖层余弦曲线的振幅，m。
        cap_z: 盖层余弦曲线的基准高度，m。
        dt_max_days: 最大时间步长，天。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 原来固定的 jx/jz 与若干物性 / 盖层常量改为参数
        （默认仍是 50 / 100 与改前的取值），并补 logger 约定。
    """
    if int(jx) < 2 or int(jz) < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jz={jz}')
    if time_years <= 0:
        raise ValueError(f'模拟时间必须为正，实际 {time_years}')
    if perm <= 0:
        raise ValueError(f'渗透率必须为正，实际 {perm}')
    if not 0.0 < porosity_source < 1.0 or not 0.0 < porosity_matrix < 1.0:
        raise ValueError(
            f'孔隙度必须在 (0, 1)，实际 {porosity_source}, {porosity_matrix}')
    if source_r <= 0 or dt_max_days <= 0:
        raise ValueError(f'气源半径 / 步长必须为正，实际 {source_r}, {dt_max_days}')
    if cap_amp <= 0 or cap_z <= 0:
        raise ValueError(f'盖层振幅 / 基准高度必须为正，实际 {cap_amp}, {cap_z}')

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, perm=perm,
                   porosity_source=porosity_source,
                   porosity_matrix=porosity_matrix, source_r=source_r,
                   cap_amp=cap_amp, cap_z=cap_z,
                   dt_max=dt_max_days * 24.0 * 3600.0)
    if logger is not None:
        logger(f'{jx} × {jz} 网格（300 × 500 m）；气源 r = {source_r:g} m，'
               f'盖层 {cap_amp:g} m 振幅 / 基准 {cap_z:g} m，模拟 {time_years:g} 年。')
    hydrate.solve(
        model=model,
        extra_plot=lambda: show(model, jx, jz, source_r=source_r,
                                cap_amp=cap_amp, cap_z=cap_z),
        time_max=time_years * 365 * 24 * 3600)  # 最大模拟时间


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
