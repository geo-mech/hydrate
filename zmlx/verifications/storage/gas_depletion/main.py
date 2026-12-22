"""甲烷降压与有限容积采气。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 用独立甲烷表核对双室初始质量、平衡压力、采气量与密度。
"""

import numpy as np
from scipy.optimize import brentq

from zmlx.fluids import ch4
from zmlx.verifications.properties.methane.main import methane_reference
from zmlx.verifications.storage._common import MODULI, PERM, PHI, TEMP, advance, create

HIGH, LOW = 14e6, 4e6
DT, STEPS, TAIL = 1., 1600, 100


def _run(gas, modulus, dt=DT):
    """两室总质量决定共同压力，用低压室增量核对高压室理论采出量。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 在独立参考表的等温切片上求解两室守恒方程。
    """
    model = create([0., 1., 2.], modulus, gas=gas,
                   pressure=lambda x, y, z: HIGH if x < 1 else LOW)
    left, right = model.get_cell(0), model.get_cell(1)
    a, b = left.get_fluid(0), right.get_fluid(0)
    table = methane_reference()
    pressures = table.grid[0]
    densities = table((pressures, TEMP))[:, 0]

    def density(p):
        """沿参考表的等温切片插值。

        Created by Codex, 2026-12-21
        """
        return np.interp(p, pressures, densities)

    ma, mb = (PHI * density(p) for p in (HIGH, LOW))
    initial_error = max(abs(a.mass - ma), abs(b.mass - mb))
    root = brentq(lambda p: PHI * (2 + (2*p - HIGH - LOW) / modulus) * density(p)
                  - ma - mb, LOW, HIGH)
    expansion = PHI * (density(HIGH) - density(root))
    contraction = PHI * density(root) * (HIGH - root) / modulus
    produced = expansion + contraction
    history, errors = [], []
    key = model.get_flu_key("temperature")
    stride = round(DT / dt)
    for i in range(STEPS * stride + 1):
        if i:
            advance(model, dt, i)
        p, q = left.pre, right.pre
        if not (LOW - 1 <= p <= HIGH + 1 and LOW - 1 <= q <= HIGH + 1):
            raise ValueError("两室压力超出初始范围")
        out = b.mass - mb
        errors.append([a.mass + b.mass - ma - mb,
                       max(abs(f.get_attr(key) - TEMP) for f in (a, b)),
                       max(abs(p - root), abs(q - root)), p - q, out - produced,
                       max(abs(a.den / density(p) - 1), abs(b.den / density(q) - 1))])
        if i < 10 or i % (20 * stride) == 0:
            history.append([i * dt, p, q, out])
    err = np.abs(errors)
    return dict(modulus_Pa=modulus, dt_s=dt, initial_kg=[ma, mb], equilibrium_Pa=root, production_kg=produced,
                expansion_kg=expansion, contraction_kg=contraction, history=history,
                initial_error_kg=initial_error, max_errors=err[:, :2].max(axis=0).tolist(),
                tail_errors=err[-TAIL * stride:, 2:].max(axis=0).tolist())


def solve(case):
    """用默认甲烷物性检验全程质量守恒和末段压力、密度及累计产气量。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(moduli_Pa=MODULI, porosity=PHI, temperature_K=TEMP, perm_m2=PERM,
                       initial_Pa=[HIGH, LOW], cell_side_m=1., fluid="ch4.create",
                       dt_s=DT, steps=STEPS, tail_s=TAIL * DT, refined_dt_s=DT / 2, refined_modulus_Pa=MODULI[1])
    gas = ch4.create(name="ch4")
    runs = [_run(gas, k) for k in MODULI]
    refined = _run(gas, MODULI[1], DT / 2)
    all_runs = [*runs, refined]
    mass, temp = np.max([r["max_errors"] for r in all_runs], axis=0)
    pressure, gap, production, density = np.max([r["tail_errors"] for r in all_runs], axis=0)
    case.check("两室总质量最大残差", mass, 0, 1e-9, "kg")
    case.check("各室初始质量最大误差", max(r["initial_error_kg"] for r in all_runs), 0, 1e-10, "kg")
    case.check("最大温度漂移", temp, 0, 1e-8, "K")
    # 实测末段压力误差约 103 Pa，取 240 Pa 留约一倍裕度。
    case.check("末段两室压力最大误差", pressure, 0, 240., "Pa")
    case.check("末段两室最大压差", gap, 0, 1e-5 * (HIGH - LOW), "Pa")
    case.check("末段累计产气量最大误差", production, 0, 1e-4, "kg")
    case.check("末段密度最大相对残差", density, 0, 3e-5)
    case.check("100 MPa 半步长末段最大压差", refined["tail_errors"][1], 0, 10., "Pa")
    case.samples.update(runs=runs, refined=refined, history_columns=["time_s", "source_Pa", "receiver_Pa", "received_kg"],
                        error_columns=["mass_kg", "temperature_K"],
                        tail_columns=["pressure_Pa", "gap_Pa", "production_kg", "density_relative"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("gas_depletion", solve))
