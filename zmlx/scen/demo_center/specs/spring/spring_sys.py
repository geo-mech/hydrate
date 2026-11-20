"""spring/spring_sys.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '弹簧系统：残余应力波'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////f6///08/Lb19vQqaGCnL3sfn7sfHxxgpfpcHDmYGBUZ4IhPGwHIV0ABE9nzG5wAAAB9klEQVR42mNgGImAUdgRnzTLnPv/5r09KoBLPub9g9xpbPeO/gnALu877ZoBmHHvL1YVNv8dYMyEswaY8qxnLyM4+T8xFcQja2K5MwHDgL+opp5BVxB3AZV/Hs0I1gNoGnjRXCF3Ad1IT1Svnk9AV8D2AMWGNxi+YvuKzOPBEnD3kaPEH26DMNy3Zsj+mA8VZo7avasEKsaE5G7Gv1BG9I72itUFUEd8QXLjZAjNvqOio6N8F8RyJqSQ4IHGYzRQvqOjqgHCu4sUbBA/M+8AyXe0b4WIcsKjn4EPEtDsy8EKOrqgCQihQB7iIy6IfEc1xE/5iMD2hFDWFVAFEBl/hAIfiBZvVAV2AegBiWYCMyIo7SEKpGFugLjOLwDdkRwroAogIZXvgB6ZrNsh4bAcmkYQqZQHatsqiCM2Q3i5SHEBjRdrUEi1dwdgJBLmP9DssLu9vLwKGtIsyEnqGpRm371r93ao1TwfkRRMgTFEwkNhTrM/gDfVA01ATvec3zDkmXNQuG8xFPB+QeFGYijIR81ZnM/QFeShZxO0vOdzBE2B7APU8u69A7qjj6AYwfcEw1E6f5H0qPlgKcXiLyjAc/b7Q9iK2ZNvoWa48F/BWpCynv9s5syg7JD3/yiOopg55v5/mf9f74bgLs1FQmdODTVgGAW0AAAO6KaYm5+fyAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心区域弹簧预拉伸，外圈固定，看应力波如何传播'


OPTIONS = {
    'fixed_r': dict(label='固定边界半径', unit='m', group='几何', range=(0.1, 0.5)),
    'stress_r': dict(label='残余应力区半径', unit='m', group='几何', range=(0.01, 0.45)),
    'stretch': dict(label='初始拉伸倍数', group='物性', range=(1, 1.2)),
    'k': dict(label='弹簧刚度', group='物性', range=(0.001, 1000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 1), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'damping': dict(label='速度衰减因子', group='时间推进', range=(0.5, 1)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + 中心残余应力区 + 外圈固定边界.

    Args:
        options: 参数字典（至少含 ``stress_r`` / ``fixed_r`` / ``stretch``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        ax.add_patch(Circle((0, 0), float(options['fixed_r']), fill=False,
                            edgecolor='#4575b4', lw=2.0, linestyle='--'))
        ax.add_patch(Circle((0, 0), float(options['stress_r']),
                            facecolor='#e05555', edgecolor='none', alpha=0.5))
        ax.text(0, 0, f'预拉伸\n×{float(options["stretch"]):g}', ha='center',
                va='center', fontsize=9)
        ax.text(0, 0.53, '固定边界（质量→∞）', ha='center', va='bottom',
                fontsize=8, color='#4575b4')
        ax.text(0, -0.58, f'阻尼 {float(options["damping"]):g}，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.65)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出固定边界半径与残余应力区半径（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``fixed_r`` / ``stress_r`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        fr = float(options['fixed_r'])
        sr = float(options['stress_r'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if fr <= 0 or sr <= 0 or dt <= 0:
        return ''
    return (f'固定边界 r > {fr:g} m，残余应力区 r < {sr:g} m；'
            f'总推进 {dt * n:g}（{n} × {dt:g}）')
