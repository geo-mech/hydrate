"""向量（Vector）绑定.

C++ 对应（``zml/dll/exports/`` 下逐个导出，Python 侧一个类对一组导出）：

- :class:`Vector` ↔ ``vf.h``：``vf_ty = std::vector<double>``
- :class:`IntVector`（别名 ``Int64Vector``）↔ ``vi.h``：
  ``vi_ty = std::vector<zml::llong_ty>``（``long long``）
- :class:`UintVector` ↔ ``vui.h``：``vui_ty = std::vector<std::size_t>``
- :class:`StrVector` ↔ ``vs.h``：``vs_ty = std::vector<std::string>``
- :class:`PtrVector` ↔ ``vp.h``：``vp_ty = std::vector<void*>``

元素类型与 ctypes 声明一一对应：``double``→``c_double``、``long long``→
``c_int64``、``size_t``→``c_size_t``。``zml/type.h`` 用 ``static_assert`` 保证
``llong_ty`` / ``size_t`` 都是 8 字节，所以这里用 ``c_int64`` / ``c_size_t`` 是
对齐的，改动声明会直接读到错误的内存。

数据布局：都是**一维连续缓冲区**（``std::vector`` 的 ``data()``，即 ``&front()``），
没有维度信息；``size`` / ``len(v)`` 返回**元素个数**（不是字节数）。``pointer``
直接把 ``&front()`` 交给 Python，空向量返回 ``nullptr``（Python 侧即 ``None``）。

索引规则：``__getitem__`` / ``__setitem__`` 先用
:func:`zmlx.exts._utils.get_index` 归一化 —— 支持负索引（``-1`` 是最后一个），
越界时**读返回 None、写静默忽略**，不像 list 那样抛 ``IndexError``。

所有权：句柄由内核 ``new_v*`` 用 ``new`` 分配、由 ``del_v*`` 用 ``delete`` 释放。
只有 Python 自己创建的对象才负责释放（:class:`~zmlx.exts._utils.HasHandle` 在
``handle=`` 传入时把 ``__release`` 置空），所以临时包装内核对象的 ``StrVector`` /
``String`` 不会误删内核数据。

线程安全：单个对象**不是**线程安全的（``std::vector`` 本身没有同步）。
``vf_read`` / ``vf_write`` 内部用 ``zml::parallel_for`` 并行拷贝，但前提是调用方
保证拷贝期间没有别的线程在改同一个对象。

异常：内核的 ``ZML_VERIFY`` / ``ZML_CATCH`` 不在 C 层抛出，而是把消息压进内核
错误队列；``zmlx.exts._dll.DllCore.run`` 在每次导出调用返回后 ``check_error()``，
所以 Python 侧看到的是 ``RuntimeError``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补 C++ 头文件对应、连续缓冲区布局、索引/越界
规则、所有权与释放、线程安全，以及内核错误转 ``RuntimeError`` 的路径。
"""
import ctypes
from ctypes import c_int64, c_char_p, c_size_t, c_void_p, c_double, POINTER
from typing import Optional, List, Any

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._str import String
from zmlx.exts._utils import HasHandle, make_parent, check_ipath, get_index, np, const_f64_ptr, f64_ptr


class Vector(HasHandle):
    """映射 C++ 类：std::vector<double>。

    该类用于管理动态数组，支持初始化、序列化、元素访问等操作。

    数据布局：一维连续的 ``double`` 缓冲区（内核 ``vf_pointer`` 返回 ``&front()``），
    没有行列概念；长度用 :attr:`size`。元素是裸 ``double``，内核不做单位换算 ——
    单位由调用方约定（本包模型层统一 SI）。

    ``pointer`` 的生命周期：它指向内核缓冲区内部，**不携带长度、也不延长内核对象的
    寿命**。任何改变 ``size`` 的操作（:attr:`size` 设值、:meth:`append`、
    :meth:`set`、:meth:`read_numpy`、:meth:`load`）都可能让 ``std::vector``
    重新分配，从而使之前取得的指针悬空；内核对象被 ``delete`` 后同理。

    清空：内核没有 ``vf_clear`` 导出（``vf.h`` 里只有 resize/size/get/set/read/
    write/pointer/save/load），要清空请 ``v.size = 0``。

    Modified by DeepSeek, 2026-11-20: 补连续缓冲区布局、单位约定、``pointer`` 的
    失效条件，以及"没有 clear、用 size=0 清空"（原仅一句"管理动态数组"）。
    """
    core.use(c_void_p, 'new_vf')
    core.use(None, 'del_vf', c_void_p)

    def __init__(self, value: Optional[List[float]] = None, path: Optional[str] = None, size: Optional[int] = None,
                 handle: Optional[c_void_p] = None):
        """初始化 Vector 对象，并可选择性地进行初始化。

        Args:
            value (list or np.ndarray, optional): 用于初始化 Vector 的列表
                    或 NumPy 数组。
            path (str, optional): 从文件加载数据的路径。
            size (int, optional): 初始化 Vector 的大小。
            handle: 已有的句柄。如果提供，则忽略其他参数。

        Raises:
            AssertionError: 同时给了 ``handle`` 和 ``value``/``path``/``size``
                （C++ 句柄已经代表一块数据，再传初始化参数是矛盾的）。

        Note:
            参数优先级：``handle`` > ``value`` > ``path`` > ``size``，命中一个就
            ``return``，后面的不再处理。三者都不给时创建一个**空**向量。
            传 ``size`` 等价于 ``v.size = size``（内核 ``vf_resize``），新元素被
            值初始化为 ``0.0``；负值会被 ``c_size_t`` 回绕成极大值，别传。

        Modified by DeepSeek, 2026-11-20: 补参数优先级、``size`` 走 ``vf_resize``
        且新元素为 0.0，以及 ``handle`` 互斥时的断言。
        """
        super().__init__(handle, core.new_vf, core.del_vf)
        if handle is None:
            if value is not None:
                self.set(value)
                return
            if isinstance(path, str):
                self.load(path)
                return
            if size is not None:
                self.size = size
                return
        else:
            assert value is None and path is None and size is None, "Vector: handle must be None if value, path, and size are not None"

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    def __str__(self) -> str:
        """返回 Vector 的字符串表示。

        Returns:
            str: Vector 的字符串表示。
        """
        return f'{self.to_list()}'

    core.use(None, 'vf_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将 Vector 序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件
            无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            格式由内核 ``zml::archive::get_format`` 只看**扩展名**（转小写后：
            含 ``txt``/``text`` → text，含 ``xml`` → xml，其余或无扩展名 →
            binary），所以上面的"扩展名部分"就是这个意思。Python 侧先
            ``make_parent`` 建好父目录；文件已存在会被覆盖。C++ 用
            ``boost::nowide::ofstream`` 打开（UTF-8 路径可用），打不开则内核
            记录错误 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则、父目录/覆盖行为、UTF-8
        路径与失败时的异常形式。
        """
        if isinstance(path, str):
            make_parent(path)
            core.vf_save(self.handle, make_c_char_p(path))

    core.use(None, 'vf_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的 Vector 数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在（Python 侧
                :func:`~zmlx.exts._utils.check_ipath` 检查，早于内核调用）。

        Note:
            格式同样只看扩展名；扩展名与实际内容不符时 boost 反序列化失败，内核
            记录错误 → ``RuntimeError``。加载会**替换**原有内容，长度可能改变，
            旧的 :attr:`pointer` 因此可能失效。

        Modified by DeepSeek, 2026-11-20: 补 ``check_ipath`` 的前置断言、格式不符
        时的 ``RuntimeError``，以及加载会改变长度、使旧指针失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.vf_load(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'vf_size', c_void_p)

    @property
    def size(self) -> int:
        """获取 Vector 的大小。

        Returns:
            int: Vector 的大小。
        """
        return core.vf_size(self.handle)

    core.use(None, 'vf_resize', c_void_p, c_size_t)

    @size.setter
    def size(self, value: int):
        """设置 Vector 的大小。

        Args:
            value (int): 新的 Vector 大小。

        Note:
            转发到内核 ``vf_resize``（即 ``std::vector::resize``）：变大时新元素被
            值初始化为 ``0.0``，变小时**丢弃**尾部元素（不是清零）。两种情况都可能
            重新分配，之前取得的 :attr:`pointer` 随即失效。
            ``value`` 是元素个数；内核签名是 ``std::size_t``，负值会被 ctypes 回绕
            成极大值（随后内核抛异常 → ``RuntimeError``），不要传。

        Modified by DeepSeek, 2026-11-20: 补 resize 的扩容置 0 / 缩容丢尾、指针失效，
        以及参数实为无符号长度的说明。
        """
        core.vf_resize(self.handle, value)

    def __len__(self) -> int:
        """返回 Vector 的大小。

        Returns:
            int: Vector 的大小。
        """
        return self.size

    core.use(c_double, 'vf_get', c_void_p, c_size_t)

    def __getitem__(self, index: Optional[int]) -> Optional[float]:
        """获取指定索引位置的元素。

        Args:
            index (int): 元素的索引。

        Returns:
            float: 指定索引位置的元素。

        Note:
            ``index`` 先被 :func:`~zmlx.exts._utils.get_index` 归一化：支持负索引
            （``-1`` = 最后一个），越界返回 ``None``（不抛 ``IndexError``）。
            内核 ``vf_get`` 自身也检查 ``idx < size``，越界返回 ``0.0``；不过
            Python 侧在调用前就返回 ``None`` 了，所以不会看到那个 ``0.0``。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界返回 ``None``（而非
        ``IndexError`` / 内核的 0.0）。
        """
        index = get_index(index, self.size)
        if index is not None:
            return core.vf_get(self.handle, index)
        else:
            return None

    core.use(None, 'vf_set', c_void_p, c_size_t, c_double)

    def __setitem__(self, index: Optional[int], value: float):
        """设置指定索引位置的元素。

        Args:
            index (int): 元素的索引。
            value (float): 要设置的值。

        Note:
            同样先归一化索引（支持负索引）；越界时**静默忽略**，不抛异常、也不
            自动扩容 —— 要加长请先改 :attr:`size` 或用 :meth:`append`。
            内核 ``vf_set`` 用的是 ``std::vector::at``，越界会抛
            ``std::out_of_range``（最终是 ``RuntimeError``），但 Python 侧已先用
            ``get_index`` 挡住了，正常路径不会触发。

        Modified by DeepSeek, 2026-11-20: 补越界静默忽略、不自动扩容，以及内核
        ``at()`` 抛 ``out_of_range`` 的兜底说明。
        """
        index = get_index(index, self.size)
        if index is not None:
            core.vf_set(self.handle, index, value)

    def append(self, value: float) -> "Vector":
        """向 Vector 尾部追加元素。

        Args:
            value (float): 要追加的元素。

        Returns:
            Vector: 当前 Vector 对象（用于链式调用）。

        Note:
            等价于「``size += 1``，再写最后一个元素」，因此会走内核 ``vf_resize``，
            **可能重新分配**缓冲区 —— 追加前取得的 :attr:`pointer` 不要再用。
            要批量追加请用 :meth:`set` / :meth:`read_memory`，避免逐次扩容。

        Modified by DeepSeek, 2026-11-20: 补实现方式（resize + 写末元素）、可能
        重新分配导致旧 ``pointer`` 失效，以及批量场景的替代接口。
        """
        ind = self.size
        self.size += 1
        self[ind] = value
        return self

    def set(self, value: Optional[List[float]] = None):
        """将列表或 NumPy 数组赋值给 Vector。

        Args:
            value (list or np.ndarray, optional): 要赋值的列表或 NumPy 数组。

        Note:
            传 ``np.ndarray`` 走 :meth:`read_numpy`（先按数组长度 resize，再整块
            拷贝；dtype 不是 float64 也能读，``const_f64_ptr`` 内部会用
            ``np.ascontiguousarray`` 转一份 float64 连续副本）。
            其他可 ``len()`` 的序列走逐元素赋值：先把 ``size`` 设成 ``len(value)``
            （内核 ``vf_resize``），再通过 :attr:`pointer` 写入。
            传 ``None`` 是空操作；空序列等价于把长度清成 0。两种分支都可能重新
            分配，旧 :attr:`pointer` 失效。

        Modified by DeepSeek, 2026-11-20: 补 ndarray / 普通序列两条分支的差别、
        dtype 转换、``None`` 为空操作，以及长度变化后指针失效。
        """
        if value is not None:
            if np is not None:
                if isinstance(value, np.ndarray):
                    self.read_numpy(value)
                    return

            self.size = len(value)
            if len(value) > 0:
                p = self.pointer
                assert p is not None
                for i in range(len(value)):
                    p[i] = value[i]

    def fill(self, value: float = 0.0):
        """使用指定值填充 Vector。

        Args:
            value (float, optional): 填充值。默认为 0.0。

        Note:
            纯 Python 循环、通过 :attr:`pointer` 直接写内存，**不走内核**（内核
            没有对应的 ``vf_fill`` 导出）。因此不会改变长度、也不会重新分配，之前
            取得的指针仍然有效。数据量大时逐元素 Python 循环通常比整块操作慢，
            可考虑先 :meth:`to_numpy`、填好后再 :meth:`write_numpy`。

        Modified by DeepSeek, 2026-11-20: 补实现方式（pointer 循环、无内核导出）、
        不改变长度/不重新分配，以及大数据量时的替代做法。
        """
        count = self.size
        if count > 0:
            p = self.pointer
            assert p is not None
            for i in range(count):
                p[i] = value

    def to_list(self) -> List[float]:
        """将 Vector 转换为 Python 列表。

        Returns:
            list: 转换后的 Python 列表。

        Note:
            返回的是**拷贝**（逐元素从 :attr:`pointer` 读出），之后改列表不影响
            Vector，反之亦然。空向量返回 ``[]``。

        Modified by DeepSeek, 2026-11-20: 补"拷贝而非视图"与空向量的返回。
        """
        count = self.size
        if count == 0:
            return []
        p = self.pointer
        assert p is not None
        return [p[i] for i in range(count)]

    core.use(None, 'vf_read', c_void_p, c_void_p)

    def read_memory(self, pointer):
        """从内存地址读取数据。

        Args:
            pointer: 内存地址

        Note:
            支持从 ctypes.POINTER(c_double)、c_void_p、Vector、np.ndarray[float] 或 list[float] 读取数据。
            此函数不会检查指针是否有效，以及指针的长度。请务必确保给定的指针是有效的。

            转换由 :func:`~zmlx.exts._utils.const_f64_ptr` 完成：``None``→NULL、
            ``POINTER(c_double)``、``c_void_p``、带 ``pointer`` 属性的对象（Vector
            等）、``np.ndarray``（``ascontiguousarray`` 转 float64）、``list``。
            内核按**当前** :attr:`size` 拷贝：指针至少要有 ``size`` 个 double 可读，
            多余的不会被读；``size > 0`` 而指针为 NULL 时内核 ``ZML_VERIFY(pData)``
            失败 → ``RuntimeError``。本函数**不改变** ``size`` —— 要按数组长度改长度
            请用 :meth:`read_numpy`。

        Modified by DeepSeek, 2026-11-20: 补支持类型的转换细节、按当前 size 拷贝的
        长度语义、NULL 指针时的内核断言，以及本函数不改长度。
        """
        core.vf_read(self.handle, const_f64_ptr(pointer))

    core.use(None, 'vf_write', c_void_p, c_void_p)

    def write_memory(self, pointer):
        """将数据写入到指定的内存地址。

        Args:
            pointer: 内存地址。

        Note:
            支持将 ctypes.POINTER(c_double)、c_void_p、Vector、np.ndarray[float] 或 list[float] 写入到内存地址。
            此函数不会检查指针是否有效，以及指针的长度。请务必确保给定的指针是有效的。

            转换由 :func:`~zmlx.exts._utils.f64_ptr` 完成，比读取侧更严格：
            ``np.ndarray`` 必须是 **float64 且 C 连续**（否则 ``AssertionError``），
            不接受的类型直接 ``ValueError``/``AssertionError``。内核按当前
            :attr:`size` 写满 ``size`` 个 double，所以目标缓冲区至少要这么大；
            缓冲区不够就是越界写（未定义行为，可能直接崩进程，不会抛异常）。

        Modified by DeepSeek, 2026-11-20: 补 ``f64_ptr`` 的类型要求（float64/C 连续）
        与"目标缓冲区必须够大，否则越界写"的后果。
        """
        core.vf_write(self.handle, f64_ptr(pointer))

    def read_numpy(self, data):
        """从 NumPy 数组读取数据。

        Args:
            data (np.ndarray): 要读取的 NumPy 数组。

        Note:
            等价于「``self.size = len(data)``，再 :meth:`read_memory`」。所以**会
            改变 Vector 的长度**（并可能重新分配），数据是**拷贝**进来的：之后改
            数组不影响 Vector。数组元素个数与 ``size`` 一致，多余/不足都不会发生
            （长度就是按 ``len(data)`` 设的）。
            numpy 不可用时（``np is None``）是空操作。

        Modified by DeepSeek, 2026-11-20: 补"先按数组长度 resize 再整块拷贝"的语义、
        拷贝而非共享，以及无 numpy 时的行为。
        """
        if np is not None:
            self.size = len(data)
            self.read_memory(data)

    def write_numpy(self, data):
        """将数据写入到 NumPy 数组。

        Args:
            data (np.ndarray): 要写入的 NumPy 数组。

        Raises:
            AssertionError: ``data`` 不是 ``np.ndarray``，或 ``len(data) < self.size``
                （数组太短，装不下整个 Vector）。此外
                :func:`~zmlx.exts._utils.f64_ptr` 还要求 dtype 是 ``float64`` 且
                C 连续，否则也会断言失败。

        Note:
            只写前 ``self.size`` 个元素，**不改变** Vector 的长度、不重新分配，也不
            返回任何东西；数据是拷贝过去的（之后改数组不影响 Vector）。
            numpy 不可用时是空操作（此时连断言都不会执行）。

        Modified by DeepSeek, 2026-11-20: 补三条断言/类型要求、只写前 size 个元素、
        不改长度，以及无 numpy 时为空操作。
        """
        if np is not None:
            assert isinstance(data, np.ndarray)
            assert len(data) >= self.size
            self.write_memory(data)

    def to_numpy(self):
        """将 Vector 转换为 NumPy 数组。

        Returns:
            np.ndarray: 转换后的 NumPy 数组。

        Note:
            是**拷贝，不是视图**：先 ``np.zeros(size)``，再由 :meth:`write_numpy`
            把数据整块写进去，dtype 为 ``np.float64``。之后改数组不会影响 Vector，
            反之亦然（要零拷贝请用 :attr:`pointer` + ``np.ctypeslib``）。
            numpy 不可用时返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 明确是拷贝而非视图、dtype、与 Vector 的
        独立性，以及无 numpy 时返回 ``None``。
        """
        if np is not None:
            arr = np.zeros(self.size)
            self.write_numpy(arr)
            return arr
        else:
            return None

    core.use(c_void_p, 'vf_pointer', c_void_p)

    @property
    def pointer(self) -> Any:
        """获取 Vector 首个元素的指针。

        Returns:
            ctypes.POINTER(c_double): 指向首个元素的指针。

        Note:
            内核 ``vf_pointer`` 返回 ``&front()``，空向量返回 ``nullptr``（这里即
            ``None``）。指针不携带长度、也不延长内核对象寿命：
            ① 任何改变 ``size`` 的操作（含 :meth:`append`、:meth:`load`、
            :meth:`set`、:meth:`read_numpy`）都可能让 ``std::vector`` 重新分配，
            使旧指针悬空；② 内核对象释放后指针必然悬空。要一次写入请直接用它做
            循环赋值（如 :meth:`fill` / :meth:`set` 内部那样），不要长期缓存。

        Modified by DeepSeek, 2026-11-20: 补空向量返回 ``None``、指针不带长度/不延长
        寿命，以及"重新分配即失效"的具体操作清单。
        """
        ptr = core.vf_pointer(self.handle)
        if ptr:
            return ctypes.cast(ptr, POINTER(c_double))
        else:
            return None


class IntVector(HasHandle):
    """映射 C++ 类：std::vector<long long>。

    该类用于管理动态整数数组，支持初始化、序列化、元素访问等操作。

    数据布局（C++：``vi_ty = std::vector<zml::llong_ty>``，见
    ``zml/dll/exports/vi.h``）：一维连续缓冲区（内核 ``vi_pointer`` 返回
    ``&front()``），元素是 ``long long``（``zml/type.h`` 的 ``llong_ty``，
    ``static_assert`` 保证 8 字节），Python 侧按 ``c_int64`` 读写。没有维度信息，
    长度用 :attr:`size`；单位/量纲由调用方约定，内核不做转换。

    别名：``Int64Vector`` 就是本类（历史名字，见模块末尾的赋值），没有独立的
    C++ 类型。

    Modified by DeepSeek, 2026-11-20: 补 C++ 头文件/元素宽度/连续布局/单位，以及
    ``Int64Vector`` 只是别名的说明。
    """
    core.use(c_void_p, 'new_vi')
    core.use(None, 'del_vi', c_void_p)

    def __init__(self, value: Optional[List[int]] = None, handle: Optional[c_void_p] = None):
        """初始化 IntVector 对象。

        Args:
            value (list, optional): 用于初始化 IntVector 的列表。
            handle: 已有的句柄。如果提供，则忽略其他参数。
        """
        super().__init__(handle, core.new_vi, core.del_vi)
        if handle is None:
            if value is not None:
                self.set(value)

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(None, 'vi_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将 IntVector 序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.vi_save(self.handle, make_c_char_p(path))

    core.use(None, 'vi_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的 IntVector 数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.vi_load(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'vi_size', c_void_p)

    @property
    def size(self) -> int:
        """获取 IntVector 的大小。

        Returns:
            int: IntVector 的大小。
        """
        return core.vi_size(self.handle)

    core.use(None, 'vi_resize', c_void_p, c_size_t)

    @size.setter
    def size(self, value: int):
        """设置 IntVector 的大小。

        Args:
            value (int): 新的 IntVector 大小。
        """
        core.vi_resize(self.handle, value)

    def __len__(self) -> int:
        """返回 IntVector 的大小。

        Returns:
            int: IntVector 的大小。
        """
        return self.size

    core.use(c_int64, 'vi_get', c_void_p, c_size_t)

    def __getitem__(self, index: int) -> Optional[int]:
        """获取指定索引位置的元素。

        Args:
            index (int): 元素的索引。

        Returns:
            int: 指定索引位置的元素。

        Note:
            如果索引越界，则返回 None。
        """
        idx_ = get_index(index, self.size)
        if idx_ is not None:
            return core.vi_get(self.handle, idx_)
        else:
            return None

    core.use(None, 'vi_set',
             c_void_p, c_size_t, c_int64)

    def __setitem__(self, index: int, value: int):
        """设置指定索引位置的元素。

        Args:
            index (int): 元素的索引。
            value (int): 要设置的值。

        Note:
            如果索引越界，则设置失败。
        """
        idx_ = get_index(index, self.size)
        if idx_ is not None:
            core.vi_set(self.handle, idx_, value)

    def append(self, value: int):
        """向 IntVector 尾部追加元素。

        Args:
            value (int): 要追加的元素。

        Returns:
            None: 与 :meth:`Vector.append` 不同，这里**不返回** self。

        Note:
            等于「``size += 1``，再写最后一个元素」：会走内核 ``vi_resize``，可能
            重新分配，之前取得的 :attr:`pointer` 随即失效。

        Modified by DeepSeek, 2026-11-20: 补返回值为 None（无链式调用）、resize 与
        指针失效。
        """
        key = self.size
        self.size += 1
        self[key] = value

    def set(self, value: List[int]):
        """将列表赋值给 IntVector。

        Args:
            value (list): 要赋值的列表。

        Note:
            先把 ``size`` 设成 ``len(value)``（内核 ``vi_resize``，新元素为 0），再
            通过 :attr:`pointer` 逐元素写入 —— 全程**不做范围检查**，也不经过
            ``vi_set``。空列表等价于清空。

        Modified by DeepSeek, 2026-11-20: 补"先 resize 再经 pointer 写入"、无范围
        检查，以及空列表的清空语义。
        """
        count = len(value)
        self.size = count
        p = self.pointer
        for i in range(count):
            p[i] = value[i]

    def to_list(self) -> List[int]:
        """将 IntVector 转换为 Python 列表。

        Returns:
            list: 转换后的 Python 列表。
        """
        count = self.size
        if count > 0:
            p = self.pointer
            return [p[i] for i in range(count)]
        else:
            return []

    core.use(c_void_p, 'vi_pointer', c_void_p)

    @property
    def pointer(self) -> Any:
        """获取 IntVector 首个元素的指针。

        Returns:
            ctypes.POINTER(c_int64): 指向首个元素的指针。

        Note:
            如果 IntVector 为空，则返回 None。

            指针指向内核 ``std::vector<long long>`` 的 ``&front()``，不带长度、不延长
            内核对象寿命；只要 ``size`` 改变（resize / :meth:`append` /
            :meth:`set` / :meth:`load`）就可能重新分配而失效。

        Modified by DeepSeek, 2026-11-20: 补指针指向的内核类型与"长度变化即失效"。
        """
        ptr = core.vi_pointer(self.handle)
        if ptr:
            return ctypes.cast(ptr, POINTER(c_int64))
        else:
            return None


# Int64Vector 是 IntVector 的历史别名：C++ 侧只有 std::vector<long long>
# 一种类型（zml/dll/exports/vi.h 的 vi_ty），保留别名只为兼容既有代码。
Int64Vector = IntVector


class UintVector(HasHandle):
    """映射 C++ 类：std::vector<std::size_t>。

    该类用于管理动态无符号整数数组，支持初始化、序列化、元素访问等操作。

    数据布局（C++：``vui_ty = std::vector<std::size_t>``，见
    ``zml/dll/exports/vui.h``）：一维连续缓冲区（内核 ``vui_pointer`` 返回
    ``&front()``），元素是 **64 位无符号**整数（``zml/type.h`` 用
    ``static_assert`` 要求 ``sizeof(std::size_t) == 8``），Python 侧按 ``c_size_t``
    读写。常见用途是存序号/索引（如网格的 cell / face 编号），不是物理量。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型与头文件、64 位无符号与连续布局、
    常见用途（存索引而非物理量）。
    """
    core.use(c_void_p, 'new_vui')
    core.use(None, 'del_vui', c_void_p)

    def __init__(self, value: Optional[List[int]] = None, handle: Optional[c_void_p] = None):
        """初始化 UintVector 对象。

        Args:
            value (list, optional): 用于初始化 UintVector 的列表。
            handle: 已有的句柄。如果提供，则忽略其他参数。
        """
        super().__init__(handle, core.new_vui, core.del_vui)
        if handle is None:
            if value is not None:
                self.set(value)

    def __repr__(self) -> str:
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(None, 'vui_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将 UintVector 序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.vui_save(self.handle, make_c_char_p(path))

    core.use(None, 'vui_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的 UintVector 数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.vui_load(self.handle, make_c_char_p(path))

    core.use(None, 'vui_print', c_void_p, c_char_p)

    def print_file(self, path: str):
        """将 UintVector 内容打印到文件中。

        Args:
            path (str): 打印文件的路径。

        Note:
            必须使用纯英文路径。

            这是**纯文本**输出，不是序列化：内核 ``vui_print`` 每个元素写一行
            （``fout << elem << "\\n"``），只能看、不能用来 ``load`` 回 UintVector
            （要可读回请用 :meth:`save`）。它用的是 ``std::ofstream`` 直接按窄字符
            路径打开（不像 :meth:`save` 走 ``boost::nowide``），所以上面的"纯英文
            路径"限制来自这里；打开失败会被 ``ZML_VERIFY(fout)`` 拦下，表现为
            ``RuntimeError``。本函数也不会像 :meth:`save` 那样自动建父目录。

        Modified by DeepSeek, 2026-11-20: 补"纯文本、每元素一行、不能 load 回来"，
        以及走 ``std::ofstream``（非 nowide）、失败为 ``RuntimeError``、不建父目录。
        """
        if isinstance(path, str):
            core.vui_print(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'vui_size', c_void_p)

    @property
    def size(self) -> int:
        """获取 UintVector 的大小。

        Returns:
            int: UintVector 的大小。
        """
        return core.vui_size(self.handle)

    core.use(None, 'vui_resize', c_void_p, c_size_t)

    @size.setter
    def size(self, value: int):
        """设置 UintVector 的大小。

        Args:
            value (int): 新的 UintVector 大小。
        """
        core.vui_resize(self.handle, value)

    def __len__(self) -> int:
        """返回 UintVector 的大小。

        Returns:
            int: UintVector 的大小。
        """
        return self.size

    core.use(c_size_t, 'vui_get', c_void_p, c_size_t)

    def __getitem__(self, index: int) -> Optional[int]:
        """获取指定索引位置的元素。

        Args:
            index (int): 元素的索引。

        Returns:
            int: 指定索引位置的元素。

        Note:
            如果索引越界，则返回 None。
        """
        idx_ = get_index(index, self.size)
        if idx_ is not None:
            return core.vui_get(self.handle, idx_)
        else:
            return None

    core.use(None, 'vui_set',
             c_void_p, c_size_t, c_size_t)

    def __setitem__(self, index: int, value: int):
        """设置指定索引位置的元素。

        Args:
            index (int): 元素的索引。
            value (int): 要设置的值。

        Note:
            如果索引越界，则设置失败。
        """
        idx_ = get_index(index, self.size)
        if idx_ is not None:
            core.vui_set(self.handle, idx_, value)

    def append(self, value: int):
        """向 UintVector 尾部追加元素。

        Args:
            value (int): 要追加的元素。

        Returns:
            None: 不返回 self（与 :meth:`Vector.append` 不同）。

        Note:
            等价于「``size += 1``，再写最后一个元素」，会走内核 ``vui_resize``、可能
            重新分配，旧 :attr:`pointer` 随即失效；``value`` 必须非负，负数同样会被
            ``c_size_t`` 回绕成极大值。

        Modified by DeepSeek, 2026-11-20: 补返回值为 None、resize 与指针失效、负数
        回绕。
        """
        key = self.size
        self.size += 1
        self[key] = value

    def set(self, value: List[int]):
        """将列表赋值给 UintVector。 todo: 使用ptr接口效率更高

        Args:
            value (list): 要赋值的列表。

        Note:
            先把 ``size`` 设成 ``len(value)``（内核 ``vui_resize``），再通过
            :attr:`pointer` 逐元素写入，不做范围检查。元素是 ``std::size_t``，
            **负值会被 ctypes 回绕成极大的正数**（``c_size_t(-1)`` →
            ``18446744073709551615``），所以传负数是静默错误，不会报错。
            空列表等价于清空。

        Modified by DeepSeek, 2026-11-20: 补写入路径、无范围检查，以及"负值被
        ``c_size_t`` 回绕成极大正数"这个静默错误。
        """
        count = len(value)
        self.size = count
        if count > 0:
            p = self.pointer
            for i in range(count):
                p[i] = value[i]

    def to_list(self) -> List[int]:
        """将 UintVector 转换为 Python 列表。  todo: 使用ptr接口效率更高

        Returns:
            list: 转换后的 Python 列表。
        """
        count = self.size
        if count > 0:
            p = self.pointer
            return [p[i] for i in range(count)]
        else:
            return []

    core.use(c_void_p, 'vui_pointer', c_void_p)

    @property
    def pointer(self) -> Any:
        """获取 UintVector 首个元素的指针。

        Returns:
            ctypes.POINTER(c_size_t): 指向首个元素的指针。

        Note:
            如果 UintVector 为空，则返回 None。

            指针指向内核 ``std::vector<std::size_t>`` 的 ``&front()``，不带长度、
            不延长内核对象寿命；``size`` 改变（resize / :meth:`append` /
            :meth:`set` / :meth:`load`）后可能重新分配而失效。

        Modified by DeepSeek, 2026-11-20: 补指针指向的内核类型与"长度变化即失效"。
        """
        ptr = core.vui_pointer(self.handle)
        if ptr:
            return ctypes.cast(ptr, POINTER(c_size_t))
        else:
            return None


class StrVector(HasHandle):
    """映射 C++ 类：std::vector<std::string>。

    该类用于管理动态字符串数组，支持初始化、元素访问等操作。

    数据布局（C++：``vs_ty = std::vector<std::string>``，见
    ``zml/dll/exports/vs.h``）：一维数组，元素是 ``std::string``（各自持有堆内存，
    不是连续字符块）。:attr:`size` 是**字符串个数**，不是字符数；单个字符串的长度
    见 :attr:`zmlx.exts._str.String.size`（那是 UTF-8 字节数）。
    字符串内容按 UTF-8 字节存储（Python 侧 ``make_c_char_p`` 用 UTF-8 编码）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型与头文件、元素是独立 ``std::string``
    （非连续字符块）、长度语义（个数 vs 字节数）与 UTF-8 编码。
    """
    core.use(c_void_p, 'new_vs')
    core.use(None, 'del_vs', c_void_p)

    def __init__(self, handle=None):
        """初始化 StrVector 对象。

        Args:
            handle: 已有的句柄。如果提供，则使用给定的句柄初始化对象。
        """
        super().__init__(handle, core.new_vs, core.del_vs)

    def __repr__(self):
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(c_size_t, 'vs_size', c_void_p)

    @property
    def size(self):
        """获取 StrVector 的大小。

        Returns:
            int: StrVector 的大小。
        """
        return core.vs_size(self.handle)

    core.use(None, 'vs_resize', c_void_p, c_size_t)

    @size.setter
    def size(self, value):
        """设置 StrVector 的大小。

        Args:
            value (int): 新的 StrVector 大小。
        """
        core.vs_resize(self.handle, value)

    def __len__(self):
        """返回 StrVector 的大小。

        Returns:
            int: StrVector 的大小。
        """
        return self.size

    core.use(c_void_p, 'vs_get',
             c_void_p, c_size_t)

    def get(self, index):
        """
        获取指定索引的字符串；索引越界时返回 None。

        Args:
            index: 整数索引（负数按从末尾数）。

        Returns:
            str 或 None

        Note:
            返回值其实是 ``String`` 包装对象（不是 ``str``），它包住内核
            ``std::vector<std::string>`` 里那个元素的地址（``vs_get`` 返回
            ``&vector::at(idx)``），**不拷贝、也不持有所有权**。因此：

            - ``vs_resize`` / :meth:`set` 之后再使用这个 ``String`` 就是悬空访问；
            - ``__getitem__`` 会立刻 ``to_str()`` 拷成 Python ``str``，所以在
              下标访问路径上看不到这个问题。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），并说明返回的是指向
        内核元素的 ``String`` 视图（未拷贝、无所有权）及其失效条件。
        """
        index = get_index(index, self.size)
        if index is not None:
            handle = core.vs_get(self.handle, index)
            return String(handle=handle)
        else:
            return None

    def __getitem__(self, index):
        """获取指定索引位置的字符串。

        Args:
            index (int): 元素的索引。

        Returns:
            str: 指定索引位置的字符串。

        Note:
            如果索引越界，则返回 None。
        """
        s = self.get(index)
        if s is not None:
            return s.to_str()
        else:
            return None

    def __setitem__(self, index, value):
        """设置指定索引位置的字符串。

        Args:
            index (int): 元素的索引。
            value (str): 要设置的字符串。

        Note:
            如果索引越界，则设置失败。

            实现上不新建元素：先取该下标的 ``String`` 视图，再 ``assign``（内核
            ``str_assign``，即整个 ``std::string`` 赋值），所以是**原地替换**内容，
            ``size``（字符串个数）不变、也不会重新分配 vector。``value`` 会被
            ``make_c_char_p`` 编成 UTF-8 字节；含 ``\\0`` 的字符串会被截断（C 字符串
            语义）。要整体替换请用 :meth:`set`。

        Modified by DeepSeek, 2026-11-20: 补"原地 assign、不改 size、不重分配"、
        UTF-8 编码与 C 字符串截断，以及整体替换用 ``set``。
        """
        s = self.get(index)
        if s is not None:
            s.assign(value)

    def set(self, value):
        """将列表赋值给 StrVector。

        Args:
            value (list): 要赋值的字符串列表。

        Note:
            先把 ``size`` 设成 ``len(value)``（内核 ``vs_resize``：新增元素是**空
            字符串**，缩短会丢掉尾部元素），再逐个 :meth:`__setitem__` 原地赋值。
            所以元素个数跟着列表走；``size`` 变化可能重新分配，之前
            :meth:`get` 拿到的 ``String`` 视图随即悬空。

        Modified by DeepSeek, 2026-11-20: 补"先 resize 再逐个原地赋值"、新增元素为
        空串，以及旧视图失效。
        """
        count = len(value)
        self.size = count
        for i in range(count):
            self[i] = value[i]

    def to_list(self):
        """将 StrVector 转换为 Python 列表。

        Returns:
            list: 转换后的 Python 列表。

        Note:
            返回的是**拷贝**（逐个 ``String.to_str()``），之后改列表不影响内核数据。
            字符串按 UTF-8 解码；空 StrVector 返回 ``[]``。

        Modified by DeepSeek, 2026-11-20: 补"拷贝而非视图"与 UTF-8 解码。
        """
        return [self[i] for i in range(len(self))]


class PtrVector(HasHandle):
    """映射 C++ 类：std::vector<void*>。

    该类用于管理动态指针数组，支持初始化、元素访问等操作。注意：PtrVector 仅存储句柄（handle），
    不保有数据，因此需要确保原始对象在使用期间不被销毁，否则可能导致内核读取时出现致命错误。

    Attributes:
        size: 指针数组的大小。

    数据布局（C++：``vp_ty = std::vector<void*>``，见 ``zml/dll/exports/vp.h``）：
    一维的**不透明指针**数组；resize 时新增槽位被填成 ``nullptr``（``vp_resize``
    传了第二个实参）。内核只搬指针、不 ``delete`` 被指向的对象 —— 生命周期完全由
    Python 侧或别的内核对象负责，这就是上面"原始对象不能被销毁"的原因。
    Python 里常用 :meth:`from_objects` 批量取 ``HasHandle`` 的 ``handle``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型与头文件、resize 填空指针、内核
    不接管被指向对象的所有权，以及 ``from_objects`` 的用途。
    """
    core.use(c_void_p, 'new_vp')
    core.use(None, 'del_vp', c_void_p)

    def __init__(self, value=None, handle=None):
        """初始化 PtrVector 对象。

        Args:
            value (list, optional): 用于初始化指针数组的句柄列表。
            handle: 已有的句柄。如果提供，则使用给定的句柄初始化对象。
        """
        super().__init__(handle, core.new_vp, core.del_vp)
        if handle is None:
            if value is not None:
                self.set(value)

    def __repr__(self):
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(c_size_t, 'vp_size', c_void_p)

    @property
    def size(self):
        """获取指针数组的大小。

        Returns:
            int: 指针数组的大小。
        """
        return core.vp_size(self.handle)

    core.use(None, 'vp_resize',
             c_void_p, c_size_t)

    @size.setter
    def size(self, value):
        """设置指针数组的大小，并使用 nullptr 填充新元素。

        Args:
            value (int): 新的指针数组大小。
        """
        core.vp_resize(self.handle, value)

    def __len__(self):
        """返回指针数组的大小。

        Returns:
            int: 指针数组的大小。
        """
        return self.size

    core.use(c_void_p, 'vp_get',
             c_void_p, c_size_t)

    def __getitem__(self, index):
        """获取指定索引位置的句柄。

        Args:
            index (int): 元素的索引。

        Returns:
            c_void_p: 指定索引位置的句柄。

        Note:
            如果索引越界，则返回 None。
        """
        index = get_index(index, self.size)
        if index is not None:
            return core.vp_get(self.handle, index)
        return None

    core.use(None, 'vp_set',
             c_void_p, c_size_t, c_void_p)

    def __setitem__(self, index, value):
        """设置指定索引位置的句柄。

        Args:
            index (int): 元素的索引。
            value (c_void_p): 要设置的句柄。

        Note:
            如果索引越界，则设置失败。
        """
        index = get_index(index, self.size)
        if index is not None:
            core.vp_set(self.handle, index, value)

    def set(self, value):
        """将句柄列表赋值给指针数组。

        Args:
            value (list): 要赋值的句柄列表。
        """
        self.size = len(value)
        for i in range(len(value)):
            self[i] = value[i]

    def to_list(self):
        """将指针数组转换为 Python 列表。

        Returns:
            list: 转换后的 Python 列表。
        """
        elements = []
        for i in range(len(self)):
            elements.append(self[i])
        return elements

    def get_object(self, index, rtype):
        """将指定索引位置的句柄转换为 HasHandle 对象。

        Args:
            index (int): 元素的索引。
            rtype (type): 目标对象的类型（必须是 HasHandle 的子类）。

        Returns:
            HasHandle: 转换后的对象。

        Note:
            如果索引越界或句柄无效，则返回 None。

            返回的是 ``rtype(handle=handle)`` —— 一个**借用**该句柄的包装对象，
            它不拥有内存（``HasHandle`` 在 ``handle`` 非空时把 ``__release`` 置空），
            所以不会 ``delete`` 内核数据；但也意味着**包装对象析构不会释放**该指针。
            边界检查只写了 ``index < len(self)``（没做 ``get_index`` 归一化），负数
            能通过这一步，随后由 ``__getitem__`` 里的 ``get_index`` 归一化。

        Modified by DeepSeek, 2026-11-20: 补"借用句柄、不释放"的语义，以及负索引在
        边界检查里的实际行为。
        """
        if index < len(self) and rtype is not None:
            handle = self[index]
            if handle:
                return rtype(handle=handle)
        return None

    def append(self, handle):
        """向指针数组尾部追加句柄。

        Args:
            handle (c_void_p): 要追加的句柄。

        Returns:
            PtrVector: 当前 PtrVector 对象（用于链式调用）。
        """
        ind = self.size
        self.size += 1
        self[ind] = handle
        return self

    @staticmethod
    def from_objects(objects):
        """从给定的对象列表中构建 PtrVector。

        Args:
            objects (list): 对象列表，对象必须是 HasHandle 类型。

        Returns:
            PtrVector: 构建的 PtrVector 对象。

        Note:
            只把每个对象的 ``.handle`` 拷进新数组（``PtrVector(value=[...])``），
            **不保留对 ``objects`` 的引用**；返回对象本身也不持有它们。所以调用方
            必须自己保证这些对象活到内核用完为止（例如把它们挂在同一个模型上，
            或保存在局部变量里）。

        Modified by DeepSeek, 2026-11-20: 补"只拷 handle、不留引用，生命周期由调用方
        负责"。
        """
        return PtrVector(value=[o.handle for o in objects])
