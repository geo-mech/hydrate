"""``others/co2.py`` 的界面配置（CO₂ 水平井注入 + 水合物成藏）。

``others/co2.py`` 本身只是把 ``zmlx.demos.hydrate.co2.main`` 转发出来，所以参数表
与 ``specs/hydrate/co2.py`` 一致；这里独立写一份（spec 不能 import 其它 spec），
只把标签页标题与提示改成 others 版的说法。

参数默认值仍在入口函数签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '水合物成藏：CO₂ 水平井注入（others）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////v/9u7w///i///Z8P7V6PzV6PnR7f/P5PrA4//F3PbBucOksb+Wd4BRL2Hdk/VBAAAA5ElEQVR42mNgoBzwnr2LE9y5BFQg27UKJ1ixB6SgG4+C7YRM2E1IAdiE1bgVrAK5gZvZGCcwCALK/8cLNjAw7Dt7Bgru3jmDDt4CreDDZ8UdkALPmRDQce5k50xUsAWswDINAuLevUstS0MBk5EVlJx79+4JXgXv3r17moZHQSpQwfNwAia8aKfEDRlAX2zFpyA97N1rd3yOTCt1dS3DqyC9rDwNrwIsYFTBqIJRBcNcQTkqwFDgggZCESAZpOD/H7QSPgxhQgpQAQ9GFfEOCTxnYGD6/4lREAkICKBXrHoMgx4AALiqFQFdctA9AAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：水平井向海底地层注入 CO₂，浮力下向上运移并生成 CO₂ 水合物（逻辑同 hydrate/co2.py）'

OPTIONS = {
    'mass_rate': dict(label='注入质量速率', unit='kg/s', group='注入',
                      style='log', range=(1.0e-6, 1.0e-2)),
    'years_inj': dict(label='注入年限', unit='年', group='注入',
                      range=(0.1, 200.0)),
    'depth_inj': dict(label='注入深度', unit='m', group='注入',
                      range=(50.0, 500.0)),
    'co2_temp': dict(label='注入 CO₂ 温度', unit='K', group='注入',
                     range=(200.0, 373.0)),
    'years_max': dict(label='最长模拟时间', unit='年', group='时间推进',
                      range=(1.0, 1000.0)),
    'p_seabed': dict(label='海底压力', unit='Pa', group='海底边界',
                     style='log', range=(2.0e6, 3.0e7)),
    't_seabed': dict(label='海底温度', unit='K', group='海底边界',
                     range=(273.0, 300.0)),
    'grad_t': dict(label='地温梯度', unit='K/m', group='海底边界',
                   range=(0.0, 0.2)),
    'perm': dict(label='地层渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-11)),
    'free_h': dict(label='免成藏区高度', unit='m', group='物性',
                   range=(0.0, 30.0)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性',
                      range=(0.1, 10.0)),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.01, 2.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：海水 / 海底面 / 注入水平井 / 运移方向.

    Args:
        options: 参数字典（至少含 ``depth_inj`` / ``free_h``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')
        try:
            depth = float(options['depth_inj'])
            free_h = float(options['free_h'])
        except (KeyError, TypeError, ValueError):
            depth, free_h = 200.0, 5.0
        depth = max(10.0, depth)
        L = 300.0
        top = 30.0

        # 海水层 + 地层
        ax.add_patch(Rectangle((0, -depth), L, depth + top,
                               facecolor='#dbe7f3', edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, 0), L, top, facecolor='#cfe3f5',
                               edgecolor='none'))
        ax.axhline(0, color='#2b6cb0', lw=1.6)
        ax.text(L * 0.02, top * 0.45, '海水', fontsize=9, color='#2b6cb0')
        ax.text(L * 0.02, -depth * 0.08, '海底地层', fontsize=9, color='#555555')

        # 免成藏缓冲带
        if free_h > 0:
            ax.add_patch(Rectangle((0, -free_h), L, free_h,
                                   facecolor='#f2d7d5', edgecolor='none',
                                   alpha=0.8))
            ax.text(L * 0.98, -free_h * 0.55, f'不生成水合物 {free_h:g} m',
                    ha='right', va='center', fontsize=8, color='#a03030')

        # 注入水平井
        y = -depth
        ax.plot([0, L * 0.55], [y, y], color='#c0392b', lw=3.0,
                solid_capstyle='round')
        ax.plot([0], [y], marker='o', ms=7, color='#c0392b')
        ax.text(0, y - depth * 0.04, 'CO2 注入井', fontsize=9, color='#c0392b')

        # 运移方向
        for x in (L * 0.25, L * 0.45):
            ax.annotate('', xy=(x, -free_h - depth * 0.05),
                        xytext=(x, y + depth * 0.03),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})
        ax.add_patch(Circle((L * 0.35, -free_h - depth * 0.12), L * 0.06,
                            facecolor='#e05555', edgecolor='none', alpha=0.6))
        ax.text(L * 0.35, -free_h - depth * 0.12, 'CO2 水合物',
                ha='center', va='center', fontsize=8, color='white')

        ax.set_xlim(-L * 0.03, L * 1.02)
        ax.set_ylim(-depth * 1.08, top * 1.15)
        ax.set_aspect('auto')

    return on_figure


def hint(options):
    """给出注入总量、注入点初始温度 / 压力与运移距离（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``mass_rate`` / ``years_inj`` /
            ``depth_inj`` / ``t_seabed`` / ``grad_t`` / ``p_seabed``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        mass_rate = float(options['mass_rate'])
        years = float(options['years_inj'])
        depth = float(options['depth_inj'])
        t_seabed = float(options['t_seabed'])
        grad_t = float(options['grad_t'])
        p_seabed = float(options['p_seabed'])
    except (KeyError, TypeError, ValueError):
        return ''
    if mass_rate <= 0 or years <= 0 or depth < 0:
        return ''
    mass = mass_rate * years * 365.0 * 24.0 * 3600.0
    t = t_seabed + grad_t * depth
    p = p_seabed + 1.0e4 * depth
    return (f'注入总量约 {mass / 1e3:.3g} t；注入点初始 {t:.1f} K / '
            f'{p / 1e6:.3g} MPa；注入点距海底 {depth:g} m'
            f'（参数表来自 hydrate/co2.py 的 main）')
