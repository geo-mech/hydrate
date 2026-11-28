"""``others/capillary.py`` 的界面配置（毛管压力驱动的气-水两相再分布）。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '毛管压力驱动：五岩性气-水运移'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////L/+Pb4+/b39Ofg+/bg9Of07un35Ofw5PDf7vDn5P3j2+XDzNCdstdzX31uzhlZAAABvElEQVR42u3Vz0sCQRQH8D0YRatZIHiqpGvQDzqWlCXUrUPHEA9mXYIQgk6BtzYo+iu8KYnXgTAoKGrTiEJkxk1BkMpVA0+5O627a271loigk9/TsPNhmJl9w2OYf4lolmdtnpUM38rEEFEHj5MDHzEMB/pzOsivG7LTTggCG952OuAvYMWx7V00B8GpzTlmzaMgGATdVElRXnOagBnaiImCZKncwiAgFN3yUkSoOnMOELgbUTFDSIRahvPbAAhuZYnEK5XmT3uIAwAB6uNLzVLka97lUwD46ljYbYJ72jMIgdl6hh42wYNg8dQgkMWYV8v9eCHUcHwHfoIlDfjToTMFeL4CHktEB0nRaSj7Aqdm/Bq/6OAuLo8ilNBfVm9eA3ackfU9oMQVQij+FdQzsnoKLLDoFQC2OrnhtXuw9lUBEJZjR+pNXr+hMRYCqShfUv9FNUkhoGwiWsGEnNNpawFBIEzvh8oH56kqoy7wHXA2ejdbFCRWVhcAQNjerMmK+MaaAC7cTS4nTuLaPAS4PdcqSiBkDrh91E4H/BYULmDQququx5F25g1jV+tdND51GUP3EX/qWU9MJ628A+h3GxrF01qoAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：中心泥岩圆 + 四种砂岩象限各用一条毛管压力曲线，看气-水在毛管力下再分布'

import math

OPTIONS = {
    'n': dict(label='每方向网格数', group='网格', range=(10, 300)),
    'radius': dict(label='圆区半径', unit='m', group='几何', range=(1.0, 50.0)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性',
                   style='log', range=(1.0e5, 1.0e8)),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250.0, 400.0)),
    'dt': dict(label='毛管力时间步长', unit='s', group='时间推进',
               style='log', range=(1.0e2, 1.0e8)),
    'step_max': dict(label='迭代步数', unit='步', group='时间推进', range=(1, 5000)),
    'show_every': dict(label='绘图 / 输出间隔', unit='步', group='时间推进',
                       range=(1, 200)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：100m×100m 区域 + 中心泥岩圆 + 四个砂岩象限 + 初始水区.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``n`` / ``radius``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看毛管力驱动的再分布）')
        ax.axis('off')

        radius = float(options['radius'])
        # 区域固定 100 m × 100 m（x / y 方向 0~100）
        ax.add_patch(Rectangle((0, 0), 100, 100, facecolor='#eef4fa',
                               edgecolor='#4575b4', lw=1.5))
        # 四个砂岩象限（曲线 1~4）
        for (x, y, name, color) in ((25, 25, 'sand_J', '#f6e2e2'),
                                    (25, 75, 'sand_K', '#e2f0e2'),
                                    (75, 25, 'sand_P', '#e7e2f6'),
                                    (75, 75, 'sand_T', '#f6f0e2')):
            ax.add_patch(Rectangle((x - 25, y - 25), 50, 50, facecolor=color,
                                   edgecolor='none', alpha=0.7))
            ax.text(x, y, name, ha='center', va='center', fontsize=9,
                    color='#555555')
        # 中心泥岩圆（曲线 0）
        ax.add_patch(Circle((50, 50), radius, facecolor='#d9d9d9',
                            edgecolor='#a03030', lw=1.5, alpha=0.85))
        ax.text(50, 50, f'mud\nr = {radius:g} m', ha='center', va='center',
                fontsize=8, color='#a03030')
        # 初始含水区（以 (60, 50) 为中心、同半径的圆）
        ax.add_patch(Circle((60, 50), radius, fill=False, edgecolor='#2b6cb0',
                            lw=1.2, ls='--'))
        ax.text(60, 50 - radius * 0.78, '初始含水区', ha='center', va='top',
                fontsize=8, color='#2b6cb0')

        ax.text(50, -5, f'{100 / int(options["n"]):.2f} m 单元；'
                        f'{int(options["n"])} × {int(options["n"])} 网格；'
                        f'圆区半径 {radius:g} m',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-5, 105)
        ax.set_ylim(-14, 105)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出单元尺寸与初始含水区占比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n`` / ``radius`` / ``dt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n = int(options['n'])
        radius = float(options['radius'])
        dt = float(options['dt'])
        step_max = int(options['step_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n < 1 or radius <= 0 or dt <= 0 or step_max < 1:
        return ''
    area = math.pi * radius ** 2
    return (f'单元 {100.0 / n:.2f} m（圆区半径 ≈ {radius / (100.0 / n):.0f} 个单元）；'
            f'含水区占面积 {min(area / 1e4, 1.0) * 100:.1f}%；'
            f'当前推进 {dt * step_max:.2e} s')
