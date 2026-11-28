"""``hydrate/co2_cylinder.py`` 的界面配置。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '水合物成藏：CO₂ 直井注入（柱坐标）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////Xw///58+jS9f/X6v7W6v3W6vvE6v/U5vnD6P/D4//A5f/Q0uGUprmbVG6ANCGUAAAA/klEQVR42mNgIAj46aDg3jvc4DFIgccqnGDJWbCC3TjBjlEFI09Bz54zOAFYgRJuoBDMwMDy/h0+oEBAwT8FoBXCxgggIGgogMQ3NAa5wfYuHBjf/////2UE//JbkAKXNBhIAcn//48QSIIomAblpvuC5f9/c4cpmISqYMp8iIL/OBW8hyq4Mg27gpT/BBRMIajgPlSBKw43pPpD5P964lCQ6QK1IQ2HgrQp4IB46YZTQWaI5927V1zKcCpIy0xxcXGdmYZbQVrmzJlIPCwK0MCoAuoqcCVowkycAKzg/yc82R+ogPf/fzy5+y9IwV9lY5zAAGTFg0FQsTLQGAAAwBOL7z0oo+wAAAAASUVORK5CYII='
# ** tip = '填参数后计算：柱坐标（r-z）下直井向海底地层注入 CO₂，浮力下向上运移并生成 CO₂ 水合物'

OPTIONS = {
    'mass_rate': dict(label='注入质量速率', unit='kg/s', group='注入',
                      style='log', range=(1e-5, 1.0)),
    'years_inj': dict(label='注入年限', unit='年', group='注入',
                      range=(0.01, 5.0)),
    'depth_inj': dict(label='注入深度', unit='m', group='注入',
                      range=(20.0, 500.0)),
    'co2_temp': dict(label='注入 CO₂ 温度', unit='K', group='注入',
                     range=(200.0, 373.0)),
    'years_max': dict(label='最长模拟时间', unit='年', group='时间推进',
                      range=(0.05, 50.0)),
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
    """画出**模型设置示意图**：海水 / 海底面 / 直井注入点 / 轴对称径向范围.

    Args:
        options: 参数字典（至少含 ``depth_inj`` / ``free_h``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（柱坐标 r-z；点「开始计算」查看运移成藏）')
        ax.axis('off')
        try:
            depth = float(options['depth_inj'])
            free_h = float(options['free_h'])
        except (KeyError, TypeError, ValueError):
            depth, free_h = 30.0, 3.0
        depth = max(10.0, depth)
        R = 40.0  # 默认网格的径向范围，仅用于示意
        top = 20.0

        # 海水层 + 地层
        ax.add_patch(Rectangle((0, -depth), R, depth + top,
                               facecolor='#dbe7f3', edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, 0), R, top, facecolor='#cfe3f5',
                               edgecolor='none'))
        ax.axhline(0, color='#2b6cb0', lw=1.6)
        ax.text(R * 0.03, top * 0.55, '海水', fontsize=9, color='#2b6cb0')
        ax.text(R * 0.03, -depth * 0.08, '海底地层', fontsize=9, color='#555555')

        # 免成藏缓冲带
        if free_h > 0:
            ax.add_patch(Rectangle((0, -free_h), R, free_h,
                                   facecolor='#f2d7d5', edgecolor='none',
                                   alpha=0.8))
            ax.text(R * 0.97, -free_h * 0.55, f'不生成水合物 {free_h:g} m',
                    ha='right', va='center', fontsize=8, color='#a03030')

        # 井轴（r = 0）与注入点
        ax.axvline(0.0, color='#c0392b', lw=2.2)
        ax.plot([0], [-depth], marker='o', ms=7, color='#c0392b')
        ax.text(R * 0.06, -depth * 1.12, f'直井注入点（深 {depth:g} m）',
                fontsize=9, color='#c0392b')

        # 运移方向 + 水合物
        for x in (R * 0.35, R * 0.65):
            ax.annotate('', xy=(x, -free_h - depth * 0.05),
                        xytext=(x, -depth + depth * 0.05),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})
        ax.add_patch(Circle((R * 0.5, -free_h - depth * 0.15), R * 0.14,
                            facecolor='#e05555', edgecolor='none', alpha=0.6))
        ax.text(R * 0.5, -free_h - depth * 0.15, 'CO₂ 水合物',
                ha='center', va='center', fontsize=8, color='white')

        ax.set_xlim(-R * 0.03, R * 1.02)
        ax.set_ylim(-depth * 1.18, top * 1.15)
        ax.set_aspect('auto')

    return on_figure


def hint(options):
    """给出注入总量、注入点初始温度 / 压力（纯提示，不参与计算）.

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
            f'{p / 1e6:.3g} MPa；注入点距海底 {depth:g} m')
