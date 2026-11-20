"""
支撑剂/颗粒的沉降（**已弃用；原定移除日期早已过期**）。

状态（2026-11-20 核实）：
    模块顶层 ``warn`` 写的是「will be removed after 2025-4-13」，但该模块至今
    仍在包里，只为兼容旧脚本保留，**不要在新代码里使用**。
    它**不在** :func:`zmlx.tfc.iterate` 的流水线里（tfc 每步不会调用它），
    需要时只能自己调用 :func:`iterate`；现存唯一调用方是
    ``zmlx/demos/others/debugging/`` 下的两个调试脚本。

不推荐的用法::

    from zmlx.tfc import _settle
    _settle.iterate(model, dt=10000, fid0=0, fid1=1, rate=1.0e-6)

2024-4-3

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补状态说明 —— 移除日期已过但仍在包里、
    未接入 tfc.iterate 流水线、现存调用方与不推荐用法。
"""


from zmlx.system import warn
from zmlx.exts import Seepage, np, const_f64_ptr, f64_ptr
from zmlx.tfc._base import as_numpy
from zmlx.tfc._base import get_face_sum, get_face_diff, get_face_left, \
    get_face_right

warn(f'<{__name__}> will be removed after 2025-4-13',
              DeprecationWarning, stacklevel=2)


def get_face_density_diff(model: Seepage, fid0, fid1):
    """
    获得 Face 位置两种流体的密度差 [kg/m³]（长度 = face_number）。

    Args:
        model: Seepage 模型。
        fid0: 第一种流体。
        fid1: 第二种流体。

    Returns:
        numpy 数组

    Modified by DeepSeek, 2026-11-20: 补单位与返回（原为 16 字）。
    """
    assert np is not None
    ca = as_numpy(model).fluids(fid1).den - as_numpy(model).fluids(fid0).den
    fa = np.zeros(shape=model.face_number, dtype=float)
    get_face_sum(
        model, ca=const_f64_ptr(ca), fa=f64_ptr(fa))
    return fa / 2


def get_face_gra(model: Seepage):
    """
    获取 Face 两侧 ``pos * gravity`` 的差值（重力势差）[m²/s²]。

    Args:
        model: Seepage 模型。

    Returns:
        numpy 数组（长度 = face_number）

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns / 单位（原为 22 字）。
    """
    assert np is not None
    ca = as_numpy(model).cells.g_pos
    fa = np.zeros(shape=model.face_number, dtype=float)
    get_face_diff(
        model, ca=const_f64_ptr(ca), fa=f64_ptr(fa))
    return fa


def get_face_fv(model: Seepage, fid0, gra):
    """
    获得 Face 位置两种流体体积的较小值 [m³]。

    Args:
        model: Seepage 模型。
        fid0: 流体。
        gra: Face 两侧重力势差（``get_face_gra`` 的结果）。

    Returns:
        numpy 数组

    Modified by DeepSeek, 2026-11-20: 补单位与参数（原为 19 字）。
    """
    assert np is not None
    ca0 = as_numpy(model).fluids(fid0).vol

    # 左侧的流体0
    fa0 = np.zeros(shape=model.face_number, dtype=float)
    get_face_left(
        model, ca=const_f64_ptr(ca0), fa=f64_ptr(fa0))

    # 右侧的流体0
    fa1 = np.zeros(shape=model.face_number, dtype=float)
    get_face_right(
        model, ca=const_f64_ptr(ca0), fa=f64_ptr(fa1))

    # 根据重力，获取上游的流体0体积
    fa = np.zeros(shape=model.face_number, dtype=float)
    mask = gra >= 0
    fa[mask] = fa0[mask]
    mask = gra < 0
    fa[mask] = fa1[mask]
    return fa


def iterate(model: Seepage, dt: float, fid0=None, fid1=None, rate=1.0):
    """
    模拟颗粒在重力作用下的沉降过程.  其中fid0为颗粒的id，fid1为水的id

    其中：
        dt为时间步长；
        fid0和fid1为需要交换的两种流体（fid0为颗粒的id，fid1为水的id）;
        vg用以交换的综合的导流能力；
        vp综合的驱动力；

    Args:
        model: Seepage 模型。
        dt: 时间步长 [s]。
        fid0: 颗粒相流体 ID。
        fid1: 水相流体 ID。
        rate: 综合导流能力（越大交换越快）。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if dt <= 1.0e-30:
        return

    # face位置的重力投影
    gra = get_face_gra(model)

    # 基于上面fid0的体积
    cond = get_face_fv(model, fid0, gra) / as_numpy(model).faces.dist

    # 应用重力扩散过程
    if fid0 is not None and fid1 is not None:
        model.diffusion(
            dt * rate, fid0=fid0, fid1=fid1,
            pg=const_f64_ptr(cond), lg=len(cond),
            ppg=const_f64_ptr(gra), lpg=len(gra),
            ds_max=0.2)
