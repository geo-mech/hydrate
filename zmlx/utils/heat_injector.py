"""热量注入器，支持恒定功率与恒定温度两种注入模式.

Modified by Claude, 2026-08-12
Modified by Codex, 2026-12-21: 两种注热模式共用热容检查，拒绝无效热容。
"""

import math

from zmlx.algs import get_velocity_after_slowdown_by_viscosity


class HeatInjector:
    """热量注入器。

    对指定 Cell 注入热量，支持两种模式：
    - 恒定功率：按功率直接提升温度（``power * dt / (mc)``）。
    - 恒定温度：按传热系数向目标温度靠拢（带粘性减速）。
    当 ``power`` 不为 None 且大于 0 时优先使用恒定功率模式。
    """

    def __init__(self, cell, ca_mc, ca_t, power=None, temp=None, cond=None):
        """初始化热注入器。

        Args:
            cell: 目标 Cell 对象（支持 ``get_attr`` / ``set_attr``）。
            ca_mc: 热容属性 ID（``mc`` = 质量 × 比热，单位 J/K）。
            ca_t: 温度属性 ID。
            power: 恒定注入功率 [W]（None 表示不使用恒定功率模式）。
            temp: 恒定目标温度 [K]（仅恒定温度模式使用）。
            cond: 传热系数（仅恒定温度模式使用）。

        Modified by Codex, 2026-12-21: 明确 ca_mc 指向总热容及其单位。
        """
        self.cell = cell
        self.ca_mc = ca_mc
        self.ca_t = ca_t
        self.power = power
        self.temp = temp
        self.cond = cond

    def work(self, dt):
        """执行指定时间的热量注入。

        Args:
            dt: 工作时间 [s]（<= 0 时直接返回）。

        工作流程：
            1. 若 ``power`` 大于 0，执行恒定功率注入。
            2. 否则若 ``temp`` 和 ``cond`` 均有效且 ``cond > 0``，
               执行恒定温度注入（向目标温度靠拢）。

        Raises:
            ValueError: 已启用注热，但单元热容缺失、非有限或不大于零。

        Modified by Codex, 2026-12-21: 在写入温度前校验热容，保留功率优先和空操作语义。
        """
        if dt <= 0:
            return

        use_power = self.power is not None and self.power > 0
        if not use_power and not (self.temp is not None and self.cond is not None and self.cond > 0):
            return

        mc = self.cell.get_attr(self.ca_mc)
        if mc is None or not math.isfinite(mc) or mc <= 0:
            raise ValueError(f'HeatInjector 需要有限正热容 (J/K)，ca_mc={self.ca_mc!r}，mc={mc!r}')
        t0 = self.cell.get_attr(self.ca_t)
        if use_power:
            t1 = t0 + self.power * dt / mc
        else:
            v0 = t0 - self.temp
            a0 = v0 * self.cond / mc
            t1 = self.temp + get_velocity_after_slowdown_by_viscosity(v0, a0, dt)
        self.cell.set_attr(self.ca_t, t1)
