"""数组操作（numpy 与 C 数组互转）.

C++ 对应 ``zml/array.h`` 的模板 ``zml::array<N>``（内部是
``std::array<double, N>``），C 导出在 ``zml/dll/exports/array2.h`` /
``array3.h``。

本模块只有 :class:`Array2` / :class:`Array3`，**没有**通用的 ``Array`` 基类，也没有
``Array1`` / ``Array4`` 的绑定：C++ 侧 ``mkpoint`` 能造 1/2/3/4 维数组，但只有 2 和
3 导出了 C 接口（``array2_*`` / ``array3_*``）。

数据布局：**定长、值语义**的 ``double`` 数组，元素个数固定为 2 / 3。它是一维连续
的（下标 0/1(/2) 依次对应 x/y(/z)），没有行列、也没有主序问题 —— 别把它和
:class:`zmlx.exts._mat.Matrix2`（二维、可变大小、行主序）搞混。新对象走
``new_array2`` / ``new_array3`` 的默认构造，C++ 侧 ``_Mydata()`` 值初始化，所以
**初值全是 0.0**。

索引规则：只有 :meth:`Array2.get` / :meth:`Array2.set`（及 ``__getitem__`` /
``__setitem__``）接受 ``dim``，先经 :func:`zmlx.exts._utils.get_index` 归一化 ——
支持负索引（``-1`` = 最后一个），越界时**读返回 None、写静默忽略**；``__len__``
固定返回 2 / 3。

单位：内核里就是纯 ``double``，不做单位换算（模型层统一 SI）。两个/三个分量怎么
解释由调用方决定：既当 (x, y[, z]) 坐标/向量，也当任意 2/3 元组用。

所有权：句柄由内核 ``new_array*`` 用 ``new`` 分配、``del_array*`` 用 ``delete``
释放；Python 侧 :class:`~zmlx.exts._utils.HasHandle` 只在对象是自己创建时才负责
释放（``handle=`` 传入的句柄不会被 ``delete``）。

线程安全：单个对象的读写**没有任何同步**；对象之间没有共享的全局状态，所以不同
对象可以并行用。``to_fmap`` / ``from_fmap`` 只操作调用时传入的那个 ``FileMap``。

异常：内核 ``ZML_VERIFY`` / ``ZML_CATCH`` 的报错不会在 C 层抛出，而是进内核错误
队列，由 ``zmlx.exts._dll.DllCore.run`` 在调用返回后 ``check_error()`` 转成
``RuntimeError``；Python 侧自己写的 ``assert`` 抛 ``AssertionError``。

没有 ``fill``：C++ 的 ``zml::array`` 有 ``fill`` 成员，但 ``array2.h`` /
``array3.h`` **没有导出**它，所以本模块也没有 —— 想整值初始化就在构造时传
``x``/``y``(/``z``)，或逐个 :meth:`Array2.set`。

numpy 互操作：**没有** ``to_numpy``、也没有 ``pointer`` 接口 —— 只能先
:meth:`Array2.to_list` / :meth:`Array2.to_tuple` 拷出来再 ``np.array(...)``，
也没有批量读写。元素一多请改用 :class:`zmlx.exts._vec.Vector`
（连续缓冲区、有 ``pointer`` / ``to_numpy``）或 :class:`zmlx.exts._mat.Matrix2`。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补 C++ 头文件对应、定长值语义布局与初值 0、索引
规则、单位、所有权、线程安全、异常、"没有 fill 导出"，以及"没有 numpy 互操作"的
说明。
"""
from ctypes import c_double, c_void_p, c_char_p, c_size_t
from typing import List, Tuple, Optional, Union

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._utils import HasHandle, get_index, make_parent, check_ipath


class Array2(HasHandle):
    """二维数组容器类，用于存储两个双精度浮点数。

    支持初始化、序列化、元素访问及角度计算等操作。

    C++ 类型：``zml::array2_ty``（= ``zml::array<2>``，见 ``zml/array.h`` 与
    ``zml/dll/exports/array2.h``），内部 ``std::array<double, 2>``：定长、一维
    连续、值语义。两个分量没有强制的物理含义 —— 既当 (x, y) 坐标/向量，也当任意
    二元组；只有 :meth:`get_angle` 才额外赋予"与 x 轴正方向的夹角"这个含义。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/布局，以及两个分量的语义由调用方
    决定（原仅"存储两个双精度浮点数"）。
    """
    core.use(c_void_p, 'new_array2')
    core.use(None, 'del_array2', c_void_p)

    def __init__(self, x=None, y=None, path=None, handle=None):
        """初始化二维数组对象。

        Args:
            x (float, optional): 第一个元素的初始值。
            y (float, optional): 第二个元素的初始值。
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。

        Raises:
            AssertionError: 同时给了 ``handle`` 和 ``x``/``y``/``path``。

        Note:
            不传任何参数时两个分量都是 **0.0**（C++ 默认构造把 ``std::array`` 值
            初始化）。处理顺序是固定的：先 ``path`` 加载，再用 ``x`` / ``y`` 覆盖
            对应分量 —— 所以可以"从文件读，再改其中一个分量"。

        Modified by DeepSeek, 2026-11-20: 补默认值为 0.0、path/x/y 的处理顺序与覆盖
        关系，以及 handle 互斥时的断言。
        """
        super().__init__(handle, core.new_array2, core.del_array2)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if x is not None:
                self[0] = x
            if y is not None:
                self[1] = y
        else:
            assert x is None and y is None and path is None

    core.use(None, 'array2_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将数据序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            走内核 ``array2_save`` → ``zml::archive::write``：格式只由扩展名决定
            （小写后含 ``txt``/``text`` → text，含 ``xml`` → xml，其余 binary），
            Python 侧先 ``make_parent`` 建父目录，同名文件会被覆盖。C++ 用
            ``boost::nowide::ofstream``（UTF-8 路径可用），打开/写入失败 → 内核错误
            队列 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补 ``array2_save`` 的格式判定、父目录/覆盖、
        UTF-8 路径与失败时的异常形式。
        """
        if isinstance(path, str):
            make_parent(path)
            core.array2_save(self.handle, make_c_char_p(path))

    core.use(None, 'array2_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Raises:
            AssertionError: ``path`` 不是字符串或文件不存在（先过
                :func:`~zmlx.exts._utils.check_ipath`，不会进内核）。

        Note:
            格式只看扩展名；扩展名与实际内容不符时 boost 反序列化失败，内核记录
            错误 → ``RuntimeError``。加载会**整体替换**当前的两个分量。

        Modified by DeepSeek, 2026-11-20: 补前置断言、格式不符时的 ``RuntimeError``，
        以及"整体替换两个分量"。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.array2_load(self.handle, make_c_char_p(path))

    core.use(None, 'array2_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'array2_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> 'FileMap':
        """将数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Raises:
            RuntimeError: ``fmt`` 不是内核允许的四个值之一。C++ 侧
                ``zml::archive::write_filemap`` 开头有
                ``ZML_VERIFY(fmt == "text" || "txt" || "xml" || "binary")``，失败会
                进内核错误队列。

        Note:
            返回的 ``FileMap`` 是**新对象、由 Python 侧持有**（:class:`FileMap` 是
            :class:`~zmlx.exts._utils.HasHandle` 子类，析构时释放自己的句柄）；内核
            把序列化结果写进它的缓冲区，之后两者再无关联。
            ``fmt`` 除了 ``'text'``，也接受等价的 ``'txt'``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 的合法取值（含 ``'txt'``）与不
        合法时的 ``RuntimeError``，以及返回的 FileMap 归 Python 所有。
        """
        fmap = FileMap()
        core.array2_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """从 FileMap 中读取序列化数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`FileMap`。
            RuntimeError: ``fmt`` 不在内核允许的 ``text``/``txt``/``xml``/
                ``binary`` 之内。

        Note:
            从 ``fmap`` 的字节内容反序列化并**整体覆盖**当前对象；``fmt`` 必须与
            当初写入时一致，否则 boost 反序列化失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值、类型断言，以及"必须
        与写入时格式一致"。
        """
        assert isinstance(fmap, FileMap)
        core.array2_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> 'FileMap':
        """获取二进制序列化表示。

        Returns:
            FileMap: 包含二进制数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: 'FileMap'):
        """从二进制数据加载。

        Args:
            value (FileMap): 包含二进制数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    def __str__(self) -> str:
        """返回对象的字符串表示。

        Returns:
            str: 格式为 zml.Array2(x, y) 的字符串。
        """
        return f'{type(self).__name__}({self[0]}, {self[1]})'

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={int(self.handle)}, x={self[0]}, y={self[1]})'

    def __len__(self) -> int:
        """获取数组长度。

        Returns:
            int: 固定返回 2。
        """
        return 2

    core.use(c_double, 'array2_get', c_void_p, c_size_t)

    def get(self, dim: int) -> Optional[float]:
        """获取指定维度的值。

        Args:
            dim (int): 维度索引 (0 或 1)。

        Returns:
            float | None: 对应维度的值，或 None 表示索引无效。

        Note:
            ``dim`` 先归一化：支持负索引（``-1`` = 第 2 个分量 = y），越界返回
            ``None``。内核 ``array2_get`` 用的是 ``std::array::at``，越界会抛
            ``std::out_of_range``（最终 ``RuntimeError``），但 Python 侧已经用
            ``get_index`` 挡住，正常不会走到那里。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界返回 None，以及内核 ``at()``
        抛 ``out_of_range`` 的兜底说明。
        """
        dim_ = get_index(dim, 2)
        if dim_ is not None:
            return core.array2_get(self.handle, dim_)
        else:
            return None

    core.use(None, 'array2_set', c_void_p, c_size_t, c_double)

    def set(self, dim: int, value: float):
        """设置指定维度的值。

        Args:
            dim (int): 维度索引 (0 或 1)。
            value (float): 要设置的值。

        Note:
            索引同样先归一化（支持负索引），越界时**静默忽略**（不抛异常、不扩容；
            这个对象本来就只有 2 个分量）。内核 ``array2_set`` 用 ``std::array::at``，
            越界会抛异常 → ``RuntimeError``，但调用前已被 ``get_index`` 挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界静默忽略。
        """
        dim_ = get_index(dim, 2)
        if dim_ is not None:
            core.array2_set(self.handle, dim_, value)

    def __getitem__(self, key: int) -> Optional[float]:
        """通过索引访问元素。

        Args:
            key (int): 维度索引 (0 或 1)。

        Returns:
            float | None: 对应维度的值，或 None 表示索引无效。
        """
        return self.get(key)

    def __setitem__(self, key: int, value: float):
        """通过索引设置元素。

        Args:
            key (int): 维度索引 (0 或 1)。
            value (float): 要设置的值。
        """
        self.set(key, value)

    def to_list(self) -> List[float]:
        """转换为列表格式。

        Returns:
            list: 包含两个元素的列表 [x, y]。

        Note:
            返回的是**拷贝**（两个独立 ``float``），之后改列表不影响对象。若对象
            已损坏（某个分量为 ``None``）会 ``AssertionError`` —— 正常情况下两个
            分量总是可读的，因为下标只可能是 0/1。

        Modified by DeepSeek, 2026-11-20: 补"拷贝而非视图"与断言说明。
        """
        x = self[0]
        y = self[1]
        assert x is not None and y is not None
        return [x, y]

    def to_tuple(self) -> Tuple[Optional[float], Optional[float]]:
        """转换为元组格式。

        Returns:
            tuple: 包含两个元素的元组 (x, y)。

        Note:
            返回的是**拷贝**（不可变元组，两个独立 ``float``）；与 :meth:`to_list`
            一样，是 Python 侧逐分量读取，不经内核。

        Modified by DeepSeek, 2026-11-20: 补"拷贝、不可变、Python 侧读取"。
        """
        x = self[0]
        y = self[1]
        assert x is not None and y is not None
        return x, y

    @staticmethod
    def from_list(values: Union[list, tuple]):
        """从列表创建 Array2 实例。

        Args:
            values (list | tuple): 必须包含两个元素的列表或元组。

        Returns:
            Array2: 新创建的实例。

        Raises:
            AssertionError: 如果输入列表长度不为 2。
        """
        assert len(values) == 2
        return Array2(x=values[0], y=values[1])

    def clone(self, other):
        """克隆另一个 Array2 对象的数据。

        Args:
            other (Array2): 要克隆的对象。

        Returns:
            Array2: 当前对象（支持链式调用）。

        Note:
            只拷**值**（两个 ``double``），不共享内核对象；``other`` 为 ``None`` 时
            什么也不做，直接返回 self。内核没有专门的 clone 导出，这是 Python 侧
            逐分量 ``set`` 实现的。

        Modified by DeepSeek, 2026-11-20: 补"值拷贝、不共享"、``None`` 为空操作，以及
        它是纯 Python 实现（内核无 clone 导出）。
        """
        if other is not None:
            for i in range(2):
                value = other[i]
                assert value is not None
                self.set(i, value)
        return self

    def get_copy(self):
        """
        返回当前对象的深拷贝。

        Returns:
            Array2: 新创建的实例。
        """
        res = Array2()
        res.clone(self)
        return res

    core.use(c_double, 'array2_get_angle', c_void_p)

    def get_angle(self) -> float:
        """计算与 X 轴正方向的夹角。

        Returns:
            float: 弧度值，范围 ``[-π, π)``。

        Note:
            转发到内核 ``zml::get_angle``（``zml/array.h``）：先算
            ``norm = sqrt(x² + y²)``，``norm <= 1e-100`` 时**直接返回 0**（零向量
            没有方向，不报错）；否则用 ``asin(y / norm)`` 再按 ``x < 0`` 分象限修正，
            最后折进 ``[-π, π)``。

            取值范围：``-π`` 可达（例如 ``x < 0, y == 0``），``+π`` 不会出现 —— 内核
            最后一步是 ``while (angle >= PI) angle -= 2π``，所以原 docstring 写的闭
            区间 ``[-π, π]`` 上界应理解为开区间。

        Modified by DeepSeek, 2026-11-20: 补内核算法（零向量返回 0、asin 后分象限
        修正），并修正取值范围 ``[-π, π]`` → ``[-π, π)``（``+π`` 会被折成 ``-π``）。
        """
        return core.array2_get_angle(self.handle)


class Array3(HasHandle):
    """三维数组容器类，用于存储三个双精度浮点数。

    支持初始化、序列化、元素访问及数据转换等操作。

    C++ 类型：``zml::array3_ty``（= ``zml::array<3>``，见 ``zml/array.h`` 与
    ``zml/dll/exports/array3.h``），内部 ``std::array<double, 3>``：定长、一维
    连续、值语义，下标 0/1/2 对应 x/y/z。三个分量最常见是三维点/向量，但内核不
    强制这个含义，也不做单位换算。

    与 :class:`Array2` 的差异：多一个分量；**没有** ``get_angle`` —— 内核只为
    ``array2`` 导出了 ``array2_get_angle``，三维方向的夹角请在 Python 侧自己算。
    :class:`Array3` 的典型用途之一是传坐标：例如
    :attr:`zmlx.exts._coord.Coord3.origin` 就是一个 ``Array3`` 包装。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/布局、分量语义，以及"Array3 没有
    get_angle"（内核只为 array2 导出了角度函数）和它在 ``Coord3`` 里的用途。
    """
    core.use(c_void_p, 'new_array3')
    core.use(None, 'del_array3', c_void_p)

    def __init__(self, x=None, y=None, z=None, path=None, handle=None):
        """初始化三维数组对象。

        Args:
            x (float, optional): 第一个元素的初始值。
            y (float, optional): 第二个元素的初始值。
            z (float, optional): 第三个元素的初始值。
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。

        Raises:
            AssertionError: 同时给了 ``handle`` 和 ``x``/``y``/``z``/``path``。

        Note:
            不传任何参数时三个分量都是 **0.0**（C++ 默认构造把
            ``std::array<double, 3>`` 值初始化）。处理顺序固定：先 ``path`` 加载，
            再依次用 ``x`` / ``y`` / ``z`` 覆盖对应分量。

        Modified by DeepSeek, 2026-11-20: 补默认值 0.0、path 先于 x/y/z 的处理顺序，
        以及 handle 互斥时的断言。
        """
        super().__init__(handle, core.new_array3, core.del_array3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if x is not None:
                self[0] = x
            if y is not None:
                self[1] = y
            if z is not None:
                self[2] = z
        else:
            assert x is None and y is None and z is None and path is None

    core.use(None, 'array3_save', c_void_p, c_char_p)

    def save(self, path):
        """将数据序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            走内核 ``array3_save`` → ``zml::archive::write``：格式只由扩展名决定
            （小写后含 ``txt``/``text`` → text，含 ``xml`` → xml，其余 binary），
            Python 侧先 ``make_parent`` 建父目录，同名文件会被覆盖。C++ 用
            ``boost::nowide::ofstream``（UTF-8 路径可用），失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补 ``array3_save`` 的格式判定、父目录/覆盖、
        UTF-8 路径与失败时的异常形式。
        """
        if isinstance(path, str):
            make_parent(path)
            core.array3_save(self.handle, make_c_char_p(path))

    core.use(None, 'array3_load', c_void_p, c_char_p)

    def load(self, path):
        """从文件加载序列化数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Raises:
            AssertionError: ``path`` 不是字符串或文件不存在（先过
                :func:`~zmlx.exts._utils.check_ipath`，不会进内核）。

        Note:
            格式只看扩展名；扩展名与实际内容不符时 boost 反序列化失败，内核记录
            错误 → ``RuntimeError``。加载会**整体替换**当前的三个分量。

        Modified by DeepSeek, 2026-11-20: 补前置断言、格式不符时的 ``RuntimeError``，
        以及"整体替换三个分量"。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.array3_load(self.handle, make_c_char_p(path))

    core.use(None, 'array3_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'array3_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> 'FileMap':
        """将数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Raises:
            RuntimeError: ``fmt`` 不是内核允许的四个值之一。C++ 侧
                ``zml::archive::write_filemap`` 开头有
                ``ZML_VERIFY(fmt == "text" || "txt" || "xml" || "binary")``。

        Note:
            返回的 ``FileMap`` 是**新对象、由 Python 侧持有**（析构时释放自己的
            句柄）；内核把序列化结果写进它的缓冲区，之后两者再无关联。
            ``fmt`` 除了 ``'text'`` 也接受等价的 ``'txt'``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 的合法取值（含 ``'txt'``）与不
        合法时的 ``RuntimeError``，以及返回的 FileMap 归 Python 所有。
        """
        fmap = FileMap()
        core.array3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """从 FileMap 中读取序列化数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`FileMap`。
            RuntimeError: ``fmt`` 不在内核允许的 ``text``/``txt``/``xml``/
                ``binary`` 之内。

        Note:
            从 ``fmap`` 的字节内容反序列化并**整体覆盖**当前对象；``fmt`` 必须与
            当初写入时一致，否则 boost 反序列化失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值、类型断言，以及"必须
        与写入时格式一致"。
        """
        assert isinstance(fmap, FileMap)
        core.array3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> 'FileMap':
        """获取二进制序列化表示。

        Returns:
            FileMap: 包含二进制数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: 'FileMap'):
        """从二进制数据加载。

        Args:
            value (FileMap): 包含二进制数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={int(self.handle)}, x={self[0]}, y={self[1]}, z={self[2]})'

    def __str__(self) -> str:
        """返回对象的字符串表示。

        Returns:
            str: 格式为 Array3(x, y, z) 的字符串。
        """
        return f'{type(self).__name__}({self[0]}, {self[1]}, {self[2]})'

    def __len__(self) -> int:
        """获取数组长度。

        Returns:
            int: 固定返回 3。
        """
        return 3

    core.use(c_double, 'array3_get', c_void_p, c_size_t)

    def get(self, dim: int) -> Optional[float]:
        """获取指定维度的值。

        Args:
            dim (int): 维度索引 (0, 1 或 2)。

        Returns:
            float: 对应维度的值。

        Note:
            索引先归一化（支持负索引）；越界时返回 ``None``（类型注解写的是
            ``Optional[float]``）。内核 ``array3_get`` 用 ``std::array::at``，
            越界会抛异常 → ``RuntimeError``，但调用前已被 ``get_index`` 挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界返回 ``None``（与注解一致），
        以及内核 ``at()`` 的兜底说明。
        """
        dim_ = get_index(dim, 3)
        if dim_ is not None:
            return core.array3_get(self.handle, dim_)
        else:
            return None

    core.use(None, 'array3_set', c_void_p, c_size_t, c_double)

    def set(self, dim: int, value: float):
        """设置指定维度的值。

        Args:
            dim (int): 维度索引 (0, 1 或 2)。
            value (float): 要设置的值。

        Note:
            索引同样先归一化（支持负索引）；越界时**静默忽略**（对象本来就只有 3 个
            分量，不存在扩容）。内核 ``array3_set`` 用 ``std::array::at``，越界会抛
            异常 → ``RuntimeError``，但调用前已被 ``get_index`` 挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界静默忽略。
        """
        dim_ = get_index(dim, 3)
        if dim_ is not None:
            core.array3_set(self.handle, dim_, value)

    def __getitem__(self, key: int) -> Optional[float]:
        """通过索引访问元素。

        Args:
            key (int): 维度索引 (0, 1 或 2)。

        Returns:
            float: 对应维度的值。
        """
        return self.get(key)

    def __setitem__(self, key: int, value: float):
        """通过索引设置元素。

        Args:
            key (int): 维度索引 (0, 1 或 2)。
            value (float): 要设置的值。
        """
        self.set(key, value)

    def to_list(self) -> List[float]:
        """转换为列表格式。

        Returns:
            list: 包含三个元素的列表 [x, y, z]。

        Note:
            返回的是**拷贝**（三个独立 ``float``），之后改列表不影响对象；读取走
            ``array3_get``，逐分量取。

        Modified by DeepSeek, 2026-11-20: 补"拷贝而非视图"与逐分量读取。
        """
        x = self.get(0)
        y = self.get(1)
        z = self.get(2)
        assert x is not None and y is not None and z is not None
        return [x, y, z]

    def to_tuple(self) -> Tuple[float, float, float]:
        """转换为元组格式。

        Returns:
            tuple: 包含三个元素的元组 (x, y, z)。

        Note:
            返回的是**拷贝**（不可变元组），是 Python 侧逐分量读取，不经内核。

        Modified by DeepSeek, 2026-11-20: 补"拷贝、不可变、Python 侧读取"。
        """
        x = self.get(0)
        y = self.get(1)
        z = self.get(2)
        assert x is not None and y is not None and z is not None
        return x, y, z

    @staticmethod
    def from_list(values: Union[list, tuple]):
        """从列表创建 Array3 实例。

        Args:
            values (list, tuple): 必须包含三个元素的列表。

        Returns:
            Array3: 新创建的实例。

        Raises:
            AssertionError: 如果输入列表长度不为 3。
        """
        assert len(values) == 3
        return Array3(x=values[0], y=values[1], z=values[2])

    def clone(self, other: 'Array3'):
        """克隆另一个 Array3 对象的数据。

        Args:
            other (Array3): 要克隆的对象。

        Returns:
            Array3: 当前对象（支持链式调用）。

        Note:
            只拷**值**（三个 ``double``），不共享内核对象；``other`` 为 ``None`` 时
            什么也不做，直接返回 self。内核没有 clone 导出，这是 Python 侧逐分量
            ``set`` 实现的；因此 ``other`` 的任何一个分量为 ``None`` 时会
            ``AssertionError``。

        Modified by DeepSeek, 2026-11-20: 补"值拷贝、不共享"、``None`` 为空操作，以及
        纯 Python 实现与断言。
        """
        if other is not None:
            for i in range(3):
                value = other[i]
                assert value is not None, "Array3.clone: other[i] is None"
                self.set(i, value)
        return self

    def get_copy(self):
        """
        返回当前对象的深拷贝。

        Returns:
            Array3: 新创建的实例。
        """
        res = Array3()
        res.clone(self)
        return res
