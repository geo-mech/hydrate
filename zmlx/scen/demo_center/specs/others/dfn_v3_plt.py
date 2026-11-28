"""others/dfn_v3_plt.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = 'DFN 三维绘图性能测试'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///8///19/nd5vHZ4OzM3OvJ1ue+0Oerr7Vpjbxchr5Sf7o8b7Izaa4bVKBtAnUVAAABOElEQVR42u3Uv0vDQBQH8G/Su/wQdHe7ybmLc7NGFOPiXyDO2Yqbq1tqcehWcHRoRsFBRB10EP8CzV9QBDdBMHfvXnOVDg4BlzxI7nF87t7lJQTooouWY/A211FBfJtkDszM1HtBYI+GClFpkg2oR5NEpTLjLoFXhFMGDwSmvwGtaHZoFQwZxAmD0RK4WIA+g6IBPjBeAKwA9XVOAA3oOUBqbvqQYZP6ICAcEOcWlJdICawhdEsUXk4gxTaVCAuZOOCM+xBn3Iex2wcvZqBLEUhd4MuCOzlhUJ/LfcxTBhGDXt7qy/L/vgNWA9nnT+7Agnu5BE4sCJ5GFlxPXDDIvPquKgSfXOJZL/EZ7NAZ7virXoeiwwgL9q9udHwg+DLJLdSLmZpZII5NJMChSY6ALZrq/jpd/EP8AIj8lwq5G0A1AAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：反复生成随机 DFN 并用 matplotlib 三维重绘，测试绘图效率'

OPTIONS = {
    'n_loop': dict(label='重复绘图次数', group='绘图', range=(1, 1000)),
    'height_min': dict(label='裂缝高度下限', unit='m', group='裂缝参数',
                       range=(0.5, 50.0)),
    'height_max': dict(label='裂缝高度上限', unit='m', group='裂缝参数',
                       range=(0.5, 50.0)),
    'alpha_min': dict(label='透明度下限', group='外观', range=(0.0, 1.0)),
    'alpha_max': dict(label='透明度上限', group='外观', range=(0.0, 1.0)),
    'seed': dict(label='随机种子 (-1=随机)', group='随机', range=(-1, 1000000)),
}


# ── 以下常量 / 辅助函数从 demo（dfn_v3.create_demo）复制，只供界面示意使用 ──
#: 示例裂缝网络的区域范围（100 m × 300 m），与 create_demo 的默认 box 一致。
_XR = (-50.0, 50.0)
_YR = (-150.0, 150.0)


def _traces(count=3):
    """生成一组**确定性**的裂缝迹线（仅用于示意图，不参与计算）.

    Args:
        count: 条数。

    Returns:
        list[tuple[float, float, float, float]]: 归一化到 [0, 1]² 的线段。
    """
    import math

    result = []
    for i in range(int(count)):
        u = 0.12 + 0.7 * ((i * 0.6180339887) % 1.0)
        v = 0.12 + 0.7 * ((i * 0.7548776662) % 1.0)
        angle = math.pi * (0.1 + 0.8 * ((i * 0.4142135623) % 1.0))
        length = 0.18 + 0.18 * ((i * 0.3819660113) % 1.0)
        result.append((u - 0.5 * length * math.cos(angle),
                       v - 0.5 * length * math.sin(angle),
                       u + 0.5 * length * math.cos(angle),
                       v + 0.5 * length * math.sin(angle)))
    return result


def draw_sketch(options):
    """画出**模型设置示意图**：重复生成 / 重绘三维 DFN 的流程.

    Args:
        options: 参数字典（至少含 ``n_loop`` / ``height_min`` /
            ``height_max``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意：同一随机网络反复重绘（点「开始计算」看效果）')
        ax.axis('off')

        n_loop = max(1, int(options['n_loop']))
        for k in range(3):
            left = 0.06 + k * 0.31
            ax.add_patch(Rectangle((left, 0.28), 0.22, 0.42, fill=False,
                                   edgecolor='#4575b4', lw=1.2))
            for (xa, ya, xb, yb) in _traces():
                ax.plot([left + 0.22 * xa, left + 0.22 * xb],
                        [0.28 + 0.42 * ya, 0.28 + 0.42 * yb],
                        color='#7a7a7a', lw=0.8)
            ax.text(left + 0.11, 0.24, f'第 {k + 1} 次', ha='center',
                    va='top', fontsize=8, color='gray')
        ax.text(0.5, 0.82,
                f'每次重新生成 DFN 并三维重绘，共 {n_loop} 次；'
                f'裂缝高度 {float(options["height_min"]):g}~'
                f'{float(options["height_max"]):g} m',
                ha='center', va='bottom', fontsize=9, color='#4575b4')
        ax.text(0.5, 0.12,
                f'区域 {_XR[1] - _XR[0]:g} m × {_YR[1] - _YR[0]:g} m；'
                '裂缝面均竖直（迹线仅为示意）',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0.02, 0.95)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出绘图次数与随机参数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_loop`` / ``height_min`` /
            ``height_max`` / ``alpha_min`` / ``alpha_max`` / ``seed``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n_loop = int(options['n_loop'])
        h_min = float(options['height_min'])
        h_max = float(options['height_max'])
        a_min = float(options['alpha_min'])
        a_max = float(options['alpha_max'])
        seed = int(options['seed'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n_loop < 1 or h_min <= 0 or h_max <= h_min:
        return ''
    if not 0.0 <= a_min <= a_max <= 1.0:
        return ''
    return (f'共 {n_loop} 次三维重绘（每次重建随机网络）；裂缝高度 '
            f'{h_min:g}~{h_max:g} m，透明度 {a_min:g}~{a_max:g}，'
            f'种子 {"每次随机" if seed < 0 else seed}'
            f'（只作用于高度 / 透明度等 Python 侧抽样）')
