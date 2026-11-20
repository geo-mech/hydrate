"""字符串→浮点数映射（Map）绑定.

C++ 对应：``zml/dll/exports/string_double_map.h``，其中
``string_double_map_ty = std::map<std::string, double>``。
（``zml/make_map.h`` 只是"用 ``k0/v0`` … ``k7/v7`` 造 ``std::map``"的便利函数
模板，跟本模块的对象无关，别被名字误导。）

数据布局：``std::map`` 是**有序**容器 —— 按 ``std::string`` 的字节序升序（红黑树），
键是 UTF-8 字节串、值是裸 ``double``。没有"按插入顺序"这回事：:attr:`keys` 拿到的
永远是排好序的键。键/值的解释（单位、含义）由调用方约定，内核不做换算。

键与值：键只能是 ``str``（经 ``make_c_char_p`` 编成 UTF-8，含 ``\\0`` 会被 C 字符串
截断）；值只能是 ``float``（C 签名是 ``double``）。本模块**没有**
``__getitem__`` / ``__setitem__`` / ``__contains__`` / ``__len__``，读写只能用
:meth:`Map.get` / :meth:`Map.set`。

取值语义（最容易踩的坑）：:meth:`Map.get` 对**不存在的键返回 0.0**，既不抛
``KeyError`` 也不返回 ``None``（内核 ``string_double_map_get`` 找不到就
``return 0``）。所以"没这个键"和"这个键的值正好是 0"区分不出来；需要区分时请先
:meth:`Map.to_dict` 再判断 Python ``dict``。

与 ``**kwargs`` 的关系：``Map`` 本身**不接受关键字参数**。桥是
:meth:`to_dict` / :meth:`from_dict` —— ``to_dict()`` 给出普通 ``dict``，可以
``**`` 展开传给别的函数；反过来，``**kwargs`` 收进来的 ``dict`` 可以用
:meth:`from_dict` 灌进 ``Map``。典型场景：求解器把本轮迭代统计（``'dt'`` /
``'cfl'`` 等）写进 ``Map`` 当报告，调用方再 ``to_dict()`` 取出来查。

所有权：句柄由内核 ``new_string_double_map`` / ``delete`` 管理；Python 侧
:class:`~zmlx.exts._utils.HasHandle` 只在对象是自己创建时才负责释放。

⚠️ 共享的静态缓冲区：内核 ``string_double_map_get_keys`` 返回的是**函数内
``static`` 的 ``std::vector<std::string>``**，每次调用先 ``clear()`` 再填 ——
**所有 Map、所有线程共用同一块**。所以 :attr:`keys` 中间那个 ``StrVector`` 在下一次
任何 Map 取键后即失效；本模块的 :attr:`keys` 会立刻 ``to_list()`` 拷成
``list[str]``，正常使用是安全的，但不要自己缓存那个中间对象。

线程安全：``std::map`` 没有同步，多线程写同一个 Map 是数据竞争；又因为上面那块
``static`` 缓冲区，**并发取 ``keys`` 也不安全**（哪怕不是同一个 Map）。另外 Python
的 ``Map.get`` / ``set`` 每次调用都会做一次 UTF-8 编码 + 内核调用。

异常：内核 ``ZML_VERIFY`` / ``ZML_CATCH`` 的报错不会在 C 层抛出，而是进内核错误
队列，由 ``zmlx.exts._dll.DllCore.run`` 在调用返回后 ``check_error()`` 转成
``RuntimeError``。

内核还导出了 ``string_double_map_save`` / ``string_double_map_load``（boost
archive 序列化），但本模块**没有**绑定它们。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补 C++ 头文件、有序 map 布局、键/值类型限制、
``get`` 缺键返回 0.0、与 ``**kwargs`` 的桥（to_dict/from_dict）、共享静态键缓冲区、
线程安全，以及未绑定的 save/load。
"""
from ctypes import c_double, c_void_p, c_char_p

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._utils import HasHandle
from zmlx.exts._vec import StrVector


class Map(HasHandle):
    """映射 C++ 类：std::map<std::string, double>。

    该类用于管理字符串到双精度浮点数的映射，支持初始化、获取键值对、设置键值对等操作。

    C++ 类型：``string_double_map_ty = std::map<std::string, double>``（见
    ``zml/dll/exports/string_double_map.h``）：有序（按键的字节序升序）、键唯一、
    值是裸 ``double``。它不是 ``dict`` —— 没有下标访问、没有 ``len``、没有
    ``__contains__``、也不保留插入顺序；接口只有 :attr:`keys` / :meth:`get` /
    :meth:`set` / :meth:`clear` / :meth:`from_dict` / :meth:`to_dict`。

    新建时是**空表**（``std::map`` 默认构造）；用 ``handle=`` 传入时只是包装内核
    已有的对象，**不负责释放**（``HasHandle`` 在 ``handle`` 非空时把 ``__release``
    置空）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型与头文件、有序/唯一/裸 double 的
    性质、"不是 dict（无下标/len/contains/插入顺序）"，以及所有权。
    """
    core.use(c_void_p, 'new_string_double_map')
    core.use(None, 'del_string_double_map', c_void_p)

    def __init__(self, handle=None):
        """初始化 Map 对象。

        Args:
            handle: 已有的句柄。如果提供，则使用给定的句柄初始化对象。

        Note:
            不传 ``handle`` 时调用内核 ``new_string_double_map`` 新建一个**空表**。
            没有"从 dict 构造"的参数，要灌数据请建好后调 :meth:`from_dict`。

        Modified by DeepSeek, 2026-11-20: 补"不传 handle 即新建空表"与走
        ``from_dict`` 灌数据。
        """
        super().__init__(handle, core.new_string_double_map,
                         core.del_string_double_map)

    core.use(c_void_p, 'string_double_map_get_keys',
             c_void_p)

    @property
    def keys(self):
        """获取映射中的所有键。

        Returns:
            list: 包含所有键的列表。

        Note:
            顺序是内核 ``std::map`` 的顺序：按 ``std::string`` 的**字节序升序**，
            不是插入顺序；空表返回 ``[]``。

            实现细节：内核 ``string_double_map_get_keys`` 返回的是**函数内
            ``static`` 缓冲区**（所有 Map 共用），本属性立刻用
            ``StrVector(handle=h).to_list()`` 拷成 ``list[str]``，所以返回的列表
            是安全的快照；但**不要**把中间那个 ``StrVector`` 存起来 —— 下一次任何
            Map 取键都会清掉那块缓冲区。并发调用本属性不是线程安全的（原因同上）。

        Modified by DeepSeek, 2026-11-20: 补"按键字节序排序（非插入顺序）"、共享静态
        键缓冲区的风险与"返回的是快照"。
        """
        h = core.string_double_map_get_keys(self.handle)
        v = StrVector(handle=h)
        return v.to_list()

    core.use(c_double, 'string_double_map_get',
             c_void_p, c_char_p)

    def get(self, key):
        """获取指定键对应的值。

        Args:
            key (str): 要查找的键。

        Returns:
            float: 指定键对应的值。

        Note:
            **缺键返回 0.0**，不是 ``None``、也不抛 ``KeyError``（内核
            ``string_double_map_get`` 找不到就 ``return 0``）。因此无法用它判断键
            是否存在；需要判断请先 :attr:`keys` / :meth:`to_dict`。
            ``key`` 经 ``make_c_char_p`` 编成 UTF-8，含 ``\\0`` 会被 C 字符串截断；
            非 ``str`` 会在编码时报 ``TypeError``。

        Modified by DeepSeek, 2026-11-20: 补"缺键返回 0.0（不是 None / 不抛 KeyError）"
        以及键的 UTF-8/截断语义。
        """
        return core.string_double_map_get(self.handle, make_c_char_p(key))

    core.use(None, 'string_double_map_set',
             c_void_p, c_char_p, c_double)

    def set(self, key, value):
        """设置指定键的值。

        Args:
            key (str): 要设置的键。
            value (float): 要设置的值。

        Note:
            内核 ``string_double_map_set`` 用的是 ``map[key] = value``：键不存在就
            **插入**，已存在就覆盖（所以本方法同时充当"新增"）。键按 UTF-8 字节
            存储并参与排序；``value`` 必须是能转成 ``double`` 的数值，键的顺序由
            ``std::map`` 维护，与调用顺序无关。

        Modified by DeepSeek, 2026-11-20: 补"不存在即插入 / 已存在即覆盖"（等价于
        新增），以及键的排序与值的类型要求。
        """
        core.string_double_map_set(self.handle, make_c_char_p(key), value)

    core.use(None, 'string_double_map_clear',
             c_void_p)

    def clear(self):
        """清空映射中的所有键值对。

        Note:
            转发到内核 ``string_double_map_clear``（``std::map::clear``）：清空后
            :attr:`keys` 为 ``[]``、任何 :meth:`get` 都返回 0.0。只清内容，不释放
            也不再分配这个 Map 对象本身（句柄仍然有效，可以继续 :meth:`set`）。

        Modified by DeepSeek, 2026-11-20: 补"只清内容、句柄仍可继续使用"。
        """
        core.string_double_map_clear(self.handle)

    def from_dict(self, value):
        """从字典中加载键值对到映射中。

        Args:
            value (dict): 包含键值对的字典。

        Note:
            先 :meth:`clear` 再逐个 :meth:`set` —— 所以是**替换**语义，不是合并：
            ``value`` 里没有的键会被清掉。``value`` 只要求有 ``items()``，键经
            :meth:`set` 编成 UTF-8、值按 ``double`` 处理；键不是 ``str`` 或值不是
            数值时会在编码/转换处抛 ``TypeError``，且此时表**已经被清空**（前面的
            数据丢了）。

            典型用法是把 ``**kwargs`` 收进来的 ``dict`` 灌进来，见模块文档。

        Modified by DeepSeek, 2026-11-20: 补"先清空再灌 = 替换而非合并"、对
        ``items()`` 的要求，以及失败时表已被清空的风险。
        """
        self.clear()
        for key, val in value.items():
            self.set(key, val)

    def to_dict(self):
        """将映射转换为字典。

        Returns:
            dict: 包含映射中所有键值对的字典。

        Note:
            返回的是**新的普通 dict 快照**（逐个 :attr:`keys` + :meth:`get` 拷出来），
            之后改 dict 不影响 Map，反之亦然。键的顺序与 :attr:`keys` 一致（升序），
            但 Python 3.7+ 的 dict 会保留这个插入顺序。
            这个 dict 可以直接 ``**`` 展开传给别的函数 —— 这就是 ``Map`` 与
            ``**kwargs`` 之间的桥。

        Modified by DeepSeek, 2026-11-20: 补"独立 dict 快照"、键顺序，以及它可以
        ``**`` 展开（与 ``**kwargs`` 的桥）。
        """
        r = {}
        for key in self.keys:
            r[key] = self.get(key)
        return r
