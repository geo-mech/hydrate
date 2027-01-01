"""渗流模型的连接拓扑：``SeepageTopology``（由 ``zml.dll`` 导出）。

Python 层把它定义为渗流模型（:class:`Seepage`）的连接关系：**node** 是控制体
（Seepage 的 Cell），**link** 连接两个 node（Seepage 的 Face）。本模块把这个类导出到
Python，可以独立建图、查询邻接、增删 node / link，也可以与 :class:`Seepage` 之间拷入拷出：
``Seepage.get_topology()`` / ``Seepage.set_topology(topo)``。

**实现出处与命名**：内核 ``zml::pnw::topology_ty``。``pnw`` 是内核的历史命名（最早用于
孔隙网络模型），C 导出名仍是 ``pnw_topology_*``；在 Python 层它只是 Cell / Face 的连接图，
与孔隙网络模型无关。

**实现出处**：导出（``pnw_topology_*``、``seepage_get_topology``、``seepage_set_topology``）
由 ``zml.dll``（Linux 为 ``zml.so``）提供，本模块与 :class:`Seepage` 共用同一个内核库
（``zmlx.exts._dll.core``）；内核库过旧、缺少这些导出时，构造与操作抛 ``RuntimeError``。

**所有权**：``SeepageTopology()`` 新建时拥有内核对象，Python 对象回收时释放；
``Seepage.get_topology()`` 返回的是**拷贝**（独立对象，修改它不影响模型），要让修改生效
须调用 ``Seepage.set_topology(topo)``。

**与 Seepage 的规模约束与副作用（重要）**：``set_topology`` 要求 node 数等于 Cell 数、
link 数等于 Face 数，否则抛 ``RuntimeError`` 且模型不变。通过校验后它替换连接关系并
**把每个 Cell / Face 重置为默认值**——流体、孔隙、导流、驱动势、自定义属性全部清空（这是内核
``data_ty::set_topology`` 的既有行为，与 ``apply_geometry`` 从几何建模型是同一个调用）。
因此 ``set_topology`` 的用途是**先装骨架、再填物性**，不是在保留物性的前提下改连接关系；
要在已有模型上改连接而保留物性，调用方需自己先导出各 Cell / Face 的数据，``set_topology``
后再按新的编号写回。

**remove 的返回值**：删除 link / node 时，内核会把最后一个元素搬过来填坑；返回的
``opers`` 列表告诉调用方要对自己的逐 link / 逐 node 数据做同样的搬运：每个元素是
``('copy_back', i)``（把最后一个搬到位置 ``i``）或 ``('pop_back', 0)``（去掉最后一个；第二个值无意义，取内核缺省的 0）。

需要 ``zml.dll`` / ``zml.so`` 含 ``pnw_topology_create`` 等导出（2026-12-31 起的内核库）；
导出不全时抛 ``RuntimeError``。

Created by ZCode, 2026-12-31
Modified by Codex, 2027-01-01: Check indices before unsigned conversion and reset cached solvers after rewiring.
"""

import sys
from ctypes import POINTER, byref, c_char_p, c_double, c_int, c_int64, c_size_t, c_void_p, sizeof
from operator import index
from typing import Any, List, Optional, Tuple

from zmlx.exts._dll import core
from zmlx.exts._utils import HasHandle, np

__all__ = ['SeepageTopology']

_MISSING = 'zml.dll / zml.so 未加载：SeepageTopology 需要与 Seepage 相同的内核库。'
_KERNEL_HINT = 'zml.dll / zml.so 不支持 {name}，请使用 2026-12-31 之后构建的内核库'
_NO_LINK = 2 ** (8 * sizeof(c_size_t)) - 1  # std::numeric_limits<std::size_t>::max()


def _declare(name: str, restype, *argtypes) -> None:
    core.use(restype, name, *argtypes)


if core.has_dll():
    _declare('new_pnw_topology', c_void_p)
    _declare('del_pnw_topology', None, c_void_p)
    _declare('pnw_topology_save', None, c_void_p, c_char_p)
    _declare('pnw_topology_load', None, c_void_p, c_char_p)
    _declare('pnw_topology_create', c_int, c_void_p, c_size_t, c_void_p, c_void_p, c_size_t)
    _declare('pnw_topology_get_node_number', c_size_t, c_void_p)
    _declare('pnw_topology_get_link_number', c_size_t, c_void_p)
    _declare('pnw_topology_get_coord_number', c_double, c_void_p)
    _declare('pnw_topology_get_links', c_size_t, c_void_p, c_void_p, c_void_p)
    _declare('pnw_topology_get_node_adj', c_size_t, c_void_p, c_size_t, c_void_p, c_void_p)
    _declare('pnw_topology_get_node_link_number', c_size_t, c_void_p, c_size_t)
    _declare('pnw_topology_get_link', c_int, c_void_p, c_size_t, c_void_p, c_void_p)
    _declare('pnw_topology_get_link_id', c_size_t, c_void_p, c_size_t, c_size_t)
    _declare('pnw_topology_add_node', c_size_t, c_void_p)
    _declare('pnw_topology_add_link', c_size_t, c_void_p, c_size_t, c_size_t)
    _declare('pnw_topology_link', c_size_t, c_void_p, c_size_t, c_size_t)
    _declare('pnw_topology_remove_link', c_size_t, c_void_p, c_size_t, c_void_p, c_size_t)
    _declare('pnw_topology_remove_links_of_node', c_size_t, c_void_p, c_size_t, c_void_p, c_size_t)
    _declare('pnw_topology_remove_node', c_size_t, c_void_p, c_size_t, c_void_p, c_size_t)
    _declare('pnw_topology_clear', None, c_void_p)
    _declare('seepage_get_topology', c_int, c_void_p, c_void_p)
    _declare('seepage_set_topology', c_int, c_void_p, c_void_p)
else:
    pass  # _dll.core has already warned; every call below raises through _require()


def _require(name: str):
    if not core.has_dll():
        raise RuntimeError(_MISSING)
    if core.is_null_func(name) or name not in core.get_dll_funcs():
        raise RuntimeError(_KERNEL_HINT.format(name=name))
    return getattr(core, name)


def _numpy():
    if np is None:
        raise RuntimeError('SeepageTopology 需要 numpy')
    return np


def _size_ptr(a):
    return None if a is None else a.ctypes.data_as(POINTER(c_size_t))


def _valid_index(value: int) -> bool:
    """A node index must leave room for the native node count (index + 1).

    Created by Codex, 2027-01-01
    """
    return 0 <= index(value) < sys.maxsize


def _index_array(arr, name: str, size: Optional[int] = None):
    """一维非负整数数组，uint64 / size_t 兼容。

    Modified by Codex, 2027-01-01: Accept empty sequences and reject overflowing node indices.
    """
    numpy = _numpy()
    a = numpy.asarray(arr)
    if a.ndim != 1 or (a.size and a.dtype.kind not in 'iu'):
        raise ValueError(f'{name} 必须是一维整数数组')
    # Validate before the unsigned conversion: -1 would wrap to 2**64 - 1.
    if a.size and int(a.min()) < 0:
        raise ValueError(f'{name} 不能为负')
    if a.size and int(a.max()) >= sys.maxsize:
        raise ValueError(f'{name} 索引过大')
    a = numpy.require(a, dtype=numpy.uintp, requirements=['C', 'A'])
    if size is not None and a.shape[0] != size:
        raise ValueError(f'{name} 的长度应为 {size}，实际为 {a.shape[0]}')
    return a


def _opers_from(buf, count: int) -> List[Tuple[str, int]]:
    kinds = {0: 'copy_back', 1: 'pop_back'}
    return [(kinds.get(int(buf[2 * i]), str(int(buf[2 * i]))), int(buf[2 * i + 1]))
            for i in range(count)]


class SeepageTopology(HasHandle):
    """渗流模型的连接拓扑：node / link。对应内核 ``pnw::topology_ty``（历史命名）。

    Attributes:
        handle: 内核句柄（只读）。

    Created by ZCode, 2026-12-31
    """

    def __init__(self, handle: Optional[c_void_p] = None):
        """
        Args:
            handle: 已有的内核句柄；``None`` 时新建一个空图（Python 对象拥有它）。
        """
        _require('new_pnw_topology')
        super().__init__(handle, core.new_pnw_topology, core.del_pnw_topology)

    @classmethod
    def from_links(cls, first, second, *, node_number: Optional[int] = None) -> 'SeepageTopology':
        """由 link 的两端索引一次建成整张图。

        Args:
            first (ndarray): 每条 link 的第一个 node 索引。
            second (ndarray): 每条 link 的第二个 node 索引，与 ``first`` 等长。
            node_number (int, optional): node 总数；``None`` 时取 ``max(first, second) + 1``
                （孤立 node 需要显式给出更大的数）。

        Returns:
            SeepageTopology: 新建的图。

        Created by ZCode, 2026-12-31
        Modified by Codex, 2027-01-01: Reject counts outside the native container range.
        """
        f = _index_array(first, 'first')
        s = _index_array(second, 'second', f.shape[0])
        n = int(node_number) if node_number is not None else (int(max(f.max(), s.max())) + 1 if f.size else 0)
        if not 0 <= n <= sys.maxsize:
            raise ValueError('node_number 超出有效范围')
        if f.size and n <= int(max(f.max(), s.max())):
            raise ValueError('node_number 小于 link 中最大的 node 索引')
        topo = cls()
        code = int(_require('pnw_topology_create')(topo.handle, c_size_t(n), _size_ptr(f), _size_ptr(s), c_size_t(f.size)))
        if code != 0:
            raise RuntimeError(f'建图失败（返回码 {code}）')
        return topo

    # ------------------------------------------------------------------ 查询
    @property
    def node_number(self) -> int:
        """node 的个数。"""
        return int(_require('pnw_topology_get_node_number')(self.handle))

    @property
    def link_number(self) -> int:
        """link 的个数。"""
        return int(_require('pnw_topology_get_link_number')(self.handle))

    @property
    def coord_number(self) -> float:
        """平均每个 node 上的 link 数（配位数）；空图为 0。"""
        return float(_require('pnw_topology_get_coord_number')(self.handle))

    def empty(self) -> bool:
        """既无 node 也无 link 时为 True。"""
        return self.node_number == 0 and self.link_number == 0

    def get_links(self) -> Tuple[Any, Any]:
        """所有 link 的两端。

        Returns:
            tuple: ``(first, second)``，两个形状 ``(link_number,)`` 的 uint64 数组。

        Created by ZCode, 2026-12-31
        """
        n = self.link_number
        numpy = _numpy()
        first, second = numpy.empty(n, dtype=numpy.uint64), numpy.empty(n, dtype=numpy.uint64)
        _require('pnw_topology_get_links')(self.handle, _size_ptr(first), _size_ptr(second))
        return first, second

    def get_link(self, link_id: int) -> Tuple[int, int]:
        """第 ``link_id`` 条 link 的两端 node 索引。

        Created by ZCode, 2026-12-31
        Modified by Codex, 2027-01-01: Reject indices that would wrap in size_t.
        """
        if not _valid_index(link_id):
            raise RuntimeError(f'link_id 无效：{link_id}')
        a, b = c_size_t(), c_size_t()
        code = int(_require('pnw_topology_get_link')(self.handle, c_size_t(link_id), byref(a), byref(b)))
        if code != 0:
            raise RuntimeError(f'link_id 无效：{link_id}')
        return int(a.value), int(b.value)

    def get_node_adj(self, node_id: int) -> Tuple[Any, Any]:
        """某个 node 的邻接：相邻的 node 索引与到达它们的 link 索引（顺序对应）。

        Returns:
            tuple: ``(node_ids, link_ids)``，两个形状 ``(k,)`` 的 uint64 数组，k 为该 node 的 link 数。

        Created by ZCode, 2026-12-31
        Modified by Codex, 2027-01-01: Reuse the checked adjacency count.
        """
        k = self.get_node_link_number(node_id)
        numpy = _numpy()
        nodes, links = numpy.empty(k, dtype=numpy.uint64), numpy.empty(k, dtype=numpy.uint64)
        _require('pnw_topology_get_node_adj')(self.handle, c_size_t(node_id), _size_ptr(nodes), _size_ptr(links))
        return nodes, links

    def get_node_link_number(self, node_id: int) -> int:
        """某个 node 上的 link 数。

        Modified by Codex, 2027-01-01: Reject indices that would wrap in size_t.
        """
        if not _valid_index(node_id):
            raise RuntimeError(f'node_id 无效：{node_id}')
        k = int(_require('pnw_topology_get_node_link_number')(self.handle, c_size_t(node_id)))
        if k == _NO_LINK:
            raise RuntimeError(f'node_id 无效：{node_id}')
        return k

    def get_link_id(self, node_id0: int, node_id1: int) -> int:
        """两个 node 之间 link 的索引；不存在（或两索引相同 / 越界）时返回 -1。

        Modified by Codex, 2027-01-01: Check both indices before unsigned conversion.
        """
        if not _valid_index(node_id0) or not _valid_index(node_id1):
            return -1
        i = int(_require('pnw_topology_get_link_id')(self.handle, c_size_t(node_id0), c_size_t(node_id1)))
        return -1 if i == _NO_LINK else i

    # ------------------------------------------------------------------ 修改
    def add_node(self) -> int:
        """添加一个孤立 node，返回它的索引。"""
        return int(_require('pnw_topology_add_node')(self.handle))

    def add_link(self, node_id0: int, node_id1: int) -> int:
        """在两个**已存在**的 node 之间加 link；已有则返回已有 link 的索引。

        Returns:
            int: link 索引；两索引相同或越界时返回 -1（不改动图）。

        Modified by Codex, 2027-01-01: Check both indices before unsigned conversion.
        """
        if not _valid_index(node_id0) or not _valid_index(node_id1):
            return -1
        i = int(_require('pnw_topology_add_link')(self.handle, c_size_t(node_id0), c_size_t(node_id1)))
        return -1 if i == _NO_LINK else i

    def link(self, node_id0: int, node_id1: int) -> int:
        """连接两个 node，必要时自动创建 node。两索引相同或索引无效时返回 -1。

        Modified by Codex, 2027-01-01: Prevent unsigned wraparound in native auto-resize.
        """
        if not _valid_index(node_id0) or not _valid_index(node_id1):
            return -1
        i = int(_require('pnw_topology_link')(self.handle, c_size_t(node_id0), c_size_t(node_id1)))
        return -1 if i == _NO_LINK else i

    def _remove(self, name: str, node_or_link_id: int, max_opers: int) -> List[Tuple[str, int]]:
        """Modified by Codex, 2027-01-01: Ignore invalid indices before native removal."""
        if not _valid_index(node_or_link_id):
            return []
        numpy = _numpy()
        buf = numpy.empty(2 * max(max_opers, 1), dtype=numpy.int64)
        n = int(_require(name)(self.handle, c_size_t(node_or_link_id), buf.ctypes.data_as(POINTER(c_int64)), c_size_t(max_opers)))
        if n == _NO_LINK:
            raise RuntimeError(f'{name} 失败')
        return _opers_from(buf, n)

    def remove_link(self, link_id: int) -> List[Tuple[str, int]]:
        """删除一条 link；返回调用方应对逐 link 数据做的搬运（见模块说明）。link 不存在时返回 []。"""
        return self._remove('pnw_topology_remove_link', link_id, 2)

    def remove_links_of_node(self, node_id: int) -> List[Tuple[str, int]]:
        """删除某个 node 上的全部 link；返回对逐 link 数据的搬运。node 不存在时返回 []。"""
        k = self.get_node_link_number(node_id) if 0 <= node_id < self.node_number else 0
        return self._remove('pnw_topology_remove_links_of_node', node_id, 2 * k)

    def remove_node(self, node_id: int) -> List[Tuple[str, int]]:
        """删除一个**孤立**的 node（有 link 的 node 不动，返回 []）；返回对逐 node 数据的搬运。"""
        return self._remove('pnw_topology_remove_node', node_id, 2)

    def clear(self) -> None:
        """删除全部 node 与 link。"""
        _require('pnw_topology_clear')(self.handle)

    # ------------------------------------------------------------------ 存取
    def save(self, path: str) -> None:
        """把图存到文件（内核序列化格式）。"""
        _require('pnw_topology_save')(self.handle, path.encode('utf-8'))

    def load(self, path: str) -> None:
        """从文件读入图（替换现有内容）。"""
        _require('pnw_topology_load')(self.handle, path.encode('utf-8'))

    def summary(self) -> str:
        """形如 ``node_number = N, link_number = M, coord_number = C`` 的概要。"""
        return f'node_number = {self.node_number}, link_number = {self.link_number}, coord_number = {self.coord_number}'

    def __repr__(self) -> str:
        return f'<SeepageTopology {self.summary()}>'


def get_topology(model) -> SeepageTopology:
    """把 Seepage 模型的连接关系**拷贝**到一个独立的 :class:`SeepageTopology`。

    Args:
        model (Seepage): 渗流模型。

    Returns:
        SeepageTopology: 独立的图；修改它不影响模型。

    Created by ZCode, 2026-12-31
    """
    from zmlx.exts._seepage import Seepage
    if not isinstance(model, Seepage):
        raise TypeError('model 必须是 Seepage')
    topo = SeepageTopology()
    code = int(_require('seepage_get_topology')(model.handle, topo.handle))
    if code != 0:
        raise RuntimeError(f'读取拓扑失败（返回码 {code}）')
    return topo


def set_topology(model, topo: SeepageTopology) -> None:
    """用独立的图替换 Seepage 模型的连接关系，并把每个 Cell / Face 重置为默认值。

    node 数须等于 Cell 数、link 数须等于 Face 数，且每条 link 连接两个不同的已有 node，
    否则抛 ``RuntimeError`` 且模型不变。**通过校验后物性被清空**：流体、孔隙、导流、
    驱动势、自定义属性全部回到默认值（内核 ``data_ty::set_topology`` 的既有行为）。
    用途是先装骨架、再填物性；要在已有模型上改连接而保留物性，先导出数据、调用后再写回。
    模型内置的流动和传热求解器会自动重置。若自行持有独立的求解器，复用前请调用其
    ``reset()``，以免继续使用旧的连接关系。

    Args:
        model (Seepage): 渗流模型（被修改）。
        topo (SeepageTopology): 新的连接图。

    Created by ZCode, 2026-12-31
    Modified by Codex, 2027-01-01: Reset cached flow and thermal solvers only after successful replacement.
    """
    from zmlx.exts._seepage import Seepage
    if not isinstance(model, Seepage):
        raise TypeError('model 必须是 Seepage')
    if not isinstance(topo, SeepageTopology):
        raise TypeError('topo 必须是 SeepageTopology')
    code = int(_require('seepage_set_topology')(model.handle, topo.handle))
    if code != 0:
        raise RuntimeError(
            f'设置拓扑失败：node 数 / link 数（{topo.node_number} / {topo.link_number}）'
            f'须等于模型的 Cell 数 / Face 数（{model.cell_number} / {model.face_number}）')
    # Both solvers detect size changes only. Rewiring preserves both counts.
    for key, solver_type in (('flow_sol', Seepage.FlowSol), ('thermal_sol', Seepage.ThermalSol)):
        solver = model.temps.get(key)
        if isinstance(solver, solver_type):
            solver.reset()
