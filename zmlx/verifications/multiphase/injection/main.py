"""注油与注水的物性和收支。

Created by Codex, 2026-12-21
"""

import math

from zmlx import tfc
from zmlx.demos.flow_2ph.wat_disp_oil import create


def solve(case):
    """复用两个驱替示例的建模入口，按相核对注入前后的独立质量和体积。

    Created by Codex, 2026-12-21
    """
    dt, q = 100.0, 1e-5
    case.inputs.update(grid=[30, 30], dt_s=dt, rate_m3_s=q)
    for fid, name, rho, mu in [(0, "油", 50.0, 0.01), (1, "水", 1000.0, 0.001)]:
        model = create(30, 30, s=(fid, 1 - fid), fid_inj=fid, q_inj=q)
        inj = model.get_injector(0)
        case.check(name + " · 密度", inj.flu.den, rho, 1e-9, "kg/m³")
        case.check(name + " · 黏度", inj.flu.vis, mu, 1e-12, "Pa·s")
        before = [c.get_fluid(1 - fid).mass for c in model.cells]
        tfc.iterate(model, dt=dt, strict=True)
        mass = math.fsum(c.get_fluid(fid).mass for c in model.cells)
        volume = math.fsum(c.get_fluid(fid).vol for c in model.cells)
        drift = math.fsum(c.get_fluid(1 - fid).mass - m for c, m in zip(model.cells, before))
        case.check(name + " · 推进时间", tfc.get_time(model), dt, 1e-10, "s")
        case.check(name + " · 注入质量", mass, q * dt * rho, 1e-9, "kg")
        case.check(name + " · 注入体积", volume, q * dt, 1e-12, "m³")
        case.check(name + " · 未注入相的质量变化", drift, 0, 1e-5, "kg")
        case.samples[name] = dict(mass_kg=mass, expected_kg=q * dt * rho, volume_m3=volume,
                                  expected_m3=q * dt, density_kg_m3=rho, viscosity_Pa_s=mu)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("injection", solve))
