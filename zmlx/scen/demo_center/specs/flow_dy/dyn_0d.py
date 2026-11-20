"""flow_dy/dyn_0d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '两单元惯性震荡（0D）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////HscSag6goYrAgXK0fW6sdWqsNTqXjOTnjMjLjMTHcCgrbBweIHh4wNT4ELYIKvuJRAAAAZ0lEQVR42mNgGAWjgJaAUQCrqCAYgOT4HsC5gggFPGdA4PRBqAL27/9B4DtCAXcHGGyEKmAuNgaBYiQFs1YBwQqYCcwlaUCQiqxgJgiMKhhVQKwCgimKUJokmKoJ5guCOWsUjAL6AQBX08oBfs+ofAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：两个单元 + 一个连接面，看压力差与惯性驱动的往复震荡'


OPTIONS = {
    'p0': dict(label='单元0 初始压力', group='初始条件'),
    'p1': dict(label='单元1 初始压力', group='初始条件'),
    'v': dict(label='单元参考体积', group='孔隙', range=(0.01, 1000)),
    'dv': dict(label='体积变化量', group='孔隙', range=(1e-06, 10)),
    'cond': dict(label='传导系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    'k': dict(label='弹性系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    's': dict(label='惯性系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 10), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：两个控制体 + 中间的连接面.

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1`` / ``cond`` / ``k`` / ``s``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看震荡曲线）')
        ax.axis('off')
        for x, label, p, color in ((0.12, 'cell 0', options['p0'], '#e05555'),
                                   (0.62, 'cell 1', options['p1'], '#4575b4')):
            ax.add_patch(Rectangle((x, 0.3), 0.24, 0.4, facecolor=color,
                                   edgecolor='none', alpha=0.8))
            ax.text(x + 0.12, 0.5, f'{label}\np = {float(p):g}',
                    ha='center', va='center', color='white', fontsize=10)
        ax.plot([0.5, 0.5], [0.3, 0.7], color='gray', lw=4)
        ax.text(0.5, 0.78,
                f'cond = {float(options["cond"]):g}\n'
                f'k = {float(options["k"]):g}，s = {float(options["s"]):g}',
                ha='center', va='bottom', fontsize=9)
        ax.text(0.5, 0.16, f'dt = {float(options["dt"]):g}，'
                           f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """给出两单元的初始压差（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``p0`` / ``p1``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p0 = float(options['p0'])
        p1 = float(options['p1'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'初始压差 |p1 - p0| = {abs(p1 - p0):g}；'
            f'总模拟时间 {float(options["dt"]) * int(options["n_step"]):g}')
