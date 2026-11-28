"""others/lc_circuit.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = 'LC 电路：DynSys 的通用性'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////35///0+Prm6/DU2uK8yduwu8qio6V1mchweohGeLkzTHAYKlULEjcBAQ6lo76cAAAB9ElEQVR42u2TzWvUUBTFDzP5al5e5i8QsnczW6ni7FoLYlZSddSuClIXEdxoWxyX7cKKxilhBhqooILSh4gQChLRjrjyYb+W7dKdWShIGXzeScYR97rLhcPl5f64Oe+EAGWVVdb/KWYEGGdAeAIQIYxAgJkzOMN+A3xMeIvc8/aaFU32KkxIcHa/3uUj4LhAhzfQW4SR7oM9lDjLBDa5V8yt5JaYjJr+0mpXW2on+rN2akVzYjpqNuIcWMmSR+pxcl2x6Fx/PLrzLXqlsqStZpMrKgdq8cf5A30r6bPXbzLn2lrWubTW+hApY2vzRw442J93NLmzzl6+jTkL4y53sNeZ0uVO8Qru9+aOQW73mNiWnK2mC9z13neamvx8OATCiVMQYtcMQsnGJtMLzMWD2YWqEAXgNICT1N8B1RQwae8ggdskWZgM6CZAhRxZGWATdNoHXtDoew6oFKaKUaM71Y6ADYJUBlsFcNQ/+pifYhiqBecn4JKPFXL2NYWlfNj9IuoY2oEPi04OubpKHjZi6KoO8ygHbPpoNvW4kB4PwgWmSekwKOAy9V0a0nqLAJeOy6QiKJdyuEf9C4V0+CeH56Mcpui0XEf1KW1YJ6AFXAyKDU9ywCRNkG6SaKD7xaPzpBsF0BgB2gCYIR9D4G75R5f1d/0Ct9Kpa569L4cAAAAASUVORK5CYII='
# ** tip = '填参数后计算：LC 回路振荡（对照解析解）与 LC 传输线中的波传播'


OPTIONS = {
    'inductance': dict(label='电感 L', unit='H', group='电路',
                       style='log', range=(1.0e-6, 1.0)),
    'capacitance': dict(label='电容 C', unit='F', group='电路',
                        style='log', range=(1.0e-9, 1.0e-2)),
    'q0': dict(label='初始电荷', unit='C', group='电路',
               style='log', range=(1.0e-9, 1.0)),
    'n_node': dict(label='传输线节点数', group='几何', range=(3, 100)),
    'dt': dict(label='时间步长', unit='s', group='数值',
               style='log', range=(1.0e-10, 1.0e-3)),
    'n_step': dict(label='步数', group='数值', range=(100, 50000)),
    'show_every': dict(label='绘图间隔', unit='步', group='数值',
                       range=(10, 10000)),
}


# ── 以下辅助函数从 demo 复制，只供界面示意使用 ──
def draw_sketch(options):
    """画出**模型示意图**：LC 梯形网络（电感串联、电容对地）.

    Args:
        options: 参数字典（至少含 ``n_node``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('LC 传输线示意（q 对应位置，i 对应速度，L 对应质量，1/C 对应刚度）',
                     fontsize=9)
        ax.axis('off')
        try:
            n = int(options['n_node'])
        except (KeyError, TypeError, ValueError):
            n = 12
        n = max(3, min(n, 8))

        # 节点与电感（锯齿）
        for k in range(n):
            ax.plot(k, 0.0, 'o', ms=3.5, color='k', zorder=3)
        for k in range(n - 1):
            xs = [k + 0.15, k + 0.3, k + 0.45, k + 0.6, k + 0.75, k + 0.85]
            ys = [0.0, 0.12, -0.12, 0.12, -0.12, 0.0]
            ax.plot(xs, ys, color='#4575b4', lw=1.2, zorder=2)
        ax.text((n - 1) / 2, 0.22, 'L（质量 m）', ha='center', va='bottom',
                fontsize=8, color='#4575b4')

        # 电容 + 接地
        for k in range(n):
            ax.plot([k, k], [0.0, -0.20], color='k', lw=1.0, zorder=2)
            ax.plot([k - 0.12, k + 0.12], [-0.20, -0.20], color='k', lw=1.6)
            ax.plot([k - 0.12, k + 0.12], [-0.30, -0.30], color='k', lw=1.6)
            ax.plot([k, k], [-0.30, -0.42], color='k', lw=1.0)
            for j, w in enumerate((0.12, 0.08, 0.04)):
                ax.plot([k - w, k + w], [-0.42 - 0.03 * j] * 2,
                        color='0.45', lw=0.9)
        ax.text((n - 1) / 2, -0.72, 'C（刚度 1/C）', ha='center', va='top',
                fontsize=8, color='0.35')

        # 初始电荷
        ax.annotate('q0（初始电荷）', xy=(0, 0.0), xytext=(0.2, 0.55),
                    fontsize=8, color='#c0392b',
                    arrowprops={'arrowstyle': '->', 'color': '#c0392b',
                                'lw': 1.0})
        ax.set_xlim(-0.5, n - 0.5)
        ax.set_ylim(-0.9, 0.85)

    return on_figure


def hint(options):
    """给出 f0 / f_max 与建议步长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``inductance`` / ``capacitance`` / ``dt`` /
            ``n_node``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        inductance = float(options['inductance'])
        capacitance = float(options['capacitance'])
        dt = float(options['dt'])
    except (KeyError, TypeError, ValueError):
        return ''
    if inductance <= 0 or capacitance <= 0 or dt <= 0:
        return ''
    f0 = 1.0 / (2.0 * math.pi * math.sqrt(inductance * capacitance))
    f_max = 2.0 * f0                      # 梯形网络的最高模
    t_min = 1.0 / f_max
    recommend = t_min / 50.0
    return (f'f0 = {f0:.3g} Hz（T0 = {1e3 / f0:.3g} ms）；'
            f'最高模 {f_max:.3g} Hz；建议 dt ≤ {recommend:.2g} s（当前 {dt:.2g} s）')
