"""mech/relax1.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '一维弹簧链：准静态松弛'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////X5///+/v3r+P3B3PGVvuF1odFNgrsyWpYAKJA7AQEAAXcAAGsAAF8AAABBGy4lAAAA4UlEQVR42mNgGAXDA3AdJ6Cg7wwBBbmvCCjgbCCggJ2QI8MJKSglpICQE1gKIDT/BwMcbvT/gF8BBz+lCsIJKSglpKCZgAKWBgIK2BIIKGB3gCtgYGFgcAARClAaTHAwQBXEf2Va28D1iqF3EdudgJjrDOsmcL5iqD3CehZmxfxfWXeu951rv3Mr58zvued2nHnRd276nVtZZxZAFeR/Z723QOuVwrqrHG8Lc1+KnFvA9cZh3jX2dwhfMLgxMCQwsDkwpDKwJoA4KQxsAQxhDIQCinmkKcCV7nHLjIJRQDMAAFpLZ09VscAzAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：首尾固定的质点-弹簧链，尾部给初始位移后逐步松弛到平衡'

# ── 以下常量从 demo 复制，只供界面示意使用 ──
_WEAK_ELEMENTS = (4, 5)


OPTIONS = {
    'size': dict(label='质点数', group='链', range=(7, 101)),
    'disp': dict(label='尾部初始位移', unit='m', group='初始条件',
                 range=(0.01, 10.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进',
               style='log', range=(0.01, 1000.0)),
    'n_step': dict(label='总步数', group='时间推进', range=(1, 10000)),
    'weak_factor': dict(label='弱化单元刚度系数', group='弱化', step=0.01,
                        decimals=3, range=(0.5, 1.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：首尾固定的弹簧链 + 尾部初始位移 + 弱化单元.

    Args:
        options: 参数字典（至少含 ``size`` / ``disp`` / ``weak_factor``）。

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
            weak = float(options['weak_factor'])
        except (KeyError, TypeError, ValueError):
            size, disp, weak = 11, 1.0, 0.95
        size = max(7, min(size, 101))

        xs = [i / (size - 1) for i in range(size)]
        # 尾部节点的初始位移按比例画成竖向偏移（只供示意）
        ys = [0.0] * size
        ys[-1] = 0.28 if disp > 0 else -0.28
        for i in range(size - 1):
            is_weak = i in _WEAK_ELEMENTS
            ax.plot([xs[i], xs[i + 1]], [ys[i], ys[i + 1]],
                    color='#c0392b' if is_weak else '#4575b4',
                    lw=1.8 if is_weak else 1.0,
                    ls='--' if is_weak else '-')
        ax.plot(xs, ys, 'o', ms=max(2.5, 7 - size * 0.03), color='#2b6cb0')
        for x in (0.0, 1.0):
            ax.plot([x, x], [-0.16, 0.16], color='k', lw=3)
        ax.text(0, -0.22, '固定', ha='center', va='top', fontsize=8)
        ax.text(1, -0.22, '固定（尾部有初始位移）', ha='center', va='top',
                fontsize=8)
        ax.annotate('', xy=(1.0, ys[-1]), xytext=(1.0, 0.0),
                    arrowprops={'arrowstyle': '->', 'color': '#8e44ad', 'lw': 2})
        ax.text(1.0, 0.34, f'初始位移 {disp:g} m', ha='right', va='bottom',
                fontsize=9, color='#8e44ad')
        if size > 6:
            x_weak = 0.5 * (xs[_WEAK_ELEMENTS[0]] + xs[_WEAK_ELEMENTS[1] + 1])
            ax.text(x_weak, 0.10, f'弱化单元（系数 {weak:g}）', ha='center',
                    va='bottom', fontsize=8, color='#c0392b')
        ax.text(0.5, -0.32, f'{size} 个质点，首尾质量放大 1e10 固定',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.08, 1.08)
        ax.set_ylim(-0.42, 0.48)

    return on_figure


def hint(options):
    """给出一阶周期与总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``size`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        size = int(options['size'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if size < 7 or dt <= 0 or n_step < 1:
        return ''
    omega1 = 2.0 * math.sin(math.pi / (2.0 * size))  # k = m = 1
    t1 = 2.0 * math.pi / omega1
    total = n_step * dt
    return (f'一阶周期 T1 ≈ {t1:.2f} s；共 {n_step} 步 × {dt:g} s = '
            f'{total:.3g} s（约 {total / t1:.1f} 个 T1）；'
            f'每步速度清零 = 完全阻尼（准静态松弛）')
