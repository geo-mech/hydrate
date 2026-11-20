"""thermal/thermal5.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '三阶段加热-扩散-冷却'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0///4+Pj39/fx+fny8vLx8fHw8PDv7u7t7Ozx6urr6+ugk5N9e3t4eHjDKCgpz12kAAAA+klEQVR42mNgGCTAyBgbMDKAyfO9vYsVvIMp4MVhMFycb+rOmVjA1nlwBcFp2EByHEJBGTYFxUNXQUYbfgUZhR74FTRKCZbhU5Ae+P+XFD4FWTL//1OmAGSFBF5Hpojid2RaeksGoYDCE5JVK2DGrGrDqsARZn2KoDg2BSUyPyAeSHc839iGRcHC//9FwEZnyf//6IFFQeH//wuXgU2Qh4Q3ySY0ykADMUPw/MI2cnxBOByIS5OrluNXkC4ogl9B4fqD7nhTlNT/P5QluQxCJqQVrlkYTsAXYgTCoWv5cChhcCggVNISKqsJl/aE6guGGR1YwQSGUUA8AACMYAHW5vZ+vQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：四点热源加热 → 撤掉热源扩散 → 低温井冷却'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    't_init': dict(label='初始温度', unit='K', group='温度', range=(250, 800)),
    't_hot': dict(label='加热井温', unit='K', group='温度', range=(250, 1000)),
    't_cold': dict(label='冷却井温', unit='K', group='温度', range=(250, 800)),
    'well_r': dict(label='井距中心', unit='m', group='井', range=(1, 45)),
    'well_mc': dict(label='井点热容', unit='J/(m³·K)', group='井', range=(1000000.0, 100000000000000.0), style='log'),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(100000.0, 100000000.0), style='log'),
    'heat_cond': dict(label='热导率', unit='W/(m·K)', group='物性', range=(0.1, 20)),
    'heat_years': dict(label='加热时长', unit='年', group='阶段', range=(0.01, 1000)),
    'diffuse_years': dict(label='扩散时长', unit='年', group='阶段', range=(0, 1000)),
    'cool_years': dict(label='冷却时长', unit='年', group='阶段', range=(0.01, 1000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 四个井位 + 三阶段时间轴.

    Args:
        options: 参数字典（至少含 ``well_r`` / ``t_hot`` / ``t_cold`` /
            ``heat_years`` / ``diffuse_years`` / ``cool_years``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看三阶段温度场）')
        ax.axis('off')
        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        r = float(options['well_r'])
        for x, y in ((-r, 0), (r, 0), (0, -r), (0, r)):
            ax.plot([x], [y], marker='o', markersize=8, color='#e05555')
        ax.text(0, 0, f'井距中心 {r:g} m', ha='center', va='center',
                fontsize=9, color='#555555')
        ax.text(0, -57,
                f'① 加热 {float(options["heat_years"]):g} 年（{float(options["t_hot"]):g} K）→ '
                f'② 扩散 {float(options["diffuse_years"]):g} 年 → '
                f'③ 冷却 {float(options["cool_years"]):g} 年（{float(options["t_cold"]):g} K）',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-58, 58)
        ax.set_ylim(-68, 58)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出三阶段总时长（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``heat_years`` / ``diffuse_years`` /
            ``cool_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        h = float(options['heat_years'])
        d = float(options['diffuse_years'])
        c = float(options['cool_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if h <= 0 or d < 0 or c <= 0:
        return ''
    return f'三阶段总时长 {h + d + c:g} 年（{h:g} + {d:g} + {c:g}）'
