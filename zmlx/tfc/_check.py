"""建模之后的**模型自检**（``tfc.check_seepage``）。

为什么需要它
------------
``tfc.create()`` 有几处**不会抛异常**的失败方式：``p`` 没给时 Cell 不建孔隙、不填流体
（``fluid_vol`` 停在哨兵值 1e-100）；参数名写错时被 ``**ignores`` 丢掉；``perm`` 没给时
Face 的 ``cond`` 是 0（= 封闭）。这三种情况下模型都「建得出来、跑得动」，只是结果不对 ——
对人来说难查，对按自然语言猜 API 的 AI 代理来说更容易踩。

:func:`check_seepage` 把这些事后可查的症状收成一张清单：**空列表 = 没发现问题**；
非空时每条都是「哪里不对 + 怎么改」。它只读模型，不改任何东西，代价是 O(采样数)。

检查项
------
1. Cell / Face 数量（流不动 / 没网格）；
2. 宏观模型（z 跨度 > 10 m）**设了**重力但明显不对（全 0 视为「不考虑重力」，不报）；
3. Cell 的 ``fluid_vol`` 是否还停在哨兵值（= 没给 ``p`` 或没填流体）；
4. 所有被采样的 Face 的 ``cond`` 是否都为 0（= 没写 ``perm`` / ``cond``）；
5. ``dt`` 是否为正的有限数；
6. 配了 gr 时 ``fv0`` / ``g0`` / ``igr`` 三个键是否都已注册（缺一个就整个模型都不更新
   ``cond``，见 :mod:`zmlx.tfc._cond`）；
7. 建模时有没有被 ``set_model`` 忽略掉的参数（名字拼错）；
8. 有 Cell 却没有流体定义。
9. 配了 gr 时，采样到的 Face 的 ``igr`` 是否越界（越界的 Face 会被 ``update_cond``
   静默跳过，cond 不按 gr 折减）；
10. 最近一次 ``iterate`` / ``solve`` 有没有收到未知选项（默认不报错、不会生效）。

⚠️ **它是建议性的，不是判定器**：``perm=0`` 的封闭区域、故意留空的 Cell 都会让某项
报警，看到提示请结合模型本意判断。检查的是「症状」，不是「物理正确」。

⚠️ 这个模块**不被** ``tfc.iterate`` 调用：每步都检查会拖慢求解，而且建模期的错误
在第一步之前就该发现。

Modified by Claude, 2026-08-12: 第一版（Cell/Face 数量、宏观模型重力）

Modified by DeepSeek, 2026-11-27: 从「最基本的三项、尚未完成」扩成建模自检清单 ——
新增 fluid_vol 哨兵值、全零 cond、dt、gr 三件套、被忽略的建模参数、流体定义六类检查；
采样以避免大模型上 O(n) 的开销；补模块文档与每条提示的修法。导出为
``zmlx.tfc.check_seepage``（顶层 ``zmlx.check_seepage`` 同样可用）。

Modified by DeepSeek, 2026-12-15: 新增两项检查 —— Face 的 ``igr`` 编号越界（会被
``update_cond`` 静默跳过）、最近一次 ``iterate`` / ``solve`` 的未知选项（在
``model.temps['ignored_iterate_opts']`` / ``['ignored_solve_opts']`` 里记录）。
"""

from typing import List

from zmlx.exts import Seepage
from zmlx.tfc._base import get_dt

#: ``fluid_vol`` 的哨兵值量级：没填流体时内核把它留在 1e-100 附近。
_SENTINEL_VOL = 1e-99

#: 最多检查多少个 Cell / Face（大模型上避免把自检变成一次全量遍历）。
_MAX_SAMPLES = 64

#: gr 更新 cond 需要的三个属性键（``n_`` = Cell、``b_`` = Face）。
_GR_KEYS = ('n_fv0', 'b_g0', 'b_igr')


def _sample_indices(count: int, max_samples: int = _MAX_SAMPLES) -> List[int]:
    """在 ``[0, count)`` 里等间隔取至多 ``max_samples`` 个下标（含首尾）。

    Args:
        count: 元素总数。
        max_samples: 采样上限。

    Returns:
        下标列表；``count <= 0`` 时返回空列表。

    Created by DeepSeek, 2026-11-27
    """
    if count <= 0:
        return []
    if count <= max_samples:
        return list(range(count))
    step = max(1, count // max_samples)
    indices = list(range(0, count, step))
    if indices[-1] != count - 1:
        indices.append(count - 1)
    return indices


def check_seepage(model: Seepage) -> List[str]:
    """检查模型可能存在的问题，返回「问题描述 + 修法」的列表（空列表 = 没发现问题）。

    只读模型、不修改任何属性；Cell / Face 数量大时只采样检查至多 64 个。

    Args:
        model: 要检查的 ``Seepage`` 模型（``tfc.create`` / 场景创建器的返回值）。

    Returns:
        List[str]: 问题列表。每条都是中文，尽量包含「现象 + 原因 + 怎么改」。
        没有问题（或者只存在上述检查项以外的潜在问题）时返回空列表。

    Raises:
        TypeError: ``model`` 不是 ``Seepage``。

    Note:
        ⚠️ 检查项都是「事后可查的症状」，**不是物理正确性判定**：``perm=0`` 的封闭区、
        故意留空的 Cell 也会触发对应提示，请结合模型本意判断。
        ⚠️ 建模阶段最值得先看的是 ``fluid_vol`` 与「被忽略的参数」两类 —— 它们对应的
        错误（没给 ``p``、参数名拼错）不会抛异常，只会让结果悄悄不对。

    示例::

        model = tfc.create(mesh, fludefs=[create_h2o(name='h2o')], porosity=0.3,
                           perm=1e-14, p=10e6, s={'h2o': 1})
        problems = tfc.check_seepage(model)
        if len(problems) == 0:
            print('模型自检通过')
        else:
            print('\\n'.join(problems))

    Modified by DeepSeek, 2026-11-27: 新增 6 类检查（fluid_vol 哨兵值 / 全零 cond /
    dt / gr 三件套 / 被忽略的建模参数 / 流体定义），补 Args / Returns / Raises / Note
    与示例；原实现只查 Cell 数、Face 数与宏观模型重力。

    Modified by DeepSeek, 2026-12-15: 新增 ``igr`` 越界与 ``iterate`` / ``solve``
    未知选项两项检查；前者对应 ``update_cond`` 静默跳过 Face 的问题，后者对应
    默认路径静默忽略拼错选项的问题。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'check_seepage expects Seepage, but got {type(model).__name__}')

    problems: List[str] = []

    # 1. 单元 / 面数量
    n_cell = model.cell_number
    n_face = model.face_number
    if n_cell < 2:
        problems.append(
            f'模型的 Cell 数量应该 >= 2（当前 {n_cell}）：只有一个 Cell 构不成流动。'
        )
    if n_face < 1:
        problems.append(
            f'模型的 Face 数量应该 >= 1（当前 {n_face}）：没有 Face 就没有流动通道，'
            f'请检查 mesh 是否真的加进了模型（tfc.create(mesh=...)）。'
        )

    # 2. 宏观模型的重力（只在「设了重力」时检查：全 0 = 有意不考虑重力，是合法选择）
    if n_cell > 0:
        try:
            z0, z1 = model.get_pos_range(2)
            if abs(z0 - z1) > 10.0:
                from zmlx.geometries import point_distance
                gravity = list(model.gravity)
                if (point_distance(gravity, [0, 0, 0]) > 0.1
                        and point_distance(gravity, [0, 0, -9.8]) > 1.0):
                    problems.append(
                        f'宏观模型（z 跨度 {abs(z0 - z1):.1f} m）的重力设成了 {gravity}，'
                        f'既不是 [0, 0, 0]（不考虑重力）也不接近 [0, 0, -9.8]：'
                        f'单位（应写 9.8，不是 9.8e6）或方向可能写错了。'
                    )
        except Exception:  # noqa: BLE001 - 取不到位置/重力时跳过这一项
            pass

    # 3. fluid_vol 是否还停在哨兵值（没给 p / 没填流体）
    if n_cell > 0:
        sampled = _sample_indices(n_cell)
        bad_cells = []
        for index in sampled:
            try:
                if model.get_cell(index).fluid_vol < _SENTINEL_VOL:
                    bad_cells.append(index)
            except Exception:  # noqa: BLE001
                continue
        if len(bad_cells) > 0:
            problems.append(
                f'{len(bad_cells)}/{len(sampled)} 个被采样的 Cell 的 fluid_vol 仍停在哨兵值'
                f'（约 1e-100，例如第 {bad_cells[0]} 个）：建模时没给 p（或 p=None）时，'
                f'set_cell_ini 会跳过 set_pore 与 fill，Cell 既没有孔隙压力也没有流体。'
                f'请在 tfc.create(...) 里给 p=...（Pa），并确认 fludefs 与 s 已给。'
            )

    # 4. 所有采样 Face 的 cond 都是 0（没写 perm / cond）
    if n_face > 0:
        sampled = _sample_indices(n_face)
        conds = []
        for index in sampled:
            try:
                conds.append(model.get_face(index).cond)
            except Exception:  # noqa: BLE001
                continue
        if len(conds) > 0 and max(conds) <= 0.0:
            problems.append(
                '所有被采样的 Face 的 cond 都是 0（默认值 = 封闭）：tfc.create 需要 '
                'perm=...（m²）才会写 cond = area*perm/length；手搭 Seepage 时要自己给 '
                'face.cond 赋值。若模型本来就要「全封闭」，请忽略这一条。'
            )

    # 5. 时间步长
    try:
        dt = get_dt(model)
        if not (0.0 < dt < float('inf')):
            problems.append(
                f'模型的 dt 不合法：{dt!r}（应为正的有限秒数）。'
                f'用 tfc.set_dt(model, 3600.0) 设一个初始步长。'
            )
    except Exception:  # noqa: BLE001
        pass

    # 6. gr 三件套
    try:
        if model.gr_number > 0:
            keys = set(model.get_keys().keys())
            missing = [key for key in _GR_KEYS if key not in keys]
            if len(missing) > 0:
                problems.append(
                    f'模型有 {model.gr_number} 条 gr 曲线，但缺少属性键 {missing}：'
                    f'tfc 每步会因为键没注册而**整个模型**都不更新 cond（gr 形同没配）。'
                    f'用 tfc.create(gr=...) 会自动备份；直接调 set_model 时请给 '
                    f'bk_fv=True / bk_g=True，并确保 igr 不为 None。'
                )
    except Exception:  # noqa: BLE001
        pass

    # 7. 建模时被忽略掉的参数（名字拼错）
    try:
        ignored = model.temps.get('ignored_kwargs')
        if ignored:
            problems.append(
                f'建模时有参数被忽略：{list(ignored)} —— 这些参数**没有生效**，'
                f'通常是名字写错了。可用参数见 tfc.create 的 docstring '
                f'（porosity / perm / p / s / temperature / denc / heat_cond ...）。'
            )
    except Exception:  # noqa: BLE001
        pass

    # 8. 有 Cell 却没有流体定义
    try:
        if n_cell > 0 and model.fludef_number < 1:
            problems.append(
                '模型有 Cell 但没有任何流体定义（fludefs=None）：请给 '
                'fludefs=[create_h2o(name=\'h2o\'), ...]，s 里引用的名字必须是这些 '
                'FluDef 的 name。'
            )
    except Exception:  # noqa: BLE001
        pass

    # 9. 配了 gr 时，Face 的 igr 编号是否越界（越界会被 update_cond 静默跳过）
    if n_face > 0 and getattr(model, 'gr_number', 0) > 0:
        try:
            fa_igr = model.get_face_key('igr')
        except Exception:  # noqa: BLE001
            fa_igr = None
        if fa_igr is not None:
            sampled = _sample_indices(n_face)
            bad_igr = []
            for index in sampled:
                try:
                    value = model.get_face(index).get_attr(fa_igr)
                except Exception:  # noqa: BLE001
                    continue
                if value is not None and not (0 <= value < model.gr_number):
                    bad_igr.append((index, value))
            if len(bad_igr) > 0:
                problems.append(
                    f'模型有 {model.gr_number} 条 gr 曲线，但 {len(bad_igr)}/{len(sampled)} '
                    f'个被采样的 Face 的 igr 编号越界（例如第 {bad_igr[0][0]} 个的 '
                    f'igr={bad_igr[0][1]!r}）：update_cond 会静默跳过这些 Face，它们的 '
                    f'cond 不会按 gr 折减。请检查 tfc.set_face(igr=...) 是否用了 '
                    f'model.add_gr(...) / tfc.create(gr=...) 返回的编号。'
                )

    # 10. 最近一次 iterate / solve 的未知选项（默认静默忽略、不会生效）
    for temp_key, label in (
            ('ignored_iterate_opts', 'tfc.iterate'),
            ('ignored_solve_opts', 'tfc.solve'),
    ):
        try:
            ignored_opts = model.temps.get(temp_key)
            if ignored_opts:
                problems.append(
                    f'最近一次 {label} 收到未知选项：{list(ignored_opts)} —— 它们没有生效，'
                    f'通常是名字写错了。请核对 {label} 的 docstring 选项表；新脚本可传 '
                    f'strict=True，让这类拼写错误直接抛 TypeError。'
                )
        except Exception:  # noqa: BLE001
            pass

    return problems
