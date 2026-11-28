"""``others/IP_v2.py`` 的界面配置（IP 变体：批量接口设置注入点与出口）。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '侵入逾渗：批量接口版（IP_v2）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////36///1/P7w+f/u9fvp8vjm7vTj6vDg6O7e5ezd4ObG1OR6k78rZq04J2PYmkaGAAACLklEQVR42t2VwWvTUADGM0W3tuvDux48KDs4vIhrsoMI07bJPIg0XZeDSNdqW48brFtgFFpXIR4GzVZEkLC+TGWy5SCmth52UYeOUt3ZLghOGFv3D4w+8w98OYuPwDu8D9775f0+Hsf9m2PBa3Hg287n4+2dj1sosNntdlmv2+2hwM8+jrATd0aBgyuZTdYLLP0C62eccvTS3RH/oAMCQcdUrienlWAbBMgWzUsP6RwxUOC83dA0295AZ2z5YjTDp4wOChwFJvQVJW4cosBvgZ8xc8IDBOF3qlJcL49jyjZNhKZ0hUDKT1+a6hu7SW6CwI3+kqlEigak7PhlmhdkC17VYSBSWVEiS5DSmRTTdE66hiAGnTUxXFyUgpDy+/a6Vv/wliDhSLJWluKVRYKO8NI3Yyp8yWpBIQMyfSrJBqb0R4umEi3sQ8oMH9NnR31YyK+aVm888xCylomm9BymvOz+53Bl+SoU0p+iWTHlRRmnrlHWEQrs+4am9MQQFPKs01Sf2011GAv5Ppd4svbYi3JWkGtZUkCBfrczEX11AVO6Nolpq4OvyrVJDGMh/2jq6/q6WsFCvlImaNWrdu8m+WnTo3aGK6RMq+QiCNwfcGsXLRktXLtY8RF/y0PIC6rdeKFZB1DIrJCm+dERD8pceNkeh7Uj7dWQmBybx0Leu7MbGt69DWu3cYoxjrECpNw7ZqznficocDrAmMXYj3P4NXK32GOez5XF9Vnc/zn+AiDI9G6fsgTfAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：与 IP.py 同一物理问题，注入点与出口改用批量接口设置'

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 400)),
    'jy': dict(label='y 方向网格数', group='网格', range=(10, 900)),
    'step_max': dict(label='迭代步数', unit='步', group='时间推进', range=(1, 20000)),
    'show_every': dict(label='绘图 / 输出间隔', unit='步', group='时间推进',
                       range=(1, 500)),
    'tilt': dict(label='构造倾斜系数', group='几何', range=(0.0, 2.0)),
    'seed': dict(label='随机种子', group='随机', range=(0, 100000000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：100m×300m 倾斜后的孔喉网络 + 批量设置的注入点 / 出口.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``tilt`` / ``seed``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（批量接口设置注入点 / 出口）')
        ax.axis('off')

        jx = float(options['jx'])
        jy = float(options['jy'])
        tilt = float(options['tilt'])
        width, height = 100.0, 300.0  # 区域固定 100 m × 300 m
        shift = tilt * height  # y = height 处的 x 偏移（构造倾斜）

        xs = [0.0, width, width + shift, shift, 0.0]
        ys = [0.0, 0.0, height, height, 0.0]
        ax.plot(xs, ys, color='#4575b4', lw=1.5)
        ax.fill(xs, ys, facecolor='#e8f0f8', edgecolor='none', alpha=0.6)

        for k in range(1, 6):
            f = k / 6.0
            ax.plot([f * width, f * width + shift], [0.0, height],
                    color='#bbbbbb', lw=0.6, ls=':')
        for k in range(1, 8):
            f = k / 8.0
            ax.plot([shift * f, width + shift * f], [height * f, height * f],
                    color='#bbbbbb', lw=0.6, ls=':')

        # 批量接口一次性设置的注入点（read_inj_node_id / phase / q）
        for x, q, name in ((30.0, 1.0, '注入点 0'), (70.0, 0.5, '注入点 1')):
            ax.plot([x], [0.0], marker='o', ms=9, color='#c0392b')
            ax.text(x, -height * 0.035, f'{name}（q = {q:g}）', ha='center',
                    va='top', fontsize=8, color='#c0392b')
        # 批量接口设置的出口（read_outlet）
        ax.plot([50.0 + shift], [height], marker='^', ms=10, color='#2b6cb0')
        ax.text(50.0 + shift, height * 1.03, '出口（read_outlet）', ha='center',
                va='bottom', fontsize=8, color='#2b6cb0')

        ax.annotate('', xy=(width * 0.5 + shift * 0.7, height * 0.75),
                    xytext=(width * 0.5 + shift * 0.35, height * 0.25),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 1.6})
        ax.text(width * 0.52 + shift * 0.36, height * 0.5, '浮力', fontsize=9,
                color='#e05555')

        ax.text(shift + width * 0.5, -height * 0.11,
                f'{int(jx)} × {int(jy)} 网格节点逐个添加；倾斜系数 {tilt:g}'
                f'（顶部偏移 {shift:g} m）；种子 {int(options["seed"])}',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-width * 0.08, width + shift + width * 0.08)
        ax.set_ylim(-height * 0.16, height * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按网格数估算节点 / 喉道个数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``tilt`` / ``step_max``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = int(options['jx'])
        jy = int(options['jy'])
        tilt = float(options['tilt'])
        step_max = int(options['step_max'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx < 2 or jy < 2 or step_max < 1:
        return ''
    node_n = jx * jy
    bond_n = (jx - 1) * jy + jx * (jy - 1)
    return (f'节点 {node_n} 个、喉道约 {bond_n} 个（逐个 add_node / add_bond 建立）；'
            f'倾斜后顶部 x 偏移 {tilt * 300.0:g} m；当前设置最多 {step_max} 步')
