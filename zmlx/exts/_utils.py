"""不依赖 DLL 的通用基础设施：句柄基类、属性/指针工具、几何辅助函数.

本模块**不 import ``_dll``、不加载 DLL**（只依赖 ``zmlx.system`` 与标准库，
numpy 可选），可以被任何子模块安全导入，也是 :class:`Object` /
:class:`HasHandle` / :class:`HasCells` 三个约定的定义处。
``from zmlx.exts._utils import *`` 会把这些名字一并带到 ``zmlx.exts`` 和
``zmlx`` 顶层（包括 ``np``、``app_data`` 等，见文末的 ``_keep``）。

句柄模型（:class:`HasHandle`）
------------------------------
C++ 的类对 Python 只暴露 ``void*`` 句柄（``zml/dll/handle.h`` 的
``handle_ty = void*``）。:class:`HasHandle` 统一封装"谁创建、谁释放"：

- 构造时**不给** ``handle`` → 调用 ``create()`` 新建，并记下 ``release``；
  Python 对象被回收（``__del__``）时调用 ``release(handle)`` 释放 C++ 对象；
- 构造时**给了** ``handle`` → 只保存引用，``release=None``，**不负责释放**
  （借用语义）。这种对象必须在拥有者还活着时使用：拥有者被回收后 C++ 对象
  已被 delete，句柄失效，再用就是访问已释放内存；
- ``handle`` 是只读属性（``c_void_p`` / 整数地址）；``handle_str`` 给 8 位
  十六进制调试串，``__repr__`` 用它；
- ⚠️ ``__del__`` 依赖 CPython 的引用计数/GC 时机，循环引用或解释器退出阶段
  的回收顺序都不保证。**不要**依赖"某个对象什么时候被释放"来安排计算顺序。

``Object.set`` 的限制
---------------------
:class:`Object` 只提供 ``set(**kwargs)``：按 ``dir(self)`` 检查属性名
**必须已存在**，新属性会 ``assert`` 失败（"add new attribution ... is
forbidden"）。普通的 ``obj.xxx = ...`` 仍可新增属性 —— ``set`` 只是"批量改
已有属性"的便捷入口（返回 ``self`` 便于链式调用），不是沙箱。

C++ 侧的属性槽（``zml/attr.h``，与 ``Object.set`` 无关）
--------------------------------------------------------
模型 / Cell / Face / FluData 的"自定义属性"存在 C++ 的
``std::vector<double> _Myattrs`` 里，用整数 ID 索引：

- 未设置 / 已删除的值是哨兵 ``ZML_ATTR_INF = 1.0e200``；``has_attr`` 的判据
  是 ``v * 2 < 1e200``（即有效值必须 < 5e199）；每个对象最多
  ``ZML_ATTR_NMAX = 1000`` 个槽，``set_attr`` 对越界索引**静默忽略**；
- ``get_attr`` 越界 / 缺失返回 ``1.0e200``；Python 侧 ``Seepage`` / ``Cell``
  / ``Face`` 的 ``get_attr`` 默认 ``default_val=None``，所以缺失属性读出来
  是 ``None``（不是 1e200）；
- 键名有前缀约定：``m_`` 模型、``n_`` Cell、``b_`` Face、``f_`` 流体
  （FluData），另有 ``fr_`` 裂缝、``ve_`` 顶点；注册见 ``zml/has_keys.h``
  （``ty + key`` 直接拼接、按前缀各自从 0 编号）。tag 是另一套：
  ``std::set<std::string>``（``zml/has_tags.h``），字符串开关、无值、自动
  去重排序。

指针与所有权（:func:`f64_ptr` / :func:`const_f64_ptr`）
-------------------------------------------------------
- :func:`const_f64_ptr` 用于"只读输入"：``None`` → ``None``；已是
  ``POINTER(c_double)`` 或 ``c_void_p`` 直接转换；带 ``.pointer`` 的容器
  （如 ``Vector``）用它的指针；numpy 数组会
  ``ascontiguousarray(dtype=float64)``（**必要时复制**）后取数据指针。
- :func:`f64_ptr` 用于"要写入 / 读写"：numpy 必须是 **C 连续 + float64**，
  否则 assert 失败（**不复制**）；``Vector`` 等直接给内部缓冲区指针。
- 两者返回的都是**借来的指针**：不带长度、不负责内存管理。C 调用期间必须
  保证宿主对象（numpy 数组 / ``Vector``）还活着；``Vector`` 扩容 / 重新赋值
  （``std::vector`` 重新分配）之后旧指针即失效。
- :func:`get_pointer64` 只是按 ``readonly`` 在两者之间二选一。

路径语义（``app_data.find``）
-----------------------------
``app_data``（``zmlx.system`` 的单例）在这里被**再导出**（因此
``zmlx.app_data`` 可用）。``app_data.find(*name, first=...)`` 按顺序拼路径、
返回第一个存在的：``first`` → 当前工作目录 → 当前目录下的 ``.zml`` 工程
目录 → 应用缓存根目录 → 临时目录 → 自定义路径 → ``sys.path``
（见 ``app_data.get_paths``）。``_dll.load_cdll`` 就是用它找
``zml.dll`` / ``zml.so`` 的（``first`` 传本目录）。

- ``app_data.root(*args)``：缓存根目录下的路径；
- ``app_data.temp(*args)``：缓存根目录下的 ``temp/``；
- ``app_data.proj(*args)``：当前工作目录下的 ``.zml/``；
- 三者都会 ``make_parent``，**调用即建父目录**（有副作用）。

平台判断
--------
``in_windows()`` / ``in_linux()`` / ``in_macos()`` 来自 ``zmlx.system``
（内部是 ``sys.platform`` 判断），在本模块被再导出。模块级常量
``is_windows`` / ``is_linux`` / ``is_macos`` 是**导入时求值**的旧写法
（源码注释已标"后续弃用"），新代码请用函数。

其它约定
--------
- ``IDX_INF = 2147483647``（``int32`` 上界）表示"无效 / 无穷大的序号"；
  :func:`parse_fid` / :func:`parse_fid3` 用它把 ``None`` 或缺失组分补成哨兵；
- :func:`get_index` 做 Python 风格的下标修正（支持负索引），越界返回
  ``None``；:func:`attr_in_range` 用 ``left`` / ``right``（旧参数 ``min`` /
  ``max`` 已弃用，默认 ``±1e100``）做**闭区间**判断；
- :class:`HasCells` 是**鸭子类型** mixin：子类只要有可迭代的 ``self.cells``、
  元素有 ``.pos``，就能用 :func:`get_cells_in_range` /
  :func:`get_cell_property` / :func:`plot_tricontourf` 等方法（不检查类名，
  也不需要 ``cell_number``）；
- :class:`Iterator` 是 ``cells`` 的惰性迭代器：``__getitem__`` 把索引**原样**
  转给底层 ``get``，越界返回 ``None``；是否支持负索引取决于那个 ``get``
  （``Seepage.cells`` 用的 ``get_cell`` 支持 ``-1`` = 最后一个）；
- ``_keep``：把从 ``zmlx.system`` 再导出的名字显式列出的"保留清单"。本模块
  不定义 ``__all__``，``import *`` 会把这些名字带到上层（``zmlx.app_data``
  等历史路径）；``_keep`` 只表明它们是**有意**保留的，不参与任何逻辑。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 句柄模型与借用/拥有语义、
Object.set 的限制、C++ 属性槽与 1e200 哨兵、指针所有权、app_data.find 的
搜索顺序、平台判断与 _keep 的再导出约定。
"""


from zmlx.system import warn
import ctypes
import os

from ctypes import c_void_p, c_double, POINTER
from typing import Any
from typing import Optional, Callable
from typing import Union

from zmlx.system import (app_data, in_linux, in_windows, in_macos, make_parent, read_text, write_text, make_dirs,
                         get_hash, log, sendmail, get_user_data_dir)

_keep = [app_data, in_linux, in_windows, in_macos, make_parent, read_text, write_text, make_dirs, get_hash, log,
         sendmail, get_user_data_dir]

try:
    import numpy as np
except ImportError:
    np = None

# 表征无穷大的序号值
IDX_INF: int = 2147483647


class Object:
    """
    提供受限属性管理的对象基类（``set`` 只能改已有属性）。

    典型子类有两类：

    - **视图对象**：如 ``Seepage.Cell`` / ``Seepage.Face`` / ``Thermal.Cell``
      —— 只保存 ``model`` 引用 + ``index``，自己**不拥有** C++ 内存；``model``
      活着它们才有效；
    - **带句柄的对象**：另见 :class:`HasHandle`（拥有/借用 ``void*`` 句柄）。

    Note:
        ``set`` 用 ``dir(self)`` 做白名单，所以**属性必须已存在**；直接
        ``obj.new_attr = 1`` 仍可新增，``set`` 并不是 ``__slots__``。

    Modified by DeepSeek, 2026-11-20: 补两类典型子类（视图对象 / 带句柄对象）
    与"set 不是沙箱"的说明。
    """

    def set(self, **kwargs):
        """
        批量更新**已存在**的属性；给新属性名会 assert 失败。

        Args:
            **kwargs: 属性名 -> 新值（名字必须在 ``dir(self)`` 里）。

        Returns:
            Object: self（便于链式调用）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与「禁止新增属性」（原为 8 字）。
        """
        current_keys = dir(self)
        for key, value in kwargs.items():
            assert key in current_keys, (f"add new attribution '{key}' "
                                         f"to {type(self).__name__} is forbidden")
            setattr(self, key, value)
        return self


def is_array(o: Any) -> bool:
    """判断对象是否支持类列表访问语义。

    Args:
        o (Any): 待检测对象

    Returns:
        bool: 当对象同时支持__getitem__和__len__协议时返回True
    """
    return hasattr(o, '__getitem__') and hasattr(o, '__len__')


def parse_fid3(fluid_id):
    """自动识别给定的流体 ID 为流体某个组分的 ID。

    Args:
        fluid_id: 流体 ID，可以是单个值或数组。

    Returns:
        tuple: 包含三个整数的元组，表示流体组件的 ID。如果未提供，则返回默认值 (IDX_INF, IDX_INF, IDX_INF)。
    """
    if fluid_id is None:
        return IDX_INF, IDX_INF, IDX_INF
    if is_array(fluid_id):
        count = len(fluid_id)
        assert 0 < count <= 3
        if count == 1:  # 此时，它仍然可能是一个array
            return parse_fid3(fluid_id[0])
        else:
            i0 = fluid_id[0] if 0 < count else IDX_INF
            i1 = fluid_id[1] if 1 < count else IDX_INF
            i2 = fluid_id[2] if 2 < count else IDX_INF
            return i0, i1, i2
    else:
        return fluid_id, IDX_INF, IDX_INF


def parse_fid(fluid_id):
    """自动识别给定的流体 ID 为流体某个组分的 ID。

    Args:
        fluid_id: 流体 ID，可以是单个值或数组。

    Returns:
        list: 流体ID序列
    """
    if fluid_id is None:
        return []
    if is_array(fluid_id):
        if len(fluid_id) == 1:  # 此时，它仍然可能是一个array
            return parse_fid(fluid_id[0])
        else:
            return fluid_id
    else:
        return [fluid_id]


def get_index(index: Optional[int], count: Optional[int] = None) -> Optional[int]:
    """返回修正后的序号，确保返回的序号满足 0 <= index < count。

    Args:
        index (Optional[int]): 原始序号。
        count (Optional[int]): 总数。默认为 None。

    Returns:
        Optional[int]: 修正后的序号。如果无法修正，则返回 None。
    """
    if index is None:
        return None
    if count is None:  # 此时，无法判断index是否越界
        if index >= 0:
            return index
        else:
            return None
    else:
        assert count >= 0
        if index >= 0:
            if index < count:
                return index  # 0 <= index < count
            else:
                return None
        else:
            assert index < 0
            index += count  # index < count
            if index >= 0:
                return index  # 0 <= index < count
            else:
                return None


def attr_in_range(value, *, left=None, right=None, min=None, max=None):
    """
    判断属性值是否落在给定的**闭区间**内（``left <= value <= right``）。

    这是纯 Python 的谓词，不读写 C++ 属性槽；用于在 Python 侧过滤取值
    （典型场景：把 C++ 的 ``1e200`` 哨兵挡在有效范围之外）。

    Args:
        value: 待判断的数值。
        left (float, optional): 下界（含）；``None`` 表示不限制，内部取
            ``-1.0e100``。
        right (float, optional): 上界（含）；``None`` 表示不限制，内部取
            ``1.0e100``。
        min (float, optional): **已弃用**（2025-4-5 后移除），请用 ``left``；
            同时给 ``min`` 和 ``left`` 会 assert 失败。
        max (float, optional): **已弃用**（2025-4-5 后移除），请用 ``right``；
            同时给 ``max`` 和 ``right`` 会 assert 失败。

    Returns:
        bool: 在区间内返回 True。

    Note:
        默认上下界 ``±1e100`` 只是"足够大"，不是 C++ 的 ``ZML_ATTR_INF``
        （``1e200``）；拿默认调用时 ``1e200`` 会返回 False，这正是"缺失
        属性不算有效值"的效果。

    Modified by DeepSeek, 2026-11-20: 补闭区间语义、left/right 默认 ±1e100、
    旧参数 min/max 的弃用与互斥断言，以及它不是 C++ 属性检查函数。
    """
    if min is not None:
        warn(
            'The argument <min> of <_attr_in_range> '
            'will be removed after 2025-4-5, use <left> instead',
            DeprecationWarning, stacklevel=2)
        assert left is None
        left = min

    if max is not None:
        warn(
            'The argument <max> of <_attr_in_range> '
            'will be removed after 2025-4-5, use <right> instead',
            DeprecationWarning, stacklevel=2)
        assert right is None
        right = max

    if left is None:
        left = -1.0e100

    if right is None:
        right = 1.0e100

    return left <= value <= right


def get_distance(p0, p1):
    """计算两个点之间的距离。

    Args:
        p0: 第一个点的坐标。
        p1: 第二个点的坐标。

    Returns:
        float: 两个点之间的距离。
    """
    dist = 0.0
    for i in range(min(len(p0), len(p1))):
        dist += (p0[i] - p1[i]) ** 2
    return dist ** 0.5


def get_os_type() -> str:
    """
    返回操作系统类型字符串 (注意，zml模块仅支持 Windows和Linux两个系统，在Mac系统未测试)
    """
    if in_windows():
        return 'windows'
    elif in_linux():
        return 'linux'
    elif in_macos():
        return 'macos'
    else:
        return 'unknown'


# 是否是Windows系统 (注: 此常量后续弃用，请使用函数 in_windows)
is_windows = in_windows()

# 是否是Linux系统 (注: 此常量后续弃用，请使用函数 in_linux)
is_linux = in_linux()

# 是否是MacOS系统 (注: 此常量后续弃用，请使用函数 in_macos)
is_macos = in_macos()

# Alias of the function < for compatibility with previous code >
makedirs = make_dirs


def check_ipath(path: str, obj=None):
    """在读取文件时检查输入的文件名。

    Args:
        path (str): 文件路径。
        obj: 读取文件的对象。

    Raises:
        AssertionError: 如果路径不是字符串或文件不存在。
    """
    assert isinstance(path, str), f'The given path <{path}> is not string while load {type(obj)}'
    assert os.path.isfile(path), f'The given path <{path}> is not file while load {type(obj)}'


class HasHandle(Object):
    """持有 C++ 句柄（``void*``）的对象的基类 —— 统一「创建 / 借用 / 释放」。

    两种构造方式决定**所有权**：

    - 不给 ``handle``：调用 ``create()`` 新建，记住 ``release``；Python 对象
      被回收时 ``__del__`` 调 ``release(handle)`` —— **拥有**这个 C++ 对象。
    - 给了 ``handle``：只保存引用，``release=None`` —— **借用**，不释放。
      必须在拥有者存活期间使用，否则句柄悬空（见模块文档的「句柄模型」）。

    Args:
        handle: 已有的 C++ 句柄（``c_void_p`` / 整数地址）。给了它就忽略
            ``create`` / ``release``。
        create: 无参工厂，返回新句柄（仅在 ``handle is None`` 时使用）。
        release: 接收句柄的释放函数（仅在自建时使用，通常是
            ``core.del_xxx``）。

    Note:
        - ``handle`` / ``handle_str`` 是只读属性；
        - 子类常见写法：``super().__init__(handle, core.new_xxx,
          core.del_xxx)``，然后按需在 ``handle is None`` 时初始化参数；
        - ⚠️ 释放时机取决于 GC，不要把"对象何时析构"当成确定性行为。

    Modified by DeepSeek, 2026-11-20: 补"拥有 vs 借用"两种构造的所有权规则、
    参数含义与释放时机的不确定性。
    """

    def __init__(self, handle: Optional[c_void_p] = None, create: Optional[Callable] = None,
                 release: Optional[Callable] = None):
        """初始化 HasHandle 对象。

        Args:
            handle: 对象的句柄。如果未提供，则会调用 `create` 方法创建一个新的句柄。
            create: 一个函数，用于创建新的句柄。
            release: 一个函数，用于释放句柄。
        """
        if handle is None:
            assert callable(create) and callable(release)
            self.__handle = create()
            self.__release = release
        else:
            assert handle, 'handle should be not None'
            self.__handle = handle
            self.__release = None

    def __del__(self):
        """在对象被销毁时调用，用于释放句柄。"""
        if callable(self.__release):
            self.__release(self.__handle)

    @property
    def handle(self) -> c_void_p:
        """
        获取对象的句柄。
        Returns:
            对象的句柄。
        """
        return self.__handle

    @property
    def handle_str(self):
        """
        获取对象的句柄的十六进制字符串表示。
        """
        return f'{int(self.handle): 08x}'

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={self.handle_str})'

    def __str__(self) -> str:
        return repr(self)


def get_nearest_cell(model: Any, pos, mask=None):
    """
    找到model中，距离给定的pos最为接近的cell
    """
    if model.cell_number == 0:
        return None

    result = None
    dist = 1.0e100

    # 遍历，找到最接近的cell.
    for cell in model.cells:
        if mask is not None:
            if not mask(cell):  # 只有满足条件的cell才会被检查.
                continue

        # 计算距离
        d = get_distance(cell.pos, pos)
        if result is None or d < dist:
            dist = d
            result = cell  # 更新结果

    # 返回结果
    return result


def get_pos_range(model: Any, dim):
    """
    返回cells在某一个坐标维度上的范围

    参数:
    - model: 网格模型对象
    - dim: 维度索引（0表示x维度，1表示y维度，2表示z维度）

    返回:
    - l_range: 该维度上的最小位置值
    - r_range: 该维度上的最大位置值

    异常:
    - 断言错误: 如果模型中的单元格数量小于等于0，或者维度索引不在[0, 2]范围内
    """
    assert model.cell_number > 0
    assert 0 <= dim <= 2
    l_range, r_range = 1e100, -1e100
    for c in model.cells:
        p = c.pos[dim]
        l_range = min(l_range, p)
        r_range = max(r_range, p)
    return l_range, r_range


def get_cells_in_range(model: Any, xr=None, yr=None, zr=None,
                       center=None, radi=None):
    """
    返回在给定的坐标范围内的所有的cell. 其中xr为x坐标的范围，yr为y坐标的范围，zr为
    z坐标的范围。当某个范围为None的时候，则不检测.

    参数:
    - model: 网格模型对象
    - xr: x坐标范围（可选）
    - yr: y坐标范围（可选）
    - zr: z坐标范围（可选）
    - center: 中心点坐标（可选）
    - radi: 半径（可选）

    返回:
    - cells: 在给定范围内的单元格列表

    异常:
    - 无异常抛出
    """
    if xr is None and yr is None and zr is None and center is not None and radi is not None:
        cells = []
        for c in model.cells:
            if get_distance(center, c.pos) <= radi:
                cells.append(c)
        return cells
    ranges = (xr, yr, zr)
    cells = []
    for c in model.cells:
        out_of_range = False
        for i in range(len(ranges)):
            r = ranges[i]
            if r is not None:
                p = c.pos[i]
                if p < r[0] or p > r[1]:
                    out_of_range = True
                    break
        if not out_of_range:
            cells.append(c)
    return cells


def get_cell_mask(model: Any, xr=None, yr=None, zr=None):
    """
    返回给定坐标范围内的cell的index。主要用来辅助绘图。since 2024-6-12

    参数:
    - model: 网格模型对象
    - xr: x坐标范围（可选）
    - yr: y坐标范围（可选）
    - zr: z坐标范围（可选）

    返回:
    - mask: 在给定范围内的单元格索引列表

    异常:
    - 无异常抛出
    """

    def get_(v, r):
        """
        根据给定的值和范围生成一个布尔掩码。

        参数:
        - v: 值的列表
        - r: 范围（可选）

        返回:
        - mask: 布尔掩码列表
        """
        if r is None:
            return [True] * len(v)  # 此时为所有
        else:
            return [r[0] <= v[i] <= r[1] for i in range(len(v))]

    v_pos = [c.pos for c in model.cells]
    # 三个方向分别的mask
    x_mask = get_([pos[0] for pos in v_pos], xr)
    y_mask = get_([pos[1] for pos in v_pos], yr)
    z_mask = get_([pos[2] for pos in v_pos], zr)

    # 返回结果
    return [x_mask[i] and y_mask[i] and z_mask[i] for i in range(len(x_mask))]


def get_cell_pos(model: Any, index=(0, 1, 2)):
    """
    从网格模型中获取指定索引的单元格位置信息

    参数:
    - model: 网格模型对象
    - index: 索引元组，默认为 (0, 1, 2)，表示获取 x、y、z 坐标

    返回:
    - results: 包含指定索引位置信息的元组

    异常:
    - 无异常抛出
    """
    vpos = [cell.pos for cell in model.cells]
    results = []
    for i in index:
        results.append([pos[i] for pos in vpos])
    return tuple(results)


def get_cell_property(model: Any, get):
    """
    从网格模型中获取每个单元格的指定属性值

    参数:
    - model: 网格模型对象
    - get: 用于获取单元格属性的函数

    返回:
    - results: 包含每个单元格属性值的列表

    异常:
    - 无异常抛出
    """
    return [get(cell) for cell in model.cells]


def plot_tricontourf(model: Any, get, caption=None, gui_only=False, title=None,
                     triangulation=None,
                     fname=None, dpi=300):
    """
    绘制网格模型中每个单元格的指定属性值的三角剖分等值线图。

    参数:
    - model: 网格模型对象
    - get: 用于获取单元格属性的函数
    - caption: 图形标题（可选）
    - gui_only: 是否仅在图形用户界面中显示（可选）
    - title: 图形标题（可选）
    - triangulation: 三角剖分对象（可选）
    - fname: 保存文件名（可选）
    - dpi: 图像分辨率（可选）

    返回:
    - 无返回值

    异常:
    - 无异常抛出
    """
    from zmlx.fig import tricontourf, plot2d
    from zmlx.ui import gui

    if gui_only and not gui.exists():
        return
    z = [get(cell) for cell in model.cells]
    if triangulation is None:
        pos = [cell.pos for cell in model.cells]
        x = [p[0] for p in pos]
        y = [p[1] for p in pos]
        o = tricontourf(x=x, y=y, z=z, triangulation=None, levels=20, cmap='coolwarm')
    else:
        o = tricontourf(z=z, triangulation=triangulation, levels=20, cmap='coolwarm')

    plot2d(o, xlabel='x/m', ylabel='y/m', aspect='equal', title=title,
           caption=caption, gui_only=gui_only, fname=fname, dpi=dpi)


class HasCells(Object):
    """
    带 Cell 集合的对象基类：把模块级的几何/绘图函数挂成方法，供模型与几何体复用。

    子类需要提供可迭代的 ``cells``（每个元素有 ``pos``），具体接口见
    :func:`get_cells_in_range` / :func:`get_cell_property` 等模块函数。

    Modified by DeepSeek, 2026-11-20: 补类文档（此前无）。
    """

    def get_pos_range(self, dim):
        """
        返回所有 Cell 在 ``dim``（0/1/2 = x/y/z）方向上的坐标范围。

        Args:
            dim: 维度序号。

        Returns:
            (min, max) 二元组

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        return get_pos_range(self, dim)

    def get_cells_in_range(self, *args, **kwargs):
        """
        返回落在给定坐标范围内的 Cell 索引（参数见 :func:`get_cells_in_range`）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        return get_cells_in_range(self, *args, **kwargs)

    def get_cell_pos(self, *args, **kwargs):
        """
        返回指定 Cell 的坐标（参数见 :func:`get_cell_pos`）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        return get_cell_pos(self, *args, **kwargs)

    def get_cell_property(self, *args, **kwargs):
        """
        逐个 Cell 读取某个属性的值（参数见 :func:`get_cell_property`）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        return get_cell_property(self, *args, **kwargs)

    def plot_tricontourf(self, *args, **kwargs):
        """
        用 Cell 的中心画三角网格填色图（参数见 :func:`plot_tricontourf`）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        plot_tricontourf(self, *args, **kwargs)


class Iterator:
    """迭代器类，用于遍历模型中的元素。

    Attributes:
        __model: 模型对象。
        __index: 当前迭代的索引。
        __count: 模型中元素的总数。
        __get: 获取元素的函数。

    Args:
        model: 要迭代的模型对象。
        count: 模型中元素的总数。
        get: 一个函数，用于获取模型中指定索引位置的元素。
    """

    def __init__(self, model: Any, count: int, get: Callable[[Any, int], Any]):
        """初始化迭代器对象。

        Args:
            model (Any): 要迭代的模型对象。
            count (int): 模型中元素的总数。
            get (Callable[[Any, int], Any]): 一个函数，用于获取模型中指定索引位置的元素。
        """
        self.__model = model
        self.__index = 0
        self.__count = count
        self.__get = get

    def __iter__(self) -> 'Iterator':
        """返回迭代器对象本身。

        Returns:
            Iterator: 迭代器对象本身。
        """
        self.__index = 0
        return self

    def __next__(self) -> Any:
        """返回下一个元素，如果没有更多元素则抛出 StopIteration 异常。

        Returns:
            下一个元素。

        Raises:
            StopIteration: 如果没有更多元素。
        """
        if self.__index < self.__count:
            cell = self.__get(self.__model, self.__index)
            self.__index += 1
            return cell
        else:
            raise StopIteration()

    def __len__(self) -> int:
        """返回模型中元素的总数。

        Returns:
            int: 模型中元素的总数。
        """
        return self.__count

    def __getitem__(self, ind: int) -> Any:
        """返回指定索引位置的元素。

        Args:
            ind (int): 索引位置。

        Returns:
            指定索引位置的元素。
        """
        if ind < self.__count:
            return self.__get(self.__model, ind)
        else:
            return None


def const_f64_ptr(arr):
    """
    对于给定的Array，返回一个POINTER(c_double)，指向它的内存地址.
    返回的这个地址主要用于“读取”
    Args:
        arr: 需要获得内存地址的Array

    Returns:
        POINTER(c_double) or None: 一个只读的指针.

    Note:
        - 接受：``None`` / ``POINTER(c_double)`` / ``c_void_p`` / 带
          ``.pointer`` 的容器（如 ``Vector``）/ numpy 数组 / 普通序列。
        - numpy 数组会先 ``ascontiguousarray(dtype=float64)`` —— 需要时
          **复制**一份，返回的指针指向这份（可能新建的）数组；所以不要改
          原数组后再指望指针内容同步。
        - 没有 numpy 时，普通序列会被拷进一个临时 ctypes 数组，指针通过
          ``_objects`` 持有它（返回值活着指针就有效）。
        - ⚠️ 指针是**借来的**：不带长度、不负责内存管理；C 调用期间必须
          保证宿主对象还活着。``Vector`` 重新分配（扩容 / 重新赋值）后旧
          指针失效。
        - "只读"是**约定**：C 签名仍是 ``double*``，内核只是不写它。

    Modified by DeepSeek, 2026-11-20: 补可接受的输入类型、numpy 的转换/复制、
    无 numpy 时的临时缓冲，以及"借来的指针、不延长寿命"。
    """
    if arr is None:
        return None

    if isinstance(arr, POINTER(c_double)):
        return arr

    if isinstance(arr, c_void_p):
        return ctypes.cast(arr, POINTER(c_double))

    if hasattr(arr, 'pointer'):
        return arr.pointer

    # 下面，处理numpy的数组
    if np is not None:
        arr = np.ascontiguousarray(arr, dtype=np.float64)
        return arr.ctypes.data_as(POINTER(c_double))
    else:  # 没有安装numpy，只能使用ctypes
        temp = (ctypes.c_double * len(arr))(*arr)
        p = ctypes.cast(temp, ctypes.POINTER(ctypes.c_double))
        return p


def f64_ptr(arr):
    """
    对于给定的Array，返回一个POINTER(c_double)，指向它的内存地址.
    返回的内容是可“读写”的
    Args:
        arr: 需要获得内存地址的Array

    Returns:
        POINTER(c_double) or None: 一个可供读写的内存地址

    Raises:
        AssertionError: numpy 数组不是 C 连续，或 dtype 不是 ``float64``。
        ValueError: 没有 numpy 且对象也不是 ``POINTER(c_double)`` /
            ``c_void_p`` / 带 ``.pointer`` 的容器。

    Note:
        - 与 :func:`const_f64_ptr` 不同：numpy 分支**不做转换、不复制**，
          直接要求"C 连续 + float64"（内核会直接写这块内存）。
        - 返回的是**内部缓冲区指针**：不复制、不带长度、不负责内存管理。
          ``Vector`` 扩容 / 重新赋值会让 ``std::vector`` 重新分配，旧指针
          随即失效；C 调用期间必须保证宿主对象活着。
        - 空容器可能返回 ``None``（例如 ``Vector.pointer`` 对空向量返回
          ``None``），传给内核前请自行判空。

    Modified by DeepSeek, 2026-11-20: 补 Raises、"不复制/必须 C 连续 +
    float64"、重新分配即失效，以及空容器返回 None。
    """
    if arr is None:
        return None

    if isinstance(arr, POINTER(c_double)):
        return arr

    if isinstance(arr, c_void_p):
        return ctypes.cast(arr, POINTER(c_double))

    if hasattr(arr, 'pointer'):
        return arr.pointer

    # 下面，处理numpy的数组
    if np is not None:
        assert isinstance(arr, np.ndarray), "Input must be a NumPy array"
        assert arr.flags.c_contiguous, "Array must be C-contiguous"
        assert arr.dtype == np.float64, \
            f"Array dtype must be float64, but got {arr.dtype}"
        return arr.ctypes.data_as(POINTER(c_double))
    else:
        raise ValueError(
            f"Can not convert to POINTER(c_double). type is {type(arr)}")


def get_pointer64(arr, readonly: bool = False):
    """将NumPy数组转换为C语言双精度指针。

    Args:
        arr (Union[np.ndarray, Vector]): 输入数据容器，支持以下类型：
            - dtype为float64的NumPy数组
            - 包含pointer属性的Vector对象
        readonly: 是否返回只读指针，默认为False

    Returns:
        POINTER(c_double) or None: 指向连续内存的指针

    Raises:
        ValueError: 输入类型不匹配时抛出
        AssertionError: 当NumPy数组dtype不是float64时抛出
    """
    if readonly:
        return const_f64_ptr(arr)
    else:
        return f64_ptr(arr)


class SelfPath:
    """
    返回基于当前文件的路径
    """

    def __init__(self, this_file):
        self.this_dir = os.path.dirname(os.path.abspath(this_file))

    def __call__(self, *args, mkdir: bool = False) -> str:
        res = os.path.join(self.this_dir, *args)
        if isinstance(res, str):
            if mkdir:
                make_parent(res)
            return res
        else:
            return ""
