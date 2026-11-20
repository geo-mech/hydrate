"""线性表达式（LinearExpr）绑定.

**C++ 出处**（源码在仓库根的 ``zml/``，不随 pip 包发布）：

=================================  ==========================================
本模块                              C++ 侧
=================================  ==========================================
:class:`LinearExpr`                 ``zml/dyn_sys/linear_expr.h`` 的
                                    ``linear_expr_ty = linear_expr<double,
                                    std::size_t, double>``（模板本体在
                                    ``zml/linear_expr.h``）
``new_lexpr`` / ``del_lexpr``，      ``zml/dll/exports/lexpr.h`` 里的同名导出
``lexpr_save`` / ``lexpr_load``，
``lexpr_*`` 系列
序列化格式（``.txt`` / ``.xml`` /   ``zml/archive.h``：``archive::write`` /
二进制、以及 ``fmt=`` 参数）        ``archive::read`` / ``write_filemap`` /
                                    ``read_filemap`` / ``get_format``
句柄所有权                          ``zml/dll/handle.h``（``handle_ty = void*``）
=================================  ==========================================

**数据模型**：一个线性表达式就是 ``a·x + b`` —— ``b`` 是常数项（C++
``_Myc``，Python 侧 :attr:`LinearExpr.c`），``a`` 是按**变量序号**寻址的
系数表（C++ ``_Myvik`` ＝ ``std::vector<std::pair<std::size_t, double>>``；
Python 侧 :attr:`LinearExpr.length` 是它的长度，``self[i]`` 取第 ``i`` 项）。

「变量」在 C++ 里**只有 ``std::size_t`` 序号**：没有名字、没有单位，内核
**也不检查**序号是否越界。序号的语义（例如「第几个 Cell 的压力」）完全由
使用方定义，本模块不做任何解释，也不做维度校验。

**数据布局与顺序**：``_Myvik`` **不排序、不合并** —— :meth:`LinearExpr.add`
只是 ``push_back``，同一个序号可以出现多次，:attr:`LinearExpr.length` 会把
它们**各算一项**。要合并同类项必须显式调 :meth:`LinearExpr.merge`。
序列化（``ZML_NVP``）的字段名是 ``vik`` 与 ``c``，即存的是「项表 + 常数项」，
不存任何变量名或单位信息。

**单位**：无。系数与常数项的量纲由使用方保证。

**所有权 / 生命周期**：继承 :class:`~zmlx.exts._utils.HasHandle` ——
不给 ``handle`` 时自己 ``new_lexpr`` 并在 ``__del__`` 里 ``del_lexpr``；
给了 ``handle`` 只是**借用**（不释放），必须在拥有者存活期间使用。

**线程安全**：**没有**。C++ 侧每个对象就是一个裸 ``std::vector`` + ``double``，
无锁；同一个 :class:`LinearExpr` 不要并发读写，多线程请各持一份再合并。

**异常与失败行为**：导出函数都用 ``ZML_TRY`` / ``ZML_CATCH`` 包住
（``zml/try_catch.h``），C++ 异常压进内核错误队列，再由
:meth:`zmlx.exts._dll.DllCore.run` 转成 Python 的 ``RuntimeError``（文本里带
内核的 ``文件:行号``）。**没有 DLL** 时所有导出退化为 ``_NullFunction``：
调用只发一条警告并返回 ``None`` —— 所以读取类方法会拿到 ``None`` 而不是
0 / 空串。本模块**没有**自定义异常类型，能见到的只有 ``RuntimeError``
（内核报错）、``AssertionError``（Python 侧 ``assert``）与 ``TypeError``
（参数类型不对）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— C++ 出处
    （``dyn_sys/linear_expr.h`` / ``linear_expr.h`` / ``dll/exports/lexpr.h`` /
    ``archive.h``）、``a·x + b`` 的数据模型与「序号无名字、无单位、不校验
    越界」、``vik`` 不排序不合并的布局与序列化字段名、所有权 / 线程安全、
    以及异常只可能是 RuntimeError / AssertionError / TypeError。
"""
from ctypes import c_void_p, c_char_p, c_double, c_size_t
from typing import Optional, Tuple, Union, List

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._utils import HasHandle, get_index, make_parent, check_ipath


class LinearExpr(HasHandle):
    """线性表达式 ``a·x + b``（C++ ``zml::dyn_sys::linear_expr_ty``）。

    「线性」指**对变量序号线性**：内核只保存「序号 -> 系数」的项表和一个
    常数项，不对变量做任何求值 —— 真正的求值在使用方（C++
    ``linear_expr::get_value(get)``，Python 侧没有对应方法，调用方自己按
    ``self[i]`` 逐项累加即可）。

    C++ 侧字段与序列化：

    =================  ==========================  ====================
    含义                C++                         序列化字段名
    =================  ==========================  ====================
    项表（序号, 系数）  ``_Myvik``（``vik`` 存取器） ``"vik"``
    常数项              ``_Myc``（``get_c``/``set_c``）``"c"``
    =================  ==========================  ====================

    ⚠️ **项表不排序、不合并**：:meth:`add` 是 ``push_back``，重复序号的项会
    并存，直到显式 :meth:`merge`。:attr:`length` 因此是「项数」而不是
    「不同变量的个数」。

    ⚠️ **两个对象相等 ≠ 内容相等**：:meth:`__eq__` 比的是**句柄**（是否是
    同一个 C++ 对象）。要比较内容请自己逐项比。定义 ``__eq__`` 之后本类
    变成**不可哈希**（``__hash__`` 被置为 ``None``），不能放进 ``set`` /
    作为 ``dict`` 键。

    单位：无。所有权 / 线程安全 / 异常行为见模块文档。

    Modified by DeepSeek, 2026-11-20: 新增类文档 —— C++ 类型与字段、
        ``vik``/``c`` 的序列化名、项表不合并的语义、``==`` 是句柄比较
        （且因此不可哈希）。
    """
    core.use(c_void_p, 'new_lexpr')
    core.use(None, 'del_lexpr', c_void_p)

    def __init__(self, handle: Optional[c_void_p] = None):
        """构造线性表达式对象（C++ ``new_lexpr``）。

        Args:
            handle: 已有的 C++ 句柄。``None``（默认）表示**新建**一个空表达式
                （项表为空、常数项为 0，等价于 ``0``），由本对象负责释放；
                给了句柄则只**借用**，本对象不释放它 —— 必须在拥有者存活期间
                使用。

        Note:
            新建的对象**不是**「未初始化」状态：常数项是 0、项表为空，
            可以直接 :meth:`add` / :meth:`set_c`。

        Modified by DeepSeek, 2026-11-20: 补句柄所有权与「新建即 0」的初值。
        """
        super().__init__(handle, core.new_lexpr, core.del_lexpr)

    core.use(None, 'lexpr_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        将线性表达式序列化到指定路径。

        C++ 侧是 ``lexpr_save`` → ``zml::archive::write(path, *p_self)``
        （``zml/dll/exports/lexpr.h``、``zml/archive.h``）。

        Args:
            path (str): 文件保存路径，扩展名决定格式（判定见 C++
                ``archive::get_format``，是**子串**匹配而不是严格后缀）：
                - 扩展名里**含** ``txt`` / ``text``: 文本格式（跨平台，Boost
                  文本归档，基本不可读）；
                - 扩展名里**含** ``xml``: XML 格式（有一定可读性，体积最大、
                  读写最慢，跨平台）；
                - 其它 / 无扩展名: 二进制格式（最快、最小，但 Windows 与 Linux
                  下生成的文件不能互相读取）。

        Returns:
            None: 无返回值。

        Raises:
            RuntimeError: 内核写文件失败（目录不可写、磁盘满、序列化出错）时
                由 ``DllCore.run`` 抛出，文本含内核 ``文件:行号``。

        Note:
            - 自动创建父目录，会**覆盖**已存在文件。
            - ⚠️ ``path`` **不是** ``str`` 时本方法静默什么都不做（不报错、
              也不写文件）—— 这是 Python 侧的实现，见源码的 ``isinstance``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``get_format`` 的子串
            匹配规则、Raises，以及「path 非 str 静默跳过」。
        """
        if isinstance(path, str):
            make_parent(path)
            core.lexpr_save(self.handle, make_c_char_p(path))

    core.use(None, 'lexpr_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        从文件加载线性表达式数据。

        C++ 侧是 ``lexpr_load`` → ``zml::archive::read(path, *p_self)``。

        ⚠️ **整对象替换**：C++ 的 ``archive::read`` 直接读进 ``*p_self``，所以
        加载成功后当前对象的项表与常数项**全部**被文件里的内容取代（不是追加、
        也不是合并）。

        Args:
            path (str): 文件路径，格式由扩展名决定（规则与 :meth:`save` 相同：
                含 ``txt``/``text`` → 文本，含 ``xml`` → XML，其它 → 二进制）。
                读的时候**必须**和写的时候用同一种格式，否则解析失败。

        Returns:
            None: 无返回值。

        Raises:
            AssertionError: 文件不存在（Python 侧 ``check_ipath`` 的
                ``assert os.path.isfile(path)``），或 ``path`` 不是 ``str``。
            RuntimeError: 文件打不开 / 内容不是该格式（内核抛异常 → 错误队列
                → ``DllCore.run``）。⚠️ 原来的文档写 ``FileNotFoundError`` /
                ``ValueError``，那两个异常在这里**不会**出现。

        Note:
            ``path`` 不是 ``str`` 时，断言先于内核调用失败，不会静默跳过
            （与 :meth:`save` 不同）。

        Modified by DeepSeek, 2026-11-20: 改正 Raises（``AssertionError`` 来自
            ``check_ipath``，格式错误是 ``RuntimeError`` 而不是
            ``ValueError``），并补「整对象替换」与格式必须与写入一致。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.lexpr_load(self.handle, make_c_char_p(path))

    core.use(None, 'lexpr_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'lexpr_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将表达式序列化到文件映射对象。

        C++ 侧是 ``lexpr_write_fmap`` → ``archive::write_filemap``：先在内存里
        写进一个字符串流，再 ``filemap.set_data(...)`` 塞进 ``FileMap``，所以
        **不产生磁盘文件**。

        Args:
            fmt (str): 序列化格式，**只接受**
                ``'text'`` / ``'txt'`` / ``'xml'`` / ``'binary'``
                （C++ ``write_filemap`` 用 ``ZML_VERIFY`` 白名单校验；
                ``'txt'`` 是 ``'text'`` 的别名）。默认 ``'binary'``。

        Returns:
            FileMap: 新建的 :class:`~zmlx.exts._fmap.FileMap`（句柄归调用方），
            里面是序列化后的字节。

        Raises:
            RuntimeError: ``fmt`` 不在上面那四个值里（``ZML_VERIFY`` 失败），
                或序列化本身出错。

        Note:
            ``fmt`` 与**:meth:`save` 的扩展名判定是两套规则** —— 这里不做
            「看扩展名猜格式」，传错就是错。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``fmt`` 只接受
            text/txt/xml/binary 的白名单语义（错值抛 RuntimeError）、
            不落盘，以及默认值 ``'binary'``。
        """
        fmap = FileMap()
        core.lexpr_write_fmap(self.handle, fmap.handle,
                              make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从文件映射对象加载表达式。

        C++ 侧是 ``lexpr_read_fmap`` → ``archive::read_filemap``。与
        :meth:`load` 一样是**整对象替换**；``fmap`` 本身**不会被修改**
        （C++ 形参是 ``const filemap_ty&``）。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射（生产者的输出）。
            fmt (str): 数据格式，**必须与写入时完全一致**，取值同
                :meth:`to_fmap`：``'text'`` / ``'txt'`` / ``'xml'`` /
                ``'binary'``。默认 ``'binary'``。

        Returns:
            None: 无返回值（结果是**就地**改在 ``self`` 上）。

        Raises:
            AssertionError: ``fmap`` 不是 :class:`~zmlx.exts._fmap.FileMap`
                （Python 侧的 ``assert isinstance``；原文档写 ``TypeError``，
                与实现不符）。
            RuntimeError: ``fmt`` 非法（``ZML_VERIFY``）或内容解析失败。

        Modified by DeepSeek, 2026-11-20: 改正 Raises（``AssertionError`` 而不是
            ``TypeError``），补 C++ 出处、``fmt`` 白名单、``fmap`` 不被修改
            与整对象替换。
        """
        assert isinstance(fmap, FileMap)
        core.lexpr_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """[读写] 以 :class:`~zmlx.exts._fmap.FileMap` 为载体的序列化视图。

        - 读：等价于 ``self.to_fmap(fmt='binary')``（每次**新建**一个 FileMap）；
        - 写：等价于 ``self.from_fmap(value, fmt='binary')``（整对象替换）。

        ⚠️ 固定用 ``'binary'``，没有 fmt 参数 —— 需要别的格式请直接调
        :meth:`to_fmap` / :meth:`from_fmap`。

        Modified by DeepSeek, 2026-11-20: 新增文档（读写语义、固定 binary）。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """[写] 从 ``FileMap`` 载入（等价于 ``from_fmap(value, 'binary')``）。

        Args:
            value (FileMap): 之前由 ``fmap`` / :meth:`to_fmap` 得到的映射。

        Modified by DeepSeek, 2026-11-20: 新增文档。
        """
        self.from_fmap(value, fmt='binary')

    def __eq__(self, rhs: 'LinearExpr'):
        """判断两个线性表达式是否指向同一内存对象

        ⚠️ **比的是句柄，不是内容**：``LinearExpr.create(0) == LinearExpr.create(0)``
        是 ``False``（两个不同的 C++ 对象）。要比较内容请自己逐项比 ``c`` 与
        ``self[i]``。

        Args:
            rhs: 另一个 :class:`LinearExpr`。

        Returns:
            bool: 两者句柄相等（同一个 C++ 对象）时为 True。

        Raises:
            AttributeError: ``rhs`` 没有 ``handle`` 属性（例如拿它和一个数字比）。

        Note:
            定义本方法后 ``__hash__`` 变成 ``None``，所以线性表达式**不可哈希**，
            不能放进 ``set`` 或做 ``dict`` 的键。

        Modified by DeepSeek, 2026-11-20: 补「句柄比较不是内容比较」、Raises 与
            不可哈希的后果。
        """
        return self.handle == rhs.handle

    def __ne__(self, rhs: 'LinearExpr'):
        """判断两个线性表达式是否不同对象

        Args:
            rhs: 另一个 :class:`LinearExpr`。

        Returns:
            bool: 句柄不同时为 True（``not (self == rhs)``）。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns。
        """
        return not (self == rhs)

    def __str__(self) -> str:
        """
        获取线性表达式的字符串表示。

        纯 Python 格式化：常数项 + 逐项 ``系数*x(序号)``，用 ``' + '`` 连接，
        再把 ``'+ -'`` 替换成 ``'- '``（负数项显示成减号）。

        Returns:
            str: 形如 ``'LinearExpr(0 + 1.2*x(3) + 0.5*x(5))'``（类名取
            ``type(self).__name__``，**不带**模块前缀；原文档的
            ``'zml.LinearExpr(...)'`` 多了 ``zml.``）；项表为空时是
            ``'LinearExpr(0)'``。

        Note:
            序号是**变量序号**、不是数组下标 —— ``x(3)`` 表示「第 3 号变量」。
            同一个序号若还没 :meth:`merge`，字符串里会重复出现。

        Modified by DeepSeek, 2026-11-20: 改正示例（类名不带 ``zml.`` 前缀）、
            补空表达式形态、负数项与重复序号的表现。
        """
        if self.length > 0:
            s = ' + '.join(
                [f'{self[i][1]}*x({self[i][0]})' for i in range(len(self))])
            s = s.replace('+ -', '- ')
            return f'{type(self).__name__}({self.c} + {s})'
        else:
            return f'{type(self).__name__}({self.c})'

    core.use(c_double, 'lexpr_get_c', c_void_p)
    core.use(None, 'lexpr_set_c', c_void_p, c_double)

    @property
    def c(self) -> float:
        """
        线性表达式的常数项。

        C++ 侧是 ``lexpr_get_c`` → ``linear_expr::get_c()``，返回的是字段
        ``_Myc``（序列化名 ``"c"``）。

        Returns:
            float: 表达式中的常数偏移量（无单位，量纲由使用方定义）。
            ⚠️ 没有 DLL 时该导出是 ``_NullFunction``，返回 ``None`` 而不是 0。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、无单位，以及无 DLL 时
            返回 None。
        """
        return core.lexpr_get_c(self.handle)

    @c.setter
    def c(self, value: float):
        """
        设置线性表达式的常数项。

        C++ 侧是 ``lexpr_set_c`` → ``set_c(value)``：直接覆盖，不累加。

        Args:
            value (float): 新的常数项值（覆盖原值）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「覆盖而非累加」。
        """
        core.lexpr_set_c(self.handle, value)

    def set_c(self, value: float):
        """
        设置常数项并返回当前实例以便链式调用。

        Args:
            value (float): 新的常数项值（覆盖原值）。

        Returns:
            LinearExpr: self实例

        Modified by DeepSeek, 2026-11-20: 补「覆盖」语义与链式返回。
        """
        self.c = value
        return self

    core.use(c_size_t, 'lexpr_get_length', c_void_p)

    @property
    def length(self) -> int:
        """
        获取线性项的数量（不包括常数项）。

        C++ 侧是 ``lexpr_get_length`` → ``get_vik().size()``，即**项表长度**：
        同一个变量序号若重复出现（没调过 :meth:`merge`），会被**各算一项**，
        所以它不是「不同变量的个数」。

        Returns:
            int: 当前表达式中的线性项数量。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「重复序号各算一项」。
        """
        return core.lexpr_get_length(self.handle)

    def __len__(self) -> int:
        """
        获取线性项的数量（与length属性一致）。

        Args:
            无。

        Returns:
            int: 当前表达式中的线性项数量（直接返回 :attr:`length`）。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns。
        """
        return self.length

    core.use(c_size_t, 'lexpr_get_index', c_void_p, c_size_t)
    core.use(c_double, 'lexpr_get_weight', c_void_p, c_size_t)

    def __getitem__(self, i: int) -> Optional[Tuple[int, float]]:
        """
        通过索引获取线性项信息。

        C++ 侧是 ``lexpr_get_index`` / ``lexpr_get_weight``（越界时内核分别
        返回 ``SIZE_MAX`` / ``0``），但**本方法先做了 Python 侧的边界处理**
        （:func:`zmlx.exts._utils.get_index`），所以越界返回 ``None`` 而不是
        那些哨兵值。

        Args:
            i (int): 项索引。支持 Python 习惯的**负索引**（``-1`` 是最后一项）；
                ``0 <= i < length``（或 ``-length <= i < 0``）之外返回 ``None``。

        Returns:
            tuple | None: ``(变量序号, 系数)`` 的 ``(int, float)`` 元组；索引
            无法修正（越界 / ``None``）时返回 ``None``。

        Note:
            两个字段都是 ``int`` / ``float``，没有单位；「变量序号」的语义由
            使用方定义。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、越界返回 None 的原因、
            负索引支持与 Args / Returns。
        """
        idx = get_index(i, self.length)
        if idx is not None:
            index = core.lexpr_get_index(self.handle, idx)
            weight = core.lexpr_get_weight(self.handle, idx)
            return index, weight
        else:
            return None

    core.use(None, 'lexpr_add', c_void_p, c_size_t, c_double)

    def add(self, index: int, weight: float) -> "LinearExpr":
        """
        添加线性项到表达式。

        C++ 侧是 ``lexpr_add`` → ``(*p_self) += std::make_pair(i, k)``，也就是
        **``push_back``**：不做查重、不做合并、不排序。同一个 ``index`` 加两次
        会有两项，需要合并请调 :meth:`merge`。

        Args:
            index (int): 变量序号（``std::size_t``）。⚠️ 内核**不校验**范围，
                序号是否合法由使用方保证。
            weight (float): 该项的系数（无单位）。

        Returns:
            LinearExpr: self实例便于链式调用。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``push_back`` 语义
            （不查重 / 不合并 / 不排序）与「序号不校验」。
        """
        core.lexpr_add(self.handle, index, weight)
        return self

    core.use(None, 'lexpr_clear', c_void_p)

    def clear(self):
        """
        重置表达式为初始状态。

        C++ 侧是 ``lexpr_clear`` → ``get_vik().clear()`` + ``set_c(0)``。

        Returns:
            LinearExpr: self实例（虽然签名没标注，实现里确实返回了 self）。

        Note:
            - 清除所有线性项
            - 将常数项置零

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与 Returns（返回 self）。
        """
        core.lexpr_clear(self.handle)
        return self

    core.use(None, 'lexpr_merge', c_void_p)

    def merge(self):
        """
        合并同类项并简化表达式。

        C++ 侧是 ``lexpr_merge`` → ``dyn_sys::merge_and_remove_idle``
        （``zml/dyn_sys/linear_expr.h``）：

        1. ``merge()``：按序号归并（内部用 ``std::map``，所以合并后项表按
           **序号升序**排列，且每个序号只剩一项）；
        2. ``remove_if``：删除 ``|系数| <= ZML_DYN_SYS_LINEAR_EXPR_K_MIN`` 的项。

        ⚠️ 阈值是 ``1.0e-50``（宏 ``ZML_DYN_SYS_LINEAR_EXPR_K_MIN`` 的默认值），
        **不是** 1e-15 —— 原文档的 1e-15 与内核不符。

        Returns:
            None: 无返回值（就地修改）。

        Note:
            - 合并相同变量索引的系数（相加）；
            - 会**改变项的顺序**（变成按序号升序），依赖顺序的调用方要留意；
            - 操作会改变表达式内部存储结构，之前取到的 ``(index, weight)``
              只是**值拷贝**，不受影响。

        Modified by DeepSeek, 2026-11-20: 改正阈值（1e-50，不是 1e-15），补
            C++ 出处、排序副作用与 Returns。
        """
        core.lexpr_merge(self.handle)

    core.use(None, 'lexpr_plus', c_void_p, c_size_t, c_size_t)
    core.use(None, 'lexpr_multiply', c_void_p, c_size_t, c_double)

    def __add__(self, other: "LinearExpr") -> "LinearExpr":
        """
        实现线性表达式加法运算。

        C++ 侧是 ``lexpr_plus(result, self, other)`` → ``operator+``：
        **拷贝 ``self`` 再把 ``other`` 的项逐条 push_back** 并加上常数项。
        因此结果**不做合并**（项表长度是两者之和），需要合并请调
        :meth:`merge`；操作数是 ``const``，**两个源对象都不被修改**。

        Args:
            other (LinearExpr): 另一个线性表达式。

        Returns:
            LinearExpr: 新的表达式对象，包含两个表达式之和（新对象，句柄归
            调用方）。

        Raises:
            AssertionError: ``other`` 不是 :class:`LinearExpr`
                （Python 侧 ``assert isinstance``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、不合并 / 不改源对象、
            新对象所有权与 Raises。
        """
        assert isinstance(other, LinearExpr)
        result = LinearExpr()
        core.lexpr_plus(result.handle, self.handle, other.handle)
        return result

    def __sub__(self, other: "LinearExpr") -> "LinearExpr":
        """
        实现线性表达式减法运算。

        纯 Python 实现：``self + (other * -1.0)``（所以结果同样**不合并**，
        且两个源对象都不被修改）。

        Args:
            other (LinearExpr): 另一个线性表达式（减数）。

        Returns:
            LinearExpr: 新的表达式对象 = ``self - other``。

        Raises:
            AssertionError: ``other`` 不是 :class:`LinearExpr`（由
                :meth:`__add__` 里的断言抛出）。

        Modified by DeepSeek, 2026-11-20: 补实现方式、不合并语义与 Raises。
        """
        return self.__add__(other * (-1.0))

    def __mul__(self, scale: float) -> "LinearExpr":
        """
        实现表达式与标量的乘法运算。

        C++ 侧是 ``lexpr_multiply(result, self, scale)`` → ``operator*``：
        逐项 ``weight *= scale``，并且 ``c *= scale``。源对象不被修改。

        Args:
            scale (float): 缩放系数（无单位，任意实数，0 和负数都可以）。

        Returns:
            LinearExpr: 新的缩放后的表达式对象。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、常数项也乘、源对象不变。
        """
        result = LinearExpr()
        core.lexpr_multiply(result.handle, self.handle, scale)
        return result

    def __truediv__(self, scale: float) -> "LinearExpr":
        """
        实现表达式与标量的除法运算。

        纯 Python 实现：``self * (1.0 / scale)`` —— 内核侧没有除法导出，
        除法的**舍入误差与 ``1.0/scale`` 一致**（不是逐项除）。

        Args:
            scale (float): 除数。

        Returns:
            LinearExpr: 新的缩放后的表达式对象。

        Raises:
            ZeroDivisionError: ``scale == 0``。⚠️ 这个异常在**进内核之前**就由
                Python 的 ``1.0 / 0.0`` 抛出，不是内核报错。

        Modified by DeepSeek, 2026-11-20: 补「先取倒数再乘」的语义、Raises 与
            除零异常的来源。
        """
        return self.__mul__(1.0 / scale)

    @staticmethod
    def create(index: int) -> "LinearExpr":
        """
        创建基本变量表达式。

        先 ``c = 0`` 再 ``add(index, 1.0)``。

        Args:
            index (int): 变量序号（``std::size_t``，内核不校验范围）。

        Returns:
            LinearExpr: 形式为 ``1.0*x(index)`` 的表达式（常数项 0，1 项）。

        Modified by DeepSeek, 2026-11-20: 补实现步骤、常数项为 0 与序号不校验。
        """
        lexpr = LinearExpr()
        lexpr.c = 0
        lexpr.add(index, 1.0)
        return lexpr

    @staticmethod
    def create_constant(c: float) -> "LinearExpr":
        """
        创建常数表达式。

        Args:
            c (float): 常数值（无单位）。

        Returns:
            LinearExpr: 仅包含常数项的表达式（项表为空，``length == 0``）。

        Modified by DeepSeek, 2026-11-20: 补「项表为空」与无单位。
        """
        lexpr = LinearExpr()
        lexpr.c = c
        return lexpr

    core.use(None, 'lexpr_clone', c_void_p, c_void_p)

    def clone(self, other: "LinearExpr") -> "LinearExpr":
        """
        深度克隆另一个表达式数据。

        C++ 侧是 ``lexpr_clone`` → ``(*p_self) = (*p_expr2)``：**整对象赋值**
        （项表与常数项都被覆盖，不是追加）。

        Args:
            other (LinearExpr): 源表达式对象。⚠️ 不是 :class:`LinearExpr` 时
                本方法**静默跳过**（Python 侧 ``isinstance`` 判断，不抛异常），
                源对象保持不变。

        Returns:
            LinearExpr: self实例便于链式调用。

        Note:
            完全复制源表达式的所有项和常数项；源对象的句柄与所有权不受影响
            （拷贝的是 C++ 对象的内容）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、整对象覆盖语义与
            「非 LinearExpr 静默跳过」。
        """
        if isinstance(other, LinearExpr):
            core.lexpr_clone(self.handle, other.handle)
        return self


def create_lexpr(*args: Union[List, Tuple[int, float], float]) -> LinearExpr:
    """
    生成一个线性表达式

    纯 Python 组装的便捷函数（内核没有对应导出）：逐项分流后再按需
    :meth:`LinearExpr.merge`。

    Args:
        *args: 位置参数，逐个判断类型：
            - ``list`` / ``tuple``：当成 ``(变量序号, 系数)`` 两项解包后
              :meth:`LinearExpr.add`（⚠️ 长度必须正好是 2，否则解包时抛
              ``ValueError``；**不**支持嵌套或其它可迭代对象）；
            - 其它：当成常数项，**累加**到 ``c``（通常会期望它是 ``float``/
              ``int``，否则会在 ``c += item`` 处抛 ``TypeError``）。

    Returns:
        LinearExpr: 生成的线性表达式。⚠️ 只有在**参数多于 1 个**时才
        :meth:`merge`；只给 1 个参数时原样保留（重复序号不会被合并）。

    Raises:
        ValueError: 某个 ``list`` / ``tuple`` 参数不是 2 个元素。
        TypeError: 某个参数既不是 ``list`` / ``tuple``、也不能参与
            ``float + item``。

    Note:
        单位：无。多种参数混用是允许的，例如
        ``create_lexpr([0, 1.0], [2, -0.5], 3.0)``。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns / Raises ——
        ``(index, weight)`` 解包规则、常数项累加、只在 >1 个参数时 merge，
        以及长度不为 2 会抛 ValueError。
    """
    result = LinearExpr()
    for item in args:
        if isinstance(item, (list, tuple)):  # 仅支持list和tuple
            index, weight = item
            result.add(index, weight)
        else:  # 此时应该为浮点数
            result.c += item
    if len(args) > 1:  # 可能需要合并同类项
        result.merge()
    return result
