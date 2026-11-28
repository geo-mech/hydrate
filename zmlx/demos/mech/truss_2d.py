# ** desc = '二维桁架（Warren 式）静力与动力分析：桥面载荷下的轴力/变形，以及跨中脉冲载荷下的振动响应'
# ** highlight = '#fdae61'
#
# 【详细说明】
# 本案例**不用网格、不用有限元单元**，直接用 DynSys 组装一个二维桁架，做两件事：
#   1. 静力：桥面均布载荷 → 各杆轴力、节点位移、支座反力；
#   2. 动力：从静平衡出发，在跨中施加半正弦脉冲 → 跨中位移与下弦轴力的时程。
#
# 模型是标准的 Warren 桁架：下弦 n+1 个节点、上弦 n 个节点、4n-1 根杆，
# 左下铰支（x/y 固定）、右下滚动（只固定 y）。
# 杆件只受轴力，单元刚度矩阵按 EA/L 用方向余弦组装进 DynSys：
#
#     f_i = -Σ_j K_ij·u_j + F_i          （u 是相对初始构型的位移）
#
# 几处值得注意的写法：
#   - DynSys 的 p2f 是「力 = 位置的线性函数」的行，这里一个自由度一行，直接累加单元刚度；
#   - 固定自由度在组装时就摘掉（只留 u=0 的单位对角项），比「大质量罚」更准，
#     而且保持矩阵对称 —— CG 的前提。支座反力另从杆件轴力反算；
#   - 静力用 dt 很大的 DynSys 迭代（惯性项可忽略，一次解就是静力解）；
#   - 动力用同一套 p2f，只把 dt 换成真实步长，每步解一次线性方程组；
#   - 最后用「节点力平衡」独立校核：自由节点残差应≈0，支座反力之和应=总载荷。
#
# 绘图全部经 zmlx.plot：GUI 下是标签页，--no-gui 时自动存成图片文件。

from zmlx import (ConjugateGradientSolver, DynSys, SimplicialLDLTSolver, gui,
                  np, plot)


def build_truss(span, height, n_panel):
    """创建 Warren 桁架的节点与杆件拓扑（不含材料/载荷）.

    Args:
        span: 桁架跨度，m。
        height: 桁架高度，m。
        n_panel: 节间数（>= 2）。

    Returns:
        tuple: ``(nodes, members)``。``nodes`` 是 ``(x, y)`` 列表（前 n+1 个是下弦，
        后 n 个是上弦）；``members`` 是 ``(i, j)`` 列表，顺序为下弦、上弦、斜杆。
    """
    dx = span / n_panel
    nodes = [(i * dx, 0.0) for i in range(n_panel + 1)]
    nodes += [(dx * (i + 0.5), height) for i in range(n_panel)]
    n_bot = n_panel + 1

    members = []
    for i in range(n_panel):
        members.append((i, i + 1))                     # 下弦
    for i in range(n_panel - 1):
        members.append((n_bot + i, n_bot + i + 1))      # 上弦
    for i in range(n_panel):
        members.append((i, n_bot + i))                  # 左斜杆
        members.append((n_bot + i, i + 1))              # 右斜杆
    return nodes, members


def support_dofs(n_panel):
    """支座约束：左下节点铰支（x、y 固定），右下节点滚动（只固定 y）.

    Args:
        n_panel: 节间数。

    Returns:
        list[int]: 被固定的自由度编号（``node * 2 + dim``）。
    """
    return [0, 1, 2 * n_panel + 1]


def assemble(nodes, members, ea, density, area, fixed):
    """把桁架的轴向刚度组装成 DynSys（自由度是位移，初始为 0）.

    Args:
        nodes: 节点坐标列表。
        members: 杆件 ``(i, j)`` 列表。
        ea: 抗拉刚度 E·A，N。
        density: 密度，kg/m³（只用于集中质量）。
        area: 截面积，m²（只用于集中质量）。
        fixed: 固定自由度列表。

    Returns:
        tuple: ``(model, geo)``。``geo`` 每项是 ``(i, j, cos, sin, length)``。
    """
    model = DynSys()
    model.size = 2 * len(nodes)

    # ── 杆件几何 + 节点集中质量（每根杆件质量的一半分给两端）──
    geo = []
    mass = np.zeros(len(nodes))
    for (i, j) in members:
        dx = nodes[j][0] - nodes[i][0]
        dy = nodes[j][1] - nodes[i][1]
        length = float(np.hypot(dx, dy))
        geo.append((i, j, dx / length, dy / length, length))
        half = density * area * length * 0.5
        mass[i] += half
        mass[j] += half

    # ── 初始状态：位移为 0、速度为 0、质量为节点集中质量 ──
    for k in range(len(nodes)):
        for dim in (0, 1):
            dof = 2 * k + dim
            model.set_pos(dof, 0.0)
            model.set_vel(dof, 0.0)
            model.set_mass(dof, mass[k])

    # ── 固定自由度：只留 u = 0 的单位对角项（整行整列都不参与耦合）──
    fixed_set = set(fixed)
    for dof in fixed_set:
        lexpr = model.get_p2f(dof)
        lexpr.clear()
        lexpr.add(dof, -1.0)

    # ── 组装单元刚度：p2f 的系数取负（力 = -K·u）──
    for (i, j, c, s, length) in geo:
        k = ea / length
        kmat = k * np.array([[c * c, c * s, -c * c, -c * s],
                             [c * s, s * s, -c * s, -s * s],
                             [-c * c, -c * s, c * c, c * s],
                             [-c * s, -s * s, c * s, s * s]])
        dofs = [2 * i, 2 * i + 1, 2 * j, 2 * j + 1]
        for a in range(4):
            if dofs[a] in fixed_set:
                continue  # 该自由度恒为 0，整行不用组装
            for b in range(4):
                if dofs[b] in fixed_set:
                    continue  # 该自由度的位移已知为 0，列也不用组装
                model.get_p2f(dofs[a]).add(dofs[b], -float(kmat[a, b]))
    return model, geo


def deck_loads(n_panel, total_load, span):
    """把桥面均布载荷等效到各下弦节点的竖向集中力（向下为负）.

    Args:
        n_panel: 节间数。
        total_load: 桥面总载荷，N。
        span: 跨度，m。

    Returns:
        numpy.ndarray: 长度 = 自由度数（``2*(2*n_panel+1)``）的节点力向量，
        只对下弦 y 方向非零。
    """
    w = total_load / span
    dx = span / n_panel
    force = np.zeros(2 * (2 * n_panel + 1))
    for k in range(n_panel + 1):
        factor = 0.5 if k in (0, n_panel) else 1.0
        force[2 * k + 1] = -w * dx * factor
    return force


def member_forces(geo, disp, ea):
    """由节点位移计算各杆轴力（拉为正）.

    Args:
        geo: :func:`assemble` 返回的几何表。
        disp: 自由度位移向量。
        ea: 抗拉刚度 E·A，N。

    Returns:
        numpy.ndarray: 每根杆的轴力，N。
    """
    forces = np.zeros(len(geo))
    for m, (i, j, c, s, length) in enumerate(geo):
        elongation = ((disp[2 * j] - disp[2 * i]) * c
                      + (disp[2 * j + 1] - disp[2 * i + 1]) * s)
        forces[m] = ea / length * elongation
    return forces


def nodal_residual(geo, forces, external):
    """节点力平衡残差：``外载荷 + 各杆对节点的作用力``.

    Args:
        geo: 几何表。
        forces: 杆件轴力。
        external: 节点外载荷向量（长度 = 自由度数）。

    Returns:
        numpy.ndarray: 每个自由度的残差；自由节点应≈0，固定节点是支座反力的负值。
    """
    residual = external.copy()
    for m, (i, j, c, s, _) in enumerate(geo):
        t = forces[m]
        residual[2 * i] += t * c
        residual[2 * i + 1] += t * s
        residual[2 * j] -= t * c
        residual[2 * j + 1] -= t * s
    return residual


def main(span=12.0, height=2.0, n_panel=6,
         e_mod=2.0e11, area=2.0e-3, density=7850.0,
         load=1.2e5,
         dt=1.0e-4, n_step=3000, damping=1.0e-4,
         pulse_ratio=0.5, pulse_time=0.02,
         show_every=500, logger=print):
    """主函数：组装桁架、做静力分析，再做跨中脉冲下的动力响应分析.

    Args:
        span: 跨度，m。
        height: 桁架高度，m。
        n_panel: 节间数（>= 2）。
        e_mod: 弹性模量，Pa。
        area: 每根杆的截面积，m²。
        density: 密度，kg/m³。
        load: 桥面总载荷（均布到下弦节点），N。
        dt: 动力分析的时间步长，s。
        n_step: 动力分析的步数。
        damping: 每步速度衰减比例（0 表示无阻尼）。
        pulse_ratio: 脉冲幅值 / 总载荷。
        pulse_time: 半正弦脉冲持续时间，s。
        show_every: 每隔多少步刷新一次时程图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（用 raise，不用 assert：-O 会剥掉 assert）──
    if span <= 0 or height <= 0:
        raise ValueError(f'跨度/高度必须为正，实际 {span}, {height}')
    if n_panel < 2:
        raise ValueError(f'节间数必须 >= 2，实际 {n_panel}')
    if e_mod <= 0 or area <= 0 or density <= 0:
        raise ValueError('材料参数必须为正')
    if load <= 0:
        raise ValueError(f'载荷必须为正，实际 {load}')
    if dt <= 0 or n_step < 1 or show_every < 1:
        raise ValueError(f'dt/步数/绘图间隔不合法：{dt}, {n_step}, {show_every}')
    if not 0.0 <= damping < 1.0:
        raise ValueError(f'阻尼比例必须在 [0, 1)，实际 {damping}')
    if pulse_ratio < 0 or pulse_time < 0:
        raise ValueError(f'脉冲幅值/持续时间不能为负：{pulse_ratio}, {pulse_time}')

    n_panel, n_step, show_every = int(n_panel), int(n_step), int(show_every)

    # ── 1. 建模 ──
    nodes, members = build_truss(span, height, n_panel)
    fixed = support_dofs(n_panel)
    ea = e_mod * area
    model, geo = assemble(nodes, members, ea, density, area, fixed)

    # 桥面载荷：外载荷向量（含作用在支座上的部分，用于校核）与 p2f 的常数项
    external = deck_loads(n_panel, load, span)
    base = external.copy()
    for dof in fixed:
        base[dof] = 0.0  # 支座处的载荷直接进反力，不参与变形

    # ── 2. 静力：dt 很大 → 惯性项 2M/dt² 可忽略 → 一次求解就是静力解 ──
    for dof in range(model.size):
        model.get_p2f(dof).c = float(base[dof])
    model.iterate(dt=1.0e3, solver=SimplicialLDLTSolver())
    for dof in range(model.size):
        model.set_vel(dof, 0.0)

    disp = np.array([model.get_pos(i) for i in range(model.size)])
    forces = member_forces(geo, disp, ea)

    # ── 3. 静力校核：自由节点残差 ≈ 0，支座反力之和 = 总载荷 ──
    residual = nodal_residual(geo, forces, external)
    free = [i for i in range(model.size) if i not in set(fixed)]
    residual_max = float(np.abs(residual[free]).max()) if free else 0.0
    reaction = -residual[fixed]
    reaction_sum = float(reaction.sum())
    n_member = len(members)
    is_determinate = (n_member + len(fixed) == 2 * len(nodes))
    mid_node = n_panel // 2
    mid_dof = 2 * mid_node + 1            # 跨中下弦节点的竖向自由度
    mid_member = n_panel // 2 - 1         # 跨中左侧下弦杆（下弦杆在 members 最前面）

    if logger is not None:
        tag = '（静定）' if is_determinate else ''
        logger(f'{n_panel} 跨 Warren 桁架：{len(nodes)} 节点 / {n_member} 杆 / '
               f'{len(fixed)} 个约束{tag}')
        logger(f'总载荷 {load / 1e3:g} kN；最大挠度 '
               f'{abs(disp[mid_dof]) * 1e3:.3f} mm；'
               f'轴力范围 {forces.min() / 1e3:.1f} ~ {forces.max() / 1e3:.1f} kN')
        logger(f'静力校核：自由节点最大残差 {residual_max:.3e} N；'
               f'支座反力合计 {reaction_sum / 1e3:g} kN（应 = {load / 1e3:g} kN）')
        if residual_max > 1.0e-3 * load:
            logger('⚠️ 平衡残差偏大：检查约束 / 组装')

    # ── 4. 静力结果图：变形（按轴力着色）+ 各杆轴力 ──
    u_max = float(np.abs(disp).max())
    scale = min(0.15 * height / u_max, 1000.0) if u_max > 1e-30 else 1.0
    x0 = np.array([p[0] for p in nodes])
    y0 = np.array([p[1] for p in nodes])

    def on_static_figure(fig):
        """绘制静力结果：上=变形+轴力云图，下=各杆轴力条形图。"""
        from matplotlib.collections import LineCollection
        from matplotlib.colors import Normalize

        fig.clear()
        # 边距直接给 gridspec（不用 tight_layout：它和等比例坐标 + colorbar 组合会告警）
        gs = fig.add_gridspec(2, 1, height_ratios=[1.15, 1.0], hspace=0.5,
                              left=0.10, right=0.88, top=0.87, bottom=0.09)
        ax = fig.add_subplot(gs[0])

        # 未变形桁架（灰色细线）与节点
        for (i, j) in members:
            ax.plot([x0[i], x0[j]], [y0[i], y0[j]],
                    color='0.78', lw=0.8, zorder=1)
        ax.plot(x0, y0, 'o', ms=2.5, color='0.5', zorder=2)

        # 变形后桁架：按轴力着色（红 = 受拉，蓝 = 受压）
        xd = x0 + scale * disp[0::2]
        yd = y0 + scale * disp[1::2]
        segs = [[(xd[i], yd[i]), (xd[j], yd[j])] for (i, j) in members]
        fk = forces / 1e3
        vmax = max(1.0e-9, float(np.abs(fk).max()))
        lc = LineCollection(segs, cmap='RdBu_r',
                            norm=Normalize(vmin=-vmax, vmax=vmax),
                            linewidths=2.8, zorder=3)
        lc.set_array(fk)
        ax.add_collection(lc)
        ax.plot(xd, yd, 'o', ms=2.5, color='k', zorder=4)
        cb = fig.colorbar(lc, ax=ax, fraction=0.025, pad=0.01, aspect=25)
        cb.ax.set_title('kN\n拉+', fontsize=7)
        cb.ax.tick_params(labelsize=7)

        # 支座与载荷
        ax.plot(x0[0], y0[0], marker='^', ms=9, mfc='white', mec='k', zorder=5)
        ax.plot(x0[n_panel], y0[n_panel], marker='^', ms=9,
                mfc='white', mec='k', zorder=5)
        ax.text(x0[0], -0.22 * height, '铰支', ha='center', va='top', fontsize=7)
        ax.text(x0[n_panel], -0.22 * height, '滚动', ha='center', va='top',
                fontsize=7)
        for k in range(n_panel + 1):
            if external[2 * k + 1] == 0:
                continue
            ax.annotate('', xy=(x0[k], -0.18 * height),
                        xytext=(x0[k], 0.10 * height),
                        arrowprops={'arrowstyle': '->', 'color': '#c0392b',
                                    'lw': 1.1, 'shrinkA': 0, 'shrinkB': 0},
                        zorder=6)

        ax.set_aspect('equal')
        ax.set_xlim(-0.04 * span, 1.04 * span)
        ax.set_ylim(-0.42 * height, 1.3 * height)
        ax.set_xlabel('x / m', fontsize=8)
        ax.set_ylabel('y / m', fontsize=8)
        ax.tick_params(labelsize=7)
        ax.set_title(f'变形与轴力（位移放大 {scale:g} 倍）', fontsize=9)
        # 支座反力（由杆件轴力反算，与总载荷对照）
        ax.text(0.5, 0.02,
                f'支座反力 {reaction[1] / 1e3:.1f} + {reaction[2] / 1e3:.1f} = '
                f'{reaction_sum / 1e3:.1f} kN（= 总载荷）',
                transform=ax.transAxes, fontsize=7, va='bottom', ha='center',
                color='#2f855a')

        # 下图：轴力条形图
        ax2 = fig.add_subplot(gs[1])
        colors = ['#c0392b' if v >= 0 else '#2c7fb8' for v in fk]
        ax2.bar(range(n_member), fk, color=colors, width=0.75)
        ax2.axhline(0, color='k', lw=0.7)
        ax2.set_xlabel('杆件编号', fontsize=8)
        ax2.set_ylabel('轴力 / kN', fontsize=8)
        ax2.tick_params(labelsize=7)
        ax2.grid(alpha=0.25, axis='y')
        ax2.set_title('各杆轴力（拉为正，压为负）', fontsize=9)

        fig.suptitle(f'静力：跨中挠度 {abs(disp[mid_dof]) * 1e3:.2f} mm，'
                     f'最大轴力 {np.abs(forces).max() / 1e3:.1f} kN')

    plot(on_static_figure, caption='静力：轴力与变形')

    # ── 5. 动力：静平衡 → 跨中半正弦脉冲 → 逐步推进 ──
    u_static = float(disp[mid_dof])
    f_static = float(forces[mid_member])
    t_hist = np.zeros(n_step)
    u_hist = np.zeros(n_step)
    f_hist = np.zeros(n_step)
    done = [0]                              # 已完成步数（给绘图闭包用）
    solver = ConjugateGradientSolver(tolerance=1.0e-12)
    mid_lexpr = model.get_p2f(mid_dof)      # 跨中 p2f 的视图，循环里直接改 c
    vel = np.zeros(model.size)              # 批量读写速度，避免逐自由度跨语言调用
    pos = np.zeros(model.size)

    def on_dynamic_figure(fig):
        """绘制动力时程：上=跨中位移，下=跨中下弦轴力。"""
        k = max(1, done[0])
        fig.clear()
        ax1 = fig.add_subplot(2, 1, 1)
        ax1.plot(t_hist[:k], u_hist[:k] * 1e3, color='#2b6cb0', lw=1.2)
        ax1.axhline(u_static * 1e3, color='0.55', ls='--', lw=0.9, label='静力解')
        ax1.set_ylabel('跨中竖向位移 / mm')
        ax1.grid(alpha=0.3)
        ax1.legend(loc='upper right', fontsize=8)
        ax1.set_title('跨中竖向位移时程')

        ax2 = fig.add_subplot(2, 1, 2)
        ax2.plot(t_hist[:k], f_hist[:k] / 1e3, color='#c0392b', lw=1.1)
        ax2.axhline(f_static / 1e3, color='0.55', ls='--', lw=0.9, label='静力解')
        ax2.set_xlabel('时间 / s')
        ax2.set_ylabel('下弦轴力 / kN')
        ax2.grid(alpha=0.3)
        ax2.legend(loc='upper right', fontsize=8)
        ax2.set_title('跨中下弦杆轴力时程')
        fig.suptitle('动力响应：跨中半正弦脉冲')
        fig.tight_layout()

    for step in range(n_step):
        gui.break_point()
        if step % 10 == 0 or step == n_step - 1:
            gui.progress(label='动力计算', val_range=[0, n_step], value=step)
        t = step * dt
        amp = 0.0
        if pulse_time > 0 and t < pulse_time:
            amp = -pulse_ratio * load * np.sin(np.pi * t / pulse_time)
        mid_lexpr.c = float(base[mid_dof]) + amp
        model.iterate(dt=dt, solver=solver)
        if damping > 0:
            model.write_vel(vel)
            vel *= (1.0 - damping)
            model.read_vel(vel)
        t_hist[step] = t
        model.write_pos(pos)
        u_hist[step] = pos[mid_dof]
        f_hist[step] = member_forces(geo, pos, ea)[mid_member]
        done[0] = step + 1

        if step % show_every == 0 or step == n_step - 1:
            plot(on_dynamic_figure, caption='动力：跨中响应')

    if logger is not None:
        logger(f'动力：dt = {dt:g} s × {n_step} 步（{n_step * dt:g} s），'
               f'脉冲 {pulse_ratio:g}×{load / 1e3:g} kN / {pulse_time * 1e3:g} ms')
        logger(f'跨中位移：静力 {u_static * 1e3:.2f} mm → '
               f'动态 {u_hist.min() * 1e3:.2f} ~ {u_hist.max() * 1e3:.2f} mm；'
               f'下弦轴力 {f_hist.min() / 1e3:.1f} ~ {f_hist.max() / 1e3:.1f} kN')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
