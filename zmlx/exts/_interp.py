"""插值绑定（Interp1/Interp2/Interp3）.

本模块是内核插值表的 **ctypes 绑定层**：采样、查找、外推、序列化都由 ``zml.dll``
完成，Python 侧不含插值算法（唯一例外是 ``Interp1.create`` 的采样在 Python 侧自己做，
见该方法的 Note）。发布包不含 C++，数值行为以 DLL/头文件为准。

C++ 对应关系::

    Python 类        C++ 类型                                     DLL 导出
    Interp1          zml::linterp1d<double, double>              zml/dll/exports/interp1.h
    Interp2          zml::linterp2d<double, double, double>      zml/dll/exports/interp2.h
    Interp3          zml::linterp3d<double, double, double,
                                     double>                     zml/dll/exports/interp3.h
    Tensor2Interp2   zml::linterp2d<double, double,
                                     zml::tensor2_ty>            zml/dll/exports/tensor2interp2.h
    Tensor3Interp3   zml::linterp3d<double, double, double,
                                     zml::tensor3_ty>            zml/dll/exports/tensor3interp3.h

类模板的实现都在 ``zml/linterp.h``（``linterp1d`` / ``linterp2d`` / ``linterp3d``）。

数据布局与索引规则
------------------
``linterp1d`` 内部只有两个 ``std::vector<double>``（``_Myvx`` / ``_Myvv``），
**x 与 y 的长度组合决定语义**（``zml/linterp.h`` 的 ``create_linear_interp``，第 469 行）：

1. ``len(y) == 1`` —— 常值表：``vx`` 被清空，任何 x 都返回该值；
2. ``len(x) == 2 且 len(y) > 2`` —— **等距表**：``x[0]`` 是起点，``x[1] - x[0]`` 是
   **步长**，节点数 = ``len(y)``，有效域 = ``[x[0], x[0] + (len(y)-1) * 步长]``
   （所以 ``x[1]`` 不是终点）；内核只校验 ``abs(x[1] - x[0]) > 1e-100``，步长为负即反向轴；
3. 其他 —— **逐点表**：内核用 ``std::map`` 把 (x, y) **按 x 升序重排**，并丢弃与前一
   节点间距 ``<= 1e-100`` 的重复点；要求 ``len(x) == len(y) >= 2``，否则内核报错。
   因此无序的 x 也能用，**不必**预先递增（注意 2 点表走这条，不是等距表）。

``linterp2d`` / ``linterp3d`` 是**嵌套的一维表**：``linterp2d`` 内部是
``linterp1d<double, linterp1d<double, VTy>>``，``linterp3d`` 再套一层。即 x 方向是外层、
y 方向是每个 x 节点上的内层、z 方向在最内层；二维/三维的 y、z 有效域取所有内层表有效域
的**交集**（``zml/linterp.h`` 的 ``update_yrange`` / ``update_zrange``）。

越界策略（``interp*_get`` 的 ``no_external`` 形参，``zml/dll/exports/interp1.h:114``）
-------------------------------------------------------------------------------
* ``no_external=True``（Python 侧默认）→ 走 ``get_no_external``：**先把坐标夹进有效域**
  再插值（``linear_interp_no_external``，``zml/linterp.h:411``），端点外为**常数**；
* ``no_external=False`` → 走 ``get``：直接用首/末两节点做**线性外推**（不检查范围）。
* 有效域由 ``get_valid_range`` 给出（``zml/linterp.h:360``）。注意**常值表**的有效域是
  ``numeric_limits<double>::min()/max()``，即 ``(≈2.2e-308, ≈1.8e308)``，**不是 ±∞**；
  于是常值表的 ``is_inner(0.0)`` / 负坐标返回 False（取值本身不受影响）。

单位
----
``Interp1/2/3`` 只做纯数值插值，**自身不带单位**，单位完全由使用者约定。本仓库的既有
约定：FluDef 的 p-T 物性表 x = 压力 P (Pa)、y = 温度 T (K)、z = 物性值（见下）。

内存/所有权
-----------
各类都是 ``HasHandle``：构造时 ``new_*`` 分配、``__del__`` 时 ``del_*`` 释放；
``handle=`` 只**包装**已有指针，不接管所有权（不会释放）。``to_fmap()`` 返回**新的**
``FileMap``（归 Python 侧所有）；``from_fmap()`` 只读取、不持有。

异常/断言
---------
Python 侧的 ``assert`` → ``AssertionError``（如 ``check_ipath`` 检查文件是否存在）；
内核的 ``ZML_VERIFY`` 失败会抛 ``std::runtime_error``，被 ``ZML_CATCH`` 记进错误队列，
``core.run()``（``zmlx/exts/_dll.py``）在调用返回后 ``check_error()`` → Python 侧抛
**RuntimeError**。常见触发点：对空表 ``get`` / ``to_evenly_spaced``、``set_xy`` 的 x 与
y 长度不等、``to_fmap(fmt=...)`` 传非法格式。

格式串（``save`` / ``load`` / ``to_fmap`` / ``from_fmap``）
--------------------------------------------------------
``save`` / ``load`` 的格式**由文件扩展名决定**（``zml/archive.h`` 的 ``get_format``）：
扩展名含 ``txt``/``text`` → 文本；含 ``xml`` → xml；其他（含无扩展名）→ boost 二进制。
boost 二进制是**平台/编译器相关**的，Windows 与 Linux 之间不能互读；文本与 xml 可以。
``to_fmap`` / ``from_fmap`` 的 ``fmt`` 必须显式是 ``'text'`` / ``'txt'`` / ``'xml'`` /
``'binary'`` 之一（内核 ``ZML_VERIFY``，其他值 → RuntimeError）。路径按 UTF-8 传给内核
（``make_c_char_p``），``save`` 前会用 ``make_parent`` 建目录。

与 tfc / FluDef 的关系
----------------------
* **流体物性表**：``FluDef`` 的 ``den`` / ``vis`` 就是 ``Interp2`` —— ``zml/fluid.h``
  第 1432/1449 行的 ``get_den()`` / ``get_vis()`` 返回 ``linterp2d<double, double, double>``。
  内核取值用 ``pt2den.get_no_external(max(1e-3, P), T)``（``zml/seepage/update_den.h:181``）
  和 ``pt2vis.get_no_external(P, T)``（``zml/seepage/update_vis.h:50``）：即 **x=P、y=T**，
  且**越界夹到边界**。``zmlx/fluids/ch4.py`` 的 ``Interp2().create(p_min, 0.1e6, p_max, ...)``
  是标准写法。
* **相渗/折减曲线**：``zmlx.krs.create_krf(as_interp=True)`` 返回 ``Interp1``，可直接作
  ``tfc.create(gr=...)``；内核取值用 ``gr.get_no_external(sf)``
  （``zml/seepage/update_cond.h:91``，同样夹到边界）。

示例::

    from zmlx.exts import Interp1, Interp2

    # 一维：离散点（内核会按 x 排序）
    f = Interp1(x=[0.0, 1.0, 2.0], y=[0.0, 1.0, 4.0])
    f.get(1.5)          # 2.5    —— 标量进，float 出
    f.get([0.5, 1.5])   # [0.5, 2.5] —— 可迭代进，list 出
    f.get(5.0)          # 4.0    —— no_external=True，夹到端点（常数外延）
    f.get(5.0, False)   # 13.0   —— 线性外推

    # 二维：x = 压力 (Pa)，y = 温度 (K)，越界夹到边界
    vis = Interp2()
    vis.create(1e6, 5e5, 40e6, 280.0, 10.0, 1000.0, lambda p, t: 1e-3 * (1 + p / 1e7))
    vis.get(10e6, 300.0)     # == vis(10e6, 300.0) == 2e-3
    vis.get(1e9, 300.0)      # 夹到 p = 40e6，等于 5e-3

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 模块文档补 C++ 出处（linterp.h 与各 exports 头）、
    三种内部表示与索引规则、越界/常值域、格式串与扩展名规则、异常通道、
    与 tfc/FluDef（p-T 表、gr 曲线）的关系及示例。
"""
from ctypes import POINTER, c_double, c_void_p, c_char_p, c_size_t, c_bool, CFUNCTYPE
from typing import Tuple, Iterable, Callable, Optional

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._tensor import Tensor2, Tensor3
from zmlx.exts._utils import HasHandle, const_f64_ptr, make_parent, check_ipath
from zmlx.exts._vec import Vector


class Interp1(HasHandle):
    """映射 C++ 类：``zml::linterp1d<double, double>``（``zml/linterp.h:532``）。

    一维线性插值表 ``y = f(x)``。三种内部表示由 ``len(x)`` / ``len(y)`` 决定
    （常值表 / 等距表 / 逐点表，详见模块文档），数据全部存放在 DLL 侧，Python 只持句柄。

    * 取值：``get(x)`` / ``self(x)`` —— 标量进 float 出，可迭代进 list 出；
    * 越界：默认 ``no_external=True`` 夹到端点，``False`` 时线性外推；
    * 单位：无（纯数值），单位由使用者约定；
    * 所有权：构造时 ``new_interp1``，``__del__`` 时 ``del_interp1``；
      ``handle=`` 包装已有指针时不接管所有权。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/行号、三种表示、取值与越界约定、
        单位与所有权（原为两行泛述）。
    """
    core.use(c_void_p, 'new_interp1')
    core.use(None, 'del_interp1', c_void_p)

    def __init__(self, xmin=None, dx=None, x=None, y=None, value=None,
                 path=None, handle=None):
        """初始化一维插值对象。

        Args:
            xmin (float, optional): 均匀分布数据的起始 x 值。
            dx (float, optional): 均匀分布数据的步长。
            x (Vector/list, optional): 离散数据点的 x 坐标集合。
            y (Vector/list, optional): 离散数据点的 y 值集合。
            value (float, optional): 常数值插值。
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。

        Note:
            执行顺序是：先按 ``handle`` 建/包装句柄，再 ``set(...)``，最后（若给了
            ``path``）``load(path)`` —— 所以 ``path`` 的内容**覆盖** ``set`` 的结果。
            只给 ``value``（或只给标量 ``y``）会建成常值表，细节见 ``set``。
            ``handle`` 非 None 时不接管所有权，也不会再调用 ``set`` / ``load``。

        Modified by DeepSeek, 2026-11-20: 补参数组合与执行顺序、handle 的所有权语义。
        """
        super().__init__(handle, core.new_interp1, core.del_interp1)
        if handle is None:
            self.set(xmin=xmin, dx=dx, x=x, y=y, value=value)
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'interp1_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将插值数据序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。

        Note:
            格式**由扩展名决定**（不是由参数），规则见模块文档；文件已存在会被覆盖。
            路径按 UTF-8 交给内核（``make_c_char_p``），内核再用 ``boost::nowide`` 打开，
            所以 Windows 下中文路径可用；写失败（目录不可写等）→ 内核断言 → RuntimeError。

        Modified by DeepSeek, 2026-11-20: 补「格式由扩展名决定、覆盖写、UTF-8 路径、
            失败走 RuntimeError」。
        """
        if isinstance(path, str):
            make_parent(path)
            core.interp1_save(self.handle, make_c_char_p(path))

    core.use(None, 'interp1_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的插值数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。

        Note:
            会先用 ``check_ipath`` 断言文件存在（否则 ``AssertionError``），再按**扩展名**
            选格式读入；扩展名与实际内容不符（例如把 xml 存成 ``.dat``）会让 boost 反序列化
            失败 → 内核错误 → ``RuntimeError``。读入内容**整体替换**当前表。

        Modified by DeepSeek, 2026-11-20: 补存在性断言、格式不匹配的后果与「整体替换」。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.interp1_load(self.handle, make_c_char_p(path))

    core.use(None, 'interp1_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'interp1_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary') -> FileMap:
        """将插值数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。

        Note:
            ``fmt`` 必须是 ``'text'`` / ``'txt'`` / ``'xml'`` / ``'binary'`` 之一，
            **不能**留空或写别的（内核 ``ZML_VERIFY`` → RuntimeError；与 ``save`` 不同，
            这里没有扩展名可推断）。返回的 ``FileMap`` 是内存里的字节流，不落盘。

        Modified by DeepSeek, 2026-11-20: 补 fmt 的合法取值、非法值报错与「不落盘」。
        """
        fmap = FileMap()
        core.interp1_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从 FileMap 中读取序列化的插值数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Note:
            ``fmt`` 必须与**写入时**一致（同样是 ``text``/``txt``/``xml``/``binary``），
            否则 boost 反序列化会失败 → RuntimeError。``fmap`` 里没有数据（新建的空
            FileMap）时内核会报错；Python 侧只 ``assert isinstance(fmap, FileMap)``。

        Modified by DeepSeek, 2026-11-20: 补 fmt 必须与写入一致、空 FileMap 与断言归属。
        """
        assert isinstance(fmap, FileMap)
        core.interp1_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """获取插值数据的二进制序列化表示。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """从二进制序列化数据加载插值。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'interp1_set', c_void_p, POINTER(c_double), c_size_t, POINTER(c_double), c_size_t)

    def set_xy(self, x, y):
        """
        用 (x, y) 两组数据重新设置插值（覆盖旧数据）。

        语义由**长度组合**决定（内核 ``create_linear_interp``，``zml/linterp.h:469``）：

        * ``len(y) == 1``：常值表，``x`` 被忽略（可传空列表）；
        * ``len(x) == 2 且 len(y) > 2``：等距表，``x[0]`` 是起点、``x[1] - x[0]`` 是
          **步长**（不是终点），节点数 = ``len(y)``；
        * 其他：逐点表，内核按 x 升序**排序**并丢弃间距 ``<= 1e-100`` 的重复点，
          所以 ``x`` 不必预先递增，但要求 ``len(x) == len(y) >= 2``。

        Args:
            x: 自变量序列（**不必**递增，内核会排序；只有等距表才把前两项当起点+步长）。
            y: 对应的函数值序列，除常值表外长度必须与 ``x`` 相同。

        Raises:
            RuntimeError: 内核断言失败（如 ``len(x) != len(y)`` 且不属于上面两种特例）。

        Modified by DeepSeek, 2026-11-20: 补 Args 与长度约束（原为 8 字）。
        Modified by DeepSeek, 2026-11-20: 纠正「x 必须递增」（内核会排序去重），补三种
            长度组合的含义、等距表的 x[1] 是步长、以及 RuntimeError。
        """
        core.interp1_set(self.handle, const_f64_ptr(x), len(x), const_f64_ptr(y), len(y))

    def set(self, xmin=None, dx=None, x=None, y=None, value=None):
        """设置插值数据，支持多种初始化方式。

        调用方式：
        1. 离散数据点模式: set(x=Vector_x, y=Vector_y)
        2. 均匀分布模式: set(xmin=起始值, dx=步长, y=Vector_y)
        3. 常数值模式: set(value=常数值) 或 set(y=常数值)

        Args:
            xmin (float, optional): 均匀分布数据的起始 x 值。
            dx (float, optional): 均匀分布数据的步长。
            x (Vector/list): 离散数据点的 x 坐标集合。
            y (Vector/list/float): 数据点的 y 值集合或常数值。
            value (float, optional): 常数值插值。

        Note:
            分支优先级（先命中先返回）：
            ① ``x`` 与 ``y`` 都给 → ``set_xy(x, y)``；
            ② ``xmin`` / ``dx`` / ``y`` 都给 → ``set_xy([xmin, xmin + dx], y)``，
              等价于内核的 ``set(xmin, dx, vv)``：``len(y) > 2`` 时按**等距表**解释
              （``dx`` 是步长），``len(y) == 2`` 时就是这两个端点，``len(y) == 1`` 时
              退化为常值表；
            ③ 只给 ``y`` → ``set_xy([], [y])``（常值表）；
            ④ 只给 ``value`` → 同常值表。
            四个条件都不满足时**什么也不做**（不报错、也不清空旧数据）。

        Modified by DeepSeek, 2026-11-20: 补分支优先级、②的等距语义与「都不满足时 no-op」。
        Modified by DeepSeek, 2026-11-20: 修正②的说法——按 ``len(y)`` 分别退化为等距表/
            两端点/常值表，而不是无条件等距。
        """
        if x is not None and y is not None:
            self.set_xy(x, y)
            return
        if xmin is not None and dx is not None and y is not None:
            self.set_xy([xmin, xmin + dx], y)
            return
        if y is not None:
            self.set_xy([], [y])
            return
        if value is not None:
            self.set_xy([], [value])
            return

    def create(self, xmin: float, dx: float, xmax: float, get_value: Callable[[float], float]):
        """通过回调函数创建插值数据。

        Args:
            xmin (float): 插值区间的最小 x 值。
            dx (float): 采样步长。
            xmax (float): 插值区间的最大 x 值。
            get_value (Callable): 函数指针，格式为 y = get_value(x)。

        Note:
            需要保证 xmin < xmax 且 dx > 0（这两个是 Python 侧 ``assert``）。

            ⚠️ 采样在 **Python 侧**完成（这里不调用内核的 ``create_linterp``）：
            ``n = int((xmax - xmin) / dx) + 1``、实际步长 ``(xmax - xmin) / n``，
            但只采 ``i = 0 .. n-1`` 共 **n** 个点，因此最后一个采样点是
            ``xmax - (xmax - xmin) / n``，**没有覆盖到 xmax**；表的有效域是
            ``[xmin, xmax - 步长]``，``is_inner(xmax)`` 为 False。内核的
            ``create_linterp``（``zml/linterp.h:1172``）用 ``for_range`` 采 n+1 个点、
            两端都覆盖，``Interp2.create`` / ``Interp3.create`` 走的就是内核那条路。

        Modified by DeepSeek, 2026-11-20: 补 Python 侧自采样与内核 for_range 的差异
            （末点不到 xmax），给出实际有效域。
        """
        assert xmin < xmax and dx > 0
        n = int((xmax - xmin) / dx) + 1
        dx = (xmax - xmin) / n
        vx = [xmin, xmin + dx]
        vy = [get_value(xmin + dx * i) for i in range(n)]
        self.set_xy(vx, vy)

    core.use(c_bool, 'interp1_empty', c_void_p)

    def is_empty(self):
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return core.interp1_empty(self.handle)

    @property
    def empty(self):
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return self.is_empty()

    core.use(None, 'interp1_clear', c_void_p)

    def clear(self):
        """
        清空插值数据（之后 ``is_empty()`` 为 True）。

        Modified by DeepSeek, 2026-11-20: 补「之后为空」的说明（原为 7 字）。
        """
        core.interp1_clear(self.handle)

    core.use(None, 'interp1_get_vx', c_void_p, c_void_p)
    core.use(None, 'interp1_get_vy', c_void_p, c_void_p)

    def get_data(self, x=None, y=None):
        """获取插值数据的拷贝。

        对应内核的 ``interp1_get_vx`` / ``interp1_get_vy``（``get_vx()`` / ``get_vy()``
        的绑定）：把内部 ``_Myvx`` / ``_Myvv`` **整段拷进**给定的 ``Vector``。

        Args:
            x (Vector, optional): 用于接收 x 坐标数据的 Vector 对象。
            y (Vector, optional): 用于接收 y 值数据的 Vector 对象。

        Returns:
            tuple: 包含 x 和 y 数据的 Vector 对象元组。

        Note:
            返回的 ``Vector`` 是**副本**，改它不影响插值表；常值表的 ``x`` 长度为 0
            （长度 1 的 ``y``），等距表返回的 ``x`` 只有 2 个元素 ``[起点, 起点+步长]``，
            不是全部节点的坐标。传进来的 ``Vector`` 会先被清空再填（不是追加）。

        Modified by DeepSeek, 2026-11-20: 补「拷贝/副本」、常值表与等距表的 x 形态、
            以及传入 Vector 会被整体替换。
        """
        if not isinstance(x, Vector):
            x = Vector()
        if not isinstance(y, Vector):
            y = Vector()
        core.interp1_get_vx(self.handle, x.handle)
        core.interp1_get_vy(self.handle, y.handle)
        return x, y

    core.use(c_double, 'interp1_get', c_void_p, c_double, c_bool)

    def get(self, x, no_external=True):
        """执行插值计算。

        Args:
            x (float/Iterable): 要计算插值的 x 坐标或坐标集合。
            no_external (bool, optional): 是否禁止外推。默认为 True。

        Returns:
            float/list: 插值结果。输入为单个值时返回 float，输入为集合时返回 list。

        Note:
            * 是否走"集合"分支只看 ``isinstance(x, Iterable)``，即对象**必须有**
              ``__iter__``：``list`` / ``tuple`` / ``np.ndarray`` 可以；
            * ⚠️ ``Vector`` 没有 ``__iter__``（只有 ``__getitem__``/``__len__``），
              ``isinstance(v, Iterable)`` 为 False，传进来会走标量分支、由 ctypes 抛
              ``ArgumentError`` —— 请先 ``v.to_list()``；
            * ``no_external=True`` 时坐标夹进有效域（端点外为**常数**），``False`` 时
              用首/末两节点**线性外推**（``get(5, False)`` 可能远大于端点值）；
            * 空表（``is_empty()`` 为 True）调用会触发内核断言 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补返回类型的判定依据与 Vector 陷阱、越界策略的
            具体差别、空表报错。
        """
        if isinstance(x, Iterable):
            return [core.interp1_get(self.handle, scale, no_external) for scale in x]
        else:
            return core.interp1_get(self.handle, x, no_external)

    def __call__(self, *args, **kwargs):
        """使实例可调用，等效于 get 方法。"""
        return self.get(*args, **kwargs)

    core.use(c_bool, 'interp1_is_inner', c_void_p, c_double)

    def is_inner(self, x):
        """检查给定 x 坐标是否在插值区间内。

        Args:
            x (float): 要检查的 x 坐标。

        Returns:
            bool: 如果在区间内返回 True，否则返回 False。

        Note:
            判定用的是 ``get_valid_range``（``zml/linterp.h:360``）给出的有效域，
            与 ``xrange()`` 一致。**常值表**的有效域是 ``numeric_limits<double>::min()/
            max()``（≈2.2e-308 ~ ≈1.8e308），所以常值表 ``is_inner(0.0)`` / 负值返回
            False，但取值仍然是那个常数。

        Modified by DeepSeek, 2026-11-20: 补常值表有效域的特殊性（0/负值不算 inner）。
        """
        return core.interp1_is_inner(self.handle, x)

    core.use(c_double, 'interp1_get_xmin', c_void_p)
    core.use(c_double, 'interp1_get_xmax', c_void_p)

    def xrange(self) -> Tuple[float, float]:
        """获取插值区间的 x 范围。

        Returns:
            tuple: (xmin, xmax) 组成的元组。

        Note:
            内核 ``get_xrange()``（``zml/linterp.h:652``）的返回值：
            逐点表是 ``(第一个节点, 最后一个节点)``；等距表是
            ``(x0, x0 + 步长 * (len(y) - 1))``；**常值表**是
            ``(≈2.2e-308, ≈1.8e308)``（``numeric_limits<double>::min()/max()``），
            不是 ``(-inf, +inf)``。空表调用会触发内核断言 → ``RuntimeError``
            （DLL 的 catch 分支虽返回 ``1e100`` / ``-1e100``，但错误已经入队，
            ``core.run`` 会先抛异常，看不到那个哨兵值）。

        Modified by DeepSeek, 2026-11-20: 补三种表示的具体返回值、常值表的数值特点，
            以及空表实际是抛 RuntimeError（而不是返回哨兵）。
        """
        return core.interp1_get_xmin(self.handle), core.interp1_get_xmax(self.handle)

    core.use(None, 'interp1_to_evenly_spaced', c_void_p, c_size_t, c_size_t)

    def to_evenly_spaced(self, nmin=100, nmax=1000):
        """将插值数据转换为均匀间隔格式以加速查找。

        Args:
            nmin (int, optional): 最小采样点数。默认为 100。
            nmax (int, optional): 最大采样点数。默认为 1000。

        Returns:
            Interp1: 当前对象（支持链式调用）。

        Note:
            已经是等距表时是 **no-op**；否则重采样为 ``num + 1`` 个节点的等距表，其中
            ``num = clamp(len(y) * 5, nmin, nmax)``（``zml/linterp.h:658`` 的
            ``to_evenly_spaced``），区间取原表 ``xrange()``，重采样会**损失精度**。
            空表调用会触发内核断言 → ``RuntimeError``（``is_evenly_spaced`` 里有
            ``ZML_VERIFY(!vy.empty())``）。

        Modified by DeepSeek, 2026-11-20: 补 num 的计算式、no-op 条件、精度损失与空表报错。
        """
        core.interp1_to_evenly_spaced(self.handle, nmin, nmax)
        return self

    core.use(None, 'interp1_clone', c_void_p, c_void_p)

    def clone(self, other: 'Interp1') -> 'Interp1':
        """克隆另一个插值对象的数据到当前对象。

        Args:
            other (Interp1): 要克隆的插值对象。

        Returns:
            Interp1: 当前对象（支持链式调用）。
        """
        if other is not None:
            assert isinstance(other, Interp1)
            core.interp1_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'Interp1':
        """创建当前对象的深拷贝。

        Returns:
            Interp1: 新的插值对象实例。
        """
        result = Interp1()
        result.clone(self)
        return result

    core.use(None, 'interp1_iadd', c_void_p, c_double)

    def __iadd__(self, value):
        """实现 += 操作，将值添加到所有 y 坐标上。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 当前对象（支持链式调用）。
        """
        core.interp1_iadd(self.handle, value)
        return self

    core.use(None, 'interp1_imul', c_void_p, c_double)

    def __imul__(self, value):
        """实现 *= 操作，将值乘以所有 y 坐标上。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 当前对象（支持链式调用）。
        """
        core.interp1_imul(self.handle, value)
        return self

    def __add__(self, value):
        """
        实现加法操作，将当前对象的值加上指定值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        result = self.get_copy()
        result += value
        return result

    def __radd__(self, value):
        """
        实现右加法操作，将指定值加上当前对象的值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        return self + value

    def __mul__(self, value):
        """
        实现乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        result = self.get_copy()
        result *= value
        return result

    def __rmul__(self, value):
        """
        实现右乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        return self * value


class Interp2(HasHandle):
    """映射 C++ 类：``zml::linterp2d<double, double, double>``（``zml/linterp.h:737``）。

    二维线性插值表 ``z = f(x, y)``。内部是**嵌套的一维表**：x 方向为外层表，每个 x
    节点上挂一个 y 方向的一维表；y 的有效域取所有内层表有效域的交集。数据全在 DLL 侧，
    Python 只持句柄。

    * 取值：``get(x, y)`` / ``self(x, y)``，返回 float；越界策略同 ``Interp1``
      （``no_external=True`` 两个方向分别夹到边界，``False`` 线性外推）；
    * 典型用途：**FluDef 的 p-T 物性表**（x = 压力 P/Pa，y = 温度 T/K），内核用
      ``get_no_external`` 取值，见模块文档与 ``zmlx/fluids/ch4.py``；
    * 采样：``create(...)`` 走内核 ``create_linterp``，n+1 个点覆盖满 [min, max]，
      实际步长 ``(max - min) / n`` 略小于传入的 dx（见 ``create`` 的 Note）；
    * 单位：无（纯数值）；所有权与异常同 ``Interp1``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/行号、嵌套结构、与 FluDef p-T 表的
        关系、采样与越界约定（原为一句泛述）。
    """
    core.use(c_void_p, 'new_interp2')
    core.use(None, 'del_interp2', c_void_p)

    def __init__(self, path=None, handle=None):
        """初始化二维插值对象。

        Args:
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。
        """
        super().__init__(handle, core.new_interp2, core.del_interp2)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'interp2_save', c_void_p, c_char_p)

    def save(self, path):
        """将插值数据序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.interp2_save(self.handle, make_c_char_p(path))

    core.use(None, 'interp2_load', c_void_p, c_char_p)

    def load(self, path):
        """从文件加载序列化的插值数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.interp2_load(self.handle, make_c_char_p(path))

    core.use(None, 'interp2_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'interp2_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary') -> FileMap:
        """将插值数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。
        """
        fmap = FileMap()
        core.interp2_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从 FileMap 中读取序列化的插值数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
            默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.interp2_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """获取插值数据的二进制序列化表示。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """从二进制序列化数据加载插值。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'interp2_create', c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double, c_void_p)

    def create(self, xmin, dx, xmax, ymin, dy, ymax, get_value):
        """通过回调函数创建二维插值数据。

        Args:
            xmin (float): X 轴最小值。
            dx (float): X 轴采样步长。
            xmax (float): X 轴最大值。
            ymin (float): Y 轴最小值。
            dy (float): Y 轴采样步长。
            ymax (float): Y 轴最大值。
            get_value (callable): 回调函数，格式为 z = get_value(x, y)。

        Note:
            - 当 xmin == xmax 或 dx == 0 时，在 X 方向上视为常数场
            - 当 ymin == ymax 或 dy == 0 时，在 Y 方向上视为常数场
            - 上述"常数场"的判据是内核的 ``abs(dx) < 1e-30`` 或
              ``abs(xmin - xmax) < 1e-30``（``zml/linterp.h:1177`` 的 ``create_linterp``），
              所以 ``dx=0`` 与 ``xmin==xmax`` 等价；任一方向为常数时该方向只剩 1 个采样
            - ``get_value`` 被包成 ``CFUNCTYPE``（C 函数指针）只在**本次调用期间**有效：
              内核会同步把 ``(n_x+1) * (n_y+1)`` 个采样点全部调完，回调里可以安全用闭包
            - 上面的 ``assert`` 是 Python 侧前置检查（``AssertionError``）；内核另有自己的
              ``ZML_VERIFY``（→ ``RuntimeError``）
            - ⚠️ ``dx`` / ``dy`` 只是**采样密度的期望值**（内核会取整、并优先
              保证**[xmin, xmax] 两端**都被采样）。实际采样网格因此是
              ``n = int((xmax - xmin) / dx) + 1`` 段、步长
              ``(xmax - xmin) / n``，**略小于**传入的 dx。
              （v1.10.3 之前内核把传入的 dx 当成实际步长写进了插值器，导致
              整条轴被压缩 ``(n-1)/n`` —— 陡函数可有两位数百分比的偏差。）
              内核注释见 ``zml/linterp.h`` 的 ``__step_of_range``。

        Modified by DeepSeek, 2026-11-20: 补常数场的准确判据、回调生命周期、断言归属，
            并给原有的 dx 说明补 C++ 出处（``__step_of_range``）。
        """
        assert xmin <= xmax and dx >= 0
        assert ymin <= ymax and dy >= 0
        kernel = CFUNCTYPE(c_double, c_double, c_double)
        core.interp2_create(self.handle, xmin, dx, xmax, ymin, dy, ymax, kernel(get_value))

    @staticmethod
    def create_const(value: float) -> 'Interp2':
        """创建常数值插值场。

        用 ``create(xmin=0, dx=0, xmax=0, ymin=0, dy=0, ymax=0, ...)`` 走内核的
        常数分支（``abs(dx) < 1e-30``，``zml/linterp.h:1177``），因此内部是"常值表"
        而不是一个网格：``xrange()`` / ``yrange()`` 返回
        ``(≈2.2e-308, ≈1.8e308)``（``numeric_limits<double>::min()/max()``），
        ``is_inner(0.0, 0.0)`` 为 False，但任何坐标取值都得到 ``value``。

        Args:
            value (float): 常数值。

        Returns:
            Interp2: 创建的常数值插值对象。

        Modified by DeepSeek, 2026-11-20: 补内部实现路径、有效域的特殊数值与 is_inner 行为。
        """
        f = Interp2()
        f.create(xmin=0, dx=0, xmax=0, ymin=0, dy=0, ymax=0, get_value=lambda *args: value)
        return f

    core.use(c_bool, 'interp2_empty', c_void_p)

    def is_empty(self) -> bool:
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return core.interp2_empty(self.handle)

    @property
    def empty(self) -> bool:
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return self.is_empty()

    core.use(None, 'interp2_clear', c_void_p)

    def clear(self):
        """
        清空插值数据（之后 ``is_empty()`` 为 True）。

        Modified by DeepSeek, 2026-11-20: 补「之后为空」的说明（原为 7 字）。
        """
        core.interp2_clear(self.handle)

    core.use(c_double, 'interp2_get', c_void_p, c_double, c_double, c_bool)

    def get(self, x, y, no_external=True):
        """获取指定坐标点的插值结果。

        Args:
            x (float): X 坐标值。
            y (float): Y 坐标值。
            no_external (bool, optional): 是否禁止外推。默认为 True。

        Returns:
            float: 插值计算结果。

        Note:
            二维是**嵌套插值**（双线性）：``no_external=True`` 时 x 先夹进外层有效域、
            y 再在内层表里各自夹取，所以域外取值等于最近的边界值（不是整体拒绝，
            也不会报错）；``no_external=False`` 时两层都用首/末节点线性外推。
            空表调用会触发内核断言 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补「两方向分别夹取/外推」与空表报错。
        """
        return core.interp2_get(self.handle, x, y, no_external)

    def __call__(self, *args, **kwargs):
        """使实例可调用，等效于 get 方法。"""
        return self.get(*args, **kwargs)

    core.use(c_bool, 'interp2_is_inner', c_void_p, c_double, c_double)

    def is_inner(self, x, y):
        """判断坐标点是否在插值域内部。

        Args:
            x (float): X 坐标值。
            y (float): Y 坐标值。

        Returns:
            bool: 如果坐标在有效域内返回 True，否则返回 False。
        """
        return core.interp2_is_inner(self.handle, x, y)

    core.use(c_double, 'interp2_get_xmin', c_void_p)
    core.use(c_double, 'interp2_get_xmax', c_void_p)
    core.use(c_double, 'interp2_get_ymin', c_void_p)
    core.use(c_double, 'interp2_get_ymax', c_void_p)

    def xrange(self) -> Tuple[float, float]:
        """获取 X 轴的有效范围。

        Returns:
            tuple: (xmin, xmax) 组成的元组。
        """
        return core.interp2_get_xmin(self.handle), core.interp2_get_xmax(self.handle)

    def yrange(self) -> Tuple[float, float]:
        """获取 Y 轴的有效范围。

        Returns:
            tuple: (ymin, ymax) 组成的元组。
        """
        return core.interp2_get_ymin(self.handle), core.interp2_get_ymax(self.handle)

    core.use(None, 'interp2_clone', c_void_p, c_void_p)

    def clone(self, other: 'Interp2') -> 'Interp2':
        """克隆另一个插值对象的数据到当前对象。

        Args:
            other (Interp2): 要克隆的插值对象。

        Returns:
            Interp2: 当前对象（支持链式调用）。
        """
        if other is not None:
            assert isinstance(other, Interp2)
            core.interp2_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'Interp2':
        """创建当前对象的深拷贝。

        Returns:
            Interp2: 新的插值对象实例。
        """
        result = Interp2()
        result.clone(self)
        return result

    core.use(None, 'interp2_iadd', c_void_p, c_double)

    def __iadd__(self, value: float) -> 'Interp2':
        """实现 += 操作，将值添加到所有 z 坐标上。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp2: 当前对象（支持链式调用）。
        """
        core.interp2_iadd(self.handle, value)
        return self

    core.use(None, 'interp2_imul', c_void_p, c_double)

    def __imul__(self, value: float) -> 'Interp2':
        """实现 *= 操作，将值乘以所有 z 坐标上。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp2: 当前对象（支持链式调用）。
        """
        core.interp2_imul(self.handle, value)
        return self

    def __add__(self, value: float) -> 'Interp2':
        """
        实现加法操作，将当前对象的值加上指定值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        result = self.get_copy()
        result += value
        return result

    def __radd__(self, value: float) -> 'Interp2':
        """
        实现右加法操作，将指定值加上当前对象的值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        return self + value

    def __mul__(self, value: float) -> 'Interp2':
        """
        实现乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        result = self.get_copy()
        result *= value
        return result

    def __rmul__(self, value: float) -> 'Interp2':
        """
        实现右乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        return self * value


class Interp3(HasHandle):
    """映射 C++ 类：``zml::linterp3d<double, double, double, double>``
    （``zml/linterp.h:922``）。

    三维线性（三线性）插值表 ``w = f(x, y, z)``。内部是三层嵌套的一维表
    （x → y → z），y、z 的有效域取所有内层表有效域的交集。数据全在 DLL 侧。

    * 取值：``get(x, y, z)`` / ``self(x, y, z)``，返回 float；越界策略同 ``Interp1``；
    * 采样：``create(...)`` 走内核 ``create_linterp``（``zml/linterp.h:1233``），
      每个方向 n+1 个点覆盖满 [min, max]；某方向 ``min == max`` 或步长为 0 时该方向
      退化为常数；
    * 单位：无（纯数值，常用于空间标量场，如温度 K、压力 Pa）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型/行号、三层嵌套与采样/常数退化规则
        （原为一句泛述）。
    """
    core.use(c_void_p, 'new_interp3')
    core.use(None, 'del_interp3', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """初始化三维插值对象。

        Args:
            path (str, optional): 从文件加载数据的路径。
            handle: 已有的句柄。如果提供，则忽略其他参数。
        """
        super().__init__(handle, core.new_interp3, core.del_interp3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'interp3_save', c_void_p, c_char_p)

    def save(self, path: str):
        """将插值数据序列化保存到文件。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读。
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台。
            - 其他：二进制格式，最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取。

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.interp3_save(self.handle, make_c_char_p(path))

    core.use(None, 'interp3_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化的插值数据。

        根据文件扩展名确定文件格式（txt、xml 和二进制），请参考 `save` 函数。

        Args:
            path (str): 加载文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.interp3_load(self.handle, make_c_char_p(path))

    core.use(None, 'interp3_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'interp3_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """将插值数据序列化到 FileMap 中。

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。
        """
        fmap = FileMap()
        core.interp3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """从 FileMap 中读取序列化的插值数据。

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.interp3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """获取插值数据的二进制序列化表示。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """从二进制序列化数据加载插值。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'interp3_create', c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_void_p)

    def create(self, xmin, dx, xmax, ymin, dy, ymax, zmin, dz, zmax,
               get_value):
        """通过回调函数创建三维插值数据。

        Args:
            xmin (float): X 轴最小值。
            dx (float): X 轴采样步长。
            xmax (float): X 轴最大值。
            ymin (float): Y 轴最小值。
            dy (float): Y 轴采样步长。
            ymax (float): Y 轴最大值。
            zmin (float): Z 轴最小值。
            dz (float): Z 轴采样步长。
            zmax (float): Z 轴最大值。
            get_value (callable): 回调函数，格式为 value = get_value(x, y, z)。

        Note:
            - 当某轴的 min == max 或步长 == 0 时，该方向视为常数场（内核判据是
              ``abs(dx) < 1e-30`` 或 ``abs(xmin - xmax) < 1e-30``，``zml/linterp.h:1177``）
            - 需要保证 xmin <= xmax, ymin <= ymax, zmin <= zmax（Python 侧 assert）
            - 步长 dx/dy/dz 必须 >= 0；注意内核只在 ``xmin < xmax`` 时要求步长 ``> 0``
              （``zml/for_range.h`` 的 ``for_range``），所以 ``dx == 0`` 是合法的常数分支
            - ⚠️ 采样点数 = 各方向 ``n_i + 1`` 的乘积（``n_i = int((max-min)/dx_i) + 1``），
              内存与耗时随 ``dx`` 减小呈**立方**增长：三维网格只会更吃内存
            - ``get_value`` 是本次调用期间有效的 C 函数指针，内核同步调完所有采样点

        Modified by DeepSeek, 2026-11-20: 补常数分支的准确判据、步长 0 的合法性、
            立方级内存增长与回调生命周期。
        """
        assert xmin <= xmax and dx >= 0
        assert ymin <= ymax and dy >= 0
        assert zmin <= zmax and dz >= 0
        kernel = CFUNCTYPE(c_double, c_double, c_double, c_double)
        core.interp3_create(self.handle, xmin, dx, xmax, ymin, dy, ymax, zmin,
                            dz, zmax,
                            kernel(get_value))

    @staticmethod
    def create_const(value: float) -> 'Interp3':
        """创建常数值插值场。

        用三个方向都取 ``min = max = dx = 0`` 走内核的常数分支，因此 ``xrange()`` /
        ``yrange()`` / ``zrange()`` 返回 ``(≈2.2e-308, ≈1.8e308)``
        （``numeric_limits<double>::min()/max()``），``is_inner`` 对 0 坐标为 False，
        但任何坐标取值都得到 ``value``。

        Args:
            value (float): 常数值。

        Returns:
            Interp3: 创建的常数值插值对象。

        Modified by DeepSeek, 2026-11-20: 补内部实现路径与有效域的特殊数值。
        """
        f = Interp3()
        f.create(xmin=0, dx=0, xmax=0,
                 ymin=0, dy=0, ymax=0,
                 zmin=0, dz=0, zmax=0, get_value=lambda *args: value)
        return f

    core.use(c_bool, 'interp3_empty', c_void_p)

    def is_empty(self) -> bool:
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return core.interp3_empty(self.handle)

    @property
    def empty(self) -> bool:
        """检查插值数据是否为空。

        Returns:
            bool: 如果插值数据为空返回 True，否则返回 False。
        """
        return self.is_empty()

    core.use(None, 'interp3_clear', c_void_p)

    def clear(self):
        """
        清空插值数据（之后 ``is_empty()`` 为 True）。

        Modified by DeepSeek, 2026-11-20: 补「之后为空」的说明（原为 7 字）。
        """
        core.interp3_clear(self.handle)

    core.use(c_double, 'interp3_get', c_void_p, c_double, c_double, c_double, c_bool)

    def get(self, x, y, z, no_external=True):
        """获取三维空间点的插值结果。

        Args:
            x (float): X 坐标值。
            y (float): Y 坐标值。
            z (float): Z 坐标值。
            no_external (bool, optional): 是否禁止外推。默认为 True。

        Returns:
            float: 插值计算结果。

        Note:
            三维是三层嵌套插值：``no_external=True`` 时 x、y、z **分别**夹到各自有效域
            再插值（域外等于最近的边界值，不报错）；``False`` 时逐层线性外推。
            空表调用会触发内核断言 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补三个方向分别夹取/外推与空表报错。
        """
        return core.interp3_get(self.handle, x, y, z, no_external)

    def __call__(self, *args, **kwargs):
        """使实例可调用，等效于 get 方法。"""
        return self.get(*args, **kwargs)

    core.use(c_bool, 'interp3_is_inner', c_void_p, c_double, c_double, c_double)

    def is_inner(self, x, y, z):
        """判断坐标点是否在插值域内部。

        Args:
            x (float): X 坐标值。
            y (float): Y 坐标值。
            z (float): Z 坐标值。

        Returns:
            bool: 如果坐标在有效域内返回 True，否则返回 False。
        """
        return core.interp3_is_inner(self.handle, x, y, z)

    core.use(c_double, 'interp3_get_xmin', c_void_p)
    core.use(c_double, 'interp3_get_xmax', c_void_p)
    core.use(c_double, 'interp3_get_ymin', c_void_p)
    core.use(c_double, 'interp3_get_ymax', c_void_p)
    core.use(c_double, 'interp3_get_zmin', c_void_p)
    core.use(c_double, 'interp3_get_zmax', c_void_p)

    def xrange(self) -> Tuple[float, float]:
        """获取 X 轴的有效范围。

        Returns:
            tuple: (xmin, xmax) 组成的元组。
        """
        return core.interp3_get_xmin(self.handle), core.interp3_get_xmax(self.handle)

    def yrange(self) -> Tuple[float, float]:
        """获取 Y 轴的有效范围。

        Returns:
            tuple: (ymin, ymax) 组成的元组。
        """
        return core.interp3_get_ymin(self.handle), core.interp3_get_ymax(self.handle)

    def zrange(self) -> Tuple[float, float]:
        """获取 Z 轴的有效范围。

        Returns:
            tuple: (zmin, zmax) 组成的元组。
        """
        return core.interp3_get_zmin(self.handle), core.interp3_get_zmax(self.handle)

    core.use(None, 'interp3_clone', c_void_p, c_void_p)

    def clone(self, other: 'Interp3') -> 'Interp3':
        """克隆另一个插值对象的数据到当前对象。

        Args:
            other (Interp3): 要克隆的插值对象。

        Returns:
            Interp3: 当前对象（支持链式调用）。
        """
        if other is not None:
            assert isinstance(other, Interp3)
            core.interp3_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'Interp3':
        """创建当前对象的深拷贝。

        Returns:
            Interp3: 新的插值对象实例。
        """
        result = Interp3()
        result.clone(self)
        return result

    core.use(None, 'interp3_iadd', c_void_p, c_double)

    def __iadd__(self, value):
        """实现 += 操作，将值添加到所有 z 坐标上。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp3: 当前对象（支持链式调用）。
        """
        core.interp3_iadd(self.handle, value)
        return self

    core.use(None, 'interp3_imul', c_void_p, c_double)

    def __imul__(self, value):
        """实现 *= 操作，将值乘以所有 z 坐标上。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp3: 当前对象（支持链式调用）。
        """
        core.interp3_imul(self.handle, value)
        return self

    def __add__(self, value):
        """
        实现加法操作，将当前对象的值加上指定值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        result = self.get_copy()
        result += value
        return result

    def __radd__(self, value):
        """
        实现右加法操作，将指定值加上当前对象的值。

        Args:
            value (float): 要添加的值。

        Returns:
            Interp1: 新的插值对象，包含相加后的值。
        """
        return self + value

    def __mul__(self, value):
        """
        实现乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        result = self.get_copy()
        result *= value
        return result

    def __rmul__(self, value):
        """
        实现右乘法操作，将当前对象的值乘以指定值。

        Args:
            value (float): 要乘以的值。

        Returns:
            Interp1: 新的插值对象，包含相乘后的值。
        """
        return self * value


class Tensor2Interp2(HasHandle):
    """映射 C++ 类：``zml::linterp2d<double, double, zml::tensor2_ty>``
    （``zml/dll/exports/tensor2interp2.h:15``）。

    二维空间中的**张量场**：``T = f(x, y)``，插值结果是 ``Tensor2``。内核按**分量**
    逐一套用二维线性插值（``tensor2_ty(f(x,y,0), f(x,y,1), f(x,y,2))``，
    即 ``xx`` / ``yy`` / ``xy`` 三个分量各自插值），内部结构与 ``Interp2`` 相同
    （x 外层、y 内层）。

    * 取值：``get(x, y, no_external=True, value=None)`` 返回 ``Tensor2``；
    * 采样：``create(xmin, dx, xmax, ymin, dy, ymax, get_value)``，回调签名是
      ``get_value(x, y, i) -> float``（``i = 0/1/2`` 依次为 xx/yy/xy），
      **返回值是 float，不是 Tensor2**；
    * 与 ``Interp2`` 的差异：**没有** ``clear`` 与 ``is_empty()`` —— 只有 ``empty``
      属性（C++ 侧同样没有导出 clear，判断空表请用 ``empty``）；
    * 单位：无（纯数值）；应力 Pa / 应变无量纲由使用者约定。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、逐分量语义、回调签名的要点、
        与 Interp2 的接口差异（原为一句泛述）。
    """
    core.use(c_void_p, 'new_tensor2interp2')
    core.use(None, 'del_tensor2interp2', c_void_p)

    def __init__(self, path: str = None, handle: Optional[c_void_p] = None):
        """初始化二维张量插值对象。

        Args:
            path (str, optional): 从文件加载数据的路径。
            handle (c_void_p, optional): 已有的C句柄。如果提供，则忽略其他参数。
        """
        super().__init__(handle, core.new_tensor2interp2, core.del_tensor2interp2)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'tensor2interp2_save', c_void_p, c_char_p)

    def save(self, path: str):
        """序列化保存插值数据。

        支持以下文件格式：
            - `.txt`(扩展名部分包含txt关键词即可)：跨平台，基本不可读
            - `.xml`(扩展名部分包含xml关键词即可)：特定可读性，文件体积最大，读写速度最慢，跨平台
            - 其他：二进制格式（最快且最小，但跨平台兼容性差）

        Args:
            path (str): 保存文件的路径

        Note:
            这里**不会**抛 ``ValueError``：``path`` 不是 ``str`` 时直接静默不写；
            格式由扩展名决定（见模块文档），写失败才由内核断言 → ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 删除不存在的 ``ValueError``，补「非 str 静默跳过」
            与格式由扩展名决定。
        """
        if isinstance(path, str):
            make_parent(path)
            core.tensor2interp2_save(self.handle, make_c_char_p(path))

    core.use(None, 'tensor2interp2_load', c_void_p, c_char_p)

    def load(self, path: str):
        """从文件加载序列化数据。

        根据扩展名自动判断文件格式（txt/xml/二进制）

        Args:
            path (str): 加载文件的路径

        Raises:
            AssertionError: 文件不存在（``check_ipath`` 断言，**不是** ``FileNotFoundError``）

        Modified by DeepSeek, 2026-11-20: 纠正异常类型（原写 FileNotFoundError，实际是
            check_ipath 的 AssertionError）。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.tensor2interp2_load(self.handle, make_c_char_p(path))

    core.use(None, 'tensor2interp2_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'tensor2interp2_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """将插值数据序列化到FileMap。

        Args:
            fmt (str, optional): 序列化格式，可选 'text'/'xml'/'binary'，默认二进制

        Returns:
            FileMap: 包含序列化数据的文件映射对象
        """
        fmap = FileMap()
        core.tensor2interp2_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """从FileMap反序列化数据。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射对象
            fmt (str, optional): 序列化格式，需与写入时一致，可选 'text'/'xml'/'binary'，
                默认二进制

        Raises:
            AssertionError: ``fmap`` 不是 ``FileMap``（Python 侧 ``assert``，
                **不是** ``TypeError``）

        Modified by DeepSeek, 2026-11-20: 纠正异常类型（原写 TypeError，实际是 assert）。
        """
        assert isinstance(fmap, FileMap)
        core.tensor2interp2_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """获取二进制格式的序列化表示。

        Returns:
            FileMap: 二进制格式的文件映射对象
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """从二进制FileMap加载数据。

        Args:
            value (FileMap): 包含二进制数据的文件映射对象
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'tensor2interp2_create',
             c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double, c_void_p)

    def create(self, xmin, dx, xmax, ymin, dy, ymax, get_value):
        """通过回调函数创建插值场。

        Args:
            xmin (float): X轴最小值
            dx (float): X轴采样步长（0 表示该方向常数；正常采样应 > 0）
            xmax (float): X轴最大值（需≥xmin）
            ymin (float): Y轴最小值
            dy (float): Y轴采样步长（0 表示该方向常数；正常采样应 > 0）
            ymax (float): Y轴最大值（需≥ymin）
            get_value (callable): 回调，签名为
                ``def get_value(x: float, y: float, i: int) -> float``；``i = 0/1/2``
                依次对应张量的 ``xx`` / ``yy`` / ``xy`` 分量（内核按
                ``tensor2_ty(f(x,y,0), f(x,y,1), f(x,y,2))`` 组装，
                ``zml/dll/exports/tensor2interp2.h:75``）。**返回 float，不是 Tensor2**。

        Note:
            - 当xmin=xmax或ymin=ymax时创建常数字段（判据是内核的
              ``abs(dx) < 1e-30`` 或 ``abs(min - max) < 1e-30``，``zml/linterp.h:1177``）
            - 步长过小会导致采样点数 ``(n_x+1)*(n_y+1)`` 暴涨（每个采样点存一个
              ``linterp1d`` 对象），内存/耗时会失控，不是"溢出"报错
            - 回调是本次调用期间有效的 C 函数指针，内核同步调完所有采样点
            - 这里**没有** Python 侧 assert（``Interp2.create`` 有），非法范围由内核断言
              → ``RuntimeError``

        Modified by DeepSeek, 2026-11-20: 纠正回调签名（原写「返回 Tensor2」的两参回调），
            补常数字段判据、内存增长的来源、回调生命周期与断言归属。
        """
        kernel = CFUNCTYPE(c_double, c_double, c_double, c_size_t)
        core.tensor2interp2_create(
            self.handle, xmin, dx, xmax, ymin, dy, ymax,
            kernel(get_value))

    core.use(c_bool, 'tensor2interp2_empty', c_void_p)

    @property
    def empty(self) -> bool:
        """检查插值场是否为空。

        Returns:
            bool: True表示未初始化，False表示已载入数据
        """
        return core.tensor2interp2_empty(self.handle)

    core.use(None, 'tensor2interp2_get',
             c_void_p, c_void_p,
             c_double, c_double, c_bool)

    def get(self, x, y, no_external=True, value=None):
        """获取指定坐标点的张量值。

        Args:
            x (float): X坐标
            y (float): Y坐标
            no_external (bool, optional): 是否禁止外推（默认True，禁用外推）
            value (Tensor2, optional): 用于存储结果的张量对象

        Returns:
            Tensor2: 插值结果张量（就是传入的 ``value``；未传时新建一个）

        Raises:
            RuntimeError: 空表 / 内核断言失败（**不会**因为坐标越界而报错）

        Note:
            越界：``no_external=True``（默认）把 x、y 分别夹到有效域（域外为常数），
            ``False`` 时线性外推 —— **不存在** ``ValueError``。
            结果是**原地写入** ``value`` 并返回同一个对象，复用 buffer 时注意别名
            （``core.tensor2interp2_get`` 只写不读，见 ``zml/dll/exports/tensor2interp2.h:97``）。

        Modified by DeepSeek, 2026-11-20: 纠正「越界抛 ValueError」（实际是夹取/外推），
            补返回值即入参 value、原地写入语义与错误来源。
        """
        if value is None:
            value = Tensor2()
        core.tensor2interp2_get(self.handle, value.handle, x, y, no_external)
        return value

    def __call__(self, *args, **kwargs):
        """使实例可调用，等效于get方法。"""
        return self.get(*args, **kwargs)

    core.use(c_bool, 'tensor2interp2_is_inner', c_void_p, c_double, c_double)

    def is_inner(self, x, y):
        """判断坐标是否在有效插值域内。

        Args:
            x (float): X坐标
            y (float): Y坐标

        Returns:
            bool: True表示在有效域内，False表示在外部
        """
        return core.tensor2interp2_is_inner(self.handle, x, y)

    core.use(c_double, 'tensor2interp2_get_xmin', c_void_p)
    core.use(c_double, 'tensor2interp2_get_xmax', c_void_p)
    core.use(c_double, 'tensor2interp2_get_ymin', c_void_p)
    core.use(c_double, 'tensor2interp2_get_ymax', c_void_p)

    def xrange(self) -> Tuple[float, float]:
        """获取X轴的有效范围。

        Returns:
            tuple: (xmin, xmax) 组成的元组
        """
        return core.tensor2interp2_get_xmin(self.handle), core.tensor2interp2_get_xmax(self.handle)

    def yrange(self) -> Tuple[float, float]:
        """获取Y轴的有效范围。

        Returns:
            tuple: (ymin, ymax) 组成的元组
        """
        return core.tensor2interp2_get_ymin(self.handle), core.tensor2interp2_get_ymax(self.handle)


class Tensor3Interp3(HasHandle):
    """映射 C++ 类：``zml::linterp3d<double, double, double, zml::tensor3_ty>``
    （``zml/dll/exports/tensor3interp3.h:15``）。

    三维空间中的**二阶张量场**（``Tensor3``，不是"三阶张量"）：``T = f(x, y, z)``。
    内核按分量逐一套用三层线性插值，内部是 x → y → z 的嵌套一维表。

    * 取值：``get(x, y, z, no_external=True, value=None)`` 返回 ``Tensor3``；
    * 采样：``create(...)`` 的回调是 ``get_value(x, y, z, i) -> float``，
      ``i = 0..5`` 依次为 ``xx, yy, zz, xy, yz, zx``
      （``zml/dll/exports/tensor3interp3.h:75``）；
    * ``create_constant`` 用 ±1e10 的立方体近似常值场（见该方法的 Note）；
    * 单位：无（纯数值）；应力 Pa / 应变无量纲由使用者约定。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、纠正「三阶张量」（实为三维二阶张量）、
        分量顺序与回调签名（原为一句）。
    """
    core.use(c_void_p, 'new_tensor3interp3')
    core.use(None, 'del_tensor3interp3', c_void_p)

    def __init__(self, path=None, handle=None):
        """初始化三维张量插值器。

        Args:
            path (str, optional): 数据文件路径，支持序列化文件加载
            handle: 已有句柄，用于包装现有底层对象
        """
        super().__init__(handle, core.new_tensor3interp3, core.del_tensor3interp3)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'tensor3interp3_save', c_void_p, c_char_p)

    def save(self, path):
        """保存插值器数据到文件。

        Args:
            path (str): 文件保存路径，扩展名决定格式(.txt/.xml/其他=二进制)
        """
        if isinstance(path, str):
            make_parent(path)
            core.tensor3interp3_save(self.handle, make_c_char_p(path))

    core.use(None, 'tensor3interp3_load', c_void_p, c_char_p)

    def load(self, path):
        """从文件加载插值器数据。

        Args:
            path (str): 文件路径，自动根据扩展名识别格式
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.tensor3interp3_load(self.handle, make_c_char_p(path))

    core.use(None, 'tensor3interp3_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'tensor3interp3_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """序列化到文件映射对象。

        Args:
            fmt (str): 序列化格式，text/xml/binary

        Returns:
            FileMap: 包含序列化数据的文件映射对象
        """
        fmap = FileMap()
        core.tensor3interp3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt='binary'):
        """从文件映射对象加载数据。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射
            fmt (str): 必须与写入时的序列化格式一致
        """
        assert isinstance(fmap, FileMap)
        core.tensor3interp3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """二进制序列化访问接口(property形式)。"""
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制序列化数据加载（``from_fmap(value, fmt='binary')`` 的简写）。

        Args:
            value (FileMap): 包含**二进制**格式数据的 FileMap 对象（必须与
                ``to_fmap('binary')`` / ``fmap`` 读出的格式一致）。

        Modified by DeepSeek, 2026-11-20: 新增本 setter 的 docstring（此前只有 getter 有）。
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'tensor3interp3_create',
             c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double, c_void_p)

    def create(self, xmin, dx, xmax, ymin, dy, ymax, zmin, dz, zmax, get_value):
        """创建插值场。

        Args:
            xmin (float): X轴最小值
            dx (float): X轴步长（0 表示该方向常数；正常采样应 > 0）
            xmax (float): X轴最大值
            ymin (float): Y轴最小值
            dy (float): Y轴步长（0 表示该方向常数；正常采样应 > 0）
            ymax (float): Y轴最大值
            zmin (float): Z轴最小值
            dz (float): Z轴步长（0 表示该方向常数；正常采样应 > 0）
            zmax (float): Z轴最大值
            get_value (callable): 回调，签名为
                ``def get_value(x: float, y: float, z: float, i: int) -> float``；
                ``i = 0..5`` 依次是 ``xx, yy, zz, xy, yz, zx``（内核按此顺序组装
                ``tensor3_ty(...)``，``zml/dll/exports/tensor3interp3.h:75``）。
                每个采样点会被调用 6 次。

        Note:
            某方向的 ``min == max`` 或步长为 0 时该方向退化为常数
            （判据是内核的 ``abs(dx) < 1e-30`` 或 ``abs(min - max) < 1e-30``，
            ``zml/linterp.h:1177``）；``xmin <= xmax``、步长 ``>= 0`` 这里**没有** Python
            侧 assert，非法输入由内核断言 → ``RuntimeError``。
            ⚠️ 采样点数是各方向 ``n_i + 1`` 的**乘积**（``n_i = int((max-min)/dx_i)+1``），
            ``dx`` 减半就是 8 倍内存，别用细网格建常值场。

        Modified by DeepSeek, 2026-11-20: 纠正「步长需 > 0」（0 表示该方向常数），补 6 个
            分量序号、立方级内存增长与断言归属。
        """
        kernel = CFUNCTYPE(c_double, c_double, c_double, c_double, c_size_t)
        core.tensor3interp3_create(self.handle, xmin, dx, xmax,
                                   ymin, dy, ymax,
                                   zmin, dz, zmax,
                                   kernel(get_value))

    def create_constant(self, value):
        """创建常数值张量场。

        实际调用 ``create(-1e10, 1e10, 1e10, ...)``（三个方向相同），内核 ``for_range``
        得到每个方向 **4 个**节点、恰好覆盖 ``[-1e10, 1e10]``，所以这是一个 4×4×4 的
        采样网格而不是真正的"常数对象"：``xrange()`` / ``yrange()`` / ``zrange()`` 返回
        ``(-1e10, 1e10)``，坐标超出该范围时 ``is_inner`` 为 False，但
        ``no_external=True`` 会夹回边界、结果仍是这个常数。

        Args:
            value (Tensor3|tuple): 张量值，支持Tensor3对象或6元素元组
                （顺序必须是 ``xx, yy, zz, xy, yz, zx``，与 ``Tensor3`` 构造参数一致）

        Modified by DeepSeek, 2026-11-20: 补「±1e10 / 4 个节点/轴」的实际采样、
            张量分量的顺序要求与 is_inner 的边界行为。
        """
        if isinstance(value, Tensor3):
            value = (value[(0, 0)], value[(1, 1)],
                     value[(2, 2)], value[(0, 1)],
                     value[(1, 2)], value[(2, 0)])

        def get_value(x, y, z, i):
            assert 0 <= i < 6
            return value[i]

        vmax = 1e10
        self.create(-vmax, vmax, vmax, -vmax, vmax, vmax, -vmax, vmax, vmax, get_value)

    core.use(c_bool, 'tensor3interp3_empty', c_void_p)

    @property
    def empty(self):
        """检查插值器是否为空。

        Returns:
            bool: True表示未初始化数据
        """
        return core.tensor3interp3_empty(self.handle)

    core.use(None, 'tensor3interp3_get',
             c_void_p, c_void_p,
             c_double, c_double, c_double, c_bool)

    def get(self, x, y, z, no_external=True, value=None):
        """获取空间点的张量插值。

        Args:
            x (float): X坐标
            y (float): Y坐标
            z (float): Z坐标
            no_external (bool): 是否禁用外推（默认 True）
            value (Tensor3, optional): 存储结果的张量对象

        Returns:
            Tensor3: 插值结果张量（就是传入的 ``value``；未传时新建一个）

        Note:
            越界：``no_external=True`` 时三个坐标分别夹到有效域（域外为常数），
            ``False`` 时线性外推；空表调用会触发内核断言 → ``RuntimeError``。
            结果是**原地写入** ``value`` 并返回同一个对象。
            六个分量的顺序见 ``create_constant`` / ``Tensor3`` 的构造参数。

        Modified by DeepSeek, 2026-11-20: 补返回值即入参 value、原地写入、越界策略、
            空表报错与分量顺序指引。
        """
        if value is None:
            value = Tensor3()
        core.tensor3interp3_get(
            self.handle, value.handle, x, y, z, no_external)
        return value

    def __call__(self, *args, **kwargs):
        """调用接口，等效于get方法。"""
        return self.get(*args, **kwargs)

    core.use(c_bool, 'tensor3interp3_is_inner', c_void_p, c_double, c_double, c_double)

    def is_inner(self, x, y, z):
        """判断坐标是否在插值域内。

        Returns:
            bool: True表示坐标在有效域内
        """
        return core.tensor3interp3_is_inner(self.handle, x, y, z)

    core.use(c_double, 'tensor3interp3_get_xmin', c_void_p)
    core.use(c_double, 'tensor3interp3_get_xmax', c_void_p)
    core.use(c_double, 'tensor3interp3_get_ymin', c_void_p)
    core.use(c_double, 'tensor3interp3_get_ymax', c_void_p)
    core.use(c_double, 'tensor3interp3_get_zmin', c_void_p)
    core.use(c_double, 'tensor3interp3_get_zmax', c_void_p)

    def xrange(self) -> Tuple[float, float]:
        """获取X轴有效范围。

        Returns:
            tuple: (最小值, 最大值)
        """
        return core.tensor3interp3_get_xmin(self.handle), core.tensor3interp3_get_xmax(self.handle)

    def yrange(self) -> Tuple[float, float]:
        """获取Y轴有效范围。

        Returns:
            tuple: (最小值, 最大值)
        """
        return core.tensor3interp3_get_ymin(self.handle), core.tensor3interp3_get_ymax(self.handle)

    def zrange(self) -> Tuple[float, float]:
        """获取Z轴有效范围。

        Returns:
            tuple: (最小值, 最大值)
        """
        return core.tensor3interp3_get_zmin(self.handle), core.tensor3interp3_get_zmax(self.handle)
