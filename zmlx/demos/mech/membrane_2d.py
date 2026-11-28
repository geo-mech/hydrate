# ** desc = '二维鼓面与双源干涉：方形膜（四边固定）上的波传播；中心一次敲击看圆波与边界反射，两个同频点源看干涉条纹'
# ** highlight = '#4575b4'
#
# 【详细说明】
# 二维膜（鼓面）的波方程：u_tt = c²·∇²u。在 (nx × ny) 的规则网格上用五点差分：
#
#     u_ij'' = c²/h² · (u_{i-1,j} + u_{i+1,j} + u_{i,j-1} + u_{i,j+1} - 4u_ij)
#
# 对应 DynSys：每个内部节点 1 个自由度，mass = 1，p2f 系数 = c²/h²
# （自身 -4、四个邻居各 +1）。四边固定 u=0：边界节点不建自由度，邻居项自动
# 少一个，等价于把边界值当 0。
#
# 案例分两部分：
#   1. 鼓面：中心放一个高斯鼓包（零初速度），看圆波向外扩散、在四边反射、
#      形成驻波图案；
#   2. 双源干涉：两个相距 d 的点源以同一频率 f 驱动，两组圆波叠加，出现
#      加强/相消的干涉条纹（振幅包络里能看到暗纹）。四周加一圈“吸收层”
#      （sponge），把到达边界的波吸收掉，避免反射把干涉图样搅乱。
#
# 数值说明：DynSys 的格式是一阶、带很小数值阻尼的；dt=0.002 s、h=0.01 m 时
# 每跨一个网格约 5 步，色散误差可见但图案仍然清楚。图里用对称色标（红正蓝负）。
#
# 绘图走 zmlx.plot：GUI 下是标签页，--no-gui 时存成图片文件。

# Created by DeepSeek, 2026-11-26.

from zmlx import ConjugateGradientSolver, DynSys, gui, np, plot


def build_membrane(nx, ny, length, wave_speed):
    """组装方形膜（四边固定）.

    Args:
        nx: x 方向节点数（含两条固定边，>= 5）。
        ny: y 方向节点数（含两条固定边，>= 5）。
        length: 边长，m。
        wave_speed: 波速 c，m/s。

    Returns:
        tuple: ``(model, h, n_inner_x, n_inner_y)``。内部节点按
        ``idx = i * n_inner_y + j`` 编号（i、j 从 0 开始，对应网格 1..nx-2）。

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


def gaussian_field(n_inner_x, n_inner_y, h, centers, sigma, amplitude):
    """构造若干高斯鼓包叠加的初始位移.

    Args:
        n_inner_x: 内部 x 节点数。
        n_inner_y: 内部 y 节点数。
        h: 网格间距，m。
        centers: ``[(x, y), ...]`` 鼓包中心，m。
        sigma: 高斯宽度，m。
        amplitude: 幅值。

    Returns:
        numpy.ndarray: 长度 ``n_inner_x * n_inner_y`` 的初始位移。

    Created by DeepSeek, 2026-11-26.
    """
    field = np.zeros(n_inner_x * n_inner_y)
    for i in range(n_inner_x):
        x = (i + 1) * h
        for j in range(n_inner_y):
            y = (j + 1) * h
            value = 0.0
            for (xc, yc) in centers:
                r2 = (x - xc) ** 2 + (y - yc) ** 2
                value += amplitude * np.exp(-r2 / (2.0 * sigma ** 2))
            field[i * n_inner_y + j] = value
    return field


def build_sponge(n_inner_x, n_inner_y, width, strength):
    """构造边缘吸收层（sponge）的速度衰减因子.

    Args:
        n_inner_x: 内部 x 节点数。
        n_inner_y: 内部 y 节点数。
        width: 吸收层宽度（节点数）。
        strength: 每步最大衰减比例（0~1）。

    Returns:
        numpy.ndarray: 每个节点的乘性因子（1 表示不衰减）。

    Created by DeepSeek, 2026-11-26.
    """
    damp = np.ones(n_inner_x * n_inner_y)
    if width <= 0 or strength <= 0:
        return damp
    for i in range(n_inner_x):
        for j in range(n_inner_y):
            dist = min(i, j, n_inner_x - 1 - i, n_inner_y - 1 - j)
            if dist < width:
                w = 1.0 - dist / float(width)
                damp[i * n_inner_y + j] = 1.0 - strength * w * w
    return damp


def run_membrane(model, n_inner_x, n_inner_y, dt, n_step, snap_steps,
                 sponge=None):
    """推进膜，返回若干时刻的场.

    Args:
        model: :func:`build_membrane` 的模型。
        n_inner_x: 内部 x 节点数。
        n_inner_y: 内部 y 节点数。
        dt: 时间步长，s。
        n_step: 步数。
        snap_steps: 要保存的时刻（步号）列表。
        sponge: 可选的吸收层因子（长度 = 自由度数）。

    Returns:
        tuple: ``(snapshots, times)``；``snapshots`` 是 2D 数组列表。

    Created by DeepSeek, 2026-11-26.
    """
    solver = ConjugateGradientSolver(tolerance=1.0e-13)
    keep = set(int(s) for s in snap_steps)
    snapshots, times = [], []
    pos = np.zeros(model.size)
    vel_buf = np.zeros(model.size) if sponge is not None else None
    for step in range(n_step):
        gui.break_point()
        if step % 100 == 0:
            gui.progress(label='二维膜', val_range=[0, n_step], value=step)
        model.iterate(dt=dt, solver=solver)
        if sponge is not None:
            model.write_vel(vel_buf)
            vel_buf *= sponge
            model.read_vel(vel_buf)
        if step in keep:
            model.write_pos(pos)
            snapshots.append(pos.reshape(n_inner_x, n_inner_y).copy())
            times.append(step * dt)
    return snapshots, times


def main(nx=42, ny=42, length=0.4, wave_speed=1.0, sigma=0.025,
         source_sep=0.14, amplitude=1.0, drive_freq=15.0,
         sponge_width=6, sponge_strength=0.08, dt=0.002, n_step=220,
         n_snap=4, logger=print):
    """主函数：鼓面波传播 + 双源干涉.

    Args:
        nx: x 方向节点数（>= 10）。
        ny: y 方向节点数（>= 10）。
        length: 方形膜边长，m。
        wave_speed: 波速，m/s。
        sigma: 高斯源宽度，m。
        source_sep: 双源间距，m。
        amplitude: 驱动幅值（同时是鼓面的初始幅值）。
        drive_freq: 双源驱动频率，Hz。
        sponge_width: 边缘吸收层宽度（节点数）。
        sponge_strength: 吸收层每步最大衰减比例。
        dt: 时间步长，s。
        n_step: 鼓面推进步数。
        n_snap: 鼓面快照数（2~6）。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26.
    """
    if nx < 10 or ny < 10:
        raise ValueError(f'节点数必须 >= 10，实际 {nx}, {ny}')
    if length <= 0 or wave_speed <= 0 or sigma <= 0 or amplitude <= 0:
        raise ValueError('length/wave_speed/sigma/amplitude 必须为正')
    if not 0 < source_sep < length:
        raise ValueError(f'双源间距必须在 (0, length)，实际 {source_sep}')
    if drive_freq <= 0 or sponge_width < 0 or not 0 <= sponge_strength < 1:
        raise ValueError(f'drive_freq/sponge 参数不合法：{drive_freq}, '
                         f'{sponge_width}, {sponge_strength}')
    if dt <= 0 or n_step < 10:
        raise ValueError(f'dt/步数不合法：{dt}, {n_step}')
    if not 2 <= n_snap <= 6:
        raise ValueError(f'快照数必须在 [2, 6]，实际 {n_snap}')

    nx, ny, n_snap = int(nx), int(ny), int(n_snap)
    fractions = np.linspace(0.05, 0.95, n_snap)
    snap_steps = sorted({max(1, int(frac * n_step)) - 1 for frac in fractions})

    # ── 1. 鼓面：中心一次鼓包 ──
    drum, h, n_inner_x, n_inner_y = build_membrane(nx, ny, length, wave_speed)
    center = (length / 2.0, length / 2.0)
    drum_initial = gaussian_field(n_inner_x, n_inner_y, h, [center], sigma,
                                  amplitude)
    for idx in range(drum.size):
        drum.set_pos(idx, float(drum_initial[idx]))
    drum_snaps, drum_times = run_membrane(drum, n_inner_x, n_inner_y, dt,
                                          n_step, snap_steps)

    # ── 2. 双源干涉：两个同频驱动点 + 边缘吸收层 ──
    two, _, _, _ = build_membrane(nx, ny, length, wave_speed)
    sponge = build_sponge(n_inner_x, n_inner_y, sponge_width, sponge_strength)
    vel_buf = np.zeros(two.size)
    cy = length / 2.0
    centers = [(length / 2.0 - source_sep / 2.0, cy),
               (length / 2.0 + source_sep / 2.0, cy)]
    src = []
    for (xc, yc) in centers:
        i = min(max(int(round(xc / h)) - 1, 0), n_inner_x - 1)
        j = min(max(int(round(yc / h)) - 1, 0), n_inner_y - 1)
        src.append(i * n_inner_y + j)

    omega_d = 2.0 * np.pi * drive_freq
    n_step_two = max(100, int(12.0 / drive_freq / dt))
    track_from = int(0.6 * n_step_two)
    amp_min = np.full(two.size, np.inf)
    amp_max = np.full(two.size, -np.inf)
    pos = np.zeros(two.size)
    solver = ConjugateGradientSolver(tolerance=1.0e-13)
    for step in range(n_step_two):
        gui.break_point()
        if step % 100 == 0:
            gui.progress(label='双源干涉', val_range=[0, n_step_two], value=step)
        drive = amplitude * np.sin(omega_d * step * dt)
        two.get_p2f(src[0]).c = drive
        two.get_p2f(src[1]).c = drive
        two.iterate(dt=dt, solver=solver)
        two.write_vel(vel_buf)
        vel_buf *= sponge
        two.read_vel(vel_buf)
        if step >= track_from:
            two.write_pos(pos)
            np.maximum(amp_max, pos, out=amp_max)
            np.minimum(amp_min, pos, out=amp_min)
    two.write_pos(pos)
    snap_end = pos.reshape(n_inner_x, n_inner_y).copy()
    amp_field = (0.5 * (amp_max - amp_min)).reshape(n_inner_x, n_inner_y)

    if logger is not None:
        logger(f'膜 {length:g}×{length:g} m，网格 {nx}×{ny}（内部 '
               f'{n_inner_x}×{n_inner_y}），c={wave_speed:g} m/s，'
               f'dt={dt:g} s（CFL={wave_speed * dt / h:.2f}）')
        logger(f'鼓面：中心高斯 σ={sigma:g} m；推进 {n_step * dt:g} s')
        logger(f'双源：f={drive_freq:g} Hz（λ={wave_speed / drive_freq:.3f} m），'
               f'间距 {source_sep:g} m；驱动 {n_step_two * dt:g} s；'
               f'吸收层 {sponge_width} 节点')

    def make_drum_figure(snapshots, times):
        def on_figure(fig):
            fig.clear()
            n = len(snapshots)
            ncols = 2
            nrows = (n + 1) // 2
            gs = fig.add_gridspec(nrows, ncols, left=0.05, right=0.88,
                                  top=0.90, bottom=0.06, hspace=0.35,
                                  wspace=0.15)
            axes = []
            vmax = max(float(np.abs(s).max()) for s in snapshots) or 1.0
            im = None
            for k, (snap, t) in enumerate(zip(snapshots, times)):
                ax = fig.add_subplot(gs[k // ncols, k % ncols])
                axes.append(ax)
                im = ax.imshow(snap.T, origin='lower', cmap='RdBu_r',
                               extent=[0, length, 0, length],
                               vmin=-vmax, vmax=vmax)
                ax.set_title(f't = {t:.3f} s', fontsize=8)
                ax.set_xticks([])
                ax.set_yticks([])
                ax.set_aspect('equal')
            cb = fig.colorbar(im, ax=axes, fraction=0.025, pad=0.01)
            cb.set_label('位移 u', fontsize=8)
            cb.ax.tick_params(labelsize=7)
            fig.suptitle('鼓面：中心敲击，圆波扩散与四边反射')
        return on_figure

    def on_interference_figure(fig):
        fig.clear()
        gs = fig.add_gridspec(1, 2, left=0.05, right=0.90, top=0.88,
                              bottom=0.08, wspace=0.15)
        ax1 = fig.add_subplot(gs[0, 0])
        vmax = max(float(np.abs(snap_end).max()), 1.0e-30)
        im1 = ax1.imshow((snap_end / vmax).T, origin='lower', cmap='RdBu_r',
                         extent=[0, length, 0, length], vmin=-1, vmax=1)
        ax1.set_title(f'归一化瞬时位移 t = {n_step_two * dt:.2f} s', fontsize=8)
        ax1.set_xticks([])
        ax1.set_yticks([])
        ax1.set_aspect('equal')

        ax2 = fig.add_subplot(gs[0, 1])
        amax = max(float(amp_field.max()), 1.0e-30)
        im2 = ax2.imshow((amp_field / amax).T, origin='lower', cmap='magma',
                         extent=[0, length, 0, length], vmin=0, vmax=1)
        ax2.set_title('归一化振幅包络（后 40% 时段）', fontsize=8)
        ax2.set_xticks([])
        ax2.set_yticks([])
        ax2.set_aspect('equal')
        for ax, im, label in ((ax1, im1, '归一化位移'),
                              (ax2, im2, '归一化振幅')):
            cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
            cb.ax.set_title(label, fontsize=7)
            cb.ax.tick_params(labelsize=7)
        fig.suptitle(f'双源干涉：间距 {source_sep:g} m（约 '
                     f'{source_sep * drive_freq / wave_speed:.1f}λ），'
                     f'f={drive_freq:g} Hz')

    plot(make_drum_figure(drum_snaps, drum_times), caption='鼓面：波传播')
    plot(on_interference_figure, caption='双源干涉')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
