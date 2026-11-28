"""mech/membrane_2d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '二维鼓面与双源干涉'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////3+///98fDw0M7rwb6sw+GpweDIoqsAO5YAOZaYAwIAJYoAFoQAFoEACnszz378AAABHklEQVR42u2VQWrDMBBFvyMNBNIWlyb30CLaT7C9V5B0hXbZfVc9RSGr7Fq6C5RCwXfoDUqvUtlRoLWsA6T4g2a+4KHxaGwMnIkedjlF4PXudlz3EXjKHX0R88ssA1zF/IwJODvgGgPzFxDeez4ZNQI06rjgShRNChCjQGGDUaGEMAlQQ3sHAiyaYHQCGLmFNJIFS4ZkUgNA8goCaxhS61DC9jV+A1RW1B4IW4KZt48hDgGYRftOqurNWwb46M7JAFLV866EIdhFe9AJIJiwggvNKB2e1QpO2hSheZaqMMJCK0ruQUN6291PjaXfhDgEpImB+LQbDEtXuHH91DZYurH3IcyiPM7Vu+nDmYA8kP1fXMa8//wa13cEZvj3+gFU/XvnOKN5agAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：方形膜上的圆波扩散与边界反射，以及两个同频点源的干涉条纹'


OPTIONS = {
    'nx': dict(label='x 节点数', group='网格', range=(10, 120)),
    'ny': dict(label='y 节点数', group='网格', range=(10, 120)),
    'length': dict(label='边长', unit='m', group='网格', range=(0.05, 2.0)),
    'wave_speed': dict(label='波速', unit='m/s', group='介质',
                       range=(0.01, 100.0)),
    'sigma': dict(label='高斯源宽度', unit='m', group='介质',
                  range=(0.002, 0.2)),
    'source_sep': dict(label='双源间距', unit='m', group='双源',
                       range=(0.01, 1.0)),
    'drive_freq': dict(label='驱动频率', unit='Hz', group='双源',
                       range=(1.0, 200.0)),
    'dt': dict(label='时间步长', unit='s', group='数值',
               style='log', range=(1.0e-5, 1.0e-2)),
    'n_step': dict(label='鼓面步数', group='数值', range=(10, 2000)),
    'amplitude': dict(label='驱动/初始幅值', group='介质', range=(0.01, 10.0)),
    'sponge_width': dict(label='吸收层宽度', unit='节点', group='双源',
                         range=(0, 20)),
    'sponge_strength': dict(label='吸收层强度', group='双源',
                            range=(0.0, 0.5)),
    'n_snap': dict(label='鼓面快照数', group='数值', range=(2, 6)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def draw_sketch(options):
    """画出**模型示意图**：方形膜 + 两个点源（红色）.

    Args:
        options: 参数字典（至少含 ``length`` / ``source_sep``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('方形膜（四边固定）与两个同频点源', fontsize=9)
        ax.axis('off')
        try:
            length = float(options['length'])
            sep = float(options['source_sep'])
        except (KeyError, TypeError, ValueError):
            length, sep = 0.4, 0.14
        length = max(0.05, min(length, 2.0))
        sep = max(0.01, min(sep, 0.95 * length))

        from matplotlib.patches import Circle, Rectangle
        ax.add_patch(Rectangle((0, 0), length, length, fill=False, lw=2.0,
                               edgecolor='#4575b4'))
        cy = length / 2.0
        for xc, color in ((length / 2.0 - sep / 2.0, '#c0392b'),
                          (length / 2.0 + sep / 2.0, '#c0392b')):
            ax.plot(xc, cy, 'o', ms=8, color=color)
            for radius in (0.04 * length, 0.09 * length, 0.15 * length):
                ax.add_patch(Circle((xc, cy), radius, fill=False, lw=0.7,
                                    color='#c0392b', alpha=0.5))
        ax.annotate('', xy=(length / 2.0 - sep / 2.0, cy - 0.02 * length),
                    xytext=(length / 2.0 + sep / 2.0, cy - 0.02 * length),
                    arrowprops={'arrowstyle': '<->', 'lw': 0.9})
        ax.text(length / 2.0, cy - 0.07 * length, f'd = {sep:g} m',
                ha='center', va='top', fontsize=8)
        ax.text(0.0, -0.06 * length, 'u = 0（四边固定）', fontsize=8,
                color='#4575b4')
        ax.set_xlim(-0.08 * length, 1.08 * length)
        ax.set_ylim(-0.12 * length, 1.08 * length)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出波长 / 间距比 / CFL 与建议步长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``nx`` / ``wave_speed`` /
            ``drive_freq`` / ``source_sep`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        nx = int(options['nx'])
        c = float(options['wave_speed'])
        freq = float(options['drive_freq'])
        sep = float(options['source_sep'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or nx < 10 or c <= 0 or freq <= 0 or dt <= 0:
        return ''
    h = length / (nx - 1)
    lam = c / freq
    cfl = c * dt / h
    recommend = 0.25 * h / c
    return (f'λ = {lam:.3g} m；d/λ = {sep / lam:.2f}；网格 h = {h:.3g} m；'
            f'CFL = {cfl:.2f}（建议 dt ≤ {recommend:.2g} s，当前 {dt:.2g} s）')
