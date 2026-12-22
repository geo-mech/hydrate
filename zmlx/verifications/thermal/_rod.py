"""一维导热、绝热边界和流固换热的物理验证。

Created by Codex, 2026-12-21
"""

from zmlx import Seepage, tfc
from zmlx.verifications._checks import verify_step

TEMP, CAPACITY = 0, 1  # 单元温度、总热容
CONDUCTANCE = 0  # 面热导


def _rod(initial, dx, k, capacity, dt, steps, *, hot_capacity=None):
    """推进截面为 1 m² 的杆。指定首单元热容时，坐标从恒温中心起算。

    Created by Codex, 2026-12-21
    """
    model = Seepage()
    for i, value in enumerate(initial):
        cell = model.add_cell()
        cell.pos = [(i if hot_capacity else i + 0.5) * dx, 0.0, 0.0]
        cell.set_attr(TEMP, float(value))
        cell.set_attr(CAPACITY, hot_capacity if hot_capacity and not i else capacity * dx)
        if i:
            model.add_face(i - 1, i).set_attr(CONDUCTANCE, k / dx)
    for _ in range(steps):
        result = model.iterate_thermal(dt=dt, ca_t=TEMP, ca_mc=CAPACITY, fa_g=CONDUCTANCE)
        verify_step(result, dt)
    return tfc.get_ca(model, TEMP).copy()
