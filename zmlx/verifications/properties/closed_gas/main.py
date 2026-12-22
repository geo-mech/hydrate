"""封闭单元的甲烷压力与密度自洽性。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 初始质量、平衡压力与末段物性残差均采用独立重建的参考表。
"""

import numpy as np
from scipy.optimize import brentq

from zmlx import create_cube, tfc
from zmlx.fluids import ch4
from zmlx.verifications.properties.methane.main import _formula, methane_reference

PV, MODULUS = 0.25, 1e8
T0, STEPS, WINDOW = 280., 80, 20


def _run(gas, p0, target, table):
    """按固定质量求终态压力，再以同一孔隙模型独立推进温度阶跃。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 从参考表计算质量、压力根及每步物性残差。
    """
    model = tfc.create(
        create_cube(x=[0., 1.], y=[0., 1.], z=[0., 1.]), fludefs=[gas],
        s=[1.], p=p0, temperature=T0, porosity=PV, pore_modulus=MODULUS, perm=1e-14,
        disable_ther=True, disable_heat_exchange=True, strict=True)
    cell = model.get_cell(0)
    fluid = cell.get_fluid(0)
    initial = PV * table((p0, T0))[0]

    def pore(p):
        """由弹性关系求给定压力下的孔隙体积。

        Created by Codex, 2026-12-21
        """
        return PV * (1 + (p - p0) / MODULUS)

    # 在密度单调区求根，分别分离更新迭代和物性表离散带来的偏差。
    ref = brentq(lambda p: pore(p) * table((p, target))[0] - initial, 1e6, 39e6)
    direct = brentq(lambda p: pore(p) * _formula(p, target)[0] - initial, 1e6, 39e6)
    if (ref - p0) * (target - T0) < 0:
        raise ValueError("参考压力与升降温方向不一致")
    key = model.get_flu_key("temperature")
    fluid.set_attr(key, target)
    history = []
    for i in range(STEPS + 1):
        if i:
            tfc.iterate(model, dt=1., strict=True)
        if tfc.get_time(model) != i or abs(fluid.get_attr(key) - target) > 1e-10:
            raise ValueError("步长或设定的气体温度发生变化")
        p = cell.pre
        if not 1e6 <= p <= 39e6:
            raise ValueError("压力超出验证的单调区间")
        density, viscosity = table((p, target))
        history.append([p, fluid.den, fluid.vis, p - ref, fluid.mass - initial,
                        fluid.vol - pore(p), fluid.den / density - 1, fluid.vis / viscosity - 1])
    return dict(initial_Pa=p0, target_K=target, initial_kg=initial, equilibrium_Pa=ref,
                formula_Pa=direct, history=history)


def solve(case):
    """同时检查升温、降温、初态保持和高压对照组，统计末段而非仅末步偏差。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 参考表与被测流体分开建立。
    """
    tests = [(4.56786e6, T0), (4.56786e6, 289.5), (14e6, 273.5), (35e6, 289.)]
    case.inputs.update(pore_volume_m3=PV, pore_modulus_Pa=MODULUS, initial_K=T0,
                       conditions_Pa_K=tests, dt_s=1., steps=STEPS, tail_steps=WINDOW)
    gas = ch4.create(name="ch4")
    table = methane_reference()
    runs = [_run(gas, p, t, table) for p, t in tests]
    history = np.array([r["history"] for r in runs])
    tail = abs(history[:, -WINDOW:])
    case.check("全程最大质量残差", abs(history[:, :, 4]).max(), 0, 1e-10, "kg")
    case.check("全程最大孔隙体积残差", abs(history[:, :, 5]).max(), 0, 1e-12, "m³")
    case.check("等温对照最大压力漂移", abs(history[0, :, 3]).max(), 0, 120., "Pa")
    case.check("末段最大压力误差", tail[:, :, 3].max(), 0, 120., "Pa")
    case.check("末段密度最大相对残差", tail[:, :, 6].max(), 0, 3e-5)
    case.check("末段黏度最大相对残差", tail[:, :, 7].max(), 0, 1e-8)
    case.check("末段与首步压力误差最大比值", (tail[1:, :, 3].max(axis=1) / abs(history[1:, 1, 3])).max(),
               0, 0.002)
    case.samples.update(runs=runs, columns=["pressure_Pa", "density_kg_m3", "viscosity_Pa_s",
                                           "pressure_error_Pa", "mass_error_kg", "volume_error_m3",
                                           "density_relative", "viscosity_relative"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("closed_gas", solve))
