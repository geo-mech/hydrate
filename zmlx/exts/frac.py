"""裂缝模块公共 API（``frac.dll`` 的封装 ＋ 对 ``zml.dll`` 那套裂缝类的再导出）。

⚠️ 先弄清这里有两套**互不兼容**的裂缝实现（名字很像，数据不能互换）：

============================  ===============================  ==============================
这一套                        后端                              定义的模块
============================  ===============================  ==============================
:class:`Fracture2` /           ``frac.dll`` 的 ``zml::hf2``     **本模块**（``frac.py``）
:class:`FractureNetwork2` /    （``frac2_*`` / ``fnet2_*`` /
:class:`InfManager2` /         ``fmanager2_*`` / ``hf2_alg_*`` /
:class:`ExHistory` /           ``exhistory_*`` / ``fsc3_*`` /
:class:`FracScatter3` /        ``hf3_alg_*`` / ``sigma3_*``）
:class:`Hf2Alg` / :class:`Hf3Alg` /
:class:`Sigma3`
----------------------------  -------------------------------  ------------------------------
``FractureNetwork`` /          ``zml.dll`` 的 ``zml::frac``     ``zmlx/exts/_frac.py``
``DDMSolution2`` /             （``frac_nt_*`` / ``frac_mat_*`` /
``InfMatrix`` / ``Dfn2`` /     ``ddm_sol2_*`` / ``dfn2d_*``）
``Lattice3`` / ``FracAlg``
============================  ===============================  ==============================

所以：**本模块不是 ``_frac.py`` 的兼容层 / 别名层**。它自己加载一份独立的
``frac.dll``；``from zmlx.exts import *`` 只是把 ``zmlx/exts/__init__.py`` 从
``_frac`` 导出的那些名字（``FractureNetwork`` / ``DDMSolution2`` / ``InfMatrix`` /
``Dfn2`` / ``Lattice3`` / ``FracAlg``）**顺带**也带进来，于是
``zmlx.exts.frac.FractureNetwork`` 与 ``zmlx.exts.FractureNetwork`` 是**同一个**
对象，而 ``FractureNetwork2`` 是**另一个**类。混用会得到「类型断言失败」或者
「句柄指向另一个 DLL 的对象」。

C++ 出处（只读内核 ``zml/``）：

* ``zml/hf2/*.h`` —— 二维水力裂缝模型：``network.h`` / ``frac_data.h`` /
  ``frac_elem.h`` / ``frac_manager.h`` / ``add_frac.h`` / ``extend_tip.h`` /
  ``create_branch.h`` / ``update_*.h`` / ``exhistory.h`` / ``frac_scatter.h``；
  导出头 ``zml/dll/exports/{frac2,fnet2,fmanager2,hf2,hf2_alg,exhistory,fsc3}.h``。
* ``zml/hf3`` 相关的算法实际写在 ``zml/hf2/*.h``（``classify_nodes.h``、
  ``update_node_len.h``、``update_bond_geometry.h`` 等）＋ ``zml/seepage/model.h``；
  导出头 ``zml/dll/exports/hf3_alg.h``。
* ``zml/sigma3.h`` —— 三维诱导应力基本解；导出头 ``zml/dll/exports/sigma3.h``。

几何 / 拓扑模型
    * 二维平面、单位 m。:class:`FractureNetwork2` 是「顶点（``vtx_data_ty``，
      只有位置）＋ 裂缝单元（``frac_data_ty``，``ds`` / ``dn`` / ``h`` /
      ``fric`` / ``p0`` / ``k`` ＋属性表）」组成的**图**；裂缝单元存成
      ``std::set<shared_ptr>`` 并按 **uid 升序**排列，所以
      :meth:`FractureNetwork2.get_fractures` 的顺序是**创建顺序**，
      不是插入下标。
    * :class:`Hf3Alg` 那一组函数把这张二维网络铺到 ``Seepage`` 的
      **多层 Cell** 上（固定层 = 天然裂缝，活动层 = 水力裂缝），
      于是二维拓扑变成了三维渗流网格。
    * :class:`Sigma3` 是三维点源（矩形/三角形单元）的诱导应力，跟上面的
      二维 DDM 是两套东西。

单位
    m（坐标、长度、缝高 ``h``、``ds`` / ``dn``）、Pa（应力、``p0``）、
    Pa/m（``k``：``dn`` 每变化 1 m 的压力增量）。角度：内核一律用**弧度**
    （``create_branch`` / ``extend`` 的 ``dangle_max`` / ``adjust`` 的
    ``angle_min``）。

索引与属性
    * 裂缝单元**没有**稳定的整数下标：内核用 uid 排序，且 ``get_fractures``
      返回的列表每次都是新拼的。
    * 自定义属性 ID 是 ``size_t``，``< 1000`` 才存得下（``ZML_ATTR_NMAX``）；
      未设置读到 ``ZML_ATTR_INF`` = ``1.0e200``。
    * 本模块多处用 ``99999999``（而不是 ``IDX_INF``）当「不指定这个属性」，
      因为 ``99999999 >= 1000``，内核一定读不到。

数据所有权
    * :class:`Fracture2` **没有** ``new_*``/``del_*``：它的 ``handle`` 是
      ``fnet2_get_fractures`` 从网络里取出的 ``fracture_ty*``（对象由
      ``shared_ptr`` 持有），归网络所有；网络析构或删掉该裂缝后失效。
    * 其余类都是 ``HasHandle``：自己 ``create`` 的会自己释放，``handle=`` 传进来的
      只包装、不释放。

线程安全
    内核内部大量 ``parallel_for``；Python 侧无锁。同一个 handle 不要跨线程并发调用。

依赖与加载失败
    ``core = DllCore(dll_obj=load_cdll(name='frac.dll', first=os.path.dirname(__file__)))``
    —— ``frac.dll`` 必须和本包放在一起。⚠️ 加载失败**不会**让 import 失败
    （``load_cdll`` 只发一条 warning，``DllCore`` 会收到 ``dll_obj=None``），
    但此后每个 ``core.xxx(...)`` 都是 ``None``，一调用就
    ``TypeError: 'NoneType' object is not callable``。

弃用
    :meth:`InfManager2.update_boundary` 已弃用（调用即发 ``DeprecationWarning``），
    请用 :meth:`FractureNetwork2.update_boundary`。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 说清「本模块不是 _frac.py 的别名层」
以及 ``frac.dll``(``zml::hf2``) 与 ``zml.dll``(``zml::frac``) 两套实现的区别；
补 C++ 出处（``zml/hf2/*.h``、``zml/sigma3.h`` 与
``zml/dll/exports/{frac2,fnet2,fmanager2,hf2,hf2_alg,exhistory,fsc3,hf3_alg,sigma3}.h``）、
图/多层 Cell 模型、单位与弧度约定、uid 排序而非下标、``99999999`` 哨兵、
句柄所有权、线程安全、``frac.dll`` 缺失时的表现，以及弃用项。"""
from zmlx.system import warn
from zmlx.exts import *

core = DllCore(dll_obj=load_cdll(name='frac.dll',
                                 first=os.path.dirname(__file__)))


class Fracture2:
    """二维裂缝单元（一条线段 ＋ 一组裂缝属性）。

    C++ 对应：``zml::hf2::fracture_ty`` ＝ ``basic_fracture<frac_data_ty, vtx_data_ty>``
    （``zml/hf2/network.h``、``frac_data.h``），导出见
    ``zml/dll/exports/frac2.h``（``frac2_*``）。

    ⚠️ 这个类**没有** ``new_frac2`` / ``del_frac2``，实例只能由
    :meth:`FractureNetwork2.get_fractures` 从网络里取出来 —— 它是一层**视图**，
    ``handle`` 是网络 ``std::set`` 里 ``shared_ptr`` 指向的对象地址，**不拥有**内存。

    单位：m（``pos`` / ``h`` / ``ds`` / ``dn``）、Pa（``p0``）、Pa/m（``k``）。

    与 ``zml::frac::bond_ty``（``zmlx.exts.FractureNetwork.Fracture``）的区别：
    那边 ``set_dn`` 会把值夹到 ``<= 0``，这边的 ``frac_data_ty`` **不夹取**，
    只有 Python setter 的 ``assert`` 挡一下。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、无 new/del（纯视图、句柄不归己）、
    单位，以及与 ``zml::frac::bond_ty`` 在 ``dn`` 夹取上的差异。"""

    def __init__(self, handle):
        """包装一个已存在的裂缝单元（只存句柄，不复制、不释放）。

        Args:
            handle: ``fnet2_get_fractures`` 返回的 ``void*``（实际是
                ``zml::hf2::fracture_ty*``）。本对象**不接管**生命周期。

        Notes:
            一般不要直接构造，用 :meth:`FractureNetwork2.get_fractures`。

        Modified by DeepSeek, 2026-11-20: 补参数语义与推荐入口（此前无 docstring）。"""
        self.handle = handle

    core.use(c_double, 'frac2_get_pos',
             c_void_p, c_size_t)

    @property
    def pos(self):
        """裂缝（线段）的位置。

        Returns:
            list: ``[x0, y0, x1, y1]``，单位 m。C++ ``frac2_get_pos(idx)`` 的实现是
            ``get_vertex(idx / 2)->get_pos().at(idx % 2)`` —— 前两个是顶点 0，后两个是
            顶点 1。

        Modified by DeepSeek, 2026-11-20: 补 C++ 取值方式（前两个属于顶点 0）。"""
        return [core.frac2_get_pos(self.handle, i) for i in range(4)]

    core.use(c_size_t, 'frac2_get_uid',
             c_void_p)

    @property
    def uid(self):
        """裂缝的全局 ID。

        在程序启动之后，裂缝的 ID 将会是唯一的、并且是递增的，因此 uid 越大表明裂缝
        创建得越晚；在裂缝扩展的过程中，也可以用这个 uid 判断哪些裂缝是新的。

        Returns:
            int: ``frac2_get_uid`` → ``get_uid()``；由内核 ``make_uid()`` 在建边时赋值。

        Notes:
            * :class:`FractureNetwork2` 内部用 uid 排序（``zml::hf2::uid_less``），
              所以 ``get_fractures()`` 返回的顺序就是 uid 升序。
            * 取值失败时 C++ 返回 ``size_t`` 最大值（``-1`` 语义），不要当合法 uid 用。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、与 ``get_fractures`` 排序的关系、
        以及失败时的返回值。"""
        return core.frac2_get_uid(self.handle)

    core.use(None, 'frac2_set_ds',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_ds',
             c_void_p)

    @property
    def ds(self):
        """剪切位移间断 ``ds``。单位 m。

        Returns:
            float: 当前值（C++ ``frac2_get_ds``，不夹取）。

        Modified by DeepSeek, 2026-11-20: 补单位与「不夹取」。"""
        return core.frac2_get_ds(self.handle)

    @ds.setter
    def ds(self, value):
        """设置剪切位移间断 ``ds``。

        Args:
            value (float): 单位 m，要求 ``-1e6 < value < 1e6``（Python 侧断言）。

        Raises:
            AssertionError: 超出 ``(-1e6, 1e6)``。内核不做范围检查。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、单位与断言范围。"""
        assert -1e6 < value < 1e6
        core.frac2_set_ds(self.handle, value)

    core.use(None, 'frac2_set_dn',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_dn',
             c_void_p)

    @property
    def dn(self):
        """法向位移间断 ``dn``。单位 m（张开为负）。

        Returns:
            float: 当前值（C++ ``frac_data_ty::get_dn``，**不夹取** —— 与
            ``zml::frac::bond_ty`` 不同，那边会夹到 ``<= 0``）。

        Modified by DeepSeek, 2026-11-20: 补「不夹取」及与另一套 bond_ty 的对比。"""
        return core.frac2_get_dn(self.handle)

    @dn.setter
    def dn(self, value):
        """设置法向位移间断 ``dn``。

        Args:
            value (float): 单位 m，要求 ``-1e6 < value < 1.0``（Python 侧断言）。
                注意上界是 ``1.0`` 而不是 0。

        Raises:
            AssertionError: 超出 ``(-1e6, 1.0)``。内核不夹取。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、单位与断言区间。"""
        assert -1e6 < value < 1.0
        core.frac2_set_dn(self.handle, value)

    core.use(None, 'frac2_set_h',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_h',
             c_void_p)

    @property
    def h(self):
        """裂缝的高度 ``h``。单位 m。

        Returns:
            float: 当前值，恒 ``>= 1.0e-10``（C++ ``max(1.0e-10, _Myh)``）；
            新建对象默认 ``1.0e10``（``ZML_HF2_H_DEFAULT``）。

        Modified by DeepSeek, 2026-11-20: 补单位、``>= 1e-10`` 夹取与默认值。"""
        return core.frac2_get_h(self.handle)

    @h.setter
    def h(self, value):
        """设置裂缝高度 ``h``。

        Args:
            value (float): 单位 m，要求 ``-1.0e-2 < value < 1e100``（Python 侧断言）；
                ``< 1.0e-10`` 的正值会被内核夹到 ``1.0e-10``。

        Raises:
            AssertionError: 超出 ``(-1e-2, 1e100)``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、单位与两端夹取。"""
        assert -1.0e-2 < value < 1e100
        core.frac2_set_h(self.handle, value)

    core.use(None, 'frac2_set_fric',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_fric',
             c_void_p)

    @property
    def fric(self):
        """摩擦系数（C++ ``fric``）。

        Returns:
            float: 当前值，恒落在 ``[0.01, 100]``（C++ ``get_modified(_Myfric, 0.01,
            100.0)``）；新建对象默认 ``0.9``。

        Notes:
            进的是 ``zml/hf2/update_disp.h::__Update_ds`` 的库仑摩擦判据。

        Modified by DeepSeek, 2026-11-20: 补范围夹取、默认值与用途。"""
        return core.frac2_get_fric(self.handle)

    @fric.setter
    def fric(self, value):
        """设置摩擦系数。

        Args:
            value (float): 要求 ``0 < value < 100``（Python 侧断言）；无量纲。
                ⚠️ 即使过了断言（例如 0.001），内核也会把它夹到 ``0.01``。

        Raises:
            AssertionError: 不满足 ``0 < value < 100``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与「断言过了仍可能被内核夹」。"""
        assert 0 < value < 100
        core.frac2_set_fric(self.handle, value)

    core.use(None, 'frac2_set_p0',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_p0',
             c_void_p)

    @property
    def p0(self):
        """当 ``dn = 0`` 时的缝内流体压力（内部流体压力随裂缝开度增加、即随
        ``dn`` 变小而降低）。单位 Pa。

        Returns:
            float: 当前值（C++ ``get_p0``，不夹取）。

        Notes:
            缝内压力公式是 ``fp = p0 + k * dn``（C++ 注释里写的是
            ``p = max(0, p0 + k * dn)``，但实现**没有**做那个 ``max``）。

        Modified by DeepSeek, 2026-11-20: 补单位 Pa、公式与「注释里的 max 并未实现」。"""
        return core.frac2_get_p0(self.handle)

    @p0.setter
    def p0(self, value):
        """设置 ``dn = 0`` 时的缝内流体压力。

        Args:
            value (float): 单位 Pa（内核不夹取）。

        Modified by DeepSeek, 2026-11-20: 补单位与不夹取。"""
        core.frac2_set_p0(self.handle, value)

    core.use(None, 'frac2_set_k',
             c_void_p, c_double)
    core.use(c_double, 'frac2_get_k',
             c_void_p)

    @property
    def k(self):
        """``dn`` 增大 1（缝宽减小 1 m）时的压力增加量，``>= 0``。单位 Pa/m。

        Returns:
            float: 当前值，恒 ``>= 0``（C++ ``max(0.0, _Myk)``）。

        Modified by DeepSeek, 2026-11-20: 补单位 Pa/m 与 ``>= 0`` 夹取。"""
        return core.frac2_get_k(self.handle)

    @k.setter
    def k(self, value):
        """设置 ``k``（``dn`` 每变化 1 m 的压力增量）。

        Args:
            value (float): 单位 Pa/m，要求 ``0 <= value``（Python 侧断言 + C++ 夹取）。

        Raises:
            AssertionError: 负值。

        Modified by DeepSeek, 2026-11-20: 补单位与「断言 + 内核双重挡负值」。"""
        assert 0 <= value
        core.frac2_set_k(self.handle, value)

    core.use(c_double, 'frac2_get_attr',
             c_void_p, c_size_t)
    core.use(None, 'frac2_set_attr',
             c_void_p, c_size_t, c_double)

    def get_attr(self, index, min=-1.0e100, max=1.0e100,
                 default_val=None):
        """读取第 ``index`` 个「属性」—— 既包括真正的自定义属性，也包括几个物理量的别名。

        Args:
            index (int): 属性 ID。``None`` → 返回 ``default_val``。
                **负数**走内置别名（见下表）。
            min (float): 有效范围的下界（参数名就叫 ``min``，不是笔误）。
                默认为 ``-1.0e100``。
            max (float): 有效范围的上界。默认为 ``1.0e100``。
            default_val (float, optional): 读不到 / 超出范围时返回的值。默认为 None。

        Returns:
            float or None: 属性值或 ``default_val``。

        负数索引的含义（C++ 里没有，是 Python 侧映射的）：

        ======  =========================
        index   返回
        ======  =========================
        -1      ``ds``（剪切间断，m）
        -2      ``dn``（法向间断，m）
        -3      ``h``（缝高，m）
        -4      ``fric``（摩擦系数）
        -5      ``p0``（Pa）
        -6      ``k``（Pa/m）
        -11     缝宽 ``-dn``（m）
        其它负  ``default_val``
        ======  =========================

        Notes:
            非负索引走内核 ``frac2_get_attr``：未设置的属性读到 ``ZML_ATTR_INF``
            （``1.0e200``），默认上界 ``1e100`` 于是判为「不存在」。

        Modified by DeepSeek, 2026-11-20: 补负数索引对照表（含 -11 = 缝宽）、``min``/``max``
        的语义与默认值、以及 ``ZML_ATTR_INF`` 判据。"""
        if index is None:
            return default_val
        if index < 0:
            if index == -1:
                return self.ds
            if index == -2:
                return self.dn
            if index == -3:
                return self.h
            if index == -4:
                return self.fric
            if index == -5:
                return self.p0
            if index == -6:
                return self.k
            if index == -11:  # 宽度
                return -self.dn
            return default_val
        value = core.frac2_get_attr(self.handle, index)
        if min <= value <= max:
            return value
        else:
            return default_val

    def set_attr(self, index, value):
        """写第 ``index`` 个「属性」（自定义属性或物理量别名）。

        Args:
            index (int): 属性 ID；``None`` → 什么都不做。
                负数只认 ``-1`` ~ ``-6``（分别写 ``ds`` / ``dn`` / ``h`` / ``fric`` /
                ``p0`` / ``k``），**其它负值直接返回 self，不报错**。
                ⚠️ 没有 ``-11``（缝宽是只读的，写不了）。
            value (float): 要写的值；``None`` → 写成 ``1.0e200``（等价于删除该属性）。

        Returns:
            Fracture2: ``self``（便于链式调用）。

        Notes:
            与 :meth:`get_attr` 不对称：这里没有 ``min`` / ``max`` 过滤，也没有负索引的
            ``AssertionError``。

        Modified by DeepSeek, 2026-11-20: 补负数索引只认 -1~-6（无 -11）、``None`` 等于删属性、
        链式返回，以及与 get_attr 的不对称。"""
        if value is None:
            value = 1.0e200
        if index is None:
            return self
        if index < 0:
            if index == -1:
                self.ds = value
                return self
            if index == -2:
                self.dn = value
                return self
            if index == -3:
                self.h = value
                return self
            if index == -4:
                self.fric = value
                return self
            if index == -5:
                self.p0 = value
                return self
            if index == -6:
                self.k = value
                return self
            else:
                return self
        else:
            core.frac2_set_attr(self.handle, index, value)
            return self


class FractureNetwork2(HasHandle):
    """二维裂缝网络：顶点 ＋ 裂缝单元组成的图。

    C++ 对应：``zml::hf2::network_ty`` ＝ ``basic_network<frac_data_ty, vtx_data_ty>``
    （``zml/hf2/network.h``），导出见 ``zml/dll/exports/fnet2.h``（``new_fnet2`` /
    ``del_fnet2`` / ``fnet2_*``）。相邻算法在 ``zml/hf2/`` 下：``add_frac.h``（铺裂缝）、
    ``extend_tip.h`` / ``create_branch.h``（扩展）、``update_dist2tip.h`` /
    ``update_cluster.h`` / ``update_fh.h`` / ``update_boundary.h`` / ``mark_tips.h`` /
    ``mark_length.h``。

    结构要点：

    * 顶点（``vtx_data_ty``）只有位置；裂缝单元（``frac_data_ty``）才有
      ``ds`` / ``dn`` / ``h`` / ``fric`` / ``p0`` / ``k`` 和属性表；
    * 两者都存在 ``std::set`` 里、按 **uid 升序**，所以
      :meth:`get_fractures` 的顺序是**创建顺序**（不是插入下标，也没有按索引取单条
      裂缝的接口）；
    * 一个顶点可以连 1 条（尖端）、2 条（穿过/拐点）或 3 条以上（分叉/交叉）裂缝，
      扩展类算法都靠这个「度」来找尖端。

    ⚠️ 与 ``zmlx.exts.FractureNetwork``（``zml.dll`` 的 ``zml::frac``）**不是**同一套
    实现，两类不能互相传参。

    单位：m / Pa / Pa·m⁻¹；角度用**弧度**。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、set-by-uid 的存储与顺序、顶点度数
    （尖端判据）、以及与 ``zml::frac`` 那套的区别。"""
    core.use(c_void_p, 'new_fnet2')
    core.use(None, 'del_fnet2',
             c_void_p)

    def __init__(self, handle=None):
        """创建（或包装）一个二维裂缝网络。

        Args:
            handle (optional): 既有网络的句柄（``new_fnet2`` 的返回值）。给了就只包装、
                不释放。默认为 None（此时调用 ``new_fnet2`` 新建一个空网络）。

        Notes:
            新建出来的是空网络（``frac_n == 0``、``vtx_n == 0``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、句柄语义与空网络。"""
        super(FractureNetwork2, self).__init__(handle, core.new_fnet2,
                                               core.del_fnet2)

    def __str__(self):
        """返回网络的简短字符串。

        Returns:
            str: ``FractureNetwork2(handle = ..., vtx_n = ..., frac_n = ...)``。

        Notes:
            ⚠️ 这里把 ``handle`` 原样格式化（``c_void_p`` 的 repr），
            而 ``__repr__`` 没有定义 —— 所以 ``repr(net)`` 走的是默认实现，
            想看这个字符串请用 ``str(net)`` / ``print(net)``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与「只有 __str__、没有 __repr__」。"""
        return (f'FractureNetwork2(handle = {self.handle}, '
                f'vtx_n = {self.vtx_n}, frac_n = {self.frac_n})')

    core.use(None, 'fnet2_save',
             c_void_p, c_char_p)
    core.use(None, 'fnet2_load',
             c_void_p, c_char_p)

    def save(self, path):
        """序列化保存整个裂缝网络。

        按**扩展名**选格式（``zml/archive.h::get_format``：最后一个 ``.`` 之后转小写，
        含 ``txt``/``text`` → 文本，含 ``xml`` → XML，其余 → 二进制）。
        C++: ``fnet2_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 不是 ``None`` 也不是 ``str``（代码只判了 ``is not None``，
                随后 ``make_c_char_p`` 会失败）。这条比 :meth:`zmlx.exts.Dfn2.save`
                更严格 —— 那边非 ``str`` 会静默跳过。

        Notes:
            * 不会自动建父目录（这一点与本包的 ``zml::frac`` 那套不同）。
            * 二进制格式跨平台不可互读。

        Modified by DeepSeek, 2026-11-20: 补格式规则、``None`` 与非 ``str`` 的行为差异、
        不建父目录、跨平台限制。"""
        if path is not None:
            core.fnet2_save(self.handle, make_c_char_p(path))

    def load(self, path):
        """读取序列化文件（格式按扩展名推断，见 :meth:`save`）。

        Args:
            path (str): 文件路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 不是 ``None`` 也不是 ``str``。
            RuntimeError: 内核读取失败（文件不存在 / 格式不匹配 / 版本不兼容）。

        Notes:
            读取会**替换**当前内容（C++ 的 ``serialize`` 在 load 分支里先 ``clear()``）。
            这里**没有** ``check_ipath``，文件不存在时由内核报错。

        Modified by DeepSeek, 2026-11-20: 补 Raises、替换语义与「没有 check_ipath」。"""
        if path is not None:
            core.fnet2_load(self.handle, make_c_char_p(path))

    core.use(c_size_t, 'fnet2_get_frac_n',
             c_void_p)

    @property
    def frac_n(self):
        """裂缝单元（边）的数量。

        Returns:
            int: ``fnet2_get_frac_n`` → ``get_fractures().size()``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与 C++ 出处。"""
        return core.fnet2_get_frac_n(self.handle)

    core.use(c_size_t, 'fnet2_get_vtx_n',
             c_void_p)

    @property
    def vtx_n(self):
        """顶点（节点）的数量。

        Returns:
            int: ``fnet2_get_vtx_n`` → ``get_vertexes().size()``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与 C++ 出处。"""
        return core.fnet2_get_vtx_n(self.handle)

    core.use(None, 'fnet2_add',
             c_void_p, c_double, c_double, c_double,
             c_double, c_double)

    def add_fracture(self, pos, lave):
        """在给定两点之间铺一条裂缝（会自动分割/吸附到已有拓扑）。

        C++: ``fnet2_add`` → ``zml::hf2::add_frac(network, pA, pB, lave)``
        （``zml/hf2/add_frac.h``）。

        Args:
            pos (list | tuple): 四个数 ``(x0, y0, x1, y1)``，单位 m。
            lave (float): **平均单元长度**（m）。内核据此定三个尺度：
                ``leps = 0.0001 * lave``（吸附到已有顶点的容差）、
                ``lmin = 0.2 * lave``（过短单元合并）、``lmax = 2.0 * lave``（过长单元分割）。

        Raises:
            AssertionError: ``len(pos) != 4``。
            RuntimeError: 内核报错（例如 ``lave`` 非正导致坐标退化）。

        Notes:
            * 会与已有裂缝**求交**并在交点处断开，所以一次调用可能产生**多条**裂缝单元。
            * 返回 None —— 不告诉你是哪几条。
            * ``lave`` 越小单元越密，但 DDM 影响矩阵是 O(N²)，别设得过小。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``lave`` 派生出的三个尺度、求交断开的
        后果、返回 None 以及 O(N²) 的代价提醒。"""
        assert len(pos) == 4
        core.fnet2_add(self.handle, *pos, lave)

    core.use(None, 'fnet2_get_fractures',
             c_void_p, c_void_p)

    def get_fractures(self, buffer=None):
        """返回所有的裂缝单元（**按 uid 升序**，即创建顺序）。

        C++: ``fnet2_get_fractures`` → 遍历 ``get_fractures()``（``std::set`` +
        ``uid_less``）把 ``void*`` 塞进 ``vector<void*>*``。

        Args:
            buffer (PtrVector, optional): 复用的输出缓冲；不是 ``PtrVector`` 就新建一个。
                默认为 None。

        Returns:
            list[Fracture2]: 每个元素是 :class:`Fracture2` 视图（句柄归网络所有）。

        Notes:
            * 顺序不等于「插入下标」：删掉再新增会让 uid 变大，新裂缝总排在后面。
            * 返回的视图只在网络结构不变时有效。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、uid 排序（非下标）、返回类型与失效条件。"""
        if not isinstance(buffer, PtrVector):
            buffer = PtrVector()
        core.fnet2_get_fractures(self.handle, buffer.handle)
        return [Fracture2(handle=buffer[i])
                for i in range(buffer.size)]

    core.use(None, 'fnet2_adjust',
             c_void_p, c_double, c_double)

    def adjust(self, lave, angle_min=0.4):
        """调整裂缝格局，尽量避免病态情况（过短单元、悬空尖端、尖锐夹角）。

        C++: ``fnet2_adjust`` → ``zml::hf2::adjust_frac``（``zml/hf2/add_frac.h``），
        内部是一个 ``while`` 循环，反复做三件事直到它们**都不再改动**：

        1. ``__Remove_short``：合并/删除短于 ``0.2 * lave`` 的单元；
        2. ``__Move_tip_to_frac``：把「悬空且延长后会撞上别的裂缝」的尖端搬到交点；
        3. ``__Remove_sharp``：把夹角小于 ``angle_min`` 的尖锐分叉处理掉。

        Args:
            lave (float): 平均单元长度（m），决定 ``0.2 * lave`` 这个尺度。
            angle_min (float, optional): 允许的最小夹角，单位**弧度**。默认为 0.4
                （≈ 23°）。

        Raises:
            RuntimeError: 内核报错（迭代过程中拓扑异常等）。

        Notes:
            * ⚠️ 会**删/改**已有裂缝单元与顶点 —— 之后所有 ``Fracture2`` 视图失效，
              ``InfManager2`` 也必须重建。
            * 反复迭代直到收敛，代价与裂缝数相关，别在每次时间步里都调。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与三步循环、``angle_min`` 的单位、
        会破坏已有视图与必须重建 InfManager2。"""
        core.fnet2_adjust(self.handle, lave, angle_min)

    core.use(c_size_t, 'fnet2_create_branch',
             c_void_p, c_void_p, c_void_p,
             c_double)
    core.use(c_size_t, 'fnet2_extend_tip',
             c_void_p, c_void_p, c_void_p,
             c_double, c_double, c_double, c_double)
    core.use(c_size_t, 'fnet2_extend_tip3',
             c_void_p,
             c_void_p, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double,
             c_void_p,
             c_double, c_double, c_double, c_double)

    def extend(self, kic=None, sol2=None, lave=None,
               dn_min=1.0e-7, lex=0.3,
               dangle_max=10.0,
               has_branch=True, z=0, left=None, right=None):
        """尝试扩展裂缝（尖端扩展 + 可选的分叉），返回「扩展动作」的数量。

        C++ 两个入口，按参数分别调用（同一个方法里可能**两个都调**）：

        * ``has_branch=True`` → ``fnet2_create_branch`` → ``zml::hf2::create_branch``
          （``zml/hf2/create_branch.h``）：只在度为 2 或 3 的顶点上试，且要求该顶点
          周围的「最大角度空隙」足够大（度 2 时 ``>= 1.5*pi``，度 3 时 ``>= 0.95*pi``），
          再在空隙里以 ``0.1 rad`` 步长找 ``K > KIC`` 的方向；
        * ``0.01 < lex < 0.99`` → ``fnet2_extend_tip`` 或 ``fnet2_extend_tip3``
          （``zml/hf2/extend_tip.h``）：对每个尖端算 ``K``，在
          ``current_angle ± dangle_max`` 内以 ``0.01 rad`` 步长找 ``K/KIC`` 最大方向，
          只有 ``max >= 1`` 才真的长出去，长度 = ``lave * lex``。

        Args:
            kic (Tensor2, optional): 断裂韧性场，按 ``get_along(方向)`` 取各向异性值。
                走 ``has_branch`` 或 ``Tensor2`` 版 ``extend_tip`` 时都必须是 ``Tensor2``。
                默认为 None。
            sol2 (DDMSolution2, optional): ``zml.dll`` 的 DDM 基本解（提供 ``G``/``nu``）。
                默认为 None。
            lave (float, optional): 平均单元长度（m）；分支与扩展都要用。默认为 None。
            dn_min (float, optional): 尖端开度阈值（m）：``|dn| < dn_min`` 的尖端不扩展。
                默认为 ``1.0e-7``。
            lex (float, optional): 扩展长度与 ``lave`` 的**比值**，必须落在
                ``(0.01, 0.99)`` 才会走尖端扩展。默认为 0.3。
            dangle_max (float, optional): 最大搜索偏转角，单位**弧度**。默认为 10.0 ——
                ⚠️ C++ 会先 ``max(0, min(dangle_max, 1.5))``，所以默认值实际被夹成
                **1.5**。
            has_branch (bool, optional): 是否尝试分叉。默认为 True。
            z (float, optional): 三维 KIC 场（``Tensor3Matrix3``）取样的 z 坐标（m）。
                只有走 ``extend_tip3`` 时才用。默认为 0。
            left (list, optional): 三维 KIC 场的左下角 ``[x, y, z]``（m），走
                ``extend_tip3`` 时必给。默认为 None。
            right (list, optional): 三维 KIC 场的右上角 ``[x, y, z]``（m），走
                ``extend_tip3`` 时必给。默认为 None。

        Returns:
            int: 内核返回的「动作数」之和 —— ``create_branch`` 返回**新增分支数**，
            ``extend_tip`` 返回**被扩展的尖端数**。⚠️ 它**不是**新增的裂缝单元数：
            ``extend_frac`` 可能只是把尖端拉长而不新增单元，一次扩展也可能被切成多段。

        Raises:
            AssertionError: ``has_branch=True`` 时 ``kic`` 不是 ``Tensor2``、``sol2`` 不是
                ``DDMSolution2``、或 ``lave is None``；走尖端扩展时同样的类型断言，
                以及 ``kic`` 既不是 ``Tensor2`` 也不是 ``Tensor3Matrix3``、
                ``left``/``right`` 缺失。
            RuntimeError: 内核报错（例如 KIC 场在取样点给出非正值）。

        Notes:
            * 默认参数组合（``has_branch=True`` 且 ``lex=0.3``）会**两件事都做**。
            * 扩展/分叉会新增顶点与裂缝，之前的视图失效、``InfManager2`` 过期。
            * ``k`` 的绝对值标定见 ``DDMSolution2.adjust_coeff``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 两个入口与前后的判据（度 2/3、角度空隙、
        ``K/KIC >= 1``、0.01/0.1 rad 搜索步长）、``dangle_max`` 默认值实际被夹到 1.5、
        返回值是「动作数」而非新增单元数、``lex`` 是比值，以及完整的 Raises。"""
        count = 0
        if has_branch:
            assert isinstance(kic, Tensor2)
            assert isinstance(sol2, DDMSolution2)
            assert lave is not None
            count += core.fnet2_create_branch(
                self.handle, kic.handle,
                sol2.handle, lave)
        if 0.01 < lex < 0.99:
            assert isinstance(sol2, DDMSolution2)
            assert lave is not None
            if isinstance(kic, Tensor2):
                assert isinstance(kic, Tensor2)
                count += core.fnet2_extend_tip(
                    self.handle, kic.handle,
                    sol2.handle,
                    dn_min, lave, lex, dangle_max)
            else:
                assert isinstance(kic, Tensor3Matrix3)
                assert left is not None
                assert right is not None
                count += core.fnet2_extend_tip3(
                    self.handle, kic.handle,
                    left[0], left[1], left[2],
                    right[0], right[1], right[2],
                    z,
                    sol2.handle, dn_min, lave, lex,
                    dangle_max)
        return count

    core.use(None, 'fnet2_get_induced',
             c_void_p, c_void_p, c_void_p,
             c_double, c_double, c_double, c_double)

    def get_induced(self, pos, sol2):
        """返回所有裂缝单元在给定位置产生的诱导应力（直接求和，不走影响矩阵）。

        C++: ``fnet2_get_induced`` → 对每条裂缝调
        ``ddm_sol2_ty::get_induced(观测位置, 裂缝位置, ds, dn, h)`` 再累加。

        Args:
            pos (list): 观测位置，长度 2 或 4（单位 m）：

                * ``len == 2`` → ``(x, y)`` 点；
                * ``len == 4`` → 线段 ``(x0, y0, x1, y1)``。

                内核的判据是 ``|x1 - x2| <= 1e-50`` **且** ``|y1 - y2| <= 1e-5`` 才算「点」，
                长度 4 但两端重合时同样退化为点。
            sol2 (DDMSolution2): ``zml.dll`` 的 DDM 基本解。

        Returns:
            Tensor2: **整体坐标系**下的应力张量（分量按 ``tensor2_ty(xx, yy, xy)``）。

        Raises:
            AssertionError: ``sol2`` 不是 ``DDMSolution2``；``len(pos)`` 不是 2 或 4。

        Notes:
            每次调用都是 O(裂缝数) 的直接求和，没有缓存；要反复算同一批点请自己先建
            ``InfManager2``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、点/线段判据、返回在整体坐标系、
        复杂度与「无缓存」。"""
        assert isinstance(sol2, DDMSolution2)
        stress = Tensor2()
        if len(pos) == 2:
            core.fnet2_get_induced(
                self.handle, stress.handle, sol2.handle,
                *pos, *pos)
        else:
            assert len(pos) == 4
            core.fnet2_get_induced(
                self.handle, stress.handle, sol2.handle,
                *pos)
        return stress

    core.use(None, 'fnet2_update_h_by_layers',
             c_void_p, c_void_p, c_size_t,
             c_double, c_double)

    def update_h_by_layers(self, layers, fa_id, layer_h, w_min):
        """用多层渗流模型里的流体体积来更新各裂缝单元的缝高 ``h``。

        C++: ``fnet2_update_h_by_layers`` → ``zml::hf2::update_h_by_layers``
        （``zml/hf2/update_h_by_layers.h``）：

        * 对每条裂缝：``n0`` = 层数，``n1`` = 其中「缝宽 ``fv / (长度 * layer_dh) > w_min``」
          的层数；
        * 若当前 ``h`` 还是未初始化的哨兵值（``>= 0.9 * 1e10``）则先取 ``layer_dh``；
        * 最终 ``h = max(h, layer_dh * n1, layer_dh)`` —— 只增不减。

        Args:
            layers (list | PtrVector): 各层的 ``Seepage``；不是 ``PtrVector`` 时会用
                ``PtrVector.from_objects`` 包一层。
            fa_id (int): 裂缝上存「对应 Cell 的 ID」的属性 ID。
            layer_h (float): 单层厚度（m），C++ 要求 ``0 < layer_h < 1.0e5``。
            w_min (float): 判定「该层已张开」的缝宽阈值（m）。

        Raises:
            RuntimeError: ``layer_h`` 越界、层数不一致（C++ 断言
                ``n0 == 0 或 n0 == 层数``）、或 ``h >= 1e10`` 未被初始化。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``n0``/``n1`` 的算法、
        「只增不减」与 ``layer_h`` 的取值范围。"""
        if not isinstance(layers, PtrVector):
            layers = PtrVector.from_objects(layers)
        core.fnet2_update_h_by_layers(
            self.handle, layers.handle, fa_id,
            layer_h, w_min)

    core.use(None, 'fnet2_copy_attr',
             c_void_p, c_size_t, c_size_t)

    def copy_attr(self, idest, isrc):
        """把属性 ``isrc`` 的值复制到属性 ``idest`` —— **对全体裂缝**逐个做。

        C++: ``fnet2_copy_attr`` 的实现就是遍历 ``get_fractures()`` 做
        ``fptr->set_attr(idest, fptr->get_attr(isrc))``。

        Args:
            idest (int): 目标属性 ID（写入方）。
            isrc (int): 源属性 ID（读取方）。

        Notes:
            ⚠️ 原文档写「将 ID 为 ``isrc`` 的**裂缝单元**属性复制到 idest 位置」，容易被
            读成「只处理某一条裂缝」—— 实际是**全网络**的属性 ID 级别复制（把整列值
            搬个位置）。单条裂缝请用 ``Fracture2.set_attr`` / ``get_attr``。

        Modified by DeepSeek, 2026-11-20: 纠正语义 —— 这是**全网络**的属性列复制，不是单条
        裂缝的属性复制。"""
        core.fnet2_copy_attr(self.handle, idest, isrc)

    core.use(c_double, 'fnet2_get_dn_min', c_void_p)
    core.use(c_double, 'fnet2_get_dn_max', c_void_p)

    @property
    def dn_min(self):
        """全体裂缝单元 ``dn`` 的最小值。

        Returns:
            float: ``fnet2_get_dn_min``；**空网络时返回 ``+1.0e100``**（哨兵值，不是 0）。

        Notes:
            ``dn`` 越负缝越开，所以「最小值」对应**开度最大**的裂缝；别按字面把它当
            「最小开度」（最小开度应看 ``-dn_max``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处、空网络哨兵值，
        以及「最小 dn = 最大开度」这个易错点。"""
        return core.fnet2_get_dn_min(self.handle)

    @property
    def dn_max(self):
        """全体裂缝单元 ``dn`` 的最大值。

        Returns:
            float: ``fnet2_get_dn_max``；**空网络时返回 ``-1.0e100``**（哨兵值）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处与空网络哨兵值。"""
        return core.fnet2_get_dn_max(self.handle)

    core.use(c_double, 'fnet2_get_ds_min', c_void_p)
    core.use(c_double, 'fnet2_get_ds_max', c_void_p)

    @property
    def ds_min(self):
        """全体裂缝单元 ``ds``（剪切间断）的最小值。

        Returns:
            float: ``fnet2_get_ds_min``；**空网络时返回 ``+1.0e100``**。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处与空网络哨兵值。"""
        return core.fnet2_get_ds_min(self.handle)

    @property
    def ds_max(self):
        """全体裂缝单元 ``ds``（剪切间断）的最大值。

        Returns:
            float: ``fnet2_get_ds_max``；**空网络时返回 ``-1.0e100``**。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处与空网络哨兵值。"""
        return core.fnet2_get_ds_max(self.handle)

    core.use(None, 'fnet2_update_dist2tip',
             c_void_p, c_size_t, c_size_t)

    def update_dist2tip(self, fa_dist, va_dist):
        """更新各裂缝单元到**最近裂缝尖端**的距离，写进属性 ``fa_dist``。

        C++: ``fnet2_update_dist2tip`` → ``zml::hf2::update_dist2tip``
        （``zml/hf2/update_dist2tip.h``）：

        1. 先把所有裂缝的 ``fa_dist`` 置成 ``1.0e50``；
        2. 对每个尖端（度为 1 的顶点）：把顶点属性 ``va_dist`` 重置成 ``1.0e50``，
           从该尖端做一次 BFS（沿裂缝传播路径长度）；
        3. 每条裂缝的距离 = 两端 ``va_dist`` 的平均值，再对所有尖端取 **min**。

        Args:
            fa_dist (int): 裂缝上存结果距离的属性 ID（单位 m）。
            va_dist (int): 顶点上的**临时**属性 ID，函数自己会重置/写入，
                不需要预先赋值。

        Notes:
            复杂度是「尖端数 × 裂缝数」，多分支网络会明显变慢。结果喂养给
            :meth:`update_fh`（椭圆缝高假设）。

        Modified by DeepSeek, 2026-11-20: 补 docstring 细节 —— C++ 出处、三步算法、
        ``va_dist`` 只是临时属性、复杂度与下游用途。"""
        core.fnet2_update_dist2tip(self.handle, fa_dist, va_dist)

    core.use(None, 'fnet2_update_cluster',
             c_void_p, c_size_t)

    def update_cluster(self, fa_cid):
        """把裂缝单元划分成相互孤立的 cluster（连通分量），编号写进 ``fa_cid``。

        C++: ``fnet2_update_cluster`` → ``zml::hf2::update_cluster``
        （``zml/hf2/update_cluster.h``）：建一张「裂缝 = 节点、共享顶点 = 连边」的图，
        再用 floodfill 逐个连通块编号。

        Args:
            fa_cid (int): 裂缝上存 cluster 编号的属性 ID。编号从 **0** 开始递增，
                未连到任何东西的裂缝也各自算一个 cluster。

        Notes:
            连通判据只有一条：**两条裂缝是否共享顶点**；几何上相交但没共用顶点的不算连通
            （这种情况先用 :meth:`adjust` / 重新铺裂缝消除）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、floodfill 语义、编号从 0 开始，
        以及「共享顶点才算连通」的判据。"""
        core.fnet2_update_cluster(self.handle, fa_cid)

    core.use(None, 'fnet2_update_fh',
             c_void_p, c_size_t, c_size_t, c_size_t,
             c_double)

    def update_fh(self, fa_h, fa_cid, fa_dist, h_vs_l):
        """按「裂缝形状是椭圆」的假设，用 cluster 长度和到尖端的距离更新缝高。

        C++: ``fnet2_update_fh`` → ``zml::hf2::update_fh``（``zml/hf2/update_fh.h``）：

        * 每个 cluster 的裂缝长度 ``flen = max(2 * fa_dist)``；
        * 单元处的半高 ``y = sqrt(1 - x**2) * (h_vs_l * flen)``，
          其中 ``x = (flen / 2 - fa_dist) / (flen / 2)``；
        * 结果写进属性 ``fa_h``。

        Args:
            fa_h (int): 目标属性 ID（缝高，m）。
            fa_cid (int): cluster 编号属性 ID（先跑 :meth:`update_cluster`）。
            fa_dist (int): 到尖端距离属性 ID（先跑 :meth:`update_dist2tip`）。
            h_vs_l (float): **缝高与裂缝长度之比**（无量纲），乘在 ``flen`` 上。
                常用 0.5 ~ 1.0 量级。

        Raises:
            RuntimeError: 某个单元的 ``fa_dist`` 不在 ``(0, 1.0e6)`` 内
                （C++ ``ZML_VERIFY(dist > 0 && dist < 1.0e6)``）—— 通常意味着前两个
                ``update_*`` 没跑或跑失败了。

        Notes:
            依赖前两个函数的属性；顺序必须是 ``update_dist2tip`` → ``update_cluster`` →
            ``update_fh``（``fa_cid`` 与 ``fa_dist`` 都可以复用同一个 ID）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、椭圆公式、参数单位、前置顺序与内核
        对 ``fa_dist`` 范围的校验。"""
        core.fnet2_update_fh(self.handle, fa_h, fa_cid, fa_dist, h_vs_l)

    core.use(None, 'fnet2_update_boundary',
             c_void_p, c_void_p, c_size_t,
             c_double)
    core.use(None, 'fnet2_update_boundary_by_layers',
             c_void_p, c_void_p,
             c_size_t)

    def update_boundary(self, seepage, fa_id, fh=None):
        """把当前流体状态折算成固体（DDM）一侧的边界条件：改写每条裂缝的 ``k`` / ``p0``。

        C++: ``fnet2_update_boundary`` / ``fnet2_update_boundary_by_layers`` →
        ``zml::hf2::update_boundary``（``zml/hf2/update_boundary.h``）。对每条裂缝：

        * 取对应 Cell（由 ``fa_id`` 指到）的流体体积 ``fv`` 与孔隙压力 ``fp``；
        * 缝面积 ``area = 裂缝长度 * h``（``h`` 取入参 ``fh`` > 0 时用 ``fh``，
          否则用裂缝自己的 ``h``）；
        * 令 ``k = area * 100 / pore.k``（一个**很硬**的约束），``dn = -fv / area``，
          ``p0 = fp - k * dn``。

        Args:
            seepage (Seepage | list): **单个** ``Seepage`` → 走单模型分支；
                否则当作集合（不是 ``PtrVector`` 时会用 ``PtrVector.from_objects`` 包一层）
                → 走多层分支（多层的体积/孔隙相加）。
            fa_id (int): 裂缝上存「对应 Cell 的 ID」的属性 ID。
            fh (float, optional): 统一缝高（m）。``None`` → 传 ``-1`` 给内核，
                表示「用裂缝自己的 ``h``」。默认为 None。

        Raises:
            RuntimeError: ``fa_id`` 指向的 Cell 不存在、或 ``pore.k`` 非正
                （C++ ``ZML_ASSERT(pore.get_k() > 0)``）。

        Notes:
            * 这是「缝宽 = 体积 / 面积」的硬约束，把渗流与 DDM 耦合起来的关键一步；
              调它之前渗流那边的体积必须是**当前时刻**的。
            * 会**覆盖**裂缝原来的 ``k`` / ``p0``，手工设过的值请在这之后重设。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与四条计算公式、``fh=None`` → ``-1``
        的语义、单/多层两个分支、以及「会覆盖 k/p0」。"""
        if isinstance(seepage, Seepage):
            if fh is None:
                fh = -1  # Now, using the fracture height defined in fracture.
            core.fnet2_update_boundary(
                self.handle, seepage.handle, fa_id, fh)
        else:
            if not isinstance(seepage, PtrVector):
                seepage = PtrVector.from_objects(seepage)
            core.fnet2_update_boundary_by_layers(
                self.handle, seepage.handle, fa_id)

    core.use(None, 'fnet2_mark_tips',
             c_void_p, c_size_t)

    def mark_tips(self, fa_is_tip):
        """标记位于尖端的裂缝单元。

        C++: ``fnet2_mark_tips`` → ``zml::hf2::mark_tips``（``zml/hf2/mark_tips.h``）：
        先把**所有**裂缝的 ``fa_is_tip`` 置 0，再把「所属顶点里存在度为 1 的顶点」的
        裂缝置 1。

        Args:
            fa_is_tip (int): 属性 ID；值为 1 表示尖端单元，0 表示不是。

        Notes:
            * 一条裂缝只要**任一端**是尖端就会被标 1。
            * ``since 2023-9-14``（C++ 注释）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、标记规则（任一端是尖端即 1）、
        以及会先把全体清零。"""
        core.fnet2_mark_tips(self.handle, fa_is_tip)

    core.use(None, 'fnet2_mark_length',
             c_void_p, c_size_t)

    def mark_length(self, fa_length):
        """把每条裂缝单元的长度写进属性 ``fa_length``（单位 m）。

        C++: ``fnet2_mark_length`` → ``zml::hf2::mark_length``。

        Args:
            fa_length (int): 属性 ID。

        Notes:
            ``since 2023-9-14``（C++ 注释）。与 ``update_h_by_layers`` 不同，这里不做任何
            过滤，**所有**裂缝都会被写。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、单位与「不过滤」。"""
        core.fnet2_mark_length(self.handle, fa_length)


class InfManager2(HasHandle):
    """二维裂缝的管理器：建立/持有应力影响矩阵，并驱动位移迭代。

    C++ 对应：``zml::hf2::basic_frac_manager<zml::hf2::fracture_ty>``
    （``zml/hf2/frac_manager.h``），导出见 ``zml/dll/exports/fmanager2.h``
    （``new_fmanager2`` / ``del_fmanager2`` / ``fmanager2_*``）。

    它内部持有两样东西：一个 ``basic_inf_matrix``（每条裂缝的近场影响系数）和一组
    ``basic_frac_elem``（每条裂缝的「近场 + 远场」拆解结果）。所以：

    * :meth:`update_matrix` 之后矩阵才存在（新建时是空的）；
    * 网络结构一变就**必须**重跑 :meth:`update_matrix`，否则元素指向的
      ``shared_ptr`` 已失效；
    * 注意：它**没有** ``save`` / ``load`` —— 它是可重算的临时量（原文档也是这么写的）。

    ⚠️ 这个类是 ``frac.dll``（``zml::hf2``）那一套，与 ``zmlx.exts.InfMatrix``
    （``zml.dll`` 的 ``zml::frac``）**不是**同一个东西，也不接受 ``FractureNetwork``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、内部持有的两样数据、重建要求、
    「无 save/load」，以及与 ``zmlx.exts.InfMatrix`` 的区别。"""
    core.use(c_void_p, 'new_fmanager2')
    core.use(None, 'del_fmanager2', c_void_p)

    def __init__(self, handle=None):
        """创建（或包装）一个裂缝管理器。

        Args:
            handle (optional): 既有管理器的句柄（``new_fmanager2`` 的返回值）。
                给了就只包装、不释放。默认为 None。

        Notes:
            新建出来是**空**的，必须先 :meth:`update_matrix` 才能 :meth:`update_disp`。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、句柄语义与「先建矩阵」。"""
        super(InfManager2, self).__init__(handle, core.new_fmanager2,
                                          core.del_fmanager2)

    core.use(None, 'fmanager2_update1',
             c_void_p, c_void_p, c_void_p, c_void_p,
             c_double)
    core.use(None, 'fmanager2_update2',
             c_void_p, c_void_p, c_void_p, c_void_p,
             c_double, c_double)
    core.use(None, 'fmanager2_update3',
             c_void_p, c_void_p, c_void_p, c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double)

    def update_matrix(self, network, sol, stress, dist, z=0, left=None,
                      right=None):
        """更新应力影响矩阵（同时把「近场 / 远场」拆好）。

        C++ 三个入口按 ``stress`` 的类型/形状分派：

        ===============================  ===========================================
        ``stress`` 类型                   调用的导出
        ===============================  ===========================================
        ``Tensor2``                      ``fmanager2_update1``（均匀应力，忽略 ``z``）
        ``Tensor3Interp3``               ``fmanager2_update2``（三维插值场，按 ``z`` 取样）
        ``Tensor3Matrix3``               ``fmanager2_update3``（三维矩阵，按 ``z`` 取样）
        ===============================  ===========================================

        Args:
            network (FractureNetwork2): 裂缝网络。
            sol (DDMSolution2): ``zml.dll`` 的 DDM 基本解。
            stress (Tensor2 | Tensor3Interp3 | Tensor3Matrix3): 远场地应力场。
            dist (float): 「近场」的临界距离（m）：两条裂缝中心距 ``> dist`` 时，
                它们之间的影响被当作**常量**（只在建矩阵时算一次），否则进入实时迭代。
            z (float, optional): 三维场的取样高度（m），``Tensor2`` 时不用。默认为 0。
            left (list, optional): 三维场的左下角 ``[x, y, z]``（m），
                ``Tensor3Matrix3`` 时必给。默认为 None。
            right (list, optional): 三维场的右上角 ``[x, y, z]``（m），
                ``Tensor3Matrix3`` 时必给。默认为 None。

        Raises:
            AssertionError: ``network`` / ``sol`` 类型不对；``stress`` 三种都不是；
                走 ``update3`` 时 ``left``/``right`` 缺失。
            RuntimeError: 内核报错（例如三维场尺寸不匹配）。

        Notes:
            * ``dist`` 越大实时迭代的裂缝越多、越准也越慢；``dist`` 很小时基本等于
              「各自独立求解 + 常量远场」。
            * 回调之后 :meth:`update_disp` 才知道要迭代哪些裂缝。

        Modified by DeepSeek, 2026-11-20: 补三个分派入口与各自的参数、``dist`` 的物理含义、
        ``z``/``left``/``right`` 的用途，以及完整的 Raises。"""
        assert isinstance(network, FractureNetwork2)
        assert isinstance(sol, DDMSolution2)
        if isinstance(stress, Tensor2):
            core.fmanager2_update1(self.handle, network.handle, sol.handle,
                                   stress.handle, dist)
        elif isinstance(stress, Tensor3Interp3):
            core.fmanager2_update2(self.handle, network.handle, sol.handle,
                                   stress.handle, z, dist)
        else:
            assert isinstance(stress, Tensor3Matrix3)
            assert left is not None
            assert right is not None
            core.fmanager2_update3(self.handle, network.handle, sol.handle,
                                   stress.handle,
                                   left[0], left[1], left[2],
                                   right[0], right[1], right[2],
                                   z, dist)

    core.use(c_size_t, 'fmanager2_update_disp',
             c_void_p, c_double, c_double,
             c_size_t, c_double)

    def update_disp(self, gradw_max=0, err_max=0.1, iter_max=10000,
                    ratio_max=0.99):
        """更新裂缝单元的位移（``dn`` / ``ds``），迭代到 ``err_max`` 以下。

        C++: ``fmanager2_update_disp`` → ``zml::hf2::update_disp``
        （``zml/hf2/update_disp.h``）：每轮对每条裂缝

        1. ``dn = (-insitu_yy - p0) / (nn + k)`` 求平衡开度；
        2. 用库仑摩擦（``fric``）更新 ``ds``；
        3. 用 ``gradw_max`` 限制相邻单元的开度梯度。

        与 ``zml::frac::update_disp`` 的差别：这里**没有** ``iter_min``，误差一旦
        ``< err_max`` 就 ``i++`` 后立刻退出（那边要求至少迭代 ``iter_min`` 次）。

        Args:
            gradw_max (float, optional): 相邻裂缝单元开度的最大变化梯度（无量纲）；
                ``0`` 或 ``>= 1.0e2`` 表示不限制。默认为 0。
            err_max (float, optional): 收敛阈值（最大单步误差）。默认为 0.1。
            iter_max (int, optional): 最多迭代次数。默认为 10000。
            ratio_max (float, optional): 每 100 步比较一次，``err > err_last * ratio_max``
                （且 ``i >= 200``）时提前停。默认为 0.99。

        Returns:
            int: 内核实际迭代的次数（裂缝为空时 0）。

        Raises:
            RuntimeError: 内核报错（通常是还没 :meth:`update_matrix`）。

        Notes:
            就地改写裂缝的 ``dn`` / ``ds``；返回的是**迭代次数**，不是残差。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与三步流程、与 ``zml::frac`` 版在
        ``iter_min`` 上的差异、参数含义、返回值语义，以及「必须先 update_matrix」。"""
        return core.fmanager2_update_disp(self.handle, gradw_max, err_max,
                                          iter_max, ratio_max)

    core.use(None, 'fmanager2_update_boundary',
             c_void_p, c_void_p, c_size_t,
             c_double)
    core.use(None, 'fmanager2_update_boundary_by_layers',
             c_void_p, c_void_p,
             c_size_t)

    def update_boundary(self, seepage, fa_id, fh=None):
        """把流体状态折算成 DDM 边界条件（**已弃用**）。

        C++: ``fmanager2_update_boundary`` / ``fmanager2_update_boundary_by_layers`` →
        ``zml::hf2::update_boundary(manager.get_fractures(), ...)`` —— 算法与
        :meth:`FractureNetwork2.update_boundary` 完全相同。

        Args:
            seepage (Seepage | list): 单个 ``Seepage`` 或一组（会包成 ``PtrVector``）。
            fa_id (int): 裂缝上存「对应 Cell 的 ID」的属性 ID。
            fh (float, optional): 统一缝高（m）；``None`` → ``-1``，用裂缝自己的 ``h``。
                默认为 None。

        Warns:
            DeprecationWarning: 每次调用都发，提示改用
            :meth:`FractureNetwork2.update_boundary`。

        Notes:
            ⚠️ 虽然文案让你改用 ``FractureNetwork2.update_boundary``，但它**没有**转发，
            而是照旧走 ``fmanager2_*`` 导出 —— 两条路的算法一致，只是句柄来源不同。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、与新版算法等价、``fh=None`` 语义，
        并指出它并不转发、仍走自己的导出。"""
        warn('please use FractureNetwork2.update_boundary instead',
                      DeprecationWarning, stacklevel=2)
        if isinstance(seepage, Seepage):
            if fh is None:
                fh = -1  # Now, using the fracture height defined in fracture.
            core.fmanager2_update_boundary(
                self.handle, seepage.handle, fa_id, fh)
        else:
            if not isinstance(seepage, PtrVector):
                seepage = PtrVector.from_objects(seepage)
            core.fmanager2_update_boundary_by_layers(
                self.handle, seepage.handle, fa_id)


class ExHistory(HasHandle):
    """裂缝扩展历史：记录「时间步长 → 扩展次数」，用来推荐下一步的 ``dt``。

    C++ 对应：``zml::hf2::exhistory_ty``（``zml/hf2/exhistory.h``），导出见
    ``zml/dll/exports/exhistory.h``（``new_exhistory`` / ``del_exhistory`` /
    ``exhistory_*``）。

    内部是一个 ``std::deque<pair<double dt, size_t n_extend>>``，**只保留最近 200 条**
    （``record`` 里 ``while (size > 200) pop_front()``）。

    用途：给定「希望每 N 步扩展一次」的目标概率，反推一个合适的时间步长
    （:meth:`get_best_dt`）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）—— C++ 出处、内部结构、
    只留 200 条、以及它的用途。"""
    core.use(c_void_p, 'new_exhistory')
    core.use(None, 'del_exhistory',
             c_void_p)

    def __init__(self, path=None, handle=None):
        """创建（或包装、或从文件读）一份扩展历史。

        Args:
            path (str, optional): 序列化文件路径；``handle is None`` 且 ``path`` 非 None
                时先 :meth:`load`。默认为 None。
            handle (optional): 既有对象的句柄。给了就只包装、不释放。默认为 None。

        Notes:
            注意判据是 ``path is not None``（不是 ``isinstance(path, str)``）：
            传一个非 ``str`` 会在 :meth:`load` 里报 ``TypeError``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、两个参数的优先级，以及
        非 ``str`` 路径会导致 ``TypeError``。"""
        super(ExHistory, self).__init__(
            handle, core.new_exhistory, core.del_exhistory)
        if handle is None:
            if path is not None:
                self.load(path)

    core.use(None, 'exhistory_save',
             c_void_p, c_char_p)

    def save(self, path):
        """序列化保存扩展历史。

        格式按扩展名推断（``txt``/``text`` → 文本，``xml`` → XML，其余 → 二进制）。
        C++: ``exhistory_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 非 None 且非 ``str``。

        Modified by DeepSeek, 2026-11-20: 补格式规则、``None`` 与非 ``str`` 的行为。"""
        if path is not None:
            core.exhistory_save(self.handle, make_c_char_p(path))

    core.use(None, 'exhistory_load',
             c_void_p, c_char_p)

    def load(self, path):
        """读取扩展历史（格式按扩展名推断，见 :meth:`save`）。

        Args:
            path (str): 文件路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 非 None 且非 ``str``。
            RuntimeError: 内核读取失败。

        Modified by DeepSeek, 2026-11-20: 补 Raises。"""
        if path is not None:
            core.exhistory_load(self.handle, make_c_char_p(path))

    core.use(None, 'exhistory_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'exhistory_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """把扩展历史序列化到一个 ``FileMap`` 里。

        Args:
            fmt (str, optional): ``'text'`` / ``'xml'`` / ``'binary'``（``'txt'`` 也认）。
                默认为 ``'binary'``。

        Returns:
            FileMap: 新缓冲，归调用方所有。

        Modified by DeepSeek, 2026-11-20: 补 fmt 取值与返回值。"""
        fmap = FileMap()
        core.exhistory_write_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap, fmt='binary'):
        """从 ``FileMap`` 读回扩展历史（替换当前内容）。

        Args:
            fmap (FileMap): 源缓冲。
            fmt (str, optional): 必须与写入时一致。默认为 ``'binary'``。

        Raises:
            AssertionError: ``fmap`` 不是 ``FileMap``。
            RuntimeError: 内核读取失败。

        Modified by DeepSeek, 2026-11-20: 补 Raises 与替换语义。"""
        assert isinstance(fmap, FileMap)
        core.exhistory_read_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """二进制序列化的 ``FileMap``（等价于 ``to_fmap(fmt='binary')``）。

        Returns:
            FileMap: 每次读取都新建。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与「每次新建」。"""
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制 ``FileMap`` 载入（等价于 ``from_fmap(value, fmt='binary')``）。

        Args:
            value (FileMap): 源缓冲，内容必须是 ``binary`` 格式。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与格式约束。"""
        self.from_fmap(value, fmt='binary')

    core.use(None, 'exhistory_record',
             c_void_p, c_double, c_size_t)

    def record(self, dt, n_extend):
        """记录一个时间步的扩展情况。

        C++: ``exhistory_record`` → ``exhistory_ty::record``：``push_back({dt, n_extend})``，
        超过 200 条就从头弹。

        Args:
            dt (float): 该步采用的时间步长，**必须 > 0**（C++ ``ZML_VERIFY(dt > 0)``），
                单位与调用方一致（通常 s）。
            n_extend (int): 该步发生的扩展次数（尖端扩展、天然裂缝破裂等，由调用方统计）。

        Raises:
            RuntimeError: ``dt <= 0``（内核校验失败）。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises 与「只留 200 条」。"""
        core.exhistory_record(self.handle, dt, n_extend)

    core.use(c_double, 'exhistory_get_best_dt',
             c_void_p, c_double)

    def get_best_dt(self, prob):
        """按目标扩展概率反推一个推荐时间步长。

        C++: ``exhistory_get_best_dt`` → ``exhistory_ty::get_best_dt``。它把历史按
        「从第 i 条到末尾」切成若干窗口，各自算一次推荐 ``dt``，再取平均：

        * 窗口内 ``n_extend`` 全为 0 → 推荐值 = ``平均 dt * 2``（「现在的步长太小，
          不知道该减多少，先加倍」）；
        * 否则 ``推荐值 = 平均 dt * min(2, prob / 实际概率)``（放大倍数封顶 2）。

        Args:
            prob (float): 目标扩展概率，必须满足 ``0 < prob < 1``。例如「希望每 10 步扩展
                一次」就传 0.1。

        Returns:
            float: 推荐的时间步长；**历史为空时返回 ``-1``**（表示算不出来）。

        Raises:
            RuntimeError: ``prob`` 不在 ``(0, 1)`` 内（C++ ``ZML_VERIFY``）。

        Notes:
            返回值是「平均后的一个数」，不是区间；放大倍数被刻意限制在 2 倍以内，
            所以它收敛得比较温和。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、两条推荐公式、``-1`` 的含义、
        ``prob`` 的取值范围，以及 2 倍封顶。"""
        return core.exhistory_get_best_dt(self.handle, prob)


class Hf2Alg:
    """二维水力压裂的算法集合（静态方法，全部直接绑 ``hf2_alg_*`` 导出）。

    C++ 对应：``zml/hf2/*.h`` 里的自由函数，导出头
    ``zml/dll/exports/hf2_alg.h``。这些函数**同时**操作两样东西：

    * ``seepage::model_ty``（即 :class:`zmlx.exts.Seepage`）—— 渗流侧；
    * ``zml::hf2::network_ty``（即 :class:`FractureNetwork2`）—— 裂缝侧。

    两侧通过一个「属性 ID 对」连起来：裂缝上存「我的 Cell 是几号」（通常叫
    ``fa_id``），Cell 上存「我的缝长/缝面积/法向应力…」（``ca_l`` / ``ca_s`` /
    ``ca_ny`` …）。这些 ID 都由调用方自己用 ``reg_cell_key`` / ``reg_face_key`` 之类
    注册并记住 —— **内核不认名字，只认 ID**。

    ⚠️ 这是 ``frac.dll``（``zml::hf2``）那一套，与 ``zml::frac`` 的
    ``FracAlg`` 不是一回事。

    单位：m / Pa / s（``dt``）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）—— C++ 出处、渗流侧与裂缝侧
    「属性 ID 对」的耦合方式、单位，以及与 ``FracAlg`` 的区别。"""
    core.use(None, 'hf2_alg_leakoff',
             c_void_p, c_size_t, c_size_t, c_size_t,
             c_double,
             c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t, c_size_t)

    @staticmethod
    def leak_off(seepage, fluid_id, dt, ca_vlk,
                 ca_vis_lk, ca_s, ca_fai, ca_k,
                 ca_pp):
        """计算流体的滤失（用二分法求这一步能滤出去多少体积）。

        C++: ``hf2_alg_leakoff`` → ``zml::hf2::leakoff``（``zml/hf2/leakoff.h``）。
        对每个 Cell：

        1. 先用一堆范围检查**直接跳过**不合格的 Cell：``ca_s ∉ [1e-10, 1e8]``、
           ``ca_k ∉ (1e-30, 1)``、``ca_fai ∉ (1e-10, 1)``、``ca_pp ∉ (0, 2e8]``、
           ``ca_vlk < 0 或 >= 1e20``、``ca_vis_lk ∉ [1e-10, 1e20]``；
        2. 在 ``[dv_min, dv_max]`` 上二分 30 次，解
           ``dv = dp * area * perm * dt / (dist * vis)``；
        3. 更新 ``ca_vlk``（累计滤失体积）、``ca_vis_lk``（按体积加权的滤失液粘度），
           并从流体里扣掉 ``dv``。

        Args:
            seepage (Seepage): 渗流模型。
            fluid_id: 要滤失的流体 ID，交给 ``parse_fid3`` 解成最多 3 个组分 ID。
            dt (float): 时间步长，单位 s。
            ca_vlk (int): Cell 上「已滤失体积」属性 ID（m³）。
            ca_vis_lk (int): Cell 上「已滤失液粘度」属性 ID（Pa·s）。
            ca_s (int): Cell 上「滤失面积」属性 ID（m²）。
            ca_fai (int): Cell 上「滤失孔隙度」属性 ID（无量纲）。
            ca_k (int): Cell 上「滤失渗透率」属性 ID（m²）。
            ca_pp (int): Cell 上「远端孔隙压力」属性 ID（Pa）。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``。
            RuntimeError: 内核报错。

        Notes:
            这是**就地修改**：会改 Cell 属性并从流体里扣体积，不要在一个时间步内重复调。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、六条跳过条件、二分求 dv 的方程、
        各属性的单位、以及「就地修改」。"""
        assert isinstance(seepage, Seepage)
        core.hf2_alg_leakoff(
            seepage.handle, *parse_fid3(fluid_id), dt, ca_vlk,
            ca_vis_lk, ca_s, ca_fai, ca_k, ca_pp)

    core.use(None, 'hf2_alg_update_seepage_topology',
             c_void_p, c_void_p,
             c_size_t,
             c_size_t, c_size_t, c_size_t)

    @staticmethod
    def update_seepage_topology(seepage, network, fa_id, fa_new=None,
                                cell_new=None, face_new=None):
        """建立「裂缝单元 ↔ 渗流 Cell」的一一对应拓扑。

        C++: ``hf2_alg_update_seepage_topology`` → ``zml::hf2::update_seepage_topology``
        （``zml/hf2/update_seepage_topology.h``）：

        * 先给**所有**裂缝的 ``fa_new`` 置 0、所有 Cell 的 ``cell_new`` / Face 的
          ``face_new`` 置 0；
        * 原本共用一个 Cell 的几条裂缝，按**长度比例**把那个 Cell 的数据（含流体）
          拆成多个 Cell；
        * 还缺 Cell 的裂缝就补一个新 Cell；
        * 每条裂缝把自己的 Cell 号写回 ``fa_id``，被（重）建立的 Cell / Face 打上
          ``cell_new`` / ``face_new`` = 1；
        * 最后按裂缝的邻接关系在 Cell 之间补 Face。

        Args:
            seepage (Seepage): 渗流模型。⚠️ 必须是**裂缝专用**的模型（原文档也强调
                「需要被这个裂缝系统所独占」）。
            network (FractureNetwork2): 裂缝网络。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。
            fa_new (int, optional): 裂缝上「是否是新单元」的属性 ID；``None`` →
                传 ``99999999``（内核读不到，等于不标记）。默认为 None。
            cell_new (int, optional): Cell 上「是否新建」的属性 ID；``None`` →
                ``99999999``。默认为 None。
            face_new (int, optional): Face 上「是否新建」的属性 ID；``None`` →
                ``99999999``。默认为 None。

        Raises:
            AssertionError: ``seepage`` / ``network`` 类型不对。
            RuntimeError: 内核报错。

        Notes:
            * 为了不改已有裂缝的 Cell 号，内核**不会删** Cell；裂缝变少时多出来的 Cell
              会被标记成孤立（不与别的 Cell 连通）。
            * 判断「拓扑是否过期」请用 :meth:`seepage_topology_expired`。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与五步流程、``None`` → ``99999999`` 的
        哨兵语义、不删 Cell 只孤立、以及「模型被裂缝独占」这个前提。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(network, FractureNetwork2)
        core.hf2_alg_update_seepage_topology(
            seepage.handle, network.handle,
            fa_id,
            fa_new if fa_new is not None else 99999999,
            cell_new if cell_new is not None else 99999999,
            face_new if face_new is not None else 99999999
        )

    core.use(c_bool, 'hf2_alg_seepage_topology_expired',
             c_void_p, c_size_t)

    @staticmethod
    def seepage_topology_expired(network, fa_id):
        """判断「裂缝对应的渗流拓扑」是否已经过期。

        C++: ``hf2_alg_seepage_topology_expired`` → ``zml::hf2::seepage_topology_expired``：
        遍历所有裂缝，只要有**任意一条**「没有 ``fa_id`` 属性」或「与别人撞了同一个
        Cell 号」，就返回 True。

        Args:
            network (FractureNetwork2): 裂缝网络。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。

        Returns:
            bool: True 表示需要重跑 :meth:`update_seepage_topology`。

        Raises:
            AssertionError: ``network`` 不是 ``FractureNetwork2``。
            RuntimeError: 内核报错（C++ 失败时返回 **True**，即「保守地认为过期」）。

        Notes:
            ``since 2023-9-24``（C++ 注释）。判据只有这两条 —— 几何变了但 Cell 号没冲突
            时它**不会**报过期。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、两条判据、失败时返回 True 的保守行为，
        以及「几何变化不一定会被判过期」。"""
        assert isinstance(network, FractureNetwork2)
        return core.hf2_alg_seepage_topology_expired(network.handle, fa_id)

    core.use(None, 'hf2_alg_update_seepage_cell_pos',
             c_void_p, c_void_p,
             c_void_p, c_size_t)

    @staticmethod
    def update_seepage_cell_pos(seepage, network, coord, fa_id):
        """按各裂缝单元中心点的坐标更新对应 Cell 的位置。

        C++: ``hf2_alg_update_seepage_cell_pos`` → ``zml::hf2::update_seepage_cell_pos``：
        用 ``coord`` 把二维裂缝中点映射到三维 Cell 位置，再按 ``fa_id`` 写回。

        Args:
            seepage (Seepage): 渗流模型。
            network (FractureNetwork2): 裂缝网络。
            coord (Coord3): 二维 → 三维的坐标映射（``zmlx.exts.Coord3``）。
                ⚠️ 必须是 ``Coord3``，C++ 侧收到空指针会退回默认坐标系。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。

        Raises:
            AssertionError: 三个参数的类型断言失败。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``coord`` 的作用与「空指针退回默认
        坐标系」。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(network, FractureNetwork2)
        assert isinstance(coord, Coord3)
        core.hf2_alg_update_seepage_cell_pos(
            seepage.handle, network.handle, coord.handle, fa_id)

    core.use(None, 'hf2_alg_update_cond0',
             c_void_p, c_void_p, c_double,
             c_size_t, c_double)
    core.use(None, 'hf2_alg_update_cond1',
             c_void_p, c_size_t, c_size_t,
             c_size_t, c_double)

    @staticmethod
    def update_cond(seepage, network=None, fa_id=None, fw_max=None,
                    layer_dh=None,
                    ca_g=None, ca_l=None, ca_h=None):
        """更新 ``Seepage`` 中 Face 的 ``cond``（按裂缝长度、缝宽、缝高计算），
        或者把 Cell 上的「导流能力」算好存到 ``ca_g``。

        C++ 两个入口，按参数分派：

        * 给了 ``ca_g`` + ``ca_l`` + ``ca_h`` → ``hf2_alg_update_cond1``：遍历 Cell，
          用 ``ca_l``（缝长）/ ``ca_h``（缝高）和当前流体体积算缝宽
          ``aperture = 体积 / (ca_l * ca_h)``，超过 ``fw_max`` 就夹住并把导流能力乘以
          ``aperture / fw_max``，结果写进 ``ca_g``；
        * 否则 → ``hf2_alg_update_cond0``：用裂缝网络的几何算每个 Cell 的导流能力，
          再对每条 Face 取两端串联（``cond::series`` × 2）写进 ``cond``。

        Args:
            seepage (Seepage): 渗流模型。
            network (FractureNetwork2, optional): 裂缝网络；走第二个分支时必给。
                默认为 None。
            fa_id (int, optional): 裂缝上存「我的 Cell 号」的属性 ID；第二个分支必给。
                默认为 None。
            fw_max (float, optional): 缝宽上限（m），超过就按比例放大导流能力。
                ``None`` → 0.005。C++ 要求 ``fw_max > 1.0e-7``。默认为 None。
            layer_dh (float, optional): **统一缝高**（m），传给 C++ 的 ``frac_h``：
                ``<= 0`` 表示用每条裂缝自己的 ``h``。``None`` → ``-1``。默认为 None。
            ca_g (int, optional): Cell 上「导流能力」属性 ID，走第一个分支用。默认为 None。
            ca_l (int, optional): Cell 上「缝长」属性 ID，走第一个分支用。默认为 None。
            ca_h (int, optional): Cell 上「缝高」属性 ID，走第一个分支用。默认为 None。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``；走第二个分支时 ``network``
                不是 ``FractureNetwork2``。
            RuntimeError: ``fw_max <= 1e-7`` 或 Cell 面积非正（内核断言）。

        Notes:
            * 两个分支**写的东西不同**：一个写 Face 的 ``cond``，一个写 Cell 的 ``ca_g``。
            * ``layer_dh`` 这个名字有点误导 —— 它就是 C++ 的 ``frac_h``（缝高），
              不是层厚。

        Modified by DeepSeek, 2026-11-20: 补 C++ 两个入口、``fw_max``/``layer_dh`` 的真实
        含义与取值（``None`` → 0.005 / ``-1``）、两个分支写入目标不同，以及内核的
        ``fw_max > 1e-7`` 约束。"""
        assert isinstance(seepage, Seepage)
        if fw_max is None:
            fw_max = 0.005
        if ca_g is not None and ca_l is not None and ca_h is not None:
            core.hf2_alg_update_cond1(
                seepage.handle, ca_g, ca_l, ca_h, fw_max)
        else:
            assert isinstance(network, FractureNetwork2)
            if layer_dh is None:
                layer_dh = -1  # 此时，将采用fracture的高度属性
            core.hf2_alg_update_cond0(
                seepage.handle, network.handle, fw_max,
                fa_id, layer_dh)

    core.use(None, 'hf2_alg_update_pore0',
             c_void_p, c_void_p, c_size_t)
    core.use(None, 'hf2_alg_update_pore1',
             c_void_p, c_size_t, c_size_t,
             c_double)
    core.use(None, 'hf2_alg_update_pore2',
             c_void_p, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t)
    core.use(None, 'hf2_alg_update_pore3',
             c_void_p, c_size_t, c_size_t,
             c_double, c_double)

    @staticmethod
    def update_pore(seepage, manager=None, fa_id=None, ca_s=None, ca_ny=None,
                    dw=None, ca_l=None,
                    ca_h=None, ca_g=None, ca_mu=None, k1=None, k2=None):
        """更新渗流模型的 ``pore``（孔隙/裂缝的可压缩空间）关系。

        C++ 有**四个** ``update_pore`` 重载，本方法按传入的参数选一个（顺序即优先级）：

        1. ``ca_ny`` + ``ca_s`` + ``k1`` + ``k2`` → ``hf2_alg_update_pore3``：
           并联两个弹性孔隙（``k1 * area`` 与 ``k2 * area``），``v0`` 用 ``-ca_ny`` 折算，
           并把 ``v0`` 下限钳在 ``area * 1e-6``；
        2. ``manager`` 是 :class:`InfManager2` → ``hf2_alg_update_pore0``：
           用管理器的实时应力算 ``nn``，令 ``pore.k = area / nn``、
           ``pore.v0 = -yy * pore.k``；
        3. ``ca_s`` + ``ca_ny`` + ``dw`` → ``hf2_alg_update_pore1``：
           ``pore.k = ca_s * dw``、``pore.v0 = ca_ny * pore.k``
           （⚠️ Python 注释写着 ``will be removed in the future``）；
        4. ``ca_l`` + ``ca_h`` + ``ca_ny`` + ``ca_g`` + ``ca_mu`` → ``hf2_alg_update_pore2``：
           用 ``sigma2`` 解析解算 ``nn``，再 ``pore.k = (ca_l * ca_h) / nn``、
           ``pore.v0 = ca_ny * pore.k``。

        Args:
            seepage (Seepage): 渗流模型。
            manager (InfManager2, optional): 二维裂缝管理器（分支 2）。默认为 None。
            fa_id (int, optional): 裂缝上存「我的 Cell 号」的属性 ID（分支 2 必给）。
                默认为 None。
            ca_s (int, optional): Cell 上「缝面积」属性 ID（分支 1 / 3）。默认为 None。
            ca_ny (int, optional): Cell 上「缝面法向应力」属性 ID（以**拉为正**，
                Pa；分支 1 / 3 / 4）。默认为 None。
            dw (float, optional): 压力变化 1 Pa 时缝宽的改变量（m/Pa，分支 3）。
                默认为 None。
            ca_l (int, optional): Cell 上「缝长」属性 ID（m，分支 4）。默认为 None。
            ca_h (int, optional): Cell 上「缝高」属性 ID（m，分支 4）。默认为 None。
            ca_g (int, optional): Cell 上「剪切模量」属性 ID（Pa，分支 4）。默认为 None。
            ca_mu (int, optional): Cell 上「泊松比」属性 ID（分支 4）。默认为 None。
            k1 (float, optional): 分支 1 的第一段刚度系数，建议 ``1.0e-10``。默认为 None。
            k2 (float, optional): 分支 1 的第二段刚度系数，建议 ``1.0e-8``。默认为 None。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``；一组参数都没凑齐
                （代码最后是 ``assert False``）。

        Notes:
            分支 4 里 ``ca_mu`` 必须落在 ``(0, 0.5)``、``ca_g > 1e-10``、``ca_l`` / ``ca_h``
            ``>= 1e-8``，否则该 Cell 被**静默跳过**（不留任何提示）。

        Modified by DeepSeek, 2026-11-20: 补四个重载的分派顺序与各自公式、各属性单位、
        ``ca_ny`` 的「拉为正」约定、``dw`` 的单位、建议取值，以及分支 4 的静默跳过条件。"""
        assert isinstance(seepage, Seepage)
        if (ca_ny is not None and ca_s is not None
                and k1 is not None and k2 is not None):
            # 此时建议的取值: k1=1.0e-10, k2=1.0e-8
            core.hf2_alg_update_pore3(
                seepage.handle, ca_ny, ca_s, k1, k2)
            return

        if isinstance(manager, InfManager2):
            assert fa_id is not None
            core.hf2_alg_update_pore0(
                seepage.handle, manager.handle, fa_id)
            return

        if ca_s is not None and ca_ny is not None and dw is not None:
            # will be removed in the future.
            core.hf2_alg_update_pore1(seepage.handle, ca_s, ca_ny, dw)
            return

        if (ca_l is not None and ca_h is not None and ca_ny is not None
                and ca_g is not None and ca_mu is not None):
            core.hf2_alg_update_pore2(
                seepage.handle, ca_l, ca_h, ca_ny, ca_g,
                ca_mu)
            return

        assert False

    core.use(None, 'hf2_alg_update_area',
             c_void_p, c_size_t, c_void_p,
             c_size_t, c_double)

    @staticmethod
    def update_area(seepage, ca_s, network, fa_id, fh=None):
        """更新各 Cell 上「对应裂缝的面积」属性。

        C++: ``hf2_alg_update_area`` → ``zml::hf2::update_area``：先把**所有** Cell 的
        ``ca_s`` 删掉（置成无效），再对每条裂缝写
        ``面积 = 裂缝长度 * (fh > 0 ? fh : 裂缝自己的 h)``。

        Args:
            seepage (Seepage): 渗流模型。
            ca_s (int): Cell 上的面积属性 ID（m²）。
            network (FractureNetwork2): 裂缝网络。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。
            fh (float, optional): 统一缝高（m）；``None`` → ``-1.0``，即用裂缝自己的
                ``h``。默认为 None。

        Raises:
            AssertionError: ``seepage`` / ``network`` 类型不对。

        Notes:
            ⚠️ 会先清空所有 Cell 的该属性 —— 没有对应裂缝的 Cell 跑完之后是**没有**
            这个属性的（不是 0）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、先清空再写的语义、``fh=None`` 的含义，
        以及「无对应裂缝的 Cell 会缺少该属性」。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(network, FractureNetwork2)
        if fh is None:
            fh = -1.0  # Now, using the fracture height
        core.hf2_alg_update_area(
            seepage.handle, ca_s, network.handle, fa_id, fh)

    core.use(None, 'hf2_alg_update_length',
             c_void_p, c_size_t, c_void_p,
             c_size_t)

    @staticmethod
    def update_length(seepage, ca_l, network, fa_id):
        """更新各 Cell 上「对应裂缝的长度」属性。

        C++: ``hf2_alg_update_length`` → ``zml::hf2::update_length``：先清空所有 Cell 的
        该属性，再按 ``fa_id`` 把裂缝长度写进去。

        Args:
            seepage (Seepage): 渗流模型。
            ca_l (int): Cell 上的缝长属性 ID（m）。
            network (FractureNetwork2): 裂缝网络。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。

        Raises:
            AssertionError: ``seepage`` / ``network`` 类型不对。

        Notes:
            与 :meth:`update_area` 一样是「先清后写」，没映射到裂缝的 Cell 会缺少该属性。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、「先清后写」与缺失属性的语义。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(network, FractureNetwork2)
        core.hf2_alg_update_length(
            seepage.handle, ca_l, network.handle, fa_id)

    core.use(None, 'hf2_alg_update_normal_stress',
             c_void_p, c_size_t, c_void_p,
             c_size_t, c_bool, c_double)

    @staticmethod
    def update_normal_stress(seepage, ca_ny, manager, fa_id, except_self=True,
                             relax_factor=1.0):
        """把每条裂缝的**法向应力**（以拉为正）写进它对应 Cell 的 ``ca_ny``。

        C++: ``hf2_alg_update_normal_stress`` → ``zml::hf2::update_normal_stress``：

        * 先删掉**所有** Cell 的 ``ca_ny``；
        * 再遍历裂缝，用管理器的实时应力算缝面法向应力，乘 ``relax_factor`` 后写回。

        Args:
            seepage (Seepage): 渗流模型。
            ca_ny (int): Cell 上的法向应力属性 ID（Pa，以**拉为正**）。
            manager (InfManager2): 已经 :meth:`InfManager2.update_matrix` 过的管理器。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。
            except_self (bool, optional): True 表示计算时**排除当前单元自身**的影响
                （假设它开度为 0）。默认为 True。
            relax_factor (float, optional): 松弛系数，乘在结果上（1.0 = 不松弛）。
                默认为 1.0。

        Raises:
            AssertionError: ``seepage`` / ``manager`` 类型不对。
            RuntimeError: 内核报错。

        Notes:
            跑完之后「只要有 ``ca_ny`` 属性，它的值就是最新的」—— 这是 C++ 注释强调的
            不变量（因为开头统一删过）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、先删后写的不变量、``except_self`` 的
        物理含义、``relax_factor`` 的作用与单位（Pa，拉为正）。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(manager, InfManager2)
        core.hf2_alg_update_normal_stress(
            seepage.handle, ca_ny, manager.handle,
            fa_id, except_self, relax_factor)

    core.use(None, 'hf2_alg_exchange_fluids',
             c_void_p, c_void_p, c_double,
             c_size_t, c_size_t)

    @staticmethod
    def exchange_fluids(layers, pipe, dt, ca_g, ca_fp=None):
        """在多个「层」之间交换流体（把多层压成一个串联的 ``pipe`` 模型求解）。

        C++: ``hf2_alg_exchange_fluids`` → ``zml::hf2::exchange_fluids``
        （``zml/hf2/exchange_fluids.h``）：

        * 前置：``len(layers) == pipe`` 的 Cell 数，且 ``pipe`` 的 Face 数 + 1 == Cell 数
          （即 ``pipe`` 必须是一条**链**）；
        * 对每个 Cell 位置：把各层的 Cell 数据拷进 ``pipe``，用 ``ca_g`` 算相邻层的
          导流（取两端平均）写进 ``pipe`` 的 cond，调一次流动迭代，再把结果写回各层。

        Args:
            layers (list | PtrVector): 各层的 ``Seepage``；不是 ``PtrVector`` 时会包一层。
            pipe (Seepage): 用来做「跨层串联求解」的临时模型（一条链）。
            dt (float): 时间步长（s）。
            ca_g (int): Cell 上的「跨层导流」属性 ID。
            ca_fp (int, optional): 更新流体压力用的属性 ID；``None`` → 传 ``99999999``，
                即**不更新**流体压力。默认为 None。

        Raises:
            RuntimeError: ``layers`` 与 ``pipe`` 规模不匹配、或某层 Cell 数不一致
                （C++ ``ZML_VERIFY``）。

        Notes:
            * C++ 里「单步最大相对体积变化」被写死成 ``1.0e100``（即不限制），
              Python 侧没有暴露这个参数。
            * ``ca_g`` 在两端都「有值且 ``0 < g <= 1e10``」时才参与，否则该 Face 的
              ``cond`` 直接置 0（= 该层与邻层不连通）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与前置条件、``ca_fp=None`` 的含义、
        ``ca_g`` 的有效范围与失效时的置 0 行为、以及写死的 ``1e100`` 相对体积上限。"""
        if not isinstance(layers, PtrVector):
            layers = PtrVector.from_objects(layers)
        assert isinstance(pipe, Seepage)
        if ca_fp is None:
            ca_fp = 99999999  # Now, will not update fluid pressure
        core.hf2_alg_exchange_fluids(
            layers.handle, pipe.handle, dt, ca_g, ca_fp)

    core.use(c_bool, 'hf2_alg_rect_v3_intersected',
             c_double, c_double,
             c_double, c_double, c_double, c_double,
             c_double, c_double, c_double, c_double, c_double, c_double)

    @staticmethod
    def rect_v3_intersected(a, b):
        """判断两个「竖直矩形裂缝」是否相交（纯几何，不涉及任何模型）。

        C++: ``hf2_alg_rect_v3_intersected`` → ``zml::hf2::rect_v3_intersected``：把每个矩形
        当成「xy 平面上的一条线段 + z 区间」，先判线段相交再判 z 区间重叠。

        Args:
            a (list): 六个浮点数，必须是 ``[x0, y0, z0, x1, y1, z1]``（顺序固定：
                前三个是端点的 x/y 与 z 下界，后三个是另一端的 x/y 与 z 上界）。
            b (list): 同上。

        Returns:
            bool: 相交返回 True。

        Raises:
            AssertionError: 两个参数长度都不是 6。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、六个数的**排列顺序**（x0,y0,z0,x1,y1,z1）
        与判据、Raises。"""
        assert len(a) == 6 and len(b) == 6
        return core.hf2_alg_rect_v3_intersected(*a, *b)

    core.use(None, 'hf2_alg_create_links',
             c_void_p, c_void_p, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_double, c_double, c_double, c_double, c_double, c_double)

    @staticmethod
    def create_links(seepage, cell_n, keys, v3, buf=None):
        """找出与给定竖直矩形相交的所有 Cell 的 ID（用于建立裂缝-井/裂缝-裂缝连接）。

        C++: ``hf2_alg_create_links`` → ``zml::hf2::create_links``
        （``zml/hf2/create_links.h``）：读每个 Cell 上存的两个对角点坐标
        （``keys`` 指定的 6 个属性），转成竖直矩形，再与 ``v3`` 描述的矩形判交。

        Args:
            seepage (Seepage): 渗流模型。
            cell_n (int): 参与判定的 Cell 数（C++ 里是 ``node_n``）。
            keys: 提供六个属性 ID 的对象（通常是 ``AttrKeys`` 之类），
                属性为 ``x1`` / ``y1`` / ``z1`` / ``x2`` / ``y2`` / ``z2``。
            v3 (list): 六个浮点数 ``[x0, y0, z0, x1, y1, z1]``，目标竖直矩形。
            buf (UintVector, optional): 复用的输出缓冲；不是 ``UintVector`` 就新建。
                默认为 None。

        Returns:
            list[int]: 相交的 Cell ID 列表（``buf.to_list()``）。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``；``len(v3) != 6``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``keys`` 的六个属性名、返回类型
        （list 而非 UintVector）与 Raises。"""
        if buf is None:
            buf = UintVector()
        assert isinstance(seepage, Seepage)
        assert len(v3) == 6
        core.hf2_alg_create_links(
            buf.handle, seepage.handle, cell_n,
            keys.x1, keys.y1, keys.z1,
            keys.x2, keys.y2, keys.z2, *v3)
        return buf.to_list()


class FracScatter3(HasHandle):
    """把裂缝离散成散点（在三维网格里打格），从而快速判断裂缝之间是否相交。

    C++ 对应：``zml::hf2::frac_scatter_ty``（``zml/hf2/frac_scatter.h``），导出见
    ``zml/dll/exports/fsc3.h``（``new_fsc3`` / ``del_fsc3`` / ``fsc3_*``）。

    数据结构：一个 ``grid_ty<3>`` ＋ 「每条裂缝一个 ``std::set<格子线性编号>``」。
    判断两条裂缝是否相交 = 数它们共享多少个格子（:meth:`get_intersection`）。

    ⚠️ 使用顺序是**强制**的：先 :meth:`set_gr`（且此时 ``size`` 必须为 0，
    C++ 里 ``ZML_VERIFY(_Mydata.empty())``），再逐条 :meth:`set`。

    精度：采样步长是 ``0.4 * |grid.shape|``（格的尺寸越大越粗），所以它只是
    「粗筛」，边界情形并不可靠。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、内部结构、「先 set_gr 再 set」的强制
    顺序与采样步长带来的精度限制。"""
    core.use(c_void_p, 'new_fsc3')
    core.use(None, 'del_fsc3', c_void_p)

    def __init__(self, path=None, handle=None):
        """创建（或包装、或从文件读）一个散点容器。

        Args:
            path (str, optional): 序列化文件路径；``handle is None`` 且 ``path`` 非 None
                时先 :meth:`load`。默认为 None。
            handle (optional): 既有对象的句柄。默认为 None。

        Notes:
            判据是 ``path is not None``（不是 ``isinstance(path, str)``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与参数优先级。"""
        super(FracScatter3, self).__init__(
            handle, core.new_fsc3, core.del_fsc3)
        if handle is None:
            if path is not None:
                self.load(path)

    core.use(None, 'fsc3_save', c_void_p, c_char_p)

    def save(self, path):
        """序列化保存（网格 + 每条裂缝的格子集合）。

        格式按扩展名推断（``txt``/``text`` → 文本，``xml`` → XML，其余 → 二进制）。
        C++: ``fsc3_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 非 None 且非 ``str``。

        Modified by DeepSeek, 2026-11-20: 补格式规则与 Raises。"""
        if path is not None:
            core.fsc3_save(self.handle, make_c_char_p(path))

    core.use(None, 'fsc3_load',
             c_void_p, c_char_p)

    def load(self, path):
        """读取序列化文件（格式按扩展名推断，见 :meth:`save`）。

        Args:
            path (str): 文件路径。``None`` → 静默不做。

        Raises:
            TypeError: ``path`` 非 None 且非 ``str``。
            RuntimeError: 内核读取失败。

        Modified by DeepSeek, 2026-11-20: 补 Raises。"""
        if path is not None:
            core.fsc3_load(self.handle, make_c_char_p(path))

    core.use(None, 'fsc3_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'fsc3_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt='binary'):
        """把数据序列化到一个 ``FileMap`` 里。

        Args:
            fmt (str, optional): ``'text'`` / ``'xml'`` / ``'binary'``。默认为 ``'binary'``。

        Returns:
            FileMap: 新缓冲。

        Modified by DeepSeek, 2026-11-20: 补 fmt 取值与返回值。"""
        fmap = FileMap()
        core.fsc3_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap, fmt='binary'):
        """从 ``FileMap`` 读回数据（替换当前内容）。

        Args:
            fmap (FileMap): 源缓冲。
            fmt (str, optional): 必须与写入时一致。默认为 ``'binary'``。

        Raises:
            AssertionError: ``fmap`` 不是 ``FileMap``。

        Modified by DeepSeek, 2026-11-20: 补 Raises 与替换语义。"""
        assert isinstance(fmap, FileMap)
        core.fsc3_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self):
        """二进制序列化的 ``FileMap``（等价于 ``to_fmap(fmt='binary')``）。

        Returns:
            FileMap: 每次读取都新建。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。"""
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value):
        """从二进制 ``FileMap`` 载入（等价于 ``from_fmap(value, fmt='binary')``）。

        Args:
            value (FileMap): 源缓冲。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。"""
        self.from_fmap(value, fmt='binary')

    core.use(None, 'fsc3_set_gr',
             c_void_p, c_double, c_double, c_double,
             c_double, c_double, c_double)

    def set_gr(self, center, offset):
        """设置三维格子（网格原点 + 格子尺寸）。

        C++: ``fsc3_set_gr`` → ``frac_scatter_ty::set_gr(corner, shape)``。

        Args:
            center (list): 三个浮点数，网格的**角点**（C++ 参数名是 ``corner``，
                不是中心点），单位 m。
            offset (list): 三个浮点数，单个格子的尺寸（m），必须都为正。

        Raises:
            AssertionError: 两个参数长度都不是 3。
            RuntimeError: 已经 :meth:`set` 过数据（C++ ``ZML_VERIFY(_Mydata.empty())``），
                或某个尺寸非正。

        Notes:
            ⚠️ 只能在**还没有任何裂缝**时调用；改了网格就得重建对象。

        Modified by DeepSeek, 2026-11-20: 标注 ``center`` 实际是**角点**、单位、以及「必须在
        set 之前调用」的强制顺序。"""
        assert len(center) == 3
        assert len(offset) == 3
        core.fsc3_set_gr(self.handle, *center, *offset)

    core.use(None, 'fsc3_set',
             c_void_p, c_size_t,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double)

    def set(self, idx, center, p0, p1):
        """设置一条裂缝（矩形）并自动生成它的散点（格子集合）。

        C++: ``fsc3_set`` → ``frac_scatter_ty::set``：以 ``center`` + 两个**半轴向量**建
        局部坐标系，在 ``[-dx/2, dx/2] x [-dy/2, dy/2]`` 上按
        ``0.4 * |grid.shape|`` 的步长采样，把落在网格内的格子编号存进该裂缝的集合
        （先清空旧的）。

        Args:
            idx (int): 裂缝编号；超过当前 ``size`` 会自动扩容。
            center (list): 矩形中心 ``[x, y, z]``（m）。
            p0 (list): 第一条边的**半轴端点**（相对中心）``[x, y, z]``（m）——
                即 ``|p0 - center|`` 是矩形在该方向的**半宽**。
            p1 (list): 第二条边的半轴端点（相对中心）``[x, y, z]``（m），与 ``p0``
                一起确定矩形的朝向（两者不必正交，内核用 ``coord3_ty`` 正交化）。

        Raises:
            AssertionError: 三个坐标参数长度都不是 3。

        Notes:
            * 必须先 :meth:`set_gr`。
            * ``p0`` / ``p1`` 是**相对中心**的向量，不是绝对坐标。
            * 采样步长随格子尺寸变化，所以粗网格下小裂缝可能一个格子都占不到。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、「半轴端点 / 相对中心」的语义、
        自动扩容、采样步长与粗网格的漏采风险。"""
        assert len(center) == 3
        assert len(p0) == 3
        assert len(p1) == 3
        core.fsc3_set(self.handle, idx, *center, *p0, *p1)

    core.use(c_size_t, 'fsc3_size', c_void_p)
    core.use(None, 'fsc3_resize',
             c_void_p, c_size_t)

    @property
    def size(self):
        """已记录的裂缝条数（= 内部容器的长度）。

        Returns:
            int: ``fsc3_size`` → ``frac_scatter_ty::size()``。

        Notes:
            它可能**大于**实际 :meth:`set` 过的条数：``set(idx)`` 会自动扩容到 ``idx+1``，
            中间那些没设过的条目是空集合。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处与「可能大于实际
        设置条数」。"""
        return core.fsc3_size(self.handle)

    @size.setter
    def size(self, value):
        """调整记录的裂缝条数（扩容/截断）。

        Args:
            value (int): 新的长度；扩容出来的新条目是**空**集合（没有任何格子）。
                截断会丢掉后面那些裂缝的数据。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）与扩容/截断语义。"""
        core.fsc3_resize(self.handle, value)

    core.use(c_size_t, 'fsc3_get_intersection',
             c_void_p, c_size_t, c_size_t)

    def get_intersection(self, i0, i1):
        """返回两条裂缝（矩形）共享的格子数 —— 用它判断「是否相交」以及粗略的重叠面积。

        C++: ``fsc3_get_intersection`` → ``frac_scatter_ty::get_intersection``。

        Args:
            i0 (int): 第一条裂缝的编号。
            i1 (int): 第二条裂缝的编号。

        Returns:
            int: 共享格子数。特例：
                ``i0 == i1`` → 返回该裂缝自己的格子数；
                任一编号越界 → 返回 **0**（不报错）。

        Notes:
            * 判「相交」通常写成 ``> 0``；但它只是格子级粗判，两条裂缝真的贴在一起也可能
              因为采样而对不上。
            * 复杂度 O(较小集合的大小)。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）、C++ 出处、``i0 == i1`` 与
        越界返回 0 的特例、复杂度和精度限制。"""
        return core.fsc3_get_intersection(self.handle, i0, i1)


class Hf3Alg:
    """用于辅助实现三维压裂计算（C++ 注释标的是 "Debugging"）。

    C++ 对应：``zml/hf2/*.h`` 里的 ``classify_nodes`` / ``classify_bonds`` /
    ``update_node_len`` / ``update_bond_geometry`` / ``find_intersected_nfs`` /
    ``set_nf_zero_ikr`` / ``get_new_nodes`` / ``update_pc`` / ``update_area_by_rc3``
    等，加上 ``zml/seepage/model.h``；导出头 ``zml/dll/exports/hf3_alg.h``。

    「三维」的组织方式：``Seepage`` 的前 ``fixed_n`` 个 Cell 是**固定单元**
    （代表天然裂缝），其后的 ``layer_n`` 层是**活动单元**（水力裂缝），
    每层的结构完全相同；裂缝网络里每个裂缝单元用 ``fa_id`` 属性指向它在每一层里
    对应的 Cell 编号。

    ⚠️ 这些函数大量**直接传属性 ID**，且很多 ``assert`` 是在 Python 侧的 ——
    参数给错通常会得到「静默不动」而不是异常（见各方法的 Notes）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、「fixed_n + layer_n 层」的组织方式、
    以及「属性 ID 给错常常静默不动」的坑。"""
    core.use(None, 'hf3_alg_set_nf_zero_ikr',
             c_void_p, c_size_t, c_size_t,
             c_size_t)

    @staticmethod
    def set_nf_zero_ikr(model, nf_n, fid, ikr):
        """把与天然裂缝相关的那些 Face 上某个流体的相渗置成 ``ikr``。

        C++: ``hf3_alg_set_nf_zero_ikr`` → ``zml::hf2::set_nf_zero_ikr``。

        Args:
            model (Seepage): 渗流模型。
            nf_n (int): 天然裂缝占用的 Cell 数（前 ``nf_n`` 个是固定单元）。
            fid (int): 流体（组分）ID。
            ikr (int): 相对渗透率曲线的索引（相渗表下标）。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与各参数含义（``nf_n`` 是固定单元数、
        ``ikr`` 是相渗表下标）。"""
        assert isinstance(model, Seepage)
        core.hf3_alg_set_nf_zero_ikr(model.handle, nf_n, fid, ikr)

    core.use(None, 'hf3_alg_find_intersected_nfs',
             c_void_p, c_void_p, c_size_t,
             c_size_t,
             c_double, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_size_t)

    @staticmethod
    def find_intersected_nfs(model, nf_n, hf_id, ca_x1, ca_y1, ca_z1, ca_x2,
                             ca_y2, ca_z2, leps=None, buffer=None):
        """查找与给定水力裂缝相交的天然裂缝 Cell 的 ID。

        C++: ``hf3_alg_find_intersected_nfs`` → ``zml::hf2::find_intersected_nfs``：
        用 6 个属性描述水力裂缝的矩形，与每个天然裂缝 Cell 的矩形判交。

        Args:
            model (Seepage): 渗流模型。
            nf_n (int): 天然裂缝 Cell 数（前 ``nf_n`` 个）。
            hf_id (int): 水力裂缝所在的 Cell 编号，要求 ``nf_n <= hf_id < cell_number``。
            ca_x1 (int): 属性 ID：矩形第一个角点的 x。
            ca_y1 (int): 属性 ID：第一个角点的 y。
            ca_z1 (int): 属性 ID：第一个角点的 z。
            ca_x2 (int): 属性 ID：第二个角点的 x。
            ca_y2 (int): 属性 ID：第二个角点的 y。
            ca_z2 (int): 属性 ID：第二个角点的 z。
            leps (float, optional): 相交判定的容差；``None`` → 传 ``-1``（内核当作
                「用默认容差」），给了就必须 ``0 < leps < 1.0e3``。默认为 None。
            buffer (UintVector, optional): 复用的输出缓冲；不是 ``UintVector`` 就新建。
                默认为 None。

        Returns:
            UintVector: 相交的天然裂缝 Cell ID 列表（**返回矢量本身**，不是 list）。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``；``hf_id`` 不满足
                ``0 <= nf_n <= hf_id < cell_number``；``leps`` 越界。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、六个属性 ID 的排列、``leps=None`` →
        ``-1`` 的含义、返回 UintVector（不是 list）与完整 Raises。"""
        assert isinstance(model, Seepage)
        assert 0 <= nf_n <= hf_id < model.cell_number
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        if leps is None:
            leps = -1
        else:
            assert 0 < leps < 1.0e3
        core.hf3_alg_find_intersected_nfs(
            buffer.handle, model.handle, nf_n,
            hf_id, leps,
            ca_x1, ca_y1, ca_z1, ca_x2, ca_y2,
            ca_z2)
        return buffer

    core.use(None, 'hf3_alg_get_new_cells',
             c_void_p, c_void_p, c_size_t)

    @staticmethod
    def get_new_cells(model, ca_is_new, buffer=None):
        """返回 ``ca_is_new`` 属性等于 1 的所有 Cell 的 ID。

        C++: ``hf3_alg_get_new_cells`` → ``zml::hf2::get_new_nodes``。

        Args:
            model (Seepage): 渗流模型。
            ca_is_new (int): Cell 上的「是否新建」属性 ID。
            buffer (UintVector, optional): 复用的输出缓冲。默认为 None。

        Returns:
            UintVector: 命中的 Cell ID（返回矢量本身）。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、返回类型与 Raises。"""
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        assert isinstance(model, Seepage)
        core.hf3_alg_get_new_cells(
            buffer.handle, model.handle, ca_is_new)
        return buffer

    core.use(None, 'hf3_alg_update_pore',
             c_void_p, c_double, c_double,
             c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t)

    @staticmethod
    def update_pore(model, thick, pore_modulus, cell_ids, ca_x1, ca_y1, ca_z1,
                    ca_x2, ca_y2, ca_z2):
        """按裂缝的几何（两个半轴长度）和给定厚度重建这些 Cell 的孔隙空间。

        C++: ``hf3_alg_update_pore`` 会做范围校验 ``1e-4 <= thick <= 1e4``、
        ``100e6 <= pore_modulus <= 1000e6``；对每个 Cell 用 6 个属性取两个半轴向量
        ``r1`` / ``r2``，``area = 4 * r1 * r2``，再
        ``pore.create(0, area * thick, pore_modulus, area * thick * 2)``。

        Args:
            model (Seepage): 渗流模型。
            thick (float): 缝厚（m），必须 ``1e-4 ~ 1e4``。
            pore_modulus (float): 孔隙模量（Pa），必须 ``100e6 ~ 1000e6``。
            cell_ids (UintVector): 要更新的 Cell ID 矢量。
            ca_x1 (int): 属性 ID：半轴 1 的 x。
            ca_y1 (int): 半轴 1 的 y。
            ca_z1 (int): 半轴 1 的 z。
            ca_x2 (int): 属性 ID：半轴 2 的 x。
            ca_y2 (int): 半轴 2 的 y。
            ca_z2 (int): 半轴 2 的 z。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``，或 ``cell_ids`` 不是 ``UintVector``。
            RuntimeError: ``thick`` / ``pore_modulus`` 越界，或某个半轴长度为 0
                （内核 ``ZML_VERIFY(0 < r < 1e4)``）。

        Notes:
            ``ca_x1..ca_z2`` 是**绝对坐标**（内核用它和 ``node.pos`` 求距离得到半轴长），
            不是相对中心的向量。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与两条取值范围、``area``/``pore`` 的
        构造式、以及「属性存的是绝对坐标」。"""
        assert isinstance(model, Seepage)
        assert isinstance(cell_ids, UintVector)
        core.hf3_alg_update_pore(
            model.handle, thick, pore_modulus,
            cell_ids.handle,
            ca_x1, ca_y1, ca_z1, ca_x2, ca_y2, ca_z2)

    core.use(None, 'hf3_alg_set_attr',
             c_void_p, c_size_t, c_double, c_void_p)

    @staticmethod
    def set_attr(model, index, value, cell_ids):
        """把给定 Cell 集合的某个属性统一设成同一个值。

        C++: ``hf3_alg_set_attr`` → 对 ``cell_ids`` 里每个 Cell 做 ``set_attr(index, value)``。

        Args:
            model (Seepage): 渗流模型。
            index (int): 属性 ID（``< 1000`` 才存得下）。
            value (float): 要写的值。
            cell_ids (UintVector): 目标 Cell ID 矢量。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``，或 ``cell_ids`` 不是 ``UintVector``。

        Notes:
            越界的 ``cell_id`` 会被**静默跳过**（C++ 里 ``if (node_id >= node_number) return;``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``< 1000`` 限制与越界 Cell 被静默跳过。"""
        assert isinstance(model, Seepage)
        assert isinstance(cell_ids, UintVector)
        core.hf3_alg_set_attr(
            model.handle, index, value, cell_ids.handle)

    core.use(None, 'hf3_alg_update_rc3',
             c_void_p,
             c_void_p, c_size_t, c_size_t, c_double,
             c_size_t, c_size_t, c_size_t, c_size_t, c_size_t, c_size_t)

    @staticmethod
    def update_rc3(flow, network, fixed_n, layer_n, thick,
                   ca_x1, ca_y1, ca_z1, ca_x2, ca_y2, ca_z2):
        """按裂缝网络更新 Cell 的 ``rc3``（参考坐标）属性。

        C++: ``hf3_alg_update_rc3`` 的流程：对每条标了 ``fr_is_new == 1`` 的裂缝，
        把每层 Cell 的 x/y 坐标改成**裂缝中点**（z 不变），然后写 6 个属性：

        * ``n_x1 / n_y1 / n_z1`` = 中点 + ``(0, 0, fh/2)``，``fh = thick / layer_n``；
        * ``n_x2 / n_y2 / n_z2`` = 裂缝第二个端点的 x/y 与 Cell 的 z。

        Args:
            flow (Seepage): 渗流模型。
            network (FractureNetwork2): 裂缝网络。
            fixed_n (int): 前多少个 Cell 是固定单元（天然裂缝）。
            layer_n (int): 活动部分分几层，必须能整除 ``cell_number - fixed_n``。
            thick (float): 总厚度（m），内核按层均分。
            ca_x1 (int): 属性 ID：``n_x1``。
            ca_y1 (int): 属性 ID：``n_y1``。
            ca_z1 (int): 属性 ID：``n_z1``。
            ca_x2 (int): 属性 ID：``n_x2``。
            ca_y2 (int): 属性 ID：``n_y2``。
            ca_z2 (int): 属性 ID：``n_z2``。

        Raises:
            AssertionError: ``flow`` 不是 ``Seepage``，或 ``network`` 不是 ``FractureNetwork2``。
            RuntimeError: 六个属性 ID 有 ``>= 1000`` 的、模型里没有 ``fr_id`` / ``fr_is_new``
                这两个键、或 ``(cell_number - fixed_n) % layer_n != 0``（都是内核断言）。

        Notes:
            * 内核从**模型键**（不是参数）里取 ``fr_id`` / ``fr_is_new``，
              所以调用方必须事先 ``reg_key`` 过这两个名字。
            * 只处理 ``fr_is_new`` 近似等于 1 的裂缝。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与写回的 6 个量、``fh = thick / layer_n``、
        依赖模型键 ``fr_id``/``fr_is_new``、以及内核的整除/属性 ID 断言。"""
        assert isinstance(flow, Seepage)
        assert isinstance(network, FractureNetwork2)
        core.hf3_alg_update_rc3(
            flow.handle, network.handle, fixed_n, layer_n,
            thick,
            ca_x1, ca_y1, ca_z1, ca_x2, ca_y2, ca_z2)

    core.use(None, 'hf3_alg_update_pc',
             c_void_p, c_void_p,
             c_void_p, c_void_p,
             c_double, c_double, c_double, c_double, c_double, c_double,
             c_size_t, c_size_t, c_size_t, c_size_t, c_size_t, c_size_t,
             c_size_t)

    @staticmethod
    def update_pc(model, cell_ids, insitu_stress, strength, left, right,
                  ca_x1, ca_y1, ca_z1, ca_x2, ca_y2, ca_z2, ca_pc):
        """计算各 Cell 的临界压力 ``pc``：压力超过它裂缝就能扩展。

        C++: ``hf3_alg_update_pc`` → ``zml::hf2::update_pc``：用远场应力场
        （``insitu_stress``）与强度场（``strength``）在缝面法向上的投影，配合
        Cell 的参考坐标（``rc3``）算出一个临界压力。

        Args:
            model (Seepage): 渗流模型。
            cell_ids (UintVector): 要计算的 Cell。
            insitu_stress (Tensor3Matrix3): 三维地应力场（Pa）。
            strength (Tensor3Matrix3): 三维强度场（Pa），通常放抗张强度。
            left (list): 场的左下角 ``[x, y, z]``（m）。
            right (list): 场的右上角 ``[x, y, z]``（m）。
            ca_x1 (int): 属性 ID：参考点 1 的 x。
            ca_y1 (int): 参考点 1 的 y。
            ca_z1 (int): 参考点 1 的 z。
            ca_x2 (int): 属性 ID：参考点 2 的 x。
            ca_y2 (int): 参考点 2 的 y。
            ca_z2 (int): 参考点 2 的 z。
            ca_pc (int): 输出属性 ID：临界压力（Pa）。

        Raises:
            AssertionError: 参数类型/长度不对（``left``/``right`` 必须是长度 3 的序列）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、场的插值范围、各参数含义与单位、
        Raises。"""
        assert isinstance(model, Seepage)
        assert isinstance(cell_ids, UintVector)
        assert isinstance(insitu_stress, Tensor3Matrix3)
        assert isinstance(strength, Tensor3Matrix3)
        assert len(left) == 3
        assert len(right) == 3
        core.hf3_alg_update_pc(
            model.handle, cell_ids.handle,
            insitu_stress.handle, strength.handle,
            left[0], left[1], left[2], right[0], right[1],
            right[2],
            ca_x1, ca_y1, ca_z1, ca_x2, ca_y2, ca_z2, ca_pc)

    core.use(None, 'hf3_alg_classify_cells',
             c_void_p, c_size_t, c_size_t,
             c_size_t)

    @staticmethod
    def classify_cells(model, fixed_n, ca_tag=None, ca_pc=None):
        """把 Cell 分成 4 类，分类结果写进 Cell 的 ``tag`` 属性。

        C++: ``hf3_alg_classify_cells`` → ``zml::hf2::classify_nodes``。

        分类（写进 ``tag``）：

        1. 天然裂缝（未打开）；
        2. 天然裂缝（已打开）；
        3. 水力裂缝（未打开）；
        4. 水力裂缝（已打开）。

        Args:
            model (Seepage): 渗流模型。
            fixed_n (int): 前多少个 Cell 是天然裂缝（固定单元）。
            ca_tag (int, optional): Cell 上的分类属性 ID；``None`` →
                ``model.reg_cell_key('tag')``（键不存在就注册）。默认为 None。
            ca_pc (int, optional): Cell 上「临界压力」属性 ID，用来判「是否已打开」；
                ``None`` → ``model.get_cell_key('pc')``。默认为 None。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``。

        Notes:
            ``ca_pc`` 取不到时会拿到无效 ID，于是「是否打开」的判据退化 —— 先跑
            :meth:`update_pc`。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、四类含义、两个属性 ID 的默认来源，
        以及「先跑 update_pc」的依赖。"""
        assert isinstance(model, Seepage)
        if ca_tag is None:
            ca_tag = model.reg_cell_key('tag')
        if ca_pc is None:
            ca_pc = model.get_cell_key('pc')
        core.hf3_alg_classify_cells(
            model.handle, fixed_n, ca_tag, ca_pc)

    core.use(None, 'hf3_alg_classify_faces',
             c_void_p, c_size_t, c_size_t)

    @staticmethod
    def classify_faces(model, fa_tag=None, ca_tag=None):
        """把 Face 分成 3 类，结果写进 Face 的 ``tag`` 属性。

        C++: ``hf3_alg_classify_faces`` → ``zml::hf2::classify_bonds``，依据**两端 Cell**
        的分类（:meth:`classify_cells` 写好的 ``ca_tag``）：

        1. 已打开的水力裂缝内部及其周边；
        2. 已打开的天然裂缝内部及其周边；
        3. 其它尚未被打开的裂缝内部。

        Args:
            model (Seepage): 渗流模型。
            fa_tag (int, optional): Face 上的分类属性 ID；``None`` →
                ``model.reg_face_key('tag')``。默认为 None。
            ca_tag (int, optional): Cell 上的分类属性 ID；``None`` →
                ``model.get_cell_key('tag')``。默认为 None。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``。

        Notes:
            依赖 Cell 的 ``tag``：先跑 :meth:`classify_cells`。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、三类含义、属性 ID 默认来源与对
        ``classify_cells`` 的依赖。"""
        assert isinstance(model, Seepage)
        if fa_tag is None:
            fa_tag = model.reg_face_key('tag')
        if ca_tag is None:
            ca_tag = model.get_cell_key('tag')
        core.hf3_alg_classify_faces(model.handle, fa_tag, ca_tag)

    core.use(None, "hf3_alg_update_cell_len",
             c_void_p, c_void_p,
             c_size_t, c_size_t, c_size_t, c_size_t)

    @staticmethod
    def update_cell_len(model, network, ca_len=None, fa_id=None,
                        ma_layer_n=None, ma_fixed_n=None):
        """按裂缝网络更新每个 Cell 上「对应裂缝的长度」属性。

        C++: ``hf3_alg_update_cell_len`` → ``zml::hf2::update_node_len``
        （``zml/hf2/update_node_len.h``）：用 ``fr_id`` 找到裂缝、用 ``layer_n`` /
        ``fixed_n`` 定位每一层，把裂缝长度写进 ``len`` 属性。

        Args:
            model (Seepage): 渗流模型。
            network (FractureNetwork2): 裂缝网络。
            ca_len (int, optional): Cell 上的缝长属性 ID；``None`` →
                ``model.reg_cell_key('len')``。默认为 None。
            fa_id (int, optional): 裂缝上存「我的 Cell 号」的属性 ID；``None`` →
                ``model.get_key('fr_id')``。默认为 None。
            ma_layer_n (int, optional): 模型上「层数」的键 ID；``None`` →
                ``model.get_model_key('layer_n')``。默认为 None。
            ma_fixed_n (int, optional): 模型上「固定单元数」的键 ID；``None`` →
                ``model.get_model_key('fixed_n')``。默认为 None。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``，或 ``network`` 不是
                ``FractureNetwork2``。
            RuntimeError: 模型里没有注册对应的键（拿到无效 ID 后内核报错）。

        Notes:
            与 ``zml::hf2`` 的 ``Hf2Alg.update_length`` 不同：这里必须提供 ``layer_n`` /
            ``fixed_n``，因为它要在**多层结构**里定位 Cell。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）—— C++ 出处、四个可选参数的
        默认来源（模型键/模型属性）、以及它比 Hf2Alg.update_length 多需要的层信息。"""
        assert isinstance(model, Seepage)
        assert isinstance(network, FractureNetwork2)
        if ca_len is None:
            ca_len = model.reg_cell_key('len')
        if fa_id is None:
            fa_id = model.get_key('fr_id')
        if ma_layer_n is None:
            ma_layer_n = model.get_model_key('layer_n')
        if ma_fixed_n is None:
            ma_fixed_n = model.get_model_key('fixed_n')

        core.hf3_alg_update_cell_len(
            model.handle, network.handle, ca_len,
            fa_id, ma_layer_n, ma_fixed_n)

    core.use(None, 'hf3_alg_update_face_geometry',
             c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_double,
             c_size_t, c_size_t,
             c_size_t,
             c_double, c_double)

    @staticmethod
    def update_face_geometry(
            model, fa_s=None, fa_l=None, ca_len=None,
            pore_thick=None, fixed_n=None, fixed_face_n=None,
            layer_n=None, z0=None, z1=None):
        """更新 bond 的几何（仅限「水力裂缝内部、已连接水力裂缝与天然裂缝」的那些 Face）。

        写 Face 的 ``area`` / ``length`` 两个自定义属性（键名由 ``fa_s`` / ``fa_l``
        指定，默认注册 ``'area'`` / ``'length'``），并读 Cell 的 ``len``。
        同时读模型属性 ``pore_thick`` / ``fixed_n`` / ``fixed_face_n`` / ``layer_n`` /
        ``z0`` / ``z1``（未显式传参时用 ``get_attr`` 取；模型里没注册会得到 None）。
        ⚠️ 它**只改几何**，不改 ``cond`` / ``g0``：改完如果要继续用 gr 折减，
        记得调 ``Seepage.update_g0(...)`` 重算基准（再让下一次 ``update_cond``
        把 cond 拉过去），或重新 ``tfc.set_face(...)``。

        Args:
            model (Seepage): 渗流模型。
            fa_s (int, optional): Face 面积属性 ID；``None`` → ``reg_face_key('area')``。
                默认为 None。
            fa_l (int, optional): Face 长度属性 ID；``None`` → ``reg_face_key('length')``。
                默认为 None。
            ca_len (int, optional): Cell 上的缝长属性 ID；``None`` → ``get_cell_key('len')``。
                默认为 None。
            pore_thick (float, optional): 孔隙厚度（m）；``None`` → 读模型属性
                ``pore_thick``。默认为 None。
            fixed_n (int, optional): 固定单元数；``None`` → 读模型属性 ``fixed_n``
                并四舍五入。默认为 None。
            fixed_face_n (int, optional): 固定 Face 数；``None`` → 读模型属性
                ``fixed_face_n`` 并四舍五入。默认为 None。
            layer_n (int, optional): 层数；``None`` → 读模型属性 ``layer_n`` 并四舍五入。
                默认为 None。
            z0 (float, optional): 模型底面 z（m）；``None`` → 读模型属性 ``z0``。
                默认为 None。
            z1 (float, optional): 模型顶面 z（m）；``None`` → 读模型属性 ``z1``。
                默认为 None。

        Raises:
            AssertionError: ``model`` 不是 ``Seepage``。
            RuntimeError: 必需的模型属性缺失（``round(None)`` 或内核收到无效值）。

        Modified by DeepSeek, 2026-11-19: 补说明 —— 写 area/length、不改
        cond/g0，改几何后要 update_g0；并补它同时读取的 6 个模型属性。

        Modified by DeepSeek, 2026-11-20: 补 Args（每个可选参数的默认键名与单位）、
        Raises。"""
        assert isinstance(model, Seepage)
        if fa_s is None:
            fa_s = model.reg_face_key('area')
        if fa_l is None:
            fa_l = model.reg_face_key('length')
        if ca_len is None:
            ca_len = model.get_cell_key('len')
        if pore_thick is None:
            pore_thick = model.get_attr(model.get_model_key('pore_thick'))
        if fixed_n is None:
            fixed_n = round(model.get_attr(model.get_model_key('fixed_n')))
        if fixed_face_n is None:
            fixed_face_n = round(
                model.get_attr(model.get_model_key('fixed_face_n')))
        if layer_n is None:
            layer_n = round(model.get_attr(model.get_model_key('layer_n')))
        if z0 is None:
            z0 = model.get_attr(model.get_model_key('z0'))
        if z1 is None:
            z1 = model.get_attr(model.get_model_key('z1'))
        core.hf3_alg_update_face_geometry(
            model.handle, fa_s, fa_l, ca_len,
            pore_thick,
            fixed_n, fixed_face_n, layer_n, z0,
            z1)

    @staticmethod
    def update_seepage_topology(
            seepage, fixed_n, layer_n, network, fa_id,
            fa_new, z_range,
            cell_new=None, face_new=None, fixed_face_n=None,
            pre_task=None):
        """按二维裂缝网络的结构重建 ``Seepage`` 的活动层（**会删了再压回去**）。

        假设 ``Seepage`` 的单元分两类：前面 ``fixed_n`` 个是**固定单元**（天然裂缝），
        后面是**活动单元**；活动单元又均分成 ``layer_n`` 层，每层结构完全相同，
        裂缝上的 ``fa_id`` 属性记录它在每一层里对应的 Cell 编号。

        C++/Python 的步骤：

        1. 若 :meth:`Hf2Alg.seepage_topology_expired` 为假（拓扑没过期），
           把 ``cell_new`` / ``face_new`` / ``fa_new`` 全部清 0 并**直接返回 0**；
        2. 否则先跑 ``pre_task()``；
        3. 把最后 ``layer_n`` 层 Cell **弹出来**（存进临时的 ``Seepage`` 列表）；
        4. 逐层调 :meth:`Hf2Alg.update_seepage_topology` 重建结构；
        5. 更新新裂缝对应的 Cell 位置（z 按层均分）；
        6. 再把各层**压回**原模型，并建立层与层之间的 Face。

        Args:
            seepage (Seepage): 目标渗流模型。
            fixed_n (int): 前多少个 Cell 是固定单元（天然裂缝）。
            layer_n (int): 活动单元分几层，``>= 1`` 且必须整除
                ``cell_number - fixed_n``。
            network (FractureNetwork2): 裂缝网络。
            fa_id (int): 裂缝上存「我的 Cell 号」的属性 ID。
            fa_new (int): 裂缝上「是否是新单元」的属性 ID。
            z_range (tuple, optional): ``(z_min, z_max)``；``None`` → ``(-1, 1)``。
            cell_new (int, optional): Cell 上「是否新建」的属性 ID。默认为 None。
            face_new (int, optional): Face 上「是否新建」的属性 ID。默认为 None。
            fixed_face_n (int, optional): 固定 Face 数；给了就断言弹出后
                ``face_number`` 与它相等。默认为 None。
            pre_task (callable, optional): 结构确实过期时**先执行**一次的回调
                （常用于清缓存）。默认为 None。

        Returns:
            int: 新的裂缝单元数量（统计 ``fa_new == 1`` 的裂缝数）。

        Raises:
            AssertionError: 类型不对；``fixed_n > cell_number``；``layer_n < 1``；
                ``(cell_number - fixed_n) % layer_n != 0``；``fixed_face_n`` 与实际不符。
            RuntimeError: 内核报错（某层的 Cell 数与网络结构对不上等）。

        Notes:
            * ⚠️ 会 ``pop_cells`` 再 ``append``，期间**所有** Cell/Face 引用失效。
            * 结构过期但网络里一条新裂缝都没有时，内部的 ``assert new_n > 0`` 会失败。
            * 这是**很重**的操作：只在 :meth:`Hf2Alg.seepage_topology_expired` 为真时用。

        Modified by DeepSeek, 2026-11-20: 补六步流程（含「没过期就直接返回 0」这条短路）、
        ``z_range=None`` → ``(-1,1)``、各参数默认值、返回值的统计口径，以及 Raises 和
        「期间引用全失效」。"""
        assert isinstance(network, FractureNetwork2)
        assert isinstance(seepage, Seepage)
        if not Hf2Alg.seepage_topology_expired(network, fa_id):
            if cell_new is not None:
                seepage.cells_read(index=cell_new, value=0)
            if face_new is not None:
                seepage.faces_read(index=face_new, value=0)
            for frac in network.get_fractures():
                frac.set_attr(fa_new, value=0)
            return 0

        if pre_task is not None:
            pre_task()

        assert fixed_n <= seepage.cell_number
        assert layer_n >= 1
        assert fa_id is not None
        assert fa_new is not None

        active_n = seepage.cell_number - fixed_n
        assert active_n % layer_n == 0
        layer_cell_n = active_n // layer_n
        assert isinstance(layer_cell_n, int)  # 必须确保是int，否则后面传入dll的时候会出错
        assert layer_cell_n * layer_n + fixed_n == seepage.cell_number

        # 将最后的layer_n层Cell弹出来
        layers = []
        ibeg = fixed_n
        for layer_i in range(layer_n):
            lay = Seepage()
            while lay.cell_number < layer_cell_n:
                lay.add_cell()
            assert lay.cell_number == layer_cell_n
            kwargs = dict(ibeg0=0, other=seepage, ibeg1=ibeg,
                          count=layer_cell_n)
            lay.clone_cells(**kwargs)
            lay.clone_inner_faces(**kwargs)
            layers.append(lay)
            ibeg += layer_cell_n
        # 将所有活动的cell抛出（这会带来一个副作用，就是所有这些cell相关的face，也会被删除）;
        seepage.pop_cells(active_n)
        assert seepage.cell_number == fixed_n
        if fixed_face_n is not None:
            assert seepage.face_number == fixed_face_n

        # 利用network的结构来更新这些层
        fractures = network.get_fractures()
        cell_ids = []  # 备份fa_id
        for frac in fractures:
            cell_ids.append(frac.get_attr(fa_id))
        for layer_i in range(layer_n):
            if layer_i > 0:  # 恢复备份的fa_id (第一层不需要)
                for i in range(len(fractures)):
                    frac = fractures[i]
                    frac.set_attr(fa_id, cell_ids[i])
            lay = layers[layer_i]
            Hf2Alg.update_seepage_topology(
                seepage=lay, network=network,
                fa_id=fa_id,
                fa_new=fa_new, cell_new=cell_new,
                face_new=face_new
            )

        # 更新各个Cell的位置
        z_min, z_max = (-1, 1) if z_range is None else z_range
        layer_h = (z_max - z_min) / layer_n
        layer_z = [z_min + layer_h * (layer_i + 0.5) for layer_i in
                   range(layer_n)]
        new_n = 0  # 新的裂缝单元的数量
        for frac in network.get_fractures():
            is_new = frac.get_attr(fa_new)
            if abs(is_new - 1) > 0.1:  # 对于新的裂缝，is_new的数值等于1
                continue
            new_n += 1
            x0, y0, x1, y1 = frac.pos
            x = (x0 + x1) / 2
            y = (y0 + y1) / 2
            cell_id = round(frac.get_attr(fa_id))
            for layer_i in range(layer_n):
                lay = layers[layer_i]
                assert 0 <= cell_id < lay.cell_number
                cell = lay.get_cell(cell_id)
                cell.pos = (x, y, layer_z[layer_i])

        # 将更新了结构的Cell和Face再重新压入到seepage中，并且建立这些层之间的连接(Face)
        for layer_i in range(layer_n):
            lay = layers[layer_i]
            if layer_i == 0:  # 仅仅追加，不创建Face
                seepage.append(lay, cell_i0=None)
            else:  # 追加，并且添加和前面一层的Face
                cell_i0 = seepage.cell_number - lay.cell_number
                assert cell_i0 >= 0
                seepage.append(lay, cell_i0=cell_i0)

        assert new_n > 0, f'new_n = {new_n} since the seepage topology is expired'
        return new_n

    core.use(None, 'hf3_alg_cell_ini',
             c_void_p, c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_double)

    @staticmethod
    def cell_ini(seepage, cell_ids, ca_vol, ca_t, ca_mc, fa_t, fa_c,
                 temperature=280.0):
        """对给定序号的 Cell 做初始化（体积、温度、热容、流体组分与压力）。

        C++: ``hf3_alg_cell_ini``：``vol = 1.0``；温度属性不存在就写 ``temperature``；
        热容属性不存在就写 ``vol * 2.0e15``（一个很大的值，保证温度基本不变）；
        流体为空且有 ``fludef`` 时按 ``fludefs`` 建组分、温度设为 ``temperature``、
        再用 1e2 Pa 建立流体性质；最后把孔隙体积与流体体积对齐。

        Args:
            seepage (Seepage): 渗流模型。
            cell_ids (UintVector): 要初始化的 Cell ID 矢量。
            ca_vol (int): 体积属性 ID。
            ca_t (int): 温度属性 ID。
            ca_mc (int): 热容属性 ID。
            fa_t (int): **流体**上的温度属性 ID。
            fa_c (int): **流体**上的组分/浓度属性 ID。
            temperature (float, optional): 初始温度（K）。默认为 280.0。

        Raises:
            RuntimeError: 某 Cell 建完之后一个流体都没有，或模型没有 ``fludef``
                （C++ ``ZML_VERIFY(node.get_fluid_number() >= 1)``）。

        Notes:
            ``ca_*`` 是 Cell 属性，``fa_*`` 是流体属性 —— 别混。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与逐步逻辑、``2.0e15`` 热容的用意、
        ``ca_*`` vs ``fa_*`` 的区别，以及 Raises。"""
        core.hf3_alg_cell_ini(
            seepage.handle, cell_ids.handle, ca_vol,
            ca_t, ca_mc, fa_t, fa_c, temperature)

    core.use(None, 'hf3_alg_face_ini',
             c_void_p, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t, c_double, c_double)

    @staticmethod
    def face_ini(seepage, i_beg, i_end, fa_s, fa_l, fa_tag, hf_perm,
                 ratio=10.0):
        """初始化一段 Face 的 ``cond``（按面积、长度、分类 tag 与给定渗透率）。

        C++: ``hf3_alg_face_ini``：对 ``[i_beg, i_end)`` 内每条 Face，

        * 读 ``fa_s``（面积）、``fa_l``（长度）、``fa_tag``（分类，**必须是 1 / 2 / 3**）；
        * ``tag`` 为 1、2 时 ``perm = hf_perm``，``tag`` 为 3 时 ``perm = hf_perm / 100``；
        * ``g0 = area * perm / len``；
        * 如果两个 Cell 的 z 差 ``< 0.1``（同一层），再 ``g0 *= ratio``；
        * 写进 ``cond``。

        Args:
            seepage (Seepage): 渗流模型。
            i_beg (int): 起始 Face 下标（含）。
            i_end (int): 结束 Face 下标（不含），必须 ``<= face_number``。
            fa_s (int): Face 面积属性 ID（m²）。
            fa_l (int): Face 长度属性 ID（m）。
            fa_tag (int): Face 分类属性 ID，取值只能是 1 / 2 / 3。
            hf_perm (float): 水力裂缝的渗透率（m²）。
            ratio (float, optional): 同层 Face 的导流放大系数。默认为 10.0。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``。
            RuntimeError: ``i_beg > i_end``、``i_end > face_number``，或某个 ``tag``
                不是 1/2/3（C++ ``ZML_VERIFY(tag == 1 || tag == 2 || tag == 3)``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）—— C++ 出处、三段公式、
        ``tag`` 的取值与对应的渗透率衰减、``ratio`` 的触发条件、以及 Raises。"""
        core.hf3_alg_face_ini(
            seepage.handle, i_beg, i_end, fa_s, fa_l, fa_tag,
            hf_perm, ratio)

    core.use(c_size_t, 'hf3_alg_count_cells',
             c_void_p, c_size_t, c_double,
             c_double)

    @staticmethod
    def count_cells(seepage, ca_tag, tag, eps=0.1):
        """统计 ``ca_tag`` 属性值等于 ``tag``（在 ``eps`` 容差内）的 Cell 数量。

        C++: ``hf3_alg_count_cells`` → ``std::count_if``，判据
        ``|attr - tag| <= eps``。

        Args:
            seepage (Seepage): 渗流模型。
            ca_tag (int): Cell 上的分类属性 ID。
            tag (float): 目标值（float，因为有容差比较）。
            eps (float, optional): 容差。默认为 0.1。

        Returns:
            int: 命中的 Cell 数。

        Raises:
            RuntimeError: 内核报错（一般不会）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、``|attr - tag| <= eps`` 的判据与
        ``tag`` 是 float 的原因。"""
        return core.hf3_alg_count_cells(
            seepage.handle, ca_tag, tag, eps)

    core.use(None, 'hf3_alg_update_area_by_rc3',
             c_void_p, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_void_p)

    @staticmethod
    def update_area_by_rc3(
            seepage, ca_s, ca_x1, ca_y1, ca_z1, ca_x2, ca_y2,
            ca_z2, cell_ids=None):
        """按 ``rc3`` 参考坐标计算各 Cell 的缝面积。

        C++: ``hf3_alg_update_area_by_rc3``：对每个 Cell 取
        ``p0 = node.pos``、``p1`` / ``p2`` = 两组参考坐标属性，令
        ``area = |p0-p1| * |p0-p2| * 4``，写进 ``ca_s``。

        Args:
            seepage (Seepage): 渗流模型。
            ca_s (int): 输出的面积属性 ID（m²）。
            ca_x1 (int): 属性 ID：参考点 1 的 x。
            ca_y1 (int): 参考点 1 的 y。
            ca_z1 (int): 参考点 1 的 z。
            ca_x2 (int): 属性 ID：参考点 2 的 x。
            ca_y2 (int): 参考点 2 的 y。
            ca_z2 (int): 参考点 2 的 z。
            cell_ids (UintVector, optional): 只更新这些 Cell；``None`` → 更新**全部**。
                默认为 None。

        Raises:
            AssertionError: ``seepage`` 不是 ``Seepage``；``cell_ids`` 不是 ``UintVector``。
            RuntimeError: 六个属性 ID 有 ``>= 1000`` 的（C++ 断言）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、面积公式、``cell_ids=None`` 表示全部、
        以及属性 ID 的 ``< 1000`` 断言。"""
        assert isinstance(seepage, Seepage)
        if cell_ids is None:
            core.hf3_alg_update_area_by_rc3(
                seepage.handle,
                ca_s, ca_x1, ca_y1, ca_z1, ca_x2,
                ca_y2, ca_z2, 0)
        else:
            assert isinstance(cell_ids, UintVector)
            core.hf3_alg_update_area_by_rc3(
                seepage.handle,
                ca_s, ca_x1, ca_y1, ca_z1, ca_x2,
                ca_y2, ca_z2, cell_ids.handle)


class Sigma3:
    """三维诱导应力基本解（矩形单元 / 三角形单元）。

    C++ 对应：``zml::sigma3``（``zml/sigma3.h``），导出见
    ``zml/dll/exports/sigma3.h``（``sigma3_get1`` / ``sigma3_get2``）。

    两种单元形状对应两个重载：

    * 给 ``area``（标量）→ ``sigma3_get1``：把单元当成面积为 ``area`` 的点源；
    * 给 ``triangle``（三个点）→ ``sigma3_get2``：按三角形积分。

    ⚠️ 这是**三维**（``Tensor3`` / 3x3），与二维的 :class:`DDMSolution2` 无关。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）—— C++ 出处、两个重载的判据、
    点源 vs 三角形积分，以及与二维 DDM 的区别。"""
    core.use(None, 'sigma3_get1',
             c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double)

    core.use(None, 'sigma3_get2',
             c_void_p,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double, c_double,
             c_double, c_double)

    @staticmethod
    def get(pos, disp, G, mu, area=None, triangle=None, buffer=None):
        """返回三维诱导应力。

        C++: 给 ``area`` → ``sigma3_get1``（点源近似）；否则给 ``triangle`` →
        ``sigma3_get2``（三角形单元积分）。

        Args:
            pos (list): 观测点 ``[x, y, z]``（m）。
            disp (list): 位移间断 ``[Dx, Dy, Dz]``（m）。
            G (float): 剪切模量（Pa）。
            mu (float): 泊松比（无量纲）。
            area (float, optional): 单元面积（m²），走点源分支。默认为 None。
            triangle (list, optional): 三个顶点 ``[p0, p1, p2]``，每个是 ``[x, y, z]``
                （m），走三角形分支。默认为 None。
            buffer (Tensor3, optional): 复用的输出张量；不是 ``Tensor3`` 就新建。
                默认为 None。

        Returns:
            Tensor3: 三维应力张量（3x3，Pa）。

        Raises:
            AssertionError: ``area is None`` 且 ``triangle is None``。

        Notes:
            * ``area`` 与 ``triangle`` 同时给时**只认 ``area``**（有 ``if`` 分支在先）。
            * 返回的是 ``Tensor3``（``zmlx.exts.Tensor3``），不是二维的 ``Tensor2``。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises、单位、两个分支的优先级，
        以及返回的是 ``Tensor3``。"""
        if not isinstance(buffer, Tensor3):
            buffer = Tensor3()
        if area is not None:
            core.sigma3_get1(buffer.handle, pos[0], pos[1], pos[2], disp[0],
                             disp[1], disp[2], area, G, mu)
            return buffer
        else:
            assert triangle is not None
            p0, p1, p2 = triangle
            x0, y0, z0 = p0
            x1, y1, z1 = p1
            x2, y2, z2 = p2
            core.sigma3_get2(buffer.handle, pos[0], pos[1], pos[2],
                             x0, y0, z0,
                             x1, y1, z1,
                             x2, y2, z2,
                             disp[0], disp[1], disp[2],
                             G, mu)
            return buffer


def get_fn2(network=None, seepage=None, ca_c=None, fa_id=None, fa_c=None):
    """整理成绘图用的「裂缝位置 / 缝宽 / 颜色」三组列表。

    颜色取值优先级（原文档写的就是这个顺序）：

    1. 裂缝自己的 ``fa_c`` 属性；
    2. 否则用 ``fa_id`` 找到对应 Cell，读它的 ``ca_c`` 属性；
    3. 都拿不到就退化成缝宽 ``-dn``。

    Args:
        network (FractureNetwork2, optional): 裂缝网络；``None`` 则返回三个空列表。
            默认为 None。
        seepage (Seepage, optional): 渗流模型（第 2 级颜色来源要用）。默认为 None。
        ca_c (int, optional): Cell 上的颜色属性 ID。默认为 None。
        fa_id (int, optional): 裂缝上存「我的 Cell 号」的属性 ID。默认为 None。
        fa_c (int, optional): 裂缝上的颜色属性 ID。默认为 None。

    Returns:
        tuple: ``(pos, w, c)`` 三个 list：

            * ``pos``：每条裂缝的 ``[x0, y0, x1, y1]``（m）；
            * ``w``：缝宽 ``-dn``（m）；
            * ``c``：颜色（属性值，或退化后的缝宽）。

    Raises:
        RuntimeError: ``fa_id`` 属性缺失导致 ``round(None)`` 失败，
            或内核读取属性时出错。

    Modified by DeepSeek, 2026-11-20: 补三级颜色优先级、``None`` 时的空列表、返回结构、
    单位与 Raises。"""
    pos = []
    w = []
    c = []
    if network is not None:
        for fracture in network.get_fractures():
            pos.append(fracture.pos)
            w.append(-fracture.dn)
            if fa_c is not None:
                tmp = fracture.get_attr(index=fa_c)
                if tmp is not None:
                    c.append(tmp)
                    continue
            if ca_c is not None and seepage is not None and fa_id is not None:
                cell_id = round(fracture.get_attr(fa_id))
                if cell_id < seepage.cell_number:
                    tmp = seepage.get_cell(cell_id).get_attr(ca_c)
                    if tmp is not None:
                        c.append(tmp)
                        continue
            c.append(-fracture.dn)
    return pos, w, c


if __name__ == '__main__':
    print(core.time_compile)
