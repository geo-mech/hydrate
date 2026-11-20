"""flow_1ph/two_cells.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '两控制体渗流：显式 vs 隐式'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////7///x8favlbBnXV0HOpIAMpYALpMALZPeBQXbAADaAADTAADOAAAAD4EAAXcCk1rdAAAAaklEQVR42mNgGAWjgJaASQGrMLMxCBgAWSwOcK4hkgLduyBwAKaA7z8IfEJSoLMKCFZPgClgbUsDgkfIJuwGgj1wBWzPOjo62j7hU1BeXl42qmBUAdEK0FMU4TRJKFUTzBcEc9YoGAV0AwDyussNG4zokwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：两控制体单相渗流，对比显式格式与隐式求解的稳定性'


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──

def _rectangle(x, y, width, height, color):
    """造一个示意图里的方块（表示一个控制体）.

    Args:
        x: 左下角横坐标（示意图用的是 0~1 的相对坐标）。
        y: 左下角纵坐标。
        width: 宽度。
        height: 高度。
        color: 填充色。

    Returns:
        matplotlib.patches.Rectangle: 可直接 ``ax.add_patch``。
    """
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), width, height, facecolor=color, edgecolor='none')


OPTIONS = {
    'dt': dict(label='时间步长 dt', unit='s', group='时间推进'),
    'n_step': dict(label='迭代步数', group='时间推进'),
    'p0': dict(label='单元0 初始压力', unit='Pa', group='模型参数'),
    'p1': dict(label='单元1 初始压力', unit='Pa', group='模型参数'),
    'v': dict(label='单元体积', unit='m³', group='模型参数'),
    'dv_ratio': dict(label='孔隙刚度系数', group='模型参数'),
    'vis': dict(label='流体粘性', unit='Pa·s', group='流体与界面'),
    'perm': dict(label='界面渗透率', unit='m²', group='流体与界面'),
    'area': dict(label='界面面积', unit='m²', group='流体与界面'),
    'dist': dict(label='界面距离', unit='m', group='流体与界面'),
    'explicit': dict(label='显式格式', group='求解格式'),
    'time_scale': dict(hide=True),
    'time_unit': dict(hide=True),
    'press_scale': dict(hide=True),
    'press_unit': dict(hide=True),
    'color0': dict(hide=True),
    'color1': dict(hide=True),
}


def draw_sketch(options):
    """画出**模型设置示意图**：两个控制体 + 中间的流通界面.

    只画模型长什么样（单元初压、界面参数），**不做任何计算** —— 参数界面打开时
    调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1`` / ``v`` / ``perm`` / ``area`` /
            ``dist``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力演化）')
        ax.axis('off')

        # 两个控制体：方块 + 初压标注
        for x, label, pre, color in ((0.15, 'cell 0', options['p0'], '#e05555'),
                                     (0.65, 'cell 1', options['p1'], '#4575b4')):
            ax.add_patch(_rectangle(x, 0.3, 0.2, 0.4, color))
            ax.text(x + 0.1, 0.5, f'{label}\np = {pre / 1e6:g} MPa',
                    ha='center', va='center', color='white')
            # ⚠️ 用 mathtext 写上标：中文默认字体（SimHei）没有 ³ / ² 字形
            ax.text(x + 0.1, 0.24,
                    f'v = {options["v"]:g} ' + r'$\mathrm{m^3}$',
                    ha='center', va='top')

        # 中间的界面：一条竖线 + 参数标注
        ax.plot([0.5, 0.5], [0.3, 0.7], color='gray', lw=3)
        ax.annotate(f'K = {options["perm"]:g} ' + r'$\mathrm{m^2}$' + '\n'
                    f'A = {options["area"]:g} ' + r'$\mathrm{m^2}$' + '\n'
                    f'L = {options["dist"]:g} m',
                    xy=(0.5, 0.7), xytext=(0.5, 0.85),
                    ha='center', va='bottom', fontsize=9,
                    arrowprops={'arrowstyle': '->', 'color': 'gray'})

        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """按当前参数给出**临界步长**的量级提示（纯提示，不参与计算）.

    显式格式的稳定上限是 ``k*vis/cond``，其中孔隙刚度 ``k = dv_ratio*v/1e6``、
    传导系数 ``cond = area*perm/dist``。``dt`` 小于它时曲线单调收敛，接近它开始振荡，
    超过它振幅放大直至体积变负。

    ⚠️ **隐式模式下没有这个限制**（``model.iterate`` 解方程，任何步长都稳定），
    所以改用复选框状态决定提示措辞。

    Args:
        options: 参数字典（至少含 ``dt`` / ``dv_ratio`` / ``v`` / ``area`` / ``perm`` /
            ``dist`` / ``vis`` / ``explicit``）。

    Returns:
        str: 一行提示；参数不合法（刚度 / 传导系数 / 粘性非正）时返回空串。
    """
    k = options['dv_ratio'] * options['v'] / 1e6
    cond = options['area'] * options['perm'] / options['dist'] \
        if options['dist'] > 0 else 0.0
    if k <= 0 or cond <= 0 or options['vis'] <= 0:
        return ''
    critical = k * options['vis'] / cond
    if not options['explicit']:
        return (f'隐式求解（zmlx model.iterate）：任何 dt 都稳定，'
                f'（仅供参考：显式临界步长约 {critical:g} s）')
    omega = options['dt'] / critical
    return (f'临界步长约 {critical:g} s'
            f'（dt = {options["dt"]:g} s，ω ≈ {omega:.3g}）')
