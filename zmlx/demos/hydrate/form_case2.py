# ** desc = '纵向二维。浮力作用下气体运移、水合物成藏过程模拟（采用均匀的模型）'
# ** highlight = '#00bfff'
"""
物理问题描述：本模型模拟甲烷气体在浮力作用下向上运移并形成水合物的成藏过程。
与form.py不同，本模型采用均匀渗透率场（无高渗通道），
初始气源区位于模型底部（x=150m, z=10m），半径为50m的圆形区域。
建模方法：采用纵向二维模型（x-z平面），均匀渗透率1e-15 m²模拟低渗透地层。
初始气源区孔隙度设为0.5（高于围岩的0.1），模拟气源层的高孔隙特性。
边界条件：四周为封闭边界；上下边界另取极大体积热容（1e20）以固定温度。
关键参数：渗透率均匀1e-15 m²，孔隙度在气源区为0.5/围岩为0.1。
最大模拟时间100年（time_max=100*365*24*3600s）。
"""

from zmlx import Seepage, create_cube, get_distance, gui, hydrate, item, np


def create(jx=150, jz=250,
           length=300.0, height=500.0,
           source_x=150.0, source_z=10.0, source_r=50.0,
           perm=1.0e-15,
           porosity_source=0.5, porosity_matrix=0.1,
           t_surface=300.15, t_grad=0.0443,
           p_surface=16e6, p_grad=1.0e4,
           heat_cond=2.0, dt_max=3600 * 24 * 30):
    """
    创建均匀渗透率的甲烷水合物成藏模型。

    构建一个纵向二维模型，初始气源区位于底部（默认 z=10m），
    渗透率全场均匀（默认 1e-15 m²），气源区孔隙度高于围岩。

    Args:
        jx: x方向网格数。
        jz: z方向网格数。
        length: 模型 x 方向长度，m。
        height: 模型 z 方向高度，m（z 从 0 到 height）。
        source_x / source_z / source_r: 初始气源区中心与半径，m。
        perm: 全场均匀渗透率，m²。
        porosity_source: 气源区孔隙度。
        porosity_matrix: 围岩孔隙度。
        t_surface: 地表温度，K。
        t_grad: 地温梯度，K/m。
        p_surface: 地表压力，Pa。
        p_grad: 静水压力梯度，Pa/m。
        heat_cond: 热传导系数，W/(m·K)。
        dt_max: 最大时间步长，s。

    Returns:
        Seepage: 创建的均匀模型水合物成藏模型对象。

    Modified by DeepSeek, 2026-11-26: 把几何 / 物性 / 温压场 / 步长的常量提到
        签名里，供示例中心的参数界面使用；默认值与改前逐项一致。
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

    def get_k(x, y, z):  # 全场均匀渗透率
        return perm  # 低渗透率，单位m²

    def get_porosity(*pos):  # 非均匀孔隙度：气源区高，围岩低
        return porosity_source if is_gas_region(*pos) else porosity_matrix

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


def show(model: Seepage, jx, jz, caption=None, source_x=150.0, source_z=10.0,
         source_r=50.0):
    """
    显示均匀渗透率水合物成藏模型的可视化结果。

    在模型上叠加显示初始气源区半圆形边界（红色虚线），
    帮助对比气体运移范围与初始气源位置的关系。

    参数:
        model (Seepage): 水合物模型对象。
        jx (int): x方向网格数。
        jz (int): z方向网格数。
        caption (str, optional): 图表标题。
        source_x / source_z / source_r: 初始气源区中心与半径，m。
    """
    assert np is not None
    angles = np.linspace(0, np.pi, 100)
    c1 = item('xy', np.cos(angles) * source_r + source_x,
              np.sin(angles) * source_r + source_z, 'r--')  # 初始气源区边界
    hydrate.show_2d_v2(
        model, dim0=0, dim1=2, shape=[jx, jz], caption=caption, other_items=[c1]
    )


def main(jx=50, jz=100, time_years=100.0,
         perm=1.0e-15, porosity_source=0.5, porosity_matrix=0.1,
         source_r=50.0, dt_max_days=30.0, logger=print):
    """
    主入口函数：创建均匀渗透率模型并求解。

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        time_years: 最长模拟时间，年。
        perm: 全场均匀渗透率，m²。
        porosity_source: 气源区孔隙度。
        porosity_matrix: 围岩孔隙度。
        source_r: 初始气源区半径，m。
        dt_max_days: 最大时间步长，天。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 原来固定的 jx/jz 与若干物性常量改为参数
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

    jx, jz = int(jx), int(jz)
    model = create(jx, jz, perm=perm,
                   porosity_source=porosity_source,
                   porosity_matrix=porosity_matrix, source_r=source_r,
                   dt_max=dt_max_days * 24.0 * 3600.0)
    if logger is not None:
        logger(f'{jx} × {jz} 网格（300 × 500 m）；气源 r = {source_r:g} m，'
               f'渗透率 {perm:.2g} m²，模拟 {time_years:g} 年。')
    hydrate.solve(model=model, extra_plot=lambda: show(model, jx, jz, source_r=source_r),
                  time_max=time_years * 365 * 24 * 3600)  # 最大模拟时间


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
