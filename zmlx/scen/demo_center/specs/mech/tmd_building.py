"""mech/tmd_building.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '建筑 + 调谐质量阻尼器'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////t///x8fHr6+vp6Onk5uXg4OC9wsChoqGYmJiMjYx7f31ubm4se0wSMxoAAAD5jKFGAAAAp0lEQVR42mNgGH6A6+3du3cv4FHA/x8IPuBRwPcOCD7gN+E9XhMYMt/dLU7Ap4Bx7dsAHFJsoUAQ5v03zDUVxErCULD/PyrAUKCGyuXAUJCByuUmXYE5KpcTQ0Fu50xkMAdDQT+qJ/7R3hdcGArcCSnIUnVBAs7etPcFFw0UEIwsgr5wp7YjucmICxVjZDAaF7SLC3OKfPEfB4ArqDmDFRxnGAVDCwAAqIzAC4Z+XMYAAAAASUVORK5CYII='
# ** tip = '填参数后计算：6 层建筑在基底正弦激励下的扫频响应，对比有/无 TMD 的共振峰'


OPTIONS = {
    'n_floor': dict(label='层数', group='建筑', range=(2, 30)),
    'mass': dict(label='每层质量', unit='kg', group='建筑',
                 style='log', range=(1.0e3, 1.0e7)),
    'stiffness': dict(label='层间刚度', unit='N/m', group='建筑',
                      style='log', range=(1.0e5, 1.0e10)),
    'damping_ratio': dict(label='建筑阻尼比', group='建筑',
                          range=(0.0, 0.2)),
    'tmd_mass_ratio': dict(label='TMD 质量比', group='TMD',
                           range=(0.0, 0.3)),
    'tmd_damping_ratio': dict(label='TMD 阻尼比', group='TMD',
                              range=(0.01, 0.5)),
    'ground_acc': dict(label='基底加速度幅值', unit='m/s²', group='激励',
                       range=(0.01, 5.0)),
    'freq_min': dict(label='扫频下限', unit='×f1', group='激励',
                     range=(0.5, 1.0)),
    'freq_max': dict(label='扫频上限', unit='×f1', group='激励',
                     range=(1.0, 1.5)),
    'n_freq': dict(label='扫频点数', group='数值', range=(3, 51)),
    'n_period': dict(label='每频点周期数', group='数值', range=(3, 40)),
    'n_period_time': dict(label='时程周期数', group='数值', range=(3, 40)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def fundamental_frequency(n_floor, mass, stiffness):
    """一阶频率（rad/s），只供 hint 估算用.

    Args:
        n_floor: 层数。
        mass: 每层质量，kg。
        stiffness: 层间刚度，N/m。

    Returns:
        float: ω1，rad/s；参数不合法时为 0。
    """
    import numpy as np
    try:
        n_floor = int(n_floor)
        mass = float(mass)
        stiffness = float(stiffness)
    except (TypeError, ValueError):
        return 0.0
    if n_floor < 2 or mass <= 0 or stiffness <= 0:
        return 0.0
    k_mat = np.zeros((n_floor, n_floor))
    for i in range(n_floor):
        below = 1 if i > 0 else 0
        above = 1 if i + 1 < n_floor else 0
        ground = 1 if i == 0 else 0
        k_mat[i, i] = (below + above + ground) * stiffness
        if i > 0:
            k_mat[i, i - 1] = -stiffness
        if i + 1 < n_floor:
            k_mat[i, i + 1] = -stiffness
    return float(np.sqrt(max(np.linalg.eigvalsh(k_mat / mass)[0], 1.0e-30)))


def draw_sketch(options):
    """画出**模型示意图**：多层剪切型建筑 + 顶部 TMD.

    Args:
        options: 参数字典（至少含 ``n_floor``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('建筑 + TMD 示意（基底正弦激励）', fontsize=9)
        ax.axis('off')
        try:
            n_floor = int(options['n_floor'])
        except (KeyError, TypeError, ValueError):
            n_floor = 6
        n_floor = max(2, min(n_floor, 10))

        width = 1.0
        story = 0.18
        for i in range(n_floor + 1):
            y = i * story
            ax.plot([0, width], [y, y], color='k', lw=1.6)
            if i < n_floor:
                ax.plot([0, 0], [y, y + story], color='0.45', lw=1.0)
                ax.plot([width, width], [y, y + story], color='0.45', lw=1.0)

        # TMD：屋顶上的质量块 + 弹簧
        roof = n_floor * story
        from matplotlib.patches import Rectangle
        ax.add_patch(Rectangle((0.35, roof + 0.10), 0.30, 0.10,
                               facecolor='#2f855a', edgecolor='k', lw=0.8))
        xs = [0.5, 0.42, 0.58, 0.42, 0.58, 0.5]
        ys = [roof, roof + 0.03, roof + 0.05, roof + 0.07, roof + 0.09,
              roof + 0.10]
        ax.plot(xs, ys, color='#2f855a', lw=1.2)
        ax.text(0.5, roof + 0.24, 'TMD（m_d, k_d, c_d）', ha='center',
                fontsize=8, color='#2f855a')

        # 地面 + 激励箭头
        ax.plot([-0.25, width + 0.25], [0, 0], color='k', lw=3)
        ax.annotate('', xy=(-0.15, 0.0), xytext=(-0.15, -0.18),
                    arrowprops={'arrowstyle': '->', 'lw': 1.2})
        ax.text(-0.15, -0.24, 'a_g·sin(ωt)', ha='center', va='top',
                fontsize=8)
        ax.set_xlim(-0.5, width + 0.5)
        ax.set_ylim(-0.35, roof + 0.35)

    return on_figure


def hint(options):
    """给出 f1 / T1 / TMD 质量与建议步长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_floor`` / ``mass`` / ``stiffness`` /
            ``tmd_mass_ratio`` / ``damping_ratio``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    omega1 = fundamental_frequency(options.get('n_floor', 6),
                                   options.get('mass', 1.0e4),
                                   options.get('stiffness', 1.0e7))
    if omega1 <= 0:
        return ''
    try:
        n_floor = int(options['n_floor'])
        mass = float(options['mass'])
        ratio = float(options['tmd_mass_ratio'])
        zeta = float(options['damping_ratio'])
    except (KeyError, TypeError, ValueError):
        return ''
    f1 = omega1 / (2.0 * math.pi)
    t1 = 1.0 / f1
    total = n_floor * mass
    tmd_mass = ratio * total
    return (f'f1 = {f1:.3f} Hz（T1 = {t1:.3f} s），总质量 {total:.3g} kg；'
            f'TMD {tmd_mass:.3g} kg（{ratio * 100:g}%）；'
            f'建议 dt ≤ T1/200 = {t1 / 200.0:.2g} s；'
            f'建筑阻尼比 {zeta:g}（共振建立时间 ≈ {2 / (zeta * omega1):.2g} s）')
