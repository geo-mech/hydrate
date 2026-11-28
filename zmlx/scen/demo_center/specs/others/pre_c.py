"""``others/pre_c.py`` 的界面配置（降压开采：圆形径向网格版）。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '压降漏斗：中心定压生产（圆形径向网格）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////n9P7W7v3Y6vzV6fvV5vnT5vnQ5PjM4fbI3vTC2vHA1/C91u661O2oxeUjL4gqxcqVAAAE20lEQVR42t1Vb0wbdRi+ZZkjTCiLMTrjgvrFxMRtptdr765lH650QMWYtMWtYNRce51xS0wKx59BsqQY6HWNzkJCGWXqsdGygi5FgW4wk25Zaanp7LB3BzeLxihmW+sHTYzuziNQKIP50Q++Xy6/vE/ee95/zwsA/7HtvC8Iy492F4urJjzCLxOFWyvfQVE8tL0/s+Op4De8fy+QFV/f6i8Vk4/NxPoamqkZBjgobgWImeIFs0GLmjCkjS/7cAuPbK6U1cJDhJ4kXGD1TFk289APhJ08TdhClagR8+pwN1vy0E+yGZ/jphVjr47Fp9Kg9XbtF+W5TQH+Lr6hcynDnA2ta1mYhIfw4N5NIc5n7kEEsuBxQiip9FAJiICXygtZCMUjnbgvpWuv05M1Pfh0r/W9gZIHBTXKuUFGHeo/0kCiZAN5nPZpGeTrbAHFvfOEnoHeJOBOfaMZUjcp5yx4VLZBU9jTSaDf6arpem4szOOUzsjriJP7flvPIXcHtAQ0nfa5qQiCjYykTB3EvEWdWc9DlmFjqoiJUfHyCXVjBGGhtLZfxd56qyxPYXfk2DRI6mOIJ4AoIu3wlUZCHbOfWSchljTho8MQ/JMyVV/rPDsp5yFFMELUluYBf+2HbJEO2qVxuAZ9vln65Lu0z+PX6U8/yHP0gtVD2oEUlB6sqUE0N6JyvrfSBSqSYr5Md/01IIFwjorePmer8zVH2xxkRY6OLGXzScxTiT6DXhnzT3gXud6JAIvY33CznsvX1gBLKYxyxcJy+Bfz9BzPNd+Tw2zc6cH8stOrACzU6AdNi1eoqnPsCy8mvAgVTxugGxZKttrQw08P2Sdt+HjL2JS7L/trh38sar9oa/7S2rEGuFbkwGhQTsth5fQBUXyJUb6DXZTe2Ktrlfp+PzvFXQpz4URf+KAophkfO7Ww8h7LRyge7mK6u5mutlZeAnDLbb1drPTuduc57PYYhhUYDbkD7gOi8PLw6MVXPJXaEHZiDSCTjzcGQOPiVVdV8NuZH0a9yLn4vEG3kYXsVspAtcXi8n3LZv5jN3d08YlqLtbt0fplH61VMtU647WjyvBX/n6e670+EkXsx32s49Pz670I1IMEHPdU9Pidrd4KR3sQsqAt4XwvSnMBEOnBz/yoiA5Wm2s0EzelbupObXQT+HNlHtrHKY3DPej2xUMdVXRQmoea08L6RJF4cBJCfoZSDSeps1GQVygvFU5Utog+lgAJ/Sy8MpOhdtWchdCwuHt9JmUZJq4KmRg4IU1103WEg9LGfpi5XH5oYy8M+KzGgyf8IQQLXEoZO+rmLZqNvQCEx5sINK2rok9xo2HeTunqElai9snfN3Zz520ClXaThDtPfGCGakkFr8VnC3ZTlhtQMGqagqTtJtRkVchtTSPJbKE+7OnvMQ6s6oNUs6sXTKd8RYVCl03ehQiUc7RCevKIpy2hkBRGVihSpX88E6lrV8VYE2I8zkXhHtxXtlnmxE9G7VGjgpNUbpYBbSl9clMAiaawa+EzwkZXoqShT4efmd0tblVaZkVpUdLqAlUzz2VzDwF2iclnObOhEm0yIsf4Q4eFba7B20V3prr0NucYW1a+jdoD5dK92Je4w3PPA5+LSWBbhPA+sAMAKsTt/Ss35d9vlmQlWVG8D/wP7R9Q9Hft07wjcwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：约 10000 单元圆盘网格、井点附近加密，看近井压力梯度如何发展'

OPTIONS = {
    'scale': dict(label='网格缩放（圆盘半径）', unit='m', group='网格',
                  range=(1.0, 500.0)),
    'p_init': dict(label='初始 / 边界压力', unit='Pa', group='压力',
                   style='log', range=(1.0e5, 1.0e8)),
    'p_well': dict(label='井底压力', unit='Pa', group='压力',
                   style='log', range=(1.0e4, 1.0e8)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'porosity': dict(label='内部孔隙度', group='物性', range=(0.01, 0.6)),
    'temperature': dict(label='初始温度', unit='K', group='物性', range=(250.0, 400.0)),
    'dt_min': dict(label='最小步长', unit='s', group='时间推进',
                   style='log', range=(1.0e-3, 1.0e5)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进',
                   style='log', range=(1.0e3, 1.0e9)),
    'cfl': dict(label='CFL 数', group='时间推进', range=(0.01, 2.0)),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进',
                      range=(0.1, 1000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘径向网格（井点加密）+ 中心井 + 外缘恒压.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``scale`` / ``p_init`` / ``p_well``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        import math

        from matplotlib.patches import Circle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压降漏斗）')
        ax.axis('off')

        radius = float(options['scale'])
        if radius <= 0:
            radius = 50.0
        # 圆盘 + 外缘恒压边界
        ax.add_patch(Circle((0, 0), radius, facecolor='#dbe7f3',
                            edgecolor='#4575b4', lw=2.5))
        # 径向网格示意：同心圆由密到疏（近井加密）
        for f in (0.08, 0.18, 0.32, 0.5, 0.72, 0.9):
            ax.add_patch(Circle((0, 0), radius * f, fill=False,
                                edgecolor='#b9cfe3', lw=0.6))
        # 径向辐射线
        for k in range(24):
            ang = 2.0 * math.pi * k / 24.0
            ax.plot([0.06 * radius * math.cos(ang), radius * math.cos(ang)],
                    [0.06 * radius * math.sin(ang), radius * math.sin(ang)],
                    color='#b9cfe3', lw=0.6)
        # 汇流箭头
        for k in range(4):
            ang = math.pi / 2.0 * k
            ax.annotate('',
                        xy=(0.12 * radius * math.cos(ang),
                            0.12 * radius * math.sin(ang)),
                        xytext=(0.45 * radius * math.cos(ang),
                                0.45 * radius * math.sin(ang)),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})
        ax.plot([0], [0], marker='o', ms=10, color='#e05555')
        ax.text(0, 0, ' 生产井', ha='left', va='center', fontsize=9,
                color='#e05555')
        ax.text(0, radius * 0.94,
                f'外缘恒压 {float(options["p_init"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#4575b4')
        ax.text(0, -radius * 0.1,
                f'井底 {float(options["p_well"]) / 1e6:g} MPa',
                ha='center', va='top', fontsize=9, color='#e05555')
        ax.text(0, -radius * 1.12,
                f'约 10000 单元圆盘，缩放系数 {float(options["scale"]):g}'
                f'（半径约 {radius:g} m）；模拟 '
                f'{float(options["time_days"]):g} 天',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-radius * 1.1, radius * 1.1)
        ax.set_ylim(-radius * 1.2, radius * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按径向扩散量级估计压降传播半径与近井单元密度（纯提示，不参与计算）.

    用 ``L ≈ sqrt(K·t / (μ·φ·c_t))`` 估算压力扰动在 ``time_days`` 天内传多远，
    其中 ``μ`` 取甲烷 1.5e-5 Pa·s、``c_t`` 取 1/p_init（气体压缩系数）。

    Args:
        options: 参数字典（至少含 ``scale`` / ``perm`` / ``porosity`` /
            ``p_init`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        radius = float(options['scale'])
        perm = float(options['perm'])
        porosity = float(options['porosity'])
        p_init = float(options['p_init'])
        days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if radius <= 0 or perm <= 0 or porosity <= 0 or p_init <= 0 or days <= 0:
        return ''
    t = days * 86400.0
    vis = 1.5e-5  # 甲烷粘度，Pa·s
    c_t = 1.0 / p_init  # 气体压缩系数，1/Pa
    length = (perm * t / (vis * porosity * c_t)) ** 0.5
    return (f'圆盘半径 {radius:g} m；{days:g} 天内压力扰动约传 {length:.1f} m'
            f'（占半径 {min(length / radius, 1.0) * 100:.0f}%）')
