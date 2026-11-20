"""稠油模块公共 API（DllCore 封装）.

本模块加载的是**独立的** ``heavy_oil.dll``（不是 ``zml.dll``），见下面的
``core = DllCore(dll_obj=load_cdll(name='heavy_oil.dll', ...))``。

**C++ 出处**（源码在仓库根的 ``zml/``，不随 pip 包发布）：

=========================  ==================================================
本模块                      C++ 侧
=========================  ==================================================
:class:`Disc3`              ``zml/disc3.h`` 的 ``zml::disc3_ty``
                            （基类 ``zml::has_attrs_ty``，见 ``zml/attr.h``）；
                            导出 ``zml/dll/exports/disc3.h``
:class:`Disc3Vec`           ``zml::vdisc3_ty = std::vector<zml::disc3_ty>``；
                            导出 ``zml/dll/exports/vdisc3.h``
:func:`modify_perm`         ``zml/dll/exports/vdisc3_modify_perm.h``，内部是
                            ``template<class model_ty> void modify_perm(...)``
                            作用在 ``zml::seepage::model_ty`` 上
``coord`` / ``Coord3``      ``zml/coord.h`` 的 ``coord3_ty``（原点 + x/y 方向）
属性槽                      ``zml/attr.h``：``ZML_ATTR_INF = 1.0e200``、
                            ``ZML_ATTR_NMAX = 1000``
=========================  ==================================================

**物理模型（重油 / 油页岩原位转化 ICP）**：这里的「圆盘」是一条**裂缝面** ——
空间里的一个圆：中心 + 局部坐标系（``coord`` 的 x/y 方向决定圆所在的平面）+
半径 ``radi``。:class:`Disc3Vec` 就是一组这样的裂缝。

★ **「模型 / 参数 / 求解入口」在本模块里没有**：本模块**不封装** ``Seepage``、
也**没有** ``iterate`` / 时间步 / 边界条件。重油算例的模型与求解仍然走
``zmlx.exts`` 的 :class:`Seepage` 加 ``zmlx.tfc.iterate``（热-流-化耦合），
本模块只负责两件事：

1. **几何**：建 / 读 / 写这些圆盘，把它们投射到格子上、算交线、生成显示网格；
2. **一开一关的渗透率改写**：:func:`modify_perm` 是**与 ``Seepage`` 唯一的
   耦合点** —— 它把 ``Seepage`` 的 C++ 句柄交给内核，由内核直接读写
   ``Seepage`` 的属性槽（渗透率 / 流体压力），并清掉圆盘里缓存的
   node / bond 序号。

   物理含义：圆盘（裂缝）覆盖的节点上，流体压力若超过圆盘的**临界压力**
   ``da_pc``，就把圆盘覆盖的 bond（＝裂缝单元，Python 侧旧称 face）的渗透率
   加上 ``da_k`` —— 相当于**裂缝张开**。

**单位**：

=================  ===========================================================
量                 单位 / 说明
=================  ===========================================================
坐标、``radi``     m
``direction``      **弧度** —— 圆盘走向（在 xoy 平面内的方位角）
``angle``          **弧度** —— 倾角
属性槽的数值       由调用方约定：内核只做「读 + 加法 + 写」，**不做单位换算**
                  （:func:`modify_perm` 的 ``da_pc`` 是压力、``da_k`` 是渗透率
                  增量，量纲取决于调用方往这些槽里放了什么）
=================  ===========================================================

**数据布局**：``disc3_ty`` 的字段是 ``coord3_ty coord``（原点 + 两个方向）、
``double radi``、``std::vector<double> attrs``（自定义属性，**最多 1000 个**）
和两个 ``std::vector<std::size_t>``：``node_ids`` / ``bond_ids``（Python 侧分别
叫 :attr:`Disc3.cell_ids` / :attr:`Disc3.face_ids` —— 名字是历史遗留，
**实际上就是 node / bond 序号**）。``Disc3Vec`` 是这些对象的 ``std::vector``。

**所有权 / 生命周期**：都继承 :class:`~zmlx.exts._utils.HasHandle` —— 不传
``handle`` 时自己 ``new`` 并负责 ``del``；传了 ``handle``（包括
``Disc3Vec[i]`` 与 ``Disc3.coord`` 返回的对象）只是**借用**，不释放。
⚠️ ``Disc3Vec[i]`` 返回的是指向 ``std::vector`` 内部元素的借用句柄，
``append`` / ``load`` 之后再访问会**悬空**（与 ``zmlx.exts.dsmc`` 的
:class:`~zmlx.exts.dsmc.MoleVec` 同一个坑）。

**线程安全**：C++ 侧无锁。``Disc3`` / ``Disc3Vec`` 的读写不要并发；
:func:`modify_perm` 会**就地改写**传入的 ``Seepage`` 的属性槽，所以它不能和
``Seepage`` 的其它写操作（尤其是同一次 ``iterate``）并发。

**异常与失败行为**：导出都用 ``ZML_TRY`` / ``ZML_CATCH``（``zml/try_catch.h``）
包住，``ZML_VERIFY`` 失败也走同一条路 —— 错误进内核队列，再由
:meth:`zmlx.exts._dll.DllCore.run` 转成 **``RuntimeError``**（文本带
``文件:行号``）。已确认会触发的校验：

- :func:`modify_perm`：``da_pc`` 槽的值必须落在 ``[1, 1e10]``、``da_k`` 槽的值
  必须 ``0 < k <= 1e10``、每个 node/bond 序号必须 ``< 数量``；
- :meth:`Disc3.create_mesh` / :meth:`Disc3Vec.create_mesh`：``count`` 必须
  ``>= 10 且 <= 100``；
- 属性槽序号 ``>= 1000`` 的**写入被静默忽略**（不报错，见 ``zml/attr.h``）。

⚠️ **没有 DLL 时不会报错**：``load_cdll('heavy_oil.dll')`` 失败只发一条警告并
返回 ``None``，于是 ``import`` 照样成功、所有导出变成 ``_NullFunction``（调用只
发警告并返回 ``None``）。所以「跑通了但什么都没发生」通常意味着没加载到
``heavy_oil.dll``。

⚠️ 本模块有**三处** ``DeprecationWarning``（:func:`modify_perm`、
:attr:`Disc3.cell_ids`、:attr:`Disc3.face_ids`），它们**每次调用都会发**（不是
只发一次），文案里写的删除日期（2024-09-21 / 2024-10-13）**已经过了**，但代码
仍然在 —— 不要依赖它们「还在」或「已经没了」。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 独立 ``heavy_oil.dll``、
    C++ 出处对照表（``disc3.h`` / ``vdisc3.h`` / ``vdisc3_modify_perm.h`` /
    ``attr.h`` / ``coord.h``）、**圆盘＝裂缝面**的物理模型与
    「本模块没有模型/求解入口、``modify_perm`` 是唯一耦合点」、逐项单位
    （角度是**弧度**、属性槽数值不做换算）、``disc3_ty`` 的字段与
    node/bond 两个序号表（Python 侧叫 cell_ids/face_ids）、借用视图的悬空
    风险、线程安全（不能与 Seepage 的写操作并发）、``ZML_VERIFY`` 的三个已确认
    触发点与属性槽的静默忽略，以及无 DLL 静默退化、三处每次都会发的弃用警告。
"""
from zmlx.system import warn
from zmlx.exts import *

core = DllCore(dll_obj=load_cdll(name='heavy_oil.dll',
                                 first=os.path.dirname(__file__)))

core.use(None, 'vdisc3_modify_perm', c_void_p, c_void_p, c_size_t, c_size_t,
         c_size_t, c_size_t)


def modify_perm(vdisc3, seepage, fa_k, ca_fp, da_pc, da_k):
    """
    对于圆盘控制的face，检查流体压力是否超过了临界值。如果流体压力超过了临界值，则相当于裂缝打开，则增加face渗透率；
    其中：
        fa_k:  定义face位置的渗透率
        ca_fp：定义Cell的流体压力
        da_pc：定义圆盘的临界流体压力
        da_k： 定义圆盘的渗透率

    注意：
        这个函数在运行的过程中，除了修改渗透率之外，还会修改圆盘的face_ids这个属性，这样的涉及其实是很不好的.
        后续将移除.

    C++ 侧是 ``vdisc3_modify_perm``（``zml/dll/exports/vdisc3_modify_perm.h``）：
    对 ``vdisc3`` 里的**每个**圆盘：

    1. ``pc = disc.attr[da_pc]``，必须满足 ``1.0 <= pc <= 1.0e10``（否则
       ``ZML_VERIFY`` → ``RuntimeError``）；
    2. ``node_ids`` 或 ``bond_ids`` 任一为空 → **跳过**这个圆盘；
    3. ``k1 = disc.attr[da_k]``，必须满足 ``0 < k1 <= 1.0e10``；
    4. 遍历 ``node_ids``，取 ``node.attr[ca_fp]`` 的**最大值** ``fp_max``
       （``> 1e10`` 或 ``<= 0`` 的值被忽略，即「无效/未设置」）；
    5. ``fp_max <= pc`` → **跳过**（裂缝不开）；
    6. 否则遍历 ``bond_ids``，逐个 ``bond.attr[fa_k] += k1``（**累加**，不是
       覆盖）；
    7. 最后把该圆盘的 ``node_ids`` 与 ``bond_ids`` **清空** —— 也就是 Python
       侧 :attr:`Disc3.cell_ids` / :attr:`Disc3.face_ids` 会变成空数组。

    ⚠️ **命名错位**：C++ 形的形参叫 ``ba_k`` / ``na_fp``（bond / node），作用在
    ``model.get_bond(id)`` / ``model.get_node(id)`` 上；Python 侧仍叫
    ``fa_k`` / ``ca_fp``（face / cell）。位置是**按顺序**对应的，所以传的是
    **bond 的属性槽号**给 ``fa_k``、**node 的属性槽号**给 ``ca_fp``。

    Args:
        vdisc3 (Disc3Vec): 圆盘集合。⚠️ 会被修改（第 7 步清空两个序号表）。
        seepage (Seepage): 渗流模型。⚠️ 由内核**就地**改写 bond 的属性槽，
            Python 侧不做任何转换。
        fa_k (int): bond（裂缝单元）**渗透率属性的槽号**（``size_t``），
            :func:`modify_perm` 会往这个槽里**加** ``da_k``。
        ca_fp (int): node（节点）**流体压力属性的槽号**，用来和 ``da_pc`` 比较。
        da_pc (int): 圆盘的**临界压力属性槽号** —— 注意它读出来是**数值**
            （Pa），所以 ``Disc3.set_attr(da_pc, ...)`` 必须事先放好一个
            ``1.0 ~ 1.0e10`` 的数。
        da_k (int): 圆盘的**渗透率增量属性槽号**，读出来的数值必须
            ``0 < k <= 1.0e10``。

    Returns:
        None: 无返回值（所有效果都在 ``seepage`` 与 ``vdisc3`` 上）。

    Raises:
        AssertionError: ``seepage`` 不是 :class:`Seepage`（Python 侧断言）。
        RuntimeError: 上面第 1 / 3 步的数值越界，或第 4 / 6 步的 node / bond
            序号越界（``ZML_VERIFY(node_id < model.get_node_number())``）。

    Notes:
        - 本函数**每次调用**都发一条 ``DeprecationWarning``（文案写的删除日期
          2024-09-21 已过，但代码仍在），并且是**就地修改** ``Disc3`` 的状态；
        - 「清空序号表」是**有意的**：逼调用方每次重新
          :meth:`Disc3.get_lat_inds` 之类的投射，避免用旧序号；
        - 本包内**没有**调用方（只有定义），外部算例请自己保证
          ``fa_k`` / ``ca_fp`` / ``da_pc`` / ``da_k`` 四个槽号在
          ``Seepage`` 与 ``Disc3`` 上都已经分配好。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处与完整算法（临界压力校验、
        node 压力取最大、跳过条件、bond 渗透率**累加**、清空 node/bond 序号
        表）、指出 C++ 形参名 ``ba_k``/``na_fp`` 与 Python 名错位（实际作用在
        bond/node 上）、Args / Returns / Raises，以及「本包内没有调用方」。
    """
    warn(
        'Disc3.face_ids is modified when modify_perm. function remove after 2024-9-21',
        DeprecationWarning, stacklevel=2)
    assert isinstance(seepage, Seepage)
    core.vdisc3_modify_perm(vdisc3.handle, seepage.handle, fa_k, ca_fp, da_pc,
                            da_k)


class Disc3(HasHandle):
    """
    三维的圆盘

    C++ 对应：``zml::disc3_ty``（``zml/disc3.h``，基类 ``zml::has_attrs_ty``），
    导出见 ``zml/dll/exports/disc3.h``。

    ★ 一个圆盘 = **中心 + 局部坐标系（决定它所在平面）+ 半径**，即
    :attr:`coord`（``zml::coord3_ty``：原点 + x 方向 + y 方向）与
    :attr:`radi`（m）的组合。局部坐标系的 **z 方向 = 圆盘法向**，所以
    「圆盘在 xy 平面上的投影」之类的操作都以它为准。

    ★ 另外还挂着三样东西（都在 C++ 侧）：

    ==================  ====================================================
    字段                说明
    ==================  ====================================================
    ``attrs``           自定义属性表（``std::vector<double>``），**最多 1000
                        个槽**；没设置的槽读出来是 ``1.0e200``
                        （``ZML_ATTR_INF``），写入 ``1.0e200`` 等价于删除
    ``node_ids``        Python 侧叫 :attr:`cell_ids` —— 这个圆盘覆盖到的
                        **node 序号**（不是 cell）
    ``bond_ids``        Python 侧叫 :attr:`face_ids` —— 这个圆盘覆盖到的
                        **bond 序号**（不是 face）
    ==================  ====================================================

    ⚠️ 后两个是**缓存**：:meth:`get_lat_inds` 等操作**不**自动填它们，
    :func:`modify_perm` 用完会**清空**它们。名字叫 cell/face 是历史遗留
    （见模块文档），实际含义以 C++ 的 node/bond 为准。

    单位：坐标与半径 m，角度（:meth:`create` 的参数）是**弧度**；属性槽的
    数值由调用方约定。所有权 / 线程安全 / 异常行为见模块文档。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型、圆盘 = coord + radi 的
        几何含义（局部 z 轴就是法向）、attrs / node_ids / bond_ids 三个附加
        字段（含 1000 槽上限与 1e200 哨兵）、cell_ids/face_ids 其实是
        node/bond、单位（角度是弧度）。
    """
    core.use(c_void_p, 'new_disc3')
    core.use(None, 'del_disc3', c_void_p)

    def __init__(self, coord=None, radi=None, handle=None):
        """
        初始化圆盘（C++ ``new_disc3``：空 coord + ``radi = 0``）。

        Args:
            coord (Coord3, optional): 圆盘所在的局部坐标系；给了就
                ``self.coord = coord``（**值拷贝**，见 :attr:`coord`）。
            radi (float, optional): 半径（m）；给了就 ``self.radi = radi``。
            handle: 已有的 C++ 句柄，给了就只**借用**（此时 ``coord`` /
                ``radi`` 被忽略）。

        Note:
            只有 ``handle is None`` 时才会套用 ``coord`` / ``radi``；两个都不给
            时得到一个 ``radi = 0`` 的圆盘（这种圆盘在网络里**不与其他圆盘
            相交**，也不太可能覆盖到格子）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、句柄所有权、参数只在
            自建时生效、默认 ``radi = 0`` 的后果。
        """
        super(Disc3, self).__init__(handle, core.new_disc3, core.del_disc3)
        if handle is None:
            if coord is not None:
                self.coord = coord
            if radi is not None:
                self.radi = radi

    core.use(c_void_p, 'disc3_get_coord', c_void_p)
    core.use(None, 'disc3_set_coord', c_void_p, c_void_p)

    @property
    def coord(self):
        """
        圆盘所在的坐标系

        C++ 侧是 ``disc3_get_coord``，返回**指向圆盘内部 ``coord3_ty`` 的
        指针**（不是拷贝），所以这里构造出的 :class:`Coord3` 是**借用视图**：
        改它就等于改圆盘本身，但圆盘被释放 / 被 :meth:`copy` 覆盖后再用会
        悬空。

        Returns:
            Coord3: 圆盘的局部坐标系（原点 + x/y 方向，m），借用句柄。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、「返回的是内部指针、
            是借用视图」以及失效条件。
        """
        return Coord3(handle=core.disc3_get_coord(self.handle))

    @coord.setter
    def coord(self, value):
        """
        圆盘所在的坐标系

        C++ 侧是 ``disc3_set_coord`` → ``set_coord(*value)``：**值拷贝**，
        所以之后改传入的 :class:`Coord3` 不会影响这个圆盘。

        Args:
            value (Coord3): 新的局部坐标系。⚠️ 类型不对会 ``assert`` 失败。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、值拷贝语义与断言。
        """
        assert isinstance(value, Coord3)
        core.disc3_set_coord(self.handle, value.handle)

    core.use(None, 'disc3_set_radi', c_void_p, c_double)
    core.use(c_double, 'disc3_get_radi', c_void_p)

    @property
    def radi(self):
        """
        圆盘的半径 [m]

        Returns:
            float: 半径，单位 m。⚠️ ``disc3_set_radi`` **不钳位**（与构造函数
            不同：构造时是 ``max(0, radi)``），所以 setter 可以存进负值，读回来
            就是负的。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、单位，以及「setter 不
            钳位、构造函数才钳位」这个不一致。
        """
        return core.disc3_get_radi(self.handle)

    @radi.setter
    def radi(self, value):
        """
        圆盘的半径 [m]

        Args:
            value (float): 半径，单位 m。⚠️ **不钳位**：负值会被原样保存
                （``zml::disc3_ty::set_radi`` 直接赋值）。

        Modified by DeepSeek, 2026-11-20: 补 Args、单位与「不钳位」。
        """
        core.disc3_set_radi(self.handle, value)

    core.use(None, 'disc3_create', c_void_p, c_double, c_double, c_double,
             c_double, c_double, c_double)

    @staticmethod
    def create(x, y, z, direction, angle, r, buffer=None):
        """
        创建一个圆盘

        C++ 侧是 ``disc3_create`` → ``disc3_ty::create(center, dir, angle, r)``，
        局部坐标系这样构造（``zml/disc3.h``）：

            ``xdir = (cos(dir + π/2), sin(dir + π/2), 0)``
            ``ydir = (cos(angle)cos(dir), cos(angle)sin(dir), -sin(angle))``

        也就是：``direction`` 是**走向**（在 xoy 平面内的方位角），``angle`` 是
        **倾角**；两者都是**弧度**。法向是 ``xdir × ydir``。

        Args:
            x: 圆心 x（m）。
            y: 圆心 y（m）。
            z: 圆心 z（m）。
            direction: 走向（弧度）。
            angle: 倾角（弧度）。
            r: 半径（m）。⚠️ C++ 构造时钳位 ``max(0, r)``。
            buffer (Disc3, optional): 复用的对象；``None`` 时新建。⚠️ 会被
                **整个覆盖**（``*p_self = create(...)``）。

        Returns:
            Disc3: 建好的圆盘（就是 ``buffer`` 本身）。⚠️ 它**不拥有**属性表内容
            以外的任何东西 —— 新圆盘的 ``node_ids`` / ``bond_ids`` 是空的。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``direction``/``angle``
            是**弧度**且分别表示走向/倾角的核心公式、半径钳位、
            ``buffer`` 被整对象覆盖、Returns（同一对象、序号表为空）。
        """
        if not isinstance(buffer, Disc3):
            buffer = Disc3()
        core.disc3_create(buffer.handle, x, y, z, direction, angle, r)
        return buffer

    core.use(c_bool, 'disc3_get_intersection', c_void_p, c_void_p, c_void_p,
             c_void_p)
    core.use(c_bool, 'disc3_get_intersection_with_segment', c_void_p, c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double)
    core.use(c_bool, 'disc3_get_intersection_with_xoy', c_void_p, c_void_p,
             c_void_p, c_void_p)

    def get_intersection(self, other=None, p1=None, p2=None, buffer=None,
                         coord=None):
        """
        返回交线/交点

        三个 C++ 导出（``zml/dll/exports/disc3.h``），按参数组合分流：

        ==========================  ================================  ========
        调用形式                      C++                               返回
        ==========================  ================================  ========
        ``coord=Coord3``             ``disc3_get_intersection_with_xoy``  线段
        ``other=Disc3``              ``disc3_get_intersection``           线段
        只给 ``p1`` / ``p2`` 两个点   ``disc3_get_intersection_with_segment`` 交点
        ==========================  ================================  ========

        ⚠️ **优先级是 ``coord`` > ``other`` > 线段**：同时给 ``coord`` 和
        ``other`` 时只算「和坐标系的 xoy 平面」那一种。

        Args:
            other (Disc3, optional): 另一个圆盘。求**两个圆盘的交线**（各取圆
                在对方平面上的投影、再求交，两端都会裁到两个圆内）。
            p1: 参数含义随分支变 ——
                ``coord`` 分支：接收交线第一个点的 :class:`Array3`（可省略）；
                ``other`` 分支：同上；
                **线段分支**：**输入**线段的起点 ``[x, y, z]``（m，必给）。
            p2: 同上，终点 / 第二个点。
            buffer (Array3, optional): 线段分支接收交点坐标的缓冲；``None`` 时
                新建。
            coord (Coord3, optional): 目标坐标系，求圆盘与它的 **xoy 平面** 的
                交线。

        Returns:
            tuple[Array3, Array3] | Array3 | None:
            - ``coord`` / ``other`` 分支：相交时返回 ``(p1, p2)``（交线两个
              端点，m），不相交返回 ``None``；
            - 线段分支：相交时返回 ``buffer``（交点坐标，m），不相交返回
              ``None``。

        Note:
            C++ 在明显不可能相交时会**提前返回**（圆心距 ``>= r1 + r2``、
            ``|z| >= r``、半径为 0、法向与平面平行等），这些都是「返回
            ``None``」而不是报错。

        Modified by DeepSeek, 2026-11-20: 补三个 C++ 导出与分流优先级
            （coord > other > 线段）、``p1``/``p2`` 在不同分支里分别是输入还是
            输出、三种返回值形态，以及「不相交返回 None」而不是报错。
        """
        if isinstance(coord, Coord3):
            # 返回和给定坐标系的xoy平面的交线
            if not isinstance(p1, Array3):
                p1 = Array3()
            if not isinstance(p2, Array3):
                p2 = Array3()
            if core.disc3_get_intersection_with_xoy(self.handle, coord.handle,
                                                    p1.handle, p2.handle):
                return p1, p2
            else:
                return
        if isinstance(other, Disc3):
            # 返回和另一个圆盘的交线
            if not isinstance(p1, Array3):
                p1 = Array3()
            if not isinstance(p2, Array3):
                p2 = Array3()
            if core.disc3_get_intersection(self.handle, other.handle, p1.handle,
                                           p2.handle):
                return p1, p2
        else:
            # 返回和线段的交点
            if not isinstance(buffer, Array3):
                buffer = Array3()
            if core.disc3_get_intersection_with_segment(self.handle,
                                                        buffer.handle, p1[0],
                                                        p1[1], p1[2], p2[0],
                                                        p2[1],
                                                        p2[2]):
                return buffer

    core.use(None, 'disc3_get_lat_inds', c_void_p, c_void_p, c_void_p)

    def get_lat_inds(self, lat, buffer=None):
        """
        将这个圆盘投射到给定的格子上，返回这个圆盘所占据的格子的序号.

        C++ 侧是 ``disc3_get_lat_inds`` → ``disc3_ty::get_lat_inds``：在圆盘
        局部坐标系的 xoy 平面上按 ``|(dx, dy, dz)| * 0.01``（格子尺寸向量的
        模再乘 0.01）为步长撒**采样点**，只取 ``x² + y² <= radi²`` 的点，把它们
        变回三维坐标、查出所在格子，最后**去重**返回。

        Args:
            lat (Lattice3): 目标格子。⚠️ 类型不对会 ``assert`` 失败。
            buffer (UintVector, optional): 接收结果的缓冲；``None`` 时新建。
                会**先清空**再写入。

        Returns:
            UintVector: 被圆盘覆盖的格子的**线性序号**（``matrix[pos]``），
            已去重、按升序排列（内部用 ``std::set``）。

        Note:
            - 这是**几何投射**，只回答「圆盘压到哪些格子」，与流体/力学无关；
              它**不会**写 :attr:`cell_ids` / :attr:`face_ids`；
            - 采样步长是格子尺寸的 1/100，所以圆盘比格子小很多时仍能采样到；
              反过来，半径很大时采样点很多（耗时随 ``(radi/dx)²`` 增长）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与采样算法（步长
            ``格子尺寸*0.01``、只取圆内点、去重升序）、Returns 是**线性序号**、
            不写 cell_ids/face_ids，以及采样规模随半径平方增长。
        """
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        assert isinstance(lat, Lattice3)
        core.disc3_get_lat_inds(self.handle, buffer.handle, lat.handle)
        return buffer

    core.use(None, 'disc3_create_mesh', c_void_p, c_void_p, c_size_t)

    def create_mesh(self, count=20, buffer=None):
        """
        生成用于显示该圆盘的三角形网格

        C++ 侧是 ``disc3_create_mesh`` → ``disc3_ty::create_mesh(count)``：
        建 ``count + 1`` 个节点（1 个圆心 + ``count`` 个圆周点），再连成
        ``count`` 个三角形（扇形）。

        Args:
            count (int): 圆周上的分段数（默认 20）。⚠️ C++ 要求
                ``10 <= count <= 100``（``ZML_VERIFY``），否则 ``RuntimeError``。
            buffer (Mesh3, optional): 接收网格的缓冲；``None`` 时新建。
                ⚠️ 会被**整体覆盖**（``*p_mesh3 = create_mesh(count)``）。

        Returns:
            Mesh3: 三角形网格（顶点坐标 m）。

        Raises:
            RuntimeError: ``count`` 不在 ``[10, 100]``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、网格构成（1 + count 个
            节点、count 个三角形）、``count`` 的合法区间与 Raises、
            ``buffer`` 被整体覆盖。
        """
        if not isinstance(buffer, Mesh3):
            buffer = Mesh3()
        core.disc3_create_mesh(self.handle, buffer.handle, count)
        return buffer

    core.use(c_void_p, 'disc3_get_cell_ids', c_void_p)

    @property
    def cell_ids(self):
        """
        在渗流计算的时候，此圆盘经过所有的Cell的Id. 在Disc3中存储这些ID不是好的设计，后续此属性会移除.

        ⚠️ **名字与内容不符**：C++ 侧 ``disc3_get_cell_ids`` 返回的是
        ``&disc3->get_node_ids()`` —— 即圆盘覆盖的 **node 序号**（不是 cell）。
        这里仍然按旧名字暴露，是为了不破坏已有调用方。

        ⚠️ **返回的是借用视图**：``UintVector(handle=...)`` 直接指向圆盘内部的
        ``std::vector<std::size_t>``，改它会改圆盘；圆盘被释放 / 被
        :func:`modify_perm` 清空后再用会出错。

        ⚠️ 每次访问都发一条 ``DeprecationWarning``（文案写的删除日期
        2024-10-13 已过，但代码仍在）。

        Returns:
            UintVector: node 序号（线性序号 / 节点号，取决于谁往里面填的 ——
            内核只在 :func:`modify_perm` 里读它）。

        Modified by DeepSeek, 2026-11-20: 指出**名字与内容不符**（实际是
            node 序号）、返回的是借用视图、每次访问都发弃用警告，并补 Returns。
        """
        warn('Disc3.cell_ids will be removed after 2024-10-13',
                      DeprecationWarning, stacklevel=2)
        return UintVector(handle=core.disc3_get_cell_ids(self.handle))

    core.use(c_void_p, 'disc3_get_face_ids', c_void_p)

    @property
    def face_ids(self):
        """
        在渗流计算的时候，此圆盘经过所有的Cell的Id. 在Disc3中存储这些ID不是好的设计，后续此属性会移除.

        ⚠️ 两处要纠正（原文档是从 :attr:`cell_ids` 抄过来的）：

        1. 内容是 **bond 序号**（C++ ``disc3_get_face_ids`` 返回
           ``&disc3->get_bond_ids()``），既不是 cell 也不是 face；
        2. 返回的是**借用视图**（指向圆盘内部的 ``std::vector<std::size_t>``）。

        ⚠️ 每次访问都发一条 ``DeprecationWarning``（文案写的删除日期
        2024-10-13 已过，但代码仍在）。

        Returns:
            UintVector: bond 序号（内核在 :func:`modify_perm` 里逐个
            ``bond.attr[k] += da_k``）。

        Modified by DeepSeek, 2026-11-20: 纠正「内容是 bond 序号而不是 cell」、
            补借用视图与每次访问的弃用警告、Returns。
        """
        warn('Disc3.face_ids will be removed after 2024-10-13',
                      DeprecationWarning, stacklevel=2)
        return UintVector(handle=core.disc3_get_face_ids(self.handle))

    core.use(c_double, 'disc3_get_attr', c_void_p, c_size_t)
    core.use(None, 'disc3_set_attr', c_void_p, c_size_t, c_double)

    def get_attr(self, index, min=-1.0e100, max=1.0e100, default_val=None):
        """
        第index个自定义属性。
        当index个属性不存在时，默认为无穷大的一个值(1.0e100以上的浮点数)

        C++ 侧是 ``disc3_get_attr`` → ``has_attrs_ty::get_attr``：没设置过的槽
        返回 ``ZML_ATTR_INF = 1.0e200``（``zml/attr.h``）；出错时导出也回
        ``1.0e200``。

        ★ **本方法把哨兵值过滤掉了**：读到的值若不在 ``[min, max]`` 内，返回
        ``default_val`` —— 所以「属性不存在」和「属性值是 1e200」在 Python 侧
        都表现为 ``default_val``（默认 ``None``）。

        Args:
            index (int | None): 属性槽号（``size_t``）。给 ``None`` 直接返回
                ``default_val``（不碰内核）。
            min (float): 有效下界（含），默认 ``-1.0e100``。
            max (float): 有效上界（含），默认 ``1.0e100``。
            default_val: 取不到 / 越界时返回的值，默认 ``None``。

        Returns:
            float | None: 属性值；槽不存在或值不在 ``[min, max]`` 内时返回
            ``default_val``。

        Note:
            ⚠️ 槽号 ``>= 1000``（``ZML_ATTR_NMAX``）永远读不到 —— 内核的
            ``get_attr`` 对超出已有长度的槽返回 ``1.0e200``，所以会落到
            ``default_val``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``1.0e200`` 哨兵、
            ``[min, max]`` 过滤与 ``default_val`` 的语义、``index=None`` 短路、
            1000 槽上限，以及 Args / Returns。
        """
        if index is None:
            return default_val
        value = core.disc3_get_attr(self.handle, index)
        if min <= value <= max:
            return value
        else:
            return default_val

    def set_attr(self, index, value):
        """
        第index个自定义属性。
        当index个属性不存在时，默认为无穷大的一个值(1.0e100以上的浮点数)

        C++ 侧是 ``disc3_set_attr`` → ``has_attrs_ty::set_attr``
        （``zml/attr.h``）：槽号不够长会自动扩容（中间填 ``1.0e200``），
        但槽号 ``>= 1000``（``ZML_ATTR_NMAX``）时**静默忽略**（不报错、
        也不写入）。

        ★ **写 ``None`` 等于「删除」**：本方法把 ``value=None`` 换成
        ``1.0e200`` —— 那是内核的「无效值」（``has_attr`` 的判据是
        ``value * 2 < 1.0e200``），于是 :meth:`get_attr` 会把它当不存在。

        Args:
            index (int | None): 属性槽号。给 ``None`` 直接返回 ``self``
                （不碰内核）。
            value (float | None): 属性值；``None`` 表示删除该属性
                （写成 ``1.0e200``）。

        Returns:
            Disc3: self 实例（便于链式调用）。

        Note:
            内核**不做单位换算**，也不校验范围；属性槽的语义（压力 / 渗透率 /
            临界压力 …）完全由调用方约定。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、自动扩容与 ``>= 1000``
            槽号**静默忽略**、``value=None`` 等价删除（写成 1e200）、
            ``index=None`` 短路、Returns（self）与「不做单位换算」。
        """
        if index is None:
            return self
        if value is None:
            value = 1.0e200
        core.disc3_set_attr(self.handle, index, value)
        return self

    core.use(None, 'disc3_add_scale', c_void_p, c_double)

    def add_scale(self, value):
        """
        在空间的位置、大小都等比例放大一定的倍数

        C++ 侧是 ``disc3_add_scale`` → ``disc3_ty::add_scale``：先钳位
        ``scale = max(0, value)``，再把 ``coord.origin()`` 与 ``radi`` 同乘
        ``scale``。⚠️ **只缩放圆心位置与半径**，不动 ``coord`` 的两个方向向量
        （方向本来是单位向量，缩放没有意义），也不动属性表与
        ``node_ids`` / ``bond_ids``。

        Args:
            value (float): 缩放倍数。⚠️ 负数会被静默改成 0（圆心归零、半径变 0）。

        Returns:
            None: 无返回值。

        Note:
            这是**就地**变换，且不可逆（``value = 0`` 会把圆盘压成一点）。要对
            拷贝做变换请先 :meth:`get_copy`。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、只缩放圆心与半径、
            负数钳成 0、不动方向/属性/序号表，以及「就地且不可逆」。
        """
        core.disc3_add_scale(self.handle, value)

    core.use(None, 'disc3_copy', c_void_p, c_void_p)

    def copy(self, other):
        """
        从另外一个Disc3拷贝数据

        C++ 侧是 ``disc3_copy`` → ``*p_self = *p_other``：**整对象覆盖**
        （``attrs`` / ``coord`` / ``radi`` / ``node_ids`` / ``bond_ids`` 全部）。

        Args:
            other (Disc3): 源圆盘。⚠️ 不是 :class:`Disc3` 会 ``assert`` 失败。

        Returns:
            None: 无返回值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、整对象覆盖（含两个序号
            表）、Args / Returns 与断言。
        """
        assert isinstance(other, Disc3)
        core.disc3_copy(self.handle, other.handle)

    @staticmethod
    def get_copy(disc3, buffer=None):
        """
        返回当前Disc3的一个拷贝

        Args:
            disc3 (Disc3): 源圆盘。
            buffer (Disc3, optional): 接收拷贝的对象；``None`` 时新建。
                ⚠️ 会被 :meth:`copy` 整体覆盖（原有内容丢弃）。

        Returns:
            Disc3: 与 ``disc3`` 内容相同的**独立对象**（自有句柄，互不影响）。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns（独立对象、互不
            影响）与 ``buffer`` 被覆盖。
        """
        if not isinstance(buffer, Disc3):
            buffer = Disc3()
        buffer.copy(disc3)
        return buffer


class Disc3Vec(HasHandle):
    """
    一个由三维圆盘组成的数组

    C++ 对应：``zml::vdisc3_ty = std::vector<zml::disc3_ty>``
    （``zml/dll/exports/vdisc3.h``），**连续存储**的值数组。

    ★ **``self[i]`` 是借用视图**：C++ ``vdisc3_get`` 返回
    ``&p_self->at(i)``（不拷贝），所以 ``append`` / ``load`` 之后再访问旧视图
    会**悬空**（``std::vector`` 扩容会搬内存）。需要留住请
    :meth:`Disc3.get_copy`。

    ★ **主要用途**：作为 :func:`modify_perm` 的输入 —— 一次把整组裂缝交给内核，
    由它逐盘判断「压力过临界没有、要不要给 bond 加渗透率」。

    单位 / 所有权 / 线程安全 / 异常行为见模块文档。

    Modified by DeepSeek, 2026-11-20: 补 C++ 类型（连续 ``std::vector``）、
        ``self[i]`` 是借用视图及失效条件、主要用途（作为 ``modify_perm`` 的
        输入）。
    """
    core.use(c_void_p, 'new_vdisc3')
    core.use(None, 'del_vdisc3', c_void_p)

    def __init__(self, path=None, handle=None):
        """
        初始化圆盘数组（C++ ``new_vdisc3``：空 ``std::vector``）。

        Args:
            path: 建好之后立刻 :meth:`load` 这个文件（仅在自建时生效）。
            handle: 已有的 C++ 句柄，给了就只**借用**（不释放）。

        Returns:
            None。

        Modified by DeepSeek, 2026-11-20: 补句柄所有权与 ``path`` 的语义。
        """
        super(Disc3Vec, self).__init__(handle, core.new_vdisc3, core.del_vdisc3)
        if handle is None:
            if path is not None:
                self.load(path)

    def __str__(self):
        return f'Disc3Vec(size={len(self)})'

    core.use(None, 'vdisc3_save', c_void_p, c_char_p)

    def save(self, path):
        """
        序列化保存. 可选扩展名:
            1: .txt  文本格式 (跨平台，基本不可读)
            2: .xml  xml格式 (具体一定可读性，体积最大，读写最慢，跨平台)
            3: .其它  二进制格式 (速度最快，体积最小，但Windows和Linux下生成的文件不能互相读取)

        C++ 侧是 ``vdisc3_save`` → ``archive::write``：保存**整个数组**，每个
        圆盘的字段都会写进去（``attrs`` / ``coord`` / ``radi`` / ``node_ids`` /
        ``bond_ids``）。

        Args:
            path: 文件路径；``None`` 时静默跳过，非 ``str`` 会 ``TypeError``。

        Returns:
            None: 无返回值。

        Raises:
            RuntimeError: 写文件失败。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、保存的字段、``path=None``
            静默跳过与 Raises。
        """
        if path is not None:
            core.vdisc3_save(self.handle, make_c_char_p(path))

    core.use(None, 'vdisc3_load', c_void_p, c_char_p)

    def load(self, path):
        """
        序列化读取. 根据扩展名确定文件格式(txt, xml和二进制), 参考save函数

        C++ 侧是 ``vdisc3_load`` → ``archive::read``：**整数组替换**，替换后
        之前取的圆盘视图**全部失效**。

        Args:
            path: 文件路径；``None`` 时静默跳过，非 ``str`` 会 ``TypeError``。
                格式必须与写入时一致。

        Returns:
            None: 无返回值。

        Raises:
            RuntimeError: 文件不存在 / 打不开 / 内容不是该格式。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、整数组替换、视图失效与
            Raises。
        """
        if path is not None:
            core.vdisc3_load(self.handle, make_c_char_p(path))

    core.use(None, 'vdisc3_push_back', c_void_p, c_void_p)

    def append(self, disc):
        """
        添加一个圆盘

        C++ 侧是 ``vdisc3_push_back`` → ``std::vector::push_back``：**值拷贝**
        （之后改 ``disc`` 不影响数组里的那个）；每次调用都可能让 vector 扩容，
        之前取到的圆盘视图随之**失效**。

        Args:
            disc (Disc3): 要添加的圆盘。⚠️ 不是 :class:`Disc3` 会 ``assert``
                失败。

        Returns:
            None: 无返回值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、值拷贝、视图失效与
            Args / Returns。
        """
        assert isinstance(disc, Disc3)
        core.vdisc3_push_back(self.handle, disc.handle)

    core.use(c_size_t, 'vdisc3_size', c_void_p)

    def __len__(self):
        """
        返回数量

        Returns:
            int: 圆盘个数（C++ ``vdisc3_size``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与 Returns。
        """
        return core.vdisc3_size(self.handle)

    core.use(c_void_p, 'vdisc3_get', c_void_p, c_size_t)

    def __getitem__(self, index):
        """
        返回index位置的数据

        ⚠️ 返回的是**借用视图**（``&p_self->at(index)``，不拷贝），
        ``append`` / ``load`` 之后会悬空。

        Args:
            index (int): 圆盘序号。⚠️ **不支持负索引**：``-1 < len(self)`` 为真，
                会走到 C++ 的 ``at()`` 并抛 ``out_of_range`` → ``RuntimeError``。

        Returns:
            Disc3 | None: 该位置圆盘的借用句柄；``index >= len(self)`` 时返回
            ``None``。

        Raises:
            RuntimeError: ``index`` 为负（``std::vector::at`` 越界）。

        Modified by DeepSeek, 2026-11-20: 补「借用视图 + 失效条件」、不支持负
            索引、Returns 与 Raises。
        """
        if index < len(self):
            return Disc3(handle=core.vdisc3_get(self.handle, index))

    core.use(None, 'vdisc3_create_mesh', c_void_p, c_void_p, c_size_t, c_size_t,
             c_size_t, c_size_t)

    def create_mesh(self, count=20, da=99999999, na=99999999, fa=99999999,
                    buffer=None):
        """
        生成用于显示该圆盘的三角形网格
        da:
            对于各个disc，尝试输出的自定义属性

        na:
            对于各个node，添加自定义属性，用以标识这个node所在的圆盘的序号

        fa:
            对于各个face，添加自定义属性，用以标识这个face所在的圆盘的序号

        C++ 侧是 ``vdisc3_create_mesh`` → 对每个圆盘调 ``create_mesh(count)``
        再 ``mesh3.append(...)``（所以输出是**整个数组拼起来的一张大网格**）。

        ★ ``da`` / ``na`` / ``fa`` 是**属性槽号**（不是数值）：

        - ``da``：从这个圆盘上**读**第 ``da`` 号属性，得到 ``attr``；
        - ``na``：把 ``attr`` **写进**这个圆盘生成的每个 mesh **node** 的第
          ``na`` 号属性；
        - ``fa``：把 ``attr`` **写进**每个 mesh **face** 的第 ``fa`` 号属性。

        注释里说的「标识所在圆盘的序号」是**调用方的约定**：内核对 ``da`` 只做
        ``get_attr``，所以想按圆盘区分，就得先给每个圆盘的第 ``da`` 号属性写入
        它的序号（例如 ``disc.set_attr(da, i)``）。⚠️ 默认值 ``99999999``
        ``>= ZML_ATTR_NMAX``（1000），因此**默认什么属性都不写**。

        Args:
            count (int): **每个**圆盘圆周上的分段数（默认 20）。⚠️ 每个圆盘都要
                满足 ``10 <= count <= 100``。
            da (int): 读取用的属性槽号；``>= 1000`` 时不读（也就不会写 na/fa）。
            na (int): 写到 mesh 节点上的属性槽号；``>= 1000`` 时不写。
            fa (int): 写到 mesh 面（三角形）上的属性槽号；``>= 1000`` 时不写。
            buffer (Mesh3, optional): 接收网格的缓冲；``None`` 时新建。
                C++ 会先 ``p_mesh3->clear()`` 再逐个 append。

        Returns:
            Mesh3: 所有圆盘的三角形网格拼在一起（顶点坐标 m）。

        Raises:
            RuntimeError: ``count`` 不在 ``[10, 100]``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、输出是**所有圆盘拼成的
            一张网格**、``da``/``na``/``fa`` 是**属性槽号**且 ``da`` 是「读」、
            ``na``/``fa`` 是「写」、「标识圆盘序号」要靠调用方先写入、
            默认值 ``99999999 >= 1000`` 所以默认不写属性、``buffer`` 会被
            clear，以及 Raises。
        """
        if not isinstance(buffer, Mesh3):
            buffer = Mesh3()
        core.vdisc3_create_mesh(self.handle, buffer.handle, count, da, na, fa)
        return buffer


if __name__ == '__main__':
    print(core.time_compile)
