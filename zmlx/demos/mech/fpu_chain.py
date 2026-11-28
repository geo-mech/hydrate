# ** desc = 'FPU 回归（Fermi–Pasta–Ulam–Tsingou）：一维非线性链，初始能量全给最低模，看能量流向高模、再部分回到最低模'
# ** highlight = '#c0392b'
#
# 【详细说明】
# FPU 实验：一维等质量链，相邻质点用**非线性弹簧**连接（β 型）：
#
#     F_i = k·(x_{i+1} - x_i) + β·(x_{i+1} - x_i)³
#
# 两端固定 x_0 = x_{N+1} = 0。初始把链拉成最低阶正弦驻波
# u_i = A·sin(π i/(N+1))、零初速度，于是**初始能量全在一阶模**。
#
# 经典结果（Fermi–Pasta–Ulam–Tsingou, 1955）：能量并没有像统计力学预期那样
# 迅速均分到所有模态，而是流向少数高模，过一段时间又**几乎全部回到一阶模**
# —— 这就是“FPU 回归”。
#
# 在 DynSys 里：
#   * 线性部分（k）直接进 p2f（固定不变）；
#   * 三次非线性项没法写进 p2f（p2f 只含线性项），所以每步把它算成**外力**
#     塞进常数项 c：
#
#         c_i = β·[(u_{i+1}-u_i)³ - (u_i-u_{i-1})³]
#
#     这正是文档里说的“p2f 是切线、非线性靠每步更新 c”的用法。
#
# 模态能量用正弦变换分解：U_n = Σ u_i sin(nπi/(N+1))·2/(N+1)，
# E_n = ½(V_n² + ω_n²U_n²)，ω_n = 2√(k/m)·sin(nπ/(2(N+1)))。
#
# ⚠️ 说明：DynSys 的一阶格式有很小的数值阻尼，长时间积分后总能量会缓慢下降；
# 本案例的 12 个一阶周期内总能量约保留 90%，足以看到“能量流出 → 部分回流”。
# 想看得更完整就减小 dt、增加周期数（代价是步数线性增加）。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def build_chain(n, stiffness, mass):
    """组装固定端的一维链（只含线性刚度）.

    Args:
        n: 质点数（>= 3）。
        stiffness: 线性刚度 k，N/m。
        mass: 每个质点质量，kg。

    Returns:
        DynSys: ``n`` 个自由度的模型。
    """
    model = DynSys()
    model.size = n
    for i in range(n):
        model.set_mass(i, mass)
        model.set_pos(i, 0.0)
        model.set_vel(i, 0.0)
        p2f = model.get_p2f(i)
        p2f.add(i, -2.0 * stiffness)     # 两端也按 2 个弹簧计（一端是固定壁）
        if i > 0:
            p2f.add(i - 1, stiffness)
        if i + 1 < n:
            p2f.add(i + 1, stiffness)
    return model


def mode_energies(pos, vel, omega, n):
    """用正弦变换算各阶模态能量.

    Args:
        pos: 位移数组（长度 n）。
        vel: 速度数组（长度 n）。
        omega: 各阶圆频率（长度 n）。
        n: 质点数。

    Returns:
        numpy.ndarray: 各阶能量，长度 n。
    """
    modes = np.arange(1, n + 1)
    sin_mat = np.sin(np.pi * np.outer(modes, np.arange(1, n + 1)) / (n + 1))
    weights = 2.0 / (n + 1)
    u = weights * (sin_mat @ pos)
    v = weights * (sin_mat @ vel)
    return 0.5 * (v ** 2 + omega ** 2 * u ** 2)


def main(n=8, stiffness=1.0, mass=1.0, beta=3.0, amplitude=1.0,
         dt_ratio=200.0, n_period=12.0, n_snap=5, logger=print):
    """主函数：FPU 链的模态能量与位移快照.

    Args:
        n: 质点数（>= 4）。
        stiffness: 线性刚度 k，N/m。
        mass: 质点质量，kg。
        beta: 三次非线性系数，N/m³。
        amplitude: 初始一阶模幅值，m。
        dt_ratio: 每周期最少步数（dt = T_min / dt_ratio）。
        n_period: 积分多少个一阶周期。
        n_snap: 位移快照数（2~6）。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    if n < 4:
        raise ValueError(f'质点数必须 >= 4，实际 {n}')
    if stiffness <= 0 or mass <= 0 or beta <= 0 or amplitude <= 0:
        raise ValueError('stiffness/mass/beta/amplitude 必须为正')
    if dt_ratio < 50 or n_period <= 0:
        raise ValueError(f'dt_ratio/n_period 不合法：{dt_ratio}, {n_period}')
    if not 2 <= n_snap <= 6:
        raise ValueError(f'快照数必须在 [2, 6]，实际 {n_snap}')

    n, n_snap = int(n), int(n_snap)
    omega_max = 2.0 * np.sqrt(stiffness / mass)
    omega1 = 2.0 * np.sqrt(stiffness / mass) * np.sin(np.pi / (2.0 * (n + 1)))
    t1 = 2.0 * np.pi / omega1
    dt = (2.0 * np.pi / omega_max) / dt_ratio
    n_step = max(100, int(n_period * t1 / dt))
    omega = 2.0 * np.sqrt(stiffness / mass) * np.sin(
        np.pi * np.arange(1, n + 1) / (2.0 * (n + 1)))

    model = build_chain(n, stiffness, mass)
    u0 = amplitude * np.sin(np.pi * np.arange(1, n + 1) / (n + 1))
    for i in range(n):
        model.set_pos(i, float(u0[i]))

    # 非线性力（显式）+ 线性 p2f
    solver = ConjugateGradientSolver(tolerance=1.0e-14)
    pos = np.zeros(n)
    vel = np.zeros(n)
    energy = np.zeros((n_step, n))
    total = np.zeros(n_step)
    snap_steps = sorted({max(1, int(frac * n_step)) - 1
                         for frac in np.linspace(0.0, 1.0, n_snap)})
    snaps, snap_times = [], []

    for step in range(n_step):
        gui.break_point()
        if step % 200 == 0:
            gui.progress(label='FPU', val_range=[0, n_step], value=step)
        model.write_pos(pos)
        model.write_vel(vel)
        for i in range(n):
            right = (pos[i + 1] if i + 1 < n else 0.0) - pos[i]
            left = pos[i] - (pos[i - 1] if i > 0 else 0.0)
            model.get_p2f(i).c = beta * (right ** 3 - left ** 3)
        model.iterate(dt=dt, solver=solver)
        model.write_pos(pos)
        model.write_vel(vel)
        e = mode_energies(pos, vel, omega, n)
        energy[step, :] = e
        total[step] = e.sum()
        if step in snap_steps:
            snaps.append(pos.copy())
            snap_times.append(step * dt / t1)

    e0 = energy[0, 0]
    e1 = energy[:, 0] / e0
    dip = int(np.argmin(e1))
    if logger is not None:
        logger(f'{n} 个质点，k={stiffness:g}，β={beta:g}，A={amplitude:g}；'
               f'T1={t1:.3f} s，dt={dt:.4f} s，共 {n_step} 步'
               f'（{n_period:g} 个 T1）')
        logger(f'E1 最低点 t={dip * dt / t1:.2f} T1（{e1[dip] * 100:.1f}%），'
               f'结束 {e1[-1] * 100:.1f}%；'
               f'总能量保留 {total[-1] / total[0] * 100:.1f}%')

    def on_energy_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        time = np.arange(n_step) * dt / t1
        for k, color in zip(range(min(4, n)),
                            ('#c0392b', '#2f855a', '#2b6cb0', '#8e44ad')):
            ax.plot(time, energy[:, k] / e0, color=color, lw=1.0,
                    label=f'第 {k + 1} 阶模')
        ax.axhline(1.0 / n, color='0.6', ls=':', lw=0.8,
                   label='均分值 1/N')
        ax.set_xlabel('时间 / T1')
        ax.set_ylabel('模态能量 / E1(0)')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        ax.set_title(f'FPU：能量流出最低模，再部分回流（β={beta:g}）')
        fig.tight_layout()

    def on_shape_figure(fig):
        fig.clear()
        ncols = 2
        nrows = (len(snaps) + 1) // 2
        gs = fig.add_gridspec(nrows, ncols, left=0.08, right=0.97,
                              top=0.88, bottom=0.08, hspace=0.4, wspace=0.2)
        for k, (snap, t) in enumerate(zip(snaps, snap_times)):
            ax = fig.add_subplot(gs[k // ncols, k % ncols])
            ax.plot(np.arange(1, n + 1), snap, 'o-', ms=3, lw=1.0)
            ax.plot(np.arange(1, n + 1), u0, '--', color='0.6', lw=0.8,
                    label='初始形状' if k == 0 else None)
            ax.set_ylim(-1.3 * amplitude, 1.3 * amplitude)
            ax.set_title(f't = {t:.2f} T1', fontsize=8)
            ax.grid(alpha=0.3)
            if k == 0:
                ax.legend(fontsize=7)
        fig.suptitle('FPU：链的形状（初始 → 变形 → 回归）')

    plot(on_energy_figure, caption='FPU：模态能量')
    plot(on_shape_figure, caption='FPU：链的形状')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
