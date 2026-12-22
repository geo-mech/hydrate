"""渗流算子：单步推进 ``Seepage`` 的压力场与相质量输运。

本模块把 :meth:`zmlx.exts.Seepage.FlowSol.iterate` 包装成一个可单独调用的算子。
它读取模型当前的导流系数、相对渗透率曲线、流体密度/粘度和重力等条件，
推进一个流动步。单相、多相、重力和惯性分支都由同一个 ``FlowSol`` 内核处理。

**不负责的事**：不更新密度/粘度（给 ``tfc._fluid.iterate``），不更新导流系数
（给 ``tfc._cond.iterate``），不推进传热、扩散、毛管力、反应或源汇，也不修改
模型的 ``time``、``step``、``dt`` 或 ``dt_next``。调用者负责时间和步数的记账，
以及算子组合时避免重复计算同一物理过程。

**读写状态**：

* 读：``Cell`` / ``FluData`` 当前的流体质量、体积、密度、粘度；``Face`` 的
  ``cond``、``dr``、``ikr``、``area``、``length``；惯性分支还读 ``rate``、
  ``inertia``；以及模型的 ``gravity`` 和已注册的相渗曲线。
* 写：流动求解更新 ``Cell`` / ``FluData`` 的质量和体积，并把迭代压力写入
  Cell 的自定义属性 ``pre``（不是按孔隙弹性算出的原生 ``cell.pre``）；
  惯性分支还会把新的体积流量写回 Face 的 ``rate``。
* 首次调用会沿用 ``tfc.iterate_flow`` 的默认约定注册 ``pre`` 键。

**步长与失败**：``cfl=None`` 时直接使用传入的 ``dt``；给 ``cfl`` 时内核会按
目标 CFL 缩步，实际采用的步长见返回值的 ``dt``。若内核报告 ``dt_error``，
``FlowResult.accepted`` 为 ``False``，此时按内核的承诺模型状态保持调用前，
本算子返回的 ``dt`` 为 ``None``，调用者不得推进时间。若传入非法 ``dt`` 或
``cfl``，在调用内核前抛出 ``TypeError`` / ``ValueError``。

**与 tfc 的关系**：使用与 ``tfc.iterate_flow`` 相同的 ``FlowSol.iterate``
和默认属性键（``area`` / ``rate`` / ``inertia`` / ``pre``）；在 ``cfl``
传参一致时推进的是同一个离散方程。但本算子不读取 tfc 的 ``disable_flow`` /
``check_dt`` / ``recommend_dt`` 标签，也不读写 ``model.temps['flow_opt']``、
``flow_real_dt``、``dt_next`` 等 tfc 流水线账簿。建议给下一步的步长由
``FlowResult.suggested_dt`` 显式返回，由调用者决定是否采用。

**最短用法**::

    from zmlx.operators.flow import FlowOperator

    op = FlowOperator(cfl=0.05)      # cfl=None：直接使用给定 dt，不做 CFL 检查
    result = op(model, dt=3600.0)
    if result.accepted:
        t += result.dt               # 实际接受步长可能因 CFL 小于请求值
        dt = result.suggested_dt or dt

**数值验证**：``zmlx/demos/operators/flow.py``（当前为独立测试脚本，不带
demo 描述标记）可复算单步对照和 CFL 受控推进，运行
``python zmlx/demos/operators/flow.py --no-gui``。最近一次结果：两相水/油柱
单步与 ``tfc.iterate_flow`` 的 ``max|Δpre| = 0 Pa``、``max|Δmass| = 0 kg``；
``cfl=0.05`` 首步由 43200 s 缩步 3 次至 4928.22 s，四步总质量相对漂移
3.79e-16。另抽查重力与惯性分支，单步逐位一致。

Created by DeepSeek, 2026-12-22
"""

import math
from dataclasses import dataclass
from numbers import Real
from typing import Any, Optional

from zmlx.exts import Seepage, calc_recommended_dt

__all__ = ['FlowOperator', 'FlowResult']


@dataclass(frozen=True)
class FlowResult:
    """一次渗流算子调用的结果（不含 tfc 流水线的账簿字段）。

    Attributes:
        accepted: 是否接受了这一步。为 ``False`` 时模型状态保持调用前。
        dt: 内核实际接受的步长 [s]；步被拒绝时为 ``None``。
        cfl: 内核报告的 CFL 数（无量纲）；报告未给出时为 ``None``。
        dt_modify_times: 内核为满足 CFL 目标而缩步的次数。
        suggested_dt: 下一步的建议步长 [s]；仅在显式给出 ``cfl`` 且本步被
            接受时计算，否则为 ``None``。调用者自行决定是否采用。

    Created by DeepSeek, 2026-12-22
    """

    accepted: bool
    dt: Optional[float] = None
    cfl: Optional[float] = None
    dt_modify_times: int = 0
    suggested_dt: Optional[float] = None


class FlowOperator:
    """渗流算子：对 ``Seepage`` 推进一个流动步（压力场 + 相质量输运）。

    本算子不持有模型状态，可以在多个模型上复用。实际求解由
    ``model.get_flow_sol().iterate(...)`` 完成，因此同一个模型（同一个
    ``FlowSol``）不能并发调用；改过网格/连通关系后，请先
    ``model.get_flow_sol().reset()``（与直接使用 ``FlowSol`` 的约定相同）。

    Args:
        cfl: 目标 CFL 数（无量纲），须为有限正数。``None``（默认）表示不检查
            CFL，直接使用传入的 ``dt``。给出时内核可能缩短步长并在
            ``FlowResult.dt`` 中返回实际接受的步长；此时还会给出
            ``suggested_dt``。
        solver: 可选的线性求解器实例；``None`` 时使用 ``FlowSol`` 自己缓存的
            默认求解器。

    Raises:
        TypeError: ``cfl`` 不是实数。
        ValueError: ``cfl`` 不是有限正数。

    Created by DeepSeek, 2026-12-22
    """

    def __init__(self, *, cfl: Optional[float] = None, solver: Optional[Any] = None):
        if cfl is not None:
            if isinstance(cfl, bool) or not isinstance(cfl, Real):
                raise TypeError(f'cfl 必须是实数或 None，实际为 {type(cfl).__name__}')
            cfl = float(cfl)
            if not math.isfinite(cfl) or cfl <= 0:
                raise ValueError(f'cfl 必须是有限正数，实际为 {cfl!r}')
        self.cfl = cfl
        self.solver = solver

    def __call__(self, model: Seepage, dt: float) -> FlowResult:
        """推进一个渗流步。

        Args:
            model: 目标 ``Seepage`` 模型。调用者应保证流动所需的导流、物性、
                相渗等字段已准备好；本算子不会替调用者刷新它们。
            dt: 拟用步长 [s]，须为有限正实数。若设置了 ``cfl``，内核可能改用
                更小的步长，应以返回值 ``FlowResult.dt`` 记账。

        Returns:
            FlowResult: 包含是否接受、实际步长、CFL、缩步次数和可选建议步长。

        Raises:
            TypeError: ``model`` 不是 ``Seepage``，或 ``dt`` 不是实数。
            ValueError: ``dt`` 不是有限正数。
            RuntimeError: 内核返回了非预期的报告。

        Created by DeepSeek, 2026-12-22
        """
        if not isinstance(model, Seepage):
            raise TypeError(f'model 必须是 Seepage，实际为 {type(model).__name__}')
        if isinstance(dt, bool) or not isinstance(dt, Real):
            raise TypeError(f'dt 必须是实数，实际为 {type(dt).__name__}')
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError(f'dt 必须是有限正数，实际为 {dt!r}')

        report = model.get_flow_sol().iterate(
            model,
            dt=dt,
            fa_s=model.get_face_key('area'),
            fa_q=model.get_face_key('rate'),
            fa_k=model.get_face_key('inertia'),
            ca_p=model.reg_cell_key('pre'),
            cfl=self.cfl,
            solver=self.solver,
        )
        if not isinstance(report, dict):
            raise RuntimeError(f'FlowSol.iterate 返回了非预期报告：{type(report).__name__}')

        accepted = not report.get('dt_error')
        cfl = report.get('cfl')
        cfl = None if cfl is None else float(cfl)
        dt_modify_times = int(report.get('dt_modify_times') or 0)
        if not accepted:
            return FlowResult(accepted=False, cfl=cfl, dt_modify_times=dt_modify_times)

        actual_dt = report.get('dt')
        if actual_dt is None:
            raise RuntimeError('FlowSol.iterate 报告缺少 dt')
        actual_dt = float(actual_dt)

        suggested_dt = None
        if self.cfl is not None and 0 < self.cfl < 1.0e3 and cfl is not None:
            suggested_dt = calc_recommended_dt(prev_dt=actual_dt, prev_cfl=cfl, target_cfl=self.cfl)
        return FlowResult(
            accepted=True,
            dt=actual_dt,
            cfl=cfl,
            dt_modify_times=dt_modify_times,
            suggested_dt=suggested_dt,
        )
