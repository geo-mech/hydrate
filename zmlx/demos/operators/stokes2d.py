# ** desc = '二维顶盖驱动方腔：按两相体积分数更新黏度，用 Stokes 面流量输运两相流体'
"""变黏度两相流的显式耦合。运行 python -m zmlx.demos.operators.stokes2d --no-gui。

封闭方腔顶壁向右运动，带动一团高黏度流体。每一步按当前体积分数计算
μ = (1-S)μ₀ + Sμ₁，解稳态 Stokes 方程，再按 Face 总流量输运两相。
两相共用速度，无重力、毛管力、界面重构或物理扩散，输运存在数值弥散。
默认参数下以低黏相计算的 Reynolds 数为 0.02。

Created by Codex, 2026-12-25
"""

import numpy as np

from zmlx import Seepage, gui, tfc
from zmlx.operators.stokes2d import Stokes2DOperator
from zmlx.ui import plot


def create_cavity(n, length, depth, mu0, mu1):
    """初始化两相方腔。单元流体体积等于几何体积，顶壁附近放置高黏相。

    Created by Codex, 2026-12-25
    """
    model = Seepage()
    h = length / n
    volume = h * h * depth
    # 共同速度假设。令 kr_i / μ_i = S_i / max(μ)，使分流比例等于体积分数。
    for fid, mu in enumerate((mu0, mu1)):
        model.set_kr(fid, [0., 1.], [0., mu / max(mu0, mu1)])
    for j in range(n):
        for i in range(n):
            x, y = (i + 0.5) / n, (j + 0.5) / n
            cell = model.add_cell()
            cell.pos = (x * length, y * length, 0)
            cell.set_pore(p=1e5, v=volume, dp=1e6, dv=volume * 1e-3)
            cell.fluid_number = 2
            r = np.hypot(x - 0.30, y - 0.73)
            s = 0.5 - 0.49 * np.tanh((r - 0.15) * n)
            for fluid, mu, fraction in zip(cell.fluids, (mu0, mu1), (1 - s, s)):
                fluid.den, fluid.vis = 1000., mu
                fluid.mass = fraction * volume * fluid.den
            # cond 仅为两相分流提供相同的比例因子，总流量由 Stokes 方程给出。
            k = j * n + i
            if i:
                model.add_face(k - 1, k).cond = 1.
            if j:
                model.add_face(k - n, k).cond = 1.
    return model


def simulate(*, n, steps, length, depth, mu0, mu1, speed, courant):
    """逐步更新黏度和流量，返回初始、中间、末态快照与守恒误差。

    Created by Codex, 2026-12-25
    """
    if not isinstance(n, int) or not isinstance(steps, int) or n < 2 or steps < 2 or not 0 < courant <= 0.5:
        raise ValueError('n 和 steps 至少为 2，courant 应在 (0, 0.5] 之间')
    params = np.array([length, depth, mu0, mu1, speed])
    if not np.isfinite(params).all() or np.any(params <= 0):
        raise ValueError('几何尺寸、黏度和顶盖速度须为有限正数')
    model = create_cavity(n, length, depth, mu0, mu1)
    op = Stokes2DOperator(model, depth=depth)
    rate = model.reg_face_key('rate')
    phases = [tfc.as_numpy(model).fluids(fid) for fid in (0, 1)]
    initial = np.array([f.mass.sum() for f in phases])
    volume = op.dx * op.dy * depth
    snapshots = []
    time = 0.
    errors = dict(mass=0., volume=0., divergence=0., cfl=0., dv=0.)
    for step in range(steps + 1):
        gui.break_point()
        v0, v1 = (f.vol for f in phases)
        saturation = v1 / (v0 + v1)
        viscosity = (1 - saturation) * mu0 + saturation * mu1
        field = op(viscosity, lid_velocity=speed)
        div = np.diff(field.u, axis=1) / op.dx + np.diff(field.v, axis=0) / op.dy
        masses = np.array([f.mass.sum() for f in phases])
        errors['mass'] = max(errors['mass'], np.max(abs(masses / initial - 1)))
        errors['volume'] = max(errors['volume'], np.max(abs((v0 + v1) / volume - 1)))
        errors['divergence'] = max(errors['divergence'], np.max(abs(div)))
        if step in (0, steps // 2, steps):
            snapshots.append((time, saturation[op.cell_ids], viscosity[op.cell_ids], field))
        if step == steps:
            break
        # 限制每个单元所有出口的总流出量，避免仅检查单个 Face 的 CFL。
        outflow = (np.maximum(field.u[:, 1:], 0) + np.maximum(-field.u[:, :-1], 0)) / op.dx
        outflow += (np.maximum(field.v[1:], 0) + np.maximum(-field.v[:-1], 0)) / op.dy
        dt = courant / outflow.max()
        report = model.transport(dt=dt, q=field.q, fa_q=rate)
        time += report['dt']
        errors['cfl'] = max(errors['cfl'], report['cfl'])
        errors['dv'] = max(errors['dv'], report['max_dv_error'])
    return snapshots, errors


def draw(figure, snapshots, length):
    """同一色标对比各时刻的高黏相体积分数、流线和水平速度剖面。

    Created by Codex, 2026-12-25
    """
    if not gui.exists():
        figure.set_size_inches(11, 5.6)
    grid = figure.add_gridspec(2, 3, height_ratios=(2.6, 1), hspace=0.38,
                               left=0.075, right=0.93, bottom=0.11, top=0.90)
    profile = figure.add_subplot(grid[1, :])
    colors = ['#17687a', '#ad6419', '#8f345c']
    for k, (time, s, _, field) in enumerate(snapshots):
        ax = figure.add_subplot(grid[0, k])
        u = (field.u[:, 1:] + field.u[:, :-1]) / 2
        v = (field.v[1:] + field.v[:-1]) / 2
        size = length * 1000
        xy = (np.arange(len(s)) + 0.5) * size / len(s)
        image = ax.imshow(s, origin='lower', extent=(0, size, 0, size),
                          cmap='magma', vmin=0, vmax=1)
        ax.streamplot(xy, xy, u, v, color='#f0f8ff', density=0.66,
                      linewidth=0.65, arrowsize=0.65)
        ax.set_title(f't = {time:.2f} s', color=colors[k], fontweight='bold')
        ax.set_xlabel('x (mm)')
        if k == 0:
            ax.set_ylabel('y (mm)')
        row = int(0.75 * len(s))
        profile.plot(xy, 1e3 * u[row], color=colors[k], label=f'{time:.2f} s')
    bar = figure.colorbar(image, cax=figure.add_axes([0.945, 0.43, 0.012, 0.45]))
    bar.set_label('Phase 1 volume fraction')
    profile.set(xlabel='x (mm)', ylabel='u (mm/s)', xlim=(0, size),
                title=f'Horizontal velocity at y = {xy[row]:.2f} mm')
    profile.grid(alpha=0.2)
    profile.legend(ncol=3, frameon=False, fontsize=8)


def main(n=32, steps=96, length=0.02, depth=0.005, mu0=1., mu1=8.,
         speed=0.001, courant=0.35, fname=None):
    """长度、厚度用 m，黏度用 Pa·s，顶盖速度用 m/s。fname 可指定输出图片。

    Created by Codex, 2026-12-25
    """
    snapshots, errors = simulate(n=n, steps=steps, length=length, depth=depth,
                                mu0=mu0, mu1=mu1, speed=speed, courant=courant)
    for time, _, mu, field in snapshots:
        print(f't = {time:.4f} s, μ = {mu.min():.3f}..{mu.max():.3f} Pa·s, '
              f'max|q| = {np.max(abs(field.q)):.5e} m³/s')
    q0, q1 = (snapshots[i][-1].q for i in (0, -1))
    print(f'流场相对变化 = {np.linalg.norm(q1 - q0) / np.linalg.norm(q0):.3%}')
    print('全程最大误差及 CFL', {k: float(v) for k, v in errors.items()})
    if errors['mass'] > 1e-10 or errors['volume'] > 1e-7:
        raise RuntimeError('两相质量或单元总体积守恒检查失败')
    if errors['divergence'] > 1e-9 * speed * n / length:
        raise RuntimeError('流场未通过不可压缩性检查')
    plot(draw, snapshots, length, caption='Stokes 两相流', fname=fname, dpi=160)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
