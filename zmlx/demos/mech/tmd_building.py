# ** desc = '建筑 + 调谐质量阻尼器（TMD）：6 层剪切型建筑在基底正弦激励下的扫频响应，对比有/无 TMD 的共振峰与时程'
# ** highlight = '#2f855a'
#
# 【详细说明】
# 把一栋 N 层建筑简化成“剪切型”串联振子：每层质量 m、层间刚度 k，底层与地面
# 相连。第 i 层的运动方程（x_0 为地面、相对位移）：
#
#     m·x_i'' = k·(x_{i-1} - x_i) + k·(x_{i+1} - x_i)
#
# 顶部再加一个**调谐质量阻尼器**（TMD）：质量 m_d、刚度 k_d、阻尼 c_d，只与
# 顶层相连。TMD 的固有频率调到建筑一阶频率 f1，于是它像一个“吸振器”：把
# 顶层的振动能量吸到自己身上，把原来的单峰劈成两个矮峰。
#
# 在 DynSys 里：
#   * 每层一个自由度：mass = m，p2f 系数 = ±k；
#   * TMD 一个自由度：mass = m_d，与顶层用 ±k_d 耦合；
#   * 阻尼不在 p2f 里（p2f 只含位置项），用“每步速度乘性衰减”实现：
#     建筑 ζ_b=2%，TMD ζ_d=10%。
#
# 激励用**基底加速度** a_g(t)=A_g·sin(ωt)：等效于每层受惯性力 -m·a_g，
# TMD 受 -m_d·a_g。扫频范围 0.75~1.25 倍一阶频率，测稳态时顶层相对位移的
# 半幅值，画频响曲线；再在 f1 处跑时程，直观看到 TMD 把振幅压下去。
#
# 说明：DynSys 的积分格式本身有很小的数值阻尼（一阶），在 200 步/周期下每
# 周期约 2~3%，与建筑的 2% 物理阻尼同量级；扫频曲线因此不会出现“无穷大”
# 的尖峰，这是格式性质，不是 bug。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

# Created by DeepSeek, 2026-11-26.

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def fundamental_frequency(n_floor, mass, stiffness):
    """用特征值算均匀剪切型建筑的一阶频率（rad/s）.

    Args:
        n_floor: 层数。
        mass: 每层质量，kg。
        stiffness: 层间刚度，N/m。

    Returns:
        float: 一阶圆频率 ω1，rad/s。
    """
    n = int(n_floor)
    k_mat = np.zeros((n, n))
    for i in range(n):
        below = 1 if i > 0 else 0
        above = 1 if i + 1 < n else 0
        ground = 1 if i == 0 else 0
        k_mat[i, i] = (below + above + ground) * stiffness
        if i > 0:
            k_mat[i, i - 1] = -stiffness
        if i + 1 < n:
            k_mat[i, i + 1] = -stiffness
    # 质量矩阵是 m·I，所以 K/m 对称，直接求特征值
    eigenvalues = np.linalg.eigvalsh(k_mat / mass)
    return float(np.sqrt(max(eigenvalues[0], 1.0e-30)))


def build_building(n_floor, mass, stiffness, tmd_mass=0.0, tmd_stiffness=0.0):
    """组装建筑（可选顶部 TMD）.

    Args:
        n_floor: 层数。
        mass: 每层质量，kg。
        stiffness: 层间刚度，N/m。
        tmd_mass: TMD 质量，kg；0 表示没有 TMD。
        tmd_stiffness: TMD 刚度，N/m。

    Returns:
        DynSys: 自由度 = 层数（+ 有 TMD 时 1）。
    """
    has_tmd = tmd_mass > 0 and tmd_stiffness > 0
    n = int(n_floor) + (1 if has_tmd else 0)
    model = DynSys()
    model.size = n
    for i in range(n):
        model.set_mass(i, mass if i < n_floor else tmd_mass)
        model.set_pos(i, 0.0)
        model.set_vel(i, 0.0)

    for i in range(n_floor):
        below = 1 if i > 0 else 0
        above = 1 if i + 1 < n_floor else 0
        ground = 1 if i == 0 else 0
        p2f = model.get_p2f(i)
        p2f.add(i, -(below + above + ground) * stiffness)
        if i > 0:
            p2f.add(i - 1, stiffness)
        if i + 1 < n_floor:
            p2f.add(i + 1, stiffness)
        if has_tmd and i == n_floor - 1:
            p2f.add(i, -tmd_stiffness)
            p2f.add(n_floor, tmd_stiffness)

    if has_tmd:
        p2f = model.get_p2f(n_floor)
        p2f.add(n_floor, -tmd_stiffness)
        p2f.add(n_floor - 1, tmd_stiffness)
    return model


def run_case(model, n_floor, mass, tmd_mass, omega, omega1, ground_acc, dt,
             n_step, zeta_b, zeta_d):
    """推进一次：基底正弦激励，返回顶层相对位移时程（m）.

    Args:
        model: :func:`build_building` 的模型。
        n_floor: 层数。
        mass: 每层质量，kg。
        tmd_mass: TMD 质量（0 表示无）。
        omega: 激励圆频率，rad/s。
        omega1: 建筑一阶圆频率，rad/s（阻尼按它算，与激励频率无关）。
        ground_acc: 基底加速度幅值，m/s²。
        dt: 时间步长，s。
        n_step: 步数。
        zeta_b: 建筑阻尼比。
        zeta_d: TMD 阻尼比（无 TMD 时忽略）。

    Returns:
        numpy.ndarray: 顶层相对位移，长度 ``n_step``。
    """
    has_tmd = tmd_mass > 0
    solver = ConjugateGradientSolver(tolerance=1.0e-13)
    t = np.arange(n_step) * dt
    top = np.zeros(n_step)

    for step in range(n_step):
        gui.break_point()
        if step % 200 == 0:
            gui.progress(label='建筑扫频', val_range=[0, n_step], value=step)
        acc = ground_acc * np.sin(omega * t[step])
        for i in range(n_floor):
            model.get_p2f(i).c = -mass * acc
        if has_tmd:
            model.get_p2f(n_floor).c = -tmd_mass * acc
        model.iterate(dt=dt, solver=solver)

        # 阻尼：p2f 只有位置项，速度阻尼用乘性衰减近似
        damp_b = 1.0 - zeta_b * omega1 * dt
        for i in range(n_floor):
            model.set_vel(i, model.get_vel(i) * damp_b)
        if has_tmd:
            model.set_vel(n_floor,
                          model.get_vel(n_floor) * (1.0 - zeta_d * omega1 * dt))
        top[step] = model.get_pos(n_floor - 1)
    return top


def sweep(model, n_floor, mass, tmd_mass, f1, omega1, ground_acc, dt,
          n_period, n_freq, zeta_b, zeta_d):
    """扫频：返回频率比与顶层稳态半幅值（m）.

    Args:
        model: 建筑模型。
        n_floor: 层数。
        mass: 每层质量，kg。
        tmd_mass: TMD 质量。
        f1: 一阶频率，Hz。
        ground_acc: 基底加速度幅值，m/s²。
        dt: 时间步长，s。
        n_period: 每个频点跑多少个周期。
        n_freq: 频点数。
        zeta_b: 建筑阻尼比。
        zeta_d: TMD 阻尼比。

    Returns:
        tuple: ``(ratios, amps)``，``ratios`` 是 f/f1，``amps`` 是半幅值（m）。
    """
    n_step = max(100, int(n_period / f1 / dt))
    ratios, amps = [], []
    for freq_ratio in np.linspace(0.75, 1.25, int(n_freq)):
        omega = 2.0 * np.pi * f1 * float(freq_ratio)
        top = run_case(model, n_floor, mass, tmd_mass, omega, omega1,
                       ground_acc, dt, n_step, zeta_b, zeta_d)
        tail = top[int(0.6 * n_step):]
        amps.append(0.5 * (float(tail.max()) - float(tail.min())))
        ratios.append(float(freq_ratio))
    return np.array(ratios), np.array(amps)


def main(n_floor=6, mass=1.0e4, stiffness=1.0e7, damping_ratio=0.03,
         tmd_mass_ratio=0.05, tmd_damping_ratio=0.10, ground_acc=0.3,
         freq_min=0.75, freq_max=1.25, n_freq=11, n_period=12,
         n_period_time=16, logger=print):
    """主函数：扫频对比 + 共振点时程.

    Args:
        n_floor: 层数（2~30）。
        mass: 每层质量，kg。
        stiffness: 层间刚度，N/m。
        damping_ratio: 建筑阻尼比（0~0.2）。
        tmd_mass_ratio: TMD 质量 / 建筑总质量（0 表示无 TMD，<=0.3）。
        tmd_damping_ratio: TMD 阻尼比（0.01~0.5）。
        ground_acc: 基底加速度幅值，m/s²。
        freq_min: 扫频下限（× f1）。
        freq_max: 扫频上限（× f1）。
        n_freq: 扫频点数。
        n_period: 每个频点积分多少个周期。
        n_period_time: 共振点看多少个周期的时程。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    if not 2 <= n_floor <= 30:
        raise ValueError(f'层数必须在 [2, 30]，实际 {n_floor}')
    if mass <= 0 or stiffness <= 0 or ground_acc <= 0:
        raise ValueError(f'mass/stiffness/ground_acc 必须为正，实际 '
                         f'{mass}, {stiffness}, {ground_acc}')
    if not 0.0 <= damping_ratio < 0.5:
        raise ValueError(f'建筑阻尼比必须在 [0, 0.5)，实际 {damping_ratio}')
    if not 0.0 <= tmd_mass_ratio <= 0.3:
        raise ValueError(f'TMD 质量比必须在 [0, 0.3]，实际 {tmd_mass_ratio}')
    if not 0.01 <= tmd_damping_ratio <= 0.5:
        raise ValueError(f'TMD 阻尼比必须在 [0.01, 0.5]，实际 {tmd_damping_ratio}')
    if not 0.5 <= freq_min < freq_max <= 1.5 or n_freq < 3:
        raise ValueError(f'扫频范围/点数不合法：{freq_min}, {freq_max}, {n_freq}')
    if n_period < 3 or n_period_time < 3:
        raise ValueError(f'周期数必须 >= 3，实际 {n_period}, {n_period_time}')

    n_floor, n_freq = int(n_floor), int(n_freq)
    n_period, n_period_time = int(n_period), int(n_period_time)

    omega1 = fundamental_frequency(n_floor, mass, stiffness)
    f1 = omega1 / (2.0 * np.pi)
    t1 = 1.0 / f1
    dt = t1 / 200.0
    total_mass = n_floor * mass
    tmd_mass = tmd_mass_ratio * total_mass
    tmd_stiffness = tmd_mass * omega1 ** 2 if tmd_mass > 0 else 0.0

    bare = build_building(n_floor, mass, stiffness)
    tuned = (build_building(n_floor, mass, stiffness,
                            tmd_mass=tmd_mass, tmd_stiffness=tmd_stiffness)
             if tmd_mass > 0 else None)

    ratios, amps_bare = sweep(bare, n_floor, mass, 0.0, f1, omega1,
                              ground_acc, dt, n_period, n_freq,
                              damping_ratio, 0.0)
    if tuned is not None:
        _, amps_tmd = sweep(tuned, n_floor, mass, tmd_mass, f1, omega1,
                            ground_acc, dt, n_period, n_freq,
                            damping_ratio, tmd_damping_ratio)
    else:
        amps_tmd = None

    # 共振点时程
    n_time = max(100, int(n_period_time / f1 / dt))
    t = np.arange(n_time) * dt
    top_bare = run_case(bare, n_floor, mass, 0.0, 2.0 * np.pi * f1, omega1,
                        ground_acc, dt, n_time, damping_ratio, 0.0)
    if tuned is not None:
        top_tmd = run_case(tuned, n_floor, mass, tmd_mass, 2.0 * np.pi * f1,
                           omega1, ground_acc, dt, n_time, damping_ratio,
                           tmd_damping_ratio)
    else:
        top_tmd = None

    peak_bare = 0.5 * (float(top_bare[-int(0.4 * n_time):].max())
                       - float(top_bare[-int(0.4 * n_time):].min()))
    peak_tmd = (0.5 * (float(top_tmd[-int(0.4 * n_time):].max())
                       - float(top_tmd[-int(0.4 * n_time):].min()))
                if top_tmd is not None else None)

    if logger is not None:
        logger(f'{n_floor} 层：m={mass:g} kg/层，k={stiffness:g} N/m；'
               f'f1={f1:.3f} Hz（T1={t1:.3f} s），总质量 {total_mass:g} kg')
        logger(f'TMD：质量 {tmd_mass:g} kg（{tmd_mass_ratio * 100:g}%），'
               f'频率调到 {f1:.3f} Hz，阻尼比 {tmd_damping_ratio:g}')
        logger(f'共振点顶层半幅值：无 TMD {peak_bare * 1e3:.2f} mm'
               + (f'，有 TMD {peak_tmd * 1e3:.2f} mm'
                  f'（降低 {100 * (1 - peak_tmd / max(peak_bare, 1e-30)):.1f}%）'
                  if peak_tmd is not None else ''))

    def on_time_figure(fig):
        """共振点：有/无 TMD 的顶层位移时程."""
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.plot(t, top_bare * 1e3, color='#c0392b', lw=1.0, label='无 TMD')
        if top_tmd is not None:
            ax.plot(t, top_tmd * 1e3, color='#2f855a', lw=1.0, label='有 TMD')
        ax.set_xlabel('时间 / s')
        ax.set_ylabel('顶层相对位移 / mm')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        ax.set_title(f'共振点 f1={f1:.3f} Hz：TMD 把顶层振幅压下去')
        fig.tight_layout()

    def on_sweep_figure(fig):
        """频响：顶层稳态半幅值 vs 频率比."""
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.plot(ratios, amps_bare * 1e3, 'o-', ms=3, lw=1.1,
                color='#c0392b', label='无 TMD')
        if amps_tmd is not None:
            ax.plot(ratios, amps_tmd * 1e3, 's-', ms=3, lw=1.1,
                    color='#2f855a', label='有 TMD')
            ax.annotate(f'峰值 {amps_tmd.max() * 1e3:.2f} mm',
                        xy=(ratios[int(np.argmax(amps_tmd))],
                            amps_tmd.max() * 1e3),
                        xytext=(0.05, 0.9), textcoords='axes fraction',
                        fontsize=8, color='#2f855a',
                        arrowprops={'arrowstyle': '->', 'color': '#2f855a'})
        ax.annotate(f'峰值 {amps_bare.max() * 1e3:.2f} mm',
                    xy=(ratios[int(np.argmax(amps_bare))],
                        amps_bare.max() * 1e3),
                    xytext=(0.55, 0.9), textcoords='axes fraction',
                    fontsize=8, color='#c0392b',
                    arrowprops={'arrowstyle': '->', 'color': '#c0392b'})
        ax.set_xlabel('激励频率 / f1')
        ax.set_ylabel('顶层稳态半幅值 / mm')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        ax.set_title(f'扫频对比：TMD 把单峰劈成两个矮峰（f1={f1:.3f} Hz）')
        fig.tight_layout()

    plot(on_time_figure, caption='TMD：共振点时程')
    plot(on_sweep_figure, caption='TMD：扫频响应')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
