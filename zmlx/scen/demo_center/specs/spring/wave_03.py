"""spring/wave_03.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '弹簧系统：多源波干涉'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9+/vy7e3f19fOx8e3srK/nZ2WlpaLi4uQfHxsbGxZWVneODjNAABISEi2BgZ+IwABAAABaklEQVR42mNgGIbAtLw9RAC3tMXuFaXhXbun4JKv3grRHPUCu3xcE4zFjlWF9kIEm+MxpjzrE2SeXgGGgjpU7ip0eY4FUAbUkxwb0H0ApXPvQBldqPIsDyA04927BhAWF6or+KAmM929mwBlonpkKYxx9i7cIyg2wJ3ElgB3NrId3ApYQu4BEtsLzmJExGU5koIl2MJeDom9AZsCLgNEPEyAM22vIUQbEGod4My7d+HuZUSYyw13GVJAIVvMzYBkAsIbi+EsLYQCmcMIdgucZYU9DZbCWZ7YFYRjU4AUkkgKCFqB5EieQwh2K/HeJBhQKEFtgCWokaLFF2tkEYxuJOcgp3RSkhwfoURLMNkzbCWQceAOwpn1kDKvA9bMy1CFnv2r0JzMCS1AGKH+YccIu25U7moChZh2A2a46C1AsNmfYAv7ukb8BSlQxVJIEHi9wFWee+5eHhpauXsp7uKe0bWiPUSBYRTQAgAAuaxboW05DzUAAAAASUVORK5CYII='
# ** tip = '填参数后计算：y 轴上多个点源同时激发，看波场如何相互干涉'


import numpy as np


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──

def source_points(n_source=4, source_span=0.3):
    """返回沿 y 轴对称分布的点源坐标列表（示意/建模型共用）."""
    ys = np.linspace(-source_span, source_span, max(int(n_source), 1))
    return [(0.0, float(y)) for y in ys]


OPTIONS = {
    'n_source': dict(label='点源数量', group='初始条件', range=(1, 20)),
    'source_span': dict(label='点源分布范围', unit='m', group='初始条件', range=(0.01, 0.45)),
    'source_r': dict(label='点源半径', unit='m', group='初始条件', range=(0.005, 0.2)),
    'v0': dict(label='初速度', group='初始条件', range=(0, 10)),
    'k': dict(label='弹簧刚度', group='物性', range=(0.001, 1000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 1), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + y 轴上的多个点源.

    Args:
        options: 参数字典（至少含 ``n_source`` / ``source_span`` / ``source_r``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看干涉图样）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        r = float(options['source_r'])
        for cx, cy in source_points(options['n_source'], options['source_span']):
            ax.add_patch(Circle((cx, cy), r, facecolor='#e05555',
                                edgecolor='none'))
        ax.text(0, -0.58, f'{int(options["n_source"])} 个点源，'
                          f'y ∈ ±{float(options["source_span"]):g} m，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出点源间距与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_source`` / ``source_span`` / ``dt`` /
            ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n = int(options['n_source'])
        span = float(options['source_span'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n < 1 or span < 0 or dt <= 0:
        return ''
    spacing = (2 * span / (n - 1)) if n > 1 else 0.0
    return (f'{n} 个点源，相邻间距 {spacing:.3g} m；'
            f'总推进 {dt * n_step:g}（{n_step} × {dt:g}）')
