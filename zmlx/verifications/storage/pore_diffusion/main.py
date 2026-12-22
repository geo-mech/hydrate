"""孔隙模量与压力扩散。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import tfc
from zmlx.verifications.storage._common import MODULI, MU, P0, PERM, PHI, RHO, TEMP, advance, create

LENGTH, N, END, DT = 10., 80, 2400., 2.5
PW, RECEIVER, MODES = 4e6, 1000., 80


def _exact(x, modulus, time):
    """左端定压、右端无流，用半整数正弦级数求压力，积分求累计出水质量。

    Created by Codex, 2026-12-21
    """
    diffusivity = PERM * modulus / (MU * PHI)
    wave = (np.arange(MODES) + 0.5) * np.pi / LENGTH
    coeff = 2 * np.exp(-diffusivity * wave**2 * time) / (wave * LENGTH)
    profile = coeff @ np.sin(np.outer(wave, x))
    mean = np.sum(coeff / (wave * LENGTH))
    return PW + (P0 - PW) * profile, RHO * PHI * LENGTH * (P0 - PW) * (1 - mean) / modulus


def _run(modulus, x):
    """用大储量单元近似定压边界，逐步重置，交叉核对面通量与两侧库存。

    Created by Codex, 2026-12-21
    """
    dx = LENGTH / N
    model = create(np.arange(-1, N + 1) * dx, modulus, receiver=RECEIVER,
                   pressure=lambda x, y, z: PW if x < 0 else P0)
    face = model.get_face(0)
    face.cond = 2 * PERM / dx
    data = tfc.as_numpy(model)
    well = model.get_cell(0).get_fluid(0)
    start = well.mass
    out = received = 0.
    history, errors = [], []
    for i in range(1, round(END / DT) + 1):
        advance(model, DT, i)
        out -= RHO * face.get_dv(0)
        received += well.mass - start
        p = data.cells.pre
        inventory = data.fluids(0).mass[1:].sum()
        errors.append([p[0] - PW, received - out, inventory + out - RHO * PHI * LENGTH])
        if i % 48 == 0:
            exact, produced = _exact(x, modulus, i * DT)
            history.append([i * DT, out, produced, abs(p[1:] - exact).max()])
        well.mass = start
    return dict(modulus_Pa=modulus, pressure_Pa=p[1:].tolist(), reference_Pa=exact.tolist(),
                history=history, max_errors=np.max(np.abs(errors), axis=0).tolist())


def solve(case):
    """对比三种孔隙模量在相同时刻的压力传播和释放储量。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(moduli_Pa=MODULI, pressure_Pa=P0, well_Pa=PW, porosity=PHI, length_m=LENGTH,
                       area_m2=1., cells=N, perm_m2=PERM, temperature_K=TEMP, viscosity_Pa_s=MU,
                       density_kg_m3=RHO, duration_s=END, dt_s=DT, modes=MODES, receiver_m3=RECEIVER)
    x = (np.arange(N) + 0.5) * LENGTH / N
    runs = [_run(k, x) for k in MODULI]
    errors = np.max([r["max_errors"] for r in runs], axis=0)
    hist = np.array([r["history"] for r in runs])
    case.check("单步井压最大偏移", errors[0], 0, 100., "Pa")
    case.check("井端计量最大残差", errors[1], 0, 1e-7, "kg")
    case.check("储层质量最大残差", errors[2], 0, 1e-8, "kg")
    case.check("采样时刻最大压力误差", hist[:, :, 3].max(), 0, 7000., "Pa")
    case.check("采样时刻累计出水量最大相对误差", abs(hist[:, :, 1] / hist[:, :, 2] - 1).max(), 0, 0.01)
    case.check("终态最大压力误差", hist[:, -1, 3].max(), 0, 500., "Pa")
    for i, k in enumerate(MODULI):
        case.check(f"{k/1e6:g} MPa 终态出水量", hist[i, -1, 1], hist[i, -1, 2],
                   0.001 * hist[i, -1, 2], "kg")
    if not (np.all(np.diff([r["pressure_Pa"][-1] for r in runs]) < 0)
            and np.all(np.diff(hist[:, -1, 1]) < 0)):
        raise ValueError("增大孔隙模量后，远端压力和累计出水量应同时降低")
    case.samples.update(runs=runs, x_m=x.tolist(),
                        history_columns=["time_s", "water_kg", "reference_kg", "max_pressure_error_Pa"],
                        error_columns=["well_Pa", "meter_kg", "mass_kg"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("pore_diffusion", solve))
