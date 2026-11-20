"""属性名注册表（HasKeys）绑定：把字符串键映射成整数 id.

C++ 对应 ``zml/has_keys.h`` 的 ``has_keys_ty``，导出在
``zml/dll/exports/has_keys.h``（``new_hk`` / ``del_hk`` / ``hk_save`` /
``hk_load`` / ``hk_reg_key`` / ``hk_reg_ty_key`` / ``hk_get_key`` /
``hk_set_key`` / ``hk_del_key`` / ``hk_inf``）。

数据布局
--------
内核只有一个字段：``std::map<std::string, llong_ty> _Mykeys``——**键名 → 整数
id**。id 是"属性在 ``vector<double>`` 里的下标"（配合
:class:`zmlx.exts._mesh.Mesh3` 各元素的 ``get_attr`` / ``set_attr`` 使用），
所以同一个网格里每个属性名的 id 必须唯一。

命名与编号
----------
* **无前缀**（``reg_key('x')``）：键名就是 ``'x'``，id 取**全局最小未用非负
  整数**。
* **带前缀**（``reg_key('x', ty='node_')``）：键名是 ``'node_' + 'x'``，id 只
  在同前缀（键名以 ``ty`` 开头）的 id 里取最小未用非负整数。所以
  ``node_`` / ``link_`` / ``face_`` / ``body_`` 各自一套编号，互不影响。
  ``ty=''`` 等价于无前缀。
* 重复注册同一个键名**幂等**，返回原来的 id；``del_key`` 之后该 id 可能被后来
  的注册**复用**。

哨兵与返回约定
--------------
内核用 ``std::numeric_limits<llong_ty>::max()``（= ``hk_inf()`` =
9223372036854775807）表示"没有这个键"；本层把它转成 ``None``（见
:meth:`HasKeys.get_inf`）。

所有权与生命周期
----------------
* ``HasKeys()`` 自己 ``new_hk`` / ``del_hk``，拥有句柄。
* ``HasKeys(handle=...)`` 是**借用**（``HasHandle`` 不再释放）：``Mesh3`` 的
  ``_get_keys()`` 传进来的就是网格内部的 ``has_keys_ty*``，此时 save/load/
  reg_key 都会直接改那个网格的属性表，且**不要**让这个包装对象活过网格。

序列化
------
``hk_save`` / ``hk_load`` 走 ``zml::archive``，格式只由**扩展名**决定：含
``txt``/``text`` → 文本、含 ``xml`` → XML、其余或无扩展名 → 二进制；加载必须用
保存时同样的格式（二进制在 Windows / Linux 之间不可通读）。

线程安全
--------
内核不加锁；``ctypes`` 调用期间释放 GIL，多线程同时改同一张表会数据竞争。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— C++ 出处、``std::map`` 数据布局、
带前缀/不带前缀两套编号规则与 id 复用、``LLONG_MAX`` 哨兵、借用句柄的所有权、
序列化格式由扩展名决定、线程安全。
"""
from ctypes import c_void_p, c_char_p, c_longlong
from typing import Optional

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._utils import (
    HasHandle, make_parent, check_ipath
)


class HasKeys(HasHandle):
    """
    字符串属性名 → 整数 id 的注册表（C++ ``zml::has_keys_ty``）。

    内核就是一个 ``std::map<std::string, llong_ty>``（``zml/has_keys.h``），
    没有单位、没有数值语义——它只负责"名字换编号"，数值存在各元素的
    ``vector<double> attrs`` 里（见 :class:`zmlx.exts._mesh.Mesh3`）。

    两种用法：

    * ``HasKeys()``：独立对象（自己 ``new_hk`` / ``del_hk``），适合给一套自定义
      属性单独管理编号，或做 ``save``/``load`` 的持久化；
    * ``HasKeys(handle=...)``：**借用**别人的表——``Mesh3._get_keys()`` 就是这么
      包的（``core.mesh3_keys`` 返回网格内部的指针），此时注册/删除会直接改那个
      网格的属性表，本对象不负责释放。

    键名与编号规则、``LLONG_MAX`` 哨兵、序列化格式见模块文档。

    Modified by DeepSeek, 2026-11-20: 补类文档 —— C++ 结构、两种用法（自有 /
    借用）、"只做名字换编号、不存数值"。
    """
    core.use(c_void_p, 'new_hk')
    core.use(None, 'del_hk', c_void_p)

    def __init__(self, path: Optional[str] = None, *, handle: Optional[c_void_p] = None):
        """
        创建（或包装）一个属性名注册表。

        Args:
            path (str, optional): 要加载的文件路径（格式由扩展名决定，见
                :meth:`save`）；给字符串时构造完立即 :meth:`load`。
            handle (c_void_p, optional): 已有的内核句柄（**关键字参数**）；给出
                时借用它（不新建、不释放），``path`` 被忽略。

        Notes:
            两个都不给时调用 ``new_hk()`` 建空表。``self._inf`` 是
            :meth:`get_inf` 的缓存（首次调用才向内核取，之后复用）。

        Modified by DeepSeek, 2026-11-20: 补 path/handle 的优先级、借用语义、
            空表创建与 ``_inf`` 缓存。
        """
        super().__init__(handle, core.new_hk, core.del_hk)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        self._inf = None

    core.use(None, 'hk_save', c_void_p, c_char_p)

    def save(self, path: str):
        """把整张表序列化保存到文件。

        Args:
            path (str): 保存路径；父目录不存在会自动创建。只有 ``str`` 才会真的
                保存，其他类型静默忽略。

        Raises:
            RuntimeError: 文件打不开或 boost 序列化失败（内核记录错误 →
                ``core.run`` 抛 ``RuntimeError``）。

        Notes:
            格式只由**扩展名**决定（``zml/archive.h::get_format``，转小写后：含
            ``txt`` / ``text`` → 文本归档；含 ``xml`` → XML 归档；其余或无扩展名
            → 二进制归档）::

                .txt / .text   （跨平台，基本不可读）
                .xml           （特定可读性，文件体积最大，读写速度最慢，跨平台）
                其他           （最快且最小，但 Windows 与 Linux 之间不可通读）

            存的是 ``has_keys_ty``（那张 ``map<string, llong>``），加载时必须用
            同样的格式。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则（含 text / 无扩展名）、
            父目录、非 str 静默、失败时的 RuntimeError、二进制不跨平台。
        """
        if isinstance(path, str):
            make_parent(path)
            core.hk_save(self.handle, make_c_char_p(path))

    core.use(None, 'hk_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的表（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（见 :meth:`save`）。

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath` 在调内核前检查）。
            RuntimeError: 反序列化失败（扩展名与内容不符、文件损坏、版本不兼容）。

        Notes:
            加载会整体覆盖内核里的 map；之前拿到的属性 id 如果在新表里不存在，
            后续 ``get_attr`` 会读到 ``1.0e200``（对网格来说就是"没有值"）。
            只有 ``str`` 才会真的加载。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、旧 id 可能失效。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.hk_load(self.handle, make_c_char_p(path))

    core.use(c_longlong, 'hk_inf')

    def get_inf(self):
        """
        "键不存在"的哨兵值（``hk_inf()`` = ``LLONG_MAX`` = 9223372036854775807）。

        Returns:
            int: 内核 ``std::numeric_limits<zml::llong_ty>::max()``；:meth:`reg_key`
                / :meth:`get_key` 拿到这个值时会转成 ``None``。

        Notes:
            第一次调用向内核取，之后缓存在 ``self._inf``（同一个进程内是常量）。
            DLL 没加载时 ``core.hk_inf`` 是占位符、返回 ``None``，本方法也就返回
            ``None``——那种情况下 ``res == self.get_inf()`` 永远不成立。

        Modified by DeepSeek, 2026-11-20: 补具体数值来源、缓存行为，以及 DLL 缺失
            时的退化表现。
        """
        if self._inf is None:
            self._inf = core.hk_inf()
        return self._inf

    core.use(c_longlong, 'hk_reg_ty_key', c_void_p, c_char_p, c_char_p)
    core.use(c_longlong, 'hk_reg_key', c_void_p, c_char_p)

    def reg_key(self, key, *, ty=None):
        """
        注册属性名（不存在就新建）并返回它的整数 id。

        Args:
            key (str): 属性名；**不要**自带前缀。
            ty (str, optional): 前缀（关键字参数），如 ``'node_'``；内核存的是
                ``ty + key``。``None`` → 走无前缀编号；``''`` → 内核内部回退成
                无前缀编号。

        Returns:
            int | None: 属性 id（0 起）；内核返回 ``hk_inf()`` 哨兵（注册失败）时
                为 None。

        Notes:
            * 幂等：同名重复注册返回原来的 id；
            * 编号规则：无前缀时取**全局**最小未用非负整数；带前缀时只在**同前缀**
              的 id 里取最小未用非负整数（所以 ``node_`` / ``link_`` / ``face_`` /
              ``body_`` 各自从 0 开始，互不影响）；
            * ``del_key`` 之后 id 会被复用，所以"同一个 id 在不同时刻可能代表不同
              属性名"；
            * 这个 id 就是 ``Mesh3.*.set_attr(id, value)`` 用的下标。

        Modified by DeepSeek, 2026-11-20: 补前缀拼接（ty + key）、ty='' 的回退、
            幂等、两套编号规则、id 复用，以及与 set_attr 的关系。
        """
        if ty is None:
            res = core.hk_reg_key(self.handle, make_c_char_p(key))
        else:
            res = core.hk_reg_ty_key(self.handle, make_c_char_p(ty), make_c_char_p(key))
        if res == self.get_inf():
            return None
        else:
            return res

    core.use(c_longlong, 'hk_get_key', c_void_p, c_char_p)

    def get_key(self, key, *, ty=None):
        """
        查询已注册属性名的整数 id（**不注册**）。

        Args:
            key (str): 属性名，不要自带前缀。
            ty (str, optional): 前缀（关键字参数）；本层直接在 Python 里拼成
                ``ty + key`` 再查，等价于 :meth:`reg_key` 用的那个键名。

        Returns:
            int | None: 若已注册返回 id；未注册（内核返回 ``hk_inf()``）返回 None。

        Notes:
            与 :meth:`reg_key` 的区别：这里**不会**新建键。拿到 None 时不要传给
            ``Mesh3.*.get_attr`` / ``set_attr``——它们遇到 ``index=None`` 会直接
            跳过（读回默认值 / 不写入）。``ty=None`` 时查无前缀的键名。

        Modified by DeepSeek, 2026-11-20: 补"不注册"、前缀在 Python 侧拼接、
            未注册返回 None，以及 None 不能传给 get_attr/set_attr。
        """
        if ty is not None:
            key = ty + key
        res = core.hk_get_key(self.handle, make_c_char_p(key))
        if res == self.get_inf():
            return None
        else:
            return res

    core.use(None, 'hk_set_key', c_void_p, c_char_p, c_longlong)

    def set_key(self, key, value):
        """
        直接把某个属性名绑定到指定 id（覆盖已有绑定）。

        Args:
            key (str): 属性名（**原样**作为键，本方法不拼前缀，也不查重）。
            value (int): 要绑定的 id（``c_longlong``）。

        Returns:
            None

        Notes:
            内核 ``hk_set_key`` 就是 ``_Mykeys[key] = value``：既不检查这个 id
            是否已被别的名字占用（可能出现两个名字映射到同一个 id），也不检查
            ``key`` 是否已存在（存在就覆盖）。它是"底层写入口"，日常注册请用
            :meth:`reg_key`（会自动分配不冲突的 id）。

        Modified by DeepSeek, 2026-11-20: 补"原样作为键、不拼前缀"、不做唯一性
            检查（允许两个名字共用 id）、与 reg_key 的分工。
        """
        core.hk_set_key(self.handle, make_c_char_p(key), value)

    core.use(None, 'hk_del_key', c_void_p, c_char_p)

    def del_key(self, key):
        """
        （**当前实现不可用**）删除一个属性名绑定。

        Args:
            key (str): 属性名。

        Raises:
            TypeError: **每次都会抛** —— 方法体调用的是
                ``core.hk_set_key(self.handle, make_c_char_p(key))``（只给 2 个
                参数），而 ``hk_set_key`` 的签名是
                ``(handle, key, value: c_longlong)``，ctypes 在真正进内核前就报
                ``this function takes at least 3 arguments (2 given)``。

        Notes:
            这是 Python 侧的笔误：想调的是 ``hk_del_key``（``core.use(None,
            'hk_del_key', c_void_p, c_char_p)`` 已经声明好了，只是没被用到）。
            因此当前无法通过本方法删键，键会一直留在表里。内核的 ``del_key``
            本身是 ``map.erase(key)``（删掉后 id 可能被后续注册复用）。

        Modified by DeepSeek, 2026-11-20: 记录实现缺陷 —— 方法体误调
            ``hk_set_key`` 且少传一个参数，导致必然抛 TypeError、无法删键；补内核
            里 ``del_key`` 的真实语义。
        """
        core.hk_set_key(self.handle, make_c_char_p(key))
