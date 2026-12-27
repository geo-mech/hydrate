"""网格绑定：Mesh3 / SeepageMesh / ElementMap / Groups.

发布包里只有 Python（不含内核），本模块是内核的绑定层，所以下面把
内核的数据结构、单位与索引规则写清楚——只看 docstring 也能理解语义。

实现：内核（内核库），源码不随 pip 包发布；下面只写数据结构与语义。

数据布局
--------
``Mesh3`` 是四张数组 + 一张邻接表，元素之间**只存下标**、没有指针::

    nodes  : vector<node_ty>   每个节点 = pos(3 个 double) + attrs
    links  : vector<link_ty>   只有 attrs
    faces  : vector<face_ty>   只有 attrs
    bodies : vector<body_ty>   只有 attrs
    topology : node → (link/face/body id 列表)
               link → (node/face/body id 列表)
               face → (node/link/body id 列表)
               body → (node/link/face id 列表)

也就是说 Link / Face / Body **不缓存几何量**：:attr:`Mesh3.Link.length`、
:attr:`Mesh3.Face.area`、:attr:`Mesh3.Body.volume` 都是调用时现算的派生量
（面用扇形三角剖分、体用"面三角形 + 体中心"的四面体求和）。改了节点坐标，
这些量立刻跟着变，没有也不需要"更新"接口。

``SeepageMesh`` 是两张数组：``nodes`` 就是 Cell（``pos`` + ``volume`` +
attrs），``bonds`` 就是 Face（``length`` + ``area`` + attrs）；拓扑只剩
``vector<pair<size_t, size_t>>`` 的端点对和每个 cell 的邻接下标。所以一个
Face 恒连接 2 个 Cell，两个 Cell 之间最多一条 Face（重复连接返回已有的）。

``Groups`` 直接就是 ``std::vector<std::vector<std::size_t>>``；``ElementMap``
是 ``std::vector<element_ty>``，每个元素是一组 ``(源索引, 归一化权重)``。

单位
----
坐标与长度 **m**、面积 **m²**、体积 **m³**，全部 SI（米制）；本模块不做任何
单位换算，给什么单位就按什么单位算。时间、质量等量不在本模块。

索引规则
--------
* 所有下标 **0 起、连续**（``0 .. n-1``）；删除元素后内核会压缩索引，仍然
  连续。
* Python 侧的 ``get_node / get_link / get_face / get_body / get_cell`` 支持
  **负索引**（``-1`` = 最后一个），越界返回 ``None``（不抛 ``IndexError``）。
  归一化在 :func:`zmlx.exts._utils.get_index` 里做。例外：
  :meth:`SeepageMesh.Cell.get_face` 与 :meth:`SeepageMesh.Cell.get_cell` 越界时
  会抛 ``ctypes.ArgumentError``（它们把 ``None`` 直接传给了 ``c_size_t``），
  见各自文档。
* ``Mesh3.Node.get_link(i)`` / ``get_face(i)`` / ``get_body(i)``（以及 Link /
  Face / Body 上的同类方法）里的 ``i`` 是**邻接表中第 i 项**，不是全局 id；
  要全局 id 请读返回对象的 ``.index``。
* 内核哨兵：``std::numeric_limits<size_t>::max()`` 表示"没有/失败"（本层经
  ``get_index`` 变成 ``None``）；自定义属性的"无效"值是 ``1.0e200``
  （``ZML_ATTR_INF``）。

所有权与生命周期
----------------
* ``Mesh3()`` / ``SeepageMesh()`` / ``ElementMap()`` / ``Groups()`` /
  ``HasKeys()`` 自己 ``new`` 一个内核对象，``__del__`` 时 ``del_*`` 释放。
* 传 ``handle=`` 构造的对象是**借用**（``HasHandle`` 不再释放它）：
  ``Groups.get`` 的 ``UintVector``、``Mesh3._get_keys`` 的 ``HasKeys``、
  ``FileMap.buffer`` 返回的 ``String`` 都属于这一类。宿主被释放或重新分配后，
  这些句柄立即悬空。
* ``Node / Link / Face / Body / Cell / Element`` 只是 ``(model, index)`` 的
  轻量视图：不增加引用计数、不持有内核内存。**删除 / 压缩 / clear / load
  之后，之前取到的视图的 ``index`` 可能已指向别的元素**（见各 ``del_*``
  与 :meth:`SeepageMesh.clear` 的 Notes）。
* ``save`` / ``load`` 是整体序列化：加载会**替换**对象内容。``Mesh3`` 的
  属性名注册表（``has_keys_ty``）随网格一起存（``mesh3_ty`` 的序列化
  version ≥ 1）；``SeepageMesh`` 没有这张表（``pnw::data_ty`` 里没有 keys）。

线程安全
--------
内核不加锁。``ctypes`` 调用期间会释放 GIL，所以多个线程同时改同一个
Mesh3 / SeepageMesh **会数据竞争**；并发请每个线程用自己的对象，或由调用方
串行化。内核内部的 ``parallel_for`` 只在单次调用内部并行，不保护跨调用。

未绑定项
--------
内核里还有 ``create_rect``和
``create_trimesh2_in_rect``（返回
``trimesh2_ty``），本模块**没有**对应绑定。五面体使用 :meth:`Mesh3.add_body5`。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 内核头文件对应关系、四类
对象的数据布局（数组 + 邻接表、派生量不缓存）、单位（m / m² / m³）、索引
规则（0 起、负索引、邻接表下标 vs 全局 id、内核哨兵）、所有权与生命周期
（借用句柄、视图失效、keys 是否随序列化保存）、线程安全，以及内核有但本
模块未绑定的函数。
"""

from ctypes import CFUNCTYPE, c_bool, c_char_p, c_double, c_size_t, c_void_p
from math import isfinite
from typing import Iterable, List, Optional, Tuple, Union

from zmlx.exts._ary import Array3
from zmlx.exts._coord import Coord3
from zmlx.exts._dll import core, get_func, make_c_char_p
from zmlx.exts._hk import HasKeys
from zmlx.exts._str import String
from zmlx.exts._utils import (
    IDX_INF,
    HasCells,
    HasHandle,
    Iterator,
    Object,
    attr_in_range,
    check_ipath,
    get_distance,
    get_index,
    log,
    make_parent,
)
from zmlx.exts._vec import IntVector, UintVector, Vector
from zmlx.system import warn


class Mesh3(HasHandle):
    """
    三维网格：由点（Node）、线（Link）、面（Face）、体（Body）组成的网络。

    对应内核 ``zml::mesh::mesh3_ty``，它继承
    ``data_ty<node_ty, link_ty, face_ty, body_ty>``：
    四张 ``std::vector`` 存元素本体，另有一张邻接表 ``topology_ty``
    存"谁连着谁"。元素之间只存下标，没有任何
    指针或缓存：

    * 唯一可写的几何数据是 :attr:`Node.pos`（3 个 double，单位 m）；
    * ``Link.length`` / ``Face.area`` / ``Body.volume`` 以及三者的 ``pos``
      都是**调用时现算**的派生量（面是扇形三角剖分、体是"面三角形 + 体中心"
      的四面体求和），改节点坐标即改这些值；
    * 每个 Node / Link / Face / Body 另有一组 ``vector<double>`` 自定义属性
      用整数 id 读写；id 由属性名经 :meth:`reg_node_key`
      等注册得到（``has_keys_ty``，随网格一起序列化）。

    拓扑关系（各层由内核在添加/删除时维护，本层只读）：

    * Node 知道连着哪些 link / face / body；
    * Link 知道两端 node（恒为 2 个）以及所属 face / body；
    * Face 知道成环的 3~4 个 node、构成它的 link 以及所属 body；
    * Body 知道围成它的 4~6 个 face，以及由这些面并集出的 node / link。

    索引 0 起、连续；``get_*`` 支持负索引、越界返回 ``None``。删除元素会
    **压缩索引**（保留者按原顺序重新编号，交叉引用同步更新），所以删除后不要
    再用之前缓存的 ``Node / Link / Face / Body``——它们只有 ``(model, index)``。
    内核不加锁，多线程同时改同一个网格会数据竞争（见模块文档）。

    Modified by DeepSeek, 2026-11-20: 补类文档 —— 内核结构（四张表 + 邻接表）、
    派生量不缓存、自定义属性 id 机制、拓扑关系、索引压缩与视图失效、线程安全。
    """

    class Node(Object):
        """
        三维网格中的节点（内核 ``mesh3__::node_ty``）。

        内核结构只有两项：``array3 pos``（3 个 double，[m]）和
        ``vector<double> attrs``。"节点连着哪些 line / face / body"不在节点
        里，而在 ``topology_ty::node_ty`` 的三张 id 列表里
        由内核在添加/删除 Link、Face、Body 时
        维护，本类只读。

        本对象是 ``(model, index)`` 的轻量视图：不持有内核内存、不增加引用
        计数，网格一旦删除元素/压缩索引/加载，``index`` 就可能指向别的节点。

        Attributes:
            model (Mesh3): 节点所属的网格模型。
            index (int): 节点索引（0 起）。

        Modified by DeepSeek, 2026-11-20: 补内核结构（pos + attrs）、邻接信息
        存在 topology 里且只读、视图会失效。
        """

        def __init__(self, model, index):
            """
            初始化节点对象（不会在网格里新建节点，只是绑定已有下标）。

            Args:
                model (Mesh3): 节点所属的网格模型。
                index (int): 节点的索引，必须小于模型的节点数量。

            Raises:
                AssertionError: ``model`` 不是 :class:`Mesh3`，或
                    ``index >= model.node_number``（**不检查负值**，负索引
                    会原样存下，之后的读写才越界）。

            Modified by DeepSeek, 2026-11-20: 补 Raises（含"不检查负值"）。
            """
            assert isinstance(model, Mesh3)
            assert index < model.node_number
            self.model = model
            self.index = index

        core.use(c_double, 'mesh3_get_node_pos', c_void_p, c_size_t, c_size_t)

        def get_pos(self, i_dim):
            """
            返回节点在某个维度上的坐标。

            Args:
                i_dim (int): 维度序号，0/1/2 = x/y/z。ctypes 按 ``c_size_t``
                    传递，负值会被回绕成极大值。

            Returns:
                float: 该维度坐标 [m]。

            Notes:
                内核 ``mesh3_get_node_pos`` → ``node.get_pos(i_dim)``
                ；维度越界时内核 ``array3::at`` 抛
                异常 → ``RuntimeError``。

            Modified by DeepSeek, 2026-11-20: 补单位、维度序号与越界行为。
            """
            return core.mesh3_get_node_pos(self.model.handle, self.index, i_dim)

        @property
        def pos(self):
            """
            节点的位置（x, y, z）。

            Returns:
                list[float]: 新列表 ``[x, y, z]``，单位 m；不是内核内存的
                    视图（每读一次都向内核取 3 次值）。

            Modified by DeepSeek, 2026-11-20: 补返回值（新列表、单位 m）。
            """
            return [core.mesh3_get_node_pos(self.model.handle, self.index, i) for i in range(3)]

        core.use(None, 'mesh3_set_node_pos', c_void_p, c_size_t, c_size_t, c_double)

        @pos.setter
        def pos(self, value):
            """
            设置节点的位置。

            Args:
                value (list | tuple): 长度 3 的坐标 ``[x, y, z]``，单位 m。

            Raises:
                AssertionError: ``len(value) != 3``。

            Notes:
                逐个维度调用 ``mesh3_set_node_pos``（不是一次原子写入）。
                改坐标会立刻改变所有用到它的派生量（link 长度、face 面积、
                body 体积），因为内核不缓存这些值。

            Modified by DeepSeek, 2026-11-20: 补单位、断言与"派生量随之变化"。
            """
            assert len(value) == 3
            for i in range(3):
                core.mesh3_set_node_pos(self.model.handle, self.index, i, value[i])

        core.use(c_size_t, 'mesh3_get_node_link_number', c_void_p, c_size_t)

        @property
        def link_number(self) -> int:
            """
            与节点相连的 Link 数量。

            Returns:
                int: ``topology_ty::node_ty`` 中 link id 列表的长度
。

            Notes:
                这个数量是内核维护的邻接表长度，不是"全局扫描"的结果；
                添加/删除 Link 时自动更新（删除会压缩邻接表）。

            Modified by DeepSeek, 2026-11-20: 补数据来源（邻接表长度）与维护时机。
            """
            return core.mesh3_get_node_link_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_node_face_number', c_void_p, c_size_t)

        @property
        def face_number(self) -> int:
            """
            与节点相连的 Face 数量。

            Returns:
                int: ``topology_ty::node_ty`` 中 face id 列表的长度。

            Modified by DeepSeek, 2026-11-20: 补数据来源（邻接表长度）。
            """
            return core.mesh3_get_node_face_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_node_body_number', c_void_p, c_size_t)

        @property
        def body_number(self) -> int:
            """
            与节点相连的 Body 数量。

            Returns:
                int: ``topology_ty::node_ty`` 中 body id 列表的长度。

            Modified by DeepSeek, 2026-11-20: 补数据来源（邻接表长度）。
            """
            return core.mesh3_get_node_body_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_node_link_id', c_void_p, c_size_t, c_size_t)

        def get_link(self, index) -> Optional['Mesh3.Link']:
            """
            取"与节点相连的第 i 条 Link"。

            Args:
                index (int): **邻接表**中的序号（``0 <= index < link_number``），
                    不是全局 link id；支持负索引（``-1`` = 最后一条）。

            Returns:
                Link | None: ``index`` 越界或为 ``None`` 时返回 None。

            Notes:
                顺序是邻接表里的存放顺序（基本等于添加顺序；删除后压缩但保持
                相对顺序）。要全局 id 读返回对象的 ``.index``。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引、
            与全局 id 的区别。
            """
            index = get_index(index, self.link_number)
            if index is not None:
                i = core.mesh3_get_node_link_id(self.model.handle, self.index,
                                                index)
                return self.model.get_link(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_node_face_id', c_void_p, c_size_t, c_size_t)

        def get_face(self, index) -> Optional['Mesh3.Face']:
            """
            取"与节点相连的第 i 个 Face"。

            Args:
                index (int): 邻接表中的序号（``0 <= index < face_number``），
                    不是全局 face id；支持负索引。

            Returns:
                Face | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.face_number)
            if index is not None:
                i = core.mesh3_get_node_face_id(self.model.handle, self.index,
                                                index)
                return self.model.get_face(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_node_body_id', c_void_p, c_size_t, c_size_t)

        def get_body(self, index) -> Optional['Mesh3.Body']:
            """
            取"与节点相连的第 i 个 Body"。

            Args:
                index (int): 邻接表中的序号（``0 <= index < body_number``），
                    不是全局 body id；支持负索引。

            Returns:
                Body | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.body_number)
            if index is not None:
                i = core.mesh3_get_node_body_id(self.model.handle, self.index,
                                                index)
                return self.model.get_body(i)
            else:
                return None

        @property
        def links(self) -> Iterable['Mesh3.Link']:
            """
            迭代与节点相连的所有 Link。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`，``len()`` 可用。

            Notes:
                迭代器的长度在**创建时**取 ``link_number`` 固定下来；迭代过程中
                增删元素不会被感知（可能取到 None 或与下标错位）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义（长度创建时固定）。
            """
            return Iterator(self, self.link_number, lambda m, ind: m.get_link(ind))

        @property
        def faces(self) -> Iterable['Mesh3.Face']:
            """
            迭代与节点相连的所有 Face。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义（长度创建时固定）。
            """
            return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

        @property
        def bodies(self) -> Iterable['Mesh3.Body']:
            """
            迭代与节点相连的所有 Body。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义（长度创建时固定）。
            """
            return Iterator(self, self.body_number, lambda m, ind: m.get_body(ind))

        core.use(c_double, 'mesh3_get_node_attr', c_void_p, c_size_t, c_size_t)
        core.use(None, 'mesh3_set_node_attr', c_void_p, c_size_t, c_size_t, c_double)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取节点的自定义属性。

            Args:
                index (int | None): 属性 id（**不是属性名**），由
                    :meth:`Mesh3.reg_node_key` 注册得到；``None`` 时直接返回
                    ``default_val``。
                default_val (any): 属性不存在 / 越界 / 超出有效范围时的返回值。
                **valid_range: 闭区间过滤，关键字 ``left`` / ``right``
                    （旧名 ``min`` / ``max`` 已弃用，见
                    :func:`zmlx.exts._utils.attr_in_range`）；缺省
                    ``[-1e100, 1e100]``。

            Returns:
                float | any: 属性值；属性从未赋值时内核返回 ``1.0e200``
                    （``ZML_ATTR_INF``），默认区间会把它过滤掉 → 返回
                    ``default_val``。

            Notes:
                内核里属性就是 ``vector<double>``：下标超出
                当前长度读到 ``1.0e200``；id ≥ ``ZML_ATTR_NMAX``（1000）的写入
                会被内核**静默忽略**。所以普通读法（不传 ``right``）拿到的
                ``default_val`` 既可能是"没这个属性"也可能是"值是 1e200"。

            Modified by DeepSeek, 2026-11-20: 补属性 id 的来源、1e200 哨兵、
            valid_range 的关键字与缺省区间、id ≥ 1000 被忽略。
            """
            if index is None:
                return default_val
            value = core.mesh3_get_node_attr(self.model.handle, self.index,
                                             index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        def set_attr(self, index, value):
            """
            写节点的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时什么都不做。
                value (any): 属性值；``None`` 写入 ``1.0e200``，等于把这个
                    属性标记为"无效"（之后 :meth:`get_attr` 读回默认值）。

            Returns:
                Node: self（便于链式调用）。

            Notes:
                id ≥ ``ZML_ATTR_NMAX``（1000）会被内核忽略；``index`` 超出当前
                属性数组长度时，内核先把数组扩到 ``index + 1`` 并填
                ``1.0e200`` 再写入。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义（写 1e200）、
            id ≥ 1000 被忽略、数组自动扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.mesh3_set_node_attr(self.model.handle, self.index, index, value)
            return self

    class Link(Object):
        """
        三维网格中的线（内核 ``mesh3__::link_ty``）。

        内核里 Link **只存** ``vector<double> attrs``——没有任何几何字段；两端
        节点（恒 2 个）记在 ``topology_ty::link_ty`` 的 node id 列表里
。所以 :attr:`length` / :attr:`pos` 每次都
        由端点坐标现算，改 :attr:`Mesh3.Node.pos` 会立即改变它们。

        本对象是 ``(model, index)`` 视图，删除/压缩/加载后可能失效。

        Attributes:
            model (Mesh3): 线所属的网格模型。
            index (int): 线的索引（0 起）。

        Modified by DeepSeek, 2026-11-20: 补内核结构（只有 attrs、端点存在
        topology 里）与派生量现算、视图会失效。
        """

        def __init__(self, model, index):
            """
            初始化线对象（绑定已有下标，不在网格里新建线）。

            Args:
                model (Mesh3): 线所属的网格模型。
                index (int): 线的索引，必须小于模型的线数量。

            Raises:
                AssertionError: ``model`` 不是 :class:`Mesh3`，或
                    ``index >= model.link_number``。

            Modified by DeepSeek, 2026-11-20: 补 Raises。
            """
            assert isinstance(model, Mesh3)
            assert index < model.link_number
            self.model = model
            self.index = index

        core.use(c_size_t, 'mesh3_get_link_node_number', c_void_p, c_size_t)

        @property
        def node_number(self) -> int:
            """
            线所连接的节点数量。

            Returns:
                int: 正常恒为 2（:meth:`Mesh3.add_link` 只连两个节点）；
                    内核 ``topology_ty::link_ty`` 的 node id 列表长度。

            Modified by DeepSeek, 2026-11-20: 补"恒为 2"与数据来源。
            """
            return core.mesh3_get_link_node_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_link_face_number', c_void_p, c_size_t)

        @property
        def face_number(self) -> int:
            """
            与线相连的 Face 数量。

            Returns:
                int: ``topology_ty::link_ty`` 中 face id 列表的长度；一条
                    link 最多属于 2 个面（内部面）或 1 个面（边界面）。

            Modified by DeepSeek, 2026-11-20: 补数据来源与可能的取值范围。
            """
            return core.mesh3_get_link_face_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_link_body_number', c_void_p, c_size_t)

        @property
        def body_number(self) -> int:
            """
            与线相连的 Body 数量。

            Returns:
                int: ``topology_ty::link_ty`` 中 body id 列表的长度。

            Modified by DeepSeek, 2026-11-20: 补数据来源。
            """
            return core.mesh3_get_link_body_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_link_node_id', c_void_p, c_size_t, c_size_t)

        def get_node(self, index) -> Optional['Mesh3.Node']:
            """
            取线的第 i 个端点。

            Args:
                index (int): 端点序号（0 或 1，即 :meth:`Mesh3.add_link` 传入
                    的顺序）；支持负索引；越界返回 None。

            Returns:
                Node | None: 端点节点；``index`` 无效时为 None。

            Modified by DeepSeek, 2026-11-20: 补 index 是端点序号（0/1）、负索引。
            """
            index = get_index(index, self.node_number)
            if index is not None:
                i = core.mesh3_get_link_node_id(self.model.handle, self.index, index)
                return self.model.get_node(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_link_face_id', c_void_p, c_size_t, c_size_t)

        def get_face(self, index) -> Optional['Mesh3.Face']:
            """
            取"包含这条线的第 i 个 Face"。

            Args:
                index (int): 邻接表序号（``0 <= index < face_number``），不是
                    全局 face id；支持负索引。

            Returns:
                Face | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.face_number)
            if index is not None:
                i = core.mesh3_get_link_face_id(self.model.handle, self.index, index)
                return self.model.get_face(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_link_body_id', c_void_p, c_size_t, c_size_t)

        def get_body(self, index) -> Optional['Mesh3.Body']:
            """
            取"包含这条线的第 i 个 Body"。

            Args:
                index (int): 邻接表序号（``0 <= index < body_number``），不是
                    全局 body id；支持负索引。

            Returns:
                Body | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.body_number)
            if index is not None:
                i = core.mesh3_get_link_body_id(self.model.handle, self.index, index)
                return self.model.get_body(i)
            else:
                return None

        @property
        def nodes(self) -> Iterable['Mesh3.Node']:
            """
            迭代线的所有端点（2 个）。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.node_number, lambda m, ind: m.get_node(ind))

        @property
        def faces(self) -> Iterable['Mesh3.Face']:
            """
            迭代包含这条线的所有 Face。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

        @property
        def bodies(self) -> Iterable['Mesh3.Body']:
            """
            迭代包含这条线的所有 Body。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.body_number, lambda m, ind: m.get_body(ind))

        @property
        def length(self) -> float:
            """
            线的长度（两端点欧氏距离）。

            Returns:
                float: 长度，单位 m。对 3 维坐标即
                    ``sqrt(Σ(p0[i] - p1[i])²)``。

            Raises:
                AssertionError: 当 ``node_number != 2`` 时（本层要求线恰好
                    两个端点）。

            Notes:
                由本层用 :func:`zmlx.exts._utils.get_distance` 现算，不是内核
                缓存值（内核另有，未绑定）。
                改端点坐标后立刻变化。

            Modified by DeepSeek, 2026-11-20: 补单位、断言、计算方式与"不缓存"。
            """
            assert self.node_number == 2
            return get_distance(self.get_node(0).pos, self.get_node(1).pos)

        @property
        def pos(self):
            """
            线的中点位置（两端点坐标的平均）。

            Returns:
                tuple[float, float, float]: ``(x, y, z)``，单位 m。

            Raises:
                AssertionError: 当 ``node_number != 2`` 时。

            Notes:
                与 :attr:`length` 一样是现算的派生量（内核的
                ``get_link_center`` 也是求平均，但未绑定）。

            Modified by DeepSeek, 2026-11-20: 补单位、断言与"派生量"的说明。
            """
            assert self.node_number == 2
            p0, p1 = self.get_node(0).pos, self.get_node(1).pos
            return tuple([(p0[i] + p1[i]) / 2 for i in range(len(p0))])

        core.use(c_double, 'mesh3_get_link_attr', c_void_p, c_size_t, c_size_t)
        core.use(None, 'mesh3_set_link_attr', c_void_p, c_size_t, c_size_t, c_double)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取线的自定义属性。

            Args:
                index (int | None): 属性 id（由 :meth:`Mesh3.reg_link_key`
                    注册）；``None`` 直接返回 ``default_val``。
                default_val (any): 属性不存在 / 越界 / 超出范围时的返回值。
                **valid_range: ``left`` / ``right`` 闭区间（旧名 ``min`` /
                    ``max`` 已弃用），缺省 ``[-1e100, 1e100]``。

            Returns:
                float | any: 属性值；未赋值时内核给 ``1.0e200``，被默认区间
                    过滤后返回 ``default_val``。

            Notes:
                id ≥ ``ZML_ATTR_NMAX``（1000）读不到有效值（内核忽略该范围的
                写入）；其余机制同 :meth:`Mesh3.Node.get_attr`。

            Modified by DeepSeek, 2026-11-20: 补属性 id 来源、1e200 哨兵、区间
            关键字与缺省值。
            """
            if index is None:
                return default_val
            value = core.mesh3_get_link_attr(self.model.handle, self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        def set_attr(self, index, value):
            """
            写线的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时不做任何事。
                value (any): 属性值；``None`` 写入 ``1.0e200``（标记为无效）。

            Returns:
                Link: self（便于链式调用）。

            Notes:
                id ≥ 1000 的写入被内核忽略；数组按需自动扩到 ``index + 1``。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义、id 上限与扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.mesh3_set_link_attr(self.model.handle, self.index, index, value)
            return self

    class Face(Object):
        """
        三维网格中的面（内核 ``mesh3__::face_ty``）。

        与 Link 一样，内核里 Face **只存** ``vector<double> attrs``；围成它的
        3~4 个节点、构成它的 link、所属的 body 都在
        ``topology_ty::face_ty`` 的三张 id 列表里。
        因此 :attr:`area` 与 :attr:`pos` 都是现算的派生量：

        * :attr:`area` 由内核把面按第一个节点做扇形三角剖分求和
          ；
        * :attr:`pos` 是**节点坐标的算术平均**（顶点平均，不是面积重心），
          本层用 Python 算。

        本对象是 ``(model, index)`` 视图，删除/压缩/加载后可能失效。

        Attributes:
            model (Mesh3): 面所属的网格模型。
            index (int): 面的索引（0 起）。

        Modified by DeepSeek, 2026-11-20: 补内核结构（只有 attrs、拓扑在
        topology 里）、area 与 pos 的计算方式、视图会失效。
        """

        def __init__(self, model, index):
            """
            初始化面对象（绑定已有下标，不在网格里新建面）。

            Args:
                model (Mesh3): 面所属的网格模型。
                index (int): 面的索引，必须小于模型的面数量。

            Raises:
                AssertionError: ``model`` 不是 :class:`Mesh3`，或
                    ``index >= model.face_number``。

            Modified by DeepSeek, 2026-11-20: 补 Raises。
            """
            assert isinstance(model, Mesh3)
            assert index < model.face_number
            self.model = model
            self.index = index

        core.use(c_size_t, 'mesh3_get_face_node_number',
                 c_void_p, c_size_t)

        @property
        def node_number(self) -> int:
            """
            面所包含的节点数量。

            Returns:
                int: 3（三角面）或 4（四边形面），即
                    :meth:`Mesh3.add_face` 传入的 link 数。

            Modified by DeepSeek, 2026-11-20: 补取值范围（3 或 4）。
            """
            return core.mesh3_get_face_node_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_face_link_number', c_void_p, c_size_t)

        @property
        def link_number(self) -> int:
            """
            面所包含的线数量。

            Returns:
                int: 与 :attr:`node_number` 相同（面是闭环，节点与线一一对应）。

            Modified by DeepSeek, 2026-11-20: 补与 node_number 的关系。
            """
            return core.mesh3_get_face_link_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_face_body_number', c_void_p, c_size_t)

        @property
        def body_number(self) -> int:
            """
            与面相连的 Body 数量。

            Returns:
                int: ``topology_ty::face_ty`` 中 body id 列表的长度；通常是
                    0（边界面）、1 或 2（内部面）；> 2 会让
                    :meth:`SeepageMesh.from_mesh3` 在内核断言处失败。

            Modified by DeepSeek, 2026-11-20: 补典型取值与对 from_mesh3 的影响。
            """
            return core.mesh3_get_face_body_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_face_node_id', c_void_p, c_size_t, c_size_t)

        def get_node(self, index) -> Optional['Mesh3.Node']:
            """
            取面的第 i 个节点（按环序）。

            Args:
                index (int): 环上的序号（``0 <= index < node_number``）；支持
                    负索引。

            Returns:
                Node | None: ``index`` 无效时为 None。

            Notes:
                顺序由内核在 :meth:`Mesh3.add_face` 里重建（沿 link 环取相邻
                link 的公共节点），**不是**你传入 link 的顺序。

            Modified by DeepSeek, 2026-11-20: 补 index 是环序、支持的负索引，
                以及顺序由内核重建。
            """
            index = get_index(index, self.node_number)
            if index is not None:
                i = core.mesh3_get_face_node_id(self.model.handle, self.index, index)
                return self.model.get_node(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_face_link_id', c_void_p, c_size_t, c_size_t)

        def get_link(self, index) -> Optional['Mesh3.Link']:
            """
            取面的第 i 条边（构成它的 link，按环序）。

            Args:
                index (int): 环上的序号（``0 <= index < link_number``）；支持
                    负索引。

            Returns:
                Link | None: ``index`` 无效时为 None。

            Modified by DeepSeek, 2026-11-20: 补 index 是环序与负索引。
            """
            index = get_index(index, self.link_number)
            if index is not None:
                i = core.mesh3_get_face_link_id(self.model.handle, self.index, index)
                return self.model.get_link(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_face_body_id', c_void_p, c_size_t, c_size_t)

        def get_body(self, index) -> Optional['Mesh3.Body']:
            """
            取"包含这个面的第 i 个 Body"。

            Args:
                index (int): 邻接表序号（``0 <= index < body_number``），不是
                    全局 body id；支持负索引。

            Returns:
                Body | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.body_number)
            if index is not None:
                i = core.mesh3_get_face_body_id(self.model.handle, self.index, index)
                return self.model.get_body(i)
            else:
                return None

        @property
        def nodes(self) -> Iterable['Mesh3.Node']:
            """
            迭代面所包含的所有节点（按环序）。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补环序与迭代器语义。
            """
            return Iterator(self, self.node_number, lambda m, ind: m.get_node(ind))

        @property
        def links(self) -> Iterable['Mesh3.Link']:
            """
            迭代面所包含的所有边（按环序）。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.link_number, lambda m, ind: m.get_link(ind))

        @property
        def bodies(self) -> Iterable['Mesh3.Body']:
            """
            迭代与面相连的所有 Body。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.body_number, lambda m, ind: m.get_body(ind))

        core.use(c_double, 'mesh3_get_face_area', c_void_p, c_size_t)

        @property
        def area(self) -> float:
            """
            面的面积。

            Returns:
                float: 面积，单位 m²。

            Notes:
                内核 ``mesh3_get_face_area`` → ``get_face_area``
                ：以环上第 0 个节点为公共顶点
                做扇形三角剖分，``Σ triangle_area(node0, node_i, node_{i+1})``，
                ``i = 1 .. n-2``；不是缓存值，节点一动面积就变。
                面节点少于 3 时内核断言（Release 构建下该断言被构建掉，结果为 0）。

            Modified by DeepSeek, 2026-11-20: 补单位、扇形三角剖分的算法、非缓存
            与节点不足时的行为。
            """
            return core.mesh3_get_face_area(self.model.handle, self.index)

        @property
        def pos(self):
            """
            面的位置：**节点坐标的算术平均**（顶点平均，不是面积重心）。

            Returns:
                tuple[float, float, float] | None: ``(x, y, z)``，单位 m；
                    面没有节点时返回 None。

            Notes:
                本层用 Python 累加求平均；与面面积无关，四边形面的 4 个顶点
                等权，所以和"几何中心"只在规则面上重合。内核另有
                ``get_face_center``（同样是求平均），未绑定。

            Modified by DeepSeek, 2026-11-20: 补"顶点平均而非面积重心"、单位、
            空面的返回值。
            """
            x, y, z = 0, 0, 0
            n = 0
            for node in self.nodes:
                xi, yi, zi = node.pos
                x += xi
                y += yi
                z += zi
                n += 1
            if n > 0:
                return x / n, y / n, z / n
            else:
                return None

        core.use(c_double, 'mesh3_get_face_attr', c_void_p, c_size_t, c_size_t)
        core.use(None, 'mesh3_set_face_attr', c_void_p, c_size_t, c_size_t, c_double)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取面的自定义属性。

            Args:
                index (int | None): 属性 id（由 :meth:`Mesh3.reg_face_key`
                    注册）；``None`` 直接返回 ``default_val``。
                default_val (any): 属性不存在 / 越界 / 超出范围时的返回值。
                **valid_range: ``left`` / ``right`` 闭区间（旧名 ``min`` /
                    ``max`` 已弃用），缺省 ``[-1e100, 1e100]``。

            Returns:
                float | any: 属性值；未赋值时内核给 ``1.0e200``，被默认区间
                    过滤后返回 ``default_val``。

            Notes:
                机制与 :meth:`Mesh3.Node.get_attr` 相同：
                id ≥ 1000 无效，属性数组按需扩容。

            Modified by DeepSeek, 2026-11-20: 补属性 id 来源、1e200 哨兵、区间
            关键字与缺省值。
            """
            if index is None:
                return default_val
            value = core.mesh3_get_face_attr(self.model.handle, self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        def set_attr(self, index, value):
            """
            写面的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时不做任何事。
                value (any): 属性值；``None`` 写入 ``1.0e200``（标记为无效）。

            Returns:
                Face: self（便于链式调用）。

            Notes:
                id ≥ 1000 的写入被内核忽略；数组按需自动扩到 ``index + 1``。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义、id 上限与扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.mesh3_set_face_attr(self.model.handle, self.index, index, value)
            return self

    class Body(Object):
        """
        三维网格中的体（内核 ``mesh3__::body_ty``）。

        内核里 Body **只存** ``vector<double> attrs``；围成它的 4~6 个 face、
        以及这些 face 并集出的 node / link 都存在
        ``topology_ty::body_ty`` 的三张 id 列表里。
        所以 :attr:`volume` 是现算的派生量：

        * 内核取体的中心（各节点坐标平均），再把每个面按扇形剖分成三角形，
          与中心连成四面体，体积求和；
        * 因此体至少要有 4 个面（四面体），否则内核断言失败；
        * :attr:`pos` 是**节点坐标的平均**，正是体积计算用的那个中心。

        本对象是 ``(model, index)`` 视图，删除/压缩/加载后可能失效。

        Attributes:
            model (Mesh3): 体所属的网格模型。
            index (int): 体的索引（0 起）。

        Modified by DeepSeek, 2026-11-20: 补内核结构（只有 attrs）、volume 的
        四面体求和算法与"至少 4 个面"、pos 与体积中心的关系、视图失效。
        """

        def __init__(self, model, index):
            """
            初始化体对象（绑定已有下标，不在网格里新建体）。

            Args:
                model (Mesh3): 体所属的网格模型。
                index (int): 体的索引，必须小于模型的体数量。

            Raises:
                AssertionError: ``model`` 不是 :class:`Mesh3`，或
                    ``index >= model.body_number``。

            Modified by DeepSeek, 2026-11-20: 补 Raises。
            """
            assert isinstance(model, Mesh3)
            assert index < model.body_number
            self.model = model
            self.index = index

        core.use(c_size_t, 'mesh3_get_body_node_number', c_void_p, c_size_t)

        @property
        def node_number(self) -> int:
            """
            体所包含的节点数量。

            Returns:
                int: 围成该体的所有面涉及的节点并集的大小（四面体是 4，
                    六面体是 8）。

            Modified by DeepSeek, 2026-11-20: 补"面节点并集"的来源与典型取值。
            """
            return core.mesh3_get_body_node_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_body_link_number', c_void_p, c_size_t)

        @property
        def link_number(self) -> int:
            """
            体所包含的线数量。

            Returns:
                int: 围成该体的面所涉及的 link 并集大小（四面体是 6，
                    六面体是 12）。

            Modified by DeepSeek, 2026-11-20: 补"面 link 并集"的来源与典型取值。
            """
            return core.mesh3_get_body_link_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_body_face_number', c_void_p, c_size_t)

        @property
        def face_number(self) -> int:
            """
            体所包含的面数量。

            Returns:
                int: 4（四面体）或 6（六面体）——就是
                    :meth:`Mesh3.add_body` 传入的面数。

            Notes:
                少于 4 个面时 :attr:`volume` 会触发内核断言（见该类说明）。

            Modified by DeepSeek, 2026-11-20: 补取值范围与对 volume 的影响。
            """
            return core.mesh3_get_body_face_number(self.model.handle, self.index)

        core.use(c_size_t, 'mesh3_get_body_node_id', c_void_p, c_size_t, c_size_t)

        def get_node(self, index) -> Optional['Mesh3.Node']:
            """
            取"围成这个体的第 i 个节点"。

            Args:
                index (int): 邻接表序号（``0 <= index < node_number``），不是
                    全局 node id；支持负索引。

            Returns:
                Node | None: ``index`` 越界或为 ``None`` 时返回 None。

            Notes:
                顺序是"按 :meth:`Mesh3.add_body` 传入的面顺序，逐面把其节点
                并入"的结果（内核用 `std::find` 去重后 push_back），不是排序
                后的顺序。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、顺序来源、
            支持负索引。
            """
            index = get_index(index, self.node_number)
            if index is not None:
                i = core.mesh3_get_body_node_id(self.model.handle, self.index, index)
                return self.model.get_node(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_body_link_id', c_void_p, c_size_t, c_size_t)

        def get_link(self, index) -> Optional['Mesh3.Link']:
            """
            取"围成这个体的第 i 条线"。

            Args:
                index (int): 邻接表序号（``0 <= index < link_number``），不是
                    全局 link id；支持负索引。

            Returns:
                Link | None: ``index`` 越界或为 ``None`` 时返回 None。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引。
            """
            index = get_index(index, self.link_number)
            if index is not None:
                i = core.mesh3_get_body_link_id(self.model.handle, self.index, index)
                return self.model.get_link(i)
            else:
                return None

        core.use(c_size_t, 'mesh3_get_body_face_id', c_void_p, c_size_t, c_size_t)

        def get_face(self, index) -> Optional['Mesh3.Face']:
            """
            取"围成这个体的第 i 个面"。

            Args:
                index (int): 邻接表序号（``0 <= index < face_number``），不是
                    全局 face id；支持负索引。

            Returns:
                Face | None: ``index`` 越界或为 ``None`` 时返回 None。

            Notes:
                顺序就是 :meth:`Mesh3.add_body` 传入的面顺序（内核
                ``body._Myface_ids = face_ids``，不排序）。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、顺序即
            传入顺序、支持负索引。
            """
            index = get_index(index, self.face_number)
            if index is not None:
                i = core.mesh3_get_body_face_id(self.model.handle, self.index, index)
                return self.model.get_face(i)
            else:
                return None

        @property
        def nodes(self) -> Iterable['Mesh3.Node']:
            """
            迭代体所包含的所有节点。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.node_number, lambda m, ind: m.get_node(ind))

        @property
        def links(self) -> Iterable['Mesh3.Link']:
            """
            迭代体所包含的所有线。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.link_number, lambda m, ind: m.get_link(ind))

        @property
        def faces(self) -> Iterable['Mesh3.Face']:
            """
            迭代体所包含的所有面。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

        @property
        def pos(self):
            """
            体的位置：**节点坐标的算术平均**（也是 :attr:`volume` 用的中心）。

            Returns:
                tuple[float, float, float] | None: ``(x, y, z)``，单位 m；
                    体没有节点时返回 None。

            Notes:
                与内核 ``get_body_center``
                的求平均一致，但本层用 Python 算；对非凸体它可能落在体外。

            Modified by DeepSeek, 2026-11-20: 补"与体积中心一致"、单位、
            非凸体的注意事项。
            """
            x, y, z = 0, 0, 0
            n = 0
            for node in self.nodes:
                xi, yi, zi = node.pos
                x += xi
                y += yi
                z += zi
                n += 1
            if n > 0:
                return x / n, y / n, z / n
            else:
                return None

        core.use(c_double, 'mesh3_get_body_volume', c_void_p, c_size_t)

        @property
        def volume(self):
            """
            体的体积。

            Returns:
                float: 体积，单位 m³。

            Notes:
                内核 ``mesh3_get_body_volume`` → ``get_body_volume``
                ：先求体中心（节点坐标平均），
                再把每个面按扇形剖分成三角形 ``(node0, node_i, node_{i+1})``，
                与中心连成四面体求和。**不是缓存值**，节点一动体积就变。

            Raises:
                RuntimeError: 体少于 4 个面时内核断言失败（``ZML_ASSERT``；
                    Release 构建若未开启 ``ZML_ENABLE_ASSERT_WHEN_RELEASE``
                    则该断言被构建掉，结果无意义而不是报错）。

            Modified by DeepSeek, 2026-11-20: 补单位、四面体求和算法、非缓存，
            以及面数不足时的行为。
            """
            return core.mesh3_get_body_volume(self.model.handle, self.index)

        core.use(c_double, 'mesh3_get_body_attr', c_void_p, c_size_t, c_size_t)
        core.use(None, 'mesh3_set_body_attr', c_void_p, c_size_t, c_size_t, c_double)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取体的自定义属性。

            Args:
                index (int | None): 属性 id（由 :meth:`Mesh3.reg_body_key`
                    注册）；``None`` 直接返回 ``default_val``。
                default_val (any): 属性不存在 / 越界 / 超出范围时的返回值。
                **valid_range: ``left`` / ``right`` 闭区间（旧名 ``min`` /
                    ``max`` 已弃用），缺省 ``[-1e100, 1e100]``。

            Returns:
                float | any: 属性值；未赋值时内核给 ``1.0e200``，被默认区间
                    过滤后返回 ``default_val``。

            Notes:
                机制与 :meth:`Mesh3.Node.get_attr` 相同：
                id ≥ 1000 无效，属性数组按需扩容。

            Modified by DeepSeek, 2026-11-20: 补属性 id 来源、1e200 哨兵、区间
            关键字与缺省值。
            """
            if index is None:
                return default_val
            value = core.mesh3_get_body_attr(self.model.handle, self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        def set_attr(self, index, value):
            """
            写体的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时不做任何事。
                value (any): 属性值；``None`` 写入 ``1.0e200``（标记为无效）。

            Returns:
                Body: self（便于链式调用）。

            Notes:
                id ≥ 1000 的写入被内核忽略；数组按需自动扩到 ``index + 1``。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义、id 上限与扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.mesh3_set_body_attr(self.model.handle, self.index, index, value)
            return self

        core.use(c_bool, 'mesh3_body_contains', c_void_p, c_size_t, c_double, c_double, c_double)

        def contains(self, pos):
            """
            判断给定位置是否在体内（**基于体积的近似判定**）。

            Args:
                pos (list | tuple): 长度 3 的坐标 ``[x, y, z]``，单位 m。

            Returns:
                bool: 在体内（近似）返回 True。

            Raises:
                AssertionError: ``len(pos) != 3``。

            Notes:
                内核 ``mesh3_body_contains``的做法是
                把该点当作额外的"中心"重算体积 ``v1``，与原体积 ``v0`` 比较：
                ``v0 > v1 * 0.99999`` 即判定在内。因此是**几何近似**——点落在
                体表面附近、体非凸或退化时可能误判；它不做逐面内外侧测试。

            Modified by DeepSeek, 2026-11-20: 补判定方式（体积比较 + 0.99999 容差）
            与近似性。
            """
            assert len(pos) == 3, f'pos = {pos}'
            return core.mesh3_body_contains(self.model.handle, self.index, *pos)

    core.use(c_void_p, 'new_mesh3')
    core.use(None, 'del_mesh3', c_void_p)

    def __init__(self, path=None, handle=None):
        """
        创建（或包装）一个网格对象。

        Args:
            path (str, optional): 要加载的网格文件路径（格式由扩展名决定，
                见 :meth:`save`）。给字符串时构造完立即 :meth:`load`。
            handle (any, optional): 已有的内核句柄；给出时**借用**它（不新建、
                不释放），此时 ``path`` 被忽略。

        Notes:
            两个参数都不给时调用内核 ``new_mesh3()`` 建一个空网格；对象析构时
            用 ``del_mesh3`` 释放自己持有的句柄。

        Modified by DeepSeek, 2026-11-20: 补 path/handle 的优先级、借用句柄不
        释放、空网格的创建方式。
        """
        super().__init__(handle, core.new_mesh3, core.del_mesh3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self):
        """返回调试用的字符串表示（句柄与节点/线/面/体数量）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (
            f'{type(self).__name__}(handle={int(self.handle)}, '
            f'node_n={self.node_number}, link_n={self.link_number}, '
            f'face_n={self.face_number}, body_n={self.body_number})')

    core.use(None, 'mesh3_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存整个网格（含属性、属性名注册表）。

        Args:
            path (str): 保存路径。父目录不存在会自动创建
                （``make_parent`` + 内核 ``boost::nowide::ofstream``，路径支持
                UTF-8）。只有 ``str`` 才会真的保存，其他类型静默忽略。

        Raises:
            RuntimeError: 文件打不开或 boost 序列化失败时（内核记录错误，
                ``core.run`` 转成 ``RuntimeError``）。

        Notes:
            格式只由**扩展名**决定（转小写后：
            含 ``txt`` / ``text`` → 文本归档；含 ``xml`` → XML 归档；其余或
            无扩展名 → 二进制归档）::

                .txt / .text   文本归档（跨平台、可 diff，基本不可读）
                .xml           XML 归档（可读、体积最大、最慢，跨平台）
                其他           二进制归档（最快最小，但 **Windows 与 Linux
                               生成的文件不能互相读取**）

            保存的内容是 ``mesh3_ty`` 全量：topology + nodes/links/faces/bodies
            （各自的 attrs）+ keys（序列化 version ≥ 1 才带，见
            内核）。加载时必须用**同样的格式**（扩展名决定），
            扩展名与实际内容不符会反序列化失败。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则（含 text / 无扩展名）、
            父目录与 UTF-8 路径、非 str 静默忽略、保存内容（含 keys）、
            二进制不跨平台、加载须用同格式。
        """
        if isinstance(path, str):
            make_parent(path)
            core.mesh3_save(self.handle, make_c_char_p(path))

    core.use(None, 'mesh3_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        从文件加载网格（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（见 :meth:`save`）。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath` 在调内核前检查）。
            RuntimeError: 反序列化失败（扩展名与实际格式不符、文件损坏、
                版本不兼容等，内核记录错误后由 ``core.run`` 抛出）。

        Notes:
            加载会整体覆盖 topology / nodes / links / faces / bodies 以及
            属性名注册表；之前取到的 ``Node/Link/Face/Body`` 视图全部失效。
            只有 ``str`` 才会真的加载，其他类型静默忽略。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、格式由扩展名
            决定、视图失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.mesh3_load(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'mesh3_get_node_number', c_void_p)

    @property
    def node_number(self) -> int:
        """
        网格中的节点总数。

        Returns:
            int: ``_Mynodes.size()``，O(1)。

        Notes:
            内核的节点表与拓扑表长度始终相等（``data_ty`` 每次 add 都会
            ``resize`` 到 topology 的长度）。

        Modified by DeepSeek, 2026-11-20: 补数据来源与两张表长度一致。
        """
        return core.mesh3_get_node_number(self.handle)

    core.use(c_size_t, 'mesh3_get_link_number', c_void_p)

    @property
    def link_number(self) -> int:
        """
        网格中的线总数。

        Returns:
            int: ``_Mylinks.size()``，O(1)。

        Modified by DeepSeek, 2026-11-20: 补数据来源。
        """
        return core.mesh3_get_link_number(self.handle)

    core.use(c_size_t, 'mesh3_get_face_number', c_void_p)

    @property
    def face_number(self) -> int:
        """
        网格中的面总数。

        Returns:
            int: ``_Myfaces.size()``，O(1)。

        Modified by DeepSeek, 2026-11-20: 补数据来源。
        """
        return core.mesh3_get_face_number(self.handle)

    core.use(c_size_t, 'mesh3_get_body_number', c_void_p)

    @property
    def body_number(self) -> int:
        """
        网格中的体总数。

        Returns:
            int: ``_Mybodies.size()``，O(1)。

        Modified by DeepSeek, 2026-11-20: 补数据来源。
        """
        return core.mesh3_get_body_number(self.handle)

    def get_node(self, index) -> Optional['Mesh3.Node']:
        """
        取网格中第 ``index`` 个节点。

        Args:
            index (int | None): 全局节点索引；支持负索引（``-1`` = 最后一个）。

        Returns:
            Node | None: 索引越界或为 ``None`` 时返回 None（不抛异常）。

        Notes:
            每次调用都新建一个 ``(model, index)`` 视图，不做缓存；删除/压缩
            索引后旧视图的 ``index`` 可能已指向别的节点。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界返回 None、视图不缓存。
        """
        index = get_index(index, self.node_number)
        if index is not None:
            return Mesh3.Node(self, index)
        else:
            return None

    def get_link(self, index) -> Optional['Mesh3.Link']:
        """
        取网格中第 ``index`` 条线。

        Args:
            index (int | None): 全局线索引；支持负索引。

        Returns:
            Link | None: 索引越界或为 ``None`` 时返回 None。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界返回 None。
        """
        index = get_index(index, self.link_number)
        if index is not None:
            return Mesh3.Link(self, index)
        else:
            return None

    def get_face(self, index) -> Optional['Mesh3.Face']:
        """
        取网格中第 ``index`` 个面。

        Args:
            index (int | None): 全局面索引；支持负索引。

        Returns:
            Face | None: 索引越界或为 ``None`` 时返回 None。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界返回 None。
        """
        index = get_index(index, self.face_number)
        if index is not None:
            return Mesh3.Face(self, index)
        else:
            return None

    def get_body(self, index) -> Optional['Mesh3.Body']:
        """
        取网格中第 ``index`` 个体。

        Args:
            index (int | None): 全局体索引；支持负索引。

        Returns:
            Body | None: 索引越界或为 ``None`` 时返回 None。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界返回 None。
        """
        index = get_index(index, self.body_number)
        if index is not None:
            return Mesh3.Body(self, index)
        else:
            return None

    @property
    def nodes(self) -> Iterable['Mesh3.Node']:
        """
        迭代网格中所有节点（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`；支持 ``len()``、下标
                访问与 ``for`` 循环。

        Notes:
            迭代器在创建时把 ``node_number`` 固定下来；迭代期间增删节点不会被
            感知。需要按最新状态遍历就重新取这个属性。

        Modified by DeepSeek, 2026-11-20: 补迭代器类型、len/下标支持、长度固定。
        """
        return Iterator(self, self.node_number, lambda m, ind: m.get_node(ind))

    @property
    def links(self) -> Iterable['Mesh3.Link']:
        """
        迭代网格中所有线（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

        Modified by DeepSeek, 2026-11-20: 补迭代器语义。
        """
        return Iterator(self, self.link_number, lambda m, ind: m.get_link(ind))

    @property
    def faces(self) -> Iterable['Mesh3.Face']:
        """
        迭代网格中所有面（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

        Modified by DeepSeek, 2026-11-20: 补迭代器语义。
        """
        return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

    @property
    def bodies(self) -> Iterable['Mesh3.Body']:
        """
        迭代网格中所有体（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

        Modified by DeepSeek, 2026-11-20: 补迭代器语义。
        """
        return Iterator(self, self.body_number, lambda m, ind: m.get_body(ind))

    core.use(c_size_t, 'mesh3_add_node', c_void_p, c_double, c_double, c_double)

    def add_node(self, x: float, y: float, z: float) -> Optional['Mesh3.Node']:
        """
        在网格末尾添加一个节点。

        Args:
            x (float): x 坐标 [m]。
            y (float): y 坐标 [m]。
            z (float): z 坐标 [m]。

        Returns:
            Node | None: 新节点，其 ``index`` 等于添加前的 ``node_number``；
                内核失败（返回 ``SIZE_MAX``）时为 None。

        Notes:
            内核 ``data_ty::add_node`` 只做"拓扑表 push 一个空 node_ty + 节点表
            resize"，此时节点不与任何 link/face/body 相连；属性要另外
            :meth:`Node.set_attr`。返回的是视图，不是新对象的所有权。

        Modified by DeepSeek, 2026-11-20: 补坐标单位、返回的索引规律、内核失败
        返回 None、新节点没有拓扑。
        """
        index = core.mesh3_add_node(self.handle, x, y, z)
        return self.get_node(index)

    core.use(c_size_t, 'mesh3_add_link', c_void_p, c_size_t, c_size_t)

    def add_link(self, nodes) -> Optional['Mesh3.Link']:
        """
        在网格中添加一条连接两个节点的线。

        Args:
            nodes (list | tuple): 长度必须为 2，元素可以是
                :class:`Mesh3.Node` 或节点索引。

        Returns:
            Link | None: 线对象；**已经存在**连接这两个节点的线时返回那条已有
                线（不新建）；两个索引相同或越界（内核 ``topology_ty::add_link``
                返回 ``SIZE_MAX``）时返回 None。

        Raises:
            AssertionError: ``len(nodes) != 2``。

        Notes:
            端点的存储顺序就是你传入的顺序，即 ``link.get_node(0)`` 是第一个；
            命中已有线时保留**原来**的顺序。内核会同步维护两端的邻接表。

        Modified by DeepSeek, 2026-11-20: 补"已存在则复用"、非法输入返回 None、
            端点顺序与邻接表维护。
        """
        assert len(nodes) == 2, f'The count of nodes must be 2, but got {len(nodes)}'
        node_ids = [node.index if isinstance(node, Mesh3.Node) else node for node in nodes]
        index = core.mesh3_add_link(
            self.handle, node_ids[0], node_ids[1])
        return self.get_link(index)

    core.use(c_size_t, 'mesh3_add_face3', c_void_p, c_size_t, c_size_t, c_size_t)
    core.use(c_size_t, 'mesh3_add_face4', c_void_p, c_size_t, c_size_t, c_size_t, c_size_t)

    def add_face(self, links) -> Optional['Mesh3.Face']:
        """
        由给定的线围出一个面（3 条或 4 条线）。

        Args:
            links (list | tuple): 元素可以是 :class:`Mesh3.Link` 或线索引；
                长度只能是 3 或 4。

        Returns:
            Face | None: 面对象。以下情况返回 None：

                * 长度既不是 3 也不是 4（本层直接返回 None）；
                * 这些线不构成闭环 —— 每个节点必须恰好属于其中 2 条线，否则
                  内核 ``topology_ty::add_face`` 返回 ``SIZE_MAX``；
                * 每条线的索引越界（同上）。

        Raises:
            RuntimeError: 线的索引有重复（内核 ``ZML_VERIFY(!has_duplicated)``）。

        Notes:
            * 已存在"同时包含这些线"的面时，返回那条**已有**面，不新建；
            * 面的节点顺序由内核重建：沿环取相邻两条线的公共节点（三角形是
              ``l1∩l2, l0∩l2, l0∩l1``；四边形从最后一条线开始，取
              ``l[i-1]∩l[i]``），所以不要假定与你传入的 links 一一对应；
            * 内核会把该面挂到这些线、以及环上节点的邻接表里。

        Modified by DeepSeek, 2026-11-20: 补长度限制、闭环判据、重复线的
            RuntimeError、复用已有面的语义，以及节点顺序的重建规则。
        """
        link_ids = [link.index if isinstance(link, Mesh3.Link) else link for link in links]
        if len(link_ids) == 3:
            index = core.mesh3_add_face3(
                self.handle, link_ids[0],
                link_ids[1], link_ids[2])
            return self.get_face(index)
        elif len(link_ids) == 4:
            index = core.mesh3_add_face4(
                self.handle, link_ids[0],
                link_ids[1], link_ids[2], link_ids[3])
            return self.get_face(index)
        else:
            return None

    core.use(c_size_t, 'mesh3_add_body5', c_void_p, c_size_t, c_size_t, c_size_t, c_size_t, c_size_t)

    def add_body5(self, faces) -> Optional['Mesh3.Body']:
        """用五个面创建三棱柱、四棱锥等五面体。

        Args:
            faces: 五个 Mesh3.Face 或面编号，须围成封闭体。

        Returns:
            新体或内核复用的已有体，面编号越界时返回 None。
            原有 add_body 的四面和六面调用约定保持不变。

        Created by Codex, 2026-12-26
        """
        ids = [face.index if isinstance(face, Mesh3.Face) else face for face in faces]
        if len(ids) != 5:
            raise ValueError('五面体需要恰好五个面')
        return self.get_body(core.mesh3_add_body5(self.handle, *ids))

    core.use(c_size_t, 'mesh3_add_body4', c_void_p, c_size_t, c_size_t, c_size_t, c_size_t)
    core.use(c_size_t, 'mesh3_add_body6', c_void_p, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t, c_size_t)

    def add_body(self, faces) -> Optional['Mesh3.Body']:
        """
        由给定的面围出一个体（4 个面 = 四面体，6 个面 = 六面体）。

        Args:
            faces (list | tuple): 元素可以是 :class:`Mesh3.Face` 或面索引；
                **长度只能是 4 或 6**。

        Returns:
            Body | None: 体对象；长度既不是 4 也不是 6 时返回 None。
                五面体请调用 :meth:`add_body5`。

        Raises:
            RuntimeError: 面索引有重复（内核 ``ZML_VERIFY(!has_duplicated)`），
                或某个索引越界时内核会先返回 ``SIZE_MAX``（此时本层返回 None，
                但重复索引会在断言处直接报错）。

        Notes:
            * 已存在由同一组面围成的体时，内核返回**已有**体（不新建）；
            * 体的 ``face`` 顺序就是你传入的顺序；它的 ``node`` / ``link`` 列表
              是这些面的节点 / 线的并集（按遍历顺序去重追加）；
            * 面本身不需要先"标记朝向"，体积由 :attr:`Body.volume` 现算。

        Modified by DeepSeek, 2026-11-20: 补只支持 4/6 个面（5 个返回 None、
            内核有 add_body5 但未绑定）、重复面报错、复用已有体、面顺序与
            node/link 并集的来源。
        Modified by Codex, 2026-12-26: 补充五面体专用入口，保留原返回规则。
        """
        face_ids = [face.index if isinstance(face, Mesh3.Face) else face
                    for face in faces]
        if len(face_ids) == 4:
            index = core.mesh3_add_body4(
                self.handle, face_ids[0],
                face_ids[1], face_ids[2],
                face_ids[3])
            return self.get_body(index)
        elif len(face_ids) == 6:
            index = core.mesh3_add_body6(
                self.handle, face_ids[0],
                face_ids[1], face_ids[2],
                face_ids[3],
                face_ids[4], face_ids[5])
            return self.get_body(index)
        else:
            return None

    core.use(None, 'mesh3_change_view', c_void_p, c_void_p, c_void_p)

    def change_view(self, c_new, c_old) -> 'Mesh3':
        """
        把节点坐标从 ``c_old`` 坐标系换算到 ``c_new`` 坐标系（就地修改）。

        Args:
            c_new (Coord3): 目标坐标系。
            c_old (Coord3): 当前节点坐标所用的坐标系。

        Returns:
            Mesh3: self（便于链式调用）。

        Raises:
            AssertionError: 任一参数不是 :class:`zmlx.exts._coord.Coord3`。

        Notes:
            内核 ``mesh3_change_view`` → ``mesh3.h::change_view``：构造
            ``make_coord_converter(c_new, c_old)``，对**每个节点**做
            ``pos = converter.to_view_1(pos)``（旋转 + 平移，``parallel_for``）。
            只改节点坐标：拓扑、属性、属性名注册表都不动；link/face/body 的
            派生量自然随之变化。

        Modified by DeepSeek, 2026-11-20: 补换算方向（old → new）、就地修改、
            只改坐标、断言与内核实现。
        """
        assert isinstance(c_new, Coord3)
        assert isinstance(c_old, Coord3)
        core.mesh3_change_view(self.handle, c_new.handle, c_old.handle)
        return self

    core.use(None, 'mesh3_get_slice', c_void_p, c_void_p, c_void_p)

    def get_slice(self, node_kept) -> 'Mesh3':
        """
        按节点坐标裁出一个**新**网格（"保留这些节点所在的元素"）。

        Args:
            node_kept (callable): ``node_kept(x, y, z) -> bool``，参数是该节点的
                坐标 [m]；返回 True 表示保留。ctypes 回调（``CFUNCTYPE``），
                所以必须是模块级函数 / 可调用对象，异常不会传回 Python 栈。

        Returns:
            Mesh3: 新的网格对象（不是 self）。

        Notes:
            内核 ``topology_ty::get_slice``的规则：

            1. 先按 ``node_kept`` 筛节点；
            2. 只有当一条 link / 一个 face / 一个 body 的**全部节点**都被保留时，
               它才被保留；
            3. 保留者按原顺序重新编号（压缩索引），交叉引用的 id 同步改写。

            因此"保留一半节点"往往得不到 body / face（例如只留 x<1 的一层，
            所有体都缺节点 → 体数为 0）。新网格的**属性名注册表不复制**
            （``mesh3_ty::_copy_base`` 只复制拓扑 + 四张元素表），父网格的
            属性 id 在子网格里可能未注册。

        Modified by DeepSeek, 2026-11-20: 补回调签名/约束、裁剪规则（元素需全部
            节点保留）、索引压缩，以及 keys 不复制。
        """
        kernel = CFUNCTYPE(c_bool, c_double, c_double, c_double)
        data = Mesh3()
        core.mesh3_get_slice(data.handle, self.handle, kernel(node_kept))
        return data

    core.use(None, 'mesh3_append', c_void_p, c_void_p)

    def append(self, other) -> 'Mesh3':
        """
        把另一个网格的节点/线/面/体接在当前网格**末尾**。

        Args:
            other (Mesh3): 被追加的网格（不会被修改）。

        Returns:
            Mesh3: self（便于链式调用）。

        Raises:
            AssertionError: ``other`` 不是 :class:`Mesh3`。

        Notes:
            内核 ``data_ty::append`` → ``topology_ty::append``：先把对方的四张
            表整体接在尾部，再把对方所有交叉引用里的 id 加上本网格原来的偏移量
            （节点数 / 线数 / 面数 / 体数），所以拓扑保持正确、索引连续。
            ``other`` 的**属性名注册表不会合并**（keys 属于 ``mesh3_ty``，
            ``append`` 只动基类的数据），因此对方自定义属性的 id 在本网格里
            未必指向同一个键。

        Modified by DeepSeek, 2026-11-20: 补索引偏移（不是简单拼接）、other
            不被修改、keys 不合并。
        """
        assert isinstance(other, Mesh3)
        core.mesh3_append(self.handle, other.handle)
        return self

    core.use(None, 'mesh3_del_nodes', c_void_p, c_void_p)
    core.use(None, 'mesh3_del_isolated_nodes', c_void_p)

    def del_nodes(self, should_del=None):
        """
        按条件删除节点（只删"孤立"的节点）。

        Args:
            should_del (callable, optional): ``should_del(index) -> bool``，
                ``index`` 是删除前的全局节点索引（``CFUNCTYPE`` 回调）。
                为 None 时等价于 :meth:`del_isolated_nodes`（只删不属于任何
                Link 的节点）。

        Returns:
            None: 内核导出是 ``void``，本层拿不到"删了哪些/留下哪些"。

        Notes:
            * 判据是**合取**：``should_del(index) and 该节点不属于任何 Link``；
              属于 Link 的节点即使回调返回 True 也不会被删（内核
              ``topology_ty::del_nodes``）。
              要删就先删线（:meth:`del_links`）再删节点；
            * 删除会**压缩索引**：保留者按原顺序重新编号，link/face/body 里
              引用这些节点的 id 同步改写；删除前缓存的 :class:`Mesh3.Node`
              对象的 ``index`` 可能已指向别的节点；
            * 回调是内核函数指针，抛出的 Python 异常不会正常传回本层。

        Modified by DeepSeek, 2026-11-20: 补合取判据（只能删孤立节点）、返回值
            为 None（无法得知删除结果）、索引压缩、回调约束。
        """
        if should_del is None:
            core.mesh3_del_isolated_nodes(self.handle)
        else:
            kernel = CFUNCTYPE(c_bool, c_size_t)
            core.mesh3_del_nodes(self.handle, kernel(should_del))

    core.use(None, 'mesh3_del_links', c_void_p, c_void_p)
    core.use(None, 'mesh3_del_isolated_links', c_void_p)

    def del_links(self, should_del=None):
        """
        按条件删除线（只删"孤立"的线）。

        Args:
            should_del (callable, optional): ``should_del(index) -> bool``，
                ``index`` 是删除前的全局线索引。为 None 时等价于
                :meth:`del_isolated_links`（只删不属于任何 Face 的线）。

        Returns:
            None: 内核导出是 ``void``。

        Notes:
            * 判据是合取：``should_del(index) and 该 link 不属于任何 Face``；
            * 删除会压缩索引（保留者按原顺序重建号），face/body/node 中引用
              这些线的 id 同步改写；缓存的 :class:`Mesh3.Link` 可能已失效；
            * 想真正删掉参与成面的线，必须先删面（:meth:`del_faces`）。

        Modified by DeepSeek, 2026-11-20: 补合取判据、返回 None、索引压缩与
            删除顺序。
        """
        if should_del is None:
            core.mesh3_del_isolated_links(self.handle)
        else:
            kernel = CFUNCTYPE(c_bool, c_size_t)
            core.mesh3_del_links(self.handle, kernel(should_del))

    core.use(None, 'mesh3_del_faces', c_void_p, c_void_p)
    core.use(None, 'mesh3_del_isolated_faces', c_void_p)

    def del_faces(self, should_del=None):
        """
        按条件删除面（只删"孤立"的面）。

        Args:
            should_del (callable, optional): ``should_del(index) -> bool``，
                ``index`` 是删除前的全局面索引。为 None 时等价于
                :meth:`del_isolated_faces`（只删不属于任何 Body 的面）。

        Returns:
            None: 内核导出是 ``void``。

        Notes:
            * 判据是合取：``should_del(index) and 该 face 不属于任何 Body``；
            * 删除会压缩索引（保留者按原顺序重建号），body/link/node 中引用
              这些面的 id 同步改写；缓存的 :class:`Mesh3.Face` 可能已失效。

        Modified by DeepSeek, 2026-11-20: 补合取判据、返回 None、索引压缩。
        """
        if should_del is None:
            core.mesh3_del_isolated_faces(self.handle)
        else:
            kernel = CFUNCTYPE(c_bool, c_size_t)
            core.mesh3_del_faces(self.handle, kernel(should_del))

    core.use(None, 'mesh3_del_bodies', c_void_p, c_void_p)

    def del_bodies(self, should_del=None):
        """
        按条件删除体。

        Args:
            should_del (callable, optional): ``should_del(index) -> bool``，
                ``index`` 是删除前的全局体索引。**为 None 会触发
                AssertionError**（与其他三个 ``del_*`` 不同，内核没有
                ``del_isolated_bodies`` 导出，必须给回调）。

        Returns:
            None: 内核导出是 ``void``。

        Raises:
            AssertionError: ``should_del`` 为 None。

        Notes:
            与 node/link/face 不同，这里**没有"孤立"限制**：只要回调返回 True
            就删除（``topology_ty::del_bodies`` 没有附加条件），并把 body 从
            各 face/link/node 的 body 邻接表里摘掉。删除后索引压缩，缓存的
            :class:`Mesh3.Body` 可能已失效。

        Modified by DeepSeek, 2026-11-20: 补"必须给回调"、没有孤立约束、
            索引压缩与视图失效。
        """
        assert should_del is not None
        kernel = CFUNCTYPE(c_bool, c_size_t)
        core.mesh3_del_bodies(self.handle, kernel(should_del))

    def del_isolated_nodes(self):
        """
        删除所有孤立节点：不与任何 Link 相连的 Node。

        等价于 ``del_nodes(None)`` —— 内核只删除"满足条件且不属于任何 Link"的
        节点。建议放在清理链条**最后**：先 :meth:`del_isolated_faces`、再
        :meth:`del_isolated_links`，最后才是它（前两步会让更多节点变成孤立节点）。

        Notes:
            删除会压缩索引（保留元素按原顺序重新编号），Link/Face/Body 中引用这些
            节点的索引会同步更新；因此删除前缓存的 ``Node`` 对象的 ``index`` 可能
            已指向别的节点。

        Modified by DeepSeek, 2026-11-20: 补"孤立"的判据（不属于任何 Link）、与
        ``del_nodes(None)`` 的等价关系，以及删除后索引重排的注意事项。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— 导出
        ``mesh3_del_isolated_nodes`` 内部就是 ``del_nodes(always_true)``
        （→ 内核），所以"孤立"
        这个附加条件由内核施加，回调恒真也删不掉仍属于 Link 的节点。
        """
        core.mesh3_del_isolated_nodes(self.handle)

    def del_isolated_links(self):
        """
        删除所有孤立线：不属于任何 Face 的 Link。

        等价于 ``del_links(None)`` —— 内核只删除"满足条件且不属于任何 Face"的
        线。建议先 :meth:`del_isolated_faces`、再调用它，最后
        :meth:`del_isolated_nodes`（删面会让更多线变成孤立线）。

        Notes:
            删除会压缩索引（保留元素按原顺序重新编号），Face/Body/Node 中引用这些
            线的索引会同步更新；删除前缓存的 ``Link`` 对象的 ``index`` 可能已失效。

        Modified by DeepSeek, 2026-11-20: 补"孤立"的判据（不属于任何 Face）、与
        ``del_links(None)`` 的等价关系，以及删除后索引重排的注意事项。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— 导出
        ``mesh3_del_isolated_links`` 内部就是 ``del_links(always_true)``
        （→ 内核）；"不属于任何
        Face"由内核附加。
        """
        core.mesh3_del_isolated_links(self.handle)

    def del_isolated_faces(self):
        """
        删除所有孤立面：不属于任何 Body 的 Face。

        等价于 ``del_faces(None)`` —— 内核只删除"满足条件且不属于任何 Body"的
        面。建议把它作为清理链条的**第一步**（随后 :meth:`del_isolated_links`、
        :meth:`del_isolated_nodes`）。

        Notes:
            删除会压缩索引（保留元素按原顺序重新编号），Body/Link/Node 中引用这些
            面的索引会同步更新；删除前缓存的 ``Face`` 对象的 ``index`` 可能已失效。

        Modified by DeepSeek, 2026-11-20: 补"孤立"的判据（不属于任何 Body）、与
        ``del_faces(None)`` 的等价关系，以及删除后索引重排的注意事项。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— 导出
        ``mesh3_del_isolated_faces`` 内部就是 ``del_faces(always_true)``
        （→ 内核）；"不属于任何
        Body"由内核附加。内核没有 ``del_isolated_bodies`` 导出，所以体只能按
        条件删（:meth:`del_bodies`）。
        """
        core.mesh3_del_isolated_faces(self.handle)

    core.use(None, 'mesh3_print_trimesh',
             c_void_p, c_char_p, c_char_p,
             c_size_t, c_size_t, c_size_t)

    @staticmethod
    def print_trimesh(vertex_file, triangle_file, data, index_start_from=1,
                      na=IDX_INF, fa=IDX_INF):
        """
        把网格的节点与面按"顶点文件 + 三角形文件"的纯文本格式导出。

        Args:
            vertex_file (str): 顶点文件路径，每行 ``x y z``（空格分隔，15 位
                有效数字）；给了 ``na`` 时追加一列属性值。
            triangle_file (str): 三角形文件路径，每行是该面各节点的编号
                （**制表符**分隔，编号已加 ``index_start_from``）；给了 ``fa``
                时后面再补一个制表符 + 属性值。
            data (Mesh3): 要导出的网格（面按节点环写成多边形，不强制三角形）。
            index_start_from (int, optional): 写文件时给节点编号加的偏移，
                默认 1（即从 1 开始编号，便于给 Tecplot 之类的软件用）。
            na (int, optional): **节点属性 id**（不是"无效值"）。只有
                ``na < ZML_ATTR_NMAX``（1000）时才把
                ``node.get_attr(na)`` 写到顶点行末尾；默认 ``IDX_INF``
                （2147483647）表示不写。
            fa (int, optional): **面属性 id**，规则同上（``fa < 1000`` 才写）；
                默认不写。

        Raises:
            AssertionError: ``data`` 不是 :class:`Mesh3`。
            RuntimeError: 文件打不开（内核 ``ZML_VERIFY_MSG(fout, path)``）。

        Notes:
            * 两个文件用内核的 ``std::ofstream`` 直接写，
              不是 UTF-8 路径安全的 ``boost::nowide``，所以**路径不要含中文**
              （会打不开 → ``RuntimeError``）；
            * 父目录不会自动创建（与 ``save`` 不同），要先自己建好；
            * 属性列为"未赋值"时会写出 ``1e+200``（``ZML_ATTR_INF``）；
            * 写的是"当前网格"的面，不看 body，所以只含面片、不含体。

        Modified by DeepSeek, 2026-11-20: 更正 ``na``/``fa`` 的含义（是**属性
            id**，不是"无效节点的索引值"）、补两个文件的列格式、``< 1000`` 才写
            属性的规则，以及路径/父目录/属性哨兵等注意事项。
        """
        assert isinstance(data, Mesh3)
        core.mesh3_print_trimesh(
            data.handle, make_c_char_p(vertex_file),
            make_c_char_p(triangle_file),
            index_start_from, na, fa)

    core.use(None, 'mesh3_create_tri',
             c_void_p, c_double, c_double,
             c_double, c_double, c_double)

    @staticmethod
    def create_tri(x1, y1, x2, y2, edge_length):
        """
        在 x-y 平面创建三角网格（只有 node/link/face，**没有 body**）。

        Args:
            x1 (float): 矩形区域 x 下界 [m]。
            y1 (float): 矩形区域 y 下界 [m]。
            x2 (float): 矩形区域 x 上界 [m]。
            y2 (float): 矩形区域 y 上界 [m]。
            edge_length (float): 目标边长 [m]（只作参考，实际边长与范围会略有
                差异）。

        Returns:
            Mesh3: 新网格。节点的 z 坐标恒为 0；面是三角面（3 个节点）；
                体内一片空，所以 :attr:`Body` 相关操作用不了。

        Notes:
            内核 ``create_tri``：先按
            ``dy = edge·√3/2``、``dx = edge`` 铺点（奇数层在 x 方向错开半格），
            再按距离 ``edge·1.1`` 连点、找三角形、建面。若 ``x1 > x2`` 之类的
            反向范围会先被 ``correct_location_range`` 交换。区域太小时可能一个
            面都生成不出来（不会报错）。

        Modified by DeepSeek, 2026-11-20: 补单位、无 body、z=0、实际步长、反向
            范围被交换、退化区域可能是空网格。
        """
        data = Mesh3()
        core.mesh3_create_tri(data.handle, x1, y1, x2, y2, edge_length)
        return data

    core.use(None, 'mesh3_create_tetra',
             c_void_p, c_double, c_double, c_double,
             c_double, c_double, c_double, c_double)

    @staticmethod
    def create_tetra(x1, y1, z1, x2, y2, z2, edge_length) -> 'Mesh3':
        """
        在长方体区域内生成四面体网格（node/link/face/body 齐全）。

        Args:
            x1 (float): 区域 x 下界 [m]。
            y1 (float): 区域 y 下界 [m]。
            z1 (float): 区域 z 下界 [m]。
            x2 (float): 区域 x 上界 [m]。
            y2 (float): 区域 y 上界 [m]。
            z2 (float): 区域 z 上界 [m]。
            edge_length (float): 目标轴向步长 [m]，斜边可长于该值。

        Returns:
            Mesh3: 新网格。每个体是 4 个三角面围成的四面体（4 节点、6 条线），
                体内外都有面（边界面没有配对的体）。

        Notes:
            内核沿各轴按长度与目标步长之比向上取整，至少分一段。反向
            范围自动交换。每个长方体沿同一体对角线剖成六个四面体，相邻
            分块共用三角面，整体填满给定区域。旧内核的等边点阵会留下空隙，
            使用此功能须同步更新内核，重建依赖旧网格编号的数据。

        Modified by DeepSeek, 2026-11-20: 补单位、体是 4 个三角面、区内外的面都
            保留、实际步长与反向范围。
        Modified by Codex, 2026-12-26: 校验步长和范围，说明共形剖分及编号变化。
        """
        if not isfinite(edge_length) or edge_length <= 0:
            raise ValueError('edge_length 须为有限正数')
        if not all(isfinite(b - a) and a != b for a, b in ((x1, x2), (y1, y2), (z1, z2))):
            raise ValueError('长方体各边长度须有限且非零')
        data = Mesh3()
        core.mesh3_create_tetra(data.handle, x1, y1, z1, x2, y2, z2,
                                edge_length)
        return data

    core.use(None, 'mesh3_create_cubic',
             c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double)

    core.use(None, 'mesh3_create_cubic_by_lattice3',
             c_void_p, c_void_p)

    @staticmethod
    def create_cube(x1=None, y1=None, z1=None, x2=None, y2=None, z2=None,
                    dx=None,
                    dy=None, dz=None, lat=None, buffer=None) -> 'Mesh3':
        """
        创建长方体**结构网格**（node/link/face/body 齐全）。

        两条互斥的路径：给 ``lat`` 就用晶格生成，否则用 ``x1..z2`` + ``dx..dz``。

        Args:
            x1 (float): 区域 x 轴最小坐标 [m]。反向（``x1 > x2``）会被自动交换。
            y1 (float): 区域 y 轴最小坐标 [m]。
            z1 (float): 区域 z 轴最小坐标 [m]。
            x2 (float): 区域 x 轴最大坐标 [m]。
            y2 (float): 区域 y 轴最大坐标 [m]。
            z2 (float): 区域 z 轴最大坐标 [m]。
            dx (float): x 方向**目标**网格尺寸 [m]，必须 > 0。
            dy (float): y 方向目标尺寸 [m]（None 时取 ``dx``）。
            dz (float): z 方向目标尺寸 [m]（None 时取 ``dx``）。
            lat (Lattice3, optional): 晶格对象；
                给出时忽略 ``x1..z2`` 与 ``dx..dz``，改走
                ``mesh3_create_cubic_by_lattice3``。晶格矩阵为空时得到**空网格**。
            buffer (Mesh3, optional): 结果写进这个网格对象（内容会被**整体
                覆盖**，不是追加）；None 时新建。

        Returns:
            Mesh3: 生成结果，即传入的 ``buffer``（若是 :class:`Mesh3`）或新建
                的实例。

        Raises:
            AssertionError: 没给 ``lat``，又缺 ``x1/y1/z1``、``x2/y2/z2`` 或
                ``dx``（Python 侧断言）。
            RuntimeError: ``dx/dy/dz`` 有 ≤ 0 的值（内核
                ``ZML_VERIFY_GREATER(cubic_edge_length, 1.0e-20)``）。
            AttributeError: ``lat`` 不是带 ``.handle`` 的对象。

        Notes:
            * 步长只是"目标值"：内核取
              ``n = max(1, round(|x2-x1| / dx))`` 个**区间**，再把实际步长改成
              ``(x2-x1)/n``，于是节点正好从 ``x1`` 铺到 ``x2``。例如
              ``[0,2]`` 配 ``dx=0.6`` 得到 3 个区间（4 层节点）、实际步长
              ``2/3``；
            * 某个方向上跨度≈0（``|x2-x1| < dx·1e-8``，如 ``z1 == z2``）时该
              方向只有 **1 层节点**：节点/线/面照建，但**没有体**（二维薄片）；
            * 体是 6 个四边形面围成的六面体；每个体的 8 个节点都是结构化的；
            * 内核先铺点（用整数坐标）再按 ``1.01`` 的距离连点，最后整体缩放 +
              平移，所以拓扑一定是规则立方网格。

        Modified by DeepSeek, 2026-11-20: 补两条路径的优先级、``buffer`` 是整体
            覆盖、单位与反向范围、``dx ≤ 0`` 的 RuntimeError、实际步长按
            ``round`` 取整后正好铺满区域、跨度为零的方向只有 1 层节点（无体）。
        """
        if lat is not None:
            if not isinstance(buffer, Mesh3):
                buffer = Mesh3()
            core.mesh3_create_cubic_by_lattice3(buffer.handle, lat.handle)
            return buffer
        else:
            assert x1 is not None and y1 is not None and z1 is not None
            assert x2 is not None and y2 is not None and z2 is not None
            assert dx is not None
            if dy is None:
                dy = dx
            if dz is None:
                dz = dx
            if not isinstance(buffer, Mesh3):
                buffer = Mesh3()
            core.mesh3_create_cubic(buffer.handle, x1, y1, z1, x2, y2, z2, dx,
                                    dy, dz)
            return buffer

    core.use(c_size_t, 'mesh3_get_nearest_node_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_node(self, pos) -> Optional['Mesh3.Node']:
        """
        取距离给定位置最近的节点。

        Args:
            pos (list | tuple): 三维坐标 ``(x, y, z)`` [m]。某个维度给 ``None``
                表示**该维度不参与比较**。

        Returns:
            Node | None: 最近节点；网格没有节点时返回 None。

        Notes:
            * ``None`` 维度在本层被换成 ``1.0e210``，内核
              ``point_distance``会跳过差值
              ``≥ 1e200`` 的维度，于是该维度不影响结果；
            * 内核 ``mesh3_get_nearest_node_id`` 用 ``get_nearest_index`` 线性
              扫描，距离相同取**下标较小**者；复杂度 O(n)，不是空间索引。

        Modified by DeepSeek, 2026-11-20: 补单位、``None`` 维度如何被忽略、
            线性扫描与并列时的取舍、空网格返回 None。
        """
        if self.node_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
            index = core.mesh3_get_nearest_node_id(self.handle, pos[0], pos[1], pos[2])
            return self.get_node(index)
        else:
            return None

    core.use(c_size_t, 'mesh3_get_nearest_link_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_link(self, pos) -> Optional['Mesh3.Link']:
        """
        取距离给定位置最近的线（按线的中点比较）。

        Args:
            pos (list | tuple): 三维坐标 ``(x, y, z)`` [m]；某维度给 ``None``
                表示忽略该维度。

        Returns:
            Link | None: 最近的线；网格没有线时返回 None。

        Notes:
            内核用 ``get_link_center``（两端点平均）作为比较点，线性扫描、并列
            取较小下标，不计算点到线段的距离。

        Modified by DeepSeek, 2026-11-20: 补单位、比较的是中点、线性扫描、
            空网格返回 None。
        """
        if self.link_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
            index = core.mesh3_get_nearest_link_id(self.handle, pos[0], pos[1], pos[2])
            return self.get_link(index)
        else:
            return None

    core.use(c_size_t, 'mesh3_get_nearest_face_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_face(self, pos) -> Optional['Mesh3.Face']:
        """
        取距离给定位置最近的面（按面的顶点平均位置比较）。

        Args:
            pos (list | tuple): 三维坐标 ``(x, y, z)`` [m]；某维度给 ``None``
                表示忽略该维度。

        Returns:
            Face | None: 最近的面；网格没有面时返回 None。

        Notes:
            内核用 ``get_face_center``（节点坐标平均）作比较点，线性扫描、并列
            取较小下标，不是"点到面的距离"。

        Modified by DeepSeek, 2026-11-20: 补单位、比较的是顶点平均、线性扫描、
            空网格返回 None。
        """
        if self.face_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
            index = core.mesh3_get_nearest_face_id(self.handle, pos[0], pos[1], pos[2])
            return self.get_face(index)
        else:
            return None

    core.use(c_size_t, 'mesh3_get_nearest_body_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_body(self, pos) -> Optional['Mesh3.Body']:
        """
        取距离给定位置最近的体（按体的节点平均位置比较）。

        Args:
            pos (list | tuple): 三维坐标 ``(x, y, z)`` [m]；某维度给 ``None``
                表示忽略该维度。

        Returns:
            Body | None: 最近的体；网格没有体时返回 None。

        Notes:
            内核用 ``get_body_center``（节点坐标平均）作比较点，线性扫描、并列
            取较小下标；不看体是否真的包含该点（要判包含用
            :meth:`Mesh3.Body.contains`）。

        Modified by DeepSeek, 2026-11-20: 补单位、比较的是节点平均、线性扫描、
            与 contains 的区别。
        """
        if self.body_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
            index = core.mesh3_get_nearest_body_id(self.handle, pos[0], pos[1], pos[2])
            return self.get_body(index)
        else:
            return None

    core.use(None, 'mesh3_get_loc_range',
             c_void_p, c_void_p, c_void_p)

    def get_pos_range(self, lr=None, rr=None) -> Tuple[List[float], List[float]]:
        """
        取所有节点坐标的包围盒。

        Args:
            lr (Array3, optional): 存放最小坐标的缓冲区；None 时新建。给出时
                **会被直接改写**（不是只读）。
            rr (Array3, optional): 存放最大坐标的缓冲区；同上。

        Returns:
            tuple[list[float], list[float]]: ``([x_min, y_min, z_min],
                [x_max, y_max, z_max])``，单位 m。

        Raises:
            RuntimeError: 网格里**没有节点**时 —— 内核
                ``location_range`` 的 ``ZML_VERIFY(first != last)`` 失败
。

        Notes:
            内核 ``mesh3_get_loc_range`` → ``get_location_range``：对节点坐标
            逐维取 min/max，O(n)；空网格不是返回 ``(0,0,0)`` 而是报错。

        Modified by DeepSeek, 2026-11-20: 补单位、输入缓冲区会被改写、空网格会
            抛 RuntimeError（原文档未提）。
        """
        if not isinstance(lr, Array3):
            lr = Array3()
        if not isinstance(rr, Array3):
            rr = Array3()
        core.mesh3_get_loc_range(self.handle, lr.handle, rr.handle)
        return lr.to_list(), rr.to_list()

    core.use(c_void_p, 'mesh3_keys', c_void_p)

    def _get_keys(self):
        """
        取这个网格的属性名注册表（内核 ``mesh3_ty::get_keys()``，借用句柄）。

        Returns:
            HasKeys: 包装 ``core.mesh3_keys(handle)`` 返回的**内部指针**的
                :class:`zmlx.exts._hk.HasKeys`；它不拥有句柄（``HasHandle`` 的
                release 为 None），所以**不要**把它存到网格生命周期之外。

        Notes:
            这张表就是 ``mesh3_ty::_Mykeys``，随网格
            一起序列化；:meth:`reg_node_key` 等方法每次调用都会重新包一次
            （不会缓存）。``mesh3_keys`` 失败时内核返回 ``nullptr``，
            ``HasKeys(handle=None)`` 会退化成"新建一个独立 HasKeys"的行为，
            此时注册的键与网格无关——正常使用（句柄有效）下不会发生。

        Modified by DeepSeek, 2026-11-20: 补借用句柄的所有权、来源字段、
            每次重新包装，以及句柄为空时的退化行为。
        """
        return HasKeys(handle=core.mesh3_keys(self.handle))

    def reg_node_key(self, key):
        """
        注册 Node 的自定义属性名，返回其整数键（重复注册返回同一个键）。

        键在内核中以 ``'node_' + key`` 存储，例如 ``reg_node_key('x')`` 注册的是
        ``'node_x'``；返回的整数就是 ``node.set_attr(键, 值)`` /
        ``node.get_attr(键)`` 使用的属性索引。

        Args:
            key (str): 属性名，**不要**自带 ``'node_'`` 前缀。

        Returns:
            int | None: 属性键；内核注册失败（返回 ``hk_inf()`` 哨兵）时为 None。

        Notes:
            幂等：同名重复注册不会新建键，总是返回已有键。四类键各有自己的
            ``node_`` / ``link_`` / ``face_`` / ``body_`` 前缀命名空间，编号互不影响。

        Modified by DeepSeek, 2026-11-20: 补 ``'node_'`` 前缀、返回值、重复注册的
        幂等语义，以及键与 set_attr/get_attr 的配合方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处与 id 分配规则 —— 导出
        ``hk_reg_ty_key`` → ``has_keys_ty::reg_key(ty, key)``
        ：键名就是 ``ty + key`` 的拼接串；新 id 取**同前缀
        已有 id 中最小的未用非负整数**（所以 ``del_key`` 之后编号可能被复用），
        不同前缀各成一套编号。这张表随网格一起保存/加载（``mesh3_ty`` 的序列化
        version ≥ 1 才含 keys）。
        """
        return self._get_keys().reg_key(key, ty='node_')

    def get_node_key(self, key):
        """
        查询已注册的 Node 属性键；**不注册**，未注册时返回 None。

        与 :meth:`reg_node_key` 查的是同一个 ``'node_' + key``，适合在读取可选属性
        前先探测它是否存在。

        Args:
            key (str): 属性名，不要自带 ``'node_'`` 前缀。

        Returns:
            int | None: 已注册的属性键；未注册时返回 None。

        Notes:
            拿到 None 时不要继续传给 ``get_attr`` / ``set_attr`` —— 两者都会直接
            跳过 None（读回默认值 / 不写入）。要先创建该属性，请用
            :meth:`reg_node_key`。

        Modified by DeepSeek, 2026-11-20: 补"不注册、未注册返回 None"的语义，
        以及拿到 None 后的正确处理方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_get_key`` →
        ``has_keys_ty::get_key('node_' + key)``；查不到时
        内核返回 ``LLONG_MAX``，本层与 ``hk_inf()`` 比较后转成 None。
        """
        return self._get_keys().get_key(key, ty='node_')

    def reg_link_key(self, key):
        """
        注册 Link 的自定义属性名，返回其整数键（重复注册返回同一个键）。

        键在内核中以 ``'link_' + key`` 存储；返回的整数就是
        ``link.set_attr(键, 值)`` / ``link.get_attr(键)`` 使用的属性索引。

        Args:
            key (str): 属性名，**不要**自带 ``'link_'`` 前缀。

        Returns:
            int | None: 属性键；内核注册失败（返回 ``hk_inf()`` 哨兵）时为 None。

        Notes:
            幂等：同名重复注册不会新建键，总是返回已有键。``link_`` 命名空间与
            ``node_`` / ``face_`` / ``body_`` 相互独立。

        Modified by DeepSeek, 2026-11-20: 补 ``'link_'`` 前缀、返回值、重复注册的
        幂等语义，以及键与 set_attr/get_attr 的配合方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_reg_ty_key`` →
        ``has_keys_ty::reg_key('link_', key)``；新 id 取
        同前缀里最小的未用非负整数，``link_`` 与其它前缀的编号互不影响。
        """
        return self._get_keys().reg_key(key, ty='link_')

    def get_link_key(self, key):
        """
        查询已注册的 Link 属性键；**不注册**，未注册时返回 None。

        与 :meth:`reg_link_key` 查的是同一个 ``'link_' + key``。

        Args:
            key (str): 属性名，不要自带 ``'link_'`` 前缀。

        Returns:
            int | None: 已注册的属性键；未注册时返回 None。

        Notes:
            拿到 None 时不要继续传给 ``get_attr`` / ``set_attr``（两者都会跳过
            None）；要先创建该属性，请用 :meth:`reg_link_key`。

        Modified by DeepSeek, 2026-11-20: 补"不注册、未注册返回 None"的语义，
        以及拿到 None 后的正确处理方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_get_key`` →
        ``has_keys_ty::get_key('link_' + key)``；查不到时
        内核返回 ``LLONG_MAX``，本层与 ``hk_inf()`` 比较后转成 None。
        """
        return self._get_keys().get_key(key, ty='link_')

    def reg_face_key(self, key):
        """
        注册 Face 的自定义属性名，返回其整数键（重复注册返回同一个键）。

        键在内核中以 ``'face_' + key`` 存储；返回的整数就是
        ``face.set_attr(键, 值)`` / ``face.get_attr(键)`` 使用的属性索引。

        Args:
            key (str): 属性名，**不要**自带 ``'face_'`` 前缀。

        Returns:
            int | None: 属性键；内核注册失败（返回 ``hk_inf()`` 哨兵）时为 None。

        Notes:
            幂等：同名重复注册不会新建键，总是返回已有键。``face_`` 命名空间与
            ``node_`` / ``link_`` / ``body_`` 相互独立。

        Modified by DeepSeek, 2026-11-20: 补 ``'face_'`` 前缀、返回值、重复注册的
        幂等语义，以及键与 set_attr/get_attr 的配合方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_reg_ty_key`` →
        ``has_keys_ty::reg_key('face_', key)``；新 id 取
        同前缀里最小的未用非负整数，``face_`` 与其它前缀的编号互不影响。
        """
        return self._get_keys().reg_key(key, ty='face_')

    def get_face_key(self, key):
        """
        查询已注册的 Face 属性键；**不注册**，未注册时返回 None。

        与 :meth:`reg_face_key` 查的是同一个 ``'face_' + key``。

        Args:
            key (str): 属性名，不要自带 ``'face_'`` 前缀。

        Returns:
            int | None: 已注册的属性键；未注册时返回 None。

        Notes:
            拿到 None 时不要继续传给 ``get_attr`` / ``set_attr``（两者都会跳过
            None）；要先创建该属性，请用 :meth:`reg_face_key`。

        Modified by DeepSeek, 2026-11-20: 补"不注册、未注册返回 None"的语义，
        以及拿到 None 后的正确处理方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_get_key`` →
        ``has_keys_ty::get_key('face_' + key)``；查不到时
        内核返回 ``LLONG_MAX``，本层与 ``hk_inf()`` 比较后转成 None。
        """
        return self._get_keys().get_key(key, ty='face_')

    def reg_body_key(self, key):
        """
        注册 Body 的自定义属性名，返回其整数键（重复注册返回同一个键）。

        键在内核中以 ``'body_' + key`` 存储；返回的整数就是
        ``body.set_attr(键, 值)`` / ``body.get_attr(键)`` 使用的属性索引。

        Args:
            key (str): 属性名，**不要**自带 ``'body_'`` 前缀。

        Returns:
            int | None: 属性键；内核注册失败（返回 ``hk_inf()`` 哨兵）时为 None。

        Notes:
            幂等：同名重复注册不会新建键，总是返回已有键。``body_`` 命名空间与
            ``node_`` / ``link_`` / ``face_`` 相互独立。

        Modified by DeepSeek, 2026-11-20: 补 ``'body_'`` 前缀、返回值、重复注册的
        幂等语义，以及键与 set_attr/get_attr 的配合方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_reg_ty_key`` →
        ``has_keys_ty::reg_key('body_', key)``；新 id 取
        同前缀里最小的未用非负整数，``body_`` 与其它前缀的编号互不影响。
        """
        return self._get_keys().reg_key(key, ty='body_')

    def get_body_key(self, key):
        """
        查询已注册的 Body 属性键；**不注册**，未注册时返回 None。

        与 :meth:`reg_body_key` 查的是同一个 ``'body_' + key``。

        Args:
            key (str): 属性名，不要自带 ``'body_'`` 前缀。

        Returns:
            int | None: 已注册的属性键；未注册时返回 None。

        Notes:
            拿到 None 时不要继续传给 ``get_attr`` / ``set_attr``（两者都会跳过
            None）；要先创建该属性，请用 :meth:`reg_body_key`。

        Modified by DeepSeek, 2026-11-20: 补"不注册、未注册返回 None"的语义，
        以及拿到 None 后的正确处理方式。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``hk_get_key`` →
        ``has_keys_ty::get_key('body_' + key)``；查不到时
        内核返回 ``LLONG_MAX``，本层与 ``hk_inf()`` 比较后转成 None。
        """
        return self._get_keys().get_key(key, ty='body_')


class SeepageMesh(HasHandle, HasCells):
    """
    渗流计算用的网格：由 Cell（控制体）与 Face（过流面）组成。

    内核侧它其实是**孔隙网络几何** ``zml::pnw::geometry_ty``
    导出：

    * ``nodes`` 就是 **Cell**：``array3 pos``（中心坐标 [m]）+ ``double
      volume``（体积 [m³]）+ 自定义属性；新节点的默认值是 ``pos = (0,0,0)``、
      ``volume = -1``；
    * ``bonds`` 就是 **Face**：``double length``（两端 Cell 的过流距离 [m]）+
      ``double area``（过流面积 [m²]）+ 自定义属性；新建时 ``length = area =
      -1``；
    * 拓扑内核只存 ``vector<pair<size,size>>`` 的端点对和
      每个 Cell 的邻接 cell/link 下标，所以一条 Face 恰连 2 个 Cell，两个 Cell
      之间最多一条 Face（重复连接返回已有的）。

    ``tfc.create(mesh=...)`` 接受的就是本类型。``tfc.add_mesh`` 会把这些 Cell /
    Face **追加**到 ``Seepage`` 模型末尾（Face 的两端索引加上已有 cell 数做
    偏移），并且只抄 :attr:`Cell.pos` / :attr:`Cell.vol` 与
    :attr:`Face.area` / :attr:`Face.length` —— 不写 ``perm`` / ``cond`` / ``g0``
    等属性，所以建完模型后通常还要走 ``tfc.set_model(...)`` / ``tfc.set_face(...)``。
    网格本身可由 ``zmlx.seepage_meshes`` 下的生成函数创建，或由 :class:`Mesh3`
    经 :meth:`from_mesh3` 转换得到。

    与 :class:`Mesh3` 的差别：这里**没有**属性名注册表（``pnw::data_ty`` 里没有
    ``has_keys_ty``），``get_attr`` / ``set_attr`` 用的整数 id 要调用方自己约定
    （例如 ``tfc.cell_keys(model)`` 那套是给 ``Seepage`` 的，不适用于本类型）；
    也**没有删除单个 Cell/Face 的接口**（内核的 ``remove_bond`` / ``remove_node``
    未导出），只有 :meth:`clear` 整体清空。Cell / Face 只是
    ``(model, index)`` 视图，``clear`` / ``load`` / ``from_mesh3(buffer=...)``
    之后旧视图的 ``index`` 会指向别的元素。

    Modified by DeepSeek, 2026-11-20: 补类文档 —— 内核里是 ``pnw::geometry_ty``、
    Cell/Face 的字段与默认值（vol/area/length = -1）、拓扑结构、与
    ``tfc.create(mesh=...)`` 的追加语义（只抄 pos/vol/area/length）、没有属性名
    注册表、没有单元素删除接口、视图失效。
    """

    class Cell(Object):
        """
        渗流网格中的一个控制体积单元（内核 ``pnw::__geometry::node_ty``）。

        内核字段只有三样：``array3 pos``（中心坐标 [m]，默认 ``(0,0,0)``）、
        ``double volume``（体积 [m³]，**新建时默认 -1**）、``vector<double>
        attrs``；"相邻的 Cell / Face"在 ``pnw::topology_ty`` 的邻接表里，由内核
        在 :meth:`SeepageMesh.add_face` 时维护，本类只读。

        主要属性：:attr:`pos`、:attr:`vol`，以及通过 :meth:`get_attr` /
        :meth:`set_attr` 读写的自定义属性（属性 id 由调用方约定，本类型没有
        属性名注册表）。

        本对象是 ``(model, index)`` 视图：``clear`` / ``load`` /
        ``from_mesh3(buffer=...)`` 之后 ``index`` 可能指向别的 Cell。

        Modified by DeepSeek, 2026-11-20: 补内核结构、默认值（vol = -1、pos 原点）、
        邻接表只读、属性 id 由调用方约定、视图失效。
        """

        def __init__(self, model: "SeepageMesh", index: int):
            """初始化单元格对象（绑定已有下标，不新建 Cell）。

            Args:
                model (SeepageMesh): 所属的渗流网格模型
                index (int): 单元格索引，必须满足 0 <= index < model.cell_number

            Raises:
                AssertionError: 参数类型不对，或索引越界

            Modified by DeepSeek, 2026-11-20: 补 Raises 的两种触发条件。
            """
            assert isinstance(model, SeepageMesh)
            assert isinstance(index, int)
            assert index < model.cell_number
            self.model: SeepageMesh = model
            self.index: int = index

        def __str__(self) -> str:
            """生成单元格的字符串表示。

            Returns:
                str: 包含单元格句柄、索引、位置和体积信息的字符串
            """
            return (
                f'zml.SeepageMesh.Cell(handle = {self.model.handle}, '
                f'index = {self.index}, '
                f'pos = {self.pos}, volume={self.vol})')

        core.use(c_double, 'seepage_mesh_get_cell_pos', c_void_p, c_size_t, c_size_t)
        core.use(None, 'seepage_mesh_set_cell_pos', c_void_p, c_size_t, c_size_t, c_double)

        @property
        def pos(self) -> List[float]:
            """单元格中心坐标 [x, y, z]。

            Returns:
                List[float]: 三维坐标，单位 m（每次调用新建一个列表，
                    不是内核内存的视图）。

            Notes:
                内核 ``seepage_mesh_get_cell_pos`` → ``node.get_pos().at(dim)``
。新建 Cell 的默认坐标是 ``(0,0,0)``。
                改坐标**不会**自动更新相邻 Face 的 :attr:`Face.length`——后者
                是存在 bond 里的独立数值（见 :attr:`Face.length` 的 Note）。

            Modified by DeepSeek, 2026-11-20: 补单位、默认值，并更正原 Note ——
                改坐标并不会自动更新 Face 属性。
            """
            return [core.seepage_mesh_get_cell_pos(self.model.handle, self.index, i) for i in range(3)]

        @pos.setter
        def pos(self, value: Union[List[float], Tuple[float, float, float]]):
            """设置单元格中心坐标。

            Args:
                value (list[float] | tuple): 长度 3 的坐标，单位 m

            Raises:
                AssertionError: 长度不是 3

            Notes:
                逐维写内核 ``seepage_mesh_set_cell_pos``（不是一次原子写入）；
                只改这一颗 Cell 的坐标，不动任何 Face / 属性。

            Modified by DeepSeek, 2026-11-20: 补单位、逐维写入、不影响 Face。
            """
            assert len(value) == 3
            for dim in range(3):
                core.seepage_mesh_set_cell_pos(self.model.handle, self.index, dim, value[dim])

        def distance(self, other) -> float:
            """到另一个 Cell（或任意坐标点）的欧氏距离。

            Args:
                other: 目标；有 ``pos`` 属性就取它的 ``pos``，否则按
                    ``(x, y, z)`` 序列处理（两种都按 [m]）。

            Returns:
                float: 三维直线距离，单位 m。

            Notes:
                纯 Python 计算（三点平方和开方），不调用内核；也不写入
                :attr:`SeepageMesh.Face.length`。

            Modified by DeepSeek, 2026-11-20: 补单位、接受的两种入参与"纯 Python
                计算、不写 Face.length"。
            """
            p0 = self.pos
            if hasattr(other, 'pos'):
                p1 = other.pos
            else:
                p1 = other
            return ((p0[0] - p1[0]) ** 2 + (p0[1] - p1[1]) ** 2 + (p0[2] - p1[2]) ** 2) ** 0.5

        core.use(None, 'seepage_mesh_set_cell_volume', c_void_p, c_size_t, c_double)
        core.use(c_double, 'seepage_mesh_get_cell_volume', c_void_p, c_size_t)

        @property
        def vol(self) -> float:
            """单元格体积。

            Returns:
                float: 体积，单位 m³。

            Notes:
                内核字段 ``node._Myvolume``，初值 **-1**（"未设置"的哨兵）；所以
                刚 :meth:`SeepageMesh.add_cell` 出来、又没传 ``vol`` 的 Cell 读到
                的是 -1，:attr:`SeepageMesh.volume` 累加时也会把 -1 算进去。
                本层不做非负校验。

            Modified by DeepSeek, 2026-11-20: 补单位、内核初值 -1 及其对总和的
                影响、本层不校验非负。
            """
            return core.seepage_mesh_get_cell_volume(self.model.handle, self.index)

        @vol.setter
        def vol(self, value: float):
            """设置单元格体积。

            Args:
                value (float): 体积，单位 m³。

            Notes:
                直接写内核 ``node.set_volume``，**不检查负值**（原文档说会抛
                ``ValueError``，实际不会）——传 -5 就存 -5，随后
                :attr:`SeepageMesh.volume` 会把负值累加进去。是否合法由调用方
                自己保证。

            Modified by DeepSeek, 2026-11-20: 补单位，并更正原 Raises —— 实现
                里没有非负校验，负值会被原样写入。
            """
            core.seepage_mesh_set_cell_volume(self.model.handle, self.index, value)

        core.use(c_double, 'seepage_mesh_get_cell_attr', c_void_p, c_size_t, c_size_t)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取单元格的自定义属性。

            Args:
                index (int | None): 属性 id（整数，**由调用方自己约定**——本
                    类型没有属性名注册表）；``None`` 时直接返回 ``default_val``。
                default_val (Any): 属性不存在 / 越界 / 超出范围时的默认值。
                **valid_range: ``left`` / ``right`` 闭区间（旧名 ``min`` /
                    ``max`` 已弃用），缺省 ``[-1e100, 1e100]``。

            Returns:
                float | Any: 属性值；未赋值时内核返回 ``1.0e200``
                    （``ZML_ATTR_INF``），被默认区间过滤掉后
                    返回 ``default_val``。

            Notes:
                id ≥ ``ZML_ATTR_NMAX``（1000）无效。

            Modified by DeepSeek, 2026-11-20: 补属性 id 由调用方约定、1e200 哨兵、
                区间关键字与缺省值、id 上限。
            """
            if index is None:
                return default_val
            value = core.seepage_mesh_get_cell_attr(self.model.handle, self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        core.use(None, 'seepage_mesh_set_cell_attr', c_void_p, c_size_t, c_size_t, c_double)

        def set_attr(self, index, value):
            """
            写单元格的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时不做任何操作。
                value (float | None): 属性值；``None`` 写入 ``1.0e200``
                    （标记为无效）。

            Returns:
                Cell: self（便于链式调用）。

            Notes:
                id ≥ 1000 的写入被内核忽略；属性数组按需扩到 ``index + 1``。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义、id 上限与扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.seepage_mesh_set_cell_attr(self.model.handle, self.index, index, value)
            return self

        core.use(c_size_t, 'seepage_mesh_cell_get_face_n', c_void_p, c_size_t)

        @property
        def face_number(self):
            """
            与这个 Cell 相连的 Face 数量（= 邻接的 Cell 数量）。

            Returns:
                int: ``pnw::topology_ty::node_ty.get_link_number()``
。

            Modified by DeepSeek, 2026-11-20: 补数据来源与"等于相邻 Cell 数"。
            """
            return core.seepage_mesh_cell_get_face_n(self.model.handle, self.index)

        @property
        def cell_number(self):
            """
            与这个 Cell 相邻的 Cell 数量。

            Returns:
                int: 与 :attr:`face_number` 相同（每条 Face 连接一个相邻
                    Cell，孔隙网络里不存"多重边"）。

            Modified by DeepSeek, 2026-11-20: 补与 face_number 相等的原因。
            """
            return self.face_number

        core.use(c_size_t, 'seepage_mesh_cell_get_face_id', c_void_p, c_size_t, c_size_t)

        def get_face(self, index: int) -> Optional["SeepageMesh.Face"]:
            """
            取相邻的第 ``index`` 条 Face。

            Args:
                index (int): **邻接表**序号（``0 <= index < face_number``），
                    不是全局 face id；支持负索引。

            Returns:
                SeepageMesh.Face: 对应的 Face。

            Raises:
                ctypes.ArgumentError: 索引越界时（``get_index`` 返回 None，然后
                    被当作 ``c_size_t`` 传给内核，ctypes 拒绝 None）。**不是**
                    ``IndexError``——原文档这么写，但实现里没有这个异常。

            Modified by DeepSeek, 2026-11-20: 澄清 index 是邻接表下标、支持负索引，
                并更正 Raises —— 越界是 ``ctypes.ArgumentError`` 而非 ``IndexError``。
            """
            index_ = get_index(index, self.face_number)
            return self.model.get_face(
                core.seepage_mesh_cell_get_face_id(self.model.handle, self.index, index_))

        core.use(c_size_t, 'seepage_mesh_cell_get_cell_id', c_void_p, c_size_t, c_size_t)

        def get_cell(self, index: int) -> Optional["SeepageMesh.Cell"]:
            """
            取第 ``index`` 个相邻 Cell。

            Args:
                index (int): 邻接表序号（``0 <= index < cell_number``），与
                    :meth:`get_face` 用的是同一套邻接顺序（内核同一条 link 的
                    另一端）；支持负索引。

            Returns:
                SeepageMesh.Cell: 相邻 Cell。

            Raises:
                ctypes.ArgumentError: 索引越界时（同 :meth:`get_face`，实现里没有
                    ``IndexError``）。

            Modified by DeepSeek, 2026-11-20: 补邻接顺序一致、负索引，并更正
                Raises 为 ``ctypes.ArgumentError``。
            """
            index_ = get_index(index, self.cell_number)
            return self.model.get_cell(
                core.seepage_mesh_cell_get_cell_id(self.model.handle, self.index, index_))

        @property
        def cells(self) -> Iterable['SeepageMesh.Cell']:
            """
            迭代所有相邻 Cell。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.cell_number, lambda m, ind: m.get_cell(ind))

        @property
        def faces(self) -> Iterable['SeepageMesh.Face']:
            """
            迭代这个 Cell 周围的所有 Face。

            Returns:
                Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

            Modified by DeepSeek, 2026-11-20: 补迭代器语义。
            """
            return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

    class Face(Object):
        """
        连接两个相邻 Cell 的过流面（内核 ``pnw::__geometry::bond_ty``）。

        内核字段只有 ``double length``（过流距离 [m]）、``double area``（过流
        面积 [m²]）和 ``vector<double> attrs``，**新建时 length 与 area 都是
        -1**；两端的 Cell 索引存在 ``pnw::topology_ty`` 的
        ``vector<pair<size,size>>`` 里，本类只读。

        :attr:`length` 与 :attr:`dist` 是同一个字段的两个名字（后者更直观）。
        它**不会**随 Cell 坐标自动更新：:meth:`SeepageMesh.add_face` 建面时按
        两 Cell 中心距写一次，之后改 :attr:`SeepageMesh.Cell.pos` 不会重算，
        需要的话自己再赋一次值。:attr:`pos` 才是现算的（两端 Cell 坐标平均）。

        本对象是 ``(model, index)`` 视图：``clear`` / ``load`` /
        ``from_mesh3(buffer=...)`` 之后 ``index`` 可能指向别的 Face。

        Modified by DeepSeek, 2026-11-20: 补内核结构、默认值 -1、端点存在
        topology 里、length 不随坐标自动更新、length 与 dist 同义、视图失效。
        """

        def __init__(self, model: 'SeepageMesh', index: int):
            """
            初始化 Face 对象（绑定已有下标，不新建 Face）。

            Args:
                model (SeepageMesh): 所属的渗流网格模型
                index (int): 面的索引，必须小于模型中的面的数量

            Raises:
                AssertionError: 参数类型不对，或 ``index >= model.face_number``

            Modified by DeepSeek, 2026-11-20: 补 Raises 的两种触发条件。
            """
            assert isinstance(model, SeepageMesh)
            assert isinstance(index, int)
            assert index < model.face_number
            self.model: SeepageMesh = model
            self.index: int = index

        def __str__(self):
            """
            返回Face对象的字符串表示。

            Returns:
                str: 包含Face对象的句柄、索引、面积和长度信息的字符串。
            """
            return (
                f'zml.SeepageMesh.Face(handle = {self.model.handle}, '
                f'index = {self.index}, '
                f'area = {self.area}, length = {self.length}) ')

        core.use(None, 'seepage_mesh_set_face_area', c_void_p, c_size_t, c_double)
        core.use(c_double, 'seepage_mesh_get_face_area', c_void_p, c_size_t)

        @property
        def area(self):
            """
            过流横截面积。

            Returns:
                float: 面积，单位 m²；新建且未设置时为 **-1**（"未设置"哨兵）。

            Notes:
                直接映射内核字段 ``bond._Myarea``，不随 Cell 坐标或体积变化。
                ``tfc.add_mesh`` 抄的就是这个值（写进模型的 ``area`` 属性），
                所以它是后续 ``g0 = area·perm/length`` 的基础。

            Modified by DeepSeek, 2026-11-20: 补单位、默认值 -1、与 tfc 的关系。
            """
            return core.seepage_mesh_get_face_area(self.model.handle, self.index)

        @area.setter
        def area(self, value):
            """
            设置过流横截面积。

            Args:
                value (float): 面积，单位 m²。本层不做正负/零校验。

            Modified by DeepSeek, 2026-11-20: 补单位与"不做校验"。
            """
            core.seepage_mesh_set_face_area(self.model.handle, self.index, value)

        core.use(None, 'seepage_mesh_set_face_length',
                 c_void_p, c_size_t, c_double)
        core.use(c_double, 'seepage_mesh_get_face_length', c_void_p, c_size_t)

        @property
        def length(self):
            """
            两 Cell 之间的过流距离。

            Returns:
                float: 距离，单位 m；新建且未设置时为 **-1**。

            Notes:
                * 这是内核存在 bond 里的**独立数值**，不是由 Cell 坐标现算的；
                  改 :attr:`SeepageMesh.Cell.pos` 不会更新它（见类说明）；
                * :meth:`SeepageMesh.add_face` 在 ``dist=None`` 时会按两端
                  Cell 中心距自动写一次；
                * ``length`` 与 :attr:`dist` 是同一个字段，写哪个都行。

            Modified by DeepSeek, 2026-11-20: 更正原 Note（"清晰表示流动距离可用
                dist"）—— 补默认值 -1、不随坐标自动更新、add_face 的自动写入、
                与 dist 同义。
            """
            return core.seepage_mesh_get_face_length(self.model.handle, self.index)

        @length.setter
        def length(self, value):
            """
            设置两 Cell 之间的过流距离。

            Args:
                value (float): 距离，单位 m。

            Notes:
                这是"直接写一个数"，不会校验它是否等于两端 Cell 的实际中心距，
                也不会反过来移动 Cell。写完后 :attr:`dist` 读到的就是它。

            Modified by DeepSeek, 2026-11-20: 补单位、不校验与 Cell 距离一致、
                与 dist 共享字段。
            """
            core.seepage_mesh_set_face_length(self.model.handle, self.index, value)

        @property
        def dist(self):
            """
            两 Cell 之间的过流距离（:attr:`length` 的别名，读写同一个字段）。

            Returns:
                float: 距离，单位 m；未设置时为 -1。

            Modified by DeepSeek, 2026-11-20: 补"与 length 同一字段"、单位与默认值。
            """
            return self.length

        @dist.setter
        def dist(self, value):
            """
            设置两 Cell 之间的过流距离（等价于写 :attr:`length`）。

            Args:
                value (float): 距离，单位 m。

            Modified by DeepSeek, 2026-11-20: 补"等价于写 length"与单位。
            """
            self.length = value

        @property
        def pos(self) -> Tuple[float, ...]:
            """
            面中心：**两端 Cell 当前坐标的平均值**（现算）。

            Returns:
                tuple[float, ...]: ``(x, y, z)``，单位 m。

            Raises:
                AssertionError: 某一端不是 :class:`SeepageMesh.Cell`（理论上不会
                    发生：Face 恒连 2 个合法 Cell）。

            Notes:
                与 :attr:`length` 不同，这里每次调用都重新读两端 Cell 的坐标，
                所以改 Cell 坐标后 ``pos`` 会变、``length`` 不会。

            Modified by DeepSeek, 2026-11-20: 补现算（随 Cell 坐标变化）、单位、
                断言。
            """
            c0 = self.get_cell(0)
            assert isinstance(c0, SeepageMesh.Cell)

            c1 = self.get_cell(1)
            assert isinstance(c1, SeepageMesh.Cell)

            p0 = c0.pos
            p1 = c1.pos
            return tuple([(p0[i] + p1[i]) / 2 for i in range(len(p0))])

        core.use(c_size_t, 'seepage_mesh_get_face_end0', c_void_p, c_size_t)

        @property
        def cell_i0(self):
            """
            第 0 个端点 Cell 的**全局索引**。

            Returns:
                int: 内核 ``topology_ty::get_link(bond_id).first``
                    ；就是建面时
                    :meth:`SeepageMesh.add_face` 的第一个参数。

            Modified by DeepSeek, 2026-11-20: 补数据来源与"建面时的第一个参数"。
            """
            return core.seepage_mesh_get_face_end0(self.model.handle, self.index)

        core.use(c_size_t, 'seepage_mesh_get_face_end1', c_void_p, c_size_t)

        @property
        def cell_i1(self):
            """
            第 1 个端点 Cell 的**全局索引**。

            Returns:
                int: 内核 ``topology_ty::get_link(bond_id).second``；就是建面时
                    :meth:`SeepageMesh.add_face` 的第二个参数。

            Modified by DeepSeek, 2026-11-20: 补数据来源与"建面时的第二个参数"。
            """
            return core.seepage_mesh_get_face_end1(self.model.handle, self.index)

        @property
        def cell_ids(self):
            """
            两端 Cell 的全局索引。

            Returns:
                tuple[int, int]: ``(cell_i0, cell_i1)``，与建面时传入的顺序一致。

            Modified by DeepSeek, 2026-11-20: 补顺序语义。
            """
            return self.cell_i0, self.cell_i1

        @property
        def link(self):
            """
            两端 Cell 的全局索引（:attr:`cell_ids` 的别名）。

            Returns:
                tuple[int, int]: ``(cell_i0, cell_i1)``。

            Notes:
                ``tfc.add_mesh`` 就是用 ``face.link[0]`` / ``face.link[1]`` 加
                上 cell 偏移去定位新模型里的两个 Cell 的。

            Modified by DeepSeek, 2026-11-20: 补"cell_ids 的别名"、返回值顺序与
                在 tfc.add_mesh 中的用途。
            """
            return self.cell_ids

        @property
        def cell_number(self):
            """
            与此 Face 相连的 Cell 数量。

            Returns:
                int: 恒为 2（硬编码；内核拓扑里 Face 就是一对端点的 pair）。

            Modified by DeepSeek, 2026-11-20: 补"硬编码为 2"的依据。
            """
            return 2

        def get_cell(self, i: int) -> Optional["SeepageMesh.Cell"]:
            """
            取第 ``i`` 个端点 Cell。

            Args:
                i (int): 端点序号，只能是 0 或 1（支持负索引：``-1`` = 第 1 个）。

            Returns:
                SeepageMesh.Cell | None: 对应端点；``i`` 越界时返回 **None**
                    （实现里没有 ``IndexError``——原文档写错了）。

            Modified by DeepSeek, 2026-11-20: 更正 Raises —— 越界返回 None 而不是
                抛 IndexError；补负索引。
            """
            idx = get_index(i, 2)
            if idx is not None:
                if idx > 0:
                    return self.model.get_cell(self.cell_i1)
                else:
                    return self.model.get_cell(self.cell_i0)
            else:
                return None

        def cells(self) -> Tuple["SeepageMesh.Cell", "SeepageMesh.Cell"]:
            """
            取两端 Cell（注意：这是**方法**，不是属性）。

            Returns:
                tuple[Cell, Cell]: ``(cell_i0 对应的 Cell, cell_i1 对应的 Cell)``。

            Raises:
                AssertionError: 任一端不是合法的 :class:`SeepageMesh.Cell`
                    （正常情况下不会发生）。

            Modified by DeepSeek, 2026-11-20: 补"是方法而非属性"、返回顺序与断言。
            """
            c0 = self.get_cell(0)
            c1 = self.get_cell(1)
            assert isinstance(c0, SeepageMesh.Cell)
            assert isinstance(c1, SeepageMesh.Cell)
            return c0, c1

        core.use(c_double, 'seepage_mesh_get_face_attr', c_void_p, c_size_t, c_size_t)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            读取 Face 的自定义属性。

            Args:
                index (int | None): 属性 id（整数，由调用方约定）；``None`` 时
                    直接返回 ``default_val``。
                default_val (Any): 属性不存在 / 越界 / 超出范围时的默认值。
                **valid_range: ``left`` / ``right`` 闭区间（旧名 ``min`` /
                    ``max`` 已弃用），缺省 ``[-1e100, 1e100]``。

            Returns:
                float | Any: 属性值；未赋值时内核返回 ``1.0e200``，被默认区间
                    过滤后返回 ``default_val``。

            Notes:
                机制与 :meth:`SeepageMesh.Cell.get_attr` 相同；id ≥ 1000 无效。

            Modified by DeepSeek, 2026-11-20: 补属性 id 由调用方约定、1e200 哨兵、
                区间关键字与缺省值、id 上限。
            """
            if index is None:
                return default_val
            value = core.seepage_mesh_get_face_attr(self.model.handle, self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        core.use(None, 'seepage_mesh_set_face_attr', c_void_p, c_size_t, c_size_t, c_double)

        def set_attr(self, index, value):
            """
            写 Face 的自定义属性。

            Args:
                index (int | None): 属性 id；``None`` 时不做任何操作。
                value (float | None): 属性值；``None`` 写入 ``1.0e200``
                    （标记为无效）。

            Returns:
                Face: self（便于链式调用）。

            Notes:
                id ≥ 1000 的写入被内核忽略；属性数组按需扩到 ``index + 1``。

            Modified by DeepSeek, 2026-11-20: 补 None 的语义、id 上限与扩容。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.seepage_mesh_set_face_attr(self.model.handle, self.index, index, value)
            return self

    core.use(c_void_p, 'new_seepage_mesh')
    core.use(None, 'del_seepage_mesh', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        创建（或包装）一个渗流网格对象。

        Args:
            path (str, optional): 要加载的网格文件路径（格式由扩展名决定，见
                :meth:`save`）。给字符串时构造完立即 :meth:`load`。
            handle (Any, optional): 已有的内核句柄；给出时**借用**（不新建、
                不释放），``path`` 被忽略。

        Notes:
            两个都不给时调用内核 ``new_seepage_mesh()`` 建空网格（``pnw::geometry_ty``）；
            对象析构时用 ``del_seepage_mesh`` 释放自己持有的句柄。

        Modified by DeepSeek, 2026-11-20: 补 path/handle 的优先级、借用句柄不释放、
            空网格的创建方式。
        """
        super().__init__(handle, core.new_seepage_mesh, core.del_seepage_mesh)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self) -> str:
        """返回调试用的字符串表示（句柄与 cell/face 数量）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (
            f'{type(self).__name__}(handle={int(self.handle)}, '
            f'cell_n={self.cell_number}, '
            f'face_n={self.face_number})')

    def __str__(self) -> str:
        """
        调试/日志用的字符串表示。

        Returns:
            str: ``SeepageMesh(handle=..., cell_n=..., face_n=..., volume=...)``；
                ``volume`` 是逐个 Cell 累加的 :attr:`volume`（所以 Cell 的
                ``vol`` 为 -1 时这个数也可能是负的）。

        Modified by DeepSeek, 2026-11-20: 补字段顺序与 volume 的含义（可能为负）。
        """
        return (
            f'{type(self).__name__}(handle={int(self.handle)}, '
            f'cell_n={self.cell_number}, '
            f'face_n={self.face_number}, '
            f'volume={self.volume})')

    core.use(None, 'seepage_mesh_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存整个渗流网格（Cell/Face 的几何 + 属性）。

        Args:
            path (str): 保存路径；父目录不存在会自动创建。只有 ``str`` 才会
                真的保存，其他类型静默忽略。

        Raises:
            RuntimeError: 文件打不开或 boost 序列化失败（内核记录错误 →
                ``core.run`` 抛 ``RuntimeError``）。

        Notes:
            格式只由扩展名决定（转小写后：含
            ``txt`` / ``text`` → 文本归档；含 ``xml`` → XML 归档；其余或无扩展名
            → 二进制归档）::

                .txt / .text   跨平台，基本不可读
                .xml           可读、体积最大、最慢，跨平台
                其他           二进制，最快最小，但 Windows 与 Linux 之间不可通读

            保存的内容是 ``pnw::geometry_ty`` 全量：topology + nodes（pos /
            volume / attrs）+ bonds（length / area / attrs）。**不含**属性名
            注册表（本类型没有）。加载必须用同样的格式。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则、父目录、非 str 静默、
            保存内容（无 keys）、二进制不跨平台。
        """
        if isinstance(path, str):
            make_parent(path)
            core.seepage_mesh_save(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_mesh_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        从文件加载渗流网格（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（见 :meth:`save`）。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath`）。
            RuntimeError: 反序列化失败（扩展名与内容不符、文件损坏、版本不兼容）。

        Notes:
            加载会整体覆盖 topology / nodes / bonds；之前取到的
            :class:`SeepageMesh.Cell` / :class:`SeepageMesh.Face` 视图全部失效。
            只有 ``str`` 才会真的加载。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、视图失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.seepage_mesh_load(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_mesh_clear', c_void_p)

    def clear(self):
        """
        清空网格中的所有 cell 和 face（连同它们的属性值），使网格回到空状态。

        底层调用 ``seepage_mesh_clear``，会同时清空拓扑（cell 之间的连接）与几何
        数据；网格对象本身仍可继续 :meth:`add_cell` / :meth:`add_face`。

        Modified by DeepSeek, 2026-11-20: 补清空范围（cell/face 及其属性）与对象
        仍可继续使用。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— ``seepage_mesh_clear``
        → ``pnw::data_ty::clear()``，清 topology + nodes +
        bonds；之前取到的 Cell/Face 视图全部失效。
        """
        core.seepage_mesh_clear(self.handle)

    core.use(c_size_t, 'seepage_mesh_get_cell_n', c_void_p)

    @property
    def cell_number(self) -> int:
        """
        Cell 数量。

        Returns:
            int: 内核 ``get_node_number()``（``pnw::data_ty``，即 nodes 的
                ``size()``），O(1)。

        Modified by DeepSeek, 2026-11-20: 补数据来源（= nodes.size()）。
        """
        return core.seepage_mesh_get_cell_n(self.handle)

    def get_cell(self, ind) -> Optional["SeepageMesh.Cell"]:
        """
        返回第 ind 个 Cell；索引越界时返回 None。

        Args:
            ind (int): Cell 的索引，支持负索引（-1 表示最后一个）。

        Returns:
            SeepageMesh.Cell: 索引有效时返回 Cell 对象；否则返回 None。

        Modified by DeepSeek, 2026-11-20: 补负索引支持与越界返回 None。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— 只取索引，不看别的：
        内核 ``get_node(id)`` 用 ``ZML_ASSERT_LESS`` 检查范围（Release 下被构建
        掉），真正的越界保护来自 Python 侧的 ``get_index``。
        """
        ind = get_index(ind, self.cell_number)
        if ind is not None:
            return SeepageMesh.Cell(self, ind)
        else:
            return None

    core.use(c_size_t, 'seepage_mesh_get_nearest_cell_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_cell(self, pos: Union[Tuple[float, float, float], List[float]]) -> Optional["SeepageMesh.Cell"]:
        """
        取距离给定位置最近的 Cell。

        Args:
            pos (tuple | list): 三维坐标 ``(x, y, z)`` [m]。某个维度给 ``None``
                表示"忽略该维度"。

        Returns:
            SeepageMesh.Cell | None: 最近 Cell；网格为空时返回 None。

        Notes:
            * ``None`` 维度在本层被替换成 ``1.0e210``，内核
              ``point_distance`` 会跳过差值 ``≥ 1e200`` 的维度
              于是该维度不参与比较；
            * 内核 ``seepage_mesh_get_nearest_cell_id`` 用
              ``get_nearest_index`` 线性扫描（O(n)），并列取较小下标。

        Modified by DeepSeek, 2026-11-20: 补单位、``None`` 维度被忽略的机制、
            线性扫描与空网格返回 None。
        """
        if self.cell_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]  # 在内核中，自动忽略大于1e200的坐标
            return self.get_cell(core.seepage_mesh_get_nearest_cell_id(self.handle, pos[0], pos[1], pos[2]))
        else:
            return None

    core.use(c_size_t, 'seepage_mesh_get_face_n', c_void_p)

    @property
    def face_number(self) -> int:
        """
        Face 数量。

        Returns:
            int: 内核 ``get_bond_number()``（= ``topology_ty::get_link_number()``，
                即 bonds 的 ``size()``），O(1)。

        Modified by DeepSeek, 2026-11-20: 补数据来源（= bonds.size()）。
        """
        return core.seepage_mesh_get_face_n(self.handle)

    core.use(c_size_t, 'seepage_mesh_get_face', c_void_p, c_size_t, c_size_t)

    def get_face(self, ind=None, cell_0=None, cell_1=None) -> Optional["SeepageMesh.Face"]:
        """
        返回第 ind 个 Face，或者查找连接两个给定 Cell 的 Face。

        Args:
            ind (int, optional): 面的索引，支持负索引（-1 表示最后一个）。
                如果提供，则返回该索引对应的 Face。
            cell_0 (SeepageMesh.Cell, optional): 第一个单元格。
                如果 ind 未提供，则需要提供此参数。
            cell_1 (SeepageMesh.Cell, optional): 第二个单元格。
                如果 ind 未提供，则需要提供此参数。

        Returns:
            SeepageMesh.Face: 找到的 Face；索引越界或两 Cell 之间没有 Face 时
                返回 None。

        Raises:
            AssertionError: ind 与 (cell_0, cell_1) 的提供方式不符合要求，或两个
                Cell 不属于当前网格。

        Modified by DeepSeek, 2026-11-20: 补负索引支持、两种查找方式各自的
        "找不到时返回 None"，以及 Raises 的完整条件。
        """
        if ind is not None:
            assert cell_0 is None and cell_1 is None
            ind = get_index(ind, self.face_number)
            if ind is not None:
                return SeepageMesh.Face(self, ind)
            else:
                return None
        else:
            assert cell_0 is not None and cell_1 is not None
            assert isinstance(cell_0, SeepageMesh.Cell)
            assert isinstance(cell_1, SeepageMesh.Cell)
            assert cell_0.model.handle == self.handle
            assert cell_1.model.handle == self.handle
            ind = core.seepage_mesh_get_face(self.handle, cell_0.index,
                                             cell_1.index)
            if ind < self.face_number:
                return SeepageMesh.Face(self, ind)
            else:
                return None

    core.use(c_size_t, 'seepage_mesh_add_cell', c_void_p)

    def add_cell(self, *, pos=None, vol=None) -> "SeepageMesh.Cell":
        """
        在网格末尾添加一个 Cell，并返回它。

        Args:
            pos (tuple | list, optional): 新 Cell 的中心坐标 ``(x, y, z)``，单位 m；
                为 None 时保持内核新建时的默认值（不额外设置）。
            vol (float, optional): 新 Cell 的体积 [m^3]；为 None 时保持内核默认值。

        Returns:
            SeepageMesh.Cell: 新添加的 Cell，其索引等于添加前的 ``cell_number``。

        Notes:
            这里只设置几何数据，不涉及压力 / 流体等物理量。建好网格后通常把它传给
            ``tfc.create(mesh=mesh)``（内部走 ``tfc.add_mesh``）：后者只从网格抄
            Cell 的 ``pos`` / ``vol`` 和 Face 的 ``area`` / ``length``，不写
            ``perm`` / ``cond`` / ``g0`` 等属性。

        Raises:
            AssertionError: 内核添加失败、取不到新 Cell 时抛出。

        Modified by DeepSeek, 2026-11-20: 补 pos/vol 的单位与默认值、返回值的索引
        规律，以及它与 ``tfc.create(mesh=...)`` 的关系。

        Modified by DeepSeek, 2026-11-20: 补实现出处与具体默认值 ——
        ``seepage_mesh_add_cell`` → ``pnw::data_ty::add_node()``
        ：新 node 的 ``pos = (0,0,0)``、``volume = -1``，
        所以不传 ``pos`` / ``vol`` 时读到的是这两个值（``vol`` 是 -1 而不是 0）。
        """
        cell = self.get_cell(core.seepage_mesh_add_cell(self.handle))
        assert cell is not None, "Failed to add cell"
        if pos is not None:
            cell.pos = pos
        if vol is not None:
            cell.vol = vol
        return cell

    core.use(c_size_t, 'seepage_mesh_add_face', c_void_p, c_size_t, c_size_t)

    def add_face(self, cell_0, cell_1, *, dist=None, area=None) -> "SeepageMesh.Face":
        """
        添加一个 Face，连接两个给定的 Cell；若该连接已存在则返回已有的 Face。

        Args:
            cell_0 (int | SeepageMesh.Cell): 第一个 Cell（索引或对象，须属于本网格）。
            cell_1 (int | SeepageMesh.Cell): 第二个 Cell。
            dist (float, optional): 两 Cell 间的过流距离 [m]。为 None 时用两 Cell
                中心点距离自动计算；算出的距离 > 1e20 或 < 1e-20 时不设置。
            area (float, optional): 过流面积 [m^2]。为 None 时不设置。

        Returns:
            SeepageMesh.Face: 新添加的 Face；若两 Cell 之间已有 Face，则返回已有的
                那个（此时 dist/area 不会覆盖它原有的值）。

        Raises:
            AssertionError: 传入的 Cell 不属于当前网格；或 ``cell_0 == cell_1`` /
                索引越界导致内核建面失败。

        Notes:
            只有**新建** Face 时才写入 area/dist。和 :meth:`add_cell` 一样，这里只建
            几何，物性（如 ``cond``）由 ``tfc`` 侧再设置。

        Modified by DeepSeek, 2026-11-20: 补重复连接的语义（复用已有 Face、不覆盖
        属性）、dist 的自动计算与有效范围、单位，以及与 ``tfc`` 的分工。

        Modified by DeepSeek, 2026-11-20: 补实现出处 —— 内核
        ``seepage_mesh_add_face`` → ``add_bond`` → ``pnw::topology_ty::add_link``
        ：``cell_0 == cell_1`` 或索引越界时返回
        ``SIZE_MAX``，本层随后 ``get_face`` 得到 None、``assert`` 抛
        ``AssertionError``；已连接时返回**原来那条** bond 的 id，因此代码里那句
        ``self.face_number > face_n`` 判断为假、不会写 area/dist。
        """
        if isinstance(cell_0, SeepageMesh.Cell):
            assert cell_0.model.handle == self.handle
            cell_0 = cell_0.index

        if isinstance(cell_1, SeepageMesh.Cell):
            assert cell_1.model.handle == self.handle
            cell_1 = cell_1.index

        face_n = self.face_number
        idx = core.seepage_mesh_add_face(self.handle, cell_0, cell_1)
        face = self.get_face(idx)
        assert face is not None, "Failed to add face"

        if self.face_number > face_n:  # a new face
            assert idx == face_n
            if area is not None:
                face.area = area
            if dist is None:
                p0 = face.get_cell(0).pos
                p1 = face.get_cell(1).pos
                dist = get_distance(p0, p1)
                if dist > 1.0e20 or dist < 1.0e-20:
                    dist = None
            if dist is not None:
                face.dist = dist

        return face

    @property
    def cells(self) -> Iterable['SeepageMesh.Cell']:
        """
        迭代所有 Cell（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

        Modified by DeepSeek, 2026-11-20: 补迭代器语义。
        """
        return Iterator(self, self.cell_number, lambda m, ind: m.get_cell(ind))

    @property
    def faces(self) -> Iterable['SeepageMesh.Face']:
        """
        迭代所有 Face（按索引顺序）。

        Returns:
            Iterator: :class:`zmlx.exts._utils.Iterator`（长度创建时固定）。

        Modified by DeepSeek, 2026-11-20: 补迭代器语义。
        """
        return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

    @property
    def volume(self):
        """
        整个网格的总体积（所有 Cell 的 :attr:`Cell.vol` 之和）。

        Returns:
            float: 体积，单位 m³。

        Notes:
            纯 Python 累加（O(cell_number)），**不做过滤**：新建而未设 ``vol``
            的 Cell 是 -1，也会被加进去，所以空网格返回 0、只有默认 Cell 时返回
            负数。这不是内核的 ``get_mesh_volume``（那个是给 Mesh3 的 body 用的）。

        Modified by DeepSeek, 2026-11-20: 补单位、累加方式（O(n)）、不跳过 -1，
            以及与内核 Mesh3 体积函数的区别。
        """
        vol = 0
        for cell in self.cells:
            vol += cell.vol
        return vol

    def load_ascii(self, *args, **kwargs):
        """
        【已弃用】加载 ASCII 格式的网格数据。

        Args:
            *args, **kwargs: 原样转交给
                :func:`zmlx.seepage_meshes.io.load_ascii`（本层额外补
                ``mesh=self``）。

        Returns:
            None: 转发函数的返回值；内核对 ``self`` 就地写入。

        Raises:
            DeprecationWarning: 每次调用都会先发一条（用 ``zmlx.system.warn``，
                同时计入当日日志标签）——按计划 2025-5-27 之后移除。

        Modified by DeepSeek, 2026-11-20: 补转发的目标/参数补齐、就地写入、弃用
            警告的机制。
        """
        warn('SeepageMesh.load_ascii will be removed '
                      'after 2025-5-27, '
                      'please use the function in '
                      'zmlx.seepage_meshes.ascii instead',
                      DeprecationWarning, stacklevel=2)
        from zmlx.seepage_meshes.io import load_ascii
        load_ascii(*args, **kwargs, mesh=self)

    def save_ascii(self, *args, **kwargs):
        """
        【已弃用】把网格保存成 ASCII 格式。

        Args:
            *args, **kwargs: 原样转交给
                :func:`zmlx.seepage_meshes.io.save_ascii`（本层额外补
                ``mesh=self``）。

        Returns:
            None: 转发函数的返回值。

        Raises:
            DeprecationWarning: 每次调用都会先发一条（``zmlx.system.warn``）——
                按计划 2025-5-27 之后移除。

        Modified by DeepSeek, 2026-11-20: 补转发目标/参数补齐与弃用警告机制。
        """
        warn('SeepageMesh.save_ascii will be removed '
                      'after 2025-5-27, '
                      'please use the function in '
                      'zmlx.seepage_meshes.ascii instead',
                      DeprecationWarning, stacklevel=2)
        from zmlx.seepage_meshes.io import save_ascii
        save_ascii(*args, **kwargs, mesh=self)

    @staticmethod
    def load_mesh(*args, **kwargs):
        """
        【已弃用】加载网格数据（静态方法，返回新的网格对象）。

        Args:
            *args, **kwargs: 原样转交给
                :func:`zmlx.seepage_meshes.io.load_mesh`。

        Returns:
            SeepageMesh: 转发函数的返回值。

        Raises:
            DeprecationWarning: 每次调用都会先发一条（``zmlx.system.warn``）——
                按计划 2025-5-27 之后移除。

        Modified by DeepSeek, 2026-11-20: 补转发目标、返回值与弃用警告机制。
        """
        warn('SeepageMesh.load_mesh will be removed '
                      'after 2025-5-27, '
                      'please use the function in '
                      'zmlx.seepage_meshes.load_mesh instead',
                      DeprecationWarning, stacklevel=2)
        from zmlx.seepage_meshes.io import load_mesh as load
        return load(*args, **kwargs)

    @staticmethod
    def create_cube(*args, **kwargs):
        """
        【已弃用】创建一个长方体网格（静态方法）。

        Args:
            *args, **kwargs: 原样转交给
                :func:`zmlx.seepage_meshes.cube.create_cube`。

        Returns:
            SeepageMesh: 转发函数返回的新网格。

        Raises:
            DeprecationWarning: 每次调用都会先发一条（``zmlx.system.warn``）——
                按计划 2025-5-27 之后移除。

        Modified by DeepSeek, 2026-11-20: 补转发目标、返回值与弃用警告机制。
        """
        warn(
            'The zml.SeepageMesh.create_cube will be removed '
            'after 2025-5-27. '
            'please use the function create_cube from zmlx instead',
            DeprecationWarning, stacklevel=2)
        from zmlx.seepage_meshes.cube import create_cube as create
        return create(*args, **kwargs)

    @staticmethod
    def create_cylinder(*args, **kwargs):
        """
        【已弃用】创建一个圆柱体网格（静态方法）。

        Args:
            *args, **kwargs: 原样转交给
                :func:`zmlx.seepage_meshes.cylinder.create_cylinder`。

        Returns:
            SeepageMesh: 转发函数返回的新网格。

        Raises:
            DeprecationWarning: 每次调用都会先发一条（``zmlx.system.warn``）——
                按计划 2025-5-27 之后移除。

        Modified by DeepSeek, 2026-11-20: 补转发目标、返回值与弃用警告机制。
        """
        warn(
            'The zml.SeepageMesh.create_cylinder will be removed'
            ' after 2025-5-27. '
            'please use zmlx.seepage_meshes.cylinder.create_cylinder instead',
            DeprecationWarning, stacklevel=2)
        from zmlx.seepage_meshes.cylinder import create_cylinder as create
        return create(*args, **kwargs)

    core.use(None, 'seepage_mesh_find_inner_face_ids',
             c_void_p, c_void_p, c_void_p)

    def find_inner_face_ids(self, cell_ids: UintVector, buffer=None):
        """
        找出"两端都在给定 Cell 集合里"的 Face 索引。

        Args:
            cell_ids (UintVector): Cell 索引集合（重复/越界的会被内核忽略）。
            buffer (UintVector, optional): 存放结果的缓冲区；None 时新建。
                **会被直接改写**（先清空再填），不是追加。

        Returns:
            UintVector: 存放结果的缓冲区（即传入的那个，或新建的）。

        Raises:
            AssertionError: ``cell_ids`` 不是 :class:`~zmlx.exts._vec.UintVector`。

        Notes:
            内核 ``seepage_mesh_find_inner_face_ids`` → ``pnw::find_links``
            ：先把 ``cell_ids`` 收进 ``std::set``
            （自动去重、跳过 ≥ cell 数的非法 id），再对每个 cell 遍历邻接，
            只取 ``i0 < i1`` 的那一侧，所以每条 Face 恰好出现一次。返回的
            顺序是"按 set 里 cell 索引升序 + 邻接表顺序"，**不是** face id 排序。

        Modified by DeepSeek, 2026-11-20: 补判据（两端都在集合内）、去重/越界
            忽略、每条 Face 只出现一次、返回顺序与缓冲区被覆盖。
        """
        assert isinstance(cell_ids, UintVector)
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        core.seepage_mesh_find_inner_face_ids(self.handle, buffer.handle,
                                              cell_ids.handle)
        return buffer

    core.use(None, 'seepage_mesh_from_mesh3', c_void_p, c_void_p)

    @staticmethod
    def from_mesh3(mesh3: Mesh3, buffer=None):
        """
        把 :class:`Mesh3` 转成渗流网格：**Body → Cell，Face → Face**。

        Args:
            mesh3 (Mesh3): 源三维网格。
            buffer (SeepageMesh, optional): 结果写进这个对象（内容会被
                **整体清空后覆盖**，不是追加）；None 时新建。

        Returns:
            SeepageMesh: 传入的 ``buffer``（若是 :class:`SeepageMesh`）或新建的
                实例。

        Raises:
            AssertionError: ``mesh3`` 不是 :class:`Mesh3`。
            RuntimeError: 某个 Face 同时属于 **> 2 个** Body（内核
                ``ZML_VERIFY(face.get_body_number() <= 2)`` 失败）；或 body 的
                体积计算断言失败（body 面数不足 4）。

        Notes:
            内核 ``seepage_mesh_from_mesh3`` → ``create_pnw_by_mesh3``
            规则是：

            * 先 ``clear()`` 目标网格；
            * 每个 **body** 生成一个 Cell（顺序与 body 索引一致）：``pos`` =
              体中心（各节点坐标平均）、``vol`` = 体体积；
            * 只有**恰好属于 2 个 body** 的 face 才生成 Face；
              ``area`` = 面面积，``length`` = **两个体中心之间的距离**（不是面
              自己的几何量——Mesh3 的面本来也没存长度）；
            * 只属于 0/1 个 body 的面被丢弃（边界面不成为过流面），所以
              "体数 N、面数 M" 的网格转出来通常是"N 个 Cell、内部面若干个"。

            转换后的属性（perm/cond 等）一概没有，需要再设置。

        Modified by DeepSeek, 2026-11-20: 补 buffer 被清空覆盖、Cell/Face 的
            生成规则与几何量来源（length 是两个体中心的距离）、边界面被丢弃、
            面属于 > 2 个体时报错，以及"不复制任何自定义属性"。
        """
        assert isinstance(mesh3, Mesh3)
        if not isinstance(buffer, SeepageMesh):
            buffer = SeepageMesh()
        core.seepage_mesh_from_mesh3(buffer.handle, mesh3.handle)
        return buffer


class ElementMap(HasHandle):
    """
    元素映射表：把「目标元素」映射到一组带权重的「源元素索引」。

    每个元素由若干 ``(源索引, 权重)`` 组成；权重在写入时会被归一化（见
    :meth:`add_element`），所以 :meth:`get_values` 得到的是加权平均值。典型用途是
    把一套网格（如渗流 Cell）上的物理量插值到另一套网格（如弹簧）上，见
    :class:`zmlx.utils.len0_updater.Len0Updater`。

    元素按加入顺序从 0 开始编号：:attr:`size` 是元素总数，:meth:`get_element`
    取单个元素；支持文件与字符串两种序列化方式（save/load/to_str/from_str）。

    Modified by DeepSeek, 2026-11-20: 补类说明（元素结构、权重归一化、编号方式、
    典型用途与序列化入口）。

    Modified by DeepSeek, 2026-11-20: 补实现出处与存储细节 —— 内核是
    ``zml::alpha::element_map_ty``（导出在
    内核），底层 ``std::vector<element_ty>``，
    每个 ``element_ty`` 是 ``vector<pair<size_t, double>>``。元素编号就是数组
    下标（0 起、无空洞），只能用 :meth:`add_element` 追加，没有"插入/删除单个
    元素"的接口；文本格式是每行 ``元素序号 \\t 源索引 \\t 权重``。
    """

    class Element(Object):
        """
        映射表中的一个元素（内核 ``element_map_ty::element_ty``）。

        内核结构就是 ``std::vector<std::pair<std::size_t, double>>``：一串
        ``(源索引, 权重)``。权重在写入时已归一化（见
        :meth:`ElementMap.add_element`），所以 :meth:`get_iw` 拿到的权重之和
        通常≈1，但**不保证**恰好为 1（归一化后小于 1e-3 的项会被丢掉）。

        Attributes:
            model (ElementMap): 元素所属的ElementMap实例。
            index (int): 元素的索引。

        Modified by DeepSeek, 2026-11-20: 补内核结构（pair 数组）、权重已归一化
            但不保证和为 1。
        """

        def __init__(self, model, index):
            """
            初始化元素视图（不检查索引范围）。

            Args:
                model (ElementMap): 元素所属的ElementMap实例。
                index (int): 元素的索引。

            Notes:
                **没有**任何断言：``index`` 越界也能构造出对象，只有真正读写
                （如 :attr:`size` / :meth:`get_iw`）时才会因内核
                ``std::vector::at`` 越界而抛 ``RuntimeError``。

            Modified by DeepSeek, 2026-11-20: 补"不检查索引范围"的语义与越界时
                的报错形式。
            """
            self.model = model
            self.index = index

        core.use(c_size_t, 'element_map_related_count',
                 c_void_p, c_size_t)

        @property
        def size(self):
            """
            这个元素关联了多少个源元素。

            Returns:
                int: ``element._Mydata.size()``（去重、"小权重被丢"之后的项数）。

            Raises:
                RuntimeError: 元素索引越界（内核 ``std::vector::at`` 抛异常 →
                    ``core.run`` 转成 ``RuntimeError``，消息形如
                    ``invalid vector subscript``）。

            Modified by DeepSeek, 2026-11-20: 补数据来源、越界时的 RuntimeError。
            """
            return core.element_map_related_count(self.model.handle, self.index)

        core.use(c_size_t, 'element_map_related_id',
                 c_void_p, c_size_t,
                 c_size_t)

        core.use(c_double, 'element_map_related_weight',
                 c_void_p, c_size_t,
                 c_size_t)

        def get_iw(self, i):
            """
            取第 ``i`` 项 ``(源索引, 权重)``。

            Args:
                i (int): 元素内部序号（``0 <= i < self.size``）；支持负索引。

            Returns:
                tuple[int, float] | None: ``(源索引, 归一化权重)``；``i`` 越界或
                    为 ``None`` 时返回 None。

            Notes:
                两次内核调用（``element_map_related_id`` +
                ``element_map_related_weight``），不是原子读取（单线程下无影响）。
                权重是 :meth:`ElementMap.add_element` 归一化后的值。

            Modified by DeepSeek, 2026-11-20: 补返回值的含义（归一化权重）、负
                索引、两次调用的非原子性。
            """
            i = get_index(i, self.size)
            if i is not None:
                ind = core.element_map_related_id(
                    self.model.handle, self.index, i)
                w = core.element_map_related_weight(
                    self.model.handle, self.index, i)
                return ind, w
            else:
                return None

    core.use(c_void_p, 'new_element_map')
    core.use(None, 'del_element_map', c_void_p)

    def __init__(self, path=None, handle=None):
        """
        创建（或包装）一个元素映射表。

        Args:
            path (str, optional): 要加载的文件路径（格式由扩展名决定，见
                :meth:`save`）；给字符串时构造完立即 :meth:`load`。
            handle (Any, optional): 已有内核句柄；给出时**借用**（不新建、不
                释放），``path`` 被忽略。

        Notes:
            都不给时调用 ``new_element_map()`` 建空表；析构时
            ``del_element_map``。空表的 :attr:`size` 为 0。

        Modified by DeepSeek, 2026-11-20: 补 path/handle 的优先级、借用句柄不释放、
            空表的创建方式。
        """
        super().__init__(handle, core.new_element_map,
                         core.del_element_map)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    def __repr__(self):
        """返回调试用的字符串表示（类型名、句柄与元素数量）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(None, 'element_map_save',
             c_void_p, c_char_p)

    def save(self, path):
        """
        序列化保存整个映射表。

        Args:
            path (str): 保存路径；父目录不存在会自动创建。只有 ``str`` 才会真的
                保存，其他类型静默忽略。

        Raises:
            RuntimeError: 文件打不开或 boost 序列化失败。

        Notes:
            格式只由扩展名决定（内核：含 ``txt`` /
            ``text`` → 文本归档；含 ``xml`` → XML 归档；其余或无扩展名 →
            二进制归档）::

                .txt / .text   跨平台，基本不可读
                .xml           可读、体积最大、最慢，跨平台
                其他           二进制，最快最小，但 Windows 与 Linux 之间不可通读

            存的是 ``element_map_ty``（即 ``vector<element_ty>`` 的序列化），
            加载时要使用同样的格式。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则、父目录、非 str 静默、
            二进制不跨平台。
        """
        if isinstance(path, str):
            make_parent(path)
            core.element_map_save(self.handle, make_c_char_p(path))

    core.use(None, 'element_map_load',
             c_void_p, c_char_p)

    def load(self, path):
        """
        从文件加载映射表（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（见 :meth:`save`）。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath`）。
            RuntimeError: 反序列化失败。

        Notes:
            加载会整体覆盖 ``_Mydata``；之前取到的
            :class:`ElementMap.Element` 视图随之失效。只有 ``str`` 才会真的加载。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、视图失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.element_map_load(self.handle, make_c_char_p(path))

    core.use(None, 'element_map_to_str',
             c_void_p, c_size_t)

    def to_str(self):
        """
        把映射表转成文本（每行 ``元素序号 \\t 源索引 \\t 权重``）。

        Returns:
            str: 文本形式；空元素写成 ``序号 \\t 18446744073709551615 \\t 0``
                （内核用 ``SIZE_MAX`` 标记"这个元素没有关联"）。

        Notes:
            内核 ``element_map_to_str`` 走 ``operator<<``，
            输出的是一行一条 pair，可直接被 :meth:`from_str` 读回（会重新归一化）。

        Modified by DeepSeek, 2026-11-20: 补文本格式、空元素的 ``SIZE_MAX`` 行、
            与 from_str 的配对关系。
        """
        s = String()
        core.element_map_to_str(self.handle, s.handle)
        return s.to_str()

    core.use(None, 'element_map_from_str',
             c_void_p, c_size_t)

    def from_str(self, s):
        """
        从文本恢复映射表（**替换**当前内容）。

        Args:
            s (str): 形如 :meth:`to_str` 输出的文本；先 ``String.assign`` 再交给
                内核。

        Raises:
            RuntimeError: 文本格式不对（内核 ``ZML_VERIFY(element_id < 1e8)``
                失败，或解析异常）。

        Notes:
            内核 ``operator>>``：按行读
            ``序号 源索引 权重``，**只收权重 > 0 的项**，然后重新
            :meth:`~ElementMap.add_element` 式的归一化（丢弃归一化后 ≤ 1e-3 的
            项）；元素个数由出现过的最大序号决定，中间缺的序号是空元素。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、缺省元素的处理、只收正
            权重并重新归一化、越界/格式错误时的 RuntimeError。
        """
        s2 = String()
        s2.assign(s)
        core.element_map_from_str(self.handle, s2.handle)

    core.use(c_size_t, 'element_map_size', c_void_p)

    @property
    def size(self):
        """
        映射表里的元素个数。

        Returns:
            int: ``_Mydata.size()``，O(1)；也是 :meth:`get_values` 输出向量的
                长度。

        Modified by DeepSeek, 2026-11-20: 补"等于 get_values 输出长度"。
        """
        return core.element_map_size(self.handle)

    core.use(None, 'element_map_clear', c_void_p)

    def clear(self):
        """
        清空所有元素（:attr:`size` 变为 0），之后可继续 :meth:`add_element` 追加。

        Modified by DeepSeek, 2026-11-20: 补清空后 size 归零、对象仍可继续使用。
        """
        core.element_map_clear(self.handle)

    core.use(None, 'element_map_add',
             c_void_p, c_void_p, c_void_p)

    def add_element(self, vi, vw):
        """
        在末尾追加一个元素（目标元素 ← 一组带权重的源元素）。

        Args:
            vi (IntVector | list): 源索引序列（整数）。非
                :class:`~zmlx.exts._vec.IntVector` 时会先转换。
            vw (Vector | list): 对应的权重序列（float）。非
                :class:`~zmlx.exts._vec.Vector` 时会先转换。

        Returns:
            None: 新元素的索引就是调用前的 :attr:`size`。

        Notes:
            内核 ``element_map_add``：

            * 只取 ``min(len(vi), len(vw))`` 项，多出来的被**静默忽略**；
            * 负权重按 0 处理；对每个 ``w_i = max(0, vw[i])`` 求总和，
              归一化成 ``w_i / Σw``；
            * 归一化后 ``≤ 1e-3`` 的项被**丢弃**（所以 :attr:`Element.size`
              可能小于传入长度，权重之和也可能小于 1）；
            * 同一个源索引出现多次会**合并**权重；
            * 如果所有项都被丢掉（全 0 / 全负 / 空），这个元素在表里仍是"空元素"
              （``size == 0``），:meth:`get_values` 对它会返回 ``default``。

        Modified by DeepSeek, 2026-11-20: 补长度不等时取 min、负权重按 0、归一化
            与 ≤1e-3 丢弃、重复源索引合并、全丢弃时元素为空。
        """
        if not isinstance(vi, IntVector):
            vi = IntVector(vi)
        if not isinstance(vw, Vector):
            vw = Vector(vw)
        core.element_map_add(self.handle, vi.handle, vw.handle)

    def get_element(self, index):
        """
        取第 ``index`` 个元素（视图，不检查范围）。

        Args:
            index (int): 元素索引（0 起）。

        Returns:
            ElementMap.Element: 元素视图；**不做越界检查**——索引太大也能拿到
            对象，只有之后读写（``size`` / ``get_iw``）才会抛 ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补"不检查索引范围"以及越界报错的时机。
        """
        return ElementMap.Element(self, index)

    core.use(None, 'element_map_get',
             c_void_p, c_void_p, c_void_p, c_double)

    def get_values(self, source, buffer=None, default=None):
        """
        按映射表把源网格上的数值加权平均到本网格。

        Args:
            source (Vector): 源数据向量（``source[i]`` 对应源索引 ``i``）。
            buffer (Vector, optional): 存放结果的缓冲区；None 时新建。
                **会被 resize 到 :attr:`size`**（并整体覆盖）。
            default (float, optional): 空元素（没有任何关联）用的默认值；
                None 表示 0.0。

        Returns:
            Vector: 结果缓冲区，``len == self.size``，第 ``k`` 个值是元素 ``k``
            的加权平均（权重归一化后的 ``Σ w·source[i] / Σ w``）。

        Raises:
            AssertionError: ``source`` 不是 :class:`~zmlx.exts._vec.Vector`。
            RuntimeError: 某个元素引用了 ``source`` 之外的索引
                （内核 ``std::vector::at`` 越界 → ``invalid vector subscript``）。

        Notes:
            内核 ``element_map_get``：先
            ``px->resize(self->size())``，再对每个元素并行取值；元素为空就写
            ``default_value``，否则调 ``element_ty::get_average``（按实际权重和
            相除，所以丢过小权重后结果仍正确）。注意源索引是**从 0 开始的位置
            下标**，不是"源网格对象里的 id 映射"；``source`` 必须足够长。

        Modified by DeepSeek, 2026-11-20: 补 buffer 被 resize、默认值 0.0、
            加权平均的除法、源索引越界会 RuntimeError、以及"source 要够长"。
        """
        assert isinstance(source, Vector)
        if not isinstance(buffer, Vector):
            buffer = Vector()
        if default is None:
            default = 0.0
        core.element_map_get(
            self.handle, buffer.handle, source.handle, default)
        return buffer


class Groups(HasHandle):
    """
    索引分组容器（内核侧是 ``std::vector<std::vector<std::size_t>>``）。

    每个分组是一组元素 id（例如 cell 或 face 的索引）；分组从 0 开始编号，
    :attr:`size` 是分组数，:meth:`get` 返回该分组的 :class:`UintVector`
    视图（引用容器内部数据，不拥有句柄）。典型来源是
    ``Seepage.get_cell_groups()`` / ``get_face_groups()`` 的并行分区结果。

    Modified by DeepSeek, 2026-11-20: 补类说明（底层类型、分组编号、get 返回视图、
    典型来源）。

    Modified by DeepSeek, 2026-11-20: 补实现出处与边界 —— 内核里它**不是**一个
    类，就是 ``using groups_ty = std::vector<std::vector<std::size_t>>``
    ；本层只有 new/del/save/load/size/get 六个
    导出，**没有**增删分组的接口——分组内容由内核别的函数（如
    ``Seepage.get_cell_groups()``）填充。``get`` 返回的 ``UintVector`` 借用内部
    指针，所以 ``Groups`` 被释放、或内部 vector 被重新分配（load / 重新分区）
    之后不能再用。
    """
    core.use(c_void_p, 'new_groups')
    core.use(None, 'del_groups', c_void_p)

    def __init__(self, handle=None):
        """
        创建（或包装）一个分组容器。

        Args:
            handle (c_void_p, optional): 已有内核句柄；给出时**借用**（不新建、
                不释放），否则调用 ``new_groups()`` 建一个空容器。

        Notes:
            本层没法往里加分组（没有对应导出），空容器 :attr:`size` 为 0；实际
            用法是先建空对象再交给内核函数填充（例如
            ``Seepage.get_cell_groups()``）。

        Modified by DeepSeek, 2026-11-20: 补借用句柄、空容器、以及"先建后由内核
            填充"的用法。
        """
        super().__init__(
            handle, core.new_groups, core.del_groups)

    core.use(None, 'groups_save',
             c_void_p, c_char_p)

    def save(self, path):
        """
        序列化保存所有分组。

        Args:
            path (str): 保存路径。父目录不存在会自动创建。只有 ``str`` 才会真的
                保存，其他类型静默忽略。

        Raises:
            RuntimeError: 文件打不开或 boost 序列化失败。

        Notes:
            格式只由扩展名决定（内核：含 ``txt`` /
            ``text`` → 文本归档；含 ``xml`` → XML 归档；其余或无扩展名 →
            二进制归档）::

                .txt / .text   跨平台，基本不可读
                .xml           可读、体积最大、最慢，跨平台
                其他           二进制，最快最小，但 Windows 与 Linux 之间不可通读

            内容就是 ``vector<vector<size_t>>`` 的序列化；加载须用同样格式。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则、父目录、非 str 静默、
            二进制不跨平台。
        """
        if isinstance(path, str):
            make_parent(path)
            core.groups_save(self.handle, make_c_char_p(path))

    core.use(None, 'groups_load',
             c_void_p, c_char_p)

    def load(self, path):
        """
        从文件加载分组（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（见 :meth:`save`）。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath`）。
            RuntimeError: 反序列化失败。

        Notes:
            加载会整体覆盖容器内容，之前用 :meth:`get` 拿到的 ``UintVector``
            （借用内部指针）全部失效。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、get 视图失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.groups_load(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'groups_size', c_void_p)

    @property
    def size(self):
        """
        返回分组的个数（不是所有分组内 id 的总数）。

        Returns:
            int: 分组数量；空容器为 0。

        Modified by DeepSeek, 2026-11-20: 澄清 size 是"分组数"而非"元素总数"。
        """
        return core.groups_size(self.handle)

    core.use(c_void_p, 'groups_get',
             c_void_p, c_size_t)

    def get(self, index):
        """
        返回第 index 个分组（一组元素 id）。

        Args:
            index (int): 分组索引，须满足 ``0 <= index < self.size``。

        Returns:
            UintVector: 该分组的 id 视图；引用 Groups 内部数据、不拥有句柄，
                所以 Groups 被释放后不要再使用它。

        Modified by DeepSeek, 2026-11-20: 澄清返回的是"一个分组"（id 视图、
        不拥有句柄）而不是单个元素，并补 index 的有效范围。

        Modified by DeepSeek, 2026-11-20: 补越界行为与 实现出处 —— 内核
        ``groups_get`` 做 ``&p_self->at(index)``，
        越界时 ``std::vector::at`` 抛异常 → ``RuntimeError``（不会返回 None）；
        返回的 ``UintVector(handle=...)`` 是借用视图，写它等于改 Groups 里的分组。
        """
        handle = core.groups_get(self.handle, index)
        return UintVector(handle=handle)


_RAW_MESH3: Optional[dict] = None


def _raw_mesh3() -> dict:
    """返回绕过 ``core.run`` 包装的 Mesh3 只读裸 ctypes 函数表（惰性构造、全局缓存）。

    供同包需要逐个读取大量拓扑 / 坐标的高层代码使用（例如
    :mod:`zmlx.operators.stokes3d` 的网格几何读取）：``DllCore.run`` 会在每次内核
    调用前后做错误与警告检查，逐元素读取时这部分开销远大于调用本身。这些 getter
    在合法索引下不触发内核错误；调用方批量读完后应调用一次 ``core.check_error()``。
    不要用它对网格做修改，也不要跨线程共享返回值之外的网格对象。

    Returns:
        dict: 键为简写名，值为已设好 ``restype`` / ``argtypes`` 的裸 ctypes 函数：
        ``node_number`` / ``node_pos`` / ``face_number`` / ``face_node_number`` /
        ``face_node_id`` / ``face_body_number`` / ``face_body_id`` /
        ``face_link_number`` / ``face_link_id`` / ``body_number`` /
        ``body_face_number`` / ``body_face_id`` / ``body_node_number`` /
        ``body_node_id`` / ``link_number`` / ``link_node_number`` /
        ``link_node_id`` / ``link_face_number`` / ``link_face_id``。
        参数表与 ``Mesh3`` 各方法里 ``core.use`` 的声明一致。

    Raises:
        RuntimeError: 内核库未加载。

    Created by WorkBuddy, 2026-12-26
    """
    global _RAW_MESH3
    if _RAW_MESH3 is None:
        if not core.has_dll():
            raise RuntimeError('内核库未加载，无法读取 Mesh3')
        dll = core.dll
        _RAW_MESH3 = {
            'node_number': get_func(dll, c_size_t, 'mesh3_get_node_number', c_void_p),
            'node_pos': get_func(dll, c_double, 'mesh3_get_node_pos', c_void_p, c_size_t, c_size_t),
            'face_number': get_func(dll, c_size_t, 'mesh3_get_face_number', c_void_p),
            'face_node_number': get_func(dll, c_size_t, 'mesh3_get_face_node_number', c_void_p, c_size_t),
            'face_node_id': get_func(dll, c_size_t, 'mesh3_get_face_node_id', c_void_p, c_size_t, c_size_t),
            'face_body_number': get_func(dll, c_size_t, 'mesh3_get_face_body_number', c_void_p, c_size_t),
            'face_body_id': get_func(dll, c_size_t, 'mesh3_get_face_body_id', c_void_p, c_size_t, c_size_t),
            'face_link_number': get_func(dll, c_size_t, 'mesh3_get_face_link_number', c_void_p, c_size_t),
            'face_link_id': get_func(dll, c_size_t, 'mesh3_get_face_link_id', c_void_p, c_size_t, c_size_t),
            'link_number': get_func(dll, c_size_t, 'mesh3_get_link_number', c_void_p),
            'link_node_number': get_func(dll, c_size_t, 'mesh3_get_link_node_number', c_void_p, c_size_t),
            'link_node_id': get_func(dll, c_size_t, 'mesh3_get_link_node_id', c_void_p, c_size_t, c_size_t),
            'link_face_number': get_func(dll, c_size_t, 'mesh3_get_link_face_number', c_void_p, c_size_t),
            'link_face_id': get_func(dll, c_size_t, 'mesh3_get_link_face_id', c_void_p, c_size_t, c_size_t),
            'body_number': get_func(dll, c_size_t, 'mesh3_get_body_number', c_void_p),
            'body_face_number': get_func(dll, c_size_t, 'mesh3_get_body_face_number', c_void_p, c_size_t),
            'body_face_id': get_func(dll, c_size_t, 'mesh3_get_body_face_id', c_void_p, c_size_t, c_size_t),
            'body_node_number': get_func(dll, c_size_t, 'mesh3_get_body_node_number', c_void_p, c_size_t),
            'body_node_id': get_func(dll, c_size_t, 'mesh3_get_body_node_id', c_void_p, c_size_t, c_size_t),
        }
    return _RAW_MESH3
