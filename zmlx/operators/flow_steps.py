"""流动步骤算子：把一步渗流拆成可组合、可替换的无状态步骤。

本模块把 ``zml.dll`` 导出的无状态流动步骤函数（``zmlx.exts._flow_steps``）包装成
算子。每个**步骤算子**只做一件事（补齐相数、物性、压力求解、输运、迎风方向），不保存
跨调用的状态，中间量全部由调用方显式传入传出；**组合算子**把步骤算子按
``Seepage.iterate`` 的顺序搭成完整的一步，负责 CFL 缩步、写回和失败时的状态保留。

**与 FlowOperator 的关系**：:class:`zmlx.operators.flow.FlowOperator` 走的是内核整包路径
``FlowSol.iterate`` → ``flow_sol_ty::iterate_all``；本模块的组合算子只用新导出的原语
在 Python 侧复刻同一条路径。两者推进的是**同一个离散方程**，比较结果时应使用相同的线性求解器及容差
（验证见 ``zmlx/demos/operators/test_flow_step_operators.py``）。新路径是用户显式选择的，
不改变 ``FlowOperator`` / ``tfc`` 的默认行为。

**步骤算子**（均作用于 ``Seepage``，均不修改模型，除非注明）：

* :class:`UniformFluidNumber`：把各 Cell 的流体数组补齐到最大相数。**修改**相布局。
* :class:`FlowProperties`：物性步，返回 :class:`FlowCoefficient`；可给 ``upwind``。
* :class:`PressureSolver`：组装并求解一次压力方程，返回 :class:`PressureSolution`；
  可带惯性项、``p0`` / ``cv`` 覆盖和外部线性求解器。
* :class:`FluidTransport`：默认路径的输运（``transport_fluids``）。**修改**模型。
* :class:`PhaseTransport`：按给定的分相体积输运（``transport_phases``）。**修改**模型。
* :class:`UpwindInit` / :class:`UpwindUpdate` / :class:`PhasePlanner`：implicit_upwind
  路径的三个原语（方向初始化、按势差更新方向、冻结分相通量）。

**组合算子**（返回 :class:`FlowResult`，与 ``FlowOperator`` 相同）：

* :class:`FlowStepOperator`：默认路径的一步（不带 ``implicit_upwind`` 标签的模型）。
* :class:`ImplicitUpwindFlowStepOperator`：implicit_upwind 路径的一步。迎风迭代的外层
  循环、缩步和异常都在这里，C++ 只提供每一步的无状态原语。

**读写状态**（与 ``FlowSol.iterate`` 相同）：读 Cell / Face 的流体、导流、驱动、相渗曲线、
重力和惯性属性；写 Cell 的流体质量与体积、迭代压力属性 ``ca_p``（可选）、Face 的流量
属性 ``fa_q``（惯性分支）和各 Face 的分相体积历史（``face.dv``）。不更新模型的
``time`` / ``step`` / ``dt``，不更新密度、黏度、导流系数和传热。

**步长与失败**：``cfl=None`` 时直接使用 ``dt``；给 ``cfl`` 时按 ``dt *= 0.5 * target / cfl``
缩步重算（默认路径最多 50 次，超过返回 ``accepted=False`` 且模型不变）。implicit_upwind
路径另有耗尽比 ``depletion`` 的约束：``depletion > 1`` 时按 ``min(target, cfl / depletion)``
缩步；无 CFL 控制（``cfl=None``）而 ``depletion > 1`` 时抛 ``RuntimeError``
（``implicit_upwind phase depleted``）；方向迭代超过 32 次不收敛也抛 ``RuntimeError``。
上述耗尽和方向不收敛异常均发生在压力及流量写回之前。输运阶段的异常不保证回滚。

**最短用法**::

    from zmlx.operators.flow_steps import FlowStepOperator

    op = FlowStepOperator(cfl=0.05)
    result = op(model, dt=3600.0)
    if result.accepted:
        t += result.dt

**组合示例**（用自己的相渗透率）::

    model.uniform_fluid_number()
    coef = model.update_flow_properties()
    coef.phase_conductance[:] *= my_kr(...)      # 任意改写
    sol = PressureSolver(solver)(model, dt, coef)
    model.transport_fluids(dt, sol.dv, coef, cell_volume_target=sol.v_next)

Created by ZCode, 2026-12-30
Modified by Codex, 2027-01-01: Match native attribute selection and inertia limits before solving and writing back.
"""

import math
from typing import Any, Optional

from zmlx.exts import Seepage, calc_recommended_dt
from zmlx.exts._flow_steps import (
    FlowCoefficient,
    PressureSolution,
    init_upwind,
    plan_phase_transport,
    solve_pressure,
    transport_fluids,
    transport_phases,
    uniform_fluid_number,
    update_flow_properties,
    update_upwind,
)
from zmlx.operators.flow import FlowResult

__all__ = [
    'UniformFluidNumber', 'FlowProperties', 'PressureSolver', 'FluidTransport',
    'PhaseTransport', 'UpwindInit', 'UpwindUpdate', 'PhasePlanner',
    'FlowStepOperator', 'ImplicitUpwindFlowStepOperator',
]

# The constants of flow_sol_ty::iterate_all.
_MAX_REDUCTIONS = 50
_MAX_UPWIND_ITERATIONS = 32


def _check_model(model) -> Seepage:
    if not isinstance(model, Seepage):
        raise TypeError(f'model 必须是 Seepage，实际为 {type(model).__name__}')
    return model


def _check_dt(dt) -> float:
    if isinstance(dt, bool) or not isinstance(dt, (int, float)):
        raise TypeError(f'dt 必须是实数，实际为 {type(dt).__name__}')
    dt = float(dt)
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError(f'dt 必须是有限正数，实际为 {dt!r}')
    return dt


def _check_cfl(cfl) -> Optional[float]:
    if cfl is None:
        return None
    if isinstance(cfl, bool) or not isinstance(cfl, (int, float)):
        raise TypeError(f'cfl 必须是实数或 None，实际为 {type(cfl).__name__}')
    cfl = float(cfl)
    if not math.isfinite(cfl) or cfl <= 0:
        raise ValueError(f'cfl 必须是有限正数，实际为 {cfl!r}')
    return cfl


def _attr_enabled(key) -> bool:
    """Keep disabled IDs away from bulk writers where negative IDs select geometry.

    Created by Codex, 2027-01-01
    """
    return isinstance(key, str) or (key is not None and 0 <= key < 1000)


def _face_attr(model, key, default) -> Any:
    """Modified by Codex, 2027-01-01: Apply the native missing-value fallback per face."""
    import numpy as np
    return np.array([f.get_attr(key, default) for f in model.faces], dtype=np.float64)


# ---------------------------------------------------------------------------
# 步骤算子
# ---------------------------------------------------------------------------

class UniformFluidNumber:
    """把各 Cell 的流体数组补齐到最大相数，返回相数。一步流动中唯一改变相布局的步骤。"""

    def __call__(self, model: Seepage) -> int:
        return uniform_fluid_number(_check_model(model))


class FlowProperties:
    """物性步：返回步初体积、各相导流与驱动势（:class:`FlowCoefficient`）。只读模型。

    不给 ``upwind`` 时，各相的上游取 Face 上一步分相体积的符号——必须在 Face 的 dv
    被清空之前调用。给出 ``upwind``（-1 / 0 / 1）时按给定方向取上游，相渗不设下限。
    """

    def __call__(self, model: Seepage, *, upwind=None) -> FlowCoefficient:
        return update_flow_properties(_check_model(model), upwind=upwind)


class PressureSolver:
    """压力步：组装并求解一次压力方程。只读模型，不缩步。

    Args:
        solver: 线性求解器（有 ``fn`` / ``ctx``），``None`` 时用内置共轭梯度法（容差 1e-12）。
    """

    def __init__(self, solver: Optional[Any] = None):
        self.solver = solver

    def __call__(self, model: Seepage, dt: float, coef: FlowCoefficient, *,
                 inertia: Optional[dict] = None, p0=None, cv=None) -> PressureSolution:
        # The module-level solve_pressure has no default for conductance; the
        # coefficients of the step carry it (same as Seepage.solve_pressure).
        kw = dict(coef=coef, conductance=coef.face_conductance, solver=self.solver)
        if inertia is not None:
            kw.update(area=inertia['area'], rate=inertia['rate'], inertia=inertia['inertia'])
        if p0 is not None:
            kw.update(p0=p0, cv=cv)
        return solve_pressure(_check_model(model), _check_dt(dt), **kw)


class FluidTransport:
    """默认路径的输运：按带符号的 Face 总体积搬运各相，再做可选的重力分异。修改模型。"""

    def __call__(self, model: Seepage, dt: float, face_dv, coef: FlowCoefficient, *,
                 cell_volume_target=None, exchange: bool = True) -> dict:
        return transport_fluids(_check_model(model), _check_dt(dt), face_dv, coef,
                                cell_volume_target=cell_volume_target, exchange=exchange)


class PhaseTransport:
    """按给定的带符号分相体积搬运流体（各相可反向流动）。修改模型。"""

    def __call__(self, model: Seepage, volumes, *, strict: bool = True) -> int:
        return transport_phases(_check_model(model), volumes, strict=strict)


class UpwindInit:
    """implicit_upwind 路径：各 (face, phase) 的初始方向。只读模型。"""

    def __call__(self, model: Seepage, coef: FlowCoefficient):
        return init_upwind(_check_model(model), coef)


class UpwindUpdate:
    """implicit_upwind 路径：按解出的相势差更新方向，返回 ``(next, changed)``。只读模型。"""

    def __call__(self, model: Seepage, coef: FlowCoefficient, sol: PressureSolution, dt: float, *,
                 has_inertia: bool, upwind):
        return update_upwind(_check_model(model), coef, sol, _check_dt(dt),
                             has_inertia=has_inertia, upwind=upwind)


class PhasePlanner:
    """implicit_upwind 路径：冻结分相通量，返回 ``(volumes, depletion, cfl)``。只读模型。"""

    def __call__(self, model: Seepage, coef: FlowCoefficient, sol: PressureSolution, dt: float, *,
                 has_inertia: bool):
        return plan_phase_transport(_check_model(model), coef, sol, _check_dt(dt),
                                    has_inertia=has_inertia)


# ---------------------------------------------------------------------------
# 组合算子
# ---------------------------------------------------------------------------

def _inertia_arrays(model, fa_s, fa_q, fa_k) -> Optional[dict]:
    """与 ``flow_attr_ids_ty::dynamic()`` 相同的判定：三个属性 ID 都有效才有惯性。

    Modified by Codex, 2027-01-01: Mirror flow_state.h bounds and defaults for every face.
    """
    if not all(_attr_enabled(key) for key in (fa_s, fa_q, fa_k)):
        return None
    import numpy as np
    area = _face_attr(model, fa_s, 1e10)
    rate = _face_attr(model, fa_q, 0.0)
    inertia = _face_attr(model, fa_k, 1e-30)
    return dict(area=np.clip(area, 1e-10, 1e10),
                rate=np.where(np.abs(rate) < 1e10, rate, 0.0),
                inertia=np.where(inertia > 1e30, 1e-30, np.maximum(inertia, 1e-30)))


def _write_back(model, sol: PressureSolution, dt: float, *, ca_p, inertia) -> None:
    """写回压力（可选）与 Face 流量（惯性分支），顺序与 ``iterate_all`` 相同。

    Modified by Codex, 2027-01-01: Skip disabled pressure IDs to preserve cell coordinates and pores.
    """
    if _attr_enabled(ca_p):
        model.cells_read(index=ca_p, pointer=sol.fp)
    if inertia is not None:
        model.faces_read(index=inertia['fa_q'], pointer=sol.dv / max(1.0e-50, dt))


def _reduce(dt: float, cfl: float, target: float) -> float:
    """``flow_step_report_ty::reduce_dt``：``dt *= 0.5 * target / cfl``。"""
    return dt * (target / cfl * 0.5)


class FlowStepOperator:
    """默认路径的一步：物性 → 压力（含 CFL 缩步）→ 写回 → 输运。

    与 ``FlowOperator`` 推进同一个离散方程，参数和返回值相同；模型带
    ``implicit_upwind`` 标签时**不**走迎风迭代（那是
    :class:`ImplicitUpwindFlowStepOperator` 的职责）。

    Args:
        cfl: 目标 CFL 数；``None`` 时直接使用 ``dt``。
        solver: 线性求解器；``None`` 时用内置共轭梯度法。

    Created by ZCode, 2026-12-30
    """

    def __init__(self, *, cfl: Optional[float] = None, solver: Optional[Any] = None):
        self.cfl = _check_cfl(cfl)
        self.solver = solver
        self._pressure = PressureSolver(solver)
        self._transport = FluidTransport()

    def __call__(self, model: Seepage, dt: float, *, fa_s=None, fa_q=None, fa_k=None,
                 ca_p=None) -> FlowResult:
        """Modified by Codex, 2027-01-01: Ignore unused transport counts and return the step result."""
        dt = _check_dt(dt)
        _check_model(model)
        target = self.cfl if self.cfl is not None else 1.0e30
        uniform_fluid_number(model)
        coef = update_flow_properties(model)
        inertia = _inertia_arrays(model, fa_s, fa_q, fa_k)
        if inertia is not None:
            inertia['fa_q'] = fa_q
        reductions = 0
        while True:
            sol = self._pressure(model, dt, coef, inertia=inertia)
            if sol.dv_rela <= target:
                break
            if reductions >= _MAX_REDUCTIONS:
                return FlowResult(accepted=False, cfl=sol.dv_rela,
                                  dt_modify_times=reductions)
            dt = _reduce(dt, sol.dv_rela, target)
            reductions += 1
        _write_back(model, sol, dt, ca_p=ca_p, inertia=inertia)
        self._transport(model, dt, sol.dv, coef, cell_volume_target=sol.v_next)
        return _accepted_result(dt, sol.dv_rela, reductions, self.cfl)


class ImplicitUpwindFlowStepOperator:
    """implicit_upwind 路径的一步：方向初始化 → 迭代（物性 → 压力 → 更新方向）
    → 缩步 → 分相输运。

    迎风迭代的外层循环、耗尽比缩步和异常都在这里；C++ 只提供每一步的无状态原语。
    模型带 ``implicit_upwind`` 标签时 ``FlowSol.iterate`` 走的就是这条路径。
    比较结果时请保持线性求解器及容差一致。

    Raises:
        RuntimeError: 方向迭代超过 32 次不收敛；或无 CFL 控制而某相流出超过存量。

    Created by ZCode, 2026-12-30
    Modified by Codex, 2027-01-01: Qualify comparisons between different pressure solver settings.
    """

    _MAX_UPWIND = 32

    def __init__(self, *, cfl: Optional[float] = None, solver: Optional[Any] = None):
        self.cfl = _check_cfl(cfl)
        self.solver = solver
        self._pressure = PressureSolver(solver)
        self._transport = PhaseTransport()
        self._init = UpwindInit()
        self._update = UpwindUpdate()
        self._plan = PhasePlanner()

    def __call__(self, model: Seepage, dt: float, *, fa_s=None, fa_q=None, fa_k=None,
                 ca_p=None) -> FlowResult:
        """Modified by Codex, 2027-01-01: Ignore unused transport counts and return the step result."""
        dt = _check_dt(dt)
        _check_model(model)
        target = self.cfl if self.cfl is not None else 1.0e30
        uniform_fluid_number(model)
        # 步初体积：与 iterate_all 的 update_nodes_fv 相同（在 prepare_transport 之前）。
        coef0 = update_flow_properties(model)
        upwind = self._init(model, coef0)
        inertia = _inertia_arrays(model, fa_s, fa_q, fa_k)
        if inertia is not None:
            inertia['fa_q'] = fa_q
        upwind_iter = 0
        reductions = 0
        while True:
            coef = update_flow_properties(model, upwind=upwind)
            # The upwind path takes one solve per outer iteration: the inner CFL
            # retry of iterate_all is skipped here (report.cfl = get_dv_rela()).
            sol = self._pressure(model, dt, coef, inertia=inertia)
            cfl = sol.dv_rela
            next_dir, changed = self._update(model, coef, sol, dt,
                                             has_inertia=inertia is not None, upwind=upwind)
            if not changed:
                volumes, depletion, phase_cfl = self._plan(model, coef, sol, dt,
                                                           has_inertia=inertia is not None)
                cfl = max(cfl, phase_cfl)
                if depletion <= 1 and cfl <= target:
                    break
                if reductions >= _MAX_REDUCTIONS:
                    return FlowResult(accepted=False, cfl=cfl, dt_modify_times=reductions)
                if target >= 1.0e30 and depletion > 1:
                    raise RuntimeError('implicit_upwind phase depleted: reduce dt or enable CFL control')
                limit = min(target, cfl / depletion) if depletion > 1 else target
                dt = _reduce(dt, cfl, limit)
                reductions += 1
                upwind_iter = 0
                continue
            upwind_iter += 1
            if upwind_iter >= self._MAX_UPWIND:
                raise RuntimeError('implicit_upwind did not converge')
            upwind = next_dir
        _write_back(model, sol, dt, ca_p=ca_p, inertia=inertia)
        # The kernel's transport_phases truncates at the available volume; the
        # depletion check above has already rejected or reduced the step.
        self._transport(model, volumes, strict=False)
        return _accepted_result(dt, cfl, reductions, self.cfl)


def _accepted_result(dt, cfl, reductions, target_cfl) -> FlowResult:
    """与 ``FlowOperator`` 相同的返回：接受时给出实际步长、CFL、缩步次数和建议步长。"""
    suggested = None
    if target_cfl is not None and 0 < target_cfl < 1.0e3:
        suggested = calc_recommended_dt(prev_dt=dt, prev_cfl=cfl, target_cfl=target_cfl)
    return FlowResult(
        accepted=True, dt=dt, cfl=cfl, dt_modify_times=reductions, suggested_dt=suggested,
    )
