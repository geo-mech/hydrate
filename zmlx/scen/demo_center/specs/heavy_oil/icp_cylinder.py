"""heavy_oil/icp_cylinder.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '原位转化圆柱模型（ICP）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9//z9/P32+vv16fnx3ffp1fPo1fPm0fDlye28pNLAh5uHf4J9fX16enqNUIEj11X5AAAAo0lEQVR42mNgoBLgfnMXDZxFVcDnoIQG+AxQFPBgmMmDqoBXAV0B76iCQavAgIACLNEtgJpgfp9BA+tRTeBfOhMN+BegmjApNRQFhPGjKuDfMr0cBVTqoynYPC0NBWSOKhhGCjLQFSyZ0YECOtEVTHBBA+gp6tcqNLA+ADVNosuvmi9AKF8okJazRougwaOAYKXG54CuAK1a5H77Dg3cYxg8AACzePgblWT46gAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中心竖直井电加热，看干酪根热解与油气生成'


OPTIONS = {
    'years_heating': dict(label='加热时长', unit='年', group='时间', range=(0.1, 100)),
    'years_max': dict(label='总时长', unit='年', group='时间', range=(0.1, 200)),
    'power': dict(label='加热功率', unit='W', group='加热', range=(100, 10000000.0), style='log'),
    'r_max': dict(label='径向最大半径', unit='m', group='几何', range=(5, 200)),
    'z_extent': dict(label='z 范围', unit='m', group='几何', range=(5, 100)),
    'reservoir_half': dict(label='储层半厚', unit='m', group='几何', range=(1, 50)),
    'n_reservoir': dict(label='储层节点数', unit='个', group='网格', range=(5, 200)),
    'heating_half': dict(label='加热段半长', unit='m', group='加热', range=(0.5, 50)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='初始温度', unit='K', group='物性', range=(250, 800)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆柱剖面（r-z）+ 储层 + 中心加热井.

    Args:
        options: 参数字典（至少含 ``r_max`` / ``z_extent`` /
            ``reservoir_half`` / ``heating_half`` / ``power``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看 ICP 过程）')
        ax.axis('off')
        r_max = float(options['r_max'])
        z_ext = float(options['z_extent'])
        rh = float(options['reservoir_half'])
        hh = float(options['heating_half'])
        ax.add_patch(Rectangle((0, -z_ext), r_max, 2 * z_ext, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, -rh), r_max, 2 * rh, facecolor='#e8d5f0',
                               edgecolor='#542788', lw=1.0, alpha=0.7))
        ax.plot([0, 0], [-hh, hh], color='#e05555', lw=3)
        ax.text(r_max * 0.06, hh, f'加热井 {float(options["power"]) / 1e3:g} kW',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.text(r_max / 2, 0, '储层（干酪根 + 油 + 气 + 水）', ha='center',
                va='center', fontsize=8)
        ax.text(r_max / 2, -z_ext - z_ext * 0.04,
                f'r ∈ [0, {r_max:g}] m，z ∈ ±{z_ext:g} m；'
                f'储层 ±{rh:g} m，加热段 ±{hh:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-r_max * 0.06, r_max * 1.08)
        ax.set_ylim(-z_ext * 1.1, z_ext * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出加热段长度与总模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``power`` / ``heating_half`` /
            ``years_heating`` / ``years_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        power = float(options['power'])
        hh = float(options['heating_half'])
        yh = float(options['years_heating'])
        ym = float(options['years_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if power <= 0 or hh <= 0 or yh <= 0 or ym <= 0:
        return ''
    return (f'加热段长 {2 * hh:g} m，功率 {power / 1e3:g} kW '
            f'（约 {power / (2 * hh):.0f} W/m）；加热 {yh:g} 年，总时长 {ym:g} 年')
