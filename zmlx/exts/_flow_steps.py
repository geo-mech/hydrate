"""作用于 Seepage 模型的无状态流动步骤：相数补齐、物性、压力求解与输运。

每个函数都直接作用在 :class:`Seepage` 模型上：系数由调用方传入，结果由调用方持有，
函数自身不保存跨调用的状态，也不改变时间步长。默认路径（``iterate``）的一步可以由它们
组合而成::

    model.uniform_fluid_number()
    coef = model.update_flow_properties()      # 须在 Face 的上一步 dv 被清空之前
    sol = model.solve_pressure(dt, coef=coef)  # 用 sol.dv_rela 自行判断是否缩步重算
    model.cells_read(index=ca_p, pointer=sol.fp)            # 可选：写回压力
    model.faces_read(index=fa_q, pointer=sol.dv / dt)       # 可选：惯性项用的流量
    model.transport_fluids(dt, sol.dv, coef, cell_volume_target=sol.v_next)

符号约定：Face 的体积流量以从第 0 个 Cell 流向第 1 个为正；相数组按 ``(face_number,
fluid_n)`` 排列。``iterate`` 等原有接口保留不变。写回模型用 ``cells_read`` /
``faces_read``（它们以缓冲区为视角命名，``*_write`` 是从模型导出）。

需要包含 ``seepage_solve_pressure`` 等五个导出的内核（2026-12-30 之后的 ``zml.dll`` /
``zml.so``）；旧内核上这些函数抛 ``RuntimeError``。

implicit_upwind 路径的三个原语（:func:`init_upwind`、:func:`update_upwind`、
:func:`plan_phase_transport`）也在这里；迎风迭代的外层循环、缩步和异常由
``zmlx.operators.flow_steps`` 中的算子负责。

Created by ZCode, 2026-12-30: 随内核的无状态流动步骤函数新增。
Modified by ZCode, 2026-12-30: 补 implicit_upwind 路径的三个原语。
Modified by Codex, 2027-01-01: Document the actual initial upwind tie rule.
"""

import math
from ctypes import POINTER, byref, c_bool, c_double, c_int, c_int8, c_size_t, c_void_p
from dataclasses import dataclass
from numbers import Real
from typing import Any, Optional

from zmlx.exts._dll import core
from zmlx.exts._lic import web_license
from zmlx.exts._sol import FuncSol
from zmlx.exts._utils import const_f64_ptr, f64_ptr, np

_FEATURE = 'flow'
_KERNEL_HINT = '当前内核不支持 {name}，请更新 zml.dll 或 zml.so'

# 旧内核缺少新导出时不声明，调用时再给出明确的提示。
if core.has_dll() and hasattr(core.dll, 'seepage_solve_pressure'):
    core.use(c_size_t, 'seepage_uniform_fluid_number', c_void_p)
    core.use(c_int, 'seepage_update_flow_properties', c_void_p, POINTER(c_int8),
             c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p)
    core.use(c_int, 'seepage_solve_pressure', c_void_p, c_double,
             c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p,
             FuncSol, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p)
    core.use(c_int, 'seepage_transport_fluids', c_void_p, c_double,
             c_void_p, c_void_p, c_void_p, c_void_p, c_void_p, c_void_p,
             c_size_t, c_bool, c_void_p)
    core.use(c_size_t, 'seepage_transport_phases', c_void_p, c_void_p, c_size_t, c_bool)
    core.use(c_int, 'seepage_init_upwind', c_void_p, c_void_p, c_size_t, c_void_p)
    core.use(c_int, 'seepage_update_upwind', c_void_p, c_void_p, c_void_p, c_void_p, c_void_p,
             c_size_t, c_void_p, c_void_p, c_double, c_bool, c_void_p, c_void_p, c_void_p)
    core.use(c_int, 'seepage_plan_phase_transport', c_void_p, c_void_p, c_void_p, c_void_p,
             c_void_p, c_void_p, c_size_t, c_void_p, c_void_p, c_double, c_bool,
             c_void_p, c_void_p, c_void_p)


@dataclass(frozen=True)
class FlowCoefficient:
    """一步流动的系数（:func:`update_flow_properties` 的返回值）。

    数组可以就地修改后再传给下一步（例如替换相渗透率或驱动势）。

    Args:
        fluid_n (int): 相数。
        cell_volume (ndarray): ``(cell_number,)`` 步初各 Cell 的流体体积。
        face_conductance (ndarray): ``(face_number,)`` 各 Face 的总导流。
        phase_conductance (ndarray): ``(face_number, fluid_n)`` 各相导流 cond / vis * kr。
        phase_conductance_unit_kr (ndarray): ``(face_number, fluid_n)`` cond / vis。
        face_drive (ndarray): ``(face_number,)`` 按导流加权的重力驱动 + face.dr。
        phase_drive (ndarray): ``(face_number, fluid_n)`` 各相的重力驱动 + face.dr。
    """
    fluid_n: int
    cell_volume: Any
    face_conductance: Any
    phase_conductance: Any
    phase_conductance_unit_kr: Any
    face_drive: Any
    phase_drive: Any


@dataclass(frozen=True)
class PressureSolution:
    """一次压力求解的结果（:func:`solve_pressure` 的返回值）。

    Args:
        fp (ndarray): ``(cell_number,)`` 解出的流体压力。
        dv (ndarray): ``(face_number,)`` 一步内各 Face 流过的体积，带符号。
        v_next (ndarray): ``(cell_number,)`` 由各面通量回算的下一步 Cell 体积。
        dv_rela (float): ``max |dv| / 上游 Cell 的步初体积``，即这一步的 CFL 数。
    """
    fp: Any
    dv: Any
    v_next: Any
    dv_rela: float


def _numpy():
    if np is None:
        raise RuntimeError('流动步骤函数需要 numpy')
    return np


def _check_model(model):
    # 延迟导入：_seepage 通过本模块给 Seepage 加转发方法。
    from zmlx.exts._seepage import Seepage
    if not isinstance(model, Seepage):
        raise TypeError('model 必须是 Seepage')
    return model


def _check_dt(dt) -> float:
    if isinstance(dt, bool) or not isinstance(dt, Real):
        raise TypeError('dt 必须是实数')
    dt = float(dt)
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError('dt 必须是有限正数')
    return dt


def _require(name: str):
    fn = getattr(core, name, None)
    if fn is None or core.is_null_func(name):
        raise RuntimeError(_KERNEL_HINT.format(name=name))
    return fn


def _phase_count(model) -> int:
    if model.cell_number == 0:
        return 0
    return int(model.get_cell(0).fluid_number)


def _check_shape(a, name: str, shape) -> None:
    if a.shape != shape:
        raise ValueError(f'{name} 的形状应为 {shape}，实际为 {a.shape}')


def _check_finite(a, name: str) -> None:
    if not _numpy().isfinite(a).all():
        raise ValueError(f'{name} 必须全部为有限值')


def _as_f64(arr, name: str, size: int):
    """一维 float64 连续数组，长度为 size，全部有限。"""
    numpy = _numpy()
    a = numpy.asarray(arr)
    if a.ndim != 1 or a.dtype.kind not in 'iuf':
        raise ValueError(f'{name} 必须是一维实数数组')
    a = numpy.require(a, dtype=numpy.float64, requirements=['C', 'A'])
    _check_shape(a, name, (size,))
    _check_finite(a, name)
    return a


def _as_phases(arr, name: str, face_n: int, fluid_n: int):
    """``(face_number, fluid_n)`` 或其展开形式，float64 连续，全部有限。"""
    numpy = _numpy()
    a = numpy.asarray(arr)
    if a.ndim == 1 and a.shape[0] == face_n * fluid_n:
        a = a.reshape(face_n, fluid_n)
    elif a.ndim != 2:
        raise ValueError(f'{name} 必须是形状为 ({face_n}, {fluid_n}) 的数组')
    a = numpy.require(a, dtype=numpy.float64, requirements=['C', 'A'])
    _check_shape(a, name, (face_n, fluid_n))
    _check_finite(a, name)
    return a


def _as_direction(arr, name: str, face_n: int, fluid_n: int):
    """``(face_number, fluid_n)`` 的 int8 连续数组，取值 -1 / 0 / 1。"""
    numpy = _numpy()
    a = numpy.asarray(arr)
    if a.ndim == 1 and a.shape[0] == face_n * fluid_n:
        a = a.reshape(face_n, fluid_n)
    _check_shape(a, name, (face_n, fluid_n))
    if not numpy.isin(a, (-1, 0, 1)).all():
        raise ValueError(f'{name} 只能取 -1、0、1')
    return numpy.require(a, dtype=numpy.int8, requirements=['C', 'A'])


def _check_coef(coef, model) -> FlowCoefficient:
    if not isinstance(coef, FlowCoefficient):
        raise TypeError('coef 必须是 update_flow_properties 返回的 FlowCoefficient')
    n, m = model.cell_number, model.face_number
    k = coef.fluid_n
    _check_shape(coef.cell_volume, 'coef.cell_volume', (n,))
    _check_shape(coef.face_conductance, 'coef.face_conductance', (m,))
    _check_shape(coef.face_drive, 'coef.face_drive', (m,))
    _check_shape(coef.phase_conductance, 'coef.phase_conductance', (m, k))
    _check_shape(coef.phase_conductance_unit_kr, 'coef.phase_conductance_unit_kr', (m, k))
    _check_shape(coef.phase_drive, 'coef.phase_drive', (m, k))
    return coef


def _ptr(a):
    return None if a is None else const_f64_ptr(a)


def uniform_fluid_number(model) -> int:
    """把各 Cell 的流体数组补齐到最大相数，返回相数。

    一步流动中唯一改变相布局的步骤；:func:`update_flow_properties` 要求各 Cell 相数相同。

    Args:
        model (Seepage): 模型。

    Returns:
        int: 补齐后的相数。
    """
    model = _check_model(model)
    web_license.check_once(feature=_FEATURE)
    return int(_require('seepage_uniform_fluid_number')(model.handle))


def update_flow_properties(model, *, upwind=None) -> FlowCoefficient:
    """计算一步流动的系数：步初体积、各相导流与驱动势。只读模型。

    不给 ``upwind`` 时，各相的上游 Cell 取自 Face 上一步分相体积的符号，静止的 Face 取
    两端平均——因此必须在 Face 的上一步 dv 被清空之前调用。给出 ``upwind`` 时按给定方向
    取上游（+1：第 0 个 Cell；-1：第 1 个；0：平均），此时相渗透率不设下限，不存在的相
    导流为零。

    Args:
        model (Seepage): 各 Cell 相数相同的模型（见 :func:`uniform_fluid_number`）。
        upwind (ndarray, optional): ``(face_number, fluid_n)`` 或其展开形式，取值 -1 / 0 / 1。

    Returns:
        FlowCoefficient: 系数数组，形状见该类的说明。

    Raises:
        TypeError: ``model`` 不是 ``Seepage``。
        ValueError: ``upwind`` 的形状或取值不对。
        RuntimeError: 内核缺少该导出，或内核内部失败。
    """
    model = _check_model(model)
    numpy = _numpy()
    web_license.check_once(feature=_FEATURE)
    n, m = model.cell_number, model.face_number
    k = _phase_count(model)
    if n == 0 or k == 0:
        raise ValueError('模型没有 Cell 或流体')
    upwind_ptr = None
    if upwind is not None:
        u = numpy.asarray(upwind)
        if u.ndim == 1 and u.shape[0] == m * k:
            u = u.reshape(m, k)
        _check_shape(u, 'upwind', (m, k))
        if not numpy.isin(u, (-1, 0, 1)).all():
            raise ValueError('upwind 只能取 -1、0、1')
        u = numpy.require(u, dtype=numpy.int8, requirements=['C', 'A'])
        upwind_ptr = u.ctypes.data_as(POINTER(c_int8))
    cell_volume, face_g, face_dr = numpy.empty(n), numpy.empty(m), numpy.empty(m)
    phase_g, phase_g1, phase_dr = (numpy.empty((m, k)) for _ in range(3))
    fluid_n = int(_require('seepage_update_flow_properties')(
        model.handle, upwind_ptr, f64_ptr(cell_volume), f64_ptr(face_g), f64_ptr(phase_g),
        f64_ptr(phase_g1), f64_ptr(face_dr), f64_ptr(phase_dr)))
    if fluid_n != k:
        raise RuntimeError(f'内核返回的相数 {fluid_n} 与模型的 {k} 不一致')
    return FlowCoefficient(k, cell_volume, face_g, phase_g, phase_g1, face_dr, phase_dr)


def solve_pressure(model, dt: float, *, conductance, drive=None, volume=None,
                   area=None, rate=None, inertia=None, p0=None, cv=None,
                   coef: Optional[FlowCoefficient] = None,
                   solver: Optional[Any] = None) -> PressureSolution:
    """组装并求解一次压力方程，返回压力、各 Face 体积和 CFL 数。不改模型、不缩步。

    对每个 Cell，一步内各 Face 的净流入体积等于压缩性给出的体积增量；静态面律为
    ``dv = g * dt * (p_first - p_second + drive)``，给出 ``area`` / ``rate`` / ``inertia``
    时用带惯性的面律（``k`` 不在 (1e-20, 1e20) 内的 Face 自动按静态律）。``p(V)`` 缺省取
    各 Cell 孔隙关系的割线；给出 ``p0`` / ``cv`` 时为 ``p0 + (V - volume) / cv``。

    Args:
        model (Seepage): 模型（只读）。
        dt (float): 时间步长，有限正数。
        conductance (ndarray): ``(face_number,)`` 各 Face 的总导流。必需——``face.cond``
            不含黏度与相对渗透率，不能当缺省。
        drive (ndarray, optional): ``(face_number,)`` 加在 ``(p_first - p_second)`` 上的
            驱动压差。``None`` 时取各 Face 的 ``dr``；多相带重力时应传物性步骤给出的
            ``coef.face_drive``。
        volume (ndarray, optional): ``(cell_number,)`` 各 Cell 的步初流体体积。
            ``None`` 时取现有各相体积之和。
        area, rate, inertia (ndarray, optional): ``(face_number,)`` 惯性面律的截面积、
            上一步的总流量（正：第 0 个 Cell 流向第 1 个）、``momentum = k * rate`` 中的 k。
            三者必须同时给出。
        p0, cv (ndarray, optional): ``(cell_number,)`` ``p(V)`` 线性化的覆盖：步初体积处的
            压力、dV/dp（正数）。两者必须同时给出。
        coef (FlowCoefficient, optional): 给出时用它补齐未指定的 ``volume`` /
            ``conductance`` / ``drive``。
        solver (Any, optional): 线性求解器，需有 ``fn`` / ``ctx`` 两个属性（同
            ``Seepage.iterate``）。``None`` 时用内置的共轭梯度法，容差 1e-12。

    Returns:
        PressureSolution: 解出的压力、各 Face 体积、下一步体积和 CFL 数。

    Raises:
        TypeError: 参数类型不对，或缺少 ``conductance``。
        ValueError: 数组形状、步长或取值不对。
        RuntimeError: 内核缺少该导出；尺寸不符；线性求解失败（``Linear solve failed``）。
    """
    model = _check_model(model)
    dt = _check_dt(dt)
    _require('seepage_solve_pressure')
    web_license.check_once(feature=_FEATURE)
    n, m = model.cell_number, model.face_number
    if coef is not None:
        _check_coef(coef, model)
        if volume is None:
            volume = coef.cell_volume
        if conductance is None:
            conductance = coef.face_conductance
        if drive is None:
            drive = coef.face_drive
    if conductance is None:
        raise TypeError('conductance 必需：各 Face 的总导流')
    conductance = _as_f64(conductance, 'conductance', m)
    drive = _as_f64(drive, 'drive', m) if drive is not None else None
    volume = _as_f64(volume, 'volume', n) if volume is not None else None
    if any(a is not None for a in (area, rate, inertia)) \
            and not all(a is not None for a in (area, rate, inertia)):
        raise ValueError('area、rate、inertia 必须同时给出')
    area = _as_f64(area, 'area', m) if area is not None else None
    rate = _as_f64(rate, 'rate', m) if rate is not None else None
    inertia = _as_f64(inertia, 'inertia', m) if inertia is not None else None
    if (p0 is None) != (cv is None):
        raise ValueError('p0 与 cv 必须同时给出')
    p0 = _as_f64(p0, 'p0', n) if p0 is not None else None
    cv = _as_f64(cv, 'cv', n) if cv is not None else None
    if cv is not None and not (cv > 0).all():
        raise ValueError('cv 必须为正')

    fn, ctx = (solver.fn, solver.ctx) if solver is not None else (FuncSol(), None)
    numpy = _numpy()
    fp, dv, v_next = numpy.empty(n), numpy.empty(m), numpy.empty(n)
    dv_rela = c_double()
    code = int(core.seepage_solve_pressure(
        model.handle, dt, _ptr(volume), _ptr(conductance), _ptr(drive),
        _ptr(area), _ptr(rate), _ptr(inertia), _ptr(p0), _ptr(cv), fn, ctx,
        f64_ptr(fp), f64_ptr(dv), f64_ptr(v_next), byref(dv_rela)))
    if code != 0:
        raise RuntimeError(f'压力求解失败（返回码 {code}）')
    return PressureSolution(fp, dv, v_next, float(dv_rela.value))


def transport_fluids(model, dt: float, face_dv, coef: FlowCoefficient, *,
                     cell_volume_target=None, exchange: bool = True) -> dict:
    """默认路径的输运：按带符号的 Face 总体积搬运各相流体，再做可选的重力分异。

    多相分配沿用相渗透率、黏度和饱和度算法，规则同 ``FlowSol.transport``（首轮按 Face
    编号逐面输运，导流能力下降超过 20% 时折半，最多 100 轮，不足时按初始相导流补运）。
    调用前清空各 Face 的分相体积，调用后它们记录本步的结果。

    Args:
        model (Seepage): 模型（被修改）。
        dt (float): 时间步长，有限正数；重力分异用。
        face_dv (ndarray): ``(face_number,)`` 一步内各 Face 流过的总体积，带符号，
            正表示从第 0 个 Cell 流向第 1 个（通常取 ``PressureSolution.dv``）。
        coef (FlowCoefficient): 物性步骤的系数。
        cell_volume_target (ndarray, optional): ``(cell_number,)`` 步末各 Cell 的目标体积，
            用于计算饱和度（通常取 ``PressureSolution.v_next``）。``None`` 时用步初体积。
        exchange (bool): 是否做重力分异。默认 True。

    Returns:
        dict: ``transport0``（主输运轮数）、``transport1``（补运轮数）、
        ``exchage_by_dr``（分异轮数），键名与 ``iterate`` 的报告一致。

    Raises:
        TypeError: 参数类型不对。
        ValueError: 数组形状、步长或取值不对。
        RuntimeError: 内核缺少该导出，或内核内部失败。
    """
    model = _check_model(model)
    dt = _check_dt(dt)
    _require('seepage_transport_fluids')
    web_license.check_once(feature=_FEATURE)
    if not isinstance(exchange, bool):
        raise TypeError('exchange 必须是 bool')
    coef = _check_coef(coef, model)
    n, m = model.cell_number, model.face_number
    face_dv = _as_f64(face_dv, 'face_dv', m)
    target = coef.cell_volume if cell_volume_target is None \
        else _as_f64(cell_volume_target, 'cell_volume_target', n)
    counts = _numpy().empty(3)
    code = int(core.seepage_transport_fluids(
        model.handle, dt, const_f64_ptr(face_dv), const_f64_ptr(target),
        f64_ptr(coef.phase_conductance), f64_ptr(coef.phase_conductance_unit_kr),
        f64_ptr(coef.face_drive), f64_ptr(coef.phase_drive), coef.fluid_n, exchange,
        f64_ptr(counts)))
    if code != 0:
        raise RuntimeError(f'输运失败（返回码 {code}）')
    return {'transport0': int(counts[0]), 'transport1': int(counts[1]),
            'exchage_by_dr': int(counts[2])}


def transport_phases(model, volumes, *, strict: bool = True) -> int:
    """按给定的带符号分相体积搬运流体：先从所有源 Cell 取出，再统一注入。

    每个 ``(face, phase)`` 的体积独立给出，因此各相可以反向流动。调用前清空各 Face 的
    分相体积，调用后它们记录本步的结果。

    Args:
        model (Seepage): 模型（被修改），各 Cell 相数相同。
        volumes (ndarray): ``(face_number, fluid_n)`` 或其展开形式，单位 m³，正表示从
            Face 的第 0 个 Cell 流向第 1 个。
        strict (bool): ``True`` 时，任一 Cell 的任一相流出量超过其持有量（相对 1e-9 以上）
            就在改动模型之前拒绝；``False`` 时沿用截断。默认 True。

    Returns:
        int: 实际搬运的 ``(face, phase)`` 个数。

    Raises:
        TypeError: 参数类型不对。
        ValueError: ``volumes`` 的形状或取值不对。
        RuntimeError: 内核缺少该导出；``strict`` 下某相存量不足；内核内部失败。
    """
    model = _check_model(model)
    _require('seepage_transport_phases')
    web_license.check_once(feature=_FEATURE)
    if not isinstance(strict, bool):
        raise TypeError('strict 必须是 bool')
    m, k = model.face_number, _phase_count(model)
    flat = _as_phases(volumes, 'volumes', m, k)
    return int(core.seepage_transport_phases(
        model.handle, const_f64_ptr(flat), k, strict))


# ---------------------------------------------------------------------------
# implicit_upwind 路径的三个原语：方向初始化、方向更新、分相通量规划。
# 迎风迭代的外层循环、缩步和异常由调用方（zmlx.operators）负责。
# ---------------------------------------------------------------------------

def _check_coef_light(coef, model) -> None:
    """第二批原语只用到 coef 的 cell_volume / face_conductance / face_drive /
    phase_conductance / phase_drive，但为避免误用仍校验整体形状。"""
    _check_coef(coef, model)


def init_upwind(model, coef: FlowCoefficient) -> Any:
    """implicit_upwind 路径的初始方向：各 (face, phase) 的上游取哪一个 Cell。

    Face 上一步的分相体积绝对值不小于 1e-30 时取其符号；否则按两端相饱和度的高低取
    （饱和度较低的一侧作为初始上游，相同为 0）。必须在 Face 的上一步 dv 被清空之前调用。

    Args:
        model (Seepage): 模型（只读），各 Cell 相数相同。
        coef (FlowCoefficient): 步初体积取自 ``coef.cell_volume``。

    Returns:
        ndarray: ``(face_number, fluid_n)`` 的 int8，取值 -1 / 0 / 1
        （+1：第 0 个 Cell 为上游；-1：第 1 个；0：平均）。

    Raises:
        TypeError: ``model`` 或 ``coef`` 类型不对。
        RuntimeError: 内核缺少该导出，或内核内部失败。

    Created by ZCode, 2026-12-30
    Modified by Codex, 2027-01-01: Clarify the initial direction for negligible previous flux.
    """
    model = _check_model(model)
    _require('seepage_init_upwind')
    web_license.check_once(feature=_FEATURE)
    _check_coef_light(coef, model)
    numpy = _numpy()
    k, m = coef.fluid_n, model.face_number
    upwind = numpy.empty((m, k), dtype=numpy.int8)
    code = int(core.seepage_init_upwind(
        model.handle, const_f64_ptr(coef.cell_volume), k, upwind.ctypes.data_as(POINTER(c_int8))))
    if code != 0:
        raise RuntimeError(f'初始化迎风方向失败（返回码 {code}）')
    return upwind


def update_upwind(model, coef: FlowCoefficient, sol: PressureSolution, dt: float, *,
                  has_inertia: bool, upwind) -> Any:
    """按解出的相势差更新各 (face, phase) 的方向。

    势 ``drop + phase_drive`` 大于 1e-3 时第 0 个 Cell 为上游，小于 -1e-3 时第 1 个为
    上游，否则保持给定方向。``drop`` 在静态面律下是两端解出的压力差；惯性面律下是
    ``dv / dt / face_conductance - face_drive``（导流不超过 1e-30 的面退回静态律）。

    Args:
        model (Seepage): 模型（只读）。
        coef (FlowCoefficient): 物性步骤的系数（应当是用 ``upwind`` 算出的）。
        sol (PressureSolution): 压力步骤的解（``fp`` 与 ``dv``）。
        dt (float): 本次压力求解用的步长，有限正数。
        has_inertia (bool): 是否按惯性面律取 ``drop``。
        upwind (ndarray): ``(face_number, fluid_n)`` 的 -1 / 0 / 1。

    Returns:
        tuple: ``(next, changed)``。``next`` 是新方向的 int8 数组，``changed`` 为
        ``True`` 表示有方向变化（需要换方向重算物性与压力）。

    Raises:
        TypeError: 参数类型不对。
        ValueError: 数组形状、步长或取值不对。
        RuntimeError: 内核缺少该导出，或内核内部失败。

    Created by ZCode, 2026-12-30
    """
    model = _check_model(model)
    _require('seepage_update_upwind')
    web_license.check_once(feature=_FEATURE)
    _check_coef_light(coef, model)
    if not isinstance(sol, PressureSolution):
        raise TypeError('sol 必须是 solve_pressure 返回的 PressureSolution')
    if not isinstance(has_inertia, bool):
        raise TypeError('has_inertia 必须是 bool')
    dt = _check_dt(dt)
    n, m, k = model.cell_number, model.face_number, coef.fluid_n
    upwind = _as_direction(upwind, 'upwind', m, k)
    fp = _as_f64(sol.fp, 'sol.fp', n)
    dv = _as_f64(sol.dv, 'sol.dv', m)
    numpy = _numpy()
    next_dir = numpy.empty((m, k), dtype=numpy.int8)
    changed = c_int()
    code = int(core.seepage_update_upwind(
        model.handle, const_f64_ptr(coef.cell_volume), const_f64_ptr(coef.face_conductance),
        const_f64_ptr(coef.face_drive), const_f64_ptr(coef.phase_drive), k,
        const_f64_ptr(fp), const_f64_ptr(dv), dt, has_inertia,
        upwind.ctypes.data_as(POINTER(c_int8)),
        next_dir.ctypes.data_as(POINTER(c_int8)), byref(changed)))
    if code != 0:
        raise RuntimeError(f'更新迎风方向失败（返回码 {code}）')
    return next_dir, bool(changed.value)


def plan_phase_transport(model, coef: FlowCoefficient, sol: PressureSolution, dt: float, *,
                         has_inertia: bool) -> Any:
    """冻结收敛后的分相通量，并给出耗尽比与 CFL。

    导流最大的相承担解出的 Face 总体积减去其余各相（舍入误差落在流动性最好的相上，
    不落在被封闭的相上），其余各相取 ``dt * phase_conductance * (drop + phase_drive)``。
    相反的通量可以在压力方程里相抵，净流量为零时也一样。

    Args:
        model (Seepage): 模型（只读）。
        coef (FlowCoefficient): 物性步骤的系数。
        sol (PressureSolution): 压力步骤的解。
        dt (float): 本次压力求解用的步长，有限正数。
        has_inertia (bool): 是否按惯性面律取 ``drop``。

    Returns:
        tuple: ``(volumes, depletion, cfl)``。``volumes`` 是 ``(face_number, fluid_n)``
        的有符号体积（正：第 0 个 Cell 流向第 1 个）；``depletion`` 是所有 (cell, phase)
        的 ``流出量 / 持有量`` 的最大值；``cfl`` 是各 Cell 的 ``分相流出总量 / 步初体积``
        的最大值。

    Raises:
        TypeError: 参数类型不对。
        ValueError: 数组形状或步长不对。
        RuntimeError: 内核缺少该导出，或内核内部失败。

    Created by ZCode, 2026-12-30
    """
    model = _check_model(model)
    _require('seepage_plan_phase_transport')
    web_license.check_once(feature=_FEATURE)
    _check_coef_light(coef, model)
    if not isinstance(sol, PressureSolution):
        raise TypeError('sol 必须是 solve_pressure 返回的 PressureSolution')
    if not isinstance(has_inertia, bool):
        raise TypeError('has_inertia 必须是 bool')
    dt = _check_dt(dt)
    n, m, k = model.cell_number, model.face_number, coef.fluid_n
    fp = _as_f64(sol.fp, 'sol.fp', n)
    dv = _as_f64(sol.dv, 'sol.dv', m)
    numpy = _numpy()
    volumes = numpy.empty((m, k))
    depletion, cfl = c_double(), c_double()
    code = int(core.seepage_plan_phase_transport(
        model.handle, const_f64_ptr(coef.cell_volume), const_f64_ptr(coef.face_conductance),
        const_f64_ptr(coef.face_drive), const_f64_ptr(coef.phase_conductance),
        const_f64_ptr(coef.phase_drive), k, const_f64_ptr(fp), const_f64_ptr(dv), dt,
        has_inertia, f64_ptr(volumes.reshape(-1)), byref(depletion), byref(cfl)))
    if code != 0:
        raise RuntimeError(f'规划分相输运失败（返回码 {code}）')
    return volumes, float(depletion.value), float(cfl.value)
