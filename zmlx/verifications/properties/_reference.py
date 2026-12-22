"""区分物性实现误差与模型偏差，复算只使用随包数据和预先记录的比热参考点。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 按独立经验式和规定网格重建密度、黏度参考表。
"""

import hashlib
from pathlib import Path

import numpy as np
from scipy.interpolate import RegularGridInterpolator

from zmlx.fluids.nist import ch4, h2o

# CoolProp 8.0.0, HEOS, PropsSI("Cpmass", "P", P, "T", 280., fluid)
CP_MPA = [4., 8., 14., 20., 40.]
CP = {"ch4": [2518.267708, 2982.956357, 3666.585149, 3806.928097, 3359.824160],
      "h2o": [4185.257953, 4169.751161, 4147.547843, 4126.548500, 4064.388941]}


def reference_table(formula, low, high):
    """按默认压力和温度节点计算物性，独立于 FluDef、Interp2 和模型初始化。

    默认步长为 0.1 MPa 和 1 K，内核的分段约定为 int(跨度/步长)+1。
    仅接受表内查询。返回值最后一维依次为密度和黏度。

    Created by Codex, 2026-12-21
    """
    p = np.linspace(1e6, 40e6, 392)
    t = np.linspace(low, high, int(high - low) + 2)
    values = formula(*np.meshgrid(p, t, indexing="ij"))
    return RegularGridInterpolator((p, t), np.moveaxis(values, 0, -1))


def _grid(name):
    """直接按压力、温度读取原始表，拒绝缺点、冲突的重复值或非法物性。

    Created by Codex, 2026-12-21
    """
    path = Path({"ch4": ch4, "h2o": h2o}[name].data_file())
    raw = np.loadtxt(path, usecols=(0, 1, 2, 3))
    p, t = np.meshgrid(np.arange(1, 41) * 1e6, np.arange(274., 291.))
    selected = raw[np.isin(raw[:, 0], t) & np.isin(raw[:, 1], p)]
    values = np.unique(selected, axis=0)
    if (not np.array_equal(values[:, :2], np.column_stack((t.ravel(), p.ravel())))
            or not np.all(np.isfinite(values) & (values > 0))):
        raise ValueError(f"{name} 的 NIST 物性数据不完整、冲突或非法")
    digest = hashlib.sha256(values.astype("<f8").tobytes()).hexdigest()
    return p, t, values[:, 2:].T.reshape(2, *p.shape), digest


def _lookup(fluid, pressures, temperatures):
    """以 Pa 和 K 为输入，按与参考数组相同的形状查密度和黏度。

    Created by Codex, 2026-12-21
    """
    return np.array([[fn(p, t) for p, t in zip(pressures.flat, temperatures.flat)]
                     for fn in (fluid.den, fluid.vis)]).reshape(2, *pressures.shape)


def compare(case, name, fluid, formula, t_bounds, cp):
    """检查公式节点、区间中点和越界夹取，另报外部参考偏差，不设现场精度阈值。

    Created by Codex, 2026-12-21
    """
    p, t, ref, digest = _grid(name)
    case.inputs.update(fluid=name, pressure_MPa=[1., 40.], temperature_K=t_bounds,
                       nist_points=p.size, nist_grid_sha256=digest, nist_temperature_K=[274., 290.],
                       cp_source="CoolProp 8.0.0 HEOS", cp_temperature_K=280., cp_pressure_MPa=CP_MPA)
    actual = _lookup(fluid, p, t)
    if not np.all(actual > 0):
        raise ValueError("查表得到非正物性")
    error = actual / ref - 1.
    # Interp2.create 将期望步长换算为 int(范围 / 步长) + 1 段，包含两端。
    low, high = t_bounds
    x, y = np.meshgrid(np.linspace(1e6, 40e6, 392), np.linspace(low, high, int(high - low) + 2))
    nodes = formula(x, y)
    node_values = _lookup(fluid, x, y)
    mx, my = (x[1:, 1:] + x[:-1, :-1]) / 2, (y[1:, 1:] + y[:-1, :-1]) / 2
    mid = _lookup(fluid, mx, my)
    expected = (nodes[:, 1:, 1:] + nodes[:, :-1, 1:] + nodes[:, 1:, :-1] + nodes[:, :-1, :-1]) / 4
    midpoint_bias = np.max(abs(mid / formula(mx, my) - 1), axis=(1, 2))
    xp = np.array([0.5e6, 41e6, 40e6, 1e6])
    yt = np.array([low, high, low - 1., high + 1.])
    edge = _lookup(fluid, xp, yt)
    clipped = formula(np.clip(xp, 1e6, 40e6), np.clip(yt, low, high))
    notes = []
    stats = []
    direct = formula(p, t)
    formula_bias = direct / ref - 1
    for i, label in enumerate(["密度", "黏度"]):
        for desc, calc, target in [("节点", node_values, nodes), ("双线性插值", mid, expected), ("边界夹取", edge, clipped)]:
            case.check(f"{label} · {desc}最大相对误差", abs(calc[i] / target[i] - 1).max(), 0, 1e-10)
        bias = error[i]
        k = np.unravel_index(abs(bias).argmax(), bias.shape)
        stats.append(dict(formula_max_abs=abs(formula_bias[i]).max(),
                          lookup_formula_max_abs=abs(actual[i] / direct[i] - 1).max(),
                          max_abs=abs(bias[k]), signed_worst=bias[k], mean_abs=abs(bias).mean(),
                          pressure_Pa=p[k], temperature_K=t[k], model=actual[i][k], reference=ref[i][k],
                          max_abs_3_to_6_MPa=abs(bias[:, 2:6]).max()))
        notes.append(f"{label}相对 NIST 表的最大绝对偏差 {abs(bias[k]):.2%}"
                     f"（{p[k]/1e6:g} MPa，{t[k]:g} K，带符号偏差 {bias[k]:+.2%}）")
    case.check("默认比热容", fluid.specific_heat, cp, 1e-6, "J/(kg·K)")
    cp_bias = fluid.specific_heat / np.array(CP[name]) - 1
    notes.append(f"280 K 下五个压力点的定压比热相对 HEOS 偏差 {cp_bias.min():+.2%} 至 {cp_bias.max():+.2%}")
    case.samples.update(pressure_Pa=p[0].tolist(), temperature_K=t[:, 0].tolist(),
                        quantities=["density_kg_m3", "viscosity_Pa_s"], nist_bias=error.tolist(),
                        statistics=stats, midpoint_formula_max_relative=midpoint_bias.tolist(),
                        cp_reference_J_kgK=CP[name], cp_relative=cp_bias.tolist(), observations=notes)
