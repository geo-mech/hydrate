"""Donea–Huerta 方形域基准、变黏度推广及三维无散三角函数制造解。

Created by Codex, 2026-12-26
"""

import numpy as np

from zmlx import Mesh3, Seepage, tfc
from zmlx.operators.stokes_box import solve_stokes_box
from zmlx.operators.stokes2d import Stokes2DOperator, solve_stokes_2d
from zmlx.operators.stokes2d_mesh import Stokes2DMeshOperator
from zmlx.operators.stokes3d import Stokes3DOperator

VAR3_SIZES = [4, 8, 16]
DEPTH_N = 12
DEPTH_LENGTH = 0.02
DEPTH_THICKNESS = 0.005
DEPTH_SPEED = 0.001


def _poly(x):
    """返回 x²(1-x)² 及其前三阶导数。

    Created by Codex, 2026-12-26
    """
    return x ** 2 * (1 - x) ** 2, 2 * x - 6 * x ** 2 + 4 * x ** 3, 2 - 12 * x + 12 * x ** 2, -12 + 24 * x


def _errors(velocity, exact, p, reference, div):
    """比较速度矢量与零均值压力的均方根误差，并记录最差单元散度。

    Created by Codex, 2026-12-26
    """
    du = np.sqrt(np.mean(np.sum((velocity - exact) ** 2, axis=-1)))
    dp = np.sqrt(np.mean((p - (reference - reference.mean())) ** 2))
    return du, dp, np.max(abs(div))


def _square(n, kind):
    """以流函数构造无散速度，独立微分对称应力得到体积力。

    Created by Codex, 2026-12-26
    """
    h = 1. / n
    if kind == 'mesh2':
        op = Stokes2DMeshOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 0, h), depth=1.)
        x, y = op.cell_centers.T
    else:
        t = (np.arange(n) + .5) * h
        x, y = np.meshgrid(t, t)
    a, ax, axx, axxx = _poly(x)
    b, by, byy, byyy = _poly(y)
    exact = np.stack((a * by, -ax * b), axis=-1)
    reference = x * (1 - x) - 1 / 6
    variable = kind == 'variable'
    mu = 1. + x if variable else np.ones_like(x)
    fx = -mu * (axx * by + a * byyy) + 1 - 2 * x
    fy = mu * (axxx * b + ax * byy)
    if variable:
        fx -= 2 * ax * by
        fy -= a * byy - axx * b
    if kind == 'mesh2':
        result = op(mu, force=np.column_stack((fx, fy)), solver='schur')
        return _errors(result.velocity, exact, result.p, reference, result.divergence)
    u, v, p = solve_stokes_2d(mu, dx=h, dy=h, force_x=fx, force_y=fy,
                              solver='minres' if variable else 'schur')
    velocity = .5 * np.stack((u[:, 1:] + u[:, :-1], v[1:, :] + v[:-1, :]), axis=-1)
    div = (np.diff(u, axis=1) + np.diff(v, axis=0)) / h
    return _errors(velocity, exact, p, reference, div)


def _mode_points(x):
    """按逐点坐标 (..., 3) 计算三维无散模态与压力余弦乘积。

    Created by WorkBuddy, 2026-12-26
    """
    c = np.cos(np.pi * x)
    mode = np.sin(np.pi * x) * np.roll(c, 1, axis=-1) * np.roll(c, 2, axis=-1)
    return mode, np.prod(c, axis=-1)


def _mode(coords):
    """三维正弦余弦乘积，供体中心载荷和边界面取样。

    Created by Codex, 2026-12-26
    Modified by WorkBuddy, 2026-12-26: 拆出逐点版本 _mode_points，三维 Mesh3 按单元中心直接取值。
    """
    x = np.stack(np.meshgrid(*coords, indexing='ij'), axis=-1)
    return _mode_points(x)


def _cube(n):
    """三分量均非零，系数和为零，壁面仅有切向运动。

    Created by Codex, 2026-12-26
    """
    t = (np.arange(n) + .5) / n
    coeff = np.array([1., 1., -2.])
    mode, reference = _mode([t] * 3)
    exact = mode * coeff
    force = 3 * np.pi ** 2 * exact - np.pi * mode
    walls = {}
    for i in range(3):
        for side in (0, 1):
            coords = [t] * 3
            coords[i] = [side]
            w = _mode(coords)[0].squeeze(axis=i) * coeff
            w[..., i] = 0.
            walls[i, side] = w
    result = solve_stokes_box((n,) * 3, spacing=(1. / n,) * 3, viscosity=1., force=force, walls=walls)
    return _errors(result.velocity, exact, result.p, reference, result.divergence)


def _cube_mesh3(n):
    """三维 Mesh3 入口：立方体网格经 Stokes3DOperator 解同一制造解。

    Created by WorkBuddy, 2026-12-26
    """
    coeff = np.array([1., 1., -2.])
    op = Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, 1. / n))
    mode, reference = _mode_points(op.cell_centers)
    exact = mode * coeff
    force = 3 * np.pi ** 2 * exact - np.pi * mode
    walls = _mode_points(op.boundary_centers)[0] * coeff
    result = op(1., force=force, wall_velocity=walls, solver='schur')
    return _errors(result.velocity, exact, result.p, reference, result.divergence)


def _exact3d(x):
    """三维变黏度（μ=1+x）制造解的精确速度、压力、黏度与体积力。

    Created by WorkBuddy, 2026-12-26
    """
    c, s = np.cos(np.pi * x), np.sin(np.pi * x)
    a = np.array([1., 1., -2.])
    v = a * s * np.roll(c, 1, axis=1) * np.roll(c, 2, axis=1)
    mu = 1 + x[:, 0]
    p = c.prod(axis=1)
    grad_p = -np.pi * v / a
    sx = -np.pi * (a + a[0]) * s * s[:, 0:1] * c[:, [0, 2, 1]]
    sx[:, 0] = 2 * np.pi * p
    f = 3 * np.pi ** 2 * mu[:, None] * v - sx + grad_p
    return v, p, mu, f


def _var3(n):
    """三维 Mesh3 变黏度（μ=1+x）制造解，MINRES 求解，返回速度/压力误差与最大散度。

    Created by WorkBuddy, 2026-12-26
    """
    op = Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, 1. / n))
    v, p, mu, force = _exact3d(op.cell_centers)
    wall = _exact3d(op.boundary_centers)[0]
    wall[abs(wall) < 1.e-14] = 0.
    field = op(mu, force=force, wall_velocity=wall, solver='minres', rtol=1.e-10, maxiter=2000)
    return _errors(field.velocity, v, field.p, p, field.divergence)


def _depth_limits():
    """等厚方腔：二维 Mesh3 与 MAC、单层三维的有限壁间距与无限厚度极限对照。

    Created by WorkBuddy, 2026-12-26
    """
    n, length, depth, speed = DEPTH_N, DEPTH_LENGTH, DEPTH_THICKNESS, DEPTH_SPEED
    h = length / n
    plane = Mesh3.create_cube(0., 0., 0., length, length, 0., h)
    op = Stokes2DMeshOperator(plane, depth=depth)
    model = Seepage()
    tfc.add_mesh(model, op.create_seepage_mesh())
    layer = Mesh3.create_cube(0., 0., -depth / 2, length, length, depth / 2, h, h, depth)
    mu = 1 + 4 * op.cell_centers[:, 0] / length

    def lid(o):
        wall = np.zeros_like(o.boundary_centers)
        wall[o.boundary_normals[:, 1] > 0.999, 0] = speed
        return wall

    field = op(mu, wall_velocity=lid(op))
    mac = Stokes2DOperator(model, depth=depth)(mu, lid_velocity=speed)
    q_rel = float(np.linalg.norm(field.q - mac.q) / np.linalg.norm(mac.q))
    out = {}
    for tag, distance in (('finite', depth), ('large', 1.e10), ('inf', np.inf)):
        three = Stokes3DOperator(layer, model, depth=distance)
        result = three(mu, wall_velocity=lid(three))
        out[tag] = (float(np.max(np.abs(result.velocity[:, :2] - field.velocity))),
                    float(np.max(np.abs(result.p - field.p))),
                    float(np.max(np.abs(result.q - field.q))))
    return q_rel, out, (float(np.max(np.abs(field.p))), float(np.max(np.abs(field.q))))


def solve(case):
    """逐级加密并分别检验绝对误差、观测阶和不可压约束。

    Created by Codex, 2026-12-26
    """
    case.inputs.update(side_m=1., viscosity_Pa_s=1., variable_viscosity='1+x', rtol=1.e-10)
    for kind, label in [('mac', 'MAC'), ('variable', '变黏度 MAC'), ('mesh2', '二维 Mesh3'), ('box3', '三维')]:
        sizes = [8, 16, 32, 64]
        u, p, div = np.array([_cube(n) if kind == 'box3' else _square(n, kind) for n in sizes]).T
        case.samples[kind] = dict(n=sizes, velocity=u.tolist(), pressure=p.tolist(), divergence=div.tolist())
        case.check(f'{label} 最大单元散度', max(div), 0, 1.e-8, '1/s')
        limits = (2.e-4, 5.e-4) if kind == 'box3' else (2.e-5, 1.2e-4)
        for name, errors, unit, limit in [('速度', u, 'm/s', limits[0]), ('压力', p, 'Pa', limits[1])]:
            case.check(f'{label} 最细网格{name}误差', errors[-1], 0, limit, unit)
            case.check(f'{label} 最后两级{name}观测阶', np.log2(errors[-2] / errors[-1]), 2, .2)

    sizes = [8, 16, 32]
    u, p, div = np.array([_cube_mesh3(n) for n in sizes]).T
    case.samples['mesh3'] = dict(n=sizes, velocity=u.tolist(), pressure=p.tolist(), divergence=div.tolist())
    case.check('三维 Mesh3 最大单元散度', max(div), 0, 1.e-8, '1/s')
    case.check('三维 Mesh3 最细网格速度误差', u[-1], 0, 1.e-3, 'm/s')
    case.check('三维 Mesh3 最细网格压力误差', p[-1], 0, 2.e-3, 'Pa')
    case.check('三维 Mesh3 最后两级速度观测阶', np.log2(u[-2] / u[-1]), 2, .2)
    box = case.samples['box3']
    du = max(abs(u[i] - box['velocity'][i]) / box['velocity'][i] for i in range(len(sizes)))
    dp = max(abs(p[i] - box['pressure'][i]) / box['pressure'][i] for i in range(len(sizes)))
    case.check('三维 Mesh3 与紧凑数组误差相对偏差', max(du, dp), 0, 1.e-12)

    # 三维 Mesh3 变黏度 μ=1+x，MINRES 求解（与 `test_stokes3d.test_manufactured` 同一制造解，加密到 16 格）
    sizes = VAR3_SIZES
    u, p, div = np.array([_var3(n) for n in sizes]).T
    case.samples['var3'] = dict(n=sizes, velocity=u.tolist(), pressure=p.tolist(), divergence=div.tolist())
    case.check('三维变黏度 最大单元散度', max(div), 0, 1.e-8, '1/s')
    case.check('三维变黏度 最细网格速度误差', u[-1], 0, 1.e-2, 'm/s')
    case.check('三维变黏度 最细网格压力误差', p[-1], 0, 3.e-2, 'Pa')
    # 误差比写在 [0, 0.6]（expected=0, tolerance=0.6）内，与单元测试的 E_fine < 0.6 E_coarse 同口径
    case.check('三维变黏度 最后两级速度误差比', u[-1] / u[-2], 0, 0.6)

    # depth 与无限厚度极限：等厚二维 Mesh3 / MAC / 单层三维（有限壁间距、1e10 m、inf）
    q_rel, lim, scale = _depth_limits()
    case.check('无限厚度 三维与二维速度最大差', lim['inf'][0], 0, 1.e-10 * DEPTH_SPEED, 'm/s')
    case.check('无限厚度 三维与二维压力最大差', lim['inf'][1], 0, 1.e-10 * scale[0], 'Pa')
    case.check('无限厚度 三维与二维流量最大差', lim['inf'][2], 0, 1.e-10 * scale[1], 'm³/s')
    case.samples['depth'] = dict(n=DEPTH_N, length_m=DEPTH_LENGTH, depth_m=DEPTH_THICKNESS,
                                 speed_m_s=DEPTH_SPEED, mac_flux_relative_difference=q_rel,
                                 finite=list(lim['finite']), large=list(lim['large']), inf=list(lim['inf']))

    case.inputs.update(var3_sizes=VAR3_SIZES, depth_n=DEPTH_N, depth_m=DEPTH_THICKNESS,
                       depth_speed_m_s=DEPTH_SPEED)


if __name__ == '__main__':
    from zmlx.verifications._cli import main

    raise SystemExit(main('stokes', solve))
