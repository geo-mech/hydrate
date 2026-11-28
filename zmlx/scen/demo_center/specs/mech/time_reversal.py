"""mech/time_reversal.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '时间反转镜'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8///x6fbD0+m7zea0x+PHrttmjsSVabcxaK8JRZwAOJaWAAAANZIAMJIALI9UXgp7AAAA5UlEQVR42mNgGBqA9fddHGBfAVgB++YQF6zA1fwDRMEEXGYzbYAqEMAuz8jygIAJzKMKBk4BY1pTWxo+BWYJDAxqGbgVcCSASLYkXAqYGiC0Bi4FbAZQRgIOBXDnNeNQANPIwIZdAVsCqmPxKGBQwKqAGUTknAGFVwNWBRwg4swZBYRr0BQwEVLAAZLKOQFiYreCTQGe5RQIhAMOb8IMhvoHW1wQCmoOqNVMBrjSAzS2MnAnGCNkg7AlOQ01BgGLNHypmkOjzXg08w5qBWRXB7AKZXMoDuAOqZJYX+3GAfYWDJF6GQBUdJtlvVnuVAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心脉冲扩散到 T，记录全场并把速度反号，再跑 T 看波重新聚焦'


OPTIONS = {
    'nx': dict(label='x 节点数', group='网格', range=(10, 100)),
    'ny': dict(label='y 节点数', group='网格', range=(10, 100)),
    'length': dict(label='边长', unit='m', group='网格', range=(0.05, 2.0)),
    'wave_speed': dict(label='波速', unit='m/s', group='介质',
                       range=(0.01, 100.0)),
    'sigma': dict(label='脉冲宽度', unit='m', group='介质',
                  range=(0.002, 0.2)),
    'amplitude': dict(label='初始幅值', group='介质', range=(0.01, 10.0)),
    'dt': dict(label='时间步长', unit='s', group='数值',
               style='log', range=(1.0e-6, 1.0e-2)),
    't_focus': dict(label='正向时间 T', unit='s', group='数值',
                    range=(0.001, 1.0)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def draw_sketch(options):
    """画出**模型示意图**：方形膜 + 中心源 + T 时刻的波前.

    Args:
        options: 参数字典（至少含 ``length`` / ``wave_speed`` / ``t_focus``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('时间反转示意：源 → 扩散到 T → 速度反号 → 聚焦', fontsize=9)
        ax.axis('off')
        try:
            length = float(options['length'])
            speed = float(options['wave_speed'])
            t_focus = float(options['t_focus'])
        except (KeyError, TypeError, ValueError):
            length, speed, t_focus = 0.5, 1.0, 0.1
        length = max(0.05, min(length, 2.0))
        radius = min(0.45 * length, speed * t_focus)

        ax.add_patch(Rectangle((0, 0), length, length, fill=False, lw=2.0,
                               edgecolor='#4575b4'))
        center = (length / 2.0, length / 2.0)
        ax.plot(*center, 'o', ms=8, color='#c0392b')
        ax.add_patch(Circle(center, max(radius, 0.01 * length), fill=False,
                            lw=1.0, ls='--', color='#8e44ad'))
        ax.annotate('记录 t = T', xy=(center[0] + radius * 0.7,
                                      center[1] + radius * 0.7),
                    xytext=(0.68 * length, 0.86 * length), fontsize=8,
                    color='#8e44ad',
                    arrowprops={'arrowstyle': '->', 'color': '#8e44ad',
                                'lw': 0.9})
        ax.text(0.5 * length, 0.06 * length,
                '速度反号 → 波沿原路倒放', ha='center', fontsize=8)
        ax.set_xlim(-0.08 * length, 1.08 * length)
        ax.set_ylim(-0.06 * length, 1.08 * length)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出步数 / CFL / 聚焦预期（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``nx`` / ``length`` / ``wave_speed`` /
            ``dt`` / ``t_focus``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        nx = int(options['nx'])
        length = float(options['length'])
        speed = float(options['wave_speed'])
        dt = float(options['dt'])
        t_focus = float(options['t_focus'])
    except (KeyError, TypeError, ValueError):
        return ''
    if nx < 10 or length <= 0 or speed <= 0 or dt <= 0 or t_focus <= 0:
        return ''
    h = length / (nx - 1)
    cfl = speed * dt / h
    return (f'h = {h:.3g} m，CFL = {cfl:.2f}；T 内 {int(t_focus / dt)} 步/段；'
            f'波前半径约 {speed * t_focus:.3g} m；'
            f'建议 dt ≤ {0.25 * h / speed:.2g} s（当前 {dt:.2g} s）')
