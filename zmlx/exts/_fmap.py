"""文件映射（FileMap）：把目录树/多份数据装进一个对象，也可整体存成一个文件。

⚠️ 名字叫"文件映射"，但 C++ 侧**不是**操作系统的 ``mmap``：``zml/filemap.h``
里的 ``filemap_ty`` 是纯内存结构——

* ``std::string _Mydata``：这个节点自己的字节内容（文本/二进制都当字节存）；
* ``std::map<std::string, filemap_ty> _Mysub``：子节点（键 → 子映射，按 key 有序）。

所以"目录"只是"有子节点的节点"（``is_dir()`` 就是 ``!_Mysub.empty()``）；没有
文件描述符、没有映射窗口、也不压缩。相应地也**没有** ``flush`` / ``close`` /
``seek`` 之类的接口——数据就在内存里，"落盘"只有 :meth:`FileMap.write`（写成
文件或目录树）和 :meth:`FileMap.save`（序列化成单个文件）两个出口，调用返回即
完成。只有 ``write`` / ``read`` 时才真的用 ``boost::filesystem`` +
``std::ofstream`` 读写磁盘。C++ 导出在 ``zml/dll/exports/fmap.h``
（``new_fmap`` / ``del_fmap`` / ``fmap_is_dir`` /
``fmap_has_key`` / ``fmap_get`` / ``fmap_set`` / ``fmap_erase`` / ``fmap_read`` /
``fmap_write`` / ``fmap_save`` / ``fmap_load`` / ``fmap_clone`` /
``fmap_get_data`` / ``fmap_set_char_p`` / ``fmap_get_char_p``）。

数据布局与语义
--------------
* 树形：每个节点 = 一段 ``_Mydata`` + 若干具名子节点；键只在**子节点**里查
  （``has_key`` 不看 ``_Mydata``）；
* ``data`` 读写本节点的字节（解码成 ``str``）；``buffer`` 返回
  :class:`zmlx.exts._str.String`，是内核 ``std::string`` 的**借用视图**，改它会
  改本节点内容，本节点内容被重设后该视图失效；
* ``set(key, fmap)`` 把子映射**按值拷贝**进去（之后再改传入的对象不影响父节点）；
  传非 FileMap 时会先包成 ``FileMap(data=...)``（即 ``str()`` 之后存）；
* ``write(path)``：本节点没有子节点 → 把 ``data`` 写成文件；有子节点 → 当成目录，
  逐个 ``path/键名`` 递归写（父目录自动创建）；
* ``read(path)``：**先清空自己**，再按"文件 → 整份读进 ``data`` / 目录 → 逐项
  递归读成子节点"处理；
* ``save`` / ``load``：走 ``zml::archive``，格式由扩展名决定，但 Python 侧
  ``save`` 显式**拒绝** ``.txt`` / ``.xml``（只允许二进制）——它只拦这两个扩展名，
  ``.text`` 之类仍会被内核当成文本归档。

单位 / 索引
-----------
没有物理单位，也没有下标概念；键是字符串，子节点按 key 排序遍历。

所有权与生命周期
----------------
* ``FileMap()`` 自己 ``new_fmap`` / ``del_fmap``；
* ``FileMap(handle=...)`` 借用句柄（不释放）——``get()`` 返回的子映射就是这种
  借用视图（指向父对象 ``_Mysub`` 里的节点）；
* :attr:`FileMap.buffer` 返回的 ``String`` 借用子映射内部的 ``std::string``；
  父对象释放、或重新 ``read`` / ``load`` / 赋 ``data`` 之后不要再用它。

线程安全
--------
内核不加锁；``ctypes`` 调用期间释放 GIL，多线程同时改同一个 FileMap 会数据竞争。

已知 Python 侧问题（2026-11-20 实测）
-------------------------------------
* :meth:`FileMap.get` **目前必然失败**：``FileMap(handle=...)`` 会命中
  ``__init__`` 里的 ``assert data is not None and path is not None``（条件与它
  的消息相反），所以键存在时抛 ``AssertionError``；键不存在时先在内核
  ``ZML_VERIFY`` 处记错、抛 ``RuntimeError``。要读子项请 ``write`` 到磁盘后用
  ``read`` 重新载入；
* ``write`` / ``read`` 的异常在 C++ 里被 ``try/catch`` 吞掉并打印到
  ``std::cout``，**不会**变成 ``RuntimeError``——路径写错时静默失败（``read``
  还会先把原内容清空）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 更正"内存映射"的说法（其实是
内存里的字符串 + 子映射树）、数据布局与读写语义、``save`` 只许二进制但只拦
``.txt``/``.xml``、借用句柄与 ``buffer`` 视图的失效、线程安全，以及实测到的
``get`` 缺陷与 ``write``/``read`` 静默失败。
"""
import os
from ctypes import c_void_p, c_bool, c_char_p
from typing import Optional, Union, Any

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._str import String
from zmlx.exts._utils import HasHandle, make_parent, check_ipath


class FileMap(HasHandle):
    """一个"节点"：一段字节内容 + 若干具名子节点（C++ ``zml::filemap_ty``）。

    用来把"文件夹 + 多个文件"合成**单个文件**（不压缩），或反过来把一个文件
    展开成目录树。C++ 结构是 ``std::string _Mydata`` + ``std::map<std::string,
    filemap_ty> _Mysub``（``zml/filemap.h``）——纯内存、不是 ``mmap``，见模块
    文档。

    典型用法::

        f = FileMap()              # 空节点
        f.data = 'hello'           # 本节点内容
        sub = FileMap(); sub.data = 'x'
        f.set('sub', sub)          # 变成"目录"，多一个子节点 'sub'
        f.write('out')             # 有子节点 → 写成目录 out/（含 out/sub）
        f.save('out.bin')          # 整个树序列化成一个二进制文件

    支持目录结构映射、键值存取、序列化保存/加载；因为整棵树常驻内存，也**没有**
    ``close`` / ``flush`` 之类的接口（写盘见 :meth:`write` / :meth:`save`）。单位、
    索引、所有权与已知缺陷见模块文档。

    Modified by DeepSeek, 2026-11-20: 补类文档 —— C++ 是"字符串 + 子映射树"、
    不是 mmap、没有 close/flush、典型用法，并把细节指向模块文档。
    """
    core.use(c_void_p, 'new_fmap')
    core.use(None, 'del_fmap', c_void_p)

    def __init__(self, data: Optional[str] = None, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """创建（或包装）一个文件映射节点。

        参数按下面的顺序生效（**不是**互斥的全部组合）：

        Args:
            data (str, optional): 初始内容；非 ``str`` 时按 ``f'{data}'`` 转成
                字符串再写入本节点的 ``_Mydata``。
            path (str, optional): 要读取的磁盘路径；给字符串时构造完调用
                :meth:`read`（文件 → 内容，目录 → 子节点）。
            handle (c_void_p, optional): 已有内核句柄；给出时**借用**（不新建、
                不释放），``data`` / ``path`` 被忽略。

        Raises:
            AssertionError: 给了 ``handle`` 时**必定**触发
                ``assert data is not None and path is not None``——这行断言的条件
                与消息（"data and path must be None if handle is provided"）相反，
                是 Python 侧的笔误。所以 ``FileMap(handle=...)``（包括
                :meth:`get` 的返回路径）目前必失败；异常信息就是上面那句消息。

        Notes:
            ``handle`` 为空时先 ``new_fmap()`` 建空节点（``data == ''``、
            ``is_dir == False``），再按 ``data`` → ``path`` 的顺序赋值/读取。

        Modified by DeepSeek, 2026-11-20: 补三者的生效顺序、非 str 的转换、
            以及"传 handle 必抛 AssertionError"这一实测缺陷（原文档只说忽略其他
            参数）。
        """
        super().__init__(handle, core.new_fmap, core.del_fmap)
        if handle is None:
            if data is not None:
                self.data = data
            if isinstance(path, str):
                self.load(path)
        else:
            assert data is not None and path is not None, "data and path must be None if handle is provided"

    core.use(c_bool, 'fmap_is_dir', c_void_p)

    @property
    def is_dir(self) -> bool:
        """当前节点是否"目录"（即是否有子节点）。

        Returns:
            bool: ``!_Mysub.empty()``——只要 ``set`` 过一个键就为 True，
                与 ``data`` 是否有内容无关；空节点返回 False。

        Modified by DeepSeek, 2026-11-20: 补判据（有没有子节点）、与 data 无关。
        """
        return core.fmap_is_dir(self.handle)

    core.use(c_bool, 'fmap_has_key', c_void_p, c_char_p)

    def has_key(self, key: str) -> bool:
        """检查当前节点是否有名为 ``key`` 的子节点。

        Args:
            key (str): 子节点键名。

        Returns:
            bool: 存在返回 True（等价于 ``key in _Mysub``）；**不检查**
                ``_Mydata``，所以"内容非空但没有子节点"时依然返回 False。

        Modified by DeepSeek, 2026-11-20: 补"只查子节点、不看 data"。
        """
        return core.fmap_has_key(self.handle, make_c_char_p(key))

    core.use(c_void_p, 'fmap_get', c_void_p, c_char_p)

    def get(self, key: str) -> Optional['FileMap']:
        """取名为 ``key`` 的子映射（**当前实现不可用**，见下）。

        Args:
            key (str): 子节点键名。

        Returns:
            FileMap | None: 正常情况应返回子映射（借用父对象的内部指针）；但按
                现在的代码路径，这个函数**不会正常返回**。

        Raises:
            AssertionError: 键存在时——内核返回子映射指针后要构造
                ``FileMap(handle=...)``，而 ``__init__`` 里那句断言必然失败。
            RuntimeError: 键不存在时——内核 ``filemap_ty::get`` 的
                ``ZML_VERIFY(it != _Mysub.end())`` 失败，``core.run`` 抛
                ``RuntimeError``，本层的 ``if handle:`` 分支根本走不到。

        Notes:
            即"键存在抛 AssertionError、键不存在抛 RuntimeError"，**原文档说的
            "找不到可能返回 None"并不成立**。要读子项，可先用 :meth:`write` 把树
            写到磁盘，再用 :meth:`read` / :meth:`load` 重新载入。

        Modified by DeepSeek, 2026-11-20: 更正"找不到返回 None"的说法 —— 实测
            两种情况都抛异常（断言缺陷 + 内核断言），并给出替代读法。
        """
        handle = core.fmap_get(self.handle, make_c_char_p(key))
        if handle:
            return FileMap(handle=handle)
        else:
            return None

    core.use(None, 'fmap_set', c_void_p, c_void_p, c_char_p)

    def set(self, key: str, fmap: Union[str, 'FileMap', Any]):
        """设置/覆盖一个子节点。

        Args:
            key (str): 子节点键名（同名会**覆盖**原有子节点）。
            fmap (str | FileMap | Any): 给出 :class:`FileMap` 时按值**拷贝**它的
                内容（``insert`` = ``_Mysub[key] = fmap``，之后再改传入对象不影响
                本节点）；其他类型会先包成 ``FileMap(data=fmap)``，即用 ``str()``
                后的文本作内容（数字 42 → 文件内容 ``"42"``）。

        Returns:
            None

        Raises:
            AssertionError: 构造包装用 FileMap 失败时（实际不会发生）。

        Notes:
            写入后本节点 ``is_dir`` 变 True；子节点的内容不会与外部对象共享。

        Example:
            # 设置文本内容
            fmap.set('config', 'value')
            # 设置嵌套映射
            sub_fmap = FileMap()
            fmap.set('subdir', sub_fmap)

        Modified by DeepSeek, 2026-11-20: 补按值拷贝（不与外部对象共享）、非
            FileMap 会被 str() 后存、同名覆盖、写入后 is_dir 变 True。
        """
        if isinstance(fmap, FileMap):
            core.fmap_set(self.handle, fmap.handle, make_c_char_p(key))
        else:
            fmap = FileMap(data=fmap)
            assert isinstance(fmap, FileMap), "Failed to create FileMap from data"
            core.fmap_set(self.handle, fmap.handle, make_c_char_p(key))

    core.use(None, 'fmap_erase', c_void_p, c_char_p)

    def erase(self, key: str):
        """删除名为 ``key`` 的子节点（连带它的内容与子树）。

        Args:
            key (str): 子节点键名。

        Returns:
            None

        Notes:
            内核 ``filemap_ty::erase`` 先 ``find`` 再 ``erase``：键不存在时**静默
            不做任何事**（不报错、不抛异常）。删除后如果不再有别的子节点，
            ``is_dir`` 变回 False；之前借用的子映射指针（``get`` 的返回值）失效。

        Modified by DeepSeek, 2026-11-20: 补"键不存在时静默"、is_dir 可能变回
            False、旧子映射指针失效。
        """
        core.fmap_erase(self.handle, make_c_char_p(key))

    core.use(None, 'fmap_write', c_void_p, c_char_p)

    def write(self, path: str):
        """把当前节点写到磁盘（文件或目录）。

        Args:
            path (str): 目标路径。没有子节点 → 写成一个文件，内容是
                ``_Mydata``；有子节点 → 当作目录，逐个 ``path/键名`` 递归写
                （整棵树的父子关系变成目录层级）。

        Returns:
            None

        Notes:
            * 父目录不存在会**自动创建**（C++ 里用 ``zml::filepath`` →
              ``path::create_parent``）；
            * 写文件用 ``std::ofstream(..., std::ios::binary)``，直接把窄字符串
              路径交给标准库（**不走** ``boost::nowide``，与 :meth:`save` /
              :meth:`load` 不同），非 ASCII 路径有打不开的风险；
            * 异常在 C++ 里被 ``try/catch`` 吞掉、只打印到 ``std::cout``，
              所以本方法**不会**抛 ``RuntimeError``——失败是静默的（要确认结果
              就看文件是否真的出现）。

        Modified by DeepSeek, 2026-11-20: 补文件/目录两种行为、自动建父目录、
            非 UTF-8 路径、失败静默（不抛异常）。
        """
        core.fmap_write(self.handle, make_c_char_p(path))

    core.use(None, 'fmap_read', c_void_p, c_char_p)

    def read(self, path: str):
        """从磁盘读取内容到当前节点（**先清空自己**）。

        Args:
            path (str): 源路径。普通文件 → 整份字节读进 ``_Mydata``；
                目录 → 每个条目读成一个子节点（键名 = 文件名，递归）。

        Returns:
            None

        Raises:
            AttributeError / TypeError: 只有 ``path`` 不是 ``str`` 时在
                ``make_c_char_p`` 处才会出现；路径问题不会抛异常。

        Notes:
            内核 ``filemap_ty::read`` 一进来就 ``_Mydata.clear();
            _Mysub.clear()``，所以**路径不存在时会把原内容清空**然后静默返回
            （异常被 ``try/catch`` 吞掉并打印到 ``std::cout``）。此外本方法不做
            ``check_ipath``（不像 :meth:`load`），不会提前断言文件存在。

        Modified by DeepSeek, 2026-11-20: 补"先清空"、路径不存在时清空且静默、
            与 load 的 check_ipath 差异。
        """
        core.fmap_read(self.handle, make_c_char_p(path))

    core.use(None, 'fmap_save', c_void_p, c_char_p)

    def save(self, path: str):
        """把整棵树序列化保存成一个文件（二进制）。

        Args:
            path (str): 保存路径；父目录不存在会自动创建。只有 ``str`` 才会真的
                保存，其他类型静默忽略。

        Returns:
            None

        Raises:
            AssertionError: 扩展名是 ``.txt`` 或 ``.xml``（大小写不敏感）——本层
                显式禁止这两种，因为内核会按扩展名选文本/XML 归档，而 FileMap
                只打算存二进制。实测断言消息为空字符串，异常类型是
                ``AssertionError``。
            RuntimeError: 文件打不开或 boost 序列化失败（内核记录错误 →
                ``core.run`` 抛 ``RuntimeError``）。

        Notes:
            * 内核 ``fmap_save`` 是 ``archive::write(path, *p_self)``，格式仍由
              扩展名决定——本层只挡 ``.txt`` / ``.xml`` 两个字面扩展名，所以
              ``.text``、``.xml.bak`` 这类仍会被内核当文本/XML 归档，而
              ``.bin`` / 无扩展名是二进制；
            * 二进制归档**不能**在 Windows 与 Linux 之间互相读取；
            * 保存的是整棵树（``_Mydata`` + ``_Mysub``），加载用 :meth:`load`。

        Modified by DeepSeek, 2026-11-20: 补"只拦 .txt/.xml"的确切规则（`.text`
            仍会走文本归档）、父目录、非 str 静默、RuntimeError、二进制不跨平台。
        """
        if isinstance(path, str):
            ext = os.path.splitext(path)[-1].lower()
            assert ext != '.txt' and ext != '.xml'
            make_parent(path)
            core.fmap_save(self.handle, make_c_char_p(path))

    core.use(None, 'fmap_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的树（**替换**当前内容）。

        Args:
            path (str): 已存在的文件路径；格式由扩展名决定（与 :meth:`save`
                写入时一致，否则反序列化失败）。

        Returns:
            None

        Raises:
            AssertionError: ``path`` 不是 ``str``，或文件不存在
                （:func:`zmlx.exts._utils.check_ipath`，在调内核之前）。
            RuntimeError: 反序列化失败（扩展名与内容不符、文件损坏、版本不兼容）。

        Notes:
            加载会整体覆盖本节点的 ``_Mydata`` 与 ``_Mysub``；之前用
            :attr:`buffer` / ``get`` 拿到的借用视图全部失效。只有 ``str`` 才会
            真的加载。

        Modified by DeepSeek, 2026-11-20: 补"替换"语义、前置断言、借用视图失效、
            格式须与保存时一致。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.fmap_load(self.handle, make_c_char_p(path))

    core.use(c_char_p, 'fmap_get_char_p', c_void_p)

    @property
    def data(self) -> str:
        """本节点的字节内容（按 UTF-8 解码成 ``str``）。

        Returns:
            str: ``_Mydata`` 的内容；空节点为 ``''``。非 UTF-8 字节会解码失败
                （内核只给出 ``const char*``，本层直接 ``.decode()``）。

        Notes:
            只读"本节点自己的内容"——子节点的内容要用 ``get``（当前不可用）或
            写盘后重读。

        Modified by DeepSeek, 2026-11-20: 补"只是本节点内容"、空节点为 ''、
            非 UTF-8 会解码失败。
        """
        return core.fmap_get_char_p(self.handle).decode()

    core.use(None, 'fmap_set_char_p', c_void_p, c_char_p)

    @data.setter
    def data(self, value: Union[str, Any]):
        """设置本节点的字节内容。

        Args:
            value (Any): 非 ``str`` 会先 ``f'{value}'`` 转成字符串（所以
                ``f.data = 42`` 得到 ``'42'``）。

        Returns:
            None

        Notes:
            直接覆盖 ``_Mydata``（相当于 ``get_data() = str``），**不动**子节点；
            之前 :attr:`buffer` 拿到的 ``String`` 视图可能因此失效（``std::string``
            重新分配）。

        Modified by DeepSeek, 2026-11-20: 补非 str 的转换、只改本节点内容、
            buffer 视图失效。
        """
        if not isinstance(value, str):
            value = f'{value}'
        core.fmap_set_char_p(self.handle, make_c_char_p(value))

    core.use(c_void_p, 'fmap_get_data', c_void_p)

    @property
    def buffer(self) -> String:
        """本节点内容的可读写"视图"（:class:`zmlx.exts._str.String`）。

        Returns:
            String: 内核 ``std::string &`` 的包装，**借用**、不拥有内存：
                ``buffer.size`` / ``buffer.to_str()`` 读它，``buffer.assign(...)``
                会**就地改写本节点的内容**（实测 ``f.data = 'abc'`` 后
                ``f.buffer.assign('xy')``，``f.data`` 变成 ``'xy'``）。

        Notes:
            句柄是 ``core.fmap_get_data`` 返回的 ``&get_data()`` 指针，所以：

            * 本节点被释放，或 ``read`` / ``load`` / ``data=`` 让 ``std::string``
              重新分配之后，这个 ``String`` 就悬空了；
            * 它是 ``String``，不是 ``bytes``/``bytearray``；非 UTF-8 内容经
              ``to_str()`` 解码会失败。

        Modified by DeepSeek, 2026-11-20: 补"借用视图、assign 会改父内容"、
            失效时机与非 UTF-8 的问题。
        """
        return String(handle=core.fmap_get_data(self.handle))

    core.use(None, 'fmap_clone', c_void_p, c_void_p)

    def clone(self, other: Optional['FileMap']) -> 'FileMap':
        """把另一个 FileMap 的内容**深拷贝**到当前对象（覆盖）。

        Args:
            other (FileMap | None): 源对象；``None`` 时什么也不做。

        Returns:
            FileMap: self（便于链式调用）。

        Raises:
            AssertionError: ``other`` 既不是 None 也不是 :class:`FileMap`。

        Notes:
            内核 ``fmap_clone`` 就是 ``*p_self = *p_other``：``_Mydata`` 与整个
            ``_Mysub`` 树都被复制一份，两个对象此后互不影响；本对象原来的内容被
            丢弃。`other is self` 也安全（自赋值）。

        Modified by DeepSeek, 2026-11-20: 补深拷贝语义（整棵树）、覆盖、None 时
            空操作、自赋值安全。
        """
        if other is not None:
            assert isinstance(other, FileMap)
            core.fmap_clone(self.handle, other.handle)
        return self
