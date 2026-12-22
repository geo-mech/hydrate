# ** desc = '瞬态导热（高层API版）：与thermal.py相同中心高温区(380K)扩散问题，改用tfc.create命名参数构建模型，代码更简洁'
# ** highlight = '#fc4e2a'
# ** style = "可统一写法：用 tfc.get_t 替代 get_ca(model.get_cell_key('temperature'))"
#
# 本案例与 thermal.py 为同一物理问题（二维热传导），但使用高层辅助函数
# tfc.create() 搭建模型，代码更加简洁。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻中心有一个半径 30m 的
# 高温区(380K)，周围为低温区(280K)。高温区的热量随时间向四周传导扩散。
# 参数通过 tfc.create 的命名参数传递：denc=体积热容，heat_cond=热导率，
# dt_max=最大时间步长，并通过 texts 参数传入求解器配置。
# 可视化方法：使用图函数 plot() + on_figure 回调方式展示温度场。

from zmlx import (
    Seepage,
    add_axes2,
    add_tricontourf,
    create_cube,
    gui,
    np,
    plot,
    point_distance,
    tfc,
)


def create(jx=50, jy=50,
           t_hot=380.0, t_cold=280.0, radius=30.0,
           denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, step_max=500):
    """
    创建热传导模型（使用高层 API）。

    Args:
        jx: x 方向的网格点数（linspace 的样本数）。
        jy: y 方向的网格点数。
        t_hot: 中心高温区的温度，K。
        t_cold: 外围低温区的温度，K。
        radius: 中心高温区半径，m。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        step_max: 最大求解步数。

    Returns:
        Seepage: 构建完成的模型对象
    """
    def temperature(*pos):
        """初始温度：中心半径 radius 内 t_hot，其余 t_cold。"""
        return t_hot if point_distance(pos, (0, 0, 0)) < radius else t_cold

    return tfc.create(
        mesh=create_cube(
            np.linspace(-50, 50, jx),  # x方向网格点数
            np.linspace(-50, 50, jy),  # y方向网格点数
            (-0.5, 0.5)),              # z方向仅1层（2D问题）
        temperature=temperature,
        denc=denc,
        heat_cond=heat_cond,
        dt_max=dt_max,
        texts={'solve': {'step_max': step_max, }}
    )


def show(model: Seepage):
    """
    显示当前温度场。

    Args:
        model: Seepage 模型对象
    """
    def on_figure(fig):
        add_axes2(fig, add_tricontourf, tfc.get_x(model), tfc.get_y(model),
                  tfc.get_ca(model, model.get_cell_key('temperature')),
                  title='temperature',
                  xlabel='x (m)', ylabel='y (m)', aspect='equal',
                  cbar={'label': 'temperature (K)'}, cmap='coolwarm',
                  )

    plot(on_figure, clear=True, caption='模型状态')


def main(jx=50, jy=50,
         t_hot=380.0, t_cold=280.0, radius=30.0,
         denc=1.0e6, heat_cond=1.0, dt_max=1.0e6, step_max=500,
         logger=print):
    """
    主函数：创建模型并启动求解。

    Args:
        jx: x 方向网格点数。
        jy: y 方向网格点数。
        t_hot: 中心高温区温度，K。
        t_cold: 外围低温区温度，K。
        radius: 中心高温区半径，m。
        denc: 体积热容，J/(m³·K)。
        heat_cond: 热导率，W/(m·K)。
        dt_max: 最大时间步长，s。
        step_max: 最大求解步数。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格点数必须 >= 2，实际 jx={jx}, jy={jy}')
    if t_hot <= 0 or t_cold <= 0:
        raise ValueError(f'温度必须为正，实际 {t_hot}, {t_cold}')
    if radius <= 0:
        raise ValueError(f'高温区半径必须为正，实际 {radius}')
    if denc <= 0 or heat_cond <= 0:
        raise ValueError(f'体积热容 / 热导率必须为正，实际 {denc}, {heat_cond}')
    if dt_max <= 0 or step_max < 1:
        raise ValueError(f'步长 / 步数不合法，实际 {dt_max}, {step_max}')

    jx, jy = int(jx), int(jy)
    step_max = int(step_max)

    model = create(jx, jy, t_hot=t_hot, t_cold=t_cold, radius=radius,
                   denc=denc, heat_cond=heat_cond, dt_max=dt_max,
                   step_max=step_max)

    if logger is not None:
        logger(f'{jx} × {jy} 网格点，中心 {t_hot:g} K / 外围 {t_cold:g} K，'
               f'半径 {radius:g} m，最多 {step_max} 步。')

    tfc.solve(model, extra_plot=lambda: show(model))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
