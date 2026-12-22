"""甲烷水合物相平衡与反应方向。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.reactions import ch4_hydrate as ch4
from zmlx.verifications.hydrate._cell import P0, TEQ, create, state, step


def solve(case):
    """对照原始节点、各段中点和三个固定锚点，检验两条查表路径与实际反应方向。

    Created by Codex, 2026-12-21
    """
    p, t = np.array(ch4.vp), np.array(ch4.vt)
    if len(p) != 45 or len(t) != 45 or not (np.all(np.diff(p) > 0) and np.all(np.diff(t) > 0)):
        raise ValueError("相平衡表应有 45 个严格递增的压力与温度节点")
    pressures = np.sort(np.r_[p, (p[1:] + p[:-1]) / 2])
    temps = np.sort(np.r_[t, (t[1:] + t[:-1]) / 2])
    p2t, t2p = ch4.create_p2t(), ch4.create_t2p()
    for name, lookup in [("get_t", ch4.get_t), ("create_p2t", p2t)]:
        err = np.array([lookup(x) for x in pressures]) - temps
        case.check(name + " · 最大温度偏差", abs(err).max(), 0, 1e-9, "K")
    for name, lookup in [("get_p", ch4.get_p), ("create_t2p", t2p)]:
        err = np.array([lookup(x) for x in temps]) - pressures
        case.check(name + " · 最大压力偏差", abs(err).max(), 0, 1e-4, "Pa")

    anchors = [(3239780., 275.408), (P0, TEQ), (6112320., 281.494)]
    offsets = [-0.158, 0., 0.158]
    case.inputs.update(anchors_Pa_K=anchors, offsets_K=offsets, dt_s=1.)
    rows = []
    for pressure, eq in anchors:
        for offset in offsets:
            model = create(case, eq + offset, p=pressure)
            reaction = model.get_reaction(0)
            cell = model.get_cell(0)
            rate = reaction.get_rate(cell)
            reaction.p2t.clone(p2t)
            copied = reaction.get_rate(cell)
            before = state(model)[0]
            after = step(model, 1.)[0]
            rows.append([pressure, offset, rate, copied, before[2] - after[2]])
    _, delta, direct, cloned, dm = np.array(rows).T
    case.check("原生曲线速率最大偏差", abs(direct - delta).max(), 0, 1e-9, "1/s")
    case.check("复制曲线速率最大偏差", abs(cloned - delta).max(), 0, 1e-9, "1/s")
    case.check("平衡时最大反应量", abs(dm[delta == 0]).max(), 0, 1e-9, "kg")
    if not np.all(dm[delta != 0] * delta[delta != 0] > 0):
        raise ValueError("偏离平衡后反应方向错误或没有反应")
    for key, sign in [("dissociation", 1), ("formation", -1)]:
        model = create(case, TEQ + sign, **{key: False})
        initial = state(model)[0]
        case.check("关闭 " + key + " 后质量最大漂移", abs(step(model, 1.)[0] - initial).max(), 0, 1e-9, "kg")
    case.samples.update(pressure_Pa=pressures.tolist(), reference_K=temps.tolist(),
                        lookup_K=[p2t(x) for x in pressures],
                        columns=["pressure_Pa", "offset_K", "direct_per_s", "copied_per_s", "decomposed_kg"],
                        reactions=rows)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_equilibrium", solve))
