# ** desc = '三维顶盖驱动方腔：用 Mesh3 四面体或六面体求解变黏度 Stokes 流并输运两相'
# ** api = 'raw'
"""三维两相方腔。运行 python -m zmlx.demos.operators.stokes3d --no-gui。

顶壁沿 x 方向移动，其余壁面静止。一团偏心高黏流体随三维回流移动。
两相同密度、共用速度，不考虑重力、表面张力及物理扩散。每步按体积分数
线性混合动力黏度，再用 Stokes 流量做一次显式输运。默认 Reynolds 数 0.02。
图中是分块体积平均后的两个正交切片，箭头为切面内速度，颜色为相 1 体积分数。

Created by Codex, 2026-12-26
"""

import numpy as np

from zmlx import FluDef, Mesh3, Seepage, SeepageMesh, gui, tfc
from zmlx.operators.stokes3d import Stokes3DOperator
from zmlx.ui import plot


def create_cavity(n, length, mu0, mu1, tetra):
    """以 Mesh3 生成渗流拓扑并初始化两相，共用速度使分流比例等于体积分数。

    Created by Codex, 2026-12-26
    """
    generate = Mesh3.create_tetra if tetra else Mesh3.create_cube
    mesh = generate(0., 0., 0., length, length, length, length / n)
    model = Seepage()
    for fid, mu in enumerate((mu0, mu1)):
        model.add_fludef(FluDef(name=f'phase{fid}', den=1000., vis=mu, specific_heat=4200.))
        model.set_kr(fid, [0., 1.], [0., mu / max(mu0, mu1)])
    tfc.add_mesh(model, SeepageMesh.from_mesh3(mesh))
    op = Stokes3DOperator(mesh, model)
    distance = np.linalg.norm(op.cell_centers / length - [0.3, 0.43, 0.73], axis=1)
    saturation = 0.5 - 0.49 * np.tanh((distance - 0.23) * n)
    for cell, vol, s in zip(model.cells, op.volumes, saturation):
        cell.set_pore(p=1.e5, v=vol, dp=1.e6, dv=vol * 1.e-3)
        cell.fluid_number = 2
        for phase, mu, fraction in zip(cell.fluids, (mu0, mu1), (1 - s, s)):
            phase.den, phase.vis = 1000., mu
            phase.mass = vol * fraction * phase.den
    for face in model.faces:
        face.cond = 1.  # 仅供内核按 kr_i / μ_i 分流，总量由 Stokes 解给出。
    problems = tfc.check_seepage(model)
    if problems:
        raise ValueError('\n'.join(problems))
    return model, op


def simulate(*, n, tetra, steps, length, mu0, mu1, speed, courant):
    """按所有出口的合计流量限步，返回几何、三帧状态、全程最大误差。

    Created by Codex, 2026-12-26
    """
    if not isinstance(n, int) or n < 2 or not isinstance(steps, int) or steps < 2:
        raise ValueError('n 和 steps 必须是至少为 2 的整数')
    params = np.array([length, mu0, mu1, speed, courant])
    if not np.isfinite(params).all() or min(params) <= 0 or courant > 0.5:
        raise ValueError('尺寸、黏度、速度和 courant 须为有限正数，courant 不超过 0.5')
    model, op = create_cavity(n, length, mu0, mu1, tetra)
    wall = np.zeros_like(op.boundary_centers)
    wall[op.boundary_normals[:, 2] > 0.999999, 0] = speed
    a, b = np.array([[c.index for c in face.cells] for face in model.faces]).T
    phases = [tfc.as_numpy(model).fluids(fid) for fid in (0, 1)]
    initial = np.array([f.mass.sum() for f in phases])
    snapshots = []
    time = 0.
    errors = dict(mass=0., volume=0., divergence=0., dv=0.)
    for step in range(steps + 1):
        gui.break_point()
        v0, v1 = (f.vol for f in phases)
        s = v1 / (v0 + v1)
        mu = mu0 + (mu1 - mu0) * s
        field = op(mu, wall_velocity=wall)
        masses = np.array([f.mass.sum() for f in phases])
        errors['mass'] = max(errors['mass'], float(max(abs(masses / initial - 1))))
        errors['volume'] = max(errors['volume'], float(max(abs((v0 + v1) / op.volumes - 1))))
        errors['divergence'] = max(errors['divergence'], float(max(abs(field.divergence))))
        if step in (0, steps // 2, steps):
            snapshots.append((time, s, mu, field))
        if step == steps:
            break
        q = field.q
        outflow = np.bincount(a, np.maximum(q, 0.), minlength=len(mu))
        outflow += np.bincount(b, np.maximum(-q, 0.), minlength=len(mu))
        dt = courant / np.max(outflow / op.volumes)
        report = model.transport(dt, q=q)
        time += report['dt']
        errors['dv'] = max(errors['dv'], report['max_dv_error'])
    return op, snapshots, errors


def draw(figure, op, snapshots, n, length):
    """用统一色标和箭头长度对照两个切片上的三帧流场。

    Created by Codex, 2026-12-26
    """
    if not gui.exists():
        figure.set_size_inches(10.5, 6.5)
    axes = figure.subplots(2, 3, sharex=True, sharey=True)
    figure.subplots_adjust(left=0.07, right=0.88, bottom=0.10, top=0.93, wspace=0.12, hspace=0.13)
    cells = np.floor(op.cell_centers / length * n).astype(int)
    size = length * 1000
    xy = (np.arange(n) + 0.5) * size / n
    scale = max(np.linalg.norm(f.velocity, axis=1).max() for _, _, _, f in snapshots) * n
    j, k = n // 2, 4 * n // 5
    for col, (time, s, _, field) in enumerate(snapshots):
        data = np.zeros((n, n, n, 4))
        weights = op.volumes / (length / n) ** 3
        np.add.at(data, tuple(cells.T), weights[:, None] * np.column_stack((s, field.velocity)))
        sections = [(data[:, j, :], 'z', f'y = {xy[j]:.1f} mm'),
                    (data[:, :, k], 'y', f'z = {xy[k]:.1f} mm')]
        for row, (section, axis, plane) in enumerate(sections):
            ax = axes[row, col]
            image = ax.imshow(section[:, :, 0].T, origin='lower', vmin=0, vmax=1,
                              extent=(0, size, 0, size), cmap='magma')
            ax.quiver(xy, xy, section[:, :, 1].T, section[:, :, 3 - row].T, color='white',
                      scale=scale, pivot='mid', width=0.009, minlength=0)
            if col == 0:
                ax.set_ylabel(f'{axis} (mm)   ·   {plane}')
            if row == 0:
                ax.set_title(f't = {time:.2f} s')
            else:
                ax.set_xlabel('x (mm)')
    figure.colorbar(image, cax=figure.add_axes([0.90, 0.15, 0.018, 0.72]),
                    label='Phase 1 volume fraction')


def main(n=7, tetra=False, steps=24, length=0.02, mu0=1., mu1=8., speed=0.001,
         courant=0.3, fname=None):
    """n 为各轴分块数，四面体每块六个单元，建议先用 tetra=True, n=3。单位为 SI。

    Created by Codex, 2026-12-26
    """
    op, snapshots, errors = simulate(n=n, tetra=tetra, steps=steps, length=length,
                                     mu0=mu0, mu1=mu1, speed=speed, courant=courant)
    print(f'{len(op.volumes)} cells, {len(op.face_ids)} internal faces, {len(op.boundary_ids)} walls')
    for time, _, mu, field in snapshots:
        print(f't = {time:.3f} s, μ = {mu.min():.3f}..{mu.max():.3f} Pa·s, '
              f'max|q| = {max(abs(field.q)):.4e} m³/s')
    q0, q1 = (snapshots[i][-1].q for i in (0, -1))
    print(f'流场相对变化 = {np.linalg.norm(q1 - q0) / np.linalg.norm(q0):.3%}')
    print('全程最大误差', errors)
    if errors['mass'] > 1.e-10 or errors['volume'] > 1.e-7 or errors['divergence'] > 1.e-9 * speed * n / length:
        raise RuntimeError('三维方腔守恒检查失败')
    plot(draw, op, snapshots, n, length, caption='三维 Stokes 两相流', fname=fname, dpi=160)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
