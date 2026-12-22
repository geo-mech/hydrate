"""0D 封闭单元：溶解度上下限、未饱和溶液与过饱和析出。

Created by WorkBuddy, 2026-12-21
"""

from zmlx import Seepage
from zmlx.reactions import dissolution
from zmlx.reactions.alg import add_reaction

CA_SOL = 0.1
RATE = 1.0
DT, STEPS = 0.5, 400
RECORD_EVERY = 10


def _run(mass_free, mass_water, mass_dissolved):
    """在单个 Cell 中建立含自由溶质与双组分溶液的封闭批式模型并推进。"""
    model = Seepage()
    cell = model.add_cell()
    cell.fluid_number = 2
    fa_t = model.reg_flu_key("temperature")
    fa_c = model.reg_flu_key("specific_heat")
    ca_key = model.reg_cell_key("solubility")
    free = cell.get_fluid(0)
    free.mass = mass_free
    free.set_attr(fa_t, 280.0).set_attr(fa_c, 1000.0)
    liq = cell.get_fluid(1)
    liq.component_number = 2
    liq.get_component(0).mass = mass_water
    liq.get_component(1).mass = mass_dissolved
    liq.set_attr(fa_t, 280.0).set_attr(fa_c, 1000.0)
    cell.set_attr(ca_key, CA_SOL)
    reaction = add_reaction(model, dissolution.create(
        sol=0, sol_in_liq=(1, 1), liq=1, ca_sol=ca_key, rate=RATE, fa_t=fa_t, fa_c=fa_c))

    def state():
        solvent = float(liq.get_component(0).mass)
        dissolved = float(liq.get_component(1).mass)
        return dict(time_s=float(time), free_kg=float(free.mass),
                    water_kg=solvent, dissolved_kg=dissolved,
                    concentration=dissolved / (solvent + dissolved))

    time = 0.0
    history = [state()]
    for step in range(1, STEPS + 1):
        reaction.react(model, dt=DT)
        time = step * DT
        if step % RECORD_EVERY == 0 or step == 1:
            history.append(state())
    return history


def solve(case):
    """比较未饱和溶解、过饱和析出与溶质不足三种初态的终态组成。"""
    case.inputs.update(solubility=CA_SOL, rate_per_s=RATE, dt_s=DT, steps=STEPS,
                       cases=[dict(name="unsaturated", free_kg=12.0, water_kg=90.0, dissolved_kg=0.0),
                              dict(name="supersaturated", free_kg=0.0, water_kg=80.0, dissolved_kg=20.0),
                              dict(name="limited", free_kg=5.0, water_kg=90.0, dissolved_kg=0.0)])
    runs = []
    for spec in case.inputs["cases"]:
        history = _run(spec["free_kg"], spec["water_kg"], spec["dissolved_kg"])
        runs.append(dict(name=spec["name"], initial=dict(free_kg=spec["free_kg"],
                                                         water_kg=spec["water_kg"],
                                                         dissolved_kg=spec["dissolved_kg"]),
                         history=history, final=history[-1]))
    by = {r["name"]: r for r in runs}
    expected = {
        "unsaturated": dict(dissolved=10.0, free=2.0, concentration=CA_SOL),
        "supersaturated": dict(dissolved=80.0 * CA_SOL / (1 - CA_SOL), free=20.0 - 80.0 * CA_SOL / (1 - CA_SOL),
                              concentration=CA_SOL),
        "limited": dict(dissolved=5.0, free=0.0, concentration=5.0 / 95.0),
    }
    u = by["unsaturated"]["final"]
    case.check("未饱和 · 终态溶解量", u["dissolved_kg"], expected["unsaturated"]["dissolved"], 1e-6, "kg")
    case.check("未饱和 · 终态自由溶质", u["free_kg"], expected["unsaturated"]["free"], 1e-6, "kg")
    o = by["supersaturated"]["final"]
    case.check("过饱和 · 终态溶解量", o["dissolved_kg"], expected["supersaturated"]["dissolved"], 1e-6, "kg")
    case.check("过饱和 · 终态析出量", o["free_kg"], expected["supersaturated"]["free"], 1e-6, "kg")
    l = by["limited"]["final"]
    case.check("溶质不足 · 终态溶解量", l["dissolved_kg"], expected["limited"]["dissolved"], 1e-6, "kg")
    case.check("溶质不足 · 终态自由溶质", l["free_kg"], expected["limited"]["free"], 1e-6, "kg")
    residuals = [abs(r["final"]["free_kg"] + r["final"]["water_kg"] + r["final"]["dissolved_kg"]
                     - r["initial"]["free_kg"] - r["initial"]["water_kg"] - r["initial"]["dissolved_kg"])
                 for r in runs]
    case.check("三组总质量最大残差", max(residuals), 0, 1e-8, "kg")
    case.check("饱和溶液终态浓度偏差",
               max(abs(by["unsaturated"]["final"]["concentration"] - CA_SOL),
                   abs(by["supersaturated"]["final"]["concentration"] - CA_SOL)), 0, 1e-7)
    case.check("溶质不足终态浓度偏差",
               abs(l["concentration"] - expected["limited"]["concentration"]), 0, 1e-7)
    case.samples.update(runs=runs, solubility=CA_SOL)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("dissolution_equilibrium", solve))
