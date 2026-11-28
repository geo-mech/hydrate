"""others/tdr_line.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = 'TDR：传输线故障定位'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////3+///9/v7//Pz8/Pzw7eu6v8rXem7QaFyjpaaNi5GVBgQAGosAACcAAAC5EkvNAAAAyElEQVR42mNgGAXEAgVKDWAtwC/PzHWBgAL2UQXEKjBmZQhQZQ6AUqZAihVEKQSwMgUQZ0I5d8CGLPYF5VxAig1IJWyIYltQxZWwlJttAzAy+f/+v//3HxAjqP9Q6v77z0AjQFoFIFqBJnBMQDFhAYaNHA2YjghA9gXHhGA0X6ACFo4GB7x+GlVANQWcE/ArwBabqMBzCgEFZ84QUJDiRmmBxCgwBIpdguGQMY2AAjZCccE+gVITOI9R6k2OiYTckEDIFw30jx0A/mxYpFh6oNIAAAAASUVORK5CYII='
# ** tip = '填参数后计算：向 LC 传输线打一个窄脉冲，用回波时间定位故障；并对比开路/短路/匹配终端'


OPTIONS = {
    'inductance': dict(label='每节电感 L', unit='H', group='线路',
                       style='log', range=(1.0e-4, 1.0)),
    'capacitance': dict(label='节点电容 C', unit='F', group='线路',
                        style='log', range=(1.0e-9, 1.0e-2)),
    'n_node': dict(label='节点数', group='线路', range=(8, 200)),
    'fault_node': dict(label='故障节点', group='线路', range=(1, 199)),
    'fault_ratio': dict(label='故障点电容倍数', group='故障',
                        style='log', range=(0.1, 10.0)),
    'source_voltage': dict(label='源脉冲幅值', unit='V', group='激励',
                           range=(0.01, 10.0)),
    'pulse_time': dict(label='脉冲时长', unit='s', group='激励',
                       style='log', range=(1.0e-6, 1.0e-2)),
    'dt': dict(label='时间步长', unit='s', group='数值',
               style='log', range=(1.0e-8, 1.0e-3)),
    'n_step': dict(label='步数', group='数值', range=(100, 50000)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def draw_sketch(options):
    """画出**模型示意图**：一条传输线 + 一个电容突变（故障）.

    Args:
        options: 参数字典（至少含 ``n_node`` / ``fault_node``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('TDR 示意：源脉冲 → 传输线 → 故障点反射 / 末端反射', fontsize=9)
        ax.axis('off')
        try:
            n_node = int(options['n_node'])
            fault_node = int(options['fault_node'])
        except (KeyError, TypeError, ValueError):
            n_node, fault_node = 31, 15
        n_node = max(8, min(n_node, 61))
        fault_node = max(1, min(fault_node, n_node - 2))

        n_draw = 20
        scale = n_draw / float(n_node - 1)
        fault_x = fault_node * scale
        ax.plot([0, n_draw], [0.60, 0.60], color='#4575b4', lw=2.0)
        for k in range(n_draw + 1):
            ax.plot(k, 0.60, 'o', ms=2.6, color='k')
        # 故障点：对地电容变大（画一个更宽的电容符号 + 接地）
        ax.plot([fault_x, fault_x], [0.60, 0.30], color='#c0392b', lw=1.4)
        ax.plot([fault_x - 0.42, fault_x + 0.42], [0.30, 0.30],
                color='#c0392b', lw=2.6)
        ax.plot([fault_x - 0.42, fault_x + 0.42], [0.16, 0.16],
                color='#c0392b', lw=2.6)
        ax.plot([fault_x, fault_x], [0.16, 0.08], color='#c0392b', lw=1.0)
        for j, w in enumerate((0.30, 0.20, 0.10)):
            ax.plot([fault_x - w, fault_x + w], [0.08 - 0.03 * j] * 2,
                    color='#c0392b', lw=1.0)
        ax.text(fault_x, 0.90, '故障（C×ratio）', ha='center', va='bottom',
                fontsize=8, color='#c0392b')
        # 源端脉冲
        ax.plot([-0.1, 0.0, 0.0, 0.25, 0.25, 0.4],
                [0.60, 0.60, 0.82, 0.82, 0.60, 0.60], color='#2b6cb0', lw=1.2)
        ax.text(0.15, 0.90, '源脉冲', ha='center', va='bottom', fontsize=8,
                color='#2b6cb0')
        ax.text(n_draw, 0.90, '末端（开路）', ha='center', va='bottom',
                fontsize=8, color='0.35')
        ax.set_xlim(-0.8, n_draw + 0.8)
        ax.set_ylim(0.0, 1.0)

    return on_figure


def hint(options):
    """给出 τ / Z0 / 回波时刻与建议步长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``inductance`` / ``capacitance`` /
            ``n_node`` / ``fault_node`` / ``fault_ratio`` / ``dt``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by DeepSeek, 2026-11-26.
    """
    import math
    try:
        inductance = float(options['inductance'])
        capacitance = float(options['capacitance'])
        n_node = int(options['n_node'])
        fault_node = int(options['fault_node'])
        fault_ratio = float(options['fault_ratio'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if (inductance <= 0 or capacitance <= 0 or fault_ratio <= 0 or dt <= 0
            or n_node < 8 or not 0 < fault_node < n_node - 1):
        return ''
    tau = math.sqrt(inductance * capacitance)
    z0 = math.sqrt(inductance / capacitance)
    gamma = ((math.sqrt(1.0 / fault_ratio) - 1.0)
             / (math.sqrt(1.0 / fault_ratio) + 1.0))
    recommend = tau / 20.0
    return (f'τ = {tau * 1e6:.3g} µs，Z0 = {z0:.3g} Ω，Γ_fault = {gamma:+.3f}；'
            f'故障回波 {2 * fault_node * tau * 1e3:.3g} ms，'
            f'末端回波 {2 * (n_node - 1) * tau * 1e3:.3g} ms；'
            f'建议 dt ≤ {recommend:.2g} s（当前 {dt:.2g} s）')
