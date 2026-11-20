"""字符串工具绑定.

C++ 对应：``zml/dll/exports/str.h``，``str_ty = std::string``。本模块绑定了
``new_str`` / ``del_str`` 这对生命周期接口，以及 ``str_size`` / ``str_assign`` /
``str_clone`` / ``str_to_char_p`` 四个操作。内核另外还有 ``str_resize`` /
``str_get`` / ``str_set`` / ``str_show``（按字节读写单个 ``char``、把内容打到
stdout），**本模块没有包装**。

数据布局：每个 :class:`String` 持有一个**堆上**的 ``std::string``（句柄就是
``std::string*``），内容是一段连续的 ``char``。它不是 ``std::vector<double>``，
也不是定长数组。

编码：Python 侧 ``make_c_char_p`` 用 **UTF-8** 编码写进去，:meth:`String.to_str`
用 ``str.decode()``（默认 UTF-8）读回来，所以只要内容是合法 UTF-8，``str`` ⇄
``String`` 往返一致。但长度语义是**字节数** —— ``std::string::size()`` 数的是
``char`` 个数：``len(String('中文')) == 6``，而 ``len('中文') == 2``。这是本模块
最容易误解的一点。

所有权：``new_str`` / ``del_str`` 对应 C++ 的 ``new`` / ``delete``；Python 侧
:class:`~zmlx.exts._utils.HasHandle` 只在对象是自己创建时才释放。``handle=`` 传进来
的包装（例如 :meth:`zmlx.exts._vec.StrVector.get` 返回的视图）**不释放**内核对象。

⚠️ ``str_to_char_p`` 返回的是 ``std::string::c_str()``：只在字符串**未被修改**期间
有效。:meth:`String.to_str` 里立刻 ``.decode()`` 拷成 Python ``str``，所以正常使用
没问题；但不要试图持有/缓存底层 ``char*``。

线程安全：单个 ``String`` 的读写没有同步；不同 ``String`` 对象之间不共享状态。
异常：内核 ``ZML_VERIFY`` / ``ZML_CATCH`` 的报错进内核错误队列，由
``zmlx.exts._dll.DllCore.run`` 在调用返回后转成 ``RuntimeError``；Python 侧的
``assert`` 抛 ``AssertionError``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补 C++ 头文件与已绑定/未绑定的导出、
``std::string`` 布局、UTF-8 编码与"长度是字节数"、``c_str()`` 的有效期、所有权、
线程安全与异常。
"""
from ctypes import c_void_p, c_char_p, c_size_t
from typing import Optional

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._utils import HasHandle


class String(HasHandle):
    """管理字符串对象的类，继承自 HasHandle 类。

    该类提供了字符串的创建、赋值、克隆和转换等方法，用于管理字符串对象。

    C++ 类型：``str_ty = std::string``（见 ``zml/dll/exports/str.h``），句柄即
    ``std::string*``。内容按 UTF-8 字节存；:attr:`size` / ``len()`` 是**字节数**
    （``std::string::size()``），不是字符数 —— 中文/emoji 会占到 3/4 个字节。
    它是可变字符串（不是 ``tuple`` 那种不可变对象），通过 :meth:`assign` /
    :meth:`clone` 改内容，且**就地**改（句柄不变，不重新分配这个对象本身）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、句柄含义、UTF-8 字节长度语义，
    以及"就地修改、句柄不变"。
    """
    core.use(None, 'del_str', c_void_p)
    core.use(c_void_p, 'new_str')

    def __init__(self, value: Optional[str] = None, handle: Optional[c_void_p] = None):
        """初始化 String 对象。

        Args:
            value (str): 要赋值给字符串的初始值。
            handle: 字符串对象的句柄。如果未提供，则会创建一个新的字符串对象。

        Raises:
            AssertionError: 自建对象时给了 ``value`` 但它不是 ``str``（``value``
                为 ``None`` 时不检查、也不赋值）。

        Note:
            ``handle`` 非空时直接包装该句柄，**``value`` 被忽略**（这条路径上没有
            断言）；否则 ``new_str`` 新建空串，再在有 ``value`` 时
            :meth:`assign`。所以 ``String()`` 是空串，``String('abc')`` 是
            ``'abc'``。

        Modified by DeepSeek, 2026-11-20: 补"传 handle 时忽略 value"、自建对象时对
        ``value`` 类型的断言，以及 ``String()`` 为空串。
        """
        super().__init__(handle, core.new_str, core.del_str)
        if handle is None:
            if value is not None:
                assert isinstance(value, str)
                self.assign(value)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(handle={int(self.handle)}, str='{self.to_str()}')"

    def __str__(self) -> str:
        """返回字符串对象的字符串表示。

        Returns:
            str: 字符串对象的字符串表示。
        """
        return self.to_str()

    def __len__(self) -> int:
        """返回字符串对象的长度。

        Returns:
            int: 字符串对象的长度。

        Note:
            等于 :attr:`size`，也就是内核 ``str_size`` 的返回值 ——
            ``std::string::size()``，即 **UTF-8 字节数**，不是字符数：
            ``len(String('中文')) == 6``。要数字符请 ``len(s.to_str())``。

        Modified by DeepSeek, 2026-11-20: 明确长度是 UTF-8 字节数（与 Python ``len``
        不同），并给出数字符的做法。
        """
        return self.size

    core.use(c_size_t, 'str_size', c_void_p)

    @property
    def size(self) -> int:
        """获取字符串对象的长度。

        Returns:
            int: 字符串对象的长度。

        Note:
            转发到内核 ``str_size``（``p_self->size()``），单位是 **UTF-8 字节**。
            例如 ``String('a中').size == 4``（1 + 3 字节）。

        Modified by DeepSeek, 2026-11-20: 明确内核来源与"字节长度"语义。
        """
        return core.str_size(self.handle)

    core.use(None, 'str_assign', c_void_p, c_char_p)

    def assign(self, value: str):
        """给字符串对象赋值。

        Args:
            value (str): 要赋值给字符串对象的值。

        Raises:
            TypeError: ``value`` 既不是 ``str`` 也不是 :class:`String`（底层
                ``bytes(value, encoding='utf8')`` 失败）。

        Note:
            两条分支：``value`` 是 :class:`String` 时走 :meth:`clone`（整体拷贝
            另一个内核字符串）；否则走内核 ``str_assign``（``*p_self = str``，
            即 ``std::string`` 赋值）。写入前由 ``make_c_char_p`` 编成 UTF-8；
            字符串里若有 ``\\0``，C 字符串会在那里截断，后面的内容丢失。
            是**就地修改**：句柄不变，长度随内容变化。

        Modified by DeepSeek, 2026-11-20: 补两条分支（clone / str_assign）、UTF-8
        编码与 NUL 截断、就地修改与句柄不变、非 str 时的 TypeError。
        """
        if isinstance(value, String):
            self.clone(value)
        else:
            core.str_assign(self.handle, make_c_char_p(value))

    core.use(c_char_p, 'str_to_char_p', c_void_p)

    def to_str(self) -> str:
        """将字符串对象转换为 Python 字符串。

        Returns:
            str: 转换后的 Python 字符串。

        Note:
            内核 ``str_to_char_p`` 返回的是 ``std::string::c_str()``，这里立刻
            ``.decode()``（默认 UTF-8）拷成 Python ``str``，所以返回值和内核对象
            已经解耦 —— 之后再 :meth:`assign` 不会影响它。
            内容不是合法 UTF-8 时 ``.decode()`` 抛 ``UnicodeDecodeError``；DLL 未
            加载时返回 ``''``。

        Modified by DeepSeek, 2026-11-20: 补返回值来自 ``c_str()`` 但立刻解码拷贝、
        与内核已解耦、非法 UTF-8 抛 ``UnicodeDecodeError``、DLL 未加载返回空串。
        """
        if core.dll is not None:
            return core.str_to_char_p(self.handle).decode()
        else:
            return ''

    core.use(None, 'str_clone', c_void_p, c_void_p)

    def clone(self, other: Optional['String']) -> 'String':
        """克隆另一个字符串对象。

        Args:
            other (String): 要克隆的字符串对象。

        Returns:
            String: 当前字符串对象（用于链式调用）。

        Raises:
            AssertionError: ``other`` 不是 ``None`` 且不是 :class:`String`。

        Note:
            走内核 ``str_clone``（``*p_self = *p_other``），只拷内容、不共享内核
            对象。``other`` 为 ``None`` 时**什么也不做**并返回 self —— 内核
            ``str_clone`` 收到空指针同样跳过。

        Modified by DeepSeek, 2026-11-20: 补"拷贝内容、不共享"、``None`` 为空操作、
        以及 ``other`` 类型不合法时的断言。
        """
        if other is not None:
            assert isinstance(other, String)
            core.str_clone(self.handle, other.handle)
        return self

    def make_copy(self, buf: Optional['String'] = None) -> 'String':
        """创建当前字符串对象的副本。

        Args:
            buf (String): 用于存储副本的字符串对象。如果未提供，则会创建一个新的字符串对象。

        Returns:
            String: 字符串对象的副本。

        Note:
            ``buf`` 不是 :class:`String` 时（包括 ``None``）会新建一个；否则**复用**
            传入的对象（它原有的内容被覆盖），并把副本返回。所以传 ``buf`` 只是
            省一次分配，返回值始终是同一个 ``buf`` 对象。

        Modified by DeepSeek, 2026-11-20: 补 ``buf`` 的复用/覆盖语义，以及"返回值就是
        传入的 buf"。
        """
        if not isinstance(buf, String):
            buf = String()
        assert isinstance(buf, String), f"buf must be String, but got {type(buf)}"
        buf.clone(self)
        return buf
