# ** desc = '变厚度二维 Mesh3 方腔两相输运，并对照单层三维 Stokes 的无限厚度极限'
# ** api = 'raw'
"""用 Mesh3 的面和边建立二维模型。运行 python -m zmlx.demos.operators.stokes2d_mesh --no-gui。

先对照等厚二维和单层三维的速度、压力与流量。再让腔体厚度随 x 增大，
由组分计算黏度，逐步求解和输运。两相共用速度、密度相同，无重力和表面张力。
厚度只确定通流截面、体积和面内应力积分，不模拟上下盖的摩擦。

Created by Codex, 2026-12-26
"""

import numpy as np

from zmlx import FluDef, Mesh3, Seepage, gui, tfc
from zmlx.operators.stokes2d import Stokes2DOperator
from zmlx.operators.stokes2d_mesh import Stokes2DMeshOperator
from zmlx.operators.stokes3d import Stokes3DOperator
from zmlx.ui import plot


def _lid(op, speed):
    """沿 +x 移动 y 最大处的壁面。

    Created by Codex, 2026-12-26
    """
    wall = np.zeros_like(op.boundary_centers)
    wall[op.boundary_normals[:, 1] > 0.999, 0] = speed
    return wall


def compare_depth(n, length, depth, speed):
    """等厚方腔对照。两算子绑定同一 Seepage 编号，逐面比较带符号流量。

    Created by Codex, 2026-12-26
    """
    h = length / n
    plane = Mesh3.create_cube(0., 0., 0., length, length, 0., h)
    op = Stokes2DMeshOperator(plane, depth=depth)
    model = Seepage()
    tfc.add_mesh(model, op.create_seepage_mesh())
    layer = Mesh3.create_cube(0., 0., -depth / 2, length, length, depth / 2, h, h, depth)
    mu = 1 + 4 * op.cell_centers[:, 0] / length
    field = op(mu, wall_velocity=_lid(op, speed))
    mac = Stokes2DOperator(model, depth=depth)(mu, lid_velocity=speed)
    print(f'原 MAC 与新二维的面流量相对差 = {np.linalg.norm(field.q - mac.q) / np.linalg.norm(mac.q):.3%}')
    for distance in (depth, 1.e10, np.inf):
        three = Stokes3DOperator(layer, model, depth=distance)
        result = three(mu, wall_velocity=_lid(three, speed))
        dv = np.max(abs(result.velocity[:, :2] - field.velocity))
        dp = np.max(abs(result.p - field.p))
        dq = np.max(abs(result.q - field.q))
        print(f'壁间距 {distance:g} m，最大差值  u {dv:.3e} m/s，p {dp:.3e} Pa，q {dq:.3e} m³/s')
        if distance == np.inf:
            np.testing.assert_allclose(result.velocity[:, :2], field.velocity, atol=1.e-10 * speed, rtol=0.)
            np.testing.assert_allclose(result.p, field.p, atol=1.e-10 * np.max(abs(field.p)), rtol=0.)
            np.testing.assert_allclose(result.q, field.q, atol=1.e-10 * np.max(abs(field.q)), rtol=0.)


def simulate(n, length, depth, speed, steps, contrast):
    """左侧薄、右侧厚。按真实单元体积初始化流体并限制总流出量。

    Created by Codex, 2026-12-26
    """
    plane = Mesh3.create_cube(0., 0., 0., length, length, 0., length / n)
    thickness = np.array([depth * (0.5 + face.pos[0] / length) for face in plane.faces])
    op = Stokes2DMeshOperator(plane, depth=thickness)
    model = Seepage()
    for i, mu in enumerate((1., contrast)):
        model.add_fludef(FluDef(name=f'phase{i}', den=1000., vis=mu, specific_heat=4200.))
        model.set_kr(i, [0., 1.], [0., mu / max(1., contrast)])
    tfc.add_mesh(model, op.create_seepage_mesh())
    dist = np.linalg.norm(op.cell_centers / length - [0.28, 0.73], axis=1)
    start = 0.5 - 0.49 * np.tanh((dist - 0.18) * n)
    for cell, vol, s in zip(model.cells, op.volumes, start):
        cell.set_pore(p=1.e5, v=vol, dp=1.e6, dv=vol * 1.e-3)
        cell.fluid_number = 2
        for fluid, mu, fraction in zip(cell.fluids, (1., contrast), (1 - s, s)):
            fluid.den, fluid.vis = 1000., mu
            fluid.mass = vol * fraction * fluid.den
    for face in model.faces:
        face.cond = 1.
    problems = tfc.check_seepage(model)
    if problems:
        raise ValueError('\n'.join(problems))
    phases = [tfc.as_numpy(model).fluids(i) for i in (0, 1)]
    mass = np.array([phase.mass.sum() for phase in phases])
    a, b = np.array([[c.index for c in face.cells] for face in model.faces]).T
    wall = _lid(op, speed)
    snapshots = []
    time, dm, dv = 0., 0., 0.
    for step in range(steps + 1):
        gui.break_point()
        v0, v1 = (phase.vol for phase in phases)
        s = v1 / (v0 + v1)
        field = op(1 + (contrast - 1) * s, wall_velocity=wall)
        dm = max(dm, max(abs(np.array([phase.mass.sum() for phase in phases]) / mass - 1)))
        dv = max(dv, max(abs((v0 + v1) / op.volumes - 1)))
        if step in (0, steps):
            snapshots.append((time, s, field))
        if step == steps:
            break
        out = np.bincount(a, np.maximum(field.q, 0.), minlength=len(s))
        out += np.bincount(b, np.maximum(-field.q, 0.), minlength=len(s))
        dt = 0.3 / np.max(out / op.volumes)
        time += model.transport(dt, q=field.q)['dt']
    print(f'变厚度两相输运，全程最大相质量相对误差 {dm:.3e}，单元体积相对误差 {dv:.3e}')
    if dm > 1.e-10 or dv > 1.e-9:
        raise RuntimeError('变厚度输运收支检查失败')
    return op, snapshots


def draw(figure, op, snapshots, length, n):
    """以相同的速度及体积分数标尺展示变厚度方腔。

    Created by Codex, 2026-12-26
    """
    if not gui.exists():
        figure.set_size_inches(12, 4.2)
    axes = figure.subplots(1, 3)
    figure.subplots_adjust(left=0.06, right=0.96, bottom=0.18, top=0.86, wspace=0.36)
    x, y = op.cell_centers.T * 1000
    order = np.lexsort((x, y))
    size = length * 1000
    image = axes[0].imshow(op.depth[order].reshape(n, n) * 1000, origin='lower',
                           extent=(0, size, 0, size), cmap='viridis')
    axes[0].set_title('Thickness (mm)')
    axes[0].set_ylabel('y (mm)')
    figure.colorbar(image, ax=axes[0], fraction=0.047)
    scale = max(np.linalg.norm(f.velocity, axis=1).max() for _, _, f in snapshots) * n
    for ax, (time, s, field) in zip(axes[1:], snapshots):
        image = ax.imshow(s[order].reshape(n, n), origin='lower', extent=(0, size, 0, size),
                          cmap='magma', vmin=0, vmax=1)
        ax.quiver(x, y, *field.velocity.T, color='white', scale=scale, pivot='mid', minlength=0)
        ax.set_title(f'Phase 1 fraction at {time:.2f} s')
        figure.colorbar(image, ax=ax, fraction=0.047)
    for ax in axes:
        ax.set_xlabel('x (mm)')


def main(n=12, length=0.02, depth=0.005, speed=0.001, steps=32, contrast=8., fname=None):
    """depth 为平均厚度 [m]，contrast 为两相黏度比，顶盖速度用 m/s。

    Created by Codex, 2026-12-26
    """
    values = [length, depth, speed, contrast]
    if not np.isfinite(values).all() or min(values) <= 0:
        raise ValueError('尺寸、速度和黏度比须为有限正数')
    if not isinstance(n, int) or n < 2 or not isinstance(steps, int) or steps < 1:
        raise ValueError('n 和 steps 须为整数，n 至少为 2，steps 至少为 1')
    compare_depth(n, length, depth, speed)
    op, snapshots = simulate(n, length, depth, speed, steps, contrast)
    plot(draw, op, snapshots, length, n, caption='二维变厚度 Stokes 两相流', fname=fname, dpi=160)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
