"""二氧化碳水合物相平衡与插值方向。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 从内核读取速率，并按单步水合物质量变化判断反应方向。
"""

import numpy as np

from zmlx.exts import Interp1
from zmlx.reactions import co2_hydrate as co2
from zmlx.verifications.hydrate._cell import SAT, create_co2, state, step


def _linear(x, xs, ys):
    """独立的分段线性插值，不调用被测模块。"""
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])
    raise ValueError(f"{x} 超出插值区间")


def solve(case):
    """检查原表节点、全表分段线性一致性与近平衡反应方向。

    Modified by Codex, 2026-12-21: 在独立封闭单元中分别验证默认和复制曲线的速率、平衡与反应方向。
    """
    p, t = np.array(co2.vp), np.array(co2.vt)
    if len(p) != 22 or len(t) != 22 or not (np.all(np.diff(p) > 0) and np.all(np.diff(t) > 0)):
        raise ValueError("相平衡表应有 22 个严格递增的压力与温度节点")
    pressures = np.sort(np.r_[p, (p[1:] + p[:-1]) / 2])
    temps = np.sort(np.r_[t, (t[1:] + t[:-1]) / 2])
    p2t, t2p = co2.create_p2t(), co2.create_t2p()
    anchors = [(1152740., 273.25), (2972170., 280.64), (21214300., 283.67)]
    case.inputs.update(nodes=22, anchors_Pa=[a[0] for a in anchors], equilibrium_K=[a[1] for a in anchors],
                       offsets_K=[-0.1, 0.0, 0.1], dt_s=1., saturation=SAT, rate_slope_per_s_K=1.)
    case.check("create_p2t · 保留原表节点数", len(p2t.get_data()[0]), 22, 0)
    case.check("create_t2p · 保留原表节点数", len(t2p.get_data()[0]), 22, 0)
    for name, lookup in [("get_t", co2.get_t), ("create_p2t", p2t)]:
        err = np.array([lookup(x) for x in pressures]) - np.array(
            [_linear(x, p, t) for x in pressures])
        case.check(name + " · 最大温度偏差", abs(err).max(), 0, 1e-9, "K")
    for name, lookup in [("get_p", co2.get_p), ("create_t2p", t2p)]:
        err = np.array([lookup(x) for x in temps]) - np.array(
            [_linear(x, t, p) for x in temps])
        case.check(name + " · 最大压力偏差", abs(err).max(), 0, 1e-4, "Pa")

    reaction = co2.create(gas=0, wat=1, hyd=2)
    raw = reaction.get("p2t")
    same = 0 if (raw is not None and list(raw[0]) == list(co2.vp)
                 and list(raw[1]) == list(co2.vt)) else 1
    case.check("默认反应工厂保留原表", same, 0, 0)

    rows = []
    for pressure, eq in anchors:
        for offset in case.inputs["offsets_K"]:
            rates, decomposed = [], []
            for clone in (False, True):
                model = create_co2(case, eq + offset, p=pressure)
                rx = model.get_reaction(0)
                if clone:
                    rx.p2t.clone(p2t)
                rates.append(rx.get_rate(model.get_cell(0)))
                initial = state(model)[0][2]
                decomposed.append(initial - step(model, case.inputs["dt_s"])[0][2])
            rows.append([pressure, offset, *rates, *decomposed])

    data = np.asarray(rows)
    offsets = data[:, 1]
    expected = offsets * case.inputs["rate_slope_per_s_K"]
    for column, label in ((2, "默认曲线"), (3, "复制曲线")):
        case.check(label + " · 速率最大偏差", abs(data[:, column] - expected).max(), 0, 1e-9, "1/s")
        dm = data[:, column + 2]
        case.check(label + " · 平衡时最大反应量", abs(dm[offsets == 0]).max(), 0, 1e-9, "kg")
        mismatch = np.count_nonzero((offsets != 0) & (dm * np.sign(offsets) <= 1e-9))
        case.check(label + " · 近平衡反应方向错误或未反应点数", mismatch, 0, 0)

    old = Interp1(x=co2.vp, y=co2.vt).to_evenly_spaced(300)
    case.samples.update(pressure_Pa=pressures.tolist(), reference_K=temps.tolist(),
                        lookup_K=[p2t(x) for x in pressures],
                        old_K=[old(x) for x in pressures],
                        columns=["pressure_Pa", "offset_K", "direct_per_s", "copied_per_s",
                                 "direct_decomposed_kg", "copied_decomposed_kg"],
                        reactions=rows)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("co2_equilibrium", solve))
