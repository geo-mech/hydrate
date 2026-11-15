# ** desc = '隐式格式的稳定性与精度：20 个单元（左 10 个 10 MPa、右 10 个 20 MPa），分别用小步长和大步长各隐式推进 10 步 —— 两组都稳定，但小步长还能看清前缘，大步长把前缘抹平了；储层地质力学，教学，第二讲'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '隐式：稳定 ≠ 准确'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：同一初始台阶，小步长 / 大步长各隐式推进 10 步，对比「都稳定」与「大步长糊了」'
"""隐式格式的稳定性与精度：同一初始台阶，用小步长 / 大步长各推进 10 步.

模型
----
一条由多个控制体组成的链，所有单元体积、孔隙刚度相同，相邻单元之间用一个流通面
连接；两端封闭（不与外界连通），所以总流体体积守恒，最终压力等于初始体积加权
平均 —— 对等体积单元，就是两段压力的平均值（默认 15 MPa）。

- 单元压力随流体体积**线性**变化，斜率即孔隙刚度 ``k = dv_ratio*v/1e6``（m³/Pa）；
- 相邻单元流量按达西定律：``q = cond * (p_i - p_j) / vis``，
  ``cond = area*perm/dist``；
- 初始时刻左半段 10 MPa、右半段 20 MPa，中间是一个台阶。

为什么画两组
------------
**只用隐式格式**（``model.iterate(dt)``）：任何 ``dt`` 都稳定，不存在显式格式的
临界步长。但稳定不等于准确 —— 隐式欧拉是一阶格式，``dt`` 越大，每一步跨过的时间
越长，初始台阶被抹得越平：

- 小步长（默认 ``dt = 3e5`` s）：10 步后仍保留明显的压力过渡带，前缘位置可辨；
- 大步长（默认 ``dt = 3e6`` s）：**第一步**就把台阶抹成一条斜线，10 步后几乎均匀。

两组各记录 10 步的压力分布（横轴单元序号、纵轴压力），最后并排画成两组曲线：
灰色虚线是初值，彩色线是第 1~10 步（越浅越晚）。这正是「隐式稳定，但步子太大，
结果会糊 —— 时间分辨率丢了」。

单位一律 SI：压力 Pa、体积 m³、时间 s、粘性 Pa·s、渗透率 m²。

Created by DeepSeek, 2026-11-15.
"""

from zmlx import Seepage, add_curve2, gui, plot


def add_cell(model: Seepage, v, p, vis=1.0e-3, dv_ratio=0.1):
    """在模型中添加一个单流体控制单元（按初始压力设好流体体积）.

    Args:
        model: 目标渗流模型。
        v: 单元体积，m³。
        p: 单元初始压力，Pa。
        vis: 流体粘性，Pa·s。
        dv_ratio: 孔隙刚度系数——压力变化 1 MPa 时体积变化 ``dv_ratio*v``，
            即孔隙刚度 ``k = dv_ratio*v/1e6``（m³/Pa）。

    Created by DeepSeek, 2026-11-15.
    """
    c = model.add_cell()
    c.set_pore(p=1e6, v=v, dp=1e6, dv=v * dv_ratio)
    c.fluid_number = 1
    c.get_fluid(0).vol = c.p2v(p)
    c.get_fluid(0).vis = vis


def add_face(model: Seepage, i0, i1, area, dist, perm):
    """在两个相邻单元之间添加流通面，并显式设置传导系数.

    Args:
        model: 目标渗流模型。
        i0: 第一个单元的索引。
        i1: 第二个单元的索引。
        area: 流动横截面积，m²。
        dist: 两单元之间的距离，m。
        perm: 渗透率，m²。

    Created by DeepSeek, 2026-11-15.
    """
    face = model.add_face(i0, i1)
    face.cond = area * perm / dist


def get_pressures(model: Seepage, n_cell):
    """读取当前所有单元的压力（Pa），按单元序号返回.

    Args:
        model: 渗流模型。
        n_cell: 单元总数。

    Returns:
        list: 长度为 ``n_cell`` 的压力列表，单位 Pa。

    Created by DeepSeek, 2026-11-15.
    """
    return [model.get_cell(i).pre for i in range(n_cell)]


def run_case(n_cell, p_left, p_right, n_step, dt,
             v, dv_ratio, vis, perm, area, dist):
    """建一个模型，用隐式格式推进 ``n_step`` 步，返回每一步的压力分布.

    Args:
        n_cell: 单元总数。
        p_left: 前半段单元的初始压力，Pa。
        p_right: 后半段单元的初始压力，Pa。
        n_step: 迭代步数。
        dt: 时间步长，s。
        v: 每个单元的体积，m³。
        dv_ratio: 孔隙刚度系数。
        vis: 流体粘性，Pa·s。
        perm: 相邻单元之间的渗透率，m²。
        area: 流通横截面积，m²。
        dist: 相邻单元中心距，m。

    Returns:
        list: ``profiles``，长度为 ``n_step + 1``；``profiles[0]`` 是初值，
        之后是每一步结束时的压力列表（Pa）。

    Created by DeepSeek, 2026-11-15.
    """
    n_left = n_cell // 2
    model = Seepage()
    for i in range(n_cell):
        add_cell(model, v=v, p=(p_left if i < n_left else p_right),
                 vis=vis, dv_ratio=dv_ratio)
    for i in range(n_cell - 1):
        add_face(model, i, i + 1, area=area, dist=dist, perm=perm)

    profiles = [get_pressures(model, n_cell)]
    for _ in range(n_step):
        gui.break_point()          # 允许工具栏的「暂停 / 停止」在此生效
        model.iterate(dt=dt)
        profiles.append(get_pressures(model, n_cell))
    return profiles


def draw_curves(profiles_small, profiles_large, dt_small, dt_large,
                press_scale=1e6, press_unit='MPa', cmap_name='viridis'):
    """把两组的压力分布并排画出来（每组：初值 + 每一步一条曲线）.

    Args:
        profiles_small: 小步长那组的压力分布，``profiles[0]`` 是初值。
        profiles_large: 大步长那组的压力分布。
        dt_small: 小步长，s（只用于标题）。
        dt_large: 大步长，s（只用于标题）。
        press_scale: 纵轴换算系数，默认换算为 MPa。
        press_unit: 纵轴单位标签。
        cmap_name: 曲线色表（matplotlib colormap 名）。

    Created by DeepSeek, 2026-11-15.
    """
    from matplotlib import pyplot as plt

    n_cell = len(profiles_small[0]) if len(profiles_small) > 0 else 0
    caption = f'隐式：稳定 ≠ 准确（{n_cell} 个单元）'

    def kernel(fig):
        """往一张 figure 里画（每次调用都先清空，标签页复用时不叠图）。"""
        fig.clear()
        cases = (
            (profiles_small, dt_small, '小步长：抓得住'),
            (profiles_large, dt_large, '大步长：糊了'),
        )
        axes = []
        for j, (profiles, dt, title) in enumerate(cases):
            ax = fig.add_subplot(1, 2, j + 1,
                                 sharey=axes[0] if len(axes) > 0 else None)
            axes.append(ax)
            x = list(range(n_cell))
            if n_cell > 0:
                # 初值用灰色虚线；每一步按步数取色（越晚越浅）
                add_curve2(ax, x, [p / press_scale for p in profiles[0]],
                           color='gray', ls='--', lw=1.2, label='initial')
                cmap = plt.get_cmap(cmap_name)
                n_line = max(len(profiles) - 1, 1)
                for i in range(1, len(profiles)):
                    color = cmap((i - 1) / max(n_line - 1, 1))
                    add_curve2(ax, x, [p / press_scale for p in profiles[i]],
                               color=color, label=f'step {i}')
                p_mean = sum(profiles[0]) / n_cell / press_scale
                ax.axhline(p_mean, color='gray', ls=':', lw=1,
                           label=f'mean = {p_mean:.3g} {press_unit}')
            ax.set_title(f'{title}  (dt = {dt:.3g} s)')
            ax.set_xlabel('cell index')
            ax.grid(True)
        axes[0].set_ylabel(f'p / {press_unit}')
        # 两组的颜色 / 线型含义相同：图例只做一份，放在两图下方（不压曲线）。
        # fig.legend 按**列**填充，这里重排一次，让两行按「initial, step 1~5 /
        # step 6~10, mean」从左到右读。
        handles, labels = axes[0].get_legend_handles_labels()
        order = [0, 6, 1, 7, 2, 8, 3, 9, 4, 10, 5, 11]
        fig.legend([handles[i] for i in order], [labels[i] for i in order],
                   loc='lower center', ncol=6, fontsize=8, frameon=False)
        fig.suptitle('隐式格式：稳定 ≠ 准确 —— 小步长抓得住，大步长糊了')
        fig.tight_layout(rect=(0, 0.12, 1, 0.96))

    # 图交给 zmlx 的标准绘图入口：有界面时复用（或新建）中间的同名标签页，
    # 无界面时存成文件。
    plot(kernel, caption=caption, clear=True)


def main(n_cell=20, p_left=10e6, p_right=20e6, n_step=10,
         dt_small=3.0e5, dt_large=3.0e6,
         v=1.0, dv_ratio=0.1, vis=1.0e-3,
         perm=1.0e-15, area=1.0, dist=1.0,
         logger=print,
         press_scale=1e6, press_unit='MPa',
         cmap_name='viridis'):
    """建两个模型（小步长 / 大步长），各隐式推进 ``n_step`` 步并画在一起.

    **签名就是参数表**：参数名与默认值在这里定义。默认是 20 个单元，左 10 个
    10 MPa、右 10 个 20 MPa；小步长 ``3e5`` s、大步长 ``3e6`` s，各推 10 步。

    Args:
        n_cell: 单元总数（默认 20；前后各一半，奇数时前半多一个）。
        p_left: 前半段单元的初始压力，Pa。
        p_right: 后半段单元的初始压力，Pa。
        n_step: 每组迭代步数。
        dt_small: 小步长，s（时间分辨率好，前缘仍然可辨）。
        dt_large: 大步长，s（仍然稳定，但一步就把前缘抹开）。
        v: 每个单元的体积，m³。
        dv_ratio: 孔隙刚度系数（压力变化 1 MPa 时体积变化 ``dv_ratio*v``）。
        vis: 流体粘性，Pa·s。
        perm: 相邻单元之间的渗透率，m²。
        area: 流通横截面积，m²。
        dist: 相邻单元中心距，m。
        logger: 汇总信息的打印函数，传 None 则不打印。
        press_scale: 纵轴换算系数，默认换算为 MPa。
        press_unit: 纵轴单位标签。
        cmap_name: 曲线色表（matplotlib colormap 名）。

    Options:
        n_cell: label=单元数; group=模型参数; range=2~200
        p_left: label=前半初始压力; unit=Pa; group=模型参数
        p_right: label=后半初始压力; unit=Pa; group=模型参数
        n_step: label=每组迭代步数; group=时间推进; range=1~100
        dt_small: label=小步长 dt; unit=s; group=时间推进; style=log; range=1e3~1e8
        dt_large: label=大步长 dt; unit=s; group=时间推进; style=log; range=1e3~1e8
        v: label=单元体积; unit=m³; group=模型参数
        dv_ratio: label=孔隙刚度系数; group=模型参数
        vis: label=流体粘性; unit=Pa·s; group=流体与界面
        perm: label=渗透率; unit=m²; group=流体与界面; style=log; range=1e-18~1e-12
        area: label=横截面积; unit=m²; group=流体与界面
        dist: label=单元间距; unit=m; group=流体与界面
        press_scale: hide
        press_unit: hide
        cmap_name: hide

    Raises:
        ValueError: ``n_cell < 2``、``n_step < 1`` 或体积 / 步长 / 粘性等非正。

    Created by DeepSeek, 2026-11-15.
    """
    if n_cell < 2:
        raise ValueError(f'n_cell 至少为 2，实际是 {n_cell}')
    if n_step < 1:
        raise ValueError(f'n_step 至少为 1，实际是 {n_step}')
    for name, value in (('dt_small', dt_small), ('dt_large', dt_large),
                        ('v', v), ('dv_ratio', dv_ratio), ('vis', vis),
                        ('perm', perm), ('area', area), ('dist', dist)):
        if value <= 0:
            raise ValueError(f'{name} 必须为正，实际是 {value}')

    args = dict(n_cell=n_cell, p_left=p_left, p_right=p_right,
                n_step=n_step, v=v, dv_ratio=dv_ratio, vis=vis,
                perm=perm, area=area, dist=dist)
    small = run_case(dt=dt_small, **args)
    large = run_case(dt=dt_large, **args)

    if logger is not None:
        n_left = n_cell // 2
        logger(f'隐式求解：{n_cell} 个单元（前 {n_left} 个 '
               f'{p_left / press_scale:g} {press_unit}，后 {n_cell - n_left} 个 '
               f'{p_right / press_scale:g} {press_unit}），每组 {n_step} 步')
        for label, dt, profiles in (('小步长', dt_small, small),
                                    ('大步长', dt_large, large)):
            p = profiles[-1]
            logger(f'{label}（dt = {dt:g} s）：{n_step} 步后 p ∈ '
                   f'[{min(p) / press_scale:.6g}, '
                   f'{max(p) / press_scale:.6g}] {press_unit}')

    draw_curves(small, large, dt_small, dt_large, press_scale=press_scale,
                press_unit=press_unit, cmap_name=cmap_name)


def _rectangle(x, y, width, height, color):
    """造一个示意图里的方块（表示一个控制体）.

    Args:
        x: 左下角横坐标（示意图用的是 0~1 的相对坐标）。
        y: 左下角纵坐标。
        width: 宽度。
        height: 高度。
        color: 填充色。

    Returns:
        matplotlib.patches.Rectangle: 可直接 ``ax.add_patch``。

    Created by DeepSeek, 2026-11-15.
    """
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), width, height, facecolor=color, edgecolor='none')


def draw_sketch(options):
    """画出模型示意图：一条由 ``n_cell`` 个控制体组成的链，前后两段初压不同.

    只画模型长什么样，**不做任何计算** —— 参数界面打开时调一次，参数一改就重画。

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``p_left`` / ``p_right`` /
            ``v`` / ``perm`` / ``area`` / ``dist`` / ``dt_small`` /
            ``dt_large`` / ``n_step``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。

    Created by DeepSeek, 2026-11-15.
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看两组压力演化）')
        ax.axis('off')

        n = max(int(options['n_cell']), 1)
        n_left = n // 2
        scale = options.get('press_scale', 1e6)
        unit = options.get('press_unit', 'MPa')
        x0, x1 = 0.04, 0.96
        width = (x1 - x0) / n
        for i in range(n):
            color = '#4575b4' if i < n_left else '#e05555'
            ax.add_patch(_rectangle(x0 + i * width + width * 0.1,
                                    0.35, width * 0.8, 0.3, color))

        # 两段的初压标注（标在各自半段的上方）
        ax.text(x0 + n_left * width / 2, 0.74,
                f'前 {n_left} 个\np = {options["p_left"] / scale:g} {unit}',
                ha='center', va='center', color='#4575b4')
        ax.text(x0 + (n_left + n) * width / 2, 0.74,
                f'后 {n - n_left} 个\np = {options["p_right"] / scale:g} {unit}',
                ha='center', va='center', color='#e05555')

        ax.text(0.5, 0.16,
                f'共 {n} 个单元；v = {options["v"]:g} m³/单元；'
                f'K = {options["perm"]:g} m²，A = {options["area"]:g} m²，'
                f'L = {options["dist"]:g} m\n'
                f'隐式推进：小步长 dt = {options["dt_small"]:g} s，'
                f'大步长 dt = {options["dt_large"]:g} s，各 {options["n_step"]} 步',
                ha='center', va='center', fontsize=9)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """按当前参数给出最终平均压力与两组的每步特征扩散数（纯提示）.

    Args:
        options: 参数字典（至少含 ``p_left`` / ``p_right`` / ``n_cell`` /
            ``v`` / ``dv_ratio`` / ``vis`` / ``perm`` / ``area`` / ``dist`` /
            ``dt_small`` / ``dt_large``）。

    Returns:
        str: 一行提示；参数不合法（体积 / 刚度 / 粘性 / 传导系数非正）时返回空串。

    Created by DeepSeek, 2026-11-15.
    """
    n = int(options['n_cell'])
    v = options['v']
    dv_ratio = options['dv_ratio']
    vis = options['vis']
    perm = options['perm']
    area = options['area']
    dist = options['dist']
    dt_small = options['dt_small']
    dt_large = options['dt_large']
    if min(v, dv_ratio, vis, perm, area, dist, dt_small, dt_large) <= 0:
        return ''
    scale = options.get('press_scale', 1e6)
    unit = options.get('press_unit', 'MPa')
    n_left = n // 2
    p_mean = (options['p_left'] * n_left
              + options['p_right'] * (n - n_left)) / max(n, 1)
    k = dv_ratio * v / 1e6
    cond = area * perm / dist
    d_small = cond / (k * vis) * dt_small
    d_large = cond / (k * vis) * dt_large
    return (f'隐式格式：两个 dt 都稳定；每步特征扩散数 D·dt ≈ '
            f'{d_small:.3g}（小）/ {d_large:.3g}（大），'
            f'最终平均压力 = {p_mean / scale:.3g} {unit}')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
