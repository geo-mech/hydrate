# ** desc = '摆波（pendulum wave）：一排长度递变的单摆，用 DynSys 的 N 个独立自由度做出“流动-蛇形-复位”图案'
# ** highlight = '#8e44ad'
#
# 【详细说明】
# 摆波是科学馆里常见的展品：一排单摆，长度按规律递减，让它们在同一个总周期 T 内
# 分别完成 n、n+1、n+2 … 次振荡（n 为整数）。于是：
#
#   * t = 0 时所有摆同相（都拉到同一个角度）；
#   * 中间时刻相位差逐渐拉开，看起来像一条“波”在摆动；
#   * t = T 时每个摆都完成了整数次振荡，重新对齐 —— 图案“复位”。
#
# 用 DynSys 实现非常直接：每个摆就是一个**独立的 1 自由度**小角度振子
#
#     θ'' = -(g/L)·θ        →   mass = 1，p2f 系数 = -g/L
#
# 其中 θ 是摆角（rad）、L 是摆长（m）。摆长由“总周期 / 振荡次数”反推：
#
#     T_k = t_cycle / (n_min + k)，   L_k = g·(T_k / 2π)²
#
# 每完成一次振荡的摆长都不同，所以初始时把 N 个摆都拉到同一角度 θ0 再释放，
# 就会出现摆波图案。这个案例顺便说明：**DynSys 的每个自由度可以是一个完全独立
# 的振子**，耦合并不是必须的。
#
# ⚠️ 两点物理/数值说明：
#   1. 用的是**小角度**近似（θ0 默认 0.2 rad ≈ 11.5°）；真实单摆的周期会随振幅
#      略微变长（θ0²/16 量级），所以“复位”不会绝对精确；
#   2. DynSys 的积分格式是一阶、带数值阻尼的，振幅会缓慢衰减；本案例会打印复位
#      时的振幅比，图上也能看到（这是格式的性质，不是 bug）。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot

G = 9.81          # 重力加速度，m/s²


def build(n_pend, n_min, t_cycle, theta0):
    """按「总周期 / 振荡次数」反推摆长，并组装 N 个独立的单摆.

    Args:
        n_pend: 摆的个数。
        n_min: 最慢的摆在 ``t_cycle`` 内完成的振荡次数（整数）。
        t_cycle: 总周期，s。
        theta0: 初始摆角，rad。

    Returns:
        tuple: ``(model, counts, periods, lengths)``。``counts`` 是每个摆的振荡
        次数，``periods`` 是周期（s），``lengths`` 是摆长（m）。
    """
    counts = [n_min + k for k in range(n_pend)]
    periods = [t_cycle / n for n in counts]
    lengths = [G * (period / (2.0 * np.pi)) ** 2 for period in periods]

    model = DynSys()
    model.size = n_pend
    for k in range(n_pend):
        model.set_mass(k, 1.0)             # 质量取 1，周期与质量无关
        model.set_pos(k, theta0)           # 位置 = 摆角
        model.set_vel(k, 0.0)              # 速度 = 角速度
        model.get_p2f(k).add(k, -G / lengths[k])   # 恢复力矩 = -g/L·θ
    return model, counts, periods, lengths


def main(n_pend=12, n_min=6, t_cycle=12.0, theta0=0.2,
         dt=5.0e-4, n_step=24000, show_every=3000, logger=print):
    """主函数：模拟摆波，并画出空间-时间图与几个时刻的摆动快照.

    Args:
        n_pend: 摆的个数（3~30）。
        n_min: 最慢的摆在 ``t_cycle`` 内完成的振荡次数（>= 2）。
        t_cycle: 总周期，s。
        theta0: 初始摆角，rad（建议 <= 0.3，保证小角度近似）。
        dt: 时间步长，s。
        n_step: 步数。
        show_every: 每隔多少步刷新一次空间-时间图。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    if not 3 <= n_pend <= 30:
        raise ValueError(f'摆的个数必须在 [3, 30]，实际 {n_pend}')
    if n_min < 2:
        raise ValueError(f'振荡次数必须 >= 2，实际 {n_min}')
    if t_cycle <= 0 or not 0.0 < theta0 <= 0.6:
        raise ValueError(f't_cycle 必须 > 0、theta0 必须在 (0, 0.6]，实际 {t_cycle}, {theta0}')
    if dt <= 0 or n_step < 100 or show_every < 1:
        raise ValueError(f'dt/步数/绘图间隔不合法：{dt}, {n_step}, {show_every}')

    n_pend, n_step, show_every = int(n_pend), int(n_step), int(show_every)

    model, counts, periods, lengths = build(n_pend, n_min, t_cycle, theta0)
    solver = ConjugateGradientSolver(tolerance=1.0e-14)

    t = np.arange(n_step) * dt
    theta = np.zeros((n_step, n_pend))     # 每个摆的摆角
    pos = np.zeros(n_pend)
    done = [0]
    t_end = float(t[-1])
    full_cycle = t_end >= t_cycle * 0.999

    def on_wave_figure(fig):
        """空间-时间图 + 几个时刻的摆角分布."""
        k = max(2, done[0])
        fig.clear()
        gs = fig.add_gridspec(2, 1, height_ratios=[1.25, 1.0], hspace=0.45,
                              left=0.10, right=0.88, top=0.90, bottom=0.09)
        ax = fig.add_subplot(gs[0])
        stride = max(1, k // 4000)
        im = ax.imshow(theta[:k:stride].T, aspect='auto', origin='lower',
                       extent=[0, t[k - 1], -0.5, n_pend - 0.5],
                       cmap='RdBu_r', vmin=-theta0, vmax=theta0,
                       interpolation='nearest')
        cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01)
        cb.set_label('摆角 θ / rad', fontsize=8)
        cb.ax.tick_params(labelsize=7)
        ax.set_xlabel('时间 / s')
        ax.set_ylabel('摆的编号（长度从长到短）')
        suffix = (f'（t = {t_cycle:g} s 复位）' if full_cycle
                  else f'（仿真 {t_end:.2f} s，未到复位）')
        ax.set_title(f'摆波：{n_pend} 个单摆，{n_min}~{n_min + n_pend - 1} 次/'
                     f'{t_cycle:g} s{suffix}')

        ax2 = fig.add_subplot(gs[1])
        for frac in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            step = min(k - 1, int(frac * (n_step - 1)))
            ax2.plot(range(n_pend), theta[step, :] / theta0, marker='o', ms=2,
                     lw=1.0, label=f't = {t[step]:.2f} s')
        ax2.set_xlabel('摆的编号')
        ax2.set_ylabel('归一化摆角 θ/θ0')
        ax2.grid(alpha=0.3)
        ax2.legend(fontsize=7, ncol=2)
        ax2.set_title('不同时刻的摆角分布（“波”的形状）')

    for step in range(n_step):
        gui.break_point()
        if step % 200 == 0:
            gui.progress(label='摆波', val_range=[0, n_step], value=step)
        model.iterate(dt=dt, solver=solver)
        model.write_pos(pos)
        theta[step, :] = pos
        done[0] = step + 1
        if step % show_every == 0:
            plot(on_wave_figure, caption='摆波：空间-时间图')

    # 复位时刻的对齐程度（只有跑满一个周期才有意义）
    reset_amp = reset_spread = None
    if full_cycle:
        reset = theta[-1, :] / theta0
        reset_amp = float(np.mean(reset))
        reset_spread = float(np.std(theta[-1, :]) / theta0)

    # 几个时刻的摆动快照
    fractions = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
    snap_steps = [min(n_step - 1, int(frac * (n_step - 1))) for frac in fractions]
    length_max = max(lengths)
    spacing = 0.055 * length_max

    def on_snapshot_figure(fig):
        """2×3 个面板：不同时刻的摆锤位置."""
        import matplotlib.cm as cm
        fig.clear()
        colors = [cm.viridis(k / max(1, n_pend - 1)) for k in range(n_pend)]
        for idx, (frac, step) in enumerate(zip(fractions, snap_steps)):
            ax = fig.add_subplot(2, 3, idx + 1)
            ax.plot([-0.55 * length_max, 0.55 * length_max], [0, 0],
                    color='k', lw=3)
            for k in range(n_pend):
                x0 = (k - (n_pend - 1) / 2.0) * spacing
                angle = theta[step, k]
                x1 = x0 + lengths[k] * np.sin(angle)
                y1 = -lengths[k] * np.cos(angle)
                ax.plot([x0, x1], [0, y1], color='0.55', lw=0.7)
                ax.plot(x1, y1, 'o', ms=4.5, color=colors[k])
            ax.set_aspect('equal')
            ax.set_xlim(-0.55 * length_max, 0.55 * length_max)
            ax.set_ylim(-1.05 * length_max, 0.05 * length_max)
            ax.axis('off')
            ax.set_title(f't = {t[step]:.2f} s', fontsize=8)
        fig.suptitle(f'摆波快照：t = 0 同相 → t = {t_end:.2f} s')
        fig.tight_layout()

    plot(on_wave_figure, caption='摆波：空间-时间图')
    plot(on_snapshot_figure, caption='摆波：摆动快照')

    if logger is not None:
        logger(f'{n_pend} 个摆：振荡 {counts[0]}~{counts[-1]} 次 / {t_cycle:g} s；'
               f'周期 {periods[-1]:.3f}~{periods[0]:.3f} s；'
               f'摆长 {lengths[-1]:.3f}~{lengths[0]:.3f} m')
        if full_cycle:
            logger(f'复位时刻（t={t_cycle:g} s）：平均振幅为初始的 '
                   f'{reset_amp * 100:.1f}%（一阶格式的数值阻尼）；'
                   f'各摆角度离散度 {reset_spread:.3f}')
        else:
            logger(f'仿真时长 {t_end:.3f} s 未满一个周期 {t_cycle:g} s，'
                   f'看不到“复位”；增大步数即可')
        logger(f'小角度近似：theta0={theta0:g} rad，'
               f'周期修正约 {(theta0 ** 2 / 16) * 100:.2f}%')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
