"""hydrate/res_well.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '储层-井筒耦合开采水合物'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+//////v8+Pjs8PDp6ejt5uHm5ubg6u3j4eHN4fK+3vu33v633f6Ym6GXTU7HbRa0AAAAk0lEQVR42mNgGBLg//8J+BXk/5+SGooDhIAU8P9/hxO8Bylg+8KEy3BGPgMgyfSlcyYuYAdSwPzFsxwHqOQbVTCqYFQBhgI5iAK3NFxAD6zg1yqcwE8BpODP2bN3sYOz6yAKduME9FNAyJEEvUkwoAgH9QhJcu7hOBSE80FC0gUn4AeZwPbv/X9cAFxfMCQwjAIGACoH250boQgsAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：圆柱储层与独立井筒在界面连接，垂直井降压开采水合物'

OPTIONS = {
    'radius': dict(label='储层径向范围', unit='m', group='几何', range=(5, 500)),
    'hyd_bottom': dict(label='水合物层底界', unit='m', group='几何', range=(-3000, -10)),
    'under_h': dict(label='下伏层厚度', unit='m', group='层结构', range=(10, 500)),
    'hyd_h': dict(label='水合物层厚度', unit='m', group='层结构', range=(10, 500)),
    't_seabed': dict(label='海底温度', unit='K', group='温压场', range=(250, 320)),
    'p_seabed': dict(label='海底压力', unit='Pa', group='温压场', range=(100000.0, 100000000.0), style='log'),
    'grad_t': dict(label='地温梯度', unit='K/m', group='温压场', range=(0, 0.2)),
    'perm': dict(label='储层渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'p_prod': dict(label='井底流压', unit='Pa', group='生产', range=(100000.0, 100000000.0), style='log'),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.01, 100)),
    'day_save': dict(label='数据保存间隔', unit='天', group='时间推进', range=(0.01, 3650.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱储层剖面（下伏层 / 水合物层 / 上覆层）+ 中心井筒.

    Args:
        options: 参数字典（至少含 ``radius`` / ``hyd_bottom`` / ``under_h`` /
            ``hyd_h`` / ``p_prod`` / ``time_years``）。

    Returns:
        callable: ``on_figure(fig)``。

    Created by hydrate-b, 2026-11-26.
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看降压产气）')
        ax.axis('off')
        try:
            radius = float(options['radius'])
            hyd_bottom = float(options['hyd_bottom'])
            under_h = float(options['under_h'])
            hyd_h = float(options['hyd_h'])
            p_prod = float(options['p_prod'])
            time_years = float(options['time_years'])
        except (KeyError, TypeError, ValueError):
            ax.text(0.5, 0.5, '参数不完整', ha='center', va='center',
                    transform=ax.transAxes)
            return
        if radius <= 0 or hyd_h <= 0 or under_h <= 0:
            ax.text(0.5, 0.5, '几何参数不完整', ha='center', va='center',
                    transform=ax.transAxes)
            return
        z_bottom = hyd_bottom - under_h
        z_top = 0.0
        hyd_top = hyd_bottom + hyd_h
        h = z_top - z_bottom
        # 储层剖面（r 从 0 到 radius）
        ax.add_patch(Rectangle((0, z_bottom), radius, under_h,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, hyd_bottom), radius, hyd_h,
                               facecolor='#cfe3f5', edgecolor='none'))
        ax.add_patch(Rectangle((0, hyd_top), radius, z_top - hyd_top,
                               facecolor='#e8e8e8', edgecolor='none'))
        ax.add_patch(Rectangle((0, z_bottom), radius, h, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.text(radius / 2, hyd_bottom + hyd_h / 2, '水合物层', ha='center',
                va='center', fontsize=9)
        ax.text(radius / 2, hyd_top + (z_top - hyd_top) / 2, '上覆层',
                ha='center', va='center', fontsize=8, color='#555555')
        ax.text(radius / 2, z_bottom + under_h / 2, '下伏层', ha='center',
                va='center', fontsize=8, color='#555555')
        # 中心井筒（模型里在 y = -100 处，通过虚拟 face 与储层连接）
        ax.plot([0, 0], [z_bottom, z_top], color='#e05555', lw=2.5)
        ax.plot([0], [z_top], marker='v', markersize=8, color='#e05555')
        ax.text(0, z_top, f' 井筒（y = -100 m），井底 {p_prod / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=8, color='#e05555')
        ax.text(radius / 2, z_bottom - h * 0.05,
                f'r ∈ [0, {radius:g}] m，z ∈ [{z_bottom:g}, {z_top:g}] m；'
                f'水合物层 {hyd_bottom:g} ~ {hyd_top:g} m；模拟 {time_years:g} 年',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-radius * 0.05, radius * 1.05)
        ax.set_ylim(z_bottom - h * 0.12, z_top + h * 0.12)
        ax.set_aspect('auto')

    return on_figure


def hint(options):
    """给出水合物层位置、生产压降与模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``hyd_bottom`` / ``hyd_h`` / ``p_seabed`` /
            ``p_prod`` / ``time_years`` / ``day_save``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。

    Created by hydrate-b, 2026-11-26.
    """
    try:
        hyd_bottom = float(options['hyd_bottom'])
        hyd_h = float(options['hyd_h'])
        p_seabed = float(options['p_seabed'])
        p_prod = float(options['p_prod'])
        time_years = float(options['time_years'])
        day_save = float(options['day_save'])
    except (KeyError, TypeError, ValueError):
        return ''
    if hyd_h <= 0 or p_seabed <= 0 or p_prod <= 0 or time_years <= 0:
        return ''
    return (f'水合物层 {hyd_bottom:g} ~ {hyd_bottom + hyd_h:g} m（厚 {hyd_h:g} m）；'
            f'海底 {p_seabed / 1e6:g} MPa → 井底 {p_prod / 1e6:g} MPa；'
            f'模拟 {time_years:g} 年，每 {day_save:g} 天保存一次')
