# ** desc = '瞬态导热（高层API版）：与thermal.py相同中心高温区(380K)扩散问题，改用tfc.create命名参数构建模型，代码更简洁'
# ** highlight = '#fc4e2a'
# ** has_option = True
# ** caption = '瞬态导热（中心热区）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心圆形高温区的热量向四周传导，看温度场演化'
#
# 本案例与 thermal.py 为同一物理问题（二维热传导），但使用高层辅助函数
# tfc.create() 搭建模型，代码更加简洁。
# 物理问题：在 -50m 到 50m 的方形区域内，初始时刻中心有一个半径 30m 的
# 高温区(380K)，周围为低温区(280K)。高温区的热量随时间向四周传导扩散。
# 参数通过 tfc.create 的命名参数传递：denc=体积热容，heat_cond=热导率，
# dt_max=最大时间步长，并通过 texts 参数传入求解器配置。
# 可视化方法：使用图函数 plot() + on_figure 回调方式展示温度场。
#
# 可调参数：
# 全部参数都是 main 的命名参数，默认值只此一份。常用的是：jx / jy（网格点数）、
# t_hot / t_cold（温度）、radius（高温区半径）、heat_cond（热导率）、step_max。

from zmlx import *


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


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心圆形高温区.

    Args:
        options: 参数字典（至少含 ``t_hot`` / ``t_cold`` / ``radius``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.text(-45, 45, f'{float(options["t_cold"]):g} K', ha='left',
                va='top', fontsize=9, color='#4575b4')
        r = float(options['radius'])
        ax.add_patch(Circle((0, 0), r, facecolor='#e05555', edgecolor='none',
                            alpha=0.8))
        ax.text(0, 0, f'{float(options["t_hot"]):g} K', ha='center',
                va='center', fontsize=10, color='white')
        ax.text(0, -57, f'半径 {r:g} m；{int(options["jx"])} × {int(options["jy"])} 网格点',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出热扩散特征时间（纯提示，不参与计算）.

    特征时间按 ``t ≈ r²·ρc/K`` 估算，其中 ``ρc = denc``。

    Args:
        options: 参数字典（至少含 ``radius`` / ``denc`` / ``heat_cond``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        denc = float(options['denc'])
        k = float(options['heat_cond'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or denc <= 0 or k <= 0:
        return ''
    t = r * r * denc / k
    return f'热扩散特征时间 r²·ρc/K ≈ {t:.2e} s（{t / 86400:.2f} 天）'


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
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格点数; group=网格; range=5~300
        jy: label=y 方向网格点数; group=网格; range=5~300
        t_hot: label=高温区温度; unit=K; group=温度; range=250~800
        t_cold: label=外围温度; unit=K; group=温度; range=250~800
        radius: label=高温区半径; unit=m; group=几何; range=1~70
        denc: label=体积热容; unit=J/(m³·K); group=物性; style=log; range=1e5~1e8
        heat_cond: label=热导率; unit=W/(m·K); group=物性; range=0.1~20
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        step_max: label=最大步数; group=时间推进; range=1~100000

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
