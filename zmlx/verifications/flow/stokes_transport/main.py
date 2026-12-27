"""Stokes 方腔流驱动示踪剂输运：通量平衡、守恒与独立迎风对照。

Created by WorkBuddy, 2026-12-26
"""

import math

import numpy as np

from zmlx import Seepage
from zmlx.operators.stokes2d import Stokes2DOperator

N = 16
LENGTH = 1.0
DEPTH = 1.0
VISCOSITY = 1.0
LID_VELOCITY = 1.0
COURANT = 0.3
STEPS = 8
CENTER = (0.35, 0.65)
WIDTH = 0.02
PEAK = 0.9


def _build():
    """建立单相二组分方腔模型，Cell 编号按 x 最快、y 次之。

    Created by WorkBuddy, 2026-12-26
    """
    model = Seepage()
    h = LENGTH / N
    volume = h * h * DEPTH
    for j in range(N):
        for i in range(N):
            x, y = (i + 0.5) / N, (j + 0.5) / N
            cell = model.add_cell()
            cell.pos = (x * LENGTH, y * LENGTH, 0.0)
            cell.set_pore(p=1e5, v=volume, dp=1e6, dv=volume * 1e-6)
            cell.fluid_number = 1
            fluid = cell.get_fluid(0)
            fluid.den = 1.0
            fluid.vis = VISCOSITY
            vol = cell.p2v(1e5)
            fluid.vol = vol
            fluid.component_number = 2
            r2 = (x - CENTER[0]) ** 2 + (y - CENTER[1]) ** 2
            c = PEAK * math.exp(-r2 / WIDTH)
            for k, fraction in enumerate((c, 1.0 - c)):
                part = fluid.get_component(k)
                part.den = 1.0
                part.vis = VISCOSITY
                part.vol = vol * fraction
            key = j * N + i
            if i:
                model.add_face(key - 1, key).cond = 1.0
            if j:
                model.add_face(key - N, key).cond = 1.0
    return model


def _read(model):
    """按 Cell 编号读出流体体积与示踪剂 A 体积。

    Created by WorkBuddy, 2026-12-26
    """
    n = N * N
    vols = np.empty(n)
    tracer = np.empty(n)
    for k in range(n):
        fluid = model.get_cell(k).get_fluid(0)
        vols[k] = fluid.vol
        tracer[k] = fluid.get_component(0).vol
    return vols, tracer


def solve(case):
    """检验面流量重建、通量平衡、守恒与独立顺序迎风递推的一致性。

    Created by WorkBuddy, 2026-12-26
    """
    case.inputs.update(cells=N, length_m=LENGTH, depth_m=DEPTH, viscosity_Pa_s=VISCOSITY,
                       lid_velocity_m_s=LID_VELOCITY, courant=COURANT, steps=STEPS,
                       tracer_center=CENTER, tracer_width_m2=WIDTH, tracer_peak=PEAK)
    model = _build()
    op = Stokes2DOperator(model, depth=DEPTH)
    field = op(VISCOSITY, lid_velocity=LID_VELOCITY)
    u, v = field.u, field.v
    dx, dy = op.dx, op.dy
    area_x, area_y = dy * DEPTH, dx * DEPTH

    # 由 u、v 重建面流量：Face 顺序与 _build 的 add_face 顺序一致，正值由前一个 Cell 指向后一个
    faces = []
    for j in range(N):
        for i in range(N):
            key = j * N + i
            if i:
                faces.append((key - 1, key, u[j, i] * area_x))
            if j:
                faces.append((key - N, key, v[j, i] * area_y))
    q_rebuilt = np.array([item[2] for item in faces])
    case.check('面流量与速度重建最大偏差', np.max(np.abs(q_rebuilt - field.q)), 0, 1e-15, 'm³/s')

    wall = max(np.max(np.abs(u[:, 0])), np.max(np.abs(u[:, -1])),
               np.max(np.abs(v[0, :])), np.max(np.abs(v[-1, :])))
    case.check('壁面法向速度最大值', wall, 0, 1e-12, 'm/s')
    # 封闭域不可压：任一竖直 / 水平截面的净流量为零
    cut = max(np.max(np.abs(u[:, 1:-1].sum(axis=0))) * area_x,
              np.max(np.abs(v[1:-1, :].sum(axis=1))) * area_y)
    case.check('截面净流量最大值', cut, 0, 1e-12, 'm³/s')
    div = np.diff(u, axis=1) / dx + np.diff(v, axis=0) / dy
    case.check('单元最大散度', np.max(np.abs(div)), 0, 1e-10, '1/s')

    outflow = (np.maximum(u[:, 1:], 0) + np.maximum(-u[:, :-1], 0)) / dx
    outflow += (np.maximum(v[1:, :], 0) + np.maximum(-v[:-1, :], 0)) / dy
    dt = COURANT / float(np.max(outflow))

    vols, tracer = _read(model)
    tracer_total = math.fsum(tracer)
    # 独立显式迎风：按 Face 顺序逐面把 q·dt 由上游转给下游，组分比例取转出时的当前值
    ref_tracer, ref_vol = tracer.copy(), vols.copy()
    report = None
    for _ in range(STEPS):
        for first, second, q in faces:
            dv = q * dt
            transfer = dv * (ref_tracer[first] / ref_vol[first] if dv > 0
                             else ref_tracer[second] / ref_vol[second])
            ref_tracer[first] -= transfer
            ref_tracer[second] += transfer
            ref_vol[first] -= dv
            ref_vol[second] += dv
        report = model.transport(dt=dt, q=field.q)

    final_vol, final_tracer = _read(model)
    c_ref, c_got = ref_tracer / ref_vol, final_tracer / final_vol
    case.check('示踪剂总量相对变化', abs(math.fsum(final_tracer) - tracer_total) / tracer_total, 0, 1e-12)
    case.check('单元格流体体积最大相对变化', np.max(np.abs(final_vol / vols - 1.0)), 0, 1e-12)
    case.check('面输运体积最大误差', report['max_dv_error'], 0, 1e-15, 'm³')
    case.check('报告 CFL', report['cfl'], COURANT, 1e-12)
    case.check('浓度与独立迎风最大偏差', np.max(np.abs(c_got - c_ref)), 0, 1e-12)

    case.samples['c_initial'] = (tracer / vols).reshape(N, N).tolist()
    case.samples['c_final'] = c_got.reshape(N, N).tolist()
    case.samples['length_m'] = LENGTH
    case.samples['steps'] = STEPS
    case.samples['time_s'] = STEPS * dt


if __name__ == '__main__':
    from zmlx.verifications._cli import main

    raise SystemExit(main('stokes_transport', solve))
