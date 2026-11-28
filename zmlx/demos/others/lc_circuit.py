# ** desc = '把 LC 电路映射成 DynSys 的 mass/stiffness：单回路振荡（对照解析解）与 LC 传输线中的波传播'
# ** highlight = '#4575b4'
#
# 【详细说明】
# 这个案例**不含任何力学**：它把电路当成一个线性动力系统，用 DynSys 求解，
# 以此说明 DynSys 是「通用的线性动力系统」而不是「固体力学专用」。
#
# 映射关系（SI 单位）：
#
#     电路量                         DynSys 自由度
#     电荷        q   (C)      ↔    位置 pos
#     电流        i = dq/dt (A)↔    速度 vel
#     电感        L   (H)      ↔    质量 mass
#     电容的倒量  1/C (1/F)    ↔    p2f 的线性系数（刚度）
#     电容电压    V = q/C (V)  ↔    恢复力 f = -q/C
#
# 对单个 LC 回路：L·q'' + q/C = 0，即 m·x'' = -K·x（m=L、K=1/C），
# 振荡频率 ω = 1/√(LC)。对 N 节 LC 梯形网络（传输线）：
#
#     L·q_k'' = (q_{k-1} - 2·q_k + q_{k+1}) / C
#
# 正好是「质量 L、刚度 1/C」的一维链；两端开路（i=0）时端点少一个邻居。
# 于是同一个 DynSys 能同时算：电路振荡、传输线里的行波与反射、以及（如果加
# 速度衰减）RLC 的阻尼衰减。
#
# 案例分两部分：
#   1. 单回路：跑 3 个周期，把 q(t) 与解析解 q0·cos(ωt) 对比，并画总能量；
#   2. 传输线：在端点注入初始电荷，画「空间-时间」图，看波传播与端部反射。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def build_tank(inductance, capacitance, q0):
    """单 LC 回路：1 个自由度（电容上的电荷）.

    Args:
        inductance: 电感，H。
        capacitance: 电容，F。
        q0: 初始电荷，C。

    Returns:
        DynSys: 1 个自由度的模型（``pos`` = 电荷）。
    """
    model = DynSys()
    model.size = 1
    model.set_mass(0, inductance)          # 质量 ↔ 电感
    model.set_pos(0, q0)                   # 位置 ↔ 电荷
    model.set_vel(0, 0.0)                  # 速度 ↔ 电流
    model.get_p2f(0).add(0, -1.0 / capacitance)   # 力 = -q/C
    return model


def build_line(n_node, inductance, capacitance, q0):
    """N 节 LC 梯形网络（两端开路）：每个节点一个自由度.

    Args:
        n_node: 节点数（>= 3）。
        inductance: 每节电感，H。
        capacitance: 每个节点对地电容，F。
        q0: 第 0 个节点的初始电荷，C。

    Returns:
        DynSys: ``n_node`` 个自由度的模型。
    """
    model = DynSys()
    model.size = n_node
    for k in range(n_node):
        model.set_mass(k, inductance)
        model.set_pos(k, q0 if k == 0 else 0.0)
        model.set_vel(k, 0.0)

    # L·q_k'' = (q_{k-1} - 2·q_k + q_{k+1}) / C；开路端只有一个邻居。
    for k in range(n_node):
        degree = (1 if k > 0 else 0) + (1 if k + 1 < n_node else 0)
        p2f = model.get_p2f(k)
        p2f.add(k, -degree / capacitance)
        if k > 0:
            p2f.add(k - 1, 1.0 / capacitance)
        if k + 1 < n_node:
            p2f.add(k + 1, 1.0 / capacitance)
    return model


def main(inductance=1.0e-3, capacitance=1.0e-6, q0=1.0e-6,
         n_node=12, dt=1.0e-7, n_step=6000, show_every=1500, logger=print):
    """主函数：单 LC 回路 + LC 传输线，验证 DynSys 可以当电路求解器.

    Args:
        inductance: 电感，H。
        capacitance: 电容，F。
        q0: 初始电荷，C。
        n_node: 传输线的节点数（>= 3）。
        dt: 时间步长，s。
        n_step: 步数。
        show_every: 每隔多少步刷新一次图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    if inductance <= 0 or capacitance <= 0 or q0 <= 0:
        raise ValueError(f'L/C/q0 必须为正，实际 {inductance}, {capacitance}, {q0}')
    if n_node < 3:
        raise ValueError(f'节点数必须 >= 3，实际 {n_node}')
    if dt <= 0 or n_step < 10 or show_every < 1:
        raise ValueError(f'dt/步数/绘图间隔不合法：{dt}, {n_step}, {show_every}')

    n_node, n_step, show_every = int(n_node), int(n_step), int(show_every)

    # ── 1. 单回路：数值解 vs 解析解 ──
    omega0 = 1.0 / np.sqrt(inductance * capacitance)      # rad/s
    f0 = omega0 / (2.0 * np.pi)
    tank = build_tank(inductance, capacitance, q0)
    solver = ConjugateGradientSolver(tolerance=1.0e-14)

    t = np.arange(n_step) * dt
    q_sim = np.zeros(n_step)
    i_sim = np.zeros(n_step)
    for step in range(n_step):
        gui.break_point()
        if step % 10 == 0:
            gui.progress(label='LC 振荡', val_range=[0, n_step], value=step)
        tank.iterate(dt=dt, solver=solver)
        q_sim[step] = tank.get_pos(0)
        i_sim[step] = tank.get_vel(0)

    q_exact = q0 * np.cos(omega0 * t)
    energy = 0.5 * inductance * i_sim ** 2 + 0.5 * q_sim ** 2 / capacitance
    energy_ratio = energy / energy[0]

    # 从数值解估频率：第一次过零在 T/4
    zero_id = np.argmax(q_sim <= 0.0)
    period_sim = 4.0 * t[zero_id] if zero_id > 0 else np.nan
    f_sim = 1.0 / period_sim if period_sim > 0 else np.nan

    # ── 2. 单回路结果图：电荷 + 能量 ──
    def on_tank_figure(fig):
        fig.clear()
        ax1 = fig.add_subplot(2, 1, 1)
        ax1.plot(t * 1e3, q_sim / q0, color='#2b6cb0', lw=1.2, label='DynSys')
        ax1.plot(t * 1e3, q_exact / q0, color='#c0392b', ls='--', lw=1.0,
                 label='解析 q0·cos(ωt)')
        ax1.set_ylabel('归一化电荷 q/q0')
        ax1.grid(alpha=0.3)
        ax1.legend(loc='upper right', fontsize=8)
        ax1.set_title(f'单 LC 回路：L={inductance:g} H，C={capacitance:g} F，'
                      f'f0={f0:.1f} Hz')

        ax2 = fig.add_subplot(2, 1, 2)
        ax2.plot(t * 1e3, energy_ratio, color='#2f855a', lw=1.2)
        ax2.set_xlabel('时间 / ms')
        ax2.set_ylabel('总能量 E/E0')
        ax2.set_ylim(0.0, 1.05)
        ax2.grid(alpha=0.3)
        ax2.set_title('总能量（0.5·L·i^2 + 0.5·q^2/C）：缓慢下降来自一阶格式的数值阻尼')
        fig.suptitle('LC 回路 = mass(L) + stiffness(1/C)')
        fig.tight_layout()

    plot(on_tank_figure, caption='LC 振荡：仿真 vs 解析')

    # ── 3. 传输线：空间-时间图 ──
    line = build_line(n_node, inductance, capacitance, q0)
    q_line = np.zeros((n_step, n_node))
    pos = np.zeros(n_node)
    done = [0]

    def on_line_figure(fig):
        """传输线结果：空间-时间图 + 若干时刻的快照."""
        k = max(2, done[0])
        fig.clear()
        ax = fig.add_subplot(2, 1, 1)
        vmax = max(0.5, float(np.abs(q_line[:k] / q0).max()))
        im = ax.imshow(q_line[:k].T / q0, aspect='auto', origin='lower',
                       extent=[0, t[k - 1] * 1e3, -0.5, n_node - 0.5],
                       cmap='RdBu_r', vmin=-vmax, vmax=vmax,
                       interpolation='nearest')
        cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
        cb.set_label('q/q0', fontsize=8)
        cb.ax.tick_params(labelsize=7)
        ax.set_xlabel('时间 / ms')
        ax.set_ylabel('节点编号')
        ax.set_title('LC 传输线：空间-时间图（波从节点 0 出发，在两端反射）')

        ax2 = fig.add_subplot(2, 1, 2)
        for frac in (0.10, 0.25, 0.40, 0.55, 0.70, 0.85):
            step = min(k - 1, int(frac * (n_step - 1)))
            ax2.plot(range(n_node), q_line[step, :] / q0, marker='o', ms=2,
                     lw=1.0, label=f't = {t[step] * 1e3:.2f} ms')
        ax2.set_xlabel('节点编号')
        ax2.set_ylabel('归一化电荷 q/q0')
        ax2.grid(alpha=0.3)
        ax2.legend(fontsize=7, ncol=2)
        ax2.set_title('不同时刻的电荷分布')
        fig.suptitle(f'LC 传输线（{n_node} 节，L={inductance:g} H，'
                     f'C={capacitance:g} F）')
        fig.tight_layout()

    for step in range(n_step):
        gui.break_point()
        if step % 10 == 0:
            gui.progress(label='LC 传输线', val_range=[0, n_step], value=step)
        line.iterate(dt=dt, solver=solver)
        line.write_pos(pos)
        q_line[step, :] = pos
        done[0] = step + 1
        if step % show_every == 0 or step == n_step - 1:
            plot(on_line_figure, caption='LC 传输线：波传播')

    if logger is not None:
        logger(f'单回路：L={inductance:g} H，C={capacitance:g} F → '
               f'理论 f0={f0:.1f} Hz（T0={1e3 / f0:.3f} ms）')
        if np.isfinite(f_sim):
            logger(f'仿真 f={f_sim:.1f} Hz（过零估计）；'
                   f'能量 {energy_ratio[-1] * 100:.2f}%（首末比，含格式的数值阻尼）')
        else:
            logger(f'仿真时长不足 T/4，无法用过零估频；'
                   f'能量 {energy_ratio[-1] * 100:.2f}%')
        logger(f'传输线：{n_node} 节，最高模 f_max={f0:.1f} Hz × 2 = {2 * f0:.1f} Hz，'
               f'推进 {n_step * dt * 1e3:g} ms')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
