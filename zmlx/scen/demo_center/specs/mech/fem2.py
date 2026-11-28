"""mech/fem2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '有限元自由振动（双三角形）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////3///j5///6+PXv7+/r8fTp7fLo6ezl6eyvv9RxmMlCb60bWKV2FCEADC7xhRJ9AAABK0lEQVR42mNgGAUjExggcxww5W3/InH43mEquH//9hkYOP3u3QMMBefvn1oFB9gU5P9lFIQBBWxWnPIVnTETAmZMWoMpz36RZ0NrKBQEXsdUwLPI4xJMPkLqAKaCWtaG05wwFbIFWJwgUdSrCpVvxOqE0Ai4I7A6YWFrhMYlfE4QDw1tOM2BzwmhoU1QR+BwQijIEVPxOAEoA3EEdieIgqQaTkvic0JoaBDYETidAHMEbidAHIHHCZCQCMftBKAj5qricwLYEa34nBAarnkJrxNAjuDE5oRbEjAFRb1Ka7HkqQMVHVDQyb0A04b5/38xKUGBCv///xgK1v//kwXPMfZYFMz///csPNPtx2rCLwQHmxXx/38yw9jMfP//kF5wMAoKIPFQOKNgpAEAHa/FBboWNFIAAAAASUVORK5CYII='
# ** tip = '填参数后计算：两三角形四节点模型，三个自由度用大质量固定，释放初始位移后看持续振动'

# ── 以下几何常量从 demo 复制，只供界面示意使用 ──
# 质量放大 1e20 的自由度：节点0 的 x/y、节点1 的 y；初始位移加在自由度 6（节点3 的 x）
_NODES = ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0), (1.5, 1.0))
_TRIANGLES = ((0, 1, 2), (1, 2, 3))


OPTIONS = {
    'ym': dict(label='杨氏模量', unit='Pa', group='材料',
               style='log', range=(1.0e-3, 1.0e3)),
    'mu': dict(label='泊松比', group='材料', range=(0.0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料',
                style='log', range=(1.0e-3, 1.0e4)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10.0)),
    'disp': dict(label='节点3 初始位移（x）', unit='m', group='初始条件',
                 range=(0.01, 1.0)),
    'dt': dict(label='时间步长', unit='s', group='时间推进',
               style='log', range=(1.0e-4, 1.0)),
    'n_step': dict(label='总步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进',
                       range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：两个三角形 + 大质量自由度 + 初始位移.

    Args:
        options: 参数字典（至少含 ``disp``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Polygon

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        try:
            disp = float(options['disp'])
        except (KeyError, TypeError, ValueError):
            disp = 0.2

        for tri in _TRIANGLES:
            ax.add_patch(Polygon([_NODES[i] for i in tri], closed=True,
                                 facecolor='#f2f2f2', edgecolor='#4575b4',
                                 lw=1.4))
        for idx, (x, y) in enumerate(_NODES):
            if idx == 0:
                ax.plot(x, y, 's', ms=9, color='k')
                ax.text(x, y - 0.10, '固定（x/y）', ha='center', va='top',
                        fontsize=8, color='k')
            elif idx == 1:
                ax.plot(x, y, 's', ms=9, color='k')
                ax.text(x, y - 0.10, '固定（y）', ha='center', va='top',
                        fontsize=8, color='k')
            elif idx == 2:
                ax.plot(x, y, 'o', ms=8, color='#2b6cb0')
            else:
                ax.plot(x, y, 'o', ms=8, color='#c0392b')
            ax.text(x + 0.04, y + 0.07, f'节点{idx}', fontsize=8, color='gray')
        x3, y3 = _NODES[3]
        ax.annotate('', xy=(x3 + abs(disp), y3), xytext=(x3, y3),
                    arrowprops={'arrowstyle': '->', 'color': '#c0392b', 'lw': 2})
        ax.text(x3 + 0.5 * abs(disp), y3 + 0.08,
                f'节点3 初始位移 {disp:g} m', ha='left', va='bottom',
                fontsize=9, color='#c0392b')
        ax.text(0.75, -0.26,
                '大质量固定：自由度 0、1、3（节点0 的 x/y、节点1 的 y）；'
                '初始位移在自由度 6',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-0.2, 2.1)
        ax.set_ylim(-0.42, 1.35)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出弹性波速、特征周期与总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``ym`` / ``den`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    import math
    try:
        ym = float(options['ym'])
        den = float(options['den'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if ym <= 0 or den <= 0 or dt <= 0 or n_step < 1:
        return ''
    c = math.sqrt(ym / den)
    period = 2.0 * 1.5 / c  # 特征尺寸约 1.5 m
    t_total = n_step * dt
    return (f'弹性波速 √(E/ρ) ≈ {c:.3g} m/s；特征周期 2L/c ≈ {period:.3g} s；'
            f'总时长 {t_total:.3g} s（约 {t_total / period:.1f} 个周期），'
            f'dt = {dt:g} s')
