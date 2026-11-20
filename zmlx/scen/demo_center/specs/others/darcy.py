"""others/darcy.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '达西定律验证（重力驱动）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////o///e9v/c8v/P5vnJ3fbK3fDK3e/F2Oy5x9apsbqarb+cqbWkoJ2joJ1ucXVKjXmMAAAATklEQVR42mNgGG5g/X8o+IVDwWtVFzAI2odDwW31NDAo2ovLBAuIguZ9owpGFYwqGFUwqoAsBbct0suBoKwZZ0krYgwGjvvILe1HAU0BAHMM59Qz4gPtAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：水柱在重力下自顶向底渗流，底部检测到示踪流体即停止'


OPTIONS = {
    'nx': dict(label='x 方向网格数', group='网格', range=(3, 100)),
    'nz': dict(label='z 方向网格数', group='网格', range=(5, 500)),
    'width': dict(label='x 方向宽度', unit='m', group='几何', range=(0.1, 100)),
    'height': dict(label='z 方向高度', unit='m', group='几何', range=(0.1, 100)),
    'porosity': dict(label='内部孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-10), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='物性', range=(-100, 100)),
    'step_max': dict(label='最大步数', group='求解', range=(1, 1000000000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：直立水柱 + 顶/底开放边界 + 重力.

    Args:
        options: 参数字典（至少含 ``nx`` / ``nz`` / ``perm`` / ``gravity_z``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看示踪流体运移）')
        ax.axis('off')
        ax.add_patch(Rectangle((0.35, 0.05), 0.3, 0.9, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.2))
        ax.text(0.5, 0.95, '顶部开放边界', ha='center', va='bottom',
                fontsize=8, color='#4575b4')
        ax.text(0.5, 0.04, '底部开放边界（检测示踪剂）', ha='center',
                va='top', fontsize=8, color='#4575b4')
        ax.annotate('', xy=(0.5, 0.12), xytext=(0.5, 0.85),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 1.6})
        ax.text(0.56, 0.5, f'g = {float(options["gravity_z"]):g} m/s²',
                ha='left', va='center', fontsize=8, color='#e05555')
        ax.text(0.5, -0.02,
                f'{int(options["nx"])} × {int(options["nz"])} 网格；'
                f'K = {float(options["perm"]):g} m²',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.12, 1.05)

    return on_figure


def hint(options):
    """按达西定律估算穿透时间（纯提示，不参与计算）.

    ``Q = Δp·k·S/(L·μ)``，其中 Δp 取水柱重力 ``ρgL``，穿透时间
    ``t = V/Q``（V 为孔隙体积）。

    Args:
        options: 参数字典（至少含 ``width`` / ``height`` / ``porosity`` /
            ``perm`` / ``gravity_z``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        width = float(options['width'])
        height = float(options['height'])
        porosity = float(options['porosity'])
        perm = float(options['perm'])
        g = abs(float(options['gravity_z']))
    except (KeyError, TypeError, ValueError):
        return ''
    if width <= 0 or height <= 0 or porosity <= 0 or perm <= 0 or g <= 0:
        return ''
    # 用水的密度 1000 kg/m³、粘度 1e-3 Pa·s
    q = 1000.0 * g * height * perm * (width * 1.0) / (height * 1.0e-3)
    v = width * height * porosity
    t = v / q
    return (f'达西流量 Q ≈ {q:.2e} m³/s，孔隙体积 ≈ {v:.2g} m³；'
            f'理论穿透时间 ≈ {t:.2e} s（{t / 86400:.2f} 天）')
