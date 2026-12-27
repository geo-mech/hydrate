"""两相变黏度 Stokes 方腔：守恒、均匀不变性与低 Courant 顺序迎风对照。

Created by WorkBuddy, 2026-12-26
"""

import numpy as np

from zmlx import tfc
from zmlx.demos.operators.stokes2d import create_cavity
from zmlx.operators.stokes2d import Stokes2DOperator

N = 16
LENGTH = 0.02
DEPTH = 0.005
MU0 = 1.0
MU1 = 8.0
SPEED = 0.001
COURANT = 0.35
STEPS = 24
LOW_COURANT = 0.01
UNIFORM_S = 0.5
ROW = 12  # 最接近初始团块中心 y = 0.73 的行，用于剖面输出


def _cavity(n, length, depth, mu0, mu1, uniform_s=None):
    """复用 demo 的方腔与相渗设置；指定 uniform_s 时把两相体积分数重设为均匀值。

    Created by WorkBuddy, 2026-12-26
    """
    model = create_cavity(n, length, depth, mu0, mu1)
    if uniform_s is not None:
        volume = (length / n) ** 2 * depth
        for cell in model.cells:
            for fid, frac in ((0, 1. - uniform_s), (1, uniform_s)):
                fluid = cell.get_fluid(fid)
                fluid.mass = frac * volume * fluid.den
    return model


def _run(mu1, courant, uniform_s=None, reference=False):
    """按当前饱和度更新黏度、重解 Stokes 并按面流量输运两相，返回误差统计与快照。

    Created by WorkBuddy, 2026-12-26
    """
    n, length, depth = N, LENGTH, DEPTH
    model = _cavity(n, length, depth, MU0, mu1, uniform_s=uniform_s)
    op = Stokes2DOperator(model, depth=depth)
    rate = model.reg_face_key('rate')
    phases = [tfc.as_numpy(model).fluids(fid) for fid in (0, 1)]
    volume = op.dx * op.dy * depth
    ends = [(face.get_cell(0).index, face.get_cell(1).index) for face in model.faces]
    errors = dict(mass=0., volume=0., divergence=0., cfl=0., dv=0., saturation=0.)
    q0 = None
    dq = 0.
    ref = 0.
    snap = {}
    for step in range(STEPS + 1):
        v0, v1 = (f.vol for f in phases)
        s = v1 / (v0 + v1)
        mu = (1 - s) * MU0 + s * mu1
        field = op(mu, lid_velocity=SPEED)
        div = np.diff(field.u, axis=1) / op.dx + np.diff(field.v, axis=0) / op.dy
        errors['divergence'] = max(errors['divergence'], float(np.max(np.abs(div))))
        q = np.asarray(field.q)
        if q0 is None:
            q0 = q
            snap['initial'] = s[op.cell_ids].copy()
        else:
            dq = max(dq, float(np.linalg.norm(q - q0) / np.linalg.norm(q0)))
        masses = np.array([f.mass.sum() for f in phases])
        if step == 0:
            masses0 = masses.copy()
        errors['mass'] = max(errors['mass'], float(np.max(np.abs(masses / masses0 - 1))))
        errors['volume'] = max(errors['volume'], float(np.max(np.abs((v0 + v1) / volume - 1))))
        if uniform_s is not None:
            errors['saturation'] = max(errors['saturation'], float(np.max(np.abs(s - uniform_s))))
        else:
            errors['saturation'] = max(errors['saturation'],
                                        float(max(0., -s.min(), s.max() - 1.)))
        if step == STEPS:
            snap['final'] = s[op.cell_ids].copy()
            break
        outflow = (np.maximum(field.u[:, 1:], 0) + np.maximum(-field.u[:, :-1], 0)) / op.dx
        outflow += (np.maximum(field.v[1:], 0) + np.maximum(-field.v[:-1], 0)) / op.dy
        dt = courant / outflow.max()
        if reference:
            # 独立递推：按 Face 顺序逐面扫描，每相按扫描到该面时上游单元的体积分数转出。
            v0r, v1r = v0.copy(), v1.copy()
            for (a, b), qq in zip(ends, q):
                d = qq * dt
                src = a if d > 0 else b
                f1 = v1r[src] / (v0r[src] + v1r[src])
                t1 = d * f1
                t0 = d - t1
                v1r[a] -= t1
                v1r[b] += t1
                v0r[a] -= t0
                v0r[b] += t0
        report = model.transport(dt=dt, q=field.q, fa_q=rate)
        errors['cfl'] = max(errors['cfl'], float(report['cfl']))
        errors['dv'] = max(errors['dv'], float(report['max_dv_error']))
        if reference:
            w0, w1 = (f.vol for f in phases)
            ref = max(ref, float(np.max(np.abs(w1 - v1r)) / volume))
    return errors, dq, ref, snap


def solve(case):
    """四组闭合：变黏度、等黏度、均匀两相与低 Courant 顺序迎风对照。

    Created by WorkBuddy, 2026-12-26
    """
    case.inputs.update(n=N, length_m=LENGTH, depth_m=DEPTH, mu0_Pa_s=MU0, mu1_Pa_s=MU1,
                       speed_m_s=SPEED, courant=COURANT, steps=STEPS,
                       low_courant=LOW_COURANT, uniform_s=UNIFORM_S, profile_row=ROW)
    var, var_dq, _, var_snap = _run(MU1, COURANT)
    iso, iso_dq, _, iso_snap = _run(MU0, COURANT)
    uni, uni_dq, _, _ = _run(MU1, COURANT, uniform_s=UNIFORM_S)
    _, _, low_ref, _ = _run(MU1, LOW_COURANT, reference=True)

    case.check('变黏度闭环 最大质量相对偏差', var['mass'], 0, 1.e-12)
    case.check('变黏度闭环 最大单元总体积相对偏差', var['volume'], 0, 1.e-12)
    case.check('变黏度闭环 最大单元散度', var['divergence'], 0, 1.e-9, '1/s')
    case.check('变黏度闭环 最大 CFL', var['cfl'], COURANT, 1.e-9)
    case.check('变黏度闭环 最大面输运误差', var['dv'], 0, 1.e-20, 'm³')
    case.check('变黏度闭环 饱和度越界量', var['saturation'], 0, 1.e-12)
    # 经验判据：实测 0.19695（2026-12-26），用于检出黏度反馈失效（冻结时该值为 0）。
    case.check('变黏度闭环 流场相对初值变化', var_dq, 0.197, 5.e-3)
    case.check('等黏度闭环 流场最大相对变化', iso_dq, 0, 1.e-12)
    case.check('均匀两相 最大饱和度偏差', uni['saturation'], 0, 1.e-12)
    case.check('均匀两相 流场最大相对变化', uni_dq, 0, 1.e-12)
    case.check('低 Courant 与顺序迎风最大偏差', low_ref, 0, 1.e-12)

    case.samples.update(
        n=N,
        saturation_initial=var_snap['initial'].tolist(),
        saturation_final=var_snap['final'].tolist(),
        saturation_final_iso=iso_snap['final'].tolist(),
        row=ROW,
        saturation_initial_row=var_snap['initial'][ROW].tolist(),
        saturation_final_row=var_snap['final'][ROW].tolist(),
        saturation_final_iso_row=iso_snap['final'][ROW].tolist(),
        flow_change_variable=var_dq,
        flow_change_iso=iso_dq,
        low_courant_deviation=low_ref,
    )


if __name__ == '__main__':
    from zmlx.verifications._cli import main

    raise SystemExit(main('stokes_2ph', solve))
