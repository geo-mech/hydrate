"""others/test/case_01.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '一维达西渗流'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8///y+P/t9/7o8fzh7fnZ5/XR4vPI3O++1Ou30OivyeWWs9hpk8c8cbQjXKh6OkNuAAAA0UlEQVR42mNgGAWjYDgCnv/YwfsDUAV8L06f3rNnz+lTZ/bs2X36NJA8DRaY9wCm4EBDgRkHS0BBiDibUkKBKzurY0GSGrsoD1zBwS1bK709pm6eEWVZNmVLR7Rl2+LllVYRNggTFi/JtDJvWdQepZk2eXGHl0bppGmZWqMKaKDg4pZtVdERU7fMyPYqX7p1ZrRn25LlVd6ZPnAFGwICmFkZFQIUWJgZDAIEWZkYHAyYWRi54Qr+vsMK7sMUsJ45s+fMaSgBY4LIgNHcNgpGJgAAwZ/3o6c/WNgAAAAASUVORK5CYII='
# ** tip = '填参数后计算：左端 3 MPa、右端 1 MPa 的一维管道压力分布，验证达西定律'

OPTIONS = {
    'n': dict(label='x 方向节点数', group='网格', range=(5, 500)),
    'length': dict(label='管道长度', unit='m', group='几何', range=(1.0, 1000.0)),
    'p_left': dict(label='左端压力', unit='Pa', group='边界',
                   style='log', range=(100000.0, 100000000.0)),
    'p_right': dict(label='右端压力', unit='Pa', group='边界',
                    style='log', range=(100000.0, 100000000.0)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性',
                         style='log', range=(10000000.0, 10000000000.0)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1e-18, 1e-12)),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.01, 1.0)),
    'density': dict(label='水的密度', unit='kg/m³', group='流体',
                    range=(900.0, 1100.0)),
    'viscosity': dict(label='水的粘度', unit='Pa·s', group='流体',
                      style='log', range=(1e-5, 1e-2)),
    'time_days': dict(label='模拟时长', unit='天', group='求解控制',
                      range=(0.1, 10000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：一维管道 + 两端定压 + 内部网格.

    Args:
        options: 参数字典（至少含 ``n`` / ``length`` / ``p_left`` /
            ``p_right``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力分布）')
        ax.axis('off')

        ax.add_patch(Rectangle((0.1, 0.4), 0.8, 0.2, facecolor='#e8f0f8',
                               edgecolor='#4575b4', lw=1.6))
        # 内部网格线（最多画 20 条，避免参数很大时糊成一片）
        n = min(int(options['n']), 20)
        for i in range(1, n):
            x = 0.1 + 0.8 * i / n
            ax.plot([x, x], [0.4, 0.6], color='#a8c4e0', lw=0.6)
        # 两端定压（大孔隙体积）
        ax.text(0.1, 0.66, f'左端 p = {float(options["p_left"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.text(0.9, 0.66, f'右端 p = {float(options["p_right"]) / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.annotate('', xy=(0.85, 0.5), xytext=(0.15, 0.5),
                    arrowprops={'arrowstyle': '->', 'color': '#4575b4',
                                'lw': 1.4})
        ax.text(0.5, 0.3,
                f'管道长度 {float(options["length"]):g} m；'
                f'{int(options["n"])} 个节点（一维，截面 1 m × 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0.15, 0.85)

    return on_figure


def hint(options):
    """给出压力扩散时间与达西流速估计（纯提示，不参与计算）.

    压力扩散时间按 ``t ≈ μ φ L² / (k K)`` 估计，达西流速按
    ``q = k Δp / (μ L)`` 估计。

    Args:
        options: 参数字典（至少含 ``length`` / ``p_left`` / ``p_right`` /
            ``porosity`` / ``pore_modulus`` / ``perm`` / ``viscosity`` /
            ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        p_left = float(options['p_left'])
        p_right = float(options['p_right'])
        porosity = float(options['porosity'])
        pore_modulus = float(options['pore_modulus'])
        perm = float(options['perm'])
        viscosity = float(options['viscosity'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if (length <= 0 or porosity <= 0 or pore_modulus <= 0 or perm <= 0
            or viscosity <= 0 or time_days <= 0):
        return ''
    t_diff = viscosity * porosity * length ** 2 / (perm * pore_modulus)
    q = perm * abs(p_left - p_right) / (viscosity * length)
    return (f'压力扩散时间 ≈ {t_diff / 86400:.2f} 天（模拟 {time_days:g} 天）；'
            f'达西流速 ≈ {q:.2e} m/s')
