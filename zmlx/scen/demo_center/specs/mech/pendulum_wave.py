"""mech/pendulum_wave.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '摆波：单摆的相位舞'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9//////j8/Pz5+fnx7+3k5+jX2NnMysi6vsGwsLClq7F/kqgRFCIAAGIAAACCgY0/AAABc0lEQVR42u2UrU7EQBCAN/S6tLvJPQeKNMFVVWCoKrKGVEJyoobcKdIg7oKroFWIIdwD7BOQewByPAHhBOaSS58AArOtI8wsCsWImn75dudnR4g/Ce+IiOi3hucXIt6H/9HrJxEf3jdVIn1RZL5PnjXT+5XBT0kBsUpgqdQIKMAKpjooDQWECUCMggcKQMHCChYUMOoFtcnJNAZBq0kAUuWjgAZQUKAgLCgg1yi40LIiCzEIMrJSqhdgtmSlCtNoLNecAmRtzlEAXU0WolHYsLZbkUDf8cs7shC3VgCx4EdmGtJAqiKAk/FG0CODzQ4etySgPMCGHZJJCDstTK+E8PEGeq9kXpkVHG8ZAHItJx0DzPEGNzsGwGmpDffSUWCuWQAFEyZNEWYG1hsGsM1mAQ+ft2T3kZkpfmEtVcimiSMz3rFAqhyADk75I3A/8JcMynsekFVX8kTb8XcQ8ORY7Y1r9x+4gKuVA1i/OYAzl+E/fowvH3ahilrMWFQAAAAASUVORK5CYII='
# ** tip = '填参数后计算：长度递变的单摆，出现“流动 - 蛇形 - 复位”的图案'


OPTIONS = {
    'n_pend': dict(label='摆的个数', group='几何', range=(3, 30)),
    'n_min': dict(label='最慢摆的振荡次数', group='几何', range=(2, 60)),
    't_cycle': dict(label='总周期', unit='s', group='几何', range=(2.0, 120.0)),
    'theta0': dict(label='初始摆角', unit='rad', group='几何',
                   range=(0.01, 0.6)),
    'dt': dict(label='时间步长', unit='s', group='数值',
               style='log', range=(1.0e-5, 1.0e-2)),
    'n_step': dict(label='步数', group='数值', range=(100, 120000)),
    'show_every': dict(label='绘图间隔', unit='步', group='数值',
                       range=(10, 20000)),
}


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──
G = 9.81


def draw_sketch(options):
    """画出**模型示意图**：一排长度递变的单摆，拉到同一初始角.

    Args:
        options: 参数字典（至少含 ``theta0``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        import math

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('摆波示意：长度递变、初始同相（θ0）', fontsize=9)
        ax.axis('off')
        try:
            theta0 = float(options['theta0'])
        except (KeyError, TypeError, ValueError):
            theta0 = 0.2
        theta0 = max(0.02, min(theta0, 0.6))

        n = 7
        length_max = 1.0
        lengths = [length_max * (1.0 - 0.11 * k) for k in range(n)]
        spacing = 0.045
        ax.plot([-0.45, 0.45], [0, 0], color='k', lw=3)
        for k, length in enumerate(lengths):
            x0 = (k - (n - 1) / 2.0) * spacing
            x1 = x0 + length * math.sin(theta0)
            y1 = -length * math.cos(theta0)
            ax.plot([x0, x1], [0, y1], color='0.55', lw=0.8)
            ax.plot(x1, y1, 'o', ms=5, color='#4575b4')
        ax.text(-0.53, -0.10, '所有摆初始同相（θ0）', ha='left', va='top',
                fontsize=8, color='#c0392b')
        ax.set_xlim(-0.55, 0.55)
        ax.set_ylim(-1.15, 0.10)

    return on_figure


def hint(options):
    """给出周期 / 摆长范围与建议步长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_pend`` / ``n_min`` / ``t_cycle`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        n_pend = int(options['n_pend'])
        n_min = int(options['n_min'])
        t_cycle = float(options['t_cycle'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n_pend < 3 or n_min < 2 or t_cycle <= 0 or dt <= 0:
        return ''
    counts = n_min + n_pend - 1
    t_min = t_cycle / counts
    t_max = t_cycle / n_min
    l_min = G * (t_min / (2.0 * math.pi)) ** 2
    l_max = G * (t_max / (2.0 * math.pi)) ** 2
    recommend = t_min / 40.0
    return (f'周期 {t_min:.3g}~{t_max:.3g} s；摆长 {l_min:.3g}~{l_max:.3g} m；'
            f'{t_cycle:g} s 内 {n_min}~{counts} 次；'
            f'建议 dt ≤ {recommend:.2g} s（当前 {dt:.2g} s）')
