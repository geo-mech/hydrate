"""流体定义的“从数据/文件创建”工具（不是某个具体流体）。

本模块把外部数据整理成 :class:`zmlx.exts.FluDef`：密度和粘度都存成 (P, T) 的
二维插值表，比热存成常数。适用于手上有实测或 NIST 的 p-T-ρ-μ 数据、但不想
自己写关联式的场合。

- :func:`from_data`：从 Python 数据（如 ``list[tuple]``）建 ``FluDef``；
- :func:`from_file`：从四列文本文件建 ``FluDef``（T, P, ρ, μ）；
- :func:`load_fludefs`：按 JSON 描述从文件（``.txt``/``.xml``/二进制）载入 ``FluDef``；
- :func:`get_density` / :func:`get_viscosity`：查询已有 ``FluDef`` 的 ρ / μ。

返回的 ``FluDef`` 可直接用于 ``tfc.create(fludefs=[...])``。

**实现说明**：``FluDef`` 绑定 ``fludef_ty``：``den`` / ``vis`` 是
``linterp2d``（P-T 二维线性插值），``specific_heat`` 是常数（内核默认 4200 J/(kg·K)），
``components`` 是组分树。存档/读取走内核的 archive（``.txt`` / ``.xml`` / 二进制由
扩展名决定，见 ``FluDef`` 的 ``save``/``load``）。本模块的 ``from_data`` /
``from_file`` 就是往这三个字段里填数据。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补实现说明（``fludef_ty`` 的 den/vis 插值表、
specific_heat 常数、components 与 archive 存档）。
Modified by Codex, 2026-12-21: 区分相同记录与物性冲突，支持按原表步长对齐采样。
"""

import math
import os

from zmlx.exts import FluDef, Interp2, np
from zmlx.io import json_ex
from zmlx.utils.interp import Interp2 as Interpolator


def load_fludefs(option, folder):
    """
    从文件导入流体的定义(多个定义).
    返回：
        None或者list

    Args:
        option: str | list | dict。为 str 时按 ``folder`` 下的相对路径（绝对
            路径亦可）读取 JSON，再按读出的结构（list 或 dict）递归处理；
            为 list 时逐项载入；为 dict 时按单个定义载入；其它类型抛
            ``TypeError``。
        folder: str，数据文件所在目录。``option`` 里的相对路径、以及定义中
            ``data`` 指向的文件都相对它解析。

    Returns:
        list[FluDef] 或 FluDef：``option`` 为 list 时返回逐项载入的列表；为
        dict（或 JSON 读出的 dict）时返回单个 :class:`FluDef`。

    Notes:
        单个定义（dict）的字段：

        - ``name``：流体名，必须非空；若同时给了 ``data``，用它覆盖文件里的名字。
        - ``data``：相对 ``folder`` 的序列化文件路径（``.txt``/``.xml``/二进制，
          见 ``FluDef.save``），文件必须存在。
        - ``components``：子定义列表，递归载入后逐个 ``add_component``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/字段说明（原「返回」行保留）。
    """
    if isinstance(option, str):
        option = json_ex.read(os.path.join(folder, option))
    if isinstance(option, list):
        return [_load_fludef(fludef, folder) for fludef in option]
    elif isinstance(option, dict):
        return _load_fludef(option, folder)
    else:
        raise TypeError('option must be str or list')


def _load_fludef(opt, folder):
    """
    从文件导入单个的流体的定义
    """
    assert isinstance(opt, dict)

    name = opt.get('name')  # 流体的名字。如果没有给定，那么就使用文件中定义的名字
    data = opt.get('data')
    if isinstance(data, str):
        if len(data) > 0:
            path = os.path.join(folder, data)
            assert os.path.isfile(path)
            result = FluDef()
            result.load(path)
            if isinstance(name, str):
                assert len(name) > 0
                result.name = name
            else:
                assert len(result.name) > 0
            return result

    # 此时，必须给定name
    assert isinstance(name, str)
    assert len(name) > 0
    result = FluDef(name=name)
    components = opt.get('components')
    if isinstance(components, (list, tuple)):
        for comp in components:
            result.add_component(_load_fludef(comp, folder))

    return result


def _get_max(data, get, max_):
    """
    找到一列元素的最大值
    """
    if data is None:
        return None

    result = None
    for item in data:
        value = get(item)
        if value is not None:
            if result is None:
                result = value
            else:
                result = max_(result, value)

    return result


def _get_itp(data, get_x, get_y, get_v, dx=None, dy=None,
             x_min=None, x_max=None,
             y_min=None, y_max=None,
             v_min=None, v_max=None, smooth=True):
    """
    创建插值，用于创建流体. 其中v_min和v_max指定了数据的有效范围，超过这个范围的数据将会被忽略.
    """
    if data is None:
        return None

    if len(data) == 0:
        return None

    if x_min is None:
        x_min = _get_max(data, get_x, min)
    if x_max is None:
        x_max = _get_max(data, get_x, max)

    if x_min is None or x_max is None:
        return None
    if x_min > x_max:
        return None

    if y_min is None:
        y_min = _get_max(data, get_y, min)
    if y_max is None:
        y_max = _get_max(data, get_y, max)

    if y_min is None or y_max is None:
        return None
    if y_min > y_max:
        return None

    vx = []
    vy = []
    vv = []

    # 允许的数值的范围，在此范围之外的数据将会被忽略掉
    if v_min is None:
        v_min = -1.0e100

    if v_max is None:
        v_max = 1.0e100

    assert v_min <= v_max

    for item in data:
        x = get_x(item)
        y = get_y(item)
        v = get_v(item)
        if x is not None and y is not None and v is not None:
            if v_min <= v <= v_max:
                vx.append(x)
                vy.append(y)
                vv.append(v)

    if len(vx) == 0:
        return None

    f = Interpolator(vx, vy, vv, rescale=True, smooth=smooth)

    def get(a, b):
        assert x_min <= a <= x_max
        assert y_min <= b <= y_max
        return f(a, b)

    if dx is None:
        dx = (x_max - x_min) / 20

    if dy is None:
        dy = (y_max - y_min) / 20

    itp = Interp2()
    itp.create(x_min, dx, x_max, y_min, dy, y_max, get)
    return itp


def from_data(data, get_t, get_p, get_den, get_vis,
              t_min=None, t_max=None, p_min=None, p_max=None,
              name=None, specific_heat=None, smooth=True, *, align_grid=False):
    """
    创建流体的定义.
        注意，对于流体数据，小于1.0e-20的密度或者粘性系数，将会被忽略掉

    Args:
        data: 数据行序列（list/tuple 等），每行交给下面的 ``get_*`` 取值。
        get_t: 取值函数，从一行数据取出温度 [K]。
        get_p: 取值函数，从一行数据取出压力 [Pa]。
        get_den: 取值函数，从一行数据取出密度 [kg/m³]。
        get_vis: 取值函数，从一行数据取出粘度 [Pa·s]。
        t_min / t_max: 温度采样范围 [K]。为 None 时取数据中的最小/最大值；
            要求 ``t_min <= t_max``，给反了对应的表会被清空（之后查表会报错）。
        p_min / p_max: 压力采样范围 [Pa]，规则同上。
        name: 写入 ``FluDef.name`` 的名字；None 则保持空串（``''``）。
        specific_heat: 比热 [J/(kg·K)]；None 则取 2000。
        smooth: 是否使用 CloughTocher 光滑散点插值，默认 True（保持原有行为）。
            传 False 时只用线性/最近点插值，适用于跨相变线等存在物性跃变的
            数据，避免光滑插值在间断附近过冲。
        align_grid: 范围可整分时，按 1 MPa、1 K 从下限开始采样，避免二次
            插值改变原表节点值。默认 False，保留原有采样方式。

    Returns:
        FluDef: 密度/粘度是 P×T 插值表（表格分辨率 p 向 1 MPa、T 向 1 K）、
        比热为常数的流体定义。

    Notes:
        有效数值范围是 ``1e-20 <= ρ, μ <= 1e50``：超出该范围（或取值为 None）
        的数据行不参与建表；一行有效数据都没有时，返回的 FluDef 对应属性会被
        清空（之后查表会报错）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与有效数值范围。
    Modified by WorkBuddy, 2026-12-21: 新增 ``smooth`` 参数（默认 True，不改变原有结果）。
    Modified by Codex, 2026-12-21: 增加可选的网格对齐，密度和黏度共用采样步长。
    """
    # Interp2.create 取 int(跨度 / 期望步长) + 1 段。整分时将期望步长
    # 增大一个浮点间隔，避免多分一段导致内部节点全部偏移。
    dx = math.nextafter(1e6, math.inf) if align_grid else 1e6
    dy = math.nextafter(1.0, math.inf) if align_grid else 1.0
    den = _get_itp(data, get_x=get_p, get_y=get_t, get_v=get_den,
                   dx=dx, dy=dy, x_min=p_min, x_max=p_max,
                   y_min=t_min, y_max=t_max,
                   v_min=1.0e-20, v_max=1.0e50, smooth=smooth)

    vis = _get_itp(data, get_x=get_p, get_y=get_t, get_v=get_vis,
                   dx=dx, dy=dy, x_min=p_min, x_max=p_max,
                   y_min=t_min, y_max=t_max,
                   v_min=1.0e-20, v_max=1.0e50, smooth=smooth)

    if specific_heat is None:
        specific_heat = 2000.0

    return FluDef(den=den, vis=vis, specific_heat=specific_heat,
                  name=name)


def get_density(pre, temp, flu_def: FluDef):
    """
    返回给定压力和温度下的密度

    Args:
        pre: 压力 [Pa]。
        temp: 温度 [K]。
        flu_def: 流体定义（:class:`FluDef`）。

    Returns:
        float 或 None: 密度 [kg/m³]；``flu_def`` 没有密度表时返回 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与单位。
    """
    data = flu_def.den

    if data is not None:
        return data(pre, temp)
    return None


def get_viscosity(pre, temp, flu_def: FluDef):
    """
    返回给定压力和温度下的粘性系数

    Args:
        pre: 压力 [Pa]。
        temp: 温度 [K]。
        flu_def: 流体定义（:class:`FluDef`）。

    Returns:
        float 或 None: 粘度 [Pa·s]；``flu_def`` 没有粘度表时返回 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与单位。
    """
    data = flu_def.vis

    if data is not None:
        return data(pre, temp)
    return None


class _Getter:
    def __init__(self, index):
        self.index = index

    def __call__(self, item):
        assert self.index < len(item)
        return item[self.index]


def from_file(fname, t_min=None, t_max=None, p_min=None, p_max=None, name=None,
              specific_heat=None, smooth=True, dedupe=False, *, align_grid=False):
    """
    从txt文件中读取数据，并且创建流体的定义. 其中文件的格式为：
        第一列： 温度 [K]
        第二列: 压力[Pa]
        第三列: 密度[kg/m^3]
        第四列: 粘性系数 [Pa.s]

    Args:
        fname: str，文本文件路径。四列顺序固定：T[K]、P[Pa]、ρ[kg/m³]、
            μ[Pa·s]，空白分隔；``#`` 开头的注释行由 ``np.loadtxt`` 忽略。
        t_min / t_max / p_min / p_max: 采样范围（K / Pa），含义与
            :func:`from_data` 相同；None 则取数据中的最值。
        name: 写入 ``FluDef.name`` 的名字；None 则空串。
        specific_heat: 比热 [J/(kg·K)]；None 则取 2000。
        smooth: 是否使用 CloughTocher 光滑散点插值，默认 True（保持原有行为）。
        dedupe: 默认 False。开启时，同一 ``(T, P)`` 的密度和黏度均相同则
            保留一行，任一物性有冲突（如气液两支）则舍弃整个坐标。
            第五列及以后的标记不参与判断。
        align_grid: 采样范围可整分时按 1 MPa、1 K 对齐，见 :func:`from_data`。

    Returns:
        FluDef: 由文件数据建立的流体定义，见 :func:`from_data`。

    Raises:
        AssertionError: 未安装 numpy（本函数依赖 ``np.loadtxt``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与列格式细节。
    Modified by WorkBuddy, 2026-12-21: 新增 ``smooth`` / ``dedupe``（默认值保持原有结果）。
    Modified by Codex, 2026-12-21: 合并物性相同的记录后再排除冲突坐标，转发网格对齐选项。
    Modified by core-audit, 2026-12-22: 单行文件（``np.loadtxt`` 返回一维）先
        补成一行再调用 ``from_data``，不再因按标量取列而 TypeError。
    """
    assert np is not None, "from_file: numpy is not installed"
    raw = np.loadtxt(fname=fname)
    if raw.ndim == 1 and raw.size > 0:
        raw = raw.reshape(1, -1)
    if dedupe:
        if raw.ndim != 2 or raw.shape[1] < 4:
            raise ValueError('dedupe requires four columns (T, P, density, viscosity)')
        _, first = np.unique(raw[:, :4], axis=0, return_index=True)
        raw = raw[np.sort(first)]
        _, inverse, counts = np.unique(
            raw[:, :2], axis=0, return_inverse=True, return_counts=True)
        raw = raw[counts[inverse.reshape(-1)] == 1]
    data = raw.tolist()
    return from_data(
        data=data, get_t=_Getter(0), get_p=_Getter(1),
        get_den=_Getter(2),
        get_vis=_Getter(3),
        t_min=t_min, t_max=t_max,
        p_min=p_min, p_max=p_max,
        name=name, specific_heat=specific_heat, smooth=smooth, align_grid=align_grid
    )
