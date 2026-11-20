"""heavy_oil/icp_xz.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '原位转化 xz 剖面（ICP）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////z///49P3z4/rt3Pfp1fPn0vHk0PDYw+XMsdeNgZd6enqMcZFuWorBDhhcQHfPdU5xAAAApklEQVR42mNgoCpYvRsMFuBUsAlMMm3AqWADCjWqYCAV7JwJBhdwKvgzaxUQzPyAU8F3ZiUQwG3CT/NyICjFreCHeRoQmBBQkNJIQEHwO4IK3lGs4DF+BSEvCflCkVA4pBBSEDIUFLgSCgdHAgpCCMfmG4pj8yUBN7wh5AtDAgrSU/EoUHEBAmM8GSeiAwjK8eRNUNZctebDaCk3BBQQrBYJVqwDBAAnTq5PcoIZuAAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：电加热干酪根热解，看温度、压力与油气饱和度演化'


OPTIONS = {
    'years_heating': dict(label='加热时长', unit='年', group='时间', range=(0.1, 100)),
    'years_max': dict(label='总时长', unit='年', group='时间', range=(0.1, 200)),
    'power': dict(label='加热功率', unit='W', group='加热', range=(100, 10000000.0), style='log'),
    'dx': dict(label='x 网格步长', unit='m', group='网格', range=(0.1, 5)),
    'dz': dict(label='z 网格步长', unit='m', group='网格', range=(0.1, 5)),
    'x_max': dict(label='x 最大值', unit='m', group='几何', range=(1, 100)),
    'z_extent': dict(label='z 范围', unit='m', group='几何', range=(5, 100)),
    'reservoir_half': dict(label='储层半厚', unit='m', group='几何', range=(1, 50)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='初始温度', unit='K', group='物性', range=(250, 800)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：xz 剖面 + 储层 + 加热点.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``z_extent`` /
            ``reservoir_half`` / ``power``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看 ICP 过程）')
        ax.axis('off')
        x_max = float(options['x_max'])
        z_ext = float(options['z_extent'])
        rh = float(options['reservoir_half'])
        ax.add_patch(Rectangle((0, -z_ext), x_max, 2 * z_ext, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Rectangle((0, -rh), x_max, 2 * rh, facecolor='#e8d5f0',
                               edgecolor='#542788', lw=1.0, alpha=0.7))
        ax.text(x_max / 2, 0, '储层（干酪根 + 油 + 气 + 水）', ha='center',
                va='center', fontsize=8)
        for z in (-rh / 2, rh / 2):
            ax.plot([x_max], [z], marker='>', markersize=10, color='#e05555')
        ax.text(x_max, rh * 0.8,
                f'加热 {float(options["power"]) / 1e3:g} kW',
                ha='right', va='bottom', fontsize=9, color='#e05555')
        ax.text(x_max / 2, -z_ext - z_ext * 0.04,
                f'x ∈ [0, {x_max:g}] m，z ∈ ±{z_ext:g} m；'
                f'储层 ±{rh:g} m',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.08, x_max * 1.08)
        ax.set_ylim(-z_ext * 1.1, z_ext * 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出加热功率密度与总模拟时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``power`` / ``years_heating`` / ``years_max`` /
            ``x_max`` / ``z_extent``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        power = float(options['power'])
        yh = float(options['years_heating'])
        ym = float(options['years_max'])
        x_max = float(options['x_max'])
        z_ext = float(options['z_extent'])
    except (KeyError, TypeError, ValueError):
        return ''
    if power <= 0 or yh <= 0 or ym <= 0 or x_max <= 0:
        return ''
    vol = x_max * 2 * z_ext  # 剖面面积（厚度按 1 m）
    return (f'加热 {power / 1e3:g} kW × {yh:g} 年，总时长 {ym:g} 年；'
            f'剖面面积 {vol:g} m²（功率面密度约 {power / vol:.1f} W/m²）')
