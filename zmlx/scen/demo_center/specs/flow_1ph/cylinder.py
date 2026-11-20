"""flow_1ph/cylinder.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '二维绕流：圆形不渗透障碍'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8///l8Pbi4uLd3d3Ky8varKyzs7OwsLCQh4Zvb29pa2vPAwNWPj4QHWwAAXUKXoNJAAAAuElEQVR42mNgGAWjgMqA76mJC3agcwysgP/3KhxgDlTBB1xm80AVfGIkpICBigrYV+8qwKeA4/aMzr0NeBSsLQ0vDb+FWwHnlYr2inbfCTgV2IaXA0HpZZwKVkaAFLTOwqngejkY1OJSwHy1HSRfEWuAQwELTIEDDgVMMAUK5LqBsC90IeFwifyQJBgXDOx3Z868W4A3PczeWUCTJEcoVRPMF79W489Z8l9NjLEDaN5kHC2/RgHRAADbLZ2j4wK/DwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左右定压的二维区域中，流体绕过中心圆形不渗透障碍的压力场'


import numpy as np


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──

DOMAIN_LX = 100.0

DOMAIN_LY = 50.0

DOMAIN_LZ = 1.0


OPTIONS = {
    'jx': dict(label='x 网格数', group='网格', range=(10, 400)),
    'jy': dict(label='y 网格数', group='网格', range=(10, 400)),
    'p_left': dict(label='左端压力', unit='Pa', group='边界条件', range=(100000.0, 10000000.0), style='line'),
    'p_right': dict(label='右端压力', unit='Pa', group='边界条件', range=(100000.0, 10000000.0), style='line'),
    'p_init': dict(label='初始压力', unit='Pa', group='边界条件', range=(100000.0, 10000000.0), style='line'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(1000000.0, 10000000000.0), style='line'),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='line'),
    'obs_x': dict(label='障碍圆心 x', unit='m', group='障碍物', range=(0, 100)),
    'obs_y': dict(label='障碍圆心 y', unit='m', group='障碍物', range=(0, 50)),
    'obs_r': dict(label='障碍半径', unit='m', group='障碍物', range=(0, 40)),
    'time_days': dict(label='最大模拟时间', unit='天', group='求解控制', range=(1, 10000), decimals=1),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.05, 2)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 左右定压边界 + 中心圆形障碍.

    只画模型长什么样（边界压力、障碍位置、网格数量），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_left`` / ``p_right`` /
            ``obs_x`` / ``obs_y`` / ``obs_r``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力场）')
        ax.axis('off')

        # 计算区域：x ∈ [0, 100]，y ∈ [0, 50]
        ax.add_patch(Rectangle((0, 0), DOMAIN_LX, DOMAIN_LY, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        # 左右定压边界：两条加粗的竖线 + 压力标注
        ax.plot([0, 0], [0, DOMAIN_LY], color='#4575b4', lw=5, zorder=2)
        ax.plot([DOMAIN_LX, DOMAIN_LX], [0, DOMAIN_LY], color='#e05555', lw=5,
                zorder=2)
        ax.text(-1, DOMAIN_LY + 1.5,
                f'左端定压 {options["p_left"] / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#4575b4')
        ax.text(DOMAIN_LX + 1, DOMAIN_LY + 1.5,
                f'右端定压 {options["p_right"] / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#e05555')

        # 中心的不渗透障碍：实心灰圆 + 标注
        obs_x = float(options['obs_x'])
        obs_y = float(options['obs_y'])
        obs_r = float(options['obs_r'])
        if obs_r > 0:
            ax.add_patch(Circle((obs_x, obs_y), obs_r, facecolor='#cccccc',
                                edgecolor='#666666', lw=1.2, zorder=3))
            ax.text(obs_x, obs_y,
                    f'不渗透\nr = {obs_r:g} m',
                    ha='center', va='center', fontsize=9, zorder=4)

        # 绕流方向：从左到右的两条箭头（避开障碍）
        for y0 in (DOMAIN_LY * 0.15, DOMAIN_LY * 0.85):
            ax.annotate('', xy=(DOMAIN_LX * 0.9, y0),
                        xytext=(DOMAIN_LX * 0.1, y0),
                        arrowprops={'arrowstyle': '->', 'color': '#888888',
                                    'lw': 1.4})

        # 网格数量标注（区域下方，避开左右边界压力）
        ax.text(DOMAIN_LX / 2, -2.5,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（单元 {DOMAIN_LX / max(1, int(options["jx"])):g} × '
                f'{DOMAIN_LY / max(1, int(options["jy"])):g} m）',
                ha='center', va='top', fontsize=9, color='gray')

        ax.set_xlim(-8, DOMAIN_LX + 8)
        ax.set_ylim(-9, DOMAIN_LY + 11)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出网格分辨率、障碍遮挡比例与理论达西流量（纯提示，不参与计算）.

    理论流量按**无障碍**的矩形区域估算：

    ``Q = K * A * dp / (mu * L)``，其中 ``A = 50 m * 1 m``、``L = 100 m``。
    实际流量会更小 —— 障碍挡住了这部分过流断面，流体必须绕行。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``p_left`` / ``p_right`` /
            ``obs_r``）。

    Returns:
        str: 一行提示；参数不合法（网格数 / 半径非正）时返回空串。
    """
    jx = int(options['jx'])
    jy = int(options['jy'])
    obs_r = float(options['obs_r'])
    if jx <= 0 or jy <= 0 or obs_r < 0:
        return ''
    dp = abs(float(options['p_left']) - float(options['p_right']))
    # 网格分辨率：两个方向的单元边长
    dx = DOMAIN_LX / jx
    dy = DOMAIN_LY / jy
    # 障碍占计算区域面积的比例（体积占比，二维下即面积占比）
    area_ratio = np.pi * obs_r ** 2 / (DOMAIN_LX * DOMAIN_LY) if obs_r > 0 else 0.0
    text = f'网格 {dx:g} × {dy:g} m；障碍占区域面积 {area_ratio * 100:.1f}%'
    # 理论达西流量：内部渗透率取自参数表（障碍区为 0，这里只做量级参考）
    perm = options.get('perm')
    vis = options.get('vis')
    if perm is not None and vis is not None and vis > 0:
        q = perm * (DOMAIN_LY * DOMAIN_LZ) * dp / (vis * DOMAIN_LX)
        text += f'；无障碍时理论流量 {q:.1e} m³/s（{q * 86400:.2f} m³/d）'
    return text
