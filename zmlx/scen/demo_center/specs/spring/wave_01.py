"""spring/wave_01.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '弹簧系统：平面波（速度冲击）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////9///w8PT55fv14Pba1OfMzMzItdKuq7CcmZ+Mi416d3xlZWVlQYVLS0tbJ4/bFO8nAAABUUlEQVR42mNgGIYgYtbKNgHc0lHvTs3oXH1uGy75eScUwHTNK+zyfYtgLE6sKvQOIthczzDlOVDE4hZgOgCVewZdnusAfj7DHHQda1C5bA+QOIKgoOKZgKKADyn45P//B4XHUxQFJ5DY+iy8ASBvo9iA7CR9c3uQAi5kO/gCMBUwIDsrhwGLgpVIYsewKZBDEnuATQFPAiIeNmBTwIGID+4EbAoYD2ANJoQCJIv5GLAqOAoX0sGuYBlcKBq7ghlwoWzsCjopVjCDkCOXE+9NggGFI6gRCjgWEIgsgtGNPcHwEUpyM5ETrQKBRIua7N0xkz3DcSS2LpaMg+Ig/bnzAzCyHnLmZe/oAAXeAtKyPwM3WoHBiV6AMKxD5e4hUIjpLcBSDCJlL85nWAvahfgLUlBRDEk42a9wlefZ73Z1dMw+twN3cc+YMWtVmwLDKKAFAACqBGc0fwWORQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：中部带状区域左右反向初速度，看平面波向两侧传播'


OPTIONS = {
    'x0': dict(label='冲击带中心 x', unit='m', group='初始条件', range=(-0.4, 0.4)),
    'half_w': dict(label='冲击带半宽', unit='m', group='初始条件', range=(0.005, 0.2)),
    'y_half': dict(label='冲击带 y 半宽', unit='m', group='初始条件', range=(0.01, 0.5)),
    'v0': dict(label='初速度', group='初始条件', range=(0, 10)),
    'k': dict(label='弹簧刚度', group='物性', range=(0.001, 1000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 1), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：圆盘 + 中部的速度冲击带.

    Args:
        options: 参数字典（至少含 ``x0`` / ``half_w`` / ``y_half`` / ``v0``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        ax.add_patch(Circle((0, 0), 0.5, fill=False, edgecolor='gray', lw=1.5))
        x0, hw, yh = (float(options['x0']), float(options['half_w']),
                      float(options['y_half']))
        ax.add_patch(Rectangle((x0 - hw, -yh), 2 * hw, 2 * yh,
                               facecolor='#e8d5f0', edgecolor='#542788',
                               lw=1.0))
        ax.annotate('', xy=(x0 - hw - 0.08, 0), xytext=(x0, 0),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 1.5})
        ax.annotate('', xy=(x0 + hw + 0.08, 0), xytext=(x0, 0),
                    arrowprops={'arrowstyle': '->', 'color': '#4575b4', 'lw': 1.5})
        ax.text(x0, 0.05, f'±{float(options["v0"]):g}', ha='center',
                va='bottom', fontsize=9)
        ax.text(0, -0.58, f'{int(options["n_step"])} 步，dt = {float(options["dt"]):g}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.62, 0.62)
        ax.set_ylim(-0.7, 0.62)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出冲击带范围与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x0`` / ``half_w`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x0 = float(options['x0'])
        hw = float(options['half_w'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冲击带 x ∈ [{x0 - hw:.3g}, {x0 + hw:.3g}] m，左右反向；'
            f'总推进 {dt * n:g}（{n} × {dt:g}）')
