# ** desc = '重力分异（非均匀初始条件）：左半部气富集(80%)、右半部水富集(80%)，模拟重力分异与横向压力梯度共同作用'
# ** highlight = '#d73027'
#
# 物理问题描述：
#   本模型与 gravity.py 类似，模拟重力作用下的气-水重力分异过程，
#   但初始饱和度在水平方向上有非均匀分布：
#     - 左半部分（x<=split_x）：CH4占 s_left，H2O占 1-s_left（气富集区）
#     - 右半部分（x>split_x）：CH4占 s_right，H2O占 1-s_right（水富集区）
#   通过这种非均匀初始分布，可以观察在重力分异和横向压力梯度
#   共同作用下，气水如何重新分布并最终达到重力-毛管平衡状态。
#
# 建模技术要点：
#   1. 复用 gravity.py 中的 create 和 show 函数
#   2. 自定义初始饱和度函数 get_s 实现水平方向非均匀分布
#   3. 其他参数与 gravity.py 保持一致

from zmlx import gui, tfc


def main(jx=30, jz=100,
         length=300.0, height=500.0,
         split_x=150.0, s_left=0.8, s_right=0.2,
         porosity=0.1, perm=1.0e-15, p_init=10e6, temperature=280.0,
         heat_cond=2.0, denc=1.0e6,
         time_years=100.0, dt_max=3600 * 24 * 365.0,
         gravity_z=-10.0, logger=print):
    """
    主函数：创建非均匀初始饱和度的重力分异模型。
    左半部气多水少，右半部水多气少，模拟指定年限的重力分异过程。

    Args:
        jx: 水平方向网格数。
        jz: 垂直方向网格数。
        length: 水平方向长度，m。
        height: 垂直方向高度，m（模型从 -height 到 0）。
        split_x: 左右分界位置，m。
        s_left: 左侧初始 CH4 饱和度（其余为 H2O）。
        s_right: 右侧初始 CH4 饱和度（其余为 H2O）。
        porosity: 孔隙度。
        perm: 渗透率，m²。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        heat_cond: 热传导系数，W/(m·K)。
        denc: 体积热容，J/(m³·K)。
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
    if not 0.0 <= split_x <= length:
        raise ValueError(f'分界位置必须在 [0, length]，实际 {split_x}')
    if not 0.0 <= s_left <= 1.0 or not 0.0 <= s_right <= 1.0:
        raise ValueError(f'两侧 CH4 饱和度必须在 [0, 1]，实际 {s_left}, {s_right}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if perm <= 0 or p_init <= 0 or temperature <= 0:
        raise ValueError('渗透率 / 压力 / 温度必须为正')
    if heat_cond <= 0 or denc <= 0:
        raise ValueError('热传导 / 体积热容必须为正')
    if time_years <= 0 or dt_max <= 0:
        raise ValueError(f'模拟时长 / 最大步长必须为正，实际 {time_years}, {dt_max}')

    jx, jz = int(jx), int(jz)

    def get_s(x, y, z):
        """定义非均匀初始饱和度：左侧 CH4-rich，右侧 H2O-rich。"""
        if x > split_x:
            return {'ch4': s_right, 'h2o': 1.0 - s_right}
        else:
            return {'ch4': s_left, 'h2o': 1.0 - s_left}

    from zmlx.demos.flow_2ph.gravity import create, show

    model = create(jx, jz, s=get_s, length=length, height=height,
                   porosity=porosity, perm=perm, p_init=p_init,
                   temperature=temperature, heat_cond=heat_cond, denc=denc,
                   dt_max=dt_max, gravity=(0, 0, gravity_z))

    if logger is not None:
        logger(f'{jx} × {jz} 网格，分界 x = {split_x:g} m，'
               f'左 CH4 {s_left:g} / 右 CH4 {s_right:g}，模拟 {time_years:g} 年。')

    show(model, jx, jz, caption='初始状态')
    tfc.solve(model, extra_plot=lambda: show(model, jx, jz, caption='当前状态'),
              time_forward=time_years * 3600 * 24 * 365
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
