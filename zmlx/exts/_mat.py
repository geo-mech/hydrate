"""矩阵运算绑定.

⚠️ 本模块**没有**矩阵乘法、求逆、解方程之类数值运算：C++ 的
``zml::matrix_ty``（``zml/matrix.h``）只是一个**容器** —— 提供 resize / reshape /
fill / 下标读写 / 遍历，没有 ``operator*``、没有 ``inverse()``、没有 solve；DLL
导出（``zml/dll/exports/mat2.h`` / ``mat3.h`` / ``ts3mat3.h``）也只有
new/del/save/load/fmap/resize/size/get/set/clone/fill（外加 ts3mat3 的插值）。
"矩阵运算"是历史叫法，请按"稠密多维数组容器"理解。要算乘法/求逆请用 numpy；内核
里与线性方程有关的是 :mod:`zmlx.exts._sol` 那套 Eigen 稀疏求解器
（``zml/linear_eqs``），但它们吃的是 ``rows/cols/vals`` 三元组，**不作用于**这里
的 ``matrix_ty``。

C++ 对应（``zml/dll/exports/``）：

- :class:`Matrix2` ↔ ``mat2.h``：``mat2_ty = zml::matrix_ty<double, 2>``
- :class:`Matrix3` ↔ ``mat3.h``：``mat3_ty = zml::matrix_ty<double, 3>``
- :class:`Tensor3Matrix3` ↔ ``ts3mat3.h``：
  ``ts3mat3_ty = zml::matrix_ty<zml::tensor3_ty, 3>``

数据布局：``matrix_ty`` 内部是**一个** ``std::vector<_Ty>`` 加两个
``std::array<size_t, dimension>``（``_Mysize`` / ``_Myoffset``）。**行主序**
（C 顺序）：``offset[N-1] = 1``、``offset[i] = offset[i+1] * size[i+1]``，于是
``pos = i0*size_1 + i1``（二维）、``pos = i0*size_1*size_2 + i1*size_2 + i2``
（三维）—— 最后一个下标变化最快。注意 :class:`Matrix3` 是"**三维数组**、元素是
标量 ``double``"，不是 3×3 张量；元素为 3×3 对称张量的是
:class:`Tensor3Matrix3`。

索引规则：:meth:`Matrix2.get` / :meth:`Matrix3.get` / ``__getitem__`` 等的每个下标
都先经 :func:`zmlx.exts._utils.get_index` 归一化（支持负索引），**任一维**越界时读
返回 ``None``、写静默忽略。:attr:`Matrix2.size` 是 ``(size_0, size_1)`` 元组，
:attr:`Matrix3.size` 是 ``(size_0, size_1, size_2)``。

单位：元素就是裸 ``double``，内核不做单位换算（本包模型层统一 SI）。

所有权：句柄由 ``new_mat2`` / ``new_mat3`` / ``new_ts3mat3`` 分配，对应
``del_mat2`` / ``del_mat3`` / ``del_ts3mat3`` 释放；Python 侧
:class:`~zmlx.exts._utils.HasHandle` 只在对象是自己创建时才释放。
:meth:`Tensor3Matrix3.get` 返回的 :class:`~zmlx.exts._tensor.Tensor3` 是**借用**
内核元素地址的包装 —— 矩阵 resize / 释放后它就悬空。

线程安全：单个对象没有任何同步，并发读写同一个矩阵是数据竞争。唯一的并行在内核
内部：``fill(value, parallel=True)`` 用 ``zml::parallel_for`` 分块写（写的是同一块
缓冲区，调用方仍需保证没有别的线程同时在动它）。

异常：内核 ``ZML_VERIFY`` / ``ZML_CATCH`` 的报错进内核错误队列，由
``zmlx.exts._dll.DllCore.run`` 在调用返回后转成 ``RuntimeError``（例如
``mat2_set`` 下标越界、``to_fmap`` 的 ``fmt`` 不合法）；Python 侧的 ``assert`` 抛
``AssertionError``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补"C++ 只有容器、没有乘法/求逆/求解"的说明、三个
C++ 类型对应、``std::vector`` + size/offset 的行主序布局、``Matrix3`` 与
``Tensor3Matrix3`` 的区别、索引规则、单位、所有权（含 Tensor3 视图悬空）、线程安全
与异常。
"""
from ctypes import c_void_p, c_char_p, c_size_t, c_double, c_bool

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._tensor import Tensor3
from zmlx.exts._utils import HasHandle, get_index, make_parent, check_ipath


class Matrix2(HasHandle):
    """映射 C++ 类：zml::matrix_ty<double, 2>。

    该类用于管理二维矩阵，支持初始化、序列化、元素访问、填充等操作。

    C++ 类型：``mat2_ty = zml::matrix_ty<double, 2>``（``zml/matrix.h`` /
    ``zml/dll/exports/mat2.h``）。布局是**行主序**（C 顺序）的一维
    ``std::vector<double>``：``pos = i0 * size_1 + i1``，``i1``（第二个下标）变化最
    快。:attr:`size_0` 是第一维（行）数、:attr:`size_1` 是第二维（列）数 —— 但内核
    并不要求"行列"这个几何含义，它只是二维下标。

    新建对象是**空矩阵**（``size == (0, 0)``，``matrix_ty`` 默认构造把 size/offset
    清零）；用 ``size=`` 或 :meth:`resize` 才有存储。它**不是** ``numpy.ndarray``：
    没有 numpy 互操作、没有切片、也没有矩阵乘法（见模块文档）。

    清空：C++ 有 ``matrix_ty::clear()`` 但**没有导出**，用 ``m.resize((0, 0))``
    （任一维传 0 就会走内核的 clear 分支）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、行主序与 ``pos`` 公式、size_0/1 的
    含义（不强制行列几何）、默认空矩阵、"不是 ndarray（无 numpy 互操作/切片/
    乘法）"，以及"clear 未导出、用 resize 传 0 清空"。
    """
    core.use(c_void_p, 'new_mat2')
    core.use(None, 'del_mat2', c_void_p)

    def __init__(self, path=None, handle=None, size=None, value=None):
        """初始化 Matrix2 对象。

        Args:
            path (str, optional): 从文件加载矩阵的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。
            size (tuple, optional): 矩阵的大小 (size_0, size_1)。
            value (float, optional): 用于填充矩阵的值。

        Note:
            处理顺序固定：先 ``path`` 加载，再 :meth:`resize`，最后 :meth:`fill`
            —— 所以 ``Matrix2(size=(3, 4), value=0.0)`` 是"分配 3×4 并清零"。只给
            ``value`` 不给 ``size`` 时，填的是**当前**（默认空的）矩阵，等于什么也
            没做。不传任何参数得到空矩阵 ``size == (0, 0)``。
            :meth:`resize` 会丢弃已有数据，所以 ``path`` 与 ``size`` 同时给时，
            加载进来的数据会被 resize 清掉。

        Modified by DeepSeek, 2026-11-20: 补 path→resize→fill 的固定顺序、只给 value
        等于空操作、默认空矩阵，以及"resize 会丢掉刚加载的数据"。
        """
        super().__init__(handle, core.new_mat2, core.del_mat2)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if size is not None:
                self.resize(size)
            if value is not None:
                self.fill(value)

    def __repr__(self):
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    def __str__(self):
        """返回 Matrix2 的字符串表示。

        Returns:
            str: Matrix2 的字符串表示。
        """
        return f'{type(self).__name__}(size={self.size})'

    core.use(None, 'mat2_save',
             c_void_p, c_char_p)

    def save(self, path):
        """将矩阵序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            内核 ``mat2_save`` → ``zml::archive::write``，序列化的是
            ``matrix_ty::serialize`` 里的两项：``size`` 和 ``data``（一维、行主序的
            缓冲区）。格式只由扩展名决定（小写后含 ``txt``/``text`` → text，含
            ``xml`` → xml，其余 binary）；Python 侧先 ``make_parent`` 建父目录，
            同名文件被覆盖；C++ 用 ``boost::nowide::ofstream``（UTF-8 路径可用）。

        Modified by DeepSeek, 2026-11-20: 补序列化内容（size + 行主序 data）、格式判定、
        父目录/覆盖、UTF-8 路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.mat2_save(self.handle, make_c_char_p(path))

    core.use(None, 'mat2_load',
             c_void_p, c_char_p)

    def load(self, path):
        """从文件加载序列化的矩阵数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Raises:
            AssertionError: ``path`` 不是字符串或文件不存在（先过
                :func:`~zmlx.exts._utils.check_ipath`）。

        Note:
            内核 ``mat2_load`` → ``zml::archive::read``：读到 ``size`` 后会
            ``resize(size)`` 重新分配，再填 ``data``；所以加载之后**矩阵尺寸变成
            文件里的大小**（原内容被整体替换），旧下标/尺寸假设要重新读
            :attr:`size`。扩展名与实际内容不符时 boost 反序列化失败 →
            ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补"读 size 后 resize 并整体替换（尺寸会变）"
        与格式不符时的 ``RuntimeError``。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.mat2_load(self.handle, make_c_char_p(path))

    core.use(None, 'mat2_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'mat2_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """将矩阵数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Raises:
            RuntimeError: ``fmt`` 不是内核允许的四个值之一（C++ 侧
                ``zml::archive::write_filemap`` 开头就
                ``ZML_VERIFY(fmt == "text" || "txt" || "xml" || "binary")``）。

        Note:
            序列化内容与 :meth:`save` 一致（``size`` + 行主序 ``data``），只是写进
            内存里的 ``FileMap`` 而不是文件。返回的 ``FileMap`` 是**新对象、归 Python
            所有**（内核把字节写进它的缓冲区，之后两者无关）。``fmt`` 也接受等价的
            ``'txt'``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值（含 ``'txt'``）与不合法
        时的 ``RuntimeError``、序列化内容，以及 FileMap 归 Python 所有。
        """
        fmap = FileMap()
        core.mat2_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从 FileMap 中读取序列化的矩阵数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`FileMap`。
            RuntimeError: ``fmt`` 不在 ``text``/``txt``/``xml``/``binary`` 之内。

        Note:
            从 ``fmap`` 的字节反序列化：先按里面的 ``size`` resize，再填 ``data``，
            所以**尺寸会变成文件里记录的大小**；``fmt`` 必须与写入时一致。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值、类型断言、尺寸会被
        改写，以及格式必须与写入时一致。
        """
        assert isinstance(fmap, FileMap)
        core.mat2_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """获取矩阵的二进制序列化数据。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制序列化数据加载矩阵。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_size_t, 'mat2_size_0', c_void_p)
    core.use(c_size_t, 'mat2_size_1', c_void_p)

    @property
    def size_0(self):
        """获取矩阵的第一维度大小。

        Returns:
            int: 矩阵的第一维度大小。
        """
        return core.mat2_size_0(self.handle)

    @property
    def size_1(self):
        """获取矩阵的第二维度大小。

        Returns:
            int: 矩阵的第二维度大小。
        """
        return core.mat2_size_1(self.handle)

    core.use(None, 'mat2_resize',
             c_void_p, c_size_t, c_size_t)

    def resize(self, value):
        """调整矩阵的大小。

        Args:
            value (tuple): 新的矩阵大小 (size_0, size_1)。

        Raises:
            AssertionError: ``len(value) != 2``（Python 侧断言）。

        Note:
            内核 ``mat2_resize`` → ``matrix_ty::resize``：**丢弃原有数据**（注释原文
            就是 "the data will be discarded"），重新按新尺寸分配一维缓冲区，新元素
            值初始化为 ``0.0``；任一维是 0 时直接 ``clear()``，矩阵变空
            （``size == (0, 0)``）。C++ 侧的 ``reshape``（保留数据、只改形状）**没有**
            导出，本模块也没有包装。尺寸参数在内核是 ``std::size_t``，负值会被 ctypes
            回绕成极大值。

        Modified by DeepSeek, 2026-11-20: 补"丢弃数据、新元素为 0、任一维为 0 即清空"、
        C++ 的 reshape 未被导出，以及无符号参数。
        """
        assert len(value) == 2
        core.mat2_resize(self.handle, value[0], value[1])

    @property
    def size(self):
        """获取矩阵的大小。

        Returns:
            tuple: 矩阵的大小 (size_0, size_1)。
        """
        return self.size_0, self.size_1

    @size.setter
    def size(self, value):
        """设置矩阵的大小。

        Args:
            value (tuple): 新的矩阵大小 (size_0, size_1)。

        Note:
            就是 :meth:`resize` 的别名 —— **丢弃原有数据**重分配（不是 numpy 那种
            "改形状保留数据"）。

        Modified by DeepSeek, 2026-11-20: 补"等价 resize、丢弃数据"（原为 10 字）。
        """
        self.resize(value)

    core.use(c_double, 'mat2_get',
             c_void_p, c_size_t, c_size_t)

    def get(self, key0, key1):
        """获取矩阵中指定位置的元素。

        Args:
            key0 (int): 第一维度的索引。
            key1 (int): 第二维度的索引。

        Returns:
            float: 指定位置的元素值。

        Note:
            如果索引越界，则返回 None。

            两个下标都先 :func:`~zmlx.exts._utils.get_index` 归一化（支持负索引），
            **任一维**越界就返回 ``None``。内核 ``mat2_get`` 还会 ``ZML_VERIFY``
            两个下标都小于对应 size（越界会进错误队列 → ``RuntimeError``），Python
            侧在这次调用前已用断言 + ``get_index`` 保证合法。
            读的是行主序缓冲区里的 ``pos = key0 * size_1 + key1``。

        Modified by DeepSeek, 2026-11-20: 补负索引归一化、任一维越界即 None、内核断言
        兜底，以及行主序下标换算。
        """
        key0 = get_index(key0, self.size_0)
        key1 = get_index(key1, self.size_1)
        if key0 is not None and key1 is not None:
            assert key0 < self.size_0
            assert key1 < self.size_1
            return core.mat2_get(self.handle, key0, key1)
        return None

    core.use(None, 'mat2_set',
             c_void_p, c_size_t, c_size_t, c_double)

    def set(self, key0, key1, value):
        """设置矩阵中指定位置的元素。

        Args:
            key0 (int): 第一维度的索引。
            key1 (int): 第二维度的索引。
            value (float): 要设置的值。

        Note:
            如果索引越界，则设置失败。

            两个下标同样先归一化（支持负索引）；**任一维**越界就**静默忽略**（不抛
            异常、也不会自动扩容 —— 尺寸只能靠 :meth:`resize` 改）。内核
            ``mat2_set`` 也会 ``ZML_VERIFY`` 下标范围，越界会进错误队列 →
            ``RuntimeError``，但 Python 侧调用前已挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界静默忽略且不自动扩容，以及
        内核断言的兜底说明。
        """
        key0 = get_index(key0, self.size_0)
        key1 = get_index(key1, self.size_1)
        if key0 is not None and key1 is not None:
            assert key0 < self.size_0
            assert key1 < self.size_1
            core.mat2_set(self.handle, key0, key1, value)

    def __getitem__(self, key):
        """获取矩阵中指定位置的元素。

        Args:
            key (tuple): 包含两个整数的元组，表示 (key0, key1)。

        Returns:
            float: 指定位置的元素值。
        """
        assert len(key) == 2
        i = key[0]
        j = key[1]
        return self.get(i, j)

    def __setitem__(self, key, value):
        """设置矩阵中指定位置的元素。

        Args:
            key (tuple): 包含两个整数的元组，表示 (key0, key1)。
            value (float): 要设置的值。
        """
        assert len(key) == 2
        i = key[0]
        j = key[1]
        self.set(i, j, value)

    core.use(None, 'mat2_clone',
             c_void_p, c_void_p)

    def clone(self, other):
        """克隆另一个矩阵的数据到当前矩阵。

        Args:
            other (Matrix2): 要克隆的矩阵对象。

        Returns:
            Matrix2: 当前矩阵对象（用于链式调用）。

        Note:
            内核 ``mat2_clone`` 就一句 ``*p_self = *p_other``（整体赋值），所以既拷
            ``data`` **也拷尺寸** —— 目标矩阵的 :attr:`size` 会变成源矩阵的尺寸，
            原有数据丢失。``other`` 为 ``None`` 时什么也不做。要"同尺寸覆盖值"请
            自己按 :meth:`get` / :meth:`set` 循环。

        Modified by DeepSeek, 2026-11-20: 补"整体赋值同时拷尺寸（目标尺寸会被改写）"、
        ``None`` 为空操作，以及同尺寸覆盖的替代做法。
        """
        if other is not None:
            assert isinstance(other, Matrix2)
            core.mat2_clone(self.handle, other.handle)
        return self

    core.use(None, 'mat2_fill',
             c_void_p, c_double, c_bool)

    def fill(self, value, parallel=False):
        """填充矩阵的所有元素为指定值。

        Args:
            value (float): 要填充的值。
            parallel (bool, optional): 是否并行填充。默认为 False。

        Note:
            内核 ``mat2_fill`` → ``matrix_ty::fill(value, parallel)``：
            ``parallel=False`` 时是 ``std::fill``；``True`` 时改用
            ``zml::parallel_for`` 分块写同一块缓冲区（并行后端见
            ``core.parallel_impl``）。空矩阵是空操作。只改数据、不改尺寸。

        Modified by DeepSeek, 2026-11-20: 补 ``parallel`` 在内核里的两条实现路径、空
        矩阵为空操作、只改数据不改尺寸。
        """
        core.mat2_fill(self.handle, value, parallel)


class Matrix3(HasHandle):
    """映射 C++ 类：zml::matrix_ty<double, 3>。

    该类用于管理三维浮点矩阵，支持初始化、序列化、元素访问、填充等操作。

    C++ 类型：``mat3_ty = zml::matrix_ty<double, 3>``（``zml/matrix.h`` /
    ``zml/dll/exports/mat3.h``）。这是**三维下标、标量元素**的稠密数组，不是 3×3
    张量 —— 元素为 3×3 对称张量的是 :class:`Tensor3Matrix3`，单个张量是
    :class:`zmlx.exts._tensor.Tensor3`。
    布局是行主序（C 顺序）的一维 ``std::vector<double>``：
    ``pos = i0*size_1*size_2 + i1*size_2 + i2``，最后一个下标变化最快。
    新建对象是**空矩阵**（``size == (0, 0, 0)``），要先 :meth:`resize` / ``size=``
    才有存储。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、行主序 ``pos`` 公式、默认空矩阵，
    并区分 ``Matrix3``（标量元素）/ ``Tensor3Matrix3`` / ``Tensor3``。
    """
    core.use(c_void_p, 'new_mat3')
    core.use(None, 'del_mat3',
             c_void_p)

    def __init__(self, path=None, handle=None, size=None, value=None):
        """初始化 Matrix3 对象。

        Args:
            path (str, optional): 从文件加载矩阵的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。
            size (tuple, optional): 矩阵的三维大小 (size_0, size_1, size_2)。
            value (float, optional): 用于填充矩阵的初始值。

        Note:
            处理顺序固定：先 ``path`` 加载，再 :meth:`resize`，最后 :meth:`fill`
            —— 所以 ``Matrix3(size=(2, 3, 4), value=0.0)`` 是"分配 2×3×4 并清零"；
            只给 ``value`` 时填的是当前（默认空的）矩阵，等于什么也没做。不传参数
            得到空矩阵 ``size == (0, 0, 0)``。

        Modified by DeepSeek, 2026-11-20: 补 path→resize→fill 的固定顺序、只给 value
        等于空操作、默认空矩阵。
        """
        super().__init__(handle, core.new_mat3, core.del_mat3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
            if size is not None:
                self.resize(size)
            if value is not None:
                self.fill(value)

    def __repr__(self):
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    def __str__(self):
        """返回 Matrix3 的字符串表示。

        Returns:
            str: Matrix3 的字符串表示。
        """
        return f'{type(self).__name__}(size={self.size})'

    core.use(None, 'mat3_save', c_void_p, c_char_p)

    def save(self, path):
        """将矩阵序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            内核 ``mat3_save`` → ``zml::archive::write``，序列化的是
            ``matrix_ty::serialize`` 里的两项：``size`` 和 ``data``（一维、行主序的
            缓冲区）。格式只由扩展名决定（小写后含 ``txt``/``text`` → text，含
            ``xml`` → xml，其余 binary）；Python 侧先 ``make_parent`` 建父目录，
            同名文件被覆盖；C++ 用 ``boost::nowide::ofstream``（UTF-8 路径可用）。

        Modified by DeepSeek, 2026-11-20: 补序列化内容（size + 行主序 data）、格式判定、
        父目录/覆盖、UTF-8 路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.mat3_save(self.handle, make_c_char_p(path))

    core.use(None, 'mat3_load',
             c_void_p, c_char_p)

    def load(self, path):
        """从文件加载序列化的矩阵数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Raises:
            AssertionError: ``path`` 不是字符串或文件不存在（先过
                :func:`~zmlx.exts._utils.check_ipath`）。

        Note:
            内核 ``mat3_load`` → ``zml::archive::read``：读到 ``size`` 后会
            ``resize(size)`` 重新分配，再填 ``data``；所以加载之后**矩阵尺寸变成
            文件里的大小**（原内容被整体替换）。扩展名与实际内容不符时 boost 反
            序列化失败 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补"读 size 后 resize 并整体替换（尺寸会变）"
        与格式不符时的 ``RuntimeError``。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.mat3_load(self.handle, make_c_char_p(path))

    core.use(None, 'mat3_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'mat3_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """将矩阵数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Raises:
            RuntimeError: ``fmt`` 不是内核允许的四个值之一（C++ 侧
                ``zml::archive::write_filemap`` 开头就
                ``ZML_VERIFY(fmt == "text" || "txt" || "xml" || "binary")``）。

        Note:
            序列化内容与 :meth:`save` 一致（``size`` + 行主序 ``data``），只是写进
            内存里的 ``FileMap`` 而不是文件。返回的 ``FileMap`` 是**新对象、归 Python
            所有**。``fmt`` 也接受等价的 ``'txt'``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值（含 ``'txt'``）与不合法
        时的 ``RuntimeError``、序列化内容，以及 FileMap 归 Python 所有。
        """
        fmap = FileMap()
        core.mat3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从 FileMap 中读取序列化的矩阵数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`FileMap`。
            RuntimeError: ``fmt`` 不在 ``text``/``txt``/``xml``/``binary`` 之内。

        Note:
            从 ``fmap`` 的字节反序列化：先按里面的 ``size`` resize，再填 ``data``，
            所以**尺寸会变成文件里记录的大小**；``fmt`` 必须与写入时一致。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值、类型断言、尺寸会被
        改写，以及格式必须与写入时一致。
        """
        assert isinstance(fmap, FileMap)
        core.mat3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """获取矩阵的二进制序列化数据。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制序列化数据加载矩阵。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_size_t, 'mat3_size_0', c_void_p)
    core.use(c_size_t, 'mat3_size_1', c_void_p)
    core.use(c_size_t, 'mat3_size_2', c_void_p)

    @property
    def size_0(self):
        """获取矩阵第一维度的大小。

        Returns:
            int: 第一维度的大小。
        """
        return core.mat3_size_0(self.handle)

    @property
    def size_1(self):
        """获取矩阵第二维度的大小。

        Returns:
            int: 第二维度的大小。
        """
        return core.mat3_size_1(self.handle)

    @property
    def size_2(self):
        """获取矩阵第三维度的大小。

        Returns:
            int: 第三维度的大小。
        """
        return core.mat3_size_2(self.handle)

    core.use(None, 'mat3_resize',
             c_void_p, c_size_t, c_size_t, c_size_t)

    def resize(self, value):
        """调整矩阵的三维大小。

        Args:
            value (tuple): 新的三维大小 (size_0, size_1, size_2)。

        Raises:
            AssertionError: ``len(value) != 3``（Python 侧断言）。

        Note:
            内核 ``mat3_resize`` → ``matrix_ty::resize``：**丢弃原有数据**，按新尺寸
            重新分配一维缓冲区（新元素 0.0）；任一维为 0 时直接 ``clear()``
            （``size == (0, 0, 0)``）。C++ 的 ``reshape``（保数据改形状）没有导出。
            尺寸参数是 ``std::size_t``，负值会被 ctypes 回绕。

        Modified by DeepSeek, 2026-11-20: 补"丢弃数据、新元素为 0、任一维为 0 即
        清空"、C++ reshape 未导出，以及无符号参数。
        """
        assert len(value) == 3
        core.mat3_resize(self.handle, value[0], value[1], value[2])

    @property
    def size(self):
        """获取矩阵的三维大小。

        Returns:
            tuple: 包含三个维度大小的元组 (size_0, size_1, size_2)。
        """
        return self.size_0, self.size_1, self.size_2

    @size.setter
    def size(self, value):
        """设置矩阵的三维大小。

        Args:
            value (tuple): 新的三维大小 (size_0, size_1, size_2)。

        Note:
            就是 :meth:`resize` 的别名 —— **丢弃原有数据**重分配。

        Modified by DeepSeek, 2026-11-20: 补"等价 resize、丢弃数据"（原为 11 字）。
        """
        self.resize(value)

    core.use(c_double, 'mat3_get',
             c_void_p, c_size_t, c_size_t, c_size_t)

    def get(self, key0, key1, key2):
        """获取矩阵中指定位置的元素。

        Args:
            key0 (int): 第一维度的索引。
            key1 (int): 第二维度的索引。
            key2 (int): 第三维度的索引。

        Returns:
            float: 指定位置的元素值。

        Note:
            如果索引越界，则返回 None。

            三个下标都先 ``get_index`` 归一化（支持负索引），**任一维**越界即返回
            ``None``。行主序换算：``pos = key0*size_1*size_2 + key1*size_2 + key2``。
            内核 ``mat3_get`` 另有 ``ZML_VERIFY`` 检查三维下标（越界 →
            ``RuntimeError``），Python 侧调用前已挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引、任一维越界即 None、行主序换算与
        内核断言兜底。
        """
        key0 = get_index(key0, self.size_0)
        key1 = get_index(key1, self.size_1)
        key2 = get_index(key2, self.size_2)
        if key0 is not None and key1 is not None and key2 is not None:
            return core.mat3_get(self.handle, key0, key1, key2)
        else:
            return None

    core.use(None, 'mat3_set',
             c_void_p, c_size_t, c_size_t, c_size_t, c_double)

    def set(self, key0, key1, key2, value):
        """设置矩阵中指定位置的元素。

        Args:
            key0 (int): 第一维度的索引。
            key1 (int): 第二维度的索引。
            key2 (int): 第三维度的索引。
            value (float): 要设置的值。

        Note:
            如果索引越界，则设置失败。

            三个下标同样先归一化（支持负索引）；**任一维**越界就**静默忽略**（不抛
            异常、也不自动扩容，尺寸只能靠 :meth:`resize` 改）。内核 ``mat3_set``
            会 ``ZML_VERIFY`` 三维下标（越界 → ``RuntimeError``），但 Python 侧调用
            前已挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界静默忽略且不自动扩容，以及
        内核断言的兜底说明。
        """
        key0 = get_index(key0, self.size_0)
        key1 = get_index(key1, self.size_1)
        key2 = get_index(key2, self.size_2)
        if key0 is not None and key1 is not None and key2 is not None:
            core.mat3_set(self.handle, key0, key1, key2, value)

    def __getitem__(self, key):
        """通过元组索引获取元素。

        Args:
            key (tuple): 包含三个整数的元组，表示 (key0, key1, key2)。

        Returns:
            float: 指定位置的元素值。
        """
        assert len(key) == 3
        return self.get(*key)

    def __setitem__(self, key, value):
        """通过元组索引设置元素。

        Args:
            key (tuple): 包含三个整数的元组，表示 (key0, key1, key2)。
            value (float): 要设置的值。
        """
        assert len(key) == 3
        self.set(key[0], key[1], key[2], value)

    core.use(None, 'mat3_clone',
             c_void_p, c_void_p)

    def clone(self, other):
        """克隆另一个矩阵的数据到当前矩阵。

        Args:
            other (Matrix3): 要克隆的矩阵对象。

        Returns:
            Matrix3: 当前矩阵对象（用于链式调用）。

        Note:
            内核 ``mat3_clone`` 是整体赋值 ``*p_self = *p_other``：既拷数据**也拷
            尺寸**，目标矩阵原有的尺寸/数据被源矩阵覆盖；``other`` 为 ``None`` 时
            什么也不做。

        Modified by DeepSeek, 2026-11-20: 补"整体赋值同时拷尺寸（目标尺寸会被改写）"
        与 ``None`` 为空操作。
        """
        if other is not None:
            assert isinstance(other, Matrix3)
            core.mat3_clone(self.handle, other.handle)
        return self

    core.use(None, 'mat3_fill',
             c_void_p, c_double, c_bool)

    def fill(self, value, parallel=False):
        """填充矩阵的所有元素为指定值。

        Args:
            value (float): 要填充的值。
            parallel (bool, optional): 是否在内核层面并行填充。默认为 False。
        """
        core.mat3_fill(self.handle, value, parallel)


class Tensor3Matrix3(HasHandle):
    """映射 C++ 类：zml::matrix_ty<zml::tensor3_ty, 3>。

    该类用于管理三维张量矩阵，支持初始化、序列化、元素访问及插值等操作。

    C++ 类型：``ts3mat3_ty = zml::matrix_ty<zml::tensor3_ty, 3>``（``zml/matrix.h`` /
    ``zml/dll/exports/ts3mat3.h``）。它是"三维下标、元素为 3×3 对称张量"的数组：
    每个元素是 ``zml::tensor_ty<3>``，内部只存 6 个 ``double``（``xx, yy, zz, xy,
    yz, zx``；对称分量共用同一个槽位 —— ``zml/tensor.h`` 的 ``get_index(i, j)``
    在 ``i == j`` 时返回 ``i``，否则返回 ``i + j + 2``，所以 ``yx/xz/zy`` 分别
    与 ``xy/zx/yz`` 是同一个值）。布局与 :class:`Matrix3` 同样是**行主序**一整块
    缓冲区，只是元素宽度是 6 个 double 而不是 1 个。

    与 :class:`Matrix3` 的区别：``Matrix3`` 的元素是标量（三维数组），本类元素是
    张量；与 :class:`zmlx.exts._tensor.Tensor3` 的区别：``Tensor3`` 是**单个**张量，
    本类是张量组成的**三维网格**（典型用途是应力/应变场 + :meth:`get_interp` 插值）。

    注意：内核**没有** ``ts3mat3_set`` 导出，所以本类也没有 ``set`` —— 要改元素只能
    通过 :meth:`get` 拿到那个张量引用再改它的分量（见 :meth:`get` 的 Notes）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、元素是 6 个 double 的对称张量、
    行主序与元素宽度、与 ``Matrix3`` / ``Tensor3`` 的区别，以及"内核无 set、只能改
    引用"。
    """
    core.use(c_void_p, 'new_ts3mat3')
    core.use(None, 'del_ts3mat3',
             c_void_p)

    def __init__(self, path=None, handle=None):
        """初始化 Tensor3Matrix3 对象。

        Args:
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。

        Note:
            不传参数得到**空矩阵**（``size == (0, 0, 0)``）；没有 ``size=`` /
            ``value=`` 参数，分配尺寸请调 :meth:`resize`（或设 ``size``）。

        Modified by DeepSeek, 2026-11-20: 补"不传参数为空矩阵、没有 size/value 参数，
        分配尺寸要调 resize"。
        """
        super().__init__(handle, core.new_ts3mat3,
                         core.del_ts3mat3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    def __repr__(self):
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(None, 'ts3mat3_save',
             c_void_p, c_char_p)

    def save(self, path):
        """将张量矩阵序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.ts3mat3_save(self.handle, make_c_char_p(path))

    core.use(None, 'ts3mat3_load',
             c_void_p, c_char_p)

    def load(self, path):
        """从文件加载序列化的张量矩阵数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.ts3mat3_load(self.handle, make_c_char_p(path))

    core.use(None, 'ts3mat3_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'ts3mat3_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """将张量矩阵数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Raises:
            RuntimeError: ``fmt`` 不是内核允许的四个值之一（C++ 侧
                ``zml::archive::write_filemap`` 开头就
                ``ZML_VERIFY(fmt == "text" || "txt" || "xml" || "binary")``）。

        Note:
            序列化内容同 :meth:`save`（``size`` + 行主序的张量缓冲区），写进内存里的
            ``FileMap``。返回的 ``FileMap`` 是**新对象、归 Python 所有**；``fmt`` 也
            接受等价的 ``'txt'``。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值（含 ``'txt'``）与不合法
        时的 ``RuntimeError``、序列化内容，以及 FileMap 归 Python 所有。
        """
        fmap = FileMap()
        core.ts3mat3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从 FileMap 中读取序列化的张量矩阵数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`FileMap`。
            RuntimeError: ``fmt`` 不在 ``text``/``txt``/``xml``/``binary`` 之内。

        Note:
            从 ``fmap`` 的字节反序列化：先按里面的 ``size`` resize，再填张量数据，
            所以**尺寸会变成文件里记录的大小**；``fmt`` 必须与写入时一致。

        Modified by DeepSeek, 2026-11-20: 补 ``fmt`` 合法取值、类型断言、尺寸会被
        改写，以及格式必须与写入时一致。
        """
        assert isinstance(fmap, FileMap)
        core.ts3mat3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """获取张量矩阵的二进制序列化数据。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制序列化数据加载张量矩阵。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_size_t, 'ts3mat3_size_0', c_void_p)
    core.use(c_size_t, 'ts3mat3_size_1', c_void_p)
    core.use(c_size_t, 'ts3mat3_size_2', c_void_p)

    @property
    def size_0(self):
        """获取张量矩阵第一维度的大小。

        Returns:
            int: 第一维度的大小。
        """
        return core.ts3mat3_size_0(self.handle)

    @property
    def size_1(self):
        """获取张量矩阵第二维度的大小。

        Returns:
            int: 第二维度的大小。
        """
        return core.ts3mat3_size_1(self.handle)

    @property
    def size_2(self):
        """获取张量矩阵第三维度的大小。

        Returns:
            int: 第三维度的大小。
        """
        return core.ts3mat3_size_2(self.handle)

    core.use(None, 'ts3mat3_resize',
             c_void_p, c_size_t, c_size_t, c_size_t)

    def resize(self, value):
        """调整张量矩阵的三维大小。

        Args:
            value (tuple): 新的三维大小 (size_0, size_1, size_2)。

        Raises:
            AssertionError: 如果输入参数不是三元组。

        Note:
            内核 ``ts3mat3_resize`` → ``matrix_ty::resize``：**丢弃原有数据**，按新
            尺寸分配（新元素是零张量）；任一维为 0 时直接 ``clear()``
            （``size == (0, 0, 0)``）。这也是内核里唯一能"分配"这个矩阵的导出
            （没有 set 导出）。

        Modified by DeepSeek, 2026-11-20: 补"丢弃数据、新元素为零张量、任一维为 0 即
        清空"，并指出这是唯一能分配尺寸的导出。
        """
        assert len(value) == 3, 'The size must be a tuple of length 3.'
        core.ts3mat3_resize(self.handle, value[0], value[1], value[2])

    @property
    def size(self):
        """获取张量矩阵的三维大小。

        Returns:
            tuple: 包含三个维度大小的元组 (size_0, size_1, size_2)。
        """
        return self.size_0, self.size_1, self.size_2

    @size.setter
    def size(self, value):
        """设置张量矩阵的三维大小。

        Args:
            value (tuple): 新的三维大小 (size_0, size_1, size_2)。

        Note:
            就是 :meth:`resize` 的别名 —— **丢弃原有数据**重分配（新元素是零张量）。

        Modified by DeepSeek, 2026-11-20: 补"等价 resize、丢弃数据、新元素为零张量"。
        """
        self.resize(value)

    core.use(c_void_p, 'ts3mat3_get',
             c_void_p, c_size_t, c_size_t, c_size_t)

    def get(self, key0, key1, key2):
        """获取指定位置的张量元素。

        Args:
            key0 (int): 第一维度的索引。
            key1 (int): 第二维度的索引。
            key2 (int): 第三维度的索引。

        Returns:
            Tensor3: 指定位置的张量元素引用。

        Note:
            如果索引越界，则返回 None。

            三个下标先 ``get_index`` 归一化（支持负索引），任一维越界返回 ``None``。
            返回的 ``Tensor3`` 是**指向矩阵内部元素**的引用包装
            （``Tensor3(handle=core.ts3mat3_get(...))``，不持有所有权）：改它的分量
            等于改矩阵里的那个元素，但矩阵一旦 :meth:`resize` / 加载 / 释放，这个
            包装就悬空了。要留一份独立数据请自己 ``Tensor3().clone(t)``。

            内核 ``ts3mat3_get`` 有三维 ``ZML_VERIFY``，越界 → ``RuntimeError``，
            Python 侧调用前已挡住。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界 None、返回的是指向矩阵内部的
        引用（改它即改矩阵、resize 后悬空）、以及要独立数据需自行 clone。
        """
        key0 = get_index(key0, self.size_0)
        key1 = get_index(key1, self.size_1)
        key2 = get_index(key2, self.size_2)
        if key0 is not None and key1 is not None and key2 is not None:
            return Tensor3(
                handle=core.ts3mat3_get(self.handle, key0, key1, key2))
        else:
            return None

    def __getitem__(self, key):
        """通过元组索引获取张量元素。

        Args:
            key (tuple): 包含三个整数的元组，表示 (key0, key1, key2)。

        Returns:
            Tensor3: 指定位置的张量元素引用。
        """
        assert len(key) == 3
        return self.get(*key)

    core.use(None, 'ts3mat3_clone',
             c_void_p, c_void_p)

    def clone(self, other):
        """克隆另一个张量矩阵的数据到当前矩阵。

        Args:
            other (Tensor3Matrix3): 要克隆的矩阵对象。

        Returns:
            Tensor3Matrix3: 当前矩阵对象（用于链式调用）。

        Note:
            内核 ``ts3mat3_clone`` 是整体赋值 ``*p_self = *p_other``：数据**和尺寸**
            一起拷（目标原有尺寸/数据被覆盖）；``other`` 为 ``None`` 时什么也不做。

        Modified by DeepSeek, 2026-11-20: 补"整体赋值同时拷尺寸"与 ``None`` 为空操作。
        """
        if other is not None:
            assert isinstance(other, Tensor3Matrix3)
            core.ts3mat3_clone(self.handle, other.handle)
        return self

    core.use(None, 'ts3mat3_interp',
             c_void_p, c_void_p, c_double, c_double,
             c_double,
             c_double, c_double, c_double, c_double, c_double, c_double)

    def get_interp(self, left, step, pos, buffer=None):
        """执行三维插值计算。

        Args:
            left (tuple): 起始坐标三元组 (x0, y0, z0)。
            step (tuple): 步长三元组 (dx, dy, dz)。
            pos (tuple): 插值位置三元组 (x, y, z)。
            buffer (Tensor3, optional): 用于存储结果的缓冲区。默认为新建 Tensor3 对象。

        Returns:
            Tensor3: 包含插值结果的张量。

        Note:
            需要保证输入参数均为三元组格式。

            内核 ``ts3mat3_interp`` → ``zml::linear_interp(matrix_ty<tensor3_ty, 3>,
            left0..2, step0..2, pos0..2)``（``zml/linterp.h``）：把 ``left`` 当作
            网格起点、``step`` 当作**均匀**步长，先按 ``(pos - left) / step`` 求下标
            区间，再在相邻区间之间做多线性插值（网格内部就是 2×2×2 的三线性，每个
            分量各自线性插值；某一维落在端点或该维 size 为 1 时，该维退化为取单点）。

            边界与前置条件（都来自内核，不满足时进错误队列 → ``RuntimeError``）：

            - ``pos`` 在某一维 <= ``left`` 时取该维第 0 个元素；>=
              ``left + (size - 1) * step`` 时取最后一个 —— 即**端点外取端点值**，
              不报错、也不做外推；
            - ``step`` 的每一维必须 > ``1e-20``（零/负步长直接被 ``ZML_VERIFY`` 拒）；
            - 矩阵不能是空的（``ZML_VERIFY(!p_self->empty())``）；
            - 某维 size 为 1 时该维不插值（固定取唯一的下标）。

            坐标单位由调用方约定，需与 ``left`` / ``step`` 一致；返回的 ``buffer``
            是自己创建（或传入）的 ``Tensor3``，与矩阵无引用关系。

        Modified by DeepSeek, 2026-11-20: 补内核三线性插值算法、端点钳制（不外推）、
        步长 > 1e-20、矩阵非空、size==1 的退化行为，以及坐标单位与返回对象归属。
        """
        assert len(left) == 3 and len(step) == 3 and len(pos) == 3
        if not isinstance(buffer, Tensor3):
            buffer = Tensor3()
        core.ts3mat3_interp(
            self.handle, buffer.handle, left[0], left[1],
            left[2],
            step[0], step[1], step[2], pos[0], pos[1], pos[2])
        return buffer
