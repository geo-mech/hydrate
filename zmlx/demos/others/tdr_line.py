# ** desc = 'TDR（时域反射）：LC 传输线中间放一个阻抗不连续，用源端回波时间反推故障位置；并对比开路/短路/匹配终端'
# ** highlight = '#c0392b'
#
# 【详细说明】
# TDR（Time-Domain Reflectometry，时域反射）是电缆/传输线故障定位的经典方法：
# 从一端打一个窄脉冲，波沿线路传播，遇到**阻抗不连续**就产生反射；测出回波相对
# 入射脉冲的延迟 Δt，就能定位：
#
#     Δt = 2·d / v        →        d = v·Δt / 2
#
# 这里用 LC 梯形网络（离散传输线）来实现，自由度取节点电压 V_k：
#
#     C_k·V_k'' = (V_{k-1} - 2·V_k + V_{k+1}) / L
#
# 即 mass = C_k、p2f 系数 = -2/L（自身）/+1/L（邻居）。每节延迟 τ = √(LC)，
# 特征阻抗 Z0 = √(L/C)。把某个节点的电容改成 4C，该处阻抗变成 Z0/2，反射系数
#
#     Γ = (Z2 - Z1) / (Z2 + Z1) = (0.5 - 1) / (0.5 + 1) = -1/3
#
# 即**反相、约 1/3 幅值**的回波；而末端开路 Γ=+1（同相全反射）、短路 Γ=-1
# （反相全反射）、匹配 R=Z0 时 Γ=0（没有回波）。
#
# 案例分两部分：
#   1. 故障定位：中间节点电容 4C，末端开路；画“空间-时间”电压图和源端电压
#      波形，标出故障回波与末端回波，并用回波时间反推故障位置；
#   2. 终端对比：同一根线，分别用开路 / 短路 / 匹配电阻收尾，比较源端波形
#      （匹配时回波消失）。
#
# 说明：源端用一个**零均值的短正弦脉冲**（加在节点 0 的 p2f 常数项上）激励，
# 避免给整条线充上直流。定位时先跑一条**匹配终端**的参考线，把源端波形相减，
# 剩下的就是回波 —— 这也是实际 TDR 里常用的“参考波形扣除”。因为节点 0 本身
# 是开路端，脉冲会先被源端反射一次，但不影响回波时差。单位取 SI（H、F、V、s）。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

# Created by DeepSeek, 2026-11-26.

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def build_line(n_node, inductance, capacitance, fault_node=None,
               fault_ratio=4.0, termination='open'):
    """组装一条 LC 梯形线（可选：一个电容突变 + 终端类型）.

    Args:
        n_node: 节点数。
        inductance: 每节电感，H。
        capacitance: 正常节点的对地电容，F。
        fault_node: 电容突变的节点编号；None 表示没有故障。
        fault_ratio: 故障节点电容 = ``fault_ratio * capacitance``。
        termination: ``'open'`` / ``'short'`` / ``'matched'``。

    Returns:
        tuple: ``(model, c_list)``。``c_list`` 是每个节点的电容。

    Created by DeepSeek, 2026-11-26.
    """
    c_list = [capacitance] * n_node
    if fault_node is not None:
        c_list[fault_node] = capacitance * fault_ratio

    model = DynSys()
    model.size = n_node
    for k in range(n_node):
        model.set_mass(k, c_list[k])       # 质量 ↔ 节点电容 C_k
        model.set_pos(k, 0.0)              # 位置 ↔ 节点电压 V_k
        model.set_vel(k, 0.0)              # 速度 ↔ dV_k/dt

    # C_k·V_k'' = (V_{k-1} - 2·V_k + V_{k+1}) / L
    for k in range(n_node):
        degree = (1 if k > 0 else 0) + (1 if k + 1 < n_node else 0)
        p2f = model.get_p2f(k)
        p2f.add(k, -degree / inductance)
        if k > 0:
            p2f.add(k - 1, 1.0 / inductance)
        if k + 1 < n_node:
            p2f.add(k + 1, 1.0 / inductance)

    if termination == 'short':
        # 末端短路：V_last = 0。只留单位对角项，并去掉倒数第二个节点对它的耦合。
        last = n_node - 1
        p2f = model.get_p2f(last)
        p2f.clear()
        p2f.add(last, -1.0)
        prev = model.get_p2f(last - 1)
        prev.clear()
        prev.add(last - 1, -2.0 / inductance)
        if last - 2 >= 0:
            prev.add(last - 2, 1.0 / inductance)
    return model, c_list


def run_line(model, c_list, inductance, source_voltage, pulse_time, dt,
             n_step, termination='open', record_all=False):
    """推进一条线，返回源端电压（以及可选的全体节点电压）.

    Args:
        model: :func:`build_line` 的模型。
        c_list: 节点电容表。
        inductance: 每节电感，H（也用于源项与匹配终端）。
        source_voltage: 源脉冲幅值（加在节点 0 的 p2f 常数项上）。
        pulse_time: 脉冲持续时间，s。
        dt: 时间步长，s。
        n_step: 步数。
        termination: 终端类型（``matched`` 时对末端做速度衰减）。
        record_all: 是否记录所有节点的电压。

    Returns:
        tuple: ``(t, v0, v_all)``；``v_all`` 在 ``record_all=False`` 时为 None。

    Created by DeepSeek, 2026-11-26.
    """
    n_node = model.size
    tau = np.sqrt(inductance * c_list[-1])
    solver = ConjugateGradientSolver(tolerance=1.0e-14)

    t = np.arange(n_step) * dt
    v0 = np.zeros(n_step)
    v_all = np.zeros((n_step, n_node)) if record_all else None
    pos = np.zeros(n_node)

    for step in range(n_step):
        gui.break_point()
        if step % 200 == 0:
            gui.progress(label='TDR', val_range=[0, n_step], value=step)
        model.get_p2f(0).c = (
            source_voltage * np.sin(2.0 * np.pi * t[step] / pulse_time)
            / inductance if t[step] < pulse_time else 0.0)
        model.iterate(dt=dt, solver=solver)
        if termination == 'matched':
            model.set_vel(n_node - 1,
                          model.get_vel(n_node - 1) * (1.0 - dt / tau))
        model.write_pos(pos)
        v0[step] = pos[0]
        if record_all:
            v_all[step, :] = pos
    return t, v0, v_all


def main(inductance=1.0e-2, capacitance=1.0e-6, n_node=31, fault_node=15,
         fault_ratio=4.0, source_voltage=1.0, pulse_time=2.0e-4,
         dt=2.0e-6, n_step=3500, logger=print):
    """主函数：故障定位 + 三种终端对比.

    Args:
        inductance: 每节电感，H。
        capacitance: 正常节点电容，F。
        n_node: 节点数（>= 8）。
        fault_node: 故障节点编号（0 < fault_node < n_node-1）。
        fault_ratio: 故障节点电容倍数（> 0，1 表示无故障）。
        source_voltage: 源脉冲幅值。
        pulse_time: 脉冲持续时间，s。
        dt: 时间步长，s。
        n_step: 步数。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    if inductance <= 0 or capacitance <= 0:
        raise ValueError(f'L/C 必须为正，实际 {inductance}, {capacitance}')
    if n_node < 8:
        raise ValueError(f'节点数必须 >= 8，实际 {n_node}')
    if not 0 < fault_node < n_node - 1:
        raise ValueError(f'故障节点必须在 (0, n_node-1)，实际 {fault_node}')
    if fault_ratio <= 0:
        raise ValueError(f'电容倍数必须为正，实际 {fault_ratio}')
    if dt <= 0 or pulse_time <= 0 or n_step < 100:
        raise ValueError(f'dt/脉宽/步数不合法：{dt}, {pulse_time}, {n_step}')

    n_node, n_step = int(n_node), int(n_step)

    tau = np.sqrt(inductance * capacitance)      # 每节延迟
    z0 = np.sqrt(inductance / capacitance)       # 特征阻抗
    gamma_fault = ((np.sqrt(1.0 / fault_ratio) - 1.0)
                   / (np.sqrt(1.0 / fault_ratio) + 1.0))

    # ── 1. 故障定位：故障节点 + 末端开路 ──
    model, c_list = build_line(n_node, inductance, capacitance,
                               fault_node=fault_node, fault_ratio=fault_ratio,
                               termination='open')
    t, v0, v_all = run_line(model, c_list, inductance, source_voltage,
                            pulse_time, dt, n_step, record_all=True)
    t_ms = t * 1e3

    # 参考波形：同一根线、匹配终端（没有回波）。故障线与它相减，剩下的就是回波。
    ref_model, ref_c = build_line(n_node, inductance, capacitance,
                                  termination='matched')
    _, v0_ref, _ = run_line(ref_model, ref_c, inductance, source_voltage,
                            pulse_time, dt, n_step, termination='matched')
    echo = v0 - v0_ref

    # 回波定位：脉冲结束后，回波信号第一次超过阈值（峰值的 20%）的到达点
    search0 = int(1.2 * pulse_time / dt)
    search1 = int(0.6 * n_step)
    seg = np.abs(echo[search0:search1])
    thr = 0.2 * float(seg.max()) if seg.size else 0.0
    hits = np.nonzero(seg > thr)[0]
    idx = int(search0 + hits[0]) if hits.size else int(search0 + np.argmax(seg))
    t_echo = t[idx]
    fault_est = t_echo / (2.0 * tau)
    fault_true_time = 2.0 * fault_node * tau

    if logger is not None:
        logger(f'每节延迟 τ={tau * 1e6:.1f} µs，Z0={z0:.1f} Ω；'
               f'{n_node} 节，末端开路')
        logger(f'故障节点 {fault_node}（C×{fault_ratio:g}），'
               f'Γ_fault={gamma_fault:+.3f}；'
               f'理论回波 {fault_true_time * 1e3:.3f} ms')
        logger(f'回波到达 t={t_echo * 1e3:.3f} ms → '
               f'估计故障位置 {fault_est:.2f} 节（真值 {fault_node}）')

    def on_fault_figure(fig):
        """上：空间-时间电压图；下：源端电压波形与回波标记."""
        fig.clear()
        gs = fig.add_gridspec(2, 1, height_ratios=[1.15, 1.0], hspace=0.45,
                              left=0.10, right=0.88, top=0.90, bottom=0.09)
        ax = fig.add_subplot(gs[0])
        vmax = max(1.0e-6, float(np.abs(v_all).max()))
        im = ax.imshow(v_all.T, aspect='auto', origin='lower',
                       extent=[0, t[-1] * 1e3, -0.5, n_node - 0.5],
                       cmap='RdBu_r', vmin=-vmax, vmax=vmax,
                       interpolation='nearest')
        cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01)
        cb.set_label('节点电压 / V', fontsize=8)
        cb.ax.tick_params(labelsize=7)
        ax.axhline(fault_node, color='k', ls='--', lw=0.9)
        ax.text(t[-1] * 1e3 * 0.02, fault_node + 0.6,
                f'故障节点 {fault_node}（C×{fault_ratio:g}）',
                fontsize=7, va='bottom')
        ax.set_xlabel('时间 / ms')
        ax.set_ylabel('节点编号')
        ax.set_title('TDR：空间-时间电压图（入射 → 故障回波 → 末端回波）')

        ax2 = fig.add_subplot(gs[1])
        ax2.plot(t_ms, v0, color='#2b6cb0', lw=1.2, label='故障线（源端电压）')
        ax2.plot(t_ms, echo, color='#c0392b', lw=0.9, ls='--',
                 label='回波 = 故障线 - 匹配参考')
        ax2.axvline(fault_true_time * 1e3, color='#c0392b', ls='--', lw=0.9,
                    label=f'故障回波 {fault_true_time * 1e3:.2f} ms')
        ax2.axvline(2.0 * (n_node - 1) * tau * 1e3, color='#2f855a', ls=':',
                    lw=0.9,
                    label=f'末端回波 {2.0 * (n_node - 1) * tau * 1e3:.2f} ms')
        ax2.set_xlabel('时间 / ms')
        ax2.set_ylabel('源端电压 / V')
        ax2.grid(alpha=0.3)
        ax2.legend(fontsize=8, loc='upper right')
        ax2.set_title(f'源端电压：估计故障位置 {fault_est:.2f} 节'
                      f'（真值 {fault_node}）')

    plot(on_fault_figure, caption='TDR：故障定位')

    # ── 2. 三种终端：开路 / 短路 / 匹配（匹配波形上面已经算过）──
    traces = {'matched': v0_ref}
    for termination in ('open', 'short'):
        model_t, c_t = build_line(n_node, inductance, capacitance,
                                  termination=termination)
        _, v0_t, _ = run_line(model_t, c_t, inductance, source_voltage,
                              pulse_time, dt, n_step,
                              termination=termination)
        traces[termination] = v0_t

    if logger is not None:
        logger('终端对比：开路 Γ=+1、短路 Γ=-1、匹配 Γ=0；'
               '末端回波时刻 '
               f'{2.0 * (n_node - 1) * tau * 1e3:.3f} ms')

    def on_term_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        for termination, color, label in (
                ('open', '#c0392b', '开路（Γ=+1）'),
                ('short', '#2c7fb8', '短路（Γ=-1）'),
                ('matched', '#2f855a', '匹配 R=Z0（Γ=0）')):
            ax.plot(t_ms, traces[termination], color=color, lw=1.1,
                    label=label)
        ax.axvline(2.0 * (n_node - 1) * tau * 1e3, color='0.5', ls=':', lw=0.9)
        ax.set_xlabel('时间 / ms')
        ax.set_ylabel('源端电压 / V')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        ax.set_title('终端对比：只有匹配时末端没有回波')
        fig.tight_layout()

    plot(on_term_figure, caption='TDR：终端匹配')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
