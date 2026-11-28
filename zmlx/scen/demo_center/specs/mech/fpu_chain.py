"""mech/fpu_chain.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

import numpy as np

# ** caption = 'FPU 回归：非线性链'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////f2///q8ffZ2dno1sfM3u/Qy9G8vLyfvuCYq8ufipxCdrhmFygAMpMAAABSnwVUAAABbklEQVR42u3UsUrDQBgH8LPRai/XQ9BNqsVN6JDFpY3FN/AVHFRoKL5C+wJCoFBMOSVQCSR0EMTBQfotBpKpCh1EQg8LBWetughGqBDbxqKDLvkv94f73XDw8SEUJcoPMxd2UR6cpXLIw5dB2QoDT6NgaR6dfwu8m5y3EAqSrc3m7eGbLLZDwEFbzWO9R1Pe3lgwnbqGfQI9muw7Y4B4h4jKGQGHJsBNtUZA0lsjOq8RMCmGh2ZbHQa5PsM6NxVDk7HurJzxIbAo8EaiYtctK8sKVZeuDoEpCddZVXNVhyUsM2splfvLL0DBuFDTi+wD2DYxDeOqczEbABmqYAvy8rbD4tAlGlgnneX1AMCySUxOqeQ2BM6pAo2CltkNgLjdI7YP0g6L+aAIx37deQz8gnexAYQgs4YAiKIWKeoeeQEgSSgtCQJKx/wqxJBfpQ1vwsDMvE6aqOdfjFwE/hmUTscD8XOBiGEr6DRaz3+Zd6kqsVHHvItbAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：一维非线性链，初始能量全给最低模，看能量流向高模并部分回流'


OPTIONS = {
    'n': dict(label='质点数', group='链', range=(4, 64)),
    'stiffness': dict(label='线性刚度 k', unit='N/m', group='链',
                      range=(0.01, 100.0)),
    'mass': dict(label='质点质量', unit='kg', group='链',
                 range=(0.01, 100.0)),
    'beta': dict(label='三次非线性 β', unit='N/m³', group='非线性',
                 style='log', range=(0.01, 100.0)),
    'amplitude': dict(label='初始幅值', unit='m', group='初始条件',
                      range=(0.01, 5.0)),
    'dt_ratio': dict(label='每周期步数', group='数值', range=(50, 2000)),
    'n_period': dict(label='积分周期数', unit='T1', group='数值',
                     range=(1.0, 200.0)),
    'n_snap': dict(label='形状快照数', group='数值', range=(2, 6)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def draw_sketch(options):
    """画出**模型示意图**：固定端的一维链 + 非线性弹簧 + 初始正弦形状.

    Args:
        options: 参数字典（至少含 ``n``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('FPU 链示意：固定端 + 非线性弹簧 + 初始一阶模', fontsize=9)
        ax.axis('off')
        try:
            n = int(options['n'])
        except (KeyError, TypeError, ValueError):
            n = 8
        n = max(4, min(n, 16))
        xs = np.linspace(0.0, 1.0, n + 2)
        ys = 0.5 + 0.18 * np.sin(np.pi * xs)
        ax.plot([0, 0], [0.28, 0.72], color='k', lw=3)
        ax.plot([1, 1], [0.28, 0.72], color='k', lw=3)
        for k in range(n):
            x0, x1 = xs[k + 1], xs[k + 2]
            mid = 0.5 * (x0 + x1)
            ax.plot([x0, mid - 0.02, mid, mid + 0.02, x1],
                    [ys[k + 1], 0.5, ys[k + 1], 0.5, ys[k + 2]],
                    color='#4575b4', lw=1.0)
            ax.plot(x1, ys[k + 2], 'o', ms=5, color='#c0392b')
        ax.plot(xs[1:-1], ys[1:-1], '--', color='0.7', lw=0.8)
        ax.text(0.5, 0.85, 'u_i = A·sin(πi/(N+1))', ha='center', fontsize=8)
        ax.set_xlim(-0.12, 1.12)
        ax.set_ylim(0.15, 0.95)

    return on_figure


def hint(options):
    """给出 T1 / dt / 步数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n`` / ``stiffness`` / ``mass`` /
            ``dt_ratio`` / ``n_period``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        n = int(options['n'])
        k = float(options['stiffness'])
        m = float(options['mass'])
        ratio = float(options['dt_ratio'])
        periods = float(options['n_period'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n < 4 or k <= 0 or m <= 0 or ratio < 50 or periods <= 0:
        return ''
    omega1 = 2.0 * math.sqrt(k / m) * math.sin(math.pi / (2.0 * (n + 1)))
    omega_max = 2.0 * math.sqrt(k / m)
    t1 = 2.0 * math.pi / omega1
    dt = (2.0 * math.pi / omega_max) / ratio
    return (f'T1 = {t1:.3g} s，dt = {dt:.3g} s，'
            f'共 {int(periods * t1 / dt)} 步；'
            f'ω_max/ω1 = {omega_max / omega1:.1f}')
