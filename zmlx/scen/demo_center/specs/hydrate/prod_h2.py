"""hydrate/prod_h2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物降压开采（水平二维）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////b1///y+f3k8fzj9//j8Pzj8Prf6vrY6Pq9wcuFpc9/g5YUTpmtDxsAHod6EfNHAAABFUlEQVR42mNgGAXEgt2rd+/aDSRW7d61Gp0NVvB37d1bd++svXv67u2zd5HZa+6eXwCUZ/qA23DeDUCC8cCMmR2dMzpndswEE8hssAKGC2VpOIAHRMEHN1wKMngECCggZEIm1JFt+BUwfEjDbcUCCh0JteJCGsWOxOOGCaQ7MqMd0w3IkZUeGlqG15GlUSfC0BUwIVsR+u5daxuSGwrQ3JAR9e7dU2QFDWgmoCnA4gagFVPb8PmiNAbTkSjhAPQmgYCqaCclPRAbm4TSw2i+INqRLriABzRfMBgwKDMwGTAYMTArwNhKILYRxJH//5//f+f/3/P/z/7/cx+NDbaCSQGoScmAmZnByIAZzjYAsY1Gq5khBQBQjf4FU4PUOAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：矩形储层中心一口生产井降压，看水合物分解产气'

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 200)),
    'x_max': dict(label='x 方向半宽', unit='m', group='几何', range=(2, 200)),
    'y_max': dict(label='y 方向半宽', unit='m', group='几何', range=(2, 200)),
    's_hyd': dict(label='水合物饱和度', group='初始条件', range=(0, 1)),
    'p_res': dict(label='储层初始压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    'p_well': dict(label='井底压力', unit='Pa', group='压力', range=(100000.0, 100000000.0), style='log'),
    't_res': dict(label='初始温度', unit='K', group='初始条件', range=(250, 350)),
    'perm': dict(label='储层渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进', range=(0.001, 100000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(100.0, 100000000.0), style='log'),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：水平矩形储层 + 中心生产井.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``p_res`` /
            ``p_well`` / ``jx`` / ``jy``）。

    Returns:
        callable: ``on_figure(fig)``。

    Created by hydrate-b, 2026-11-26.
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看分解产气）')
        ax.axis('off')
        try:
            x_max = float(options['x_max'])
            y_max = float(options['y_max'])
            p_res = float(options['p_res'])
            p_well = float(options['p_well'])
        except (KeyError, TypeError, ValueError):
            ax.text(0.5, 0.5, '参数不完整', ha='center', va='center',
                    transform=ax.transAxes)
            return
        if x_max <= 0 or y_max <= 0:
            ax.text(0.5, 0.5, '尺寸必须为正', ha='center', va='center',
                    transform=ax.transAxes)
            return
        ax.add_patch(Rectangle((-x_max, -y_max), 2 * x_max, 2 * y_max,
                               facecolor='#e8f0f8', edgecolor='gray', lw=1.2))
        # 四周边界：定压 / 定温
        ax.add_patch(Rectangle((-x_max, -y_max), 2 * x_max, 2 * y_max,
                               fill=False, edgecolor='#4575b4', lw=2.0,
                               linestyle='--'))
        ax.text(0, -y_max, f'外边界定压 {p_res / 1e6:g} MPa ',
                ha='right', va='bottom', fontsize=7, color='#4575b4')
        # 中心生产井
        ax.plot([0], [0], marker='o', markersize=10, color='#e05555')
        ax.text(0, 0, f' 生产井 {p_well / 1e6:g} MPa', ha='left', va='center',
                fontsize=9, color='#e05555')
        ax.text(0, -y_max * 1.08,
                f'x ∈ [{-x_max:g}, {x_max:g}] m，y ∈ [{-y_max:g}, {y_max:g}] m；'
                f'{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-x_max * 1.1, x_max * 1.1)
        ax.set_ylim(-y_max * 1.25, y_max * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出压降幅度与网格分辨率（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``jx`` / ``jy`` /
            ``p_res`` / ``p_well`` / ``s_hyd``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by hydrate-b, 2026-11-26.
    """
    try:
        x_max = float(options['x_max'])
        y_max = float(options['y_max'])
        jx = float(options['jx'])
        jy = float(options['jy'])
        p_res = float(options['p_res'])
        p_well = float(options['p_well'])
        s_hyd = float(options['s_hyd'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or y_max <= 0 or jx <= 0 or jy <= 0:
        return ''
    return (f'单元 {2 * x_max / jx:.2f} × {2 * y_max / jy:.2f} m；'
            f'压降 {p_res / 1e6:g} → {p_well / 1e6:g} MPa'
            f'（差 {(p_res - p_well) / 1e6:g} MPa）；水合物饱和度 {s_hyd:g}')
