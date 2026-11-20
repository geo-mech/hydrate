"""spring/wave_02.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '弹簧系统：柱面波（点源）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+/v7//f39/f38/Pzv7OzS0NC9tracnJyPj4+CgoJvb29nYWFUVFSjHh5FRUUCAwLzAAABe0lEQVR42mNgGHzAUNAAjywzhMKpxICBMb1zRpkDAyMuFVl3d7VXzL67HJeK3uMBYLr6J3b5+qUgNwoKMzBwYFURuwXmSEYGzm+Y8uzfGARgbEaG+AkYCuaicnejy3MdQHU55wE0BT3oOmajctk+oCvgbkDh8jtgOArVI8cxwy4exYYLmP7mQraDNwBLyCE7KweLvMAMZgTnGLaw90ViX8CmgCcBnpDYF2BJREiizNwJ2ExgQZjLiwgmJgVsFvNiT6Lb4MwYhCgrwjaB5XBmNsLH794hFHTAhbPgMcH67l2BAlwBI9EKCFqB5Eg2rI4k6E1CAUUwqAlGFvboZkQ2F2uC4SWU5GYykpBo2Q5gynNOICXjMMgzEMh67Bge5UYrQuagK0AX4NqAyue4QKAI2kOgEItdgOnq+A0IeWzFIAND/xRgQWrADCpIf2EvavuPQxJO9i8HrPICwMJ8Z3t5193tuApzAwaW9Fkr2wJwVweEKhSQEkG8VdIIBgBfU1nv8Mm9ogAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心点源径向初速度，看柱面波从中心均匀扩散'


import numpy as np


OPTIONS = {
    'source_r': dict(label='点源半径', unit='m', group='初始条件', range=(0.005, 0.2)),
    'v0': dict(label='初速度', group='初始条件', range=(0, 10)),
    'k': dict(label='弹簧刚度', group='物性', range=(0.001, 1000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 1), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + 中心点源 + 径向波前.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``v0``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看柱面波）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        r = float(options['source_r'])
        ax.add_patch(Circle((0, 0), r, facecolor='#e05555', edgecolor='none'))
        for ang in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            ax.annotate('', xy=(0.45 * np.cos(ang), 0.45 * np.sin(ang)),
                        xytext=(r * np.cos(ang), r * np.sin(ang)),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 0.8})
        ax.text(0, -0.58, f'点源 r < {r:g} m，初速度 {float(options["v0"]):g}；'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出点源半径与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['source_r'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r <= 0 or dt <= 0:
        return ''
    return f'点源半径 {r:g} m；总推进 {dt * n:g}（{n} × {dt:g}）'
