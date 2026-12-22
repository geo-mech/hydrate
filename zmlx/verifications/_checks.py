"""验证判据与异常处理。所有容差均为相应指标单位下的绝对容差。

Created by Codex, 2026-12-21
"""

import math
import time
import traceback
from dataclasses import dataclass, field


@dataclass
class Case:
    """保留输入及每项判据，便于追溯失败原因。"""

    name: str
    title: str
    inputs: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)
    samples: dict = field(default_factory=dict)
    error: str = ""
    seconds: float = 0.0

    def check(self, label, value, expected, tolerance, unit=""):
        """比较标量，拒绝非有限值和无效容差。

        Created by Codex, 2026-12-21
        """
        value, expected, tolerance = map(float, (value, expected, tolerance))
        diff = abs(value - expected)
        if not all(map(math.isfinite, (value, expected, tolerance, diff))) or tolerance < 0:
            raise ValueError(f"{label} 指标非法 {value=}, {expected=}, {tolerance=}")
        self.checks.append(dict(label=label, value=value, expected=expected, unit=unit,
                                tolerance=tolerance, error=diff, passed=diff <= tolerance))

    def orders(self, errors, target, tolerance):
        """按相邻两级步长减半的误差比计算观测阶。

        Created by Codex, 2026-12-21
        """
        for i, (a, b) in enumerate(zip(errors, errors[1:]), 1):
            self.check(f"第 {i} → {i + 1} 级观测阶", math.log2(a / b), target, tolerance)

    def run(self, solve):
        """收集单个算例的结果，异常或无判据均不能通过。

        Created by Codex, 2026-12-21
        """
        start = time.perf_counter()
        try:
            solve(self)
            if not self.checks:
                raise ValueError("算例未产生任何判据")
        except Exception:
            self.error = traceback.format_exc()
        self.seconds = time.perf_counter() - start
        return self

    @property
    def passed(self):
        """所有判据均通过且无异常时返回真。

        Created by Codex, 2026-12-21
        """
        return bool(self.checks) and not self.error and all(c["passed"] for c in self.checks)


def verify_step(result, dt):
    """固定步长对照不能接受内核缩步，否则两边的物理时刻不同。

    Created by Codex, 2026-12-21
    """
    if result.get("dt_error") or result.get("dt") != dt:
        raise RuntimeError(f"要求步长 {dt} s，内核返回 {result}")
