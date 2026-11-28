"""others/dfn_v3.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '三维离散裂隙网络（DFN）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8//////X+/v/8/v/9/f309vfm7vbj5urJycmjr7+MpMJ1m8p4kLAzZagcUZwOYnI7AAABmklEQVR42s2Vv0rDUBTGPxtSmkDB0c0nUALtAxR0N7MgdNSA1EFwS4KD1IIYFMUIQkAqrX9eoBFXlw6OggVfoPgCinhurOP5Cg7igdyb4Zdzv/udc3OB/xXlnUlsKUDr7Ts+3xUg/Hm5VYDIrsGq1bzZoQZYcMzcvSdAIlozAqDvA3MjAmzK3NYyhDNAal7GGnAsXwvha0usiMLgBPC0JebNcEaAltMF1mICpJ648KQDkRkqGQFsA8Q8wzqIyLAiGpsEiMQk+1kHKq9mTJlR4iIypmFRBLSviIZqDHSYSNduwiJGhe5BkaKhAlVRCDf2daP6BdDQrXYvpZy0FntgtYhwCgqEq9KUSEhH9VB4TYwyGTKfaLiTngoSXweCou9Jhn05/k5GAKdXtIwOmLMNVwesjd4UAIGpJ/3DmOZNpgAAPZsSulF2zKsZWdemGGW2hBw8nJNtelnREGQXqazhsm1WBbAZ0DHzEQPkL4hd3Yc6LraX6qUxuXHMhVHSbpzDmzx/eMnzwYcCLAwlRvI8/vbetJcn0fjbC/sLGUmYbb33LEMAAAAASUVORK5CYII='
# ** tip = '填参数后计算：随机生成竖直裂缝面并转成 RC3 几何，用 pg 做三维显示'

OPTIONS = {
    'height_min': dict(label='裂缝高度下限', unit='m', group='裂缝参数',
                       range=(0.5, 50.0)),
    'height_max': dict(label='裂缝高度上限', unit='m', group='裂缝参数',
                       range=(0.5, 50.0)),
    'seed': dict(label='随机种子 (-1=随机)', group='随机', range=(-1, 1000000)),
}

# ── 以下常量 / 辅助函数从 demo（dfn_v3.create_demo）复制，只供界面示意使用 ──
#: 示例裂缝网络的区域范围（100 m × 300 m × 50 m），与 create_demo 的默认 box 一致。
_XR = (-50.0, 50.0)
_YR = (-150.0, 150.0)
_ZR = (-25.0, 25.0)


def _fracture_traces(count=40):
    """生成一组**确定性**的裂缝平面投影（仅示意，不参与计算）.

    Args:
        count: 要画的裂缝条数（只用于示意图，上限会截断）。

    Returns:
        list[tuple[float, float, float, float]]: 每条裂缝在 x-y 平面上的
        ``(x0, y0, x1, y1)``。
    """
    import math

    traces = []
    x0, x1 = _XR
    y0, y1 = _YR
    for i in range(int(count)):
        u = (i * 0.6180339887) % 1.0
        v = (i * 0.7548776662) % 1.0
        w = (i * 0.4142135623) % 1.0
        cx = x0 + (x1 - x0) * u
        cy = y0 + (y1 - y0) * v
        angle = math.pi * (0.05 + 0.9 * w)
        length = 6.0 + 18.0 * ((i * 0.3819660113) % 1.0)
        traces.append((cx - 0.5 * length * math.cos(angle),
                       cy - 0.5 * length * math.sin(angle),
                       cx + 0.5 * length * math.cos(angle),
                       cy + 0.5 * length * math.sin(angle)))
    return traces


def draw_sketch(options):
    """画出**模型设置示意图**：区域平面图上的竖直裂缝迹线（俯视）.

    Args:
        options: 参数字典（至少含 ``height_min`` / ``height_max`` / ``seed``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意：俯视（裂缝面均竖直，点「开始计算」看三维显示）')
        ax.axis('off')

        ax.add_patch(Rectangle((_XR[0], _YR[0]), _XR[1] - _XR[0],
                               _YR[1] - _YR[0], fill=False,
                               edgecolor='#4575b4', lw=1.4))
        for (xa, ya, xb, yb) in _fracture_traces():
            ax.plot([xa, xb], [ya, yb], color='#7a7a7a', lw=0.9, alpha=0.8)
        ax.text(0, _YR[1] + 8,
                f'区域 {_XR[1] - _XR[0]:g} m × {_YR[1] - _YR[0]:g} m × '
                f'{_ZR[1] - _ZR[0]:g} m；裂缝高度 '
                f'{float(options["height_min"]):g}~'
                f'{float(options["height_max"]):g} m',
                ha='center', va='bottom', fontsize=8, color='gray')
        seed = int(options['seed'])
        ax.text(0, _YR[0] - 10,
                f'竖直裂缝面（迹线仅为示意）；种子 '
                f'{"每次随机" if seed < 0 else seed}',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(_XR[0] - 10, _XR[1] + 10)
        ax.set_ylim(_YR[0] - 25, _YR[1] + 22)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出裂缝高度范围与区域尺寸（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``height_min`` / ``height_max`` / ``seed``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        h_min = float(options['height_min'])
        h_max = float(options['height_max'])
        seed = int(options['seed'])
    except (KeyError, TypeError, ValueError):
        return ''
    if h_min <= 0 or h_max <= h_min:
        return ''
    return (f'裂缝高度 {h_min:g}~{h_max:g} m，区域 '
            f'{_XR[1] - _XR[0]:g} m × {_YR[1] - _YR[0]:g} m × '
            f'{_ZR[1] - _ZR[0]:g} m；裂缝面数量由随机网络决定'
            f'（计数见控制台）；种子 {"每次随机" if seed < 0 else seed}'
            f' 只作用于 Python 侧的高度 / 颜色抽样')
