"""坐标系统工具（Coord2/Coord3）.

本模块是内核坐标系类的 ctypes 绑定：``Coord2`` ↔ ``zml::coord2_ty``
（``zml/coord.h:51``），``Coord3`` ↔ ``zml::coord3_ty``（``zml/coord.h:229``）；
DLL 导出在 ``zml/dll/exports/coord2.h`` / ``coord3.h``。变换矩阵、点积、外积全部由
内核计算，Python 侧只做参数整理。

内部结构（两种坐标系的自由度不同）
----------------------------------
* ``Coord2``：只存 **原点 + 一个角度**（``_Myorigin`` 与 ``_MyxAngle``，
  ``zml/coord.h:55``）。构造时 ``xdir`` 只用它的**方向**（``get_angle``），长度被丢弃；
  ``xdir() = (cosθ, sinθ)``，``ydir() = (cos(θ+π/2), sin(θ+π/2))`` —— ydir 是 xdir
  逆时针转 90°，二维恒为右手系。
* ``Coord3``：存 **原点 + 正交单位化的 xdir / ydir**（``zml/coord.h:234``）。构造时做
  Gram–Schmidt：``z = x × y``、``y ← z × x``，再各自单位化，所以传入的长度被丢弃、
  ydir 只保留**垂直于 xdir 的分量**；``zdir() = xdir × ydir``（``zml/coord.h:277``）
  —— 三维恒为右手系。默认构造 = 全局坐标系（原点 0、xdir=(1,0,0)、ydir=(0,1,0)）。

坐标变换的方向（最容易搞反）
----------------------------
``a.view(b, p)`` 的语义是：**``p`` 是在 b 系中表示的量，返回它在 a 系中的表示** ——
即"源系 b → 目标系 a"，而目标系是**方法所属的对象 self**（不是参数）。内核实现
（``zml/coord.h`` 的 ``view``）是::

    m1(i, j) = e_i(self) · e_j(c2)          # 即 R_self^T · R_c2
    m2(i, j) = e_i(self) · e_j(global)      # 即 R_self^T（self 相对全局系）
    view(c2, p) = m1 · p - m2 · (o_self - o_c2)

等价于 ``R_self^T · (R_c2 · p + o_c2 - o_self)`` —— 先用列向量把 p 变成全局坐标，
再用 ``R_self^T`` 投影到 self 的坐标轴上。即**列向量左乘**约定
（``p_self = R_self^T (p_global - o_self)``），不是行向量右乘。二阶张量按
``t = M^T · T · M``（``zml/coord.h:126`` 与 ``:312``），与向量变换自洽。
反过来（self 系 → b 系）要写 ``b.view(self, x)``。

``view`` 同时支持向量和张量：``Coord2.view`` 接受 ``Array2`` 或 ``Tensor2``，
``Coord3.view`` 接受 ``Array3`` 或 ``Tensor3``；传其他类型返回 ``None``（不抛异常）。
C++ 的 ``coord_ty`` 还有一个 ``view(coord)`` 重载（返回**新坐标系**），本绑定未暴露。

本绑定**没有** ``local2global`` / ``global2local`` 这样的方法名，用 ``view`` 表达就行：

* 局部 → 全局：``global_coord.view(local_coord, p)``（p 在局部系，返回全局系）；
* 全局 → 局部：``local_coord.view(global_coord, p)``。
内核里另有一个缓存了转移矩阵的 ``coord_converter_ty``（``to_view_1`` / ``to_view_2``，
``zml/coord.h``），但它**没有 DLL 导出**，所以这里也没有对应类。

单位与内存
----------
* 坐标系本身**不带单位**：原点和方向都是纯数值，长度单位由使用者约定（本仓库的网格/
  几何一律用 m），角度一律用**弧度**；
* 各类都是 ``HasHandle``：``new_coord2/3`` 分配、``__del__`` 时 ``del_coord2/3`` 释放；
  ``handle=`` 只包装已有指针、不接管所有权；
* ⚠️ ``origin`` 属性是内核对象的**内部成员引用**（``coord2_get_origin`` /
  ``coord3_get_origin`` 直接返回成员地址，``zml/dll/exports/coord2.h:72``、
  ``coord3.h:71``）：写它会**就地改写**该坐标系，且它的生命周期不能超过所属
  ``Coord2/Coord3``，否则是悬垂指针。``xdir`` / ``ydir`` 则是**拷贝**，改它们不影响
  坐标系（要改请走 ``set(...)``）。
* 序列化：``save`` / ``load`` 按扩展名选格式，``to_fmap`` / ``from_fmap`` 的 ``fmt``
  必须是 ``text`` / ``txt`` / ``xml`` / ``binary``（规则同 ``zmlx/exts/_interp.py``）；
  内核 ``ZML_VERIFY`` 失败 → ``RuntimeError``。``zml/coord.h`` 的 ``serialize`` 只写
  ``origin`` 加（2D：``xAngle``；3D：``xdir`` + ``ydir``）。

示例::

    from zmlx.exts import Coord2, Array2

    a = Coord2(origin=[0.0, 0.0], xdir=[1.0, 0.0])   # 全局系
    b = Coord2(origin=[1.0, 0.0], xdir=[0.0, 1.0])   # 原点在 (1,0), x 轴指向 +y
    p = Array2(x=1.0, y=1.0)                          # 同一个点, 下面两种写法含义不同
    a.view(b, p)        # p 在 b 系中 -> a 系: 约为 (0, 1)
    b.view(a, p)        # p 在 a 系中 -> b 系: 约为 (1, 0)
    b.ydir.to_list()    # [-1.0, 0.0] —— xdir 逆时针转 90°

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 模块文档补 C++ 出处、2D/3D 的内部自由度差异（角度 vs
    正交基）、view 的方向语义与列向量约定、origin 是引用、单位与序列化规则、示例。
"""

from ctypes import c_char_p, c_size_t, c_void_p
from typing import Optional, Union

from zmlx.exts._ary import Array2, Array3
from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._tensor import Tensor2, Tensor3
from zmlx.exts._utils import HasHandle, check_ipath, make_parent


class Coord2(HasHandle):
    """映射 C++ 类：``zml::coord2_ty``（``zml/coord.h:51``）。

    二维坐标系 = **原点 + 一个角度**（只存 ``_Myorigin`` 与 ``_MyxAngle``）：方向信息
    只有 x 轴的角度，长度信息被丢弃，y 轴由 x 轴逆时针转 90° 得到（恒为右手系）。
    默认构造 = 原点 (0,0)、角度 0，即全局坐标系。

    * ``view(coord, o)``：把 ``o``（在 ``coord`` 系中表示）转到 **self** 系，支持
      ``Array2`` 与 ``Tensor2``，其他类型返回 ``None``（方向语义见模块文档）；
    * ``origin`` 是内部成员的**引用**（写穿透）；``xdir`` / ``ydir`` 是单位向量**拷贝**；
    * 单位：无（原点随使用者，长度单位通常为 m；角度为弧度）；
    * 所有权/异常同其他 ``HasHandle`` 子类：``new_coord2`` / ``del_coord2``，
      内核断言失败 → ``RuntimeError``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/行号、内部只存角度、view 的方向、
        origin 引用与单位（原为一句泛述）。
    """

    core.use(c_void_p, "new_coord2")
    core.use(None, "del_coord2", c_void_p)

    def __init__(self, origin=None, xdir=None, path=None, handle=None):
        """初始化二维坐标系。

        Args:
            origin (Array2|list|tuple, optional): 坐标系原点坐标
            xdir (Array2|list|tuple, optional): X轴方向向量
            path (str, optional): 序列化文件加载路径
            handle: 现有底层对象句柄

        Note:
            执行顺序：``handle`` 建/包装句柄 → （给了 ``path``）``load`` → （``origin``
            或 ``xdir`` 任一非 None）``set`` —— 所以 ``set`` 会覆盖 ``load`` 进来的
            原点/角度。``xdir`` 只提供**方向**，长度被丢弃（内部只存角度，见
            ``zml/coord.h:55``）。``handle`` 非 None 时不接管所有权。

        Modified by DeepSeek, 2026-11-20: 补执行顺序、xdir 只取角度、handle 所有权。
        """
        super().__init__(handle, core.new_coord2, core.del_coord2)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if origin is not None or xdir is not None:  # 有一个非None即可设置
                self.set(origin, xdir)

    core.use(None, "coord2_save", c_void_p, c_char_p)

    def save(self, path):
        """保存坐标系数据到文件。

        Args:
            path (str): 文件路径，扩展名决定格式(.txt/.xml/其他=二进制)
        """
        if isinstance(path, str):
            make_parent(path)
            core.coord2_save(self.handle, make_c_char_p(path))

    core.use(None, "coord2_load", c_void_p, c_char_p)

    def load(self, path):
        """从文件加载坐标系数据。

        Args:
            path (str): 文件路径，自动识别序列化格式
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.coord2_load(self.handle, make_c_char_p(path))

    core.use(None, "coord2_write_fmap", c_void_p, c_void_p, c_char_p)
    core.use(None, "coord2_read_fmap", c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt="binary"):
        """序列化到文件映射对象。

        Args:
            fmt (str): 序列化格式，可选text/xml/binary

        Returns:
            FileMap: 包含序列化数据的文件映射
        """
        fmap = FileMap()
        core.coord2_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt="binary"):
        """从文件映射加载数据。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射
            fmt (str): 必须与写入时的序列化格式一致
        """
        assert isinstance(fmap, FileMap)
        core.coord2_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """二进制序列化访问接口(property形式)。"""
        return self.to_fmap(fmt="binary")

    @fmap.setter
    def fmap(self, value):
        """从**二进制**格式的 FileMap 加载（``from_fmap(value, fmt="binary")`` 的简写）。

        Args:
            value (FileMap): 内容必须是 ``to_fmap("binary")`` / ``fmap`` 写出的格式；
                换成 text/xml 的内容会让 boost 反序列化失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 新增本 setter 的 docstring（此前只有 getter 有）。
        """
        self.from_fmap(value, fmt="binary")

    def __repr__(self):
        return (
            f"{type(self).__name__}(handle={int(self.handle)}, "
            f"origin={self.origin}, xdir={self.xdir})"
        )

    def __str__(self):
        """返回坐标系的字符串表示。

        Returns:
            str: 格式为 zml.Coord2(origin=..., xdir=...)
        """
        return f"{type(self).__name__}(origin = {self.origin}, xdir = {self.xdir})"

    core.use(None, "coord2_set", c_void_p, c_size_t, c_size_t)

    def set(
        self,
        origin: Optional[Union[Array2, list, tuple]] = None,
        xdir: Optional[Union[Array2, list, tuple]] = None,
    ):
        """设置坐标系参数。

        Args:
            origin (Array2|list|tuple|None): 原点坐标，自动转换为Array2类型
            xdir (Array2|list|tuple|None): X轴方向向量，自动转换为Array2类型

        Note:
            内核 ``coord2_set`` 是**整体替换**：``*p_self = coord2_ty(origin, xdir)``
            （``zml/dll/exports/coord2.h:61``），且只保留 ``xdir`` 的**角度** ——
            所以 ``set(origin=...)`` 保留当前角度、``set(xdir=...)`` 保留当前原点
            （缺省项由 Python 侧取 ``self.origin.get_copy()`` / ``self.xdir.get_copy()``
            补齐）；两个都是 None 时直接 return（不改动）。
            list/tuple 会经 ``Array2.from_list`` 转换，**长度必须为 2**（否则
            ``AssertionError``）。``xdir`` 的长度被忽略（只取方向）。

        Modified by DeepSeek, 2026-11-20: 补整体替换语义、缺省项补齐、no-op 条件、
            长度必须为 2 以及「只取方向」。
        """
        if origin is None and xdir is None:
            return

        if origin is None:
            origin = self.origin.get_copy()
        else:
            if not isinstance(origin, Array2):
                origin = Array2.from_list(origin)

        if xdir is None:
            xdir = self.xdir.get_copy()
        else:
            if not isinstance(xdir, Array2):
                xdir = Array2.from_list(xdir)

        assert isinstance(origin, Array2)
        assert isinstance(xdir, Array2)
        core.coord2_set(self.handle, origin.handle, xdir.handle)

    core.use(c_void_p, "coord2_get_origin", c_void_p)

    @property
    def origin(self) -> Array2:
        """获取坐标系原点。

        Returns:
            Array2: 原点坐标向量

        Note:
            ⚠️ 这不是拷贝，而是内核 ``coord2_ty::_Myorigin`` 的**引用**
            （``coord2_get_origin`` 返回成员地址，``zml/dll/exports/coord2.h:72``）：
            ``c.origin[0] = 5.0`` 会**直接改写**该坐标系，等价于 ``set(origin=...)`` 的
            一部分。返回值只在 ``c`` 存活期间有效（之后是悬垂指针），也不要跨线程长期
            持有。只读场景请用 ``c.origin.get_copy()`` / ``to_list()``。

        Modified by DeepSeek, 2026-11-20: 补「引用而非拷贝」、写入穿透与生命周期限制。
        """
        return Array2(handle=core.coord2_get_origin(self.handle))

    core.use(None, "coord2_get_xdir", c_void_p, c_size_t)

    @property
    def xdir(self) -> Array2:
        """获取X轴单位方向向量。

        Returns:
            Array2: 归一化后的方向向量

        Note:
            由内部存的角度直接算 ``(cosθ, sinθ)``（``zml/coord.h`` 的 ``xdir()``），
            所以**恒为单位向量**、与构造时传入的 ``xdir`` 同向。这是**拷贝**，
            改它不会影响坐标系。

        Modified by DeepSeek, 2026-11-20: 补「由角度直接算、恒为单位向量、是拷贝」。
        """
        temp = Array2()
        core.coord2_get_xdir(self.handle, temp.handle)
        return temp

    core.use(None, "coord2_get_ydir", c_void_p, c_size_t)

    @property
    def ydir(self) -> Array2:
        """获取Y轴单位方向向量（自动正交化）。

        Returns:
            Array2: 垂直于X轴的归一化向量

        Note:
            二维里 ydir 就是 ``xdir`` **逆时针转 90°**（角度 ``θ + π/2``，
            ``zml/coord.h:83``），恒与 xdir 正交、恒为右手系；它**不是**对传入向量做
            Gram–Schmidt（三维才那样做，见 ``Coord3.set``）。返回值是拷贝。

        Modified by DeepSeek, 2026-11-20: 纠正「自动正交化」的说法（二维是角度 +90°），
            补右手系与拷贝语义。
        """
        temp = Array2()
        core.coord2_get_ydir(self.handle, temp.handle)
        return temp

    core.use(None, "coord2_view_array2", c_void_p, c_size_t, c_size_t, c_size_t)
    core.use(None, "coord2_view_tensor2", c_void_p, c_size_t, c_size_t, c_size_t)

    def view(self, coord, o, buffer=None):
        """执行坐标系转换。

        Args:
            coord (Coord2): **源**坐标系 —— ``o`` 是在它里面表示的
            o (Array2|Tensor2): 需要转换的向量或二阶张量
            buffer (Array2|Tensor2, optional): 存储结果的缓冲区（不传则新建）

        Returns:
            Array2|Tensor2: ``o`` 在 **self** 系中的表示（**不是**在 ``coord`` 系中）；
                传入类型既不是 Array2 也不是 Tensor2 时返回 ``None``

        Note:
            目标系是 ``self``、源系是参数 ``coord``（``zml/coord.h`` 的
            ``view(c2, p)``）：向量按列向量左乘 ``M = R_self^T·R_coord`` 并减掉原点差，
            张量按 ``M^T·T·M``（``zml/coord.h:126``）；内核导出是
            ``coord2_view_array2`` / ``coord2_view_tensor2``
            （``zml/dll/exports/coord2.h:102/113``）。反向转换请写
            ``coord.view(self, x)``。结果是**写进 buffer 并返回同一个对象**，
            不修改 ``o``。
            单位：纯粹是几何变换，输出与输入同单位（通常 m）。

        Modified by DeepSeek, 2026-11-20: 纠正 coord 是「源系」而不是「目标系」，
            补列向量左乘/张量公式、buffer 语义、返回 None 的分支与内核导出出处
            （原写 "Raises: TypeError"，实际不会抛）。
        """
        assert isinstance(coord, Coord2)
        if isinstance(o, Array2):
            if not isinstance(buffer, Array2):
                buffer = Array2()
            core.coord2_view_array2(self.handle, buffer.handle, coord.handle, o.handle)
            return buffer
        elif isinstance(o, Tensor2):
            if not isinstance(buffer, Tensor2):
                buffer = Tensor2()
            core.coord2_view_tensor2(self.handle, buffer.handle, coord.handle, o.handle)
            return buffer
        else:
            return None

    core.use(None, "coord2_clone", c_void_p, c_void_p)

    def clone(self, other):
        """
        把 ``other`` 的数据拷贝到自身（深拷贝）。

        Args:
            other: 同类型的坐标系对象；None 时什么也不做。

        Returns:
            self（便于链式调用）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 8 字）。
        """
        if other is not None:
            assert isinstance(other, Coord2)
            core.coord2_clone(self.handle, other.handle)
        return self

    def get_copy(self):
        """
        返回当前对象的独立拷贝（新对象，改它不影响原对象）。

        Returns:
            同类型的新对象

        Modified by DeepSeek, 2026-11-20: 补 Returns（原为 10 字）。
        """
        result = Coord2()
        result.clone(self)
        return result


class Coord3(HasHandle):
    """映射 C++ 类：``zml::coord3_ty``（``zml/coord.h:229``）。

    三维坐标系 = **原点 + 正交单位化的 xdir / ydir**，zdir 由 ``xdir × ydir`` 导出
    （``zml/coord.h:277``，右手系）。构造时做 Gram–Schmidt，所以传入的两个方向只提供
    "朝向"：长度被丢弃、ydir 只保留垂直于 xdir 的分量。默认构造 = 全局坐标系。

    * ``view(coord, o)``：把 ``o``（在 ``coord`` 系中）转到 **self** 系，支持 ``Array3``
      与 ``Tensor3``，其他类型返回 ``None``；
    * ``set(...)`` 要求 xdir、ydir 都非零且**不平行**（内核断言 → ``RuntimeError``）；
    * ``origin`` 是内部成员的**引用**（写穿透），``xdir`` / ``ydir`` 是拷贝；
    * ``zdir``（= xdir × ydir）C++ 有导出（``coord3_get_zdir``，``coord3.h:95``），
      **本绑定未暴露** —— 需要时用 ``xdir`` / ``ydir`` 自己在 Python 侧算叉积；
    * 单位：无（原点通常 m，角度弧度）；所有权/异常同其他 ``HasHandle`` 子类。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/行号、正交归一与右手系、断言条件、
        origin 引用、未绑定的 zdir 与单位（原为一句泛述）。
    """

    core.use(c_void_p, "new_coord3")
    core.use(None, "del_coord3", c_void_p)

    def __init__(self, origin=None, xdir=None, ydir=None, path=None, handle=None):
        """初始化三维坐标系。

        Args:
            origin (Array3|list|tuple, optional): 坐标系原点坐标
            xdir (Array3|list|tuple, optional): X轴方向向量
            ydir (Array3|list|tuple, optional): Y轴方向向量
            path (str, optional): 序列化文件加载路径
            handle: 现有底层对象句柄（存在时忽略其他参数）

        Note:
            执行顺序：``handle`` 建/包装句柄 → （给了 ``path``）``load`` → （``origin`` /
            ``xdir`` / ``ydir`` 任一非 None）``set``，所以 ``set`` 会覆盖 ``load`` 的结果。
            ``xdir`` / ``ydir`` 只提供方向：内核会正交归一（长度丢弃，见 ``set``），
            两个方向**不能平行**，否则 ``RuntimeError``。
            ``handle`` 非 None 时断言其余参数全为 None（``assert``）且不接管所有权。

        Modified by DeepSeek, 2026-11-20: 补执行顺序、方向只取朝向（正交归一）、
            平行向量的报错与 handle 所有权。
        """
        super().__init__(handle, core.new_coord3, core.del_coord3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if origin is not None or xdir is not None or ydir is not None:
                self.set(origin, xdir, ydir)
        else:
            assert origin is None and xdir is None and ydir is None

    core.use(None, "coord3_save", c_void_p, c_char_p)

    def save(self, path):
        """保存坐标系数据到文件。

        Args:
            path (str): 文件路径，扩展名决定格式(.txt/.xml/其他=二进制)
        """
        if isinstance(path, str):
            make_parent(path)
            core.coord3_save(self.handle, make_c_char_p(path))

    core.use(None, "coord3_load", c_void_p, c_char_p)

    def load(self, path):
        """从文件加载坐标系数据。

        Args:
            path (str): 文件路径，自动识别序列化格式
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.coord3_load(self.handle, make_c_char_p(path))

    core.use(None, "coord3_write_fmap", c_void_p, c_void_p, c_char_p)
    core.use(None, "coord3_read_fmap", c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt="binary"):
        """序列化到文件映射对象。

        Args:
            fmt (str): 序列化格式，可选text/xml/binary

        Returns:
            FileMap: 包含序列化数据的文件映射
        """
        fmap = FileMap()
        core.coord3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt="binary"):
        """从文件映射加载数据。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射
            fmt (str): 必须与写入时的序列化格式一致
        """
        assert isinstance(fmap, FileMap)
        core.coord3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """二进制序列化访问接口(property形式)。"""
        return self.to_fmap(fmt="binary")

    @fmap.setter
    def fmap(self, value):
        """从**二进制**格式的 FileMap 加载（``from_fmap(value, fmt="binary")`` 的简写）。

        Args:
            value (FileMap): 内容必须是 ``to_fmap("binary")`` / ``fmap`` 写出的格式；
                换成 text/xml 的内容会让 boost 反序列化失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 新增本 setter 的 docstring（此前只有 getter 有）。
        """
        self.from_fmap(value, fmt="binary")

    def __repr__(self):
        return (
            f"{type(self).__name__}(handle={int(self.handle)}, "
            f"origin={self.origin}, xdir={self.xdir}, ydir={self.ydir})"
        )

    def __str__(self):
        """获取坐标系的字符串表示。

        Returns:
            str: 格式为 zml.Coord3(origin=..., xdir=..., ydir=...)
        """
        return (
            f"{type(self).__name__}(origin = {self.origin}, "
            f"xdir = {self.xdir}, ydir = {self.ydir})"
        )

    core.use(None, "coord3_set", c_void_p, c_void_p, c_void_p, c_void_p)

    def set(self, origin=None, xdir=None, ydir=None):
        """设置坐标系参数。

        Args:
            origin (Array3|list|tuple, optional): 原点坐标，自动转换为Array3类型
            xdir (Array3|list|tuple, optional): X轴方向向量，自动转换为Array3类型
            ydir (Array3|list|tuple, optional): Y轴方向向量，自动转换为Array3类型

        Note:
            内核 ``coord3_set`` 是**整体替换**：``*p_self = coord3_ty(origin, xdir, ydir)``
            （``zml/dll/exports/coord3.h:63``），构造函数会做**正交归一**
            （``zml/coord.h:234``）：``z = x × y``、``y ← z × x``，再各自单位化 ——
            所以传入的长度被丢弃、``ydir`` 只保留垂直于 ``xdir`` 的分量，得到的恒是
            **右手系**（``zdir = xdir × ydir``）。缺省项由 Python 侧取当前值补齐
            （``self.origin/xdir/ydir.get_copy()``），三个都是 None 时 no-op。
            内核断言：``|xdir| > 1e-100``、``|ydir| > 1e-100``、``|x × y| > 1e-100``，
            所以**零向量或两向量平行**都会 → ``RuntimeError``。
            list/tuple 经 ``Array3.from_list`` 转换，**长度必须为 3**（否则
            ``AssertionError``）。

        Modified by DeepSeek, 2026-11-20: 补整体替换、Gram–Schmidt 正交归一与右手系、
            缺省项补齐、no-op 条件、三条内核断言与长度必须为 3。
        """
        if origin is None and xdir is None and ydir is None:
            return

        if origin is None:
            origin = self.origin.get_copy()
        else:
            if not isinstance(origin, Array3):
                origin = Array3.from_list(origin)

        if xdir is None:
            xdir = self.xdir.get_copy()
        else:
            if not isinstance(xdir, Array3):
                xdir = Array3.from_list(xdir)

        if ydir is None:
            ydir = self.ydir.get_copy()
        else:
            if not isinstance(ydir, Array3):
                ydir = Array3.from_list(ydir)

        core.coord3_set(self.handle, origin.handle, xdir.handle, ydir.handle)

    core.use(c_void_p, "coord3_get_origin", c_void_p)

    @property
    def origin(self):
        """获取坐标系原点（可修改的引用）。

        Returns:
            Array3: 原点坐标的引用

        Note:
            ⚠️ 这是内核 ``coord3_ty::_Myorigin`` 的**引用**（``coord3_get_origin`` 返回
            成员地址，``zml/dll/exports/coord3.h:71``）：``c.origin[0] = 5.0`` 会直接改写
            该坐标系；返回值只在 ``c`` 存活期间有效（之后悬垂），不要长期持有。
            只读场景请用 ``c.origin.get_copy()`` / ``to_list()``。

        Modified by DeepSeek, 2026-11-20: 补「引用而非拷贝」、写入穿透与生命周期限制。
        """
        return Array3(handle=core.coord3_get_origin(self.handle))

    core.use(None, "coord3_get_xdir", c_void_p, c_size_t)

    @property
    def xdir(self):
        """获取X轴单位方向向量（自动正交化）。

        Returns:
            Array3: 归一化后的X方向向量

        Note:
            "正交化"发生在 ``set`` / 构造阶段（Gram–Schmidt），取用时只是**拷贝**
            存储好的单位向量（``coord3_get_xdir`` 把成员赋值给临时 Array3，
            ``zml/dll/exports/coord3.h:79``）。改返回值不影响坐标系。

        Modified by DeepSeek, 2026-11-20: 补「正交化在 set 阶段」与返回值是拷贝。
        """
        temp = Array3()
        core.coord3_get_xdir(self.handle, temp.handle)
        return temp

    core.use(None, "coord3_get_ydir", c_void_p, c_size_t)

    @property
    def ydir(self):
        """获取Y轴单位方向向量（自动正交化）。

        Returns:
            Array3: 与X轴垂直的归一化向量

        Note:
            ydir 在 ``set`` / 构造阶段由 Gram–Schmidt 得到（``y ← (x × y) × x`` 再单位化，
            ``zml/coord.h:234``），恒与 xdir 正交；取用时是**拷贝**，改它不影响坐标系。
            ``zdir``（= xdir × ydir）在 C++ 侧有导出但**本绑定未暴露**。

        Modified by DeepSeek, 2026-11-20: 补 Gram–Schmidt 细节、拷贝语义与未绑定的 zdir。
        """
        temp = Array3()
        core.coord3_get_ydir(self.handle, temp.handle)
        return temp

    core.use(None, "coord3_view_array3", c_void_p, c_size_t, c_size_t, c_size_t)
    core.use(None, "coord3_view_tensor3", c_void_p, c_size_t, c_size_t, c_size_t)

    def view(self, coord, o, buffer=None):
        """执行坐标系间对象转换。

        Args:
            coord (Coord3): **源**坐标系 —— ``o`` 是在它里面表示的
            o (Array3|Tensor3): 需要转换的向量或二阶张量
            buffer (Array3|Tensor3, optional): 存储结果的缓冲区（不传则新建）

        Returns:
            Array3|Tensor3: ``o`` 在 **self** 系中的表示（**不是**在 ``coord`` 系中）；
                传入类型既不是 Array3 也不是 Tensor3 时返回 ``None``

        Note:
            目标系是 ``self``、源系是参数 ``coord``（``zml/coord.h`` 的
            ``view(c2, p)``）：向量按列向量左乘 ``M = R_self^T·R_coord`` 再减原点差，
            张量按 ``M^T·T·M``（``zml/coord.h:312``）；内核导出是
            ``coord3_view_array3`` / ``coord3_view_tensor3``
            （``zml/dll/exports/coord3.h:103/111``）。反向转换请写
            ``coord.view(self, x)``。结果是**写进 buffer 并返回同一个对象**，
            不修改 ``o``；单位与输入一致（通常 m）。

        Modified by DeepSeek, 2026-11-20: 明确目标系是 self、源系是参数 coord，补公式、
            buffer 语义、返回 None 的分支与内核导出出处（原写 "Raises: TypeError"，
            实际不会抛）。
        """
        assert isinstance(coord, Coord3)
        if isinstance(o, Array3):
            if not isinstance(buffer, Array3):
                buffer = Array3()
            core.coord3_view_array3(self.handle, buffer.handle, coord.handle, o.handle)
            return buffer
        elif isinstance(o, Tensor3):
            if not isinstance(buffer, Tensor3):
                buffer = Tensor3()
            core.coord3_view_tensor3(self.handle, buffer.handle, coord.handle, o.handle)
            return buffer
        else:
            return None

    core.use(None, "coord3_clone", c_void_p, c_void_p)

    def clone(self, other):
        """
        把 ``other`` 的数据拷贝到自身（深拷贝）。

        Args:
            other: 同类型的坐标系对象；None 时什么也不做。

        Returns:
            self（便于链式调用）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 8 字）。
        """
        if other is not None:
            assert isinstance(other, Coord3)
            core.coord3_clone(self.handle, other.handle)
        return self

    def get_copy(self):
        """
        返回当前对象的独立拷贝（新对象，改它不影响原对象）。

        Returns:
            同类型的新对象

        Modified by DeepSeek, 2026-11-20: 补 Returns（原为 10 字）。
        """
        result = Coord3()
        result.clone(self)
        return result
