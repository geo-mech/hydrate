"""mech/vibration1d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '一维振动：位移波传播'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////z//Pz8/Pze7/mu2Oyo0eicxuVTlclHj8U/isEBHEsAAHsAAFYAAE4AAADKnNUZAAAAgElEQVR42mNgGAXDBDgQkOd6QkABxwECClgSCChgL6BYAUErHIhTwP/BALs8M/+HAVfAREgBIyEFDBQrQDiSgYAJX9JSw8JSw0JTw1JTEXRqaKo/VMGft3exgnvnoQq+z5w5a+ZKIJq5YiWcBjHriXXDYI5NuiogEFCjYBTQEwAA3H9jk82ZEz0AAAAASUVORK5CYII='
# ** tip = '填参数后计算：首尾固定的质点-弹簧链，尾部给瞬时位移，看位移波传播与衰减'


OPTIONS = {
    'size': dict(label='质点数', group='链', range=(3, 1000)),
    'disp': dict(label='尾部初始位移', unit='m', group='初始条件',
                 range=(0.01, 10.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进',
               style='log', range=(1.0e-3, 10.0)),
    'n_step': dict(label='总步数', group='时间推进', range=(1, 100000)),
    'damping': dict(label='每步速度衰减系数', group='阻尼', step=0.001,
                    decimals=4, range=(0.9, 1.0)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进',
                       range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：首尾固定的弹簧链 + 尾部瞬时位移.

    Args:
        options: 参数字典（至少含 ``size`` / ``disp``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移曲线）')
        ax.axis('off')
        try:
            size = int(options['size'])
            disp = float(options['disp'])
        except (KeyError, TypeError, ValueError):
            size, disp = 100, 1.0
        size = max(3, min(size, 1000))
        n_show = min(size, 60)

        xs = [i / (n_show - 1) for i in range(n_show)]
        ys = [0.0] * n_show
        ys[-1] = 0.28 if disp > 0 else -0.28
        ax.plot(xs, ys, '-', color='#4575b4', lw=1.0)
        ax.plot(xs, ys, 'o', ms=3.2, color='#2b6cb0')
        for x in (0.0, 1.0):
            ax.plot([x, x], [-0.16, 0.16], color='k', lw=3)
        ax.text(0, -0.22, '固定', ha='center', va='top', fontsize=8)
        ax.text(1, -0.22, '固定', ha='center', va='top', fontsize=8)
        ax.annotate('', xy=(1.0, ys[-1]), xytext=(1.0, 0.0),
                    arrowprops={'arrowstyle': '->', 'color': '#8e44ad', 'lw': 2})
        ax.text(1.0, 0.34, f'瞬时位移 {disp:g} m', ha='right', va='bottom',
                fontsize=9, color='#8e44ad')
        ax.annotate('', xy=(0.62, 0.10), xytext=(0.44, 0.10),
                    arrowprops={'arrowstyle': '->', 'color': '#c0392b', 'lw': 2})
        ax.text(0.52, 0.14, '位移波向左（并反射）', ha='center', va='bottom',
                fontsize=8, color='#c0392b')
        shown = f'{size} 个质点' if n_show == size else f'{size} 个质点（示意画 {n_show} 个）'
        ax.text(0.5, -0.32, shown, ha='center', va='top', fontsize=9,
                color='gray')
        ax.set_xlim(-0.08, 1.08)
        ax.set_ylim(-0.42, 0.48)

    return on_figure


def hint(options):
    """给出 CFL、一阶周期与阻尼保留率（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``size`` / ``dt`` / ``n_step`` /
            ``damping``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        size = int(options['size'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
        damping = float(options['damping'])
    except (KeyError, TypeError, ValueError):
        return ''
    if size < 3 or dt <= 0 or n_step < 1 or not 0 < damping <= 1:
        return ''
    omega1 = 2.0 * math.sin(math.pi / (2.0 * size))  # k = m = 1
    t1 = 2.0 * math.pi / omega1
    total = n_step * dt
    keep = damping ** n_step
    return (f'CFL = c·dt/h ≈ {dt:.2g}（c = h = 1）；一阶周期 T1 ≈ {t1:.1f} s；'
            f'总时长 {total:.3g} s（约 {total / t1:.2f} 个 T1）；'
            f'{n_step} 步后速度保留约 {keep * 100:.1f}%')
