"""flow_1ph/pressure_blocks.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '隐式：稳定 ≠ 准确'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////2///37e/+xsbQ5/l8tuT3h4bzY19fj8gtcLrmJibYAADMAADDAAAAJZAAAG8ow0T9AAAAtElEQVR42mNgGAWjYBiCSNepHZKNUzxdJ3ZItk61Misq50pebKVeVG6evAys4H3kz//+T37Mj/zy3//lz9rVh/fYLLtea314d82yW2AF8yN/vPN/8rU/4uM7vxdfa6o27dYuO5ajvWl3dvEpFAWRX975v/hRC1SgA1GQg1VBzaiCQaAAHJvYFMDSQycsPZyxhaSHWmh6EGF0cGFxcABTjo7MTAbGzAoGQMqIWcFoNL+NghEJANf4OtjKAlerAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：同一初始台阶，小步长 / 大步长各隐式推进 10 步，对比「都稳定」与「大步长糊了」'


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

    Created by DeepSeek, 2026-11-15.
    """
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), width, height, facecolor=color, edgecolor='none')


OPTIONS = {
    'n_cell': dict(label='单元数', group='模型参数', range=(2, 200)),
    'p_left': dict(label='前半初始压力', unit='Pa', group='模型参数'),
    'p_right': dict(label='后半初始压力', unit='Pa', group='模型参数'),
    'n_step': dict(label='每组迭代步数', group='时间推进', range=(1, 100)),
    'dt_small': dict(label='小步长 dt', unit='s', group='时间推进', range=(1000.0, 100000000.0), style='log'),
    'dt_large': dict(label='大步长 dt', unit='s', group='时间推进', range=(1000.0, 100000000.0), style='log'),
    'v': dict(label='单元体积', unit='m³', group='模型参数'),
    'dv_ratio': dict(label='孔隙刚度系数', group='模型参数'),
    'vis': dict(label='流体粘性', unit='Pa·s', group='流体与界面'),
    'perm': dict(label='渗透率', unit='m²', group='流体与界面', range=(1e-18, 1e-12), style='log'),
    'area': dict(label='横截面积', unit='m²', group='流体与界面'),
    'dist': dict(label='单元间距', unit='m', group='流体与界面'),
    'press_scale': dict(hide=True),
    'press_unit': dict(hide=True),
    'cmap_name': dict(hide=True),
}


def draw_sketch(options):
    """画出模型示意图：一条由 ``n_cell`` 个控制体组成的链，前后两段初压不同.

    只画模型长什么样，**不做任何计算** —— 参数界面打开时调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``p_left`` / ``p_right`` /
            ``v`` / ``perm`` / ``area`` / ``dist`` / ``dt_small`` /
            ``dt_large`` / ``n_step``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    Created by DeepSeek, 2026-11-15.
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看两组压力演化）')
        ax.axis('off')

        n = max(int(options['n_cell']), 1)
        n_left = n // 2
        scale = options.get('press_scale', 1e6)
        unit = options.get('press_unit', 'MPa')
        x0, x1 = 0.04, 0.96
        width = (x1 - x0) / n
        for i in range(n):
            color = '#4575b4' if i < n_left else '#e05555'
            ax.add_patch(_rectangle(x0 + i * width + width * 0.1,
                                    0.35, width * 0.8, 0.3, color))

        # 两段的初压标注（标在各自半段的上方）
        ax.text(x0 + n_left * width / 2, 0.74,
                f'前 {n_left} 个\np = {options["p_left"] / scale:g} {unit}',
                ha='center', va='center', color='#4575b4')
        ax.text(x0 + (n_left + n) * width / 2, 0.74,
                f'后 {n - n_left} 个\np = {options["p_right"] / scale:g} {unit}',
                ha='center', va='center', color='#e05555')

        ax.text(0.5, 0.16,
                f'共 {n} 个单元；v = {options["v"]:g} m³/单元；'
                f'K = {options["perm"]:g} m²，A = {options["area"]:g} m²，'
                f'L = {options["dist"]:g} m\n'
                f'隐式推进：小步长 dt = {options["dt_small"]:g} s，'
                f'大步长 dt = {options["dt_large"]:g} s，各 {options["n_step"]} 步',
                ha='center', va='center', fontsize=9)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """按当前参数给出最终平均压力与两组的每步特征扩散数（纯提示）.

    Args:
        options: 参数字典（至少含 ``p_left`` / ``p_right`` / ``n_cell`` /
            ``v`` / ``dv_ratio`` / ``vis`` / ``perm`` / ``area`` / ``dist`` /
            ``dt_small`` / ``dt_large``）。

    Returns:
        str: 一行提示；参数不合法（体积 / 刚度 / 粘性 / 传导系数非正）时返回空串。

    Created by DeepSeek, 2026-11-15.
    """
    n = int(options['n_cell'])
    v = options['v']
    dv_ratio = options['dv_ratio']
    vis = options['vis']
    perm = options['perm']
    area = options['area']
    dist = options['dist']
    dt_small = options['dt_small']
    dt_large = options['dt_large']
    if min(v, dv_ratio, vis, perm, area, dist, dt_small, dt_large) <= 0:
        return ''
    scale = options.get('press_scale', 1e6)
    unit = options.get('press_unit', 'MPa')
    n_left = n // 2
    p_mean = (options['p_left'] * n_left
              + options['p_right'] * (n - n_left)) / max(n, 1)
    k = dv_ratio * v / 1e6
    cond = area * perm / dist
    d_small = cond / (k * vis) * dt_small
    d_large = cond / (k * vis) * dt_large
    return (f'隐式格式：两个 dt 都稳定；每步特征扩散数 D·dt ≈ '
            f'{d_small:.3g}（小）/ {d_large:.3g}（大），'
            f'最终平均压力 = {p_mean / scale:.3g} {unit}')
