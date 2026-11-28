# ** desc = '时间反转镜：二维膜上放一个脉冲，跑到 T 时记录全场并把速度反号，波沿原路倒放、重新聚焦到源点'
# ** highlight = '#8e44ad'
#
# 【详细说明】
# 时间反转（time reversal）利用线性波方程的时间可逆性：如果 u(x,t) 是解，那么
# u(x, T-t) 也是解。于是：
#
#   1. t=0 在中心放一个高斯脉冲，向前积分到 t=T，记录全场 (u, ∂u/∂t)；
#   2. 以 u(T) 为初位移、-**∂u/∂t(T)** 为初速度，重新积分 T 时间；
#   3. 波沿原路径“倒放”，在 t=2T 重新聚焦回源点。
#
# 在 DynSys 里就是同一个二维膜模型（五点差分）：
#   每步 u_ij'' = c²/h² (u_{i-1,j}+u_{i+1,j}+u_{i,j-1}+u_{i,j+1}-4u_ij)，
#   mass=1、p2f 系数 = c²/h²（自身 -4、四邻 +1），四边固定。
# 反转只需要把记录到的速度取负、位置不变，再跑同样的步数。
#
# ⚠️ 数值说明：DynSys 的积分格式是一阶、带数值阻尼的，所以反转后聚焦的幅值
# 达不到 100%（本案例约 80%），焦斑也会略微变宽。这是格式的性质，不是 bug；
# 想更接近理想反转就减小 dt（步数相应增加）。案例会打印聚焦幅值比。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def build_membrane(nx, ny, length, wave_speed):
    """组装方形膜（四边固定）.

    Args:
        nx: x 方向节点数（含固定边，>= 5）。
        ny: y 方向节点数（含固定边，>= 5）。
        length: 边长，m。
        wave_speed: 波速，m/s。

    Returns:
        tuple: ``(model, h, n_inner_x, n_inner_y)``。

    Created by DeepSeek, 2026-11-26.
    """
    n_inner_x, n_inner_y = nx - 2, ny - 2
    h = length / (nx - 1)
    stiffness = wave_speed ** 2 / h ** 2

    model = DynSys()
    model.size = n_inner_x * n_inner_y
    for idx in range(model.size):
        model.set_mass(idx, 1.0)
        model.set_pos(idx, 0.0)
        model.set_vel(idx, 0.0)
    for i in range(n_inner_x):
        for j in range(n_inner_y):
            idx = i * n_inner_y + j
            p2f = model.get_p2f(idx)
            p2f.add(idx, -4.0 * stiffness)
            if i > 0:
                p2f.add((i - 1) * n_inner_y + j, stiffness)
            if i + 1 < n_inner_x:
                p2f.add((i + 1) * n_inner_y + j, stiffness)
            if j > 0:
                p2f.add(idx - 1, stiffness)
            if j + 1 < n_inner_y:
                p2f.add(idx + 1, stiffness)
    return model, h, n_inner_x, n_inner_y


def gaussian(n_inner_x, n_inner_y, h, center, sigma, amplitude):
    """中心高斯脉冲的初始位移.

    Args:
        n_inner_x: 内部 x 节点数。
        n_inner_y: 内部 y 节点数。
        h: 网格间距，m。
        center: ``(x, y)``，m。
        sigma: 高斯宽度，m。
        amplitude: 幅值。

    Returns:
        numpy.ndarray: 初始位移（长度 = 内部节点数）。

    Created by DeepSeek, 2026-11-26.
    """
    xc, yc = center
    field = np.zeros(n_inner_x * n_inner_y)
    for i in range(n_inner_x):
        x = (i + 1) * h
        for j in range(n_inner_y):
            y = (j + 1) * h
            r2 = (x - xc) ** 2 + (y - yc) ** 2
            field[i * n_inner_y + j] = amplitude * np.exp(
                -r2 / (2.0 * sigma ** 2))
    return field


def advance(model, n_inner_x, n_inner_y, dt, n_step, snap_steps):
    """推进模型并保存若干时刻的位移场.

    Args:
        model: 膜模型。
        n_inner_x: 内部 x 节点数。
        n_inner_y: 内部 y 节点数。
        dt: 时间步长，s。
        n_step: 步数。
        snap_steps: 要保存的步号集合。

    Returns:
        tuple: ``(snapshots, pos, vel)``；最后时刻的位移与速度也会返回。

    Created by DeepSeek, 2026-11-26.
    """
    solver = ConjugateGradientSolver(tolerance=1.0e-13)
    keep = set(int(s) for s in snap_steps)
    snaps = {}
    pos = np.zeros(model.size)
    vel = np.zeros(model.size)
    if 0 in keep:
        model.write_pos(pos)
        snaps[0] = pos.reshape(n_inner_x, n_inner_y).copy()
    for step in range(n_step):
        gui.break_point()
        if step % 100 == 0:
            gui.progress(label='时间反转', val_range=[0, n_step], value=step)
        model.iterate(dt=dt, solver=solver)
        if step in keep:
            model.write_pos(pos)
            snaps[step] = pos.reshape(n_inner_x, n_inner_y).copy()
    model.write_pos(pos)
    model.write_vel(vel)
    return snaps, pos, vel


def main(nx=27, ny=27, length=0.5, wave_speed=1.0, sigma=0.05,
         amplitude=1.0, dt=2.0e-4, t_focus=0.10, logger=print):
    """主函数：正向扩散 + 时间反转聚焦.

    Args:
        nx: x 方向节点数（>= 10）。
        ny: y 方向节点数（>= 10）。
        length: 方形膜边长，m。
        wave_speed: 波速，m/s。
        sigma: 高斯脉冲宽度，m。
        amplitude: 初始幅值。
        dt: 时间步长，s。
        t_focus: 正向积分时间 T，s。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    if nx < 10 or ny < 10:
        raise ValueError(f'节点数必须 >= 10，实际 {nx}, {ny}')
    if length <= 0 or wave_speed <= 0 or sigma <= 0 or amplitude <= 0:
        raise ValueError('length/wave_speed/sigma/amplitude 必须为正')
    if dt <= 0 or t_focus <= 0:
        raise ValueError(f'dt/t_focus 必须为正，实际 {dt}, {t_focus}')
    if wave_speed * dt / (length / (nx - 1)) > 0.5:
        raise ValueError('CFL 过大：请减小 dt')

    nx, ny = int(nx), int(ny)
    n_step = max(10, int(round(t_focus / dt)))

    # ── 1. 正向：中心脉冲扩散到 T ──
    fwd, h, n_inner_x, n_inner_y = build_membrane(nx, ny, length, wave_speed)
    center = (length / 2.0, length / 2.0)
    initial = gaussian(n_inner_x, n_inner_y, h, center, sigma, amplitude)
    for idx in range(fwd.size):
        fwd.set_pos(idx, float(initial[idx]))
    phase1, pos_t, vel_t = advance(fwd, n_inner_x, n_inner_y, dt, n_step,
                                   {0, n_step - 1})
    field0 = phase1[0]
    field_t = phase1[n_step - 1]

    # ── 2. 时间反转：位置不变、速度反号，再跑 T ──
    bwd, _, _, _ = build_membrane(nx, ny, length, wave_speed)
    for idx in range(bwd.size):
        bwd.set_pos(idx, float(pos_t[idx]))
        bwd.set_vel(idx, -float(vel_t[idx]))
    phase2, pos_end, _ = advance(bwd, n_inner_x, n_inner_y, dt, n_step,
                                 {n_step // 2, n_step - 1})
    field_mid = phase2[n_step // 2]
    field_end = phase2[n_step - 1]

    focus_ratio = float(np.abs(field_end).max()) / max(amplitude, 1e-30)

    if logger is not None:
        logger(f'膜 {length:g}×{length:g} m，网格 {nx}×{ny}（内部 '
               f'{n_inner_x}×{n_inner_y}），c={wave_speed:g} m/s，'
               f'dt={dt:g} s，T={t_focus:g} s（{n_step} 步/段）')
        logger(f'聚焦幅值比 = {focus_ratio * 100:.1f}%'
               f'（一阶格式的数值阻尼；越小 dt 越接近 100%）')

    def on_figure(fig):
        fig.clear()
        panels = ((field0, 't = 0（源脉冲）'),
                  (field_t, f't = T = {t_focus:g} s（扩散）'),
                  (field_mid, f't = 1.5T（反向，汇聚中）'),
                  (field_end, f't = 2T（重新聚焦）'))
        gs = fig.add_gridspec(2, 2, left=0.05, right=0.88, top=0.90,
                              bottom=0.06, hspace=0.35, wspace=0.15)
        axes = []
        im = None
        for k, (field, title) in enumerate(panels):
            ax = fig.add_subplot(gs[k // 2, k % 2])
            axes.append(ax)
            im = ax.imshow(field.T, origin='lower', cmap='RdBu_r',
                           extent=[0, length, 0, length],
                           vmin=-amplitude, vmax=amplitude)
            ax.set_title(title, fontsize=8)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_aspect('equal')
        cb = fig.colorbar(im, ax=axes, fraction=0.025, pad=0.01)
        cb.set_label('位移 u', fontsize=8)
        cb.ax.tick_params(labelsize=7)
        fig.suptitle(f'时间反转镜：记录 t=T 的全场，速度反号再跑 T '
                     f'（聚焦 {focus_ratio * 100:.0f}%）')

    plot(on_figure, caption='时间反转：聚焦')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
