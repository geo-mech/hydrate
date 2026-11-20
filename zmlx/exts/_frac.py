"""裂缝/水力压裂的内核绑定（``zml.dll``：``zml::frac`` / ``zml::ddm_sol2`` / ``zml::dfn2d`` / ``zml::lattice``）。

本模块是 :mod:`zmlx.exts` 的**私有**实现模块：所有类都在导入期用 ``core.use(...)``
把 ``zml.dll``（Linux 下 ``zml.so``）里的 C 导出登记成方法，自身不含算法。
公开名字由 :mod:`zmlx.exts`（以及 ``zmlx`` 顶层）再导出，请优先写
``from zmlx.exts import FractureNetwork``。

C++ 出处（只读内核 ``zml/``）：

============================  ====================================  ==============================
Python 类                     C++ 类型 / 头文件                      DLL 导出头
============================  ====================================  ==============================
:class:`Dfn2`                 ``zml::dfn2d_ty``  ``zml/dfn2d.h``       ``dll/exports/dfn2d.h``
:class:`Lattice3`             ``zml::lattice_ty<std::vector<
                              std::size_t>, 3>``
                              ``zml/lattice.h``(＋``grid.h``)       ``dll/exports/lat3.h``
:class:`DDMSolution2`         ``zml::ddm_sol2_ty``                  ``dll/exports/ddm_sol2.h``
                              ``zml/ddm_sol2.h``
:class:`FractureNetwork`      ``zml::frac::network_ty``
                              ``= pnw::data_ty<node_ty, bond_ty>``
                              ``zml/frac/network.h``                ``dll/exports/frac_nt.h``
                                                                    ``frac_nd.h`` / ``frac_bd.h``
:class:`InfMatrix`            ``std::vector<std::vector<
                              zml::frac::inf_coeff_ty>>``
                              ``zml/frac/inf_matrix.h``             ``dll/exports/frac_mat.h``
:class:`FracAlg`              ``zml::frac::update_topology`` 等
                              ``zml/frac/update_topology.h``        ``dll/exports/frac_alg.h``
============================  ====================================  ==============================

几何 / 拓扑模型
    全部是**二维**平面模型，坐标单位 m：

    * :class:`Dfn2` —— 纯「线段集合」：只有一个矩形范围
      (``xmin, ymin, xmax, ymax``) 和一组 ``segment2_ty``，**没有**顶点共享、
      没有连通性（C++ ``zml::dfn2d_ty``）。
    * :class:`FractureNetwork` —— 真正的离散裂缝网络（DFN）：图的**节点**
      （C++ ``zml::frac::node_ty``，只有位置 + 属性）和**边**
      （C++ ``zml::frac::bond_ty`` ＝ 一条裂缝单元 / 线段，带
      ``ds`` / ``dn`` / ``h`` / ``fric`` / ``p0`` / ``k`` / 属性表 / 流体映射）。
      ⚠️ 名字是错位的：Python 的 ``Vertex`` 对应 C++ 的 **node**，
      Python 的 ``Fracture`` 对应 C++ 的 **bond**（所以「裂缝」在网络里是一条边）。
    * :class:`DDMSolution2` —— **DDM**（displacement discontinuity method，
      位移间断法）的二维基本解（Crouch 1983），外加 Wu & Olson (2014) 的
      有限裂缝高度三维修正 ``1 - d**beta / (d**2 + (h/alpha)**2)**(beta/2)``。
      ⚠️ 本模块**没有** ``DDFM``（仓库里也没有该实现），别按名字类推。
    * :class:`InfMatrix` —— DDM 的影响系数矩阵：每条裂缝受哪些裂缝的 ``ds``/``dn``
      影响（**稀疏**，不是稠密矩阵）。
    * :class:`Lattice3` —— 通用三维桶（网格 + ``vector<size_t>``），做空间哈希用；
      它只是恰好放在本模块（``zmlx.exts.dsmc`` / ``zmlx.exts.heavy_oil`` 在用），
      **不是**裂缝数据结构。

单位
    m（坐标、裂缝长度、缝高 ``h``、位移间断 ``ds`` / ``dn``）、Pa（应力、剪切模量
    ``G``）。断裂韧性 ``KIC`` 必须与 C++ ``zml::frac::get_sif`` 的量纲一致
    —— 该式由 ``G``[Pa]、``v``[m]、``r``[m] 推得，量纲是 Pa·√m；⚠️ 源码没有显式
    标注 KIC 的单位，这一条是**按公式推得**的。

索引规则
    * 顶点 / 裂缝索引都是 ``size_t``，**从 0 开始**。越界或负数交给
      :func:`zmlx.exts._utils.get_index`：``None`` 或越界返回 ``None``，
      负数按 Python 习惯从尾部数（``-1`` 是最后一个）。
    * 自定义属性 ID 同样是 ``size_t``，必须 ``< ZML_ATTR_NMAX``（= 1000），
      超出的写入被内核**静默忽略**（``zml/attr.h``）。未设置的属性读到
      ``ZML_ATTR_INF``（= ``1.0e200``）；写入 ``1.0e200`` 等价于**删除**该属性
      （C++ ``has_attr`` 的判据是 ``value * 2 < 1.0e200``）。
    * 本模块的包装额外用 ``IDX_INF``（= ``2147483647``）表示「不指定这个属性」
      （例如 :meth:`FractureNetwork.update_disp` 的 ``fa_yy`` / ``fa_xy``）；
      该 ID 必然 ``>= ZML_ATTR_NMAX``，所以内核一定读不到、也就当作「属性不存在」。

数据所有权
    Python 侧只持有一个 ``c_void_p``（见 :class:`zmlx.exts._utils.HasHandle`），
    数据全在 C++ 侧。两条容易踩的：

    * :class:`FractureNetwork.Vertex` / :class:`FractureNetwork.Fracture` 的
      ``handle`` 是 ``frac_nt_get_nd`` / ``frac_nt_get_bd`` 直接返回的
      **容器内部元素指针**（``pnw::data_ty`` 里是 ``std::vector``），**不拥有**
      内存。网络结构一变（``add_vertex`` / ``add_fracture`` / ``clear`` /
      ``load`` / ``from_fmap``）这些对象和它们缓存的 ``index`` 都可能失效，
      请等结构稳定后再取。
    * 用 ``handle=...`` 构造出来的对象**不会**释放该句柄 —— ``HasHandle`` 只在
      由它自己 ``create`` 时才登记释放函数。生命周期归创建者。

线程安全
    内核内部大量用 ``parallel_for``（``create_vvic``、``update_disp``、
    ``get_induced`` 等），但 Python 侧**没有任何锁**：同一个 handle 不要跨线程
    并发调用；「先读 ``fracture_n`` 再按下标遍历」也不保证期间结构不变。

实验性 / 弃用
    * :class:`FracAlg` 的 ``update_disp`` / ``add_frac`` / ``extend_tip`` /
      ``get_induced`` 已弃用（调用即发 ``DeprecationWarning``，文案写
      「2026-2-11 之后移除」），请直接调用 :class:`FractureNetwork` 的同名方法；
      该类的 ``update_topology`` 仍是正式入口。
    * ``FractureData.flu`` 已弃用，请用 ``FractureData.flu_expr``。
    * 序列化统一走 ``zml::archive``：按**扩展名**（最后一个 ``.`` 之后、转小写后
      含 ``txt`` / ``text`` → 文本，含 ``xml`` → XML，其余（含无扩展名）→ 二进制）选
      格式；**二进制格式在 Windows 与 Linux 之间不能互读**（见 ``zml/archive.h``）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 逐类标注 C++ 出处
（``zml/frac/*.h``、``zml/dfn2d.h``、``zml/ddm_sol2.h``、``zml/lattice.h`` 与
``zml/dll/exports/{dfn2d,lat3,ddm_sol2,frac_nt,frac_nd,frac_bd,frac_mat,frac_alg}.h``）、
几何/拓扑模型（DFN、DDM 与「没有 DDFM」）、单位、索引与属性 ID 规则、句柄所有权与
失效条件、线程安全边界、弃用状态与序列化格式规则。"""

from zmlx.system import warn
from ctypes import c_double, c_void_p, c_size_t, c_bool, c_char_p
from typing import Optional, Iterable, Tuple, List, Union

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._lexpr import LinearExpr
from zmlx.exts._seepage import Seepage
from zmlx.exts._tensor import Tensor2
from zmlx.exts._utils import (
    HasHandle, Iterator, Object, get_distance, get_index, IDX_INF, is_array, log, make_parent, check_ipath
)
from zmlx.exts._vec import Vector


class Dfn2(HasHandle):
    """用于生成二维的离散裂缝网络（DFN）。

    C++ 对应：``zml::dfn2d_ty``（``zml/dfn2d.h``），导出见
    ``zml/dll/exports/dfn2d.h``（``new_dfn2d`` / ``del_dfn2d`` / ``dfn2d_*``）。

    模型：只有**一个矩形范围**和一组**线段**（``segment2_ty``），**没有**顶点共享、
    没有连通性。要参与 DDM 计算、要能按顶点遍历，请用
    :class:`FractureNetwork`（那边才是图结构）。

    单位：m。面积取当前 :attr:`range` 的矩形面积，所以 :attr:`p21` 的单位是
    m/m²（= 裂缝总长度 / 矩形面积）。

    数据所有权：Python 侧只持 handle；``self.range`` / ``add_frac`` /
    ``get_fractures`` 都是直接读写内核里的那一个对象。

    线程安全：无锁。同一对象不要跨线程并发改。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、模型边界（无拓扑）、单位与
    p21 的面积口径。"""
    core.use(c_void_p, 'new_dfn2d')
    core.use(None, 'del_dfn2d', c_void_p)

    def __init__(self, path=None, handle=None):
        """初始化 Dfn2 对象（空网络，范围取 C++ 默认值）。

        C++ ``dfn2d_ty`` 的构造函数默认范围是 ``(-1, -1, 1, 1)``，所以新建出来的对象
        :attr:`range` 就是 ``[-1.0, -1.0, 1.0, 1.0]``（不是空范围）。

        Args:
            path (str, optional): 序列化文件的路径；给了就先 :meth:`load`。
                只在 ``handle is None`` 时生效。默认为 None。
            handle (c_void_p, optional): 既有对象的句柄（Python 不接管其生命周期）。
                给了就**忽略** ``path``。默认为 None。

        Modified by DeepSeek, 2026-11-20: 补默认范围、``handle`` 与 ``path`` 的优先级。"""
        super().__init__(handle, core.new_dfn2d, core.del_dfn2d)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'dfn2d_save',
             c_void_p, c_char_p)

    def save(self, path):
        """序列化保存。

        按**扩展名**选格式（``zml/archive.h::get_format``：只取最后一个 ``.`` 之后、
        转小写，含 ``txt`` / ``text`` → 文本，含 ``xml`` → XML，其余（含无扩展名）→
        二进制）。C++: ``dfn2d_save`` → ``zml::archive::write(path, *p_self)``。

        Args:
            path (str): 保存文件的路径。父目录会被自动创建（``make_parent``）。
                ⚠️ 不是 ``str`` 时**静默不做任何事**（不报错）。

        Notes:
            * 二进制格式在 Windows 与 Linux 之间不能互读；需要跨平台请用 ``.txt`` / ``.xml``。
            * 文本格式「基本不可读」，这是 boost text archive，不是给人看的表格。

        Modified by DeepSeek, 2026-11-20: 补格式判定规则、C++ 出处、非 str 静默与跨平台注意。"""
        if isinstance(path, str):
            make_parent(path)
            core.dfn2d_save(self.handle, make_c_char_p(path))

    core.use(None, 'dfn2d_load',
             c_void_p, c_char_p)

    def load(self, path):
        """读取序列化文件（格式按扩展名推断，见 :meth:`save`）。

        C++: ``dfn2d_load`` → ``zml::archive::read(path, *p_self)``。

        Args:
            path (str): 要读取的文件路径。
                ⚠️ 不是 ``str`` 时静默不做任何事。

        Raises:
            AssertionError: 文件不存在（:func:`zmlx.exts._utils.check_ipath` 的前置检查）。
            RuntimeError: 内核读取失败（扩展名与实际内容不匹配、版本不兼容等）——
                所有 ``core.*`` 调用都是经 ``DllCore.run`` 包装的，内核报错会转成
                ``RuntimeError``。

        Notes:
            读取会**替换**当前对象里的内容（C++ 直接读进 ``*p_self``）。

        Modified by DeepSeek, 2026-11-20: 补 Raises（含 check_ipath 与内核错误）与「覆盖」语义。"""
        if isinstance(path, str):
            check_ipath(path, self)
            core.dfn2d_load(self.handle, make_c_char_p(path))

    core.use(None, 'dfn2d_set_range',
             c_void_p, c_double, c_double, c_double,
             c_double)
    core.use(c_double, 'dfn2d_get_range',
             c_void_p, c_size_t)

    @property
    def range(self):
        """位置的范围（一个矩形区域）。

        Args:
            无。

        Returns:
            list: 四个浮点数 ``[xmin, ymin, xmax, ymax]``，单位 m。
                C++ 侧分两段存：``dfn2d_get_range(i)`` 的 ``i < 2`` 走 ``get_lrange()``，
                否则走 ``get_rrange()``。

        Modified by DeepSeek, 2026-11-20: 补单位与 C++ 取值方式。"""
        return [core.dfn2d_get_range(self.handle, i) for i in range(4)]

    @range.setter
    def range(self, value):
        """设置位置的范围（一个矩形区域）。

        Args:
            value (list): 四个浮点数 ``[xmin, ymin, xmax, ymax]``，单位 m。
                必须满足 ``xmin < xmax`` 且 ``ymin < ymax``（C++ ``set_range`` 里
                ``ZML_VERIFY``）。

        Raises:
            AssertionError: ``len(value) != 4``（Python 侧）。
            RuntimeError: 不满足 ``x0 < x1 && y0 < y1``（内核 ``ZML_VERIFY`` 失败）。

        Modified by DeepSeek, 2026-11-20: 补内核侧的 ``x0 < x1 && y0 < y1`` 约束与
        对应的 RuntimeError。"""
        assert len(
            value) == 4, f'The format of pos range is [xmin, ymin, xmax, ymax]'
        core.dfn2d_set_range(self.handle, *value)

    core.use(c_bool, 'dfn2d_add_frac',
             c_void_p, c_double, c_double, c_double,
             c_double, c_double)
    core.use(None, 'dfn2d_randomly_add_frac',
             c_void_p, c_void_p, c_void_p,
             c_double, c_double)

    def add_frac(self, x0=None, y0=None, x1=None, y1=None, angles=None,
                 lengths=None, p21=None, l_min=None):
        """添加一条裂缝，或者按密度随机添加一组裂缝。

        二选一（看有没有给 ``x0, y0, x1, y1``）：

        1. **给坐标** → C++ ``dfn2d_add_frac`` → ``dfn2d_ty::add_frac(x0,y0,x1,y1,lMin)``：

           - 先把线段**裁到** :attr:`range` 之内（``get_part_in_range``）；裁完长度
             ``<= 1e-10`` 直接失败；
           - 再和已有裂缝查重（``near_frac_exists`` / ``close_to_each_other``）：
             只在「**近平行**」（方向夹角余弦 ``>= 0.9``）且某个端点到对方的距离
             ``<= l_min`` 时才拒绝；
           - ⚠️ ``l_min`` 默认是 ``-1.0``，而距离恒 ``>= 0``，所以**默认不做这条查重**
             （裁剪与长度检查照做）。想开查重请给一个正的 ``l_min``。

        2. **不给坐标**（走 ``angles`` / ``lengths`` / ``p21``）→
           C++ ``dfn2d_randomly_add_frac`` → ``dfn2d_ty::add_frac(get_angle, get_length,
           p21, lMin)``：按 ``p21`` 反复随机投点，直到裂缝总长度 / 面积 ``>= p21``：

           - ``p21`` 是**目标**面密度（m/m²），不是增量 —— C++ 内部先做
             ``p21 += get_p21()`` 再加上已有密度；
           - ``angles`` 的单位是**弧度**（内核直接 ``cos/sin``），``lengths`` 单位 m，
             每次从里面随机取一个（``rand_elements_ty``）；
           - ``l_min <= 0`` 时内核改用 ``range 对角线 * 0.01``；
           - ⚠️ 内核有两条提前退出：最近 1000 次里成功率 ``< 1%``，或者已经达到目标。
             所以**不保证**真的加到 ``p21``。

        Args:
            x0 (float, optional): 裂缝起点 x 坐标，单位 m。默认为 None。
            y0 (float, optional): 裂缝起点 y 坐标，单位 m。默认为 None。
            x1 (float, optional): 裂缝终点 x 坐标，单位 m。默认为 None。
            y1 (float, optional): 裂缝终点 y 坐标，单位 m。默认为 None。
            angles (list or Vector, optional): 角度取样表（**弧度**），仅随机分支用。
                不是 ``Vector`` 时会先包成 ``Vector``。默认为 None。
            lengths (list or Vector, optional): 长度取样表（m），仅随机分支用。
                默认为 None。
            p21 (float, optional): 目标面密度（m/m²），仅随机分支用。默认为 None。
            l_min (float, optional): 与已有裂缝的最小允许距离（m）；
                ``None`` → ``-1.0``（= 关掉近距查重）。默认为 None。

        Returns:
            bool or None: 走坐标分支时返回内核的 ``bool``（真的加进去了才为 True）；
            走随机分支时返回 None（内核那条重载不返回结果）。

        Raises:
            AssertionError: 既没给齐 ``x0..y1``，又缺 ``angles`` / ``lengths`` / ``p21``。

        Modified by DeepSeek, 2026-11-20: 补两个分支各自的 C++ 语义 —— 裁剪/查重规则、
        ``l_min=-1`` 等于关闭查重、``p21`` 是目标密度且角度用弧度、内核可能提前退出、
        以及两个分支的返回值差异。"""
        if l_min is None:
            l_min = -1.0
        if (x0 is not None and y0 is not None and x1 is not None
                and y1 is not None):
            return core.dfn2d_add_frac(
                self.handle, x0, y0, x1, y1, l_min)
        else:
            assert (angles is not None and lengths is not None
                    and p21 is not None)
            if not isinstance(angles, Vector):
                angles = Vector(value=angles)
            if not isinstance(lengths, Vector):
                lengths = Vector(value=lengths)
            core.dfn2d_randomly_add_frac(
                self.handle, angles.handle, lengths.handle, p21, l_min)
            return None

    core.use(c_size_t, 'dfn2d_get_fracture_number',
             c_void_p)

    @property
    def fracture_n(self):
        """当前体系中已经存在的裂缝（线段）数量。

        Returns:
            int: 裂缝数量（C++ ``dfn2d_get_fracture_number`` → ``get_fracture_number()``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处。"""
        return core.dfn2d_get_fracture_number(self.handle)

    core.use(c_double, 'dfn2d_get_fracture_pos',
             c_void_p, c_size_t, c_size_t)

    def get_fracture(self, index):
        """返回第 ``index`` 条裂缝的位置。

        Args:
            index (int): 裂缝索引（从 0 开始；负数按 Python 习惯从尾部数）。
                越界由 :func:`zmlx.exts._utils.get_index` 转成 None。

        Returns:
            list or None: ``[x0, y0, x1, y1]``（单位 m）；
                索引无效（或为 None）时返回 None。

        Notes:
            内核 ``dfn2d_get_fracture_pos`` 取的是 ``segment2_ty`` 的
            ``first``(0,1) / ``second``(2,3)。

        Modified by DeepSeek, 2026-11-20: 补索引规则、单位与 C++ 出处。"""
        index = get_index(index, self.fracture_n)
        if index is not None:
            return [core.dfn2d_get_fracture_pos(self.handle, index, i) for i in
                    range(4)]
        else:
            return None

    def get_fractures(self):
        """返回所有裂缝的位置（按索引顺序）。

        Returns:
            list: 长度为 :attr:`fracture_n` 的列表，每个元素是 ``[x0, y0, x1, y1]``
                （单位 m）。

        Notes:
            Python 侧是逐个 ``get_fracture`` 拼出来的，会做 ``fracture_n`` 次内核调用；
            只要位置的话也可以直接 :meth:`print_file` 落盘。

        Modified by DeepSeek, 2026-11-20: 补返回结构、单位与实现代价。"""
        return [self.get_fracture(index) for index in range(self.fracture_n)]

    core.use(c_double, 'dfn2d_get_p21', c_void_p)

    @property
    def p21(self):
        """当前的裂缝面密度。

        定义（C++ ``dfn2d_ty::get_p21``）：所有裂缝长度之和 / 当前 :attr:`range` 的
        矩形面积，单位 **m/m²**。

        Returns:
            float: 面密度（m/m²）。

        Raises:
            RuntimeError: ``range`` 面积为 0（内核 ``ZML_VERIFY(area > 0)``）。

        Modified by DeepSeek, 2026-11-20: 补定义式、单位与面积为 0 时的内核错误。"""
        return core.dfn2d_get_p21(self.handle)

    def print_file(self, path):
        """将所有裂缝打印到一个文本文件（每行一条）。

        输出格式：每行依次是 x0 / y0 / x1 / y1 四个数，用制表符（tab）分隔，
        共 4 列、单位 m，末尾换行；不带表头。

        Args:
            path (str): 输出文件路径。**不会**自动创建父目录，也不检查是否覆盖。

        Notes:
            ⚠️ 这不是内核 ``dfn2d_ty::print`` 的格式：C++ 版用 ``operator<<`` 打两个
            ``array2_ty``（每个分量后面跟一个空格），**两边不能互换**。要把结果喂回
            内核，请用 ``save``/``load``。

        Modified by DeepSeek, 2026-11-20: 补输出格式细节，并指出与 C++ ``print`` 不兼容。"""
        with open(path, 'w') as file:
            for i in range(self.fracture_n):
                p = self.get_fracture(i)
                if p is not None:
                    file.write(f'{p[0]}\t{p[1]}\t{p[2]}\t{p[3]}\n')


class Lattice3(HasHandle):
    """用以临时存放数据序号的格子（通用三维空间哈希桶）。

    C++ 对应：``zml::lattice_ty<std::vector<std::size_t>, 3>``＝
    ``grid_ty<3>``（坐标 → 格子索引）＋ ``matrix_ty<std::vector<std::size_t>, 3>``
    （每个格子一个序号列表）。头文件 ``zml/lattice.h``（＋ ``zml/grid.h``、
    ``zml/create_lattice.h``），导出见 ``zml/dll/exports/lat3.h``。

    用法：``create(box, shape)`` 建网格 → ``add_point(pos, index)`` 把序号塞进格子 →
    需要时按格子取（本层只提供 ``get_center`` / ``random_shuffle``，取桶内容靠
    ``zmlx.exts.dsmc`` 之类的调用方）。

    单位：与坐标一致（m）。

    ⚠️ 它不是裂缝数据结构，只是恰好放在本模块；``zmlx.exts.dsmc`` 与
    ``zmlx.exts.heavy_oil`` 在用它。

    线程安全：无锁。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处（lattice/grid/create_lattice）、
    容器构成、用途与「不是裂缝结构」的定位。"""
    core.use(c_void_p, 'new_lat3')
    core.use(None, 'del_lat3', c_void_p)

    def __init__(self, box=None, shape=None, handle: Optional[c_void_p] = None):
        """初始化 Lattice3 对象。

        Args:
            box (list, optional): 三维范围 ``[x0, y0, z0, x1, y1, z1]``，单位 m。
                默认为 None。
            shape (list or float, optional): 单个格子的目标尺寸（m）。给 float 表示
                三个方向相同；给列表/元组则长度必须为 3。默认为 None。
            handle (c_void_p, optional): 既有对象的句柄（Python 不接管其生命周期）。
                默认为 None。

        Notes:
            只有 ``box`` 与 ``shape`` **都**给了才会调 :meth:`create`；
            否则得到一个空对象（``size`` 三维都是 0，``box`` 退化为 ``[0,0,0,0,0,0]``）。

        Modified by DeepSeek, 2026-11-20: 补单位、float/list 两种 shape 的分支与
        「都不给就留空」的行为。"""
        super().__init__(handle, core.new_lat3, core.del_lat3)
        if handle is None:
            if box is not None and shape is not None:
                self.create(box, shape)

    def __repr__(self) -> str:
        """返回对象的字符串表示。

        Returns:
            str: ``Lattice3(box=..., shape=..., size=...)``。

        Notes:
            会分别触发 ``box`` / ``shape`` / ``size`` 三次内核读取，别在热点循环里
            拿它当日志用。

        Modified by DeepSeek, 2026-11-20: 补返回格式与副作用（三次内核调用）。"""
        return f'{type(self).__name__}(box={self.box}, shape={self.shape}, size={self.size})'

    core.use(None, 'lat3_save', c_void_p, c_char_p)

    def save(self, path: str):
        """序列化保存（含网格与每个格子的序号列表）。

        格式按扩展名推断，规则同 :meth:`Dfn2.save`
        （``zml/archive.h::get_format``：``txt``/``text`` → 文本，``xml`` → XML，
        其余 → 二进制）。C++: ``lat3_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径；父目录会自动创建。不是 ``str`` 时静默不做。

        Modified by DeepSeek, 2026-11-20: 补格式规则、C++ 出处与非 str 静默。"""
        if isinstance(path, str):
            make_parent(path)
            core.lat3_save(self.handle, make_c_char_p(path))

    core.use(None, 'lat3_load', c_void_p, c_char_p)

    def load(self, path: str):
        """读取序列化文件（格式按扩展名推断，见 :meth:`save`）。

        Args:
            path (str): 文件路径。不是 ``str`` 时静默不做。

        Raises:
            AssertionError: 文件不存在（``check_ipath``）。
            RuntimeError: 内核读取失败。

        Modified by DeepSeek, 2026-11-20: 补 Raises 与 C++ 出处（``lat3_load``）。"""
        if isinstance(path, str):
            check_ipath(path, self)
            core.lat3_load(self.handle, make_c_char_p(path))

    core.use(c_double, 'lat3_lrange', c_void_p, c_size_t)

    @property
    def box(self) -> List[float]:
        """数据在三维空间内的范围，格式为 ``[x0, y0, z0, x1, y1, z1]``（单位 m）。

        其中 ``x0`` 是 x 的最小值、``x1`` 是最大值，y / z 同理。

        Returns:
            list: 六个浮点数。

        Notes:
            * 左边界直接读内核 ``lat3_lrange``（= ``grid.corner(idim)``）；
              右边界是 Python 侧算的 ``lrange + shape * size``（不是内核直接给的
              ``rrange``）。
            * :meth:`create` 会按 ``lround`` 重算 ``shape``，于是 ``lrange + shape*size``
              正好回到传进去的右边界（只差浮点误差）。
            * 未 :meth:`create` 且未 :meth:`load` 时三维 ``size`` 都是 0，
              返回 ``[0, 0, 0, 0, 0, 0]``。

        Modified by DeepSeek, 2026-11-20: 补左/右边界各自的来源、与 create 重算 shape 的
        关系，以及未初始化时的退化值。"""
        lr = [core.lat3_lrange(self.handle, i) for i in range(3)]
        sh = self.shape
        sz = self.size
        rr = [lr[i] + sh[i] * sz[i] for i in range(3)]
        return lr + rr

    core.use(c_double, 'lat3_shape', c_void_p, c_size_t)

    @property
    def shape(self) -> List[float]:
        """每个格子在三个维度上的尺寸（单位 m）。

        Returns:
            list: 三个浮点数。

        Notes:
            ⚠️ 这是**重算后**的尺寸，不一定等于 :meth:`create` 传进来的 ``shape``：
            ``create_lattice`` 先把 ``(right - left) / shape`` 四舍五入成格子数
            （且每维至少 1），再令 ``shape = (right - left) / 格子数``。

        Modified by DeepSeek, 2026-11-20: 补「重算后」的语义与 C++ 出处
        （``zml/create_lattice.h``）。"""
        return [core.lat3_shape(self.handle, i) for i in range(3)]

    core.use(c_size_t, 'lat3_size', c_void_p, c_size_t)

    @property
    def size(self) -> List[int]:
        """三维维度上格子的数量。

        Returns:
            list: 三个整数（C++ ``lat3_size`` → ``matrix().size(idim)``）。

        Notes:
            * :meth:`create` 之后每维**至少为 1**（``create_lattice`` 里
              ``max(1, lround(...))``）。
            * 还没 :meth:`create`（且没 :meth:`load`）时**三维都是 0** —— 原文档写的
              「至少为1」只对建好网格之后成立。

        Modified by DeepSeek, 2026-11-20: 纠正「至少为 1」的适用范围（仅 create 之后），
        并补 C++ 出处。"""
        return [core.lat3_size(self.handle, i) for i in range(3)]

    core.use(c_double, 'lat3_get_center', c_void_p, c_size_t, c_size_t)
    core.use(None, 'lat3_get_centers', c_void_p, c_void_p, c_void_p, c_void_p)

    def get_center(self, index=None, x=None, y=None, z=None):
        """返回格子的中心点。

        两种用法（看 ``index``）：

        * 给 ``index``（三个整数）→ 返回**一个**格子的中心 ``[x, y, z]``（单位 m）。
        * 不给 ``index`` → 遍历**所有**格子，把中心分别写进 ``x`` / ``y`` / ``z``
          三个 ``Vector``，再返回这三个 ``Vector``。

        Args:
            index (list, optional): 三个整数的格子索引。默认为 None。
            x (Vector, optional): 接收 x 坐标的向量；不是 ``Vector`` 时会**新建**一个
                （此时调用方拿不到结果，结果只在你传入的那个对象里）。
                默认为 None。
            y (Vector, optional): 同上。默认为 None。
            z (Vector, optional): 同上。默认为 None。

        Returns:
            list or tuple: 给了 ``index`` → ``[x, y, z]``；
            否则 → ``(x, y, z)`` 三个 ``Vector``（长度 = 格子总数）。

        Raises:
            AssertionError: ``index`` 不是长度 3 的序列。

        Notes:
            * 遍历顺序**不是** ``(i, j, k)`` 字典序：C++ 用 ``matrix().get_index(idx)``
              把第 ``idx`` 个线性元素翻回三维下标，所以顺序跟 ``matrix_ty`` 的存储顺序
              一致（见 ``zml/dll/exports/lat3.h::lat3_get_centers``）。
            * 想拿到结果必须自己传 ``Vector``。

        Modified by DeepSeek, 2026-11-20: 补两种用法、单位、返回结构、遍历顺序与「必须自备
        Vector」的要求。"""
        if index is not None:
            assert len(index) == 3
            return [core.lat3_get_center(self.handle, index[i], i) for i in range(3)]
        else:
            if not isinstance(x, Vector):
                x = Vector()
            if not isinstance(y, Vector):
                y = Vector()
            if not isinstance(z, Vector):
                z = Vector()
            core.lat3_get_centers(self.handle, x.handle, y.handle, z.handle)
            return x, y, z

    core.use(None, 'lat3_create',
             c_void_p, c_double, c_double, c_double, c_double, c_double, c_double,
             c_double, c_double, c_double)

    def create(self, box: List[float], shape: Union[List[float], Tuple[float], float]):
        """创建网格（会清掉原有内容）。

        C++: ``lat3_create`` → ``zml::lattice_ty::create`` →
        ``zml::create_lattice``（``zml/create_lattice.h``）：

        1. 每维若 ``left > right`` 会**自动交换**；
        2. 要求 ``shape > 1e-100``、``right - left > 1e-100``、
           且 ``right - left <= shape * 1e6``（否则内核报错）；
        3. 格子数 ``n = max(1, lround((right - left) / shape))``；
        4. ``shape`` 被重写成 ``(right - left) / n`` —— 区域**恰好**等于给定范围。

        Args:
            box (list): 六个浮点数 ``[x0, y0, z0, x1, y1, z1]``，单位 m。
            shape (list or tuple or float): 单个格子的目标尺寸（m）。float 表示三维相同；
                列表/元组长度必须为 3。

        Raises:
            AssertionError: ``len(box) != 6``，或 ``shape`` 是序列但长度不为 3。
            RuntimeError: 上面第 2 条的任一内核 ``ZML_VERIFY`` 不满足
                （典型：范围相对 ``shape`` 太大 / ``shape`` 为 0）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、四步内部逻辑（交换边界、格子数至少 1、
        shape 被重算）与内核侧的前置条件。"""
        assert len(box) == 6, f'box size must be 6, but box = {box}'
        if not is_array(shape):
            core.lat3_create(self.handle, *box, shape, shape, shape)
        else:
            assert len(shape) == 3, f'shape size must be 3, but shape = {shape}'
            jx = shape[0]
            jy = shape[1]
            jz = shape[2]
            core.lat3_create(self.handle, *box, jx, jy, jz)

    core.use(None, 'lat3_random_shuffle', c_void_p)

    def random_shuffle(self):
        """随机更新每个格子内部数据的顺序（随机洗牌）。

        C++: ``lat3_random_shuffle`` —— 对每个格子里的 ``vector<size_t>`` 各做一次
        ``std::shuffle``，随机源是 ``std::random_device`` + ``mt19937``。

        Notes:
            * 只打乱**桶内**顺序，不改变点落在哪个桶。
            * 随机源每次调用都新建，**不可复现**（不受 ``zmlx.exts.set_srand`` 影响）。
            * 跨平台/跨机器结果必然不同。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、只打乱桶内顺序、随机源不可复现
        （与 set_srand 无关）。"""
        core.lat3_random_shuffle(self.handle)

    core.use(None, 'lat3_add_point',
             c_void_p, c_double, c_double, c_double, c_size_t)

    def add_point(self, pos, index):
        """把「位置在 pos、序号为 index」的对象放进对应的格子。

        C++: ``lat3_add_point`` → ``matrix().at(grid.get_ind(pos)).push_back(idx)``。

        Args:
            pos (list): 三个浮点数（单位 m），对象的位置。
            index (int): 要记录的序号（本身可以是任意 ``size_t``，这里不当索引用）。

        Raises:
            AssertionError: ``len(pos) != 3``。

        Notes:
            * **不查重**：同一个 index 可以塞进同一个格子多次。
            * 位置落在 grid 之外时**静默忽略**（C++ 先 ``matrix().exists(ind3)``），
              不会报错也不会自动扩边。

        Modified by DeepSeek, 2026-11-20: 补不查重、越界静默忽略（C++ ``exists`` 判据）。"""
        assert len(pos) == 3, f'pos = {pos}'
        core.lat3_add_point(self.handle, pos[0], pos[1], pos[2], index)


class DDMSolution2(HasHandle):
    """二维 DDM 的基本解：计算裂缝单元在任意位置诱导的应力。

    C++ 对应：``zml::ddm_sol2_ty``（``zml/ddm_sol2.h``，注释写
    "The basic solutions of DDM from Crouch 1983"），导出见
    ``zml/dll/exports/ddm_sol2.h``。

    物理模型：位移间断法（displacement discontinuity method）。一个裂缝单元是一条
    线段，用剪切间断 ``ds``、法向间断 ``dn``（单位 m）和缝高 ``h`` 描述；它引起的
    应力再由 Wu & Olson (2014) 的有限高度三维修正缩放：

        ``correction3d(d, h) = 1 - d**beta / (d**2 + (h / alpha)**2)**(beta / 2)``

    C++ 成员默认值（Python 侧未改）：

    ========================  ==================================  ==========================
    属性                      C++ 默认值                            setter 的校验
    ========================  ==================================  ==========================
    :attr:`poisson_ratio`     ``0.18``                            ``0 < v < 1``
    :attr:`shear_modulus`     ``7.6667e9`` Pa（≈ 7.67 GPa）        ``> 0``
    :attr:`alpha`             ``2``                                ``> 0``
    :attr:`beta`              ``3``                                ``> 0``
    :attr:`adjust_coeff`      ``0.806``                           ``0.5 < v < 2``
    ========================  ==================================  ==========================

    ``shear_modulus`` 与常见弹性模量的关系是 ``G = E / (2 * (1 + nu))``（本模块不代换算）。

    另有一个 Python 没暴露的 ``get_dc()``：临界距离 ``max(1.5, 4 / alpha)``，
    :class:`InfMatrix` 用它决定两条裂缝是否算「近场」（C++ ``inf_coeff_ty::create``）。

    线程安全：无锁（但基本解本身是只读计算，只要不并发改属性）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处（Crouch 1983 + Wu & Olson 2014）、
    默认值表、setter 校验、``G = E / 2(1+nu)`` 与内核 ``get_dc()``。"""
    core.use(c_void_p, 'new_ddm_sol2')
    core.use(None, 'del_ddm_sol2', c_void_p)

    def __init__(self, handle: Optional[c_void_p] = None):
        """初始化 DDMSolution2 对象（属性取 C++ 默认值）。

        Args:
            handle (c_void_p, optional): 既有对象的句柄（Python 不接管其生命周期）。
                默认为 None。

        Notes:
            新建出来的对象已经是一组可用的默认参数（ν=0.18、G=7.6667e9 Pa、α=2、β=3、
            adjust_coeff=0.806）。用之前请确认 ``shear_modulus`` / ``poisson_ratio``
            符合你的岩体 —— 它们直接进 :meth:`get_induced` 和断裂韧性换算。

        Modified by DeepSeek, 2026-11-20: 补句柄语义与「默认值即可用、但要核对物性」。"""
        super().__init__(handle, core.new_ddm_sol2, core.del_ddm_sol2)

    def __repr__(self):
        """返回对象的字符串表示。

        Returns:
            str: 形如 ``DDMSolution2(handle=..., alpha=2.0, beta=3.0,
            shear_modulus=7.6667GPa, poisson_ratio=0.18, adjust_coeff=0.806)``。

        Notes:
            剪切模量按 GPa 显示（内部除以 ``1.0e9``），其余原样；会触发 5 次内核属性读取。

        Modified by DeepSeek, 2026-11-20: 补返回格式与 GPa 显示、5 次内核读取。"""
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'alpha={self.alpha}, beta={self.beta}, '
                f'shear_modulus={self.shear_modulus / 1.0e9}GPa, '
                f'poisson_ratio={self.poisson_ratio}, '
                f'adjust_coeff={self.adjust_coeff})')

    core.use(None, 'ddm_sol2_save', c_void_p, c_char_p)
    core.use(None, 'ddm_sol2_load', c_void_p, c_char_p)

    def save(self, path: str):
        """序列化保存（ν / G / α / β / adjust_coeff 五个参数）。

        格式按扩展名推断，规则同 :meth:`Dfn2.save`（``txt``/``text`` → 文本，
        ``xml`` → XML，其余 → 二进制）。C++: ``ddm_sol2_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径；父目录会自动创建。不是 ``str`` 时静默不做。

        Modified by DeepSeek, 2026-11-20: 补「保存的到底是哪几个量」、格式规则与 C++ 出处。"""
        if isinstance(path, str):
            make_parent(path)
            core.ddm_sol2_save(self.handle, make_c_char_p(path))

    def load(self, path: str):
        """读取序列化文件（五个参数，格式按扩展名推断，见 :meth:`save`）。

        Args:
            path (str): 文件路径。不是 ``str`` 时静默不做。

        Raises:
            RuntimeError: 内核读取失败（文件不存在或格式不匹配）。

        Notes:
            ⚠️ 与 :meth:`Dfn2.load` / :meth:`Lattice3.load` 不同，这里**没有**调
            ``check_ipath``：文件不存在时不会在 Python 侧抛 ``AssertionError``，
            而是由内核报错（``RuntimeError``）。

        Modified by DeepSeek, 2026-11-20: 补「没有 check_ipath」这一与另外两个 load 的差异。"""
        if isinstance(path, str):
            core.ddm_sol2_load(self.handle, make_c_char_p(path))

    core.use(None, 'ddm_sol2_set_alpha', c_void_p, c_double)
    core.use(c_double, 'ddm_sol2_get_alpha', c_void_p)

    @property
    def alpha(self) -> float:
        """三维修正参数 ``alpha``（无量纲）。

        Returns:
            float: 当前值（C++ 默认 2）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 默认值与量纲。"""
        return core.ddm_sol2_get_alpha(self.handle)

    @alpha.setter
    def alpha(self, value: float):
        """设置三维修正参数 ``alpha``。

        Args:
            value (float): 必须 ``> 0``（C++ ``ZML_VERIFY(val > 0)``），无量纲。

        Raises:
            RuntimeError: ``value <= 0``（内核校验失败）。

        Notes:
            ``alpha`` 同时决定 :class:`InfMatrix` 的临界距离
            ``get_dc() = max(1.5, 4 / alpha)``，改了它等于改了「近场」的判定范围。

        Modified by DeepSeek, 2026-11-20: 补 ``> 0`` 校验与对 ``get_dc()`` 的连带影响。"""
        core.ddm_sol2_set_alpha(self.handle, value)

    core.use(None, 'ddm_sol2_set_beta', c_void_p, c_double)
    core.use(c_double, 'ddm_sol2_get_beta', c_void_p)

    @property
    def beta(self) -> float:
        """三维修正参数 ``beta``（无量纲）。

        Returns:
            float: 当前值（C++ 默认 3）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 默认值。"""
        return core.ddm_sol2_get_beta(self.handle)

    @beta.setter
    def beta(self, value: float):
        """设置三维修正参数 ``beta``。

        Args:
            value (float): 必须 ``> 0``（C++ ``ZML_VERIFY(val > 0)``），无量纲。

        Raises:
            RuntimeError: ``value <= 0``（内核校验失败）。

        Modified by DeepSeek, 2026-11-20: 补 ``> 0`` 校验与异常类型。"""
        core.ddm_sol2_set_beta(self.handle, value)

    core.use(None, 'ddm_sol2_set_shear_modulus', c_void_p, c_double)
    core.use(c_double, 'ddm_sol2_get_shear_modulus', c_void_p)

    @property
    def shear_modulus(self) -> float:
        """剪切模量 ``G``（单位 Pa）。

        Returns:
            float: 当前值（C++ 默认 ``7.6667e9`` Pa）。

        Modified by DeepSeek, 2026-11-20: 补单位与默认值。"""
        return core.ddm_sol2_get_shear_modulus(self.handle)

    @shear_modulus.setter
    def shear_modulus(self, value: float):
        """设置剪切模量 ``G``。

        Args:
            value (float): 单位 **Pa**，必须 ``> 0``（C++ ``ZML_VERIFY(val > 0)``）。

        Raises:
            RuntimeError: ``value <= 0``（内核校验失败）。

        Notes:
            常见写法是给杨氏模量 ``E`` 与泊松比 ``nu`` 再换算：
            ``G = E / (2 * (1 + nu))``（换算由调用方负责，本模块不做）。

        Modified by DeepSeek, 2026-11-20: 补单位 Pa、校验与 E/nu 换算提示。"""
        core.ddm_sol2_set_shear_modulus(self.handle, value)

    core.use(None, 'ddm_sol2_set_poisson_ratio', c_void_p, c_double)
    core.use(c_double, 'ddm_sol2_get_poisson_ratio', c_void_p)

    @property
    def poisson_ratio(self) -> float:
        """泊松比 ``nu``（无量纲）。

        Returns:
            float: 当前值（C++ 默认 0.18）。

        Modified by DeepSeek, 2026-11-20: 补默认值。"""
        return core.ddm_sol2_get_poisson_ratio(self.handle)

    @poisson_ratio.setter
    def poisson_ratio(self, value: float):
        """设置泊松比 ``nu``。

        Args:
            value (float): 必须满足 ``0 < value < 1``（C++ ``ZML_VERIFY(val > 0 && val < 1)``）。

        Raises:
            RuntimeError: 越界（内核校验失败）。注意**不是** ``ValueError``。

        Modified by DeepSeek, 2026-11-20: 补 ``(0, 1)`` 区间与「异常是 RuntimeError」。"""
        core.ddm_sol2_set_poisson_ratio(self.handle, value)

    core.use(None, 'ddm_sol2_set_adjust_coeff', c_void_p, c_double)
    core.use(c_double, 'ddm_sol2_get_adjust_coeff', c_void_p)

    @property
    def adjust_coeff(self) -> float:
        """应力强度因子换算里的调整系数。

        Returns:
            float: 当前值（C++ 默认 0.806）。

        Notes:
            它进的是 C++ ``zml::frac::get_sif`` 的最后一个参数（默认值也是 0.806），
            用来标定 ``K`` 的绝对值。

        Modified by DeepSeek, 2026-11-20: 补用途（``get_sif`` 的 adjust_coeff）与默认值。"""
        return core.ddm_sol2_get_adjust_coeff(self.handle)

    @adjust_coeff.setter
    def adjust_coeff(self, value: float):
        """设置调整系数。

        Args:
            value (float): 必须满足 ``0.5 < value < 2.0``
                （C++ ``ZML_VERIFY(val > 0.5 && val < 2.0)``），无量纲。

        Raises:
            RuntimeError: 越界（内核校验失败）。

        Modified by DeepSeek, 2026-11-20: 补 ``(0.5, 2.0)`` 区间与异常类型。"""
        core.ddm_sol2_set_adjust_coeff(self.handle, value)

    core.use(None, 'ddm_sol2_get_induced',
             c_void_p, c_void_p,
             c_double, c_double, c_double, c_double,
             c_double, c_double, c_double, c_double,
             c_double, c_double, c_double)

    def get_induced(self, pos: List[float], fracture: List[float], ds: float, dn: float, height: float,
                    buffer: Optional[Tensor2] = None) -> Tensor2:
        """返回一个裂缝单元的诱导应力。

        C++: ``ddm_sol2_get_induced`` → ``zml::ddm_sol2_ty::get_induced``。

        Args:
            pos (List[float]): 观测位置，长度只能是 **2 或 4**，单位 m。

                * ``len == 2`` → ``(x, y)``，返回**整体坐标系**下的应力；
                * ``len == 4`` → ``(x0, y0, x1, y1)``，返回**以这条线段为 x 轴的局部
                  坐标系**下的应力（C++ 用 ``coord2_ty`` 把整体坐标下的结果转进去）。

                ⚠️ 长度 4 但两端重合（``|dx| <= 1e-50`` 且 ``|dy| <= 1e-5``）时，内核
                会当成「点」处理。
            fracture (List[float]): 裂缝单元的位置 ``[x3, y3, x4, y4]``，单位 m。
            ds (float): 裂缝单元的**剪切**间断位移，单位 m。
            dn (float): 裂缝单元的**法向**间断位移，单位 m（张开为负）。
            height (float): 裂缝高度 ``h``，单位 m，只用于三维修正。
            buffer (Tensor2, optional): 存放结果的张量；给了就复用、不新建。默认为 None。

        Returns:
            Tensor2: 二维应力张量，分量按 C++ ``tensor2_ty(xx, yy, xy)`` 存放
            （在裂缝局部坐标下 ``yy`` 是缝面法向应力、``xy`` 是剪应力）。

        Raises:
            AssertionError: ``len(fracture) != 4``；``len(pos)`` 既不是 2 也不是 4。
            RuntimeError: 内核报错（例如坐标含非有限值）。

        Modified by DeepSeek, 2026-11-20: 补两种 ``pos`` 长度各自的坐标系（整体 vs 线段
        局部，来自 ``zml/coord.h::coord_ty::view``）、两端重合时退化为点、参数单位、
        ``Tensor2`` 的分量顺序，以及 AssertionError。"""
        assert len(fracture) == 4, "fracture must have 4 elements"
        if isinstance(buffer, Tensor2):
            res = buffer
        else:
            res = Tensor2()
        assert isinstance(res, Tensor2)
        if len(pos) == 2:
            core.ddm_sol2_get_induced(self.handle, res.handle, *pos, *pos,
                                      *fracture, ds, dn, height)
        else:
            assert len(pos) == 4, "pos must have 4 or 2elements"
            core.ddm_sol2_get_induced(self.handle, res.handle, *pos,
                                      *fracture, ds, dn, height)
        return res


class FractureNetwork(HasHandle):
    """裂缝网络（二维）：由顶点（节点）和裂缝单元（边）构成的图。

    C++ 对应：``zml::frac::network_ty`` ＝ ``zml::pnw::data_ty<node_ty, bond_ty>``
    （``zml/frac/network.h``），导出见 ``zml/dll/exports/frac_nt.h``（网络本身）、
    ``frac_nd.h``（节点）、``frac_bd.h``（裂缝单元）。相关算法在
    ``zml/frac/{add_frac,inf_matrix,update_disp,extend_tip,sub_network,update_topology}.h``。

    ⚠️ **命名错位**（读代码时最容易混的地方）：

    =================  ==================================  ==================================
    Python             C++                                 是什么
    =================  ==================================  ==================================
    ``Vertex``         ``zml::frac::node_ty``              一个端点：只有位置 + 属性
    ``Fracture``       ``zml::frac::bond_ty``              一条裂缝单元（线段）：``ds`` /
                                                            ``dn`` / ``h`` / ``fric`` /
                                                            ``p0`` / ``k`` / 属性 / 流体映射
    ``vertex_number``  ``get_node_number()``               顶点（节点）数
    ``fracture_number``  ``get_bond_number()``             裂缝单元（边）数
    =================  ==================================  ==================================

    所以「Fracture」在网络里是一条**边**，两端各挂一个 Vertex；一个 Vertex 可以属于
    多条 Fracture（分叉/交叉）。

    内核的自动夹取（写进去的值不一定原样读出来）：

    * ``dn``：C++ ``bond_ty::set_dn/get_dn`` 都夹到 ``<= 0``（张开为负）；
    * ``h``：夹到 ``>= 1.0e-10``，C++ 默认 ``1.0e10``（``ZML_FRAC_H_DEFAULT``）；
    * ``fric``：夹到 ``[0.01, 100]``，默认 ``0.9``；
    * ``k``：夹到 ``>= 0``；``p0`` 不夹；
    * 缝内流体压力由 ``fp = p0 + k * dn`` 算出（只读）。

    单位：m（坐标、长度、``h``、``ds``、``dn``）、Pa（应力、``p0``、``k`` 的 Pa/m）。

    数据所有权：``Vertex`` / ``Fracture`` 是 ``frac_nt_get_nd`` / ``frac_nt_get_bd``
    返回的**容器内部指针**，不拥有内存；结构一变（:meth:`add_vertex` /
    :meth:`add_fracture` / :meth:`clear` / :meth:`load` / :meth:`from_fmap`）
    它们和缓存的 ``index`` 都可能失效。

    线程安全：无锁；``vertexes`` / ``fractures`` 这两个 ``Iterator`` 只是按下标取值，
    遍历期间不要改结构。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、Vertex↔node / Fracture↔bond 的
    命名错位对照表、内核夹取规则（dn/h/fric/k）、``fp`` 公式、单位、句柄失效条件。"""

    class VertexData(Object):
        """顶点的数据（位置 + 自定义属性）。

        C++ 对应：``zml::frac::node_ty``（``zml/frac/network.h``），派生自
        ``has_attrs_ty``；导出见 ``zml/dll/exports/frac_nd.h``
        （``frac_nd_get_pos`` / ``frac_nd_get_attr`` / ``frac_nd_set_attr``）。

        本类只包装**一个**节点；句柄由 :class:`FractureNetwork` 提供，自己不创建、
        不释放（所以它没有 ``new_*`` / ``del_*``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「不拥有句柄」。"""

        def __init__(self, handle: c_void_p):
            """包装一个已存在的节点。

            Args:
                handle (c_void_p): 节点的句柄（通常是 ``frac_nt_get_nd`` 的返回值）。
                    本对象**不接管**它的生命周期。

            Notes:
                一般不要直接构造，用 :meth:`FractureNetwork.get_vertex` 或遍历
                :attr:`FractureNetwork.vertexes`。

            Modified by DeepSeek, 2026-11-20: 补参数语义与推荐入口。"""
            self.handle = handle

        core.use(c_double, 'frac_nd_get_pos', c_void_p, c_size_t)

        @property
        def x(self) -> float:
            """顶点的 x 坐标。

            Returns:
                float: 单位 m（C++ ``frac_nd_get_pos(handle, 0)``）。

            Modified by DeepSeek, 2026-11-20: 补单位与 C++ 出处。"""
            return core.frac_nd_get_pos(self.handle, 0)

        @property
        def y(self) -> float:
            """顶点的 y 坐标。

            Returns:
                float: 单位 m（C++ ``frac_nd_get_pos(handle, 1)``）。

            Modified by DeepSeek, 2026-11-20: 补单位与 C++ 出处。"""
            return core.frac_nd_get_pos(self.handle, 1)

        @property
        def pos(self) -> Tuple[float, float]:
            """顶点的位置。

            Returns:
                Tuple[float, float]: ``(x, y)``，单位 m。

            Modified by DeepSeek, 2026-11-20: 补返回结构与单位。"""
            return self.x, self.y

        core.use(c_double, 'frac_nd_get_attr', c_void_p, c_size_t)
        core.use(None, 'frac_nd_set_attr', c_void_p, c_size_t, c_double)

        def get_attr(self, index: Optional[int], default_val: Optional[float] = None, *,
                     left: float = -1.0e100, right: float = 1.0e100) -> Optional[float]:
            """获取第 ``index`` 个自定义属性。

            Args:
                index (Optional[int]): 属性 ID，必须 ``>= 0``（``< 1000`` 才真的存得下）。
                    ``None`` → 直接返回 ``default_val``。默认为必给。
                default_val (float, optional): 属性「不存在」或超出 ``[left, right]`` 时
                    返回的默认值。默认为 None。
                left (float, keyword-only): 有效范围左边界。默认为 ``-1.0e100``。
                right (float, keyword-only): 有效范围右边界。默认为 ``1.0e100``。

            Returns:
                Optional[float]: 属性值，或 ``default_val``。

            Raises:
                AssertionError: ``index < 0``。

            Notes:
                * 「不存在」的判据是**读出来的值**落在 ``[left, right]`` 之外；内核读到
                  未设置的属性会给 ``ZML_ATTR_INF``（= ``1.0e200``），而默认上界是
                  ``1.0e100``，所以默认行为就是「读不到 → 返回默认值」。
                * 反过来要注意：真实值如果 ``>= 1.0e100``（或 ``<= -1.0e100``），也会被当成
                  「不存在」；那种量请显式放宽 ``right`` / ``left``。

            Modified by DeepSeek, 2026-11-20: 补属性 ID 范围、``[left, right]`` 的判据
            （原始注释写 1e100、内核其实给 1e200）、返回值改回 Optional，并说明极端量需放宽边界。"""
            if index is None:
                return default_val
            # 当index个属性不存在时，默认为无穷大的一个值(1.0e100以上的浮点数)
            assert index >= 0, "属性索引必须大于等于0"
            value = core.frac_nd_get_attr(self.handle, index)
            if left <= value <= right:
                return value
            else:
                return default_val

        def set_attr(self, index: Optional[int], value: Optional[float]):
            """设置第 ``index`` 个自定义属性。

            Args:
                index (Optional[int]): 属性 ID，必须 ``>= 0``。``None`` → 什么都不做。
                value (Optional[float]): 要写的值；``None`` → 写成 ``1.0e200``，
                    等价于**删除**该属性（内核 ``has_attr`` 的判据是 ``value * 2 < 1.0e200``）。

            Returns:
                VertexData: ``self``（便于链式调用）。

            Raises:
                AssertionError: ``index < 0``。

            Notes:
                属性 ID ``>= ZML_ATTR_NMAX``（= 1000）时内核**静默忽略**，不会报错。

            Modified by DeepSeek, 2026-11-20: 补 ``value=None`` 等于删属性、链式返回、
            ``index >= 1000`` 静默忽略。"""
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            assert index >= 0, "属性索引必须大于等于0"
            core.frac_nd_set_attr(self.handle, index, value)
            return self

    class FractureData(HasHandle):
        """裂缝单元（线段）的数据：``ds`` / ``dn`` / ``h`` / ``fric`` / ``p0`` / ``k``
        + 自定义属性表 + 缝内流体映射。

        C++ 对应：``zml::frac::bond_ty``（``zml/frac/network.h``），导出见
        ``zml/dll/exports/frac_bd.h``（``new_frac_bd`` / ``del_frac_bd`` / ``frac_bd_*``）。

        与 :class:`FractureNetwork.VertexData` 不同，这个类**可以独立创建**
        （``new_frac_bd``），常用来做 :meth:`FractureNetwork.add_fracture` 的
        ``data=`` 模板 —— 它只是一个「数据袋」，不绑定任何网络。

        ⚠️ 名字里的 ``f`` 对应的是**摩擦系数**（C++ ``fric``），不是频率。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、可独立创建（模板用途）与 ``f`` 的含义。"""
        core.use(c_void_p, 'new_frac_bd')
        core.use(None, 'del_frac_bd', c_void_p)

        def __init__(self, handle: Optional[c_void_p] = None):
            """创建一个空的裂缝单元数据（或包装已有句柄）。

            Args:
                handle (c_void_p, optional): 既有 ``bond_ty`` 的句柄。给了就只包装、
                    不创建也不释放。默认为 None（此时调用 ``new_frac_bd`` 新建）。

            Notes:
                ``new_frac_bd`` 出来的对象带 C++ 默认值：``ds=0``、``dn=0``、
                ``h=1.0e10``、``fric=0.9``、``p0=0``、``k=0``。所以用它当
                ``add_fracture(data=...)`` 的模板时，**记得显式设 ``h``**（默认 1e10 只是
                「单位高度」的哨兵值）。

            Modified by DeepSeek, 2026-11-20: 补默认值与「当模板要显式设 h」的提醒。"""
            super().__init__(handle, core.new_frac_bd, core.del_frac_bd)

        core.use(c_double, 'frac_bd_get_attr', c_void_p, c_size_t)
        core.use(None, 'frac_bd_set_attr', c_void_p, c_size_t, c_double)

        def get_attr(self, index: Optional[int], default_val: Optional[float] = None, *,
                     left: float = -1.0e100, right: float = 1.0e100) -> Optional[float]:
            """获取第 ``index`` 个自定义属性（裂缝单元上的属性表）。

            Args:
                index (Optional[int]): 属性 ID，必须 ``>= 0``；``None`` → 返回 ``default_val``。
                default_val (float, optional): 读不到时返回的值。默认为 None。
                left (float, keyword-only): 有效范围左边界。默认为 ``-1.0e100``。
                right (float, keyword-only): 有效范围右边界。默认为 ``1.0e100``。

            Returns:
                Optional[float]: 属性值或 ``default_val``。

            Raises:
                AssertionError: ``index < 0``。

            Notes:
                * 判据与 :meth:`VertexData.get_attr` 一致：读到的值在 ``[left, right]``
                  之外就算「不存在」。
                * 这里**不会**把 ``ds`` / ``dn`` / ``h`` 之类的物理量映射成属性 —— 那些请直接
                  用对应的 property（C++ 里它们不是属性表项，是独立成员）。

            Modified by DeepSeek, 2026-11-20: 补参数范围、Optional 返回、与物理量 property 的分工。"""
            if index is None:
                return default_val
            # 当index个属性不存在时，默认为无穷大的一个值(1.0e100以上的浮点数)
            assert index >= 0, "属性索引必须大于等于0"
            value = core.frac_bd_get_attr(self.handle, index)
            if left <= value <= right:
                return value
            else:
                return default_val

        def set_attr(self, index: Optional[int], value: Optional[float]):
            """设置第 ``index`` 个自定义属性（裂缝单元上的属性表）。

            Args:
                index (Optional[int]): 属性 ID；``None`` → 什么都不做。
                value (Optional[float]): 要写的值；``None`` → 写 ``1.0e200``，
                    等价于**删除**该属性（此时代码注释就写着「相当于移除属性」）。

            Returns:
                FractureData: ``self``（链式）。

            Notes:
                与 get 不同，这里**没有** ``index >= 0`` 的断言；但属性 ID 是 ``size_t``，
                传负数会在 ctypes 转换时报错。

            Modified by DeepSeek, 2026-11-20: 补 ``value=None`` 等于删属性、链式返回，以及
            「set 比 get 少一道 ``index >= 0`` 断言」这个不对称。"""
            if index is None:
                return self
            if value is None:  # 此时，相当于移除属性
                value = 1.0e200
            core.frac_bd_set_attr(self.handle, index, value)
            return self

        core.use(c_double, 'frac_bd_get_ds', c_void_p)
        core.use(None, 'frac_bd_set_ds', c_void_p, c_double)

        @property
        def ds(self) -> float:
            """``ds``：裂缝的**剪切**间断位移。单位 m。

            Returns:
                float: 当前值（C++ ``frac_bd_get_ds``）。内核不夹取。

            Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「不夹取」。"""
            return core.frac_bd_get_ds(self.handle)

        @ds.setter
        def ds(self, value: float):
            """设置剪切间断位移 ``ds``。

            Args:
                value (float): 单位 m。

            Notes:
                内核不夹取；物理上 ``ds`` 的正负只是剪切方向。

            Modified by DeepSeek, 2026-11-20: 补单位与「内核不夹取」。"""
            core.frac_bd_set_ds(self.handle, value)

        core.use(c_double, 'frac_bd_get_dn', c_void_p)
        core.use(None, 'frac_bd_set_dn', c_void_p, c_double)

        @property
        def dn(self) -> float:
            """``dn``：裂缝的**法向**间断位移。单位 m。

            Returns:
                float: 当前值。**恒 ``<= 0``**：C++ ``bond_ty::get_dn`` 自己做了
                ``min(0, _Mydn)``，所以即使内存里是正的也读不回来。

            Notes:
                按 C++ 约定「裂缝张开时 ``dn`` 为负」，缝宽 ``w = -dn``。

            Modified by DeepSeek, 2026-11-20: 补单位、``<= 0`` 的内核夹取与 ``w = -dn`` 约定。"""
            return core.frac_bd_get_dn(self.handle)

        @dn.setter
        def dn(self, value: float):
            """设置法向间断位移 ``dn``。

            Args:
                value (float): 单位 m；**传正值会被内核夹成 0**（``set_dn`` 里
                    ``min(0, _Val)``），不会报错。

            Notes:
                因为读写两侧都夹，``dn`` 永远是 ``<= 0``；想表达「张开 1 mm」请写 ``-1.0e-3``。

            Modified by DeepSeek, 2026-11-20: 补「正值被静默夹成 0」与写法建议。"""
            core.frac_bd_set_dn(self.handle, value)

        core.use(c_double, 'frac_bd_get_h', c_void_p)
        core.use(None, 'frac_bd_set_h', c_void_p, c_double)

        @property
        def h(self) -> float:
            """裂缝的高度 ``h``。单位 m。

            Returns:
                float: 当前值，**恒 ``>= 1.0e-10``**（C++ ``get_h`` 里 ``max(1.0e-10, _Myh)``）。
                新建对象的默认值是 ``1.0e10``（``ZML_FRAC_H_DEFAULT``）。

            Notes:
                ``h`` 同时进 DDM 的三维修正（:class:`DDMSolution2` 的 ``height`` 参数）和
                缝面积 ``长度 * h``，所以别让它停在默认的 1e10。

            Modified by DeepSeek, 2026-11-20: 补 ``>= 1e-10`` 夹取、默认 1e10 与它的两个用途。"""
            return core.frac_bd_get_h(self.handle)

        @h.setter
        def h(self, value: float):
            """设置裂缝高度 ``h``。

            Args:
                value (float): 单位 m；``< 1.0e-10`` 会被内核夹到 ``1.0e-10``（不报错）。

            Modified by DeepSeek, 2026-11-20: 补单位与小值被夹。"""
            core.frac_bd_set_h(self.handle, value)

        core.use(c_double, 'frac_bd_get_fric', c_void_p)
        core.use(None, 'frac_bd_set_fric', c_void_p, c_double)

        @property
        def f(self) -> float:
            """裂缝的摩擦系数（C++ ``fric``）。

            Returns:
                float: 当前值，**恒落在 ``[0.01, 100]``**（C++ ``get_modified(_Myfric, 0.01,
                100.0)``）。新建对象的默认值是 ``0.9``。

            Notes:
                这个值进的是 C++ ``__update_ds`` 里的库仑摩擦判据：
                ``|剪应力| <= fric * (-有效法向应力)`` 时视为不滑动。

            Modified by DeepSeek, 2026-11-20: 补 ``[0.01, 100]`` 夹取、默认 0.9 与它的用途。"""
            return core.frac_bd_get_fric(self.handle)

        @f.setter
        def f(self, value: float):
            """设置摩擦系数。

            Args:
                value (float): 会被内核夹到 ``[0.01, 100]``（不报错）；无量纲。

            Modified by DeepSeek, 2026-11-20: 补参数范围与夹取。"""
            core.frac_bd_set_fric(self.handle, value)

        core.use(c_double, 'frac_bd_get_p0', c_void_p)
        core.use(None, 'frac_bd_set_p0', c_void_p, c_double)

        @property
        def p0(self) -> float:
            """缝内流体压力公式中的 ``p0``：``fp = p0 + k * dn``。

            Returns:
                float: 单位 Pa（C++ ``frac_bd_get_p0``，不夹取，默认 0）。

            Notes:
                物理含义见 C++ 注释：``dn`` 被压到 0 时的缝内流体压力。

            Modified by DeepSeek, 2026-11-20: 补单位 Pa、不夹取与物理含义。"""
            return core.frac_bd_get_p0(self.handle)

        @p0.setter
        def p0(self, value: float):
            """设置 ``p0``。

            Args:
                value (float): 单位 Pa（内核不夹取）。

            Modified by DeepSeek, 2026-11-20: 补单位与不夹取。"""
            core.frac_bd_set_p0(self.handle, value)

        core.use(c_double, 'frac_bd_get_k', c_void_p)
        core.use(None, 'frac_bd_set_k', c_void_p, c_double)

        @property
        def k(self) -> float:
            """缝内流体压力公式中的 ``k``：``fp = p0 + k * dn``。

            Returns:
                float: 单位 **Pa/m**（``dn`` 变化 1 m 带来的压力增量），
                **恒 ``>= 0``**（C++ ``max(0.0, _Myk)``），默认 0。

            Notes:
                ``k = 0`` 表示「缝内恒压 p0」；``k`` 越大，缝张开（``dn`` 变负）时压力掉得越快。

            Modified by DeepSeek, 2026-11-20: 补单位 Pa/m、``>= 0`` 夹取与 ``k = 0`` 的物理含义。"""
            return core.frac_bd_get_k(self.handle)

        @k.setter
        def k(self, value: float):
            """设置 ``k``。

            Args:
                value (float): 单位 Pa/m；负值会被内核夹成 0（不报错）。

            Modified by DeepSeek, 2026-11-20: 补单位与负值夹取。"""
            core.frac_bd_set_k(self.handle, value)

        core.use(c_double, 'frac_bd_get_fp', c_void_p)

        @property
        def fp(self) -> float:
            """根据当前 ``dn`` / ``p0`` / ``k`` 算出的缝内流体压力：``fp = p0 + k * dn``。

            Returns:
                float: 单位 Pa（C++ ``frac_bd_get_fp`` → ``get_fp(get_dn())``）。

            Notes:
                **只读**（没有 setter，内核也没有 set_fp）——要改压力请改 :attr:`p0` /
                :attr:`k` / :attr:`dn`。C++ 里那句 ``p = max(0, p0 + k * dn)`` 只是注释，
                实现里**没有**做这个 ``max``。

            Modified by DeepSeek, 2026-11-20: 补单位、只读原因，并指出 C++ 注释里的 ``max(0, ...)``
            并未实现。"""
            return core.frac_bd_get_fp(self.handle)

        core.use(c_void_p, 'frac_bd_get_flu', c_void_p)

        @property
        def flu_expr(self) -> Optional[LinearExpr]:
            """流体的映射数据（``LinearExpr``）：把缝内流体量映射到别处，用于裂缝扩展时
            跟踪流体数据。

            Returns:
                Optional[LinearExpr]: 句柄为空时返回 None；否则返回一个包装了内核
                ``linear_expr`` 的对象（**不拥有**它，见下面 setter）。

            Modified by DeepSeek, 2026-11-20: 补 C++ 出处（``bond_ty::get_flu``）、返回 Optional 与
            「不拥有句柄」。"""
            handle = core.frac_bd_get_flu(self.handle)
            if handle:
                return LinearExpr(handle=handle)
            else:
                return None

        @flu_expr.setter
        def flu_expr(self, value: LinearExpr):
            """把另一个 ``LinearExpr`` 的内容**克隆**进本裂缝已有的映射里。

            Args:
                value (LinearExpr): 源对象。不是 ``LinearExpr`` 时**什么都不做**。

            Notes:
                * 这不是「赋值」：内核没有 set_flu，只有 ``get_flu()`` 返回的引用；所以本
                  setter 做的是 ``left.clone(value)`` —— 只在**本裂缝已经有映射**时生效，
                  否则静默什么都不发生。
                * 因此它不能用来给一条新裂缝「挂上」映射，只能覆盖已有映射的内容。

            Modified by DeepSeek, 2026-11-20: 补「是 clone 不是赋值」、左值为 None 时静默无操作，
            以及它不能给新裂缝挂映射。"""
            if isinstance(value, LinearExpr):
                left = self.flu_expr
                if left is not None:
                    left.clone(value)

        @property
        def flu(self):
            """流体的映射数据（**已弃用**，请用 :attr:`flu_expr`）。

            Returns:
                Optional[LinearExpr]: 与 :attr:`flu_expr` 完全相同。

            Warns:
                DeprecationWarning: 每次读取都发。

            Modified by DeepSeek, 2026-11-20: 补 Warns 与「与 flu_expr 等价」。"""
            warn(
                f'{type(self).__name__}: flu is deprecated,'
                f' please use flu_expr instead.',
                DeprecationWarning, stacklevel=2)
            return self.flu_expr

        @flu.setter
        def flu(self, value):
            """设置流体的映射数据（**已弃用**，请用 :attr:`flu_expr`）。

            Args:
                value: 透传给 :attr:`flu_expr` 的 setter（即 clone 语义，不是赋值）。

            Warns:
                DeprecationWarning: 每次写入都发。

            Modified by DeepSeek, 2026-11-20: 补 Warns 与「透传的是 clone 语义」。"""
            warn(
                f'{type(self).__name__}: flu is deprecated,'
                f' please use flu_expr instead.',
                DeprecationWarning, stacklevel=2)
            self.flu_expr = value

        @staticmethod
        def create(**kwargs) -> 'FractureNetwork.FractureData':
            """按关键字参数创建一个裂缝单元数据。

            Args:
                **kwargs: 属性名 → 值，逐个 ``setattr``。名字可以是任何 ``FractureData``
                    的属性（``ds`` / ``dn`` / ``h`` / ``f`` / ``p0`` / ``k`` / ``flu_expr`` …）。

            Returns:
                FractureData: 新对象（由 ``new_frac_bd`` 创建，归调用方所有）。

            Raises:
                AttributeError: ``kwargs`` 里出现了本类没有的属性名。

            Notes:
                常配合 :meth:`FractureNetwork.add_fracture` 的 ``data=`` 使用：
                ``net.add_fracture(first=(0, 0), second=(1, 0), lave=0.1,
                data=FractureNetwork.FractureData.create(h=20.0))``。

            Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises 与典型用法。"""
            data = FractureNetwork.FractureData()
            for key, value in kwargs.items():
                setattr(data, key, value)
            return data

    class Vertex(VertexData):
        """顶点（网络里的一个节点）。

        C++ 对应：``zml::frac::node_ty``。本类是「节点 + 它在网络里的下标」的组合，
        节点地址由 ``frac_nt_get_nd(network, index)`` 给出 —— 是网络内部
        ``std::vector`` 的元素地址，**不拥有**内存，网络结构一变即失效。

        Attributes:
            network (FractureNetwork): 所属网络。
            index (int): 在所属网络里的下标（**结构变化后会变**）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、句柄来源与失效条件、Attributes。"""
        core.use(c_void_p, 'frac_nt_get_nd', c_void_p, c_size_t)

        def __init__(self, network: "FractureNetwork", index: int):
            """按「网络 + 下标」构造一个顶点视图。

            Args:
                network (FractureNetwork): 所属网络。
                index (int): 顶点下标，必须 ``0 <= index < network.vertex_number``。

            Raises:
                AssertionError: ``network`` 类型不对、``index`` 不是 ``int``、
                    或 ``index >= network.vertex_number``。

            Notes:
                * 只接受**非负**下标，不接受负索引（断言里是 ``index < vertex_number``，
                  负数能过断言但随后会被内核的 ``ZML_ASSERT_LESS`` 拦住）。
                * 一般不用直接构造，用 :meth:`FractureNetwork.get_vertex`。

            Modified by DeepSeek, 2026-11-20: 补 Raises、负索引的实际行为与推荐入口。"""
            assert isinstance(network, FractureNetwork)
            assert isinstance(index, int)
            assert index < network.vertex_number
            self.network = network
            self.index = index
            super().__init__(handle=core.frac_nt_get_nd(network.handle, index))

        def __str__(self) -> str:
            """返回顶点对象的可读字符串。

            Returns:
                str: ``zml.FractureNetwork.Vertex(index=..., pos=[x, y])``（单位 m）。

            Modified by DeepSeek, 2026-11-20: 补返回格式（注意前缀仍写 ``zml.``）。"""
            return f'zml.FractureNetwork.Vertex(index={self.index}, pos=[{self.x}, {self.y}])'

        core.use(c_size_t, 'frac_nt_nd_get_bd_n', c_void_p, c_size_t)

        @property
        def fracture_number(self) -> int:
            """共享此顶点的裂缝单元（边）数量。

            Returns:
                int: ``frac_nt_nd_get_bd_n`` → 内核拓扑里该节点的 ``link_number``。

            Notes:
                这是**度**（连了几条边），不是邻接顶点数 —— 见 :attr:`vertex_number`。

            Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「是度、不是邻接顶点数」。"""
            return core.frac_nt_nd_get_bd_n(self.network.handle, self.index)

        core.use(c_size_t, 'frac_nt_nd_get_bd_i', c_void_p, c_size_t, c_size_t)

        def get_fracture(self, index: Optional[int]) -> Optional["FractureNetwork.Fracture"]:
            """获取此顶点周边的第 ``index`` 条裂缝单元。

            Args:
                index (Optional[int]): 该顶点周围裂缝的序号（从 0 开始；负数从尾部数；
                    越界 / None → 返回 None）。

            Returns:
                Optional[FractureNetwork.Fracture]: 裂缝单元视图；索引无效时 None。

            Notes:
                顺序是内核拓扑里 ``get_link_id(i)`` 的顺序，**没有**按几何排序。

            Modified by DeepSeek, 2026-11-20: 补索引规则、返回 Optional 与顺序说明。"""
            index = get_index(index, self.fracture_number)
            if index is not None:
                return self.network.get_fracture(core.frac_nt_nd_get_bd_i(self.network.handle, self.index, index))
            else:
                return None

        @property
        def fractures(self) -> Iterable['FractureNetwork.Fracture']:
            """迭代此顶点周边的所有裂缝单元。

            Returns:
                Iterator: 长度 = :attr:`fracture_number`；元素是 ``Fracture`` 视图。

            Modified by DeepSeek, 2026-11-20: 补返回结构与长度。"""
            return Iterator(model=self, count=self.fracture_number, get=lambda m, ind: m.get_fracture(ind))

        @property
        def vertex_number(self) -> int:
            """获取此顶点周围的顶点数量。

            Returns:
                int: ⚠️ 实现就是 ``return self.fracture_number``，即**共享此顶点的裂缝数**
                （= 节点的度），**不是**邻接顶点数。

            Notes:
                邻接顶点请遍历 :attr:`vertexes`（每个元素是 ``get_another()`` 得来的另一个
                端点）；含重复（一条边的两个方向可能都指向同一批邻居）。

            Modified by DeepSeek, 2026-11-20: 纠正语义 —— 它返回的是裂缝数（度），不是邻接顶点数。"""
            return self.fracture_number

        def get_vertex(self, index: Optional[int]) -> Optional["FractureNetwork.Vertex"]:
            """获取此顶点周边的第 ``index`` 个邻接顶点。

            Args:
                index (Optional[int]): 围绕此顶点的裂缝序号（不是顶点序号！），
                    越界 / None → 返回 None。

            Returns:
                Optional[FractureNetwork.Vertex]: ``第 index 条裂缝`` 的**另一端**；
                索引无效或该裂缝的另一端就是自己时返回 None。

            Modified by DeepSeek, 2026-11-20: 补「index 是裂缝序号不是顶点序号」与返回 Optional。"""
            f = self.get_fracture(index)
            if f is None:
                return None
            else:
                return f.get_another(self)

        @property
        def vertexes(self) -> Iterable['FractureNetwork.Vertex']:
            """迭代此顶点周围的所有顶点（沿每条相邻裂缝取另一端）。

            Returns:
                Iterator: 长度 = :attr:`vertex_number`（= :attr:`fracture_number`）。

            Notes:
                顺序与 :attr:`fractures` 一致；同一条裂缝的两端都可能被取到，所以列表里
                可能出现重复顶点。

            Modified by DeepSeek, 2026-11-20: 补长度与「可能出现重复」。"""
            return Iterator(model=self, count=self.vertex_number, get=lambda m, ind: m.get_vertex(ind))

    class Fracture(FractureData):
        """裂缝（裂缝网络里的一条**边 / 单元 / 线段**）。

        C++ 对应：``zml::frac::bond_ty``。本类 = 「bond 数据 + 所属网络 + 下标」，bond
        地址由 ``frac_nt_get_bd(network, index)`` 给出 —— 是网络内部 ``std::vector``
        的元素地址，**不拥有**内存，网络结构一变即失效。

        Attributes:
            network (FractureNetwork): 所属网络。
            index (int): 在所属网络里的下标（**结构变化后会变**）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、句柄来源与失效条件、Attributes。"""
        core.use(c_void_p, 'frac_nt_get_bd', c_void_p, c_size_t)

        def __init__(self, network: "FractureNetwork", index: int):
            """按「网络 + 下标」构造一条裂缝的视图。

            Args:
                network (FractureNetwork): 所属网络。
                index (int): 裂缝单元下标，必须 ``0 <= index < network.fracture_number``。

            Raises:
                AssertionError: ``network`` 类型不对、``index`` 不是 ``int``、
                    或 ``index >= network.fracture_number``。

            Notes:
                一般不用直接构造，用 :meth:`FractureNetwork.get_fracture`。

            Modified by DeepSeek, 2026-11-20: 补 Raises 与推荐入口。"""
            assert isinstance(network, FractureNetwork)
            assert isinstance(index, int)
            assert index < network.fracture_number
            super().__init__(handle=core.frac_nt_get_bd(network.handle, index))
            self.network = network
            self.index = index

        def __str__(self) -> str:
            """返回裂缝对象的可读字符串。

            Returns:
                str: ``zml.FractureNetwork.Fracture(index=..., pos=(x0, y0, x1, y1),
                ds=..., dn=...)``。

            Notes:
                会读 2 个顶点（各一次位置查询）＋ ``ds`` / ``dn``，共 6 次内核调用；
                别在热点循环里当日志用。

            Modified by DeepSeek, 2026-11-20: 补返回格式与开销。"""
            return f'zml.FractureNetwork.Fracture(index={self.index}, pos={self.pos}, ds={self.ds}, dn={self.dn})'

        @property
        def vertex_number(self) -> int:
            """裂缝顶点的数量。

            Returns:
                int: 恒为 2（C++ ``bond_ty`` 就是两个端点）。

            Modified by DeepSeek, 2026-11-20: 补「恒为 2」的原因。"""
            return 2

        core.use(c_size_t, 'frac_nt_bd_get_nd_i', c_void_p, c_size_t, c_size_t)

        def get_vertex(self, index: Optional[int]) -> Optional["FractureNetwork.Vertex"]:
            """获取裂缝的第 ``index`` 个端点。

            Args:
                index (Optional[int]): 0 或 1（也接受 -1 / -2 这样的负索引：从尾部数）；
                    其它值或 None → 返回 None。

            Returns:
                Optional[FractureNetwork.Vertex]: 端点视图；索引无效时 None。

            Notes:
                * ``index == 0`` 对应内核 ``get_link(bond_id).first``，``1`` 是 ``second``。
                * 端点顺序由内核建边时决定，**不保证**按 x 或 y 排序。

            Modified by DeepSeek, 2026-11-20: 补索引规则、``first``/``second`` 映射与顺序不确定。"""
            index = get_index(index, self.vertex_number)
            if index is not None:
                return self.network.get_vertex(core.frac_nt_bd_get_nd_i(self.network.handle, self.index, index))
            else:
                return None

        @property
        def vertexes(self) -> Tuple['FractureNetwork.Vertex', 'FractureNetwork.Vertex']:
            """获取裂缝的两个端点（顺序同 :meth:`get_vertex`）。

            Returns:
                Tuple[Vertex, Vertex]: ``(v0, v1)``。

            Raises:
                AssertionError: 两个端点都应取得到；取不到（网络被改坏）会在这里断言失败。

            Modified by DeepSeek, 2026-11-20: 补返回结构与内部的断言。"""
            v0 = self.get_vertex(0)
            v1 = self.get_vertex(1)
            assert isinstance(v0, FractureNetwork.Vertex)
            assert isinstance(v1, FractureNetwork.Vertex)
            return v0, v1

        def get_another(self, vertex: "FractureNetwork.Vertex") -> Optional["FractureNetwork.Vertex"]:
            """一个 ``Fracture`` 有两个端点：给定其中一个，返回另一个。

            Args:
                vertex (FractureNetwork.Vertex): 已知端点。

            Returns:
                Optional[FractureNetwork.Vertex]: 另一端；``vertex`` 不属于同一个网络、
                或两个都不是本裂缝的端点时返回 None。

            Notes:
                判据是**句柄相等**（``vertex.handle == v0.handle`` / ``v1.handle``），
                所以传一个「同下标但来自另一个网络对象」的 Vertex 也能被识别出来并返回 None。

            Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与「按句柄比较、跨网络返回 None」。"""
            if vertex.network.handle != self.network.handle:
                return None
            v0, v1 = self.vertexes
            if vertex.handle == v0.handle:
                return v1
            elif vertex.handle == v1.handle:
                return v0
            else:
                return None

        @property
        def pos(self) -> Tuple[float, float, float, float]:
            """裂缝（线段）两个端点的位置。

            Returns:
                Tuple[float, float, float, float]: ``(x0, y0, x1, y1)``，单位 m，
                顺序与 :meth:`get_vertex` 的 0 / 1 一致。

            Raises:
                AssertionError: 端点取不到时。

            Modified by DeepSeek, 2026-11-20: 补顺序与 Raises。"""
            v0 = self.get_vertex(0)
            v1 = self.get_vertex(1)
            assert isinstance(v0, FractureNetwork.Vertex)
            assert isinstance(v1, FractureNetwork.Vertex)
            p0 = v0.pos
            p1 = v1.pos
            return p0[0], p0[1], p1[0], p1[1]

        @property
        def length(self) -> float:
            """裂缝长度（两个端点的欧氏距离）。

            Returns:
                float: 单位 m。

            Raises:
                AssertionError: 端点取不到时。

            Modified by DeepSeek, 2026-11-20: 补单位与 Raises。"""
            v0 = self.get_vertex(0)
            v1 = self.get_vertex(1)
            assert isinstance(v0, FractureNetwork.Vertex)
            assert isinstance(v1, FractureNetwork.Vertex)
            p0 = v0.pos
            p1 = v1.pos
            return get_distance(p0, p1)

        @property
        def center(self) -> Tuple[float, float]:
            """裂缝中点坐标。

            Returns:
                Tuple[float, float]: ``((x0 + x1) / 2, (y0 + y1) / 2)``，单位 m。

            Raises:
                AssertionError: 端点取不到时。

            Modified by DeepSeek, 2026-11-20: 补返回式与 Raises。"""
            v0 = self.get_vertex(0)
            v1 = self.get_vertex(1)
            assert isinstance(v0, FractureNetwork.Vertex)
            assert isinstance(v1, FractureNetwork.Vertex)
            p0 = v0.pos
            p1 = v1.pos
            return (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2

        core.use(c_double, 'frac_nt_get_bd_angle', c_void_p, c_size_t)

        @property
        def angle(self) -> float:
            """裂缝的方向角。

            Returns:
                float: 单位**弧度**，取值 ``[-pi, pi)``
                （C++ ``frac_nt_get_bd_angle`` → ``get_angle(second - first)``）。

            Notes:
                方向是「第一个端点 → 第二个端点」，所以同一条几何线段换个建边顺序会差
                ``±pi``；算夹角时请先做周期归一。

            Modified by DeepSeek, 2026-11-20: 补单位、取值范围与「依赖端点顺序」。"""
            return core.frac_nt_get_bd_angle(self.network.handle, self.index)

    core.use(c_void_p, 'new_frac_nt')
    core.use(None, 'del_frac_nt', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """初始化裂缝网络。

        Args:
            path (Optional[str]): 序列化文件路径；只在 ``handle is None`` 时生效，
                给就先 :meth:`load`。默认为 None。
            handle (Optional[c_void_p]): 既有网络的句柄（Python 不接管其生命周期）。
                给了就忽略 ``path``。默认为 None。

        Notes:
            新建的对象是**空网络**（0 顶点、0 裂缝）。构造成功会往日志里写一条
            ``FractureNetwork created``（tag ``FractureNetwork_Init``；失败静默）。

        Modified by DeepSeek, 2026-11-20: 补 ``path``/``handle`` 优先级、空网络与那条日志。"""
        super().__init__(handle, core.new_frac_nt, core.del_frac_nt)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self) -> str:
        """返回网络的简短表示。

        Returns:
            str: ``FractureNetwork(handle=..., vertex_n=..., fracture_n=...)``。

        Notes:
            会先读 ``vertex_number`` 和 ``fracture_number`` 各一次（各一次内核调用）。

        Modified by DeepSeek, 2026-11-20: 补返回格式与两次内核读取。"""
        return f'{type(self).__name__}(handle={int(self.handle)}, vertex_n={self.vertex_number}, fracture_n={self.fracture_number})'

    core.use(None, 'frac_nt_save', c_void_p, c_char_p)

    def save(self, path: str):
        """序列化保存整个裂缝网络（顶点位置/属性 + 裂缝数据/属性 + 每个裂缝的流体映射）。

        格式按扩展名推断（``zml/archive.h::get_format``：``txt``/``text`` → 文本，
        ``xml`` → XML，其余 → 二进制）。C++: ``frac_nt_save`` → ``zml::archive::write``。

        Args:
            path (str): 保存路径；父目录会自动创建。不是 ``str`` 时静默不做。

        Notes:
            * 二进制格式跨平台不可互读。
            * C++ 的 ``serialize`` 存的是 ``vertexdata`` + ``links`` + ``fracturedata``，
              其中 ``flu`` 需要 ``ZML_CLASS_VERSION >= 1``（2024-12-23 加的）。

        Modified by DeepSeek, 2026-11-20: 补保存内容、格式规则与 C++ 序列化字段。"""
        if isinstance(path, str):
            make_parent(path)
            core.frac_nt_save(self.handle, make_c_char_p(path))

    core.use(None, 'frac_nt_load', c_void_p, c_char_p)

    def load(self, path: str):
        """读取序列化文件来加载裂缝网络（**替换**当前内容）。

        Args:
            path (str): 文件路径。不是 ``str`` 时静默不做。

        Raises:
            AssertionError: 文件不存在（``check_ipath``）。
            RuntimeError: 内核读取失败（格式不匹配 / 版本不兼容）。

        Modified by DeepSeek, 2026-11-20: 补 Raises 与「替换」语义。"""
        if isinstance(path, str):
            check_ipath(path, self)
            core.frac_nt_load(self.handle, make_c_char_p(path))

    core.use(None, 'frac_nt_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'frac_nt_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """把裂缝网络序列化到一个 ``FileMap`` 里。

        Args:
            fmt (str, optional): ``'text'`` / ``'xml'`` / ``'binary'``（大小写敏感，
                直接传给内核 ``zml::archive::write_filemap``；``'txt'`` 也认）。
                默认为 ``'binary'``。

        Returns:
            FileMap: 新对象，归调用方所有。

        Notes:
            ``FileMap`` 是内存里的字节缓冲，不是文件 —— 想落盘请自己写出去。

        Modified by DeepSeek, 2026-11-20: 补 fmt 取值、返回所有权与「不是文件」。"""
        fmap = FileMap()
        core.frac_nt_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """从 ``FileMap`` 里读回裂缝网络（**替换**当前内容）。

        Args:
            fmap (FileMap): 源缓冲。
            fmt (str, optional): ``'text'`` / ``'xml'`` / ``'binary'``，必须与写入时一致。
                默认为 ``'binary'``。

        Raises:
            AssertionError: ``fmap`` 不是 ``FileMap``。
            RuntimeError: 内核读取失败（格式不匹配）。

        Notes:
            ⚠️ 与 :meth:`load` 不同，这里**不检查**任何路径（本来也没有路径）。

        Modified by DeepSeek, 2026-11-20: 补 Args/Raises 与「替换」语义。"""
        assert isinstance(fmap, FileMap)
        core.frac_nt_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """裂缝网络的二进制序列化 ``FileMap``（等价于 ``to_fmap(fmt='binary')``）。

        Returns:
            FileMap: 每次读取都**新建**一个缓冲。

        Modified by DeepSeek, 2026-11-20: 补「每次新建」与等价写法。"""
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """从二进制 ``FileMap`` 载入（等价于 ``from_fmap(value, fmt='binary')``）。

        Args:
            value (FileMap): 源缓冲，内容必须是 ``binary`` 格式。

        Modified by DeepSeek, 2026-11-20: 补参数与格式约束。"""
        self.from_fmap(value, fmt='binary')

    core.use(c_size_t, 'frac_nt_get_nd_n', c_void_p)

    @property
    def vertex_number(self):
        """顶点（节点）数量。

        Returns:
            int: C++ ``frac_nt_get_nd_n`` → ``get_node_number()``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处。"""
        return core.frac_nt_get_nd_n(self.handle)

    def get_vertex(self, index: Optional[int]) -> Optional['FractureNetwork.Vertex']:
        """获取指定下标的顶点。

        Args:
            index (Optional[int]): 顶点下标（从 0 开始；负数从尾部数；
                越界 / None → 返回 None）。

        Returns:
            Optional[FractureNetwork.Vertex]: 顶点视图；索引无效时 None。

        Modified by DeepSeek, 2026-11-20: 补索引规则与 Optional 返回。"""
        index = get_index(index, self.vertex_number)
        if index is not None:
            return FractureNetwork.Vertex(self, index)
        else:
            return None

    core.use(c_size_t, 'frac_nt_get_bd_n', c_void_p)

    @property
    def fracture_number(self) -> int:
        """裂缝单元（线段 / 边）的数量。

        Returns:
            int: C++ ``frac_nt_get_bd_n`` → ``get_bond_number()``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处。"""
        return core.frac_nt_get_bd_n(self.handle)

    def get_fracture(self, index: Optional[int]) -> Optional['FractureNetwork.Fracture']:
        """获取指定下标的裂缝单元。

        Args:
            index (Optional[int]): 裂缝下标（从 0 开始；负数从尾部数；
                越界 / None → 返回 None）。

        Returns:
            Optional[FractureNetwork.Fracture]: 裂缝视图；索引无效时 None。

        Modified by DeepSeek, 2026-11-20: 补索引规则与 Optional 返回。"""
        index = get_index(index, self.fracture_number)
        if index is not None:
            return FractureNetwork.Fracture(self, index)
        else:
            return None

    core.use(c_size_t, 'frac_nt_add_nd', c_void_p, c_double, c_double)

    def add_vertex(self, x, y) -> 'FractureNetwork.Vertex':
        """添加一个顶点（要加裂缝单元，必须先有顶点）。

        C++: ``frac_nt_add_nd`` → ``network_ty::add_node(node_ty(array2_ty(x, y)))``。

        Args:
            x (float): x 坐标，单位 m。
            y (float): y 坐标，单位 m。

        Returns:
            FractureNetwork.Vertex: 新顶点（下标 = 内核返回的 ``add_node`` 返回值）。

        Raises:
            RuntimeError: 内核报错。

        Notes:
            ⚠️ **不去重**：同一位置可以加多次，得到多个顶点。
            ⚠️ 结构变化会让此前拿到的所有 ``Vertex`` / ``Fracture`` 失效（见模块文档）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、单位、不去重与句柄失效。"""
        index = core.frac_nt_add_nd(self.handle, x, y)
        res = self.get_vertex(index)
        assert res is not None
        return res

    core.use(c_size_t, 'frac_nt_add_bd', c_void_p, c_size_t, c_size_t)
    core.use(None, 'frac_nt_add_frac',
             c_void_p, c_double, c_double, c_double, c_double, c_double, c_void_p)

    def add_fracture(self, first=None, second=None, *,
                     lave=None, data=None,
                     pos=None) -> Optional['FractureNetwork.Fracture']:
        """添加一条裂缝单元（线段），两种语义完全不同的分支。

        **分支 A：不给 ``lave``** → 直接用已有顶点连一条边
        （``frac_nt_add_bd`` → ``add_bond``）：

        * ``first`` / ``second`` 必须是**已有的顶点下标**（``int``）；
        * 不做任何吸附 / 分割 / 交点处理（内核不校验下标，越界由随后取裂缝时暴露）。

        **分支 B：给 ``lave``** → 按「平均单元长度」自动铺一条裂缝
        （``frac_nt_add_frac`` → ``zml::frac::add_frac``，``zml/frac/add_frac.h``）：

        * ``first`` / ``second`` 是**坐标** ``(x, y)``，单位 m（也可以是 ``pos`` 切出来的）；
        * ``lave`` 是**平均单元长度**（m），内核据此定三个尺度：
          ``leps = 0.0001 * lave``（吸附到最近顶点的容差）、
          ``lmin = 0.2 * lave``、``lmax = 2 * lave``；
        * 会把线段与已有裂缝的**交点**切成新顶点，并把过短的单元合并掉；
        * ``data`` 作为新单元的初始数据（分割时按长度比例继承，
          C++ ``bond_ty::get_copy(ratio)`` 会把 ``flu`` 按比例缩放）；
        * ⚠️ 这条分支**返回 None** —— 内核不告诉你是哪一条（或哪几条）。

        Args:
            first (tuple | int, optional): 分支 A 是顶点下标；分支 B 是起点坐标。
                默认为 None。
            second (tuple | int, optional): 分支 A 是顶点下标；分支 B 是终点坐标。
                默认为 None。
            lave (float, keyword-only, optional): 平均单元长度（m）；给了就走分支 B。
                默认为 None。
            data (FractureData, keyword-only, optional): 新单元的初始数据（只有分支 B
                用得到）。默认为 None。
            pos (tuple, keyword-only, optional): ``(x0, y0, x1, y1)``，给了就覆盖
                ``first`` / ``second``（且要求它俩为 None）。默认为 None。

        Returns:
            Optional[FractureNetwork.Fracture]: 分支 A 返回新裂缝（``add_bond`` 时若这条
            边已存在，内核返回的是已存在的边）；分支 B 返回 None。

        Raises:
            AssertionError: ``pos`` 长度不是 4；同时给了 ``pos`` 和 ``first``/``second``；
                ``data`` 不是 ``FractureData``；分支 A 里 ``first``/``second`` 为 None
                （会以 ctypes 参数错误的形式抛出）。

        Modified by DeepSeek, 2026-11-20: 拆清 A/B 两个分支的参数类型与语义、补 ``lave``
        派生出的三个尺度、交点切分与返回 None、``data`` 的比例继承，以及 Raises。"""
        if pos is not None:
            assert len(pos) == 4
            assert first is None and second is None, \
                'you should not set first and second when pos is given'
            first = pos[0: 2]
            second = pos[2: 4]

        if lave is None:  # 此时，first和second都应该是整数
            index = core.frac_nt_add_bd(self.handle, first, second)
            return self.get_fracture(index)
        else:
            if data is not None:
                assert isinstance(data, FractureNetwork.FractureData)
            core.frac_nt_add_frac(
                self.handle, first[0], first[1], second[0], second[1], lave,
                0 if data is None else data.handle)
            return None

    core.use(None, 'frac_nt_clear', c_void_p)

    def clear(self):
        """清除网络中的所有顶点和裂缝（核心里是同一个 ``clear()``）。

        C++: ``frac_nt_clear`` → ``network_ty::clear()``：先清空每个节点的邻接表，
        再清空节点表与裂缝表。

        Notes:
            之前的 ``Vertex`` / ``Fracture`` 视图全部失效；``InfMatrix`` 也随之过期
            （需要重新 :meth:`InfMatrix.update`）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 语义与「视图/InfMatrix 都要重建」。"""
        core.frac_nt_clear(self.handle)

    @property
    def vertexes(self) -> Iterable['FractureNetwork.Vertex']:
        """迭代所有顶点（按下标 0..vertex_number-1）。

        Returns:
            Iterator: 元素是 ``Vertex`` 视图；``len(...)`` 为顶点数。

        Modified by DeepSeek, 2026-11-20: 补迭代顺序与 length 语义。"""
        return Iterator(model=self, count=self.vertex_number, get=lambda m, ind: m.get_vertex(ind))

    @property
    def fractures(self) -> Iterable['FractureNetwork.Fracture']:
        """迭代所有裂缝单元（按下标 0..fracture_number-1）。

        Returns:
            Iterator: 元素是 ``Fracture`` 视图；``len(...)`` 为裂缝数。

        Notes:
            遍历期间不要增删裂缝（视图会失效）。

        Modified by DeepSeek, 2026-11-20: 补迭代顺序与「遍历期间别改结构」。"""
        return Iterator(model=self, count=self.fracture_number, get=lambda m, ind: m.get_fracture(ind))

    core.use(None, 'frac_nt_get_induced_at', c_void_p, c_void_p, c_double, c_double, c_void_p)
    core.use(None, 'frac_nt_get_induced_along',
             c_void_p, c_void_p, c_double, c_double, c_double, c_double, c_void_p)
    core.use(None, 'frac_nt_get_induced', c_void_p, c_size_t, c_size_t, c_void_p)

    def get_induced(self, pos=None, sol2=None, buf=None, *,
                    fa_xy=None, fa_yy=None, matrix=None):
        """返回诱导应力，两种用法（看给了哪组参数）。

        **用法 1（``fa_xy`` + ``fa_yy`` + ``matrix`` 都给）**：把每条裂缝受到的**诱导
        应力**写进它的自定义属性（不是算一个点上的应力）。

        * ``fa_xy`` / ``fa_yy`` 是**属性 ID**（``int``），不是应力值 —— 内核把
          ``stress.xy`` 写进 ``fa_xy``、``stress.yy`` 写进 ``fa_yy``；
        * C++: ``frac_nt_get_induced`` → ``zml::frac::get_induced(network, fa_xy, fa_yy,
          vvic)``，内部 ``parallel_for`` 遍历所有裂缝；
        * 返回 **None**。

        **用法 2（给 ``pos`` / ``sol2``）**：算某个位置上的诱导应力。

        * ``len(pos) == 2`` → ``(x, y)`` 点；``len(pos) == 4`` → 线段
          ``(x0, y0, x1, y1)``（C++ 的 ``get_induced_along``）；
        * 结果写进 ``buf``（不给就新建），并返回它。

        Args:
            pos (list, optional): 位置，长度 2 或 4，单位 m。默认为 None。
            sol2 (DDMSolution2, optional): DDM 基本解。默认为 None。
            buf (Tensor2, optional): 结果容器；不是 ``Tensor2`` 时会新建。默认为 None。
            fa_xy (int, optional): **属性 ID**，接收诱导剪应力 ``xy``。默认为 None。
            fa_yy (int, optional): **属性 ID**，接收诱导法向应力 ``yy``。默认为 None。
            matrix (InfMatrix, optional): 影响系数矩阵，其 ``size`` 必须等于
                ``fracture_number``。默认为 None。

        Returns:
            Optional[Tensor2]: 用法 2 返回 ``buf``；用法 1 返回 None。

        Raises:
            AssertionError: 用法 1 里 ``matrix`` 不是 ``InfMatrix``，或
                ``matrix.size != self.fracture_number``；用法 2 里 ``pos`` 长度不是 2/4，
                或 ``sol2`` 不是 ``DDMSolution2``。

        Notes:
            * 属性语义（``fa_xy`` / ``fa_yy`` 是 ID 而不是数值）在原文档里被写成
              「地应力的切向/法向分量」，那是**错的** —— 它们只表示「结果存哪」。
            * 用法 2 的两个分支坐标系统不同（点 → 整体坐标；线段 → 线段局部坐标），
              详见 :meth:`DDMSolution2.get_induced`。

        Modified by DeepSeek, 2026-11-20: 纠正 ``fa_xy``/``fa_yy`` 的语义（属性 ID，而非应力
        分量）、补两种用法各自的 C++ 入口与返回、补 Raises、并指出点/线段的坐标系差异。"""
        if fa_xy is not None and fa_yy is not None and matrix is not None:
            assert isinstance(matrix, InfMatrix)
            assert self.fracture_number == matrix.size
            core.frac_nt_get_induced(self.handle, fa_xy, fa_yy, matrix.handle)
            return None
        else:
            assert len(pos) == 2 or len(pos) == 4
            assert isinstance(sol2, DDMSolution2)
            if not isinstance(buf, Tensor2):
                buf = Tensor2()
            if len(pos) == 2:
                core.frac_nt_get_induced_at(self.handle, buf.handle,
                                            pos[0], pos[1], sol2.handle)
            else:
                core.frac_nt_get_induced_along(self.handle, buf.handle,
                                               pos[0], pos[1], pos[2], pos[3],
                                               sol2.handle)
            return buf

    core.use(c_size_t, 'frac_nt_update_disp',
             c_void_p, c_void_p, c_size_t, c_size_t, c_double, c_double,
             c_size_t, c_size_t, c_double, c_double, c_double, c_double)

    def update_disp(self, matrix: 'InfMatrix', fa_yy=IDX_INF, fa_xy=IDX_INF,
                    gradw_max=0, err_max=0.1, iter_min=10,
                    iter_max=10000,
                    ratio_max=0.99, dist_max=1.0e6,
                    dn_max=1e100, ds_max=1e100):
        """更新位移（DDM 计算里最核心的一步）：迭代求解每条裂缝的 ``dn`` / ``ds``。

        C++: ``frac_nt_update_disp`` → ``zml::frac::update_disp``
        （``zml/frac/update_disp.h``）。流程：

        1. ``split_near_far_fields``：按 **裂缝中心距** 把影响矩阵拆成近场（实时迭代）
           与远场（当作常量，一次算完）；
        2. ``add_stress``：把 ``fa_yy`` / ``fa_xy`` 属性里的**地应力**叠加到远场上
           ——⚠️ 只对**已经定义**这两个属性的裂缝生效，没定义的就当 0；
        3. 迭代：每条裂缝按 ``dn_balance = (-insitu_yy - p0) / (nn + k)`` 求平衡开度，
           再用库仑摩擦更新 ``ds``，并按 ``gradw_max`` 限制相邻单元的开度梯度；
           误差小于 ``err_max`` 且迭代次数 ``>= iter_min`` 时收敛。

        Args:
            matrix (InfMatrix): 最新的应力影响矩阵；``matrix.size`` 必须等于
                ``self.fracture_number``（网络变了就要先 :meth:`InfMatrix.update`）。
            fa_yy (float, optional): **属性 ID**（不是应力值！），缝面法向地应力。
                ``IDX_INF`` 表示「没有这个属性」。默认为 ``IDX_INF``。
            fa_xy (float, optional): **属性 ID**，缝面切向地应力。默认为 ``IDX_INF``。
            gradw_max (float, optional): 相邻裂缝单元开度的最大变化梯度（无量纲，
                乘单元中心距）：``0`` 表示不做限制；``>= 1.0e2`` 内核也直接跳过。
                默认为 0。
            err_max (float, optional): 收敛阈值（最大单步误差，Pa·m 量纲）。
                默认为 0.1。
            iter_min (int, optional): 最少迭代次数。默认为 10。
            iter_max (int, optional): 最多迭代次数。默认为 10000。
            ratio_max (float, optional): 每 100 步比较一次误差，若
                ``err > err_last * ratio_max``（且已过 ``iter_min``）就提前停。
                默认为 0.99。
            dist_max (float, optional): 「近场」的临界距离（m）：中心距超过它的裂缝
                不再进入实时迭代，只贡献一个常量应力。默认为 ``1.0e6``。
            dn_max (float, optional): ``dn`` 的裁剪下限（m，正值；实际夹到
                ``[-dn_max, 0]``）。必须 ``> 0``。默认为 ``1e100``。
            ds_max (float, optional): ``ds`` 的裁剪范围（m，夹到 ``[-ds_max, ds_max]``）。
                必须 ``> 0``。默认为 ``1e100``。

        Returns:
            int: 内核**实际迭代的次数**（``network.fracture_number == 0`` 时为 0）。

        Raises:
            AssertionError: ``matrix`` 不是 ``InfMatrix``。
            RuntimeError: 内核校验失败（``dn_max``/``ds_max`` 非正、``matrix`` 与网络
                规模不一致等）。

        Notes:
            * ``fa_yy`` / ``fa_xy`` 的默认值 ``IDX_INF``（= 2147483647）必然大于属性表
              长度，所以内核读不到 → 相当于「地应力为 0」。要加重力/构造应力，请先给
              裂缝 ``set_attr(ID, 值)`` 再把 ID 传进来。
            * 返回值是**迭代次数**，不是残差，也不是是否收敛。
            * 这是有状态操作：会就地改写所有裂缝的 ``dn`` / ``ds``。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与三步流程、``fa_yy``/``fa_xy`` 是属性 ID
        且只对已定义者生效、各参数的物理含义与量纲、返回值是迭代次数、以及 ``dn_max``/
        ``ds_max`` 的夹取区间。"""
        assert isinstance(matrix, InfMatrix)
        return core.frac_nt_update_disp(
            self.handle, matrix.handle, fa_yy, fa_xy, gradw_max, err_max, iter_min, iter_max, ratio_max, dist_max,
            dn_max, ds_max)

    core.use(None, 'frac_nt_extend_tip',
             c_void_p, c_void_p, c_void_p, c_double, c_double, c_size_t, c_double)

    def extend_tip(self, kic, sol2, l_extend, va_wmin=IDX_INF,
                   angle_max=0.6,
                   lave=-1.0):
        """尝试让裂缝尖端扩展（按 ``KIC`` 判据）。

        C++: ``frac_nt_extend_tip`` → ``zml::frac::extend_tip``
        （``zml/frac/extend_tip.h``）。对**每个尖端**（只连一条裂缝的顶点）：

        1. 用 ``get_sif`` 算 ``K1`` / ``K2``，在 ``[-angle_max, +angle_max]`` 内以
           **0.01 rad** 步长搜索，找 ``K / KIC`` 最大的方向（C++ 会把
           ``angle_max`` 先夹到 ``[0, 1.5]``，见下）；
        2. 只有 ``max(K / KIC) >= 1`` 才真的扩展；
        3. ``lave <= 0`` → 直接在尖端**加新单元**；``lave > 0`` → 先把尖端单元拉长，
           长到该分割时再分（``get_lmin = 0.2 * lave`` / ``get_lmax = 2 * lave``）。

        Args:
            kic (Tensor2): 断裂韧性场（各向异性：``get_along(direction)``）。
            sol2 (DDMSolution2): DDM 基本解（提供 ``G`` / ``nu`` / ``adjust_coeff``）。
            l_extend (float): 扩展长度，单位 m —— ⚠️ 是**绝对长度**，不是比例
                （对比 ``frac.FractureNetwork2.extend`` 的 ``lex`` 才是比例）。
            va_wmin (float, optional): **顶点属性 ID**，其值为允许扩展的最小缝宽（m）；
                宽度小于它的尖端不扩展；``IDX_INF``（默认）表示「没这个属性」，
                内核于是取 0（= 只要 ``|dn| > 0`` 就允许）。默认为 ``IDX_INF``。
            angle_max (float, optional): 最大搜索偏转角，单位**弧度**，默认 0.6。
                C++ 会先夹到 ``[0, 1.5]``。
            lave (float, optional): 平均单元长度（m）：``<= 0`` 表示「只在尖端加新单元」，
                ``> 0`` 才走「先拉长、必要时分割」。默认为 -1.0（2025-1-8 新增）。

        Raises:
            AssertionError: ``kic`` 不是 ``Tensor2``，或 ``sol2`` 不是 ``DDMSolution2``。
            RuntimeError: 内核报错（如 KIC 场在某个位置给出非正值）。

        Notes:
            * 被判据否掉的尖端**不会**出现在任何返回值里 —— 本方法返回 None，
              扩展了几个请自己比较 ``fracture_number``。
            * 扩展会新增/移动顶点与裂缝，之前的 ``Vertex`` / ``Fracture`` 视图失效，
              ``InfMatrix`` 也过期。
            * C++ 里 ``angle_max`` 上限是 1.5 rad（≈ 86°），给更大的值会被静默截断。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与判据流程、``l_extend`` 是绝对长度
        （对比 hf2 的 ``lex``）、``va_wmin`` 是属性 ID 及缺省等价于 0、``angle_max`` 单位与
        1.5 rad 上限、``lave`` 的两条分支，以及「返回 None」和句柄失效。"""
        assert isinstance(kic, Tensor2)
        assert isinstance(sol2, DDMSolution2)
        core.frac_nt_extend_tip(self.handle, kic.handle, sol2.handle, lave, l_extend, va_wmin, angle_max)

    core.use(None, 'frac_nt_get_sub_network', c_void_p, c_size_t, c_void_p)

    def get_sub_network(self, fa_key: int, sub: 'FractureNetwork' = None) -> 'FractureNetwork':
        """按某个裂缝属性的筛选结果，生成一个子网络。

        C++: ``frac_nt_get_sub_network`` → ``zml::frac::get_sub_network``
        （``zml/frac/sub_network.h``）。保留条件是：裂缝**有**该属性，且
        ``abs(属性值) >= 0.5``（⚠️ 取的是**绝对值**，所以 ``-1`` 也算保留）；
        顶点只要被保留的裂缝用到就保留，其余丢掉。

        Args:
            fa_key (int): 用来筛选的属性 ID。
            sub (FractureNetwork, optional): 复用的输出缓冲；不是 ``FractureNetwork``
                就新建一个。默认为 None。

        Returns:
            FractureNetwork: 子网络（``sub`` 本身）。

        Notes:
            * 内核会先 ``sub.clear()``，所以传入的缓冲内容会被丢。
            * 与 :meth:`copy_fracture_from_sub_network` 是**一对**：这里按同一个
              ``fa_key`` 抠出子网络，那边再把子网络的数据写回原网络对应的裂缝。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、筛选条件是 ``abs(值) >= 0.5``
        （原文写「大于 0.5」）、会清空 ``sub``，以及与「写回」方法的配对关系。"""
        if not isinstance(sub, FractureNetwork):
            sub = FractureNetwork()
        core.frac_nt_get_sub_network(self.handle, fa_key, sub.handle)
        return sub

    core.use(None, 'frac_nt_copy_fracture_from_sub_network', c_void_p, c_size_t, c_void_p)

    def copy_fracture_from_sub_network(self, fa_key: int, sub: 'FractureNetwork'):
        """把子网络里的裂缝数据按同一个筛选条件写回本网络。

        C++: ``frac_nt_copy_fracture_from_sub_network`` →
        ``zml::frac::copy_fracture_from_sub_network``：按**本网络**的顺序遍历裂缝，
        凡是「有 ``fa_key`` 属性且 ``abs(值) >= 0.5``」的，就依次取子网络里的下一条
        bond 数据 ``set_bond`` 过来。

        Args:
            fa_key (int): 筛选属性 ID，必须与生成 ``sub`` 时用的**完全一致**。
            sub (FractureNetwork): 子网络；不是 ``FractureNetwork`` 时**静默不做**。

        Raises:
            RuntimeError: 子网络的裂缝数少于「命中的裂缝数」时内核 ``ZML_VERIFY`` 失败。

        Notes:
            这是「按标记的顺序逐个覆盖」，**不做几何匹配**：``fa_key`` 不一致或子网络
            少了几条，就会错位或报错。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、写回是「按顺序覆盖而非几何匹配」、
        ``fa_key`` 必须一致、以及数量不足时的内核错误。"""
        if isinstance(sub, FractureNetwork):
            core.frac_nt_copy_fracture_from_sub_network(self.handle, fa_key, sub.handle)

    core.use(c_size_t, 'frac_nt_get_nearest_vertex_id', c_void_p, c_double, c_double)

    def get_nearest_vertex(self, pos: Union[Tuple[float, float], List[float]]) -> Optional["FractureNetwork.Vertex"]:
        """返回与给定位置距离最近的顶点。

        C++: ``frac_nt_get_nearest_vertex_id`` → ``zml::get_nearest_index``（线性扫描）。

        Args:
            pos (tuple | list): ``(x, y)``，单位 m。其中的 ``None`` 会被替换成
                ``1.0e210``（一个足够大的哨兵值，效果是「该方向不参与比较」）。

        Returns:
            Optional[FractureNetwork.Vertex]: 最近的顶点；网络里**一个顶点都没有**时
            返回 None。

        Notes:
            * 复杂度 O(顶点数)，每次都全扫，别放热点循环里。
            * ``None`` 替换是 Python 侧的 hack，不是内核能力。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、复杂度、空网络返回 None，以及
        ``None`` 坐标被替换成 1e210 的实现细节。"""
        if self.vertex_number > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(2)]
            return self.get_vertex(core.frac_nt_get_nearest_vertex_id(self.handle, pos[0], pos[1]))
        else:
            return None


class InfMatrix(HasHandle):
    """DDM 的影响系数矩阵：记录「哪条裂缝的 ``ds`` / ``dn`` 会影响哪条裂缝」。

    C++ 对应：``std::vector<std::vector<zml::frac::inf_coeff_ty>>``
    （``zml/frac/inf_matrix.h``），导出见 ``zml/dll/exports/frac_mat.h``
    （``new_frac_mat`` / ``del_frac_mat`` / ``frac_mat_create`` / ``frac_mat_size``）。

    ⚠️ 它**不是**稠密矩阵，而是「按目标裂缝分组」的稀疏表：

    * 外层下标 = 目标（dest）裂缝，内层 = 影响它的源（source）裂缝；
    * 每条目标裂缝的**第一条**一定是它自己（``create_vvic`` 里先 ``vic.front().create(
      network, dest, dest, sol2)`` 并断言它没过期）；
    * 其余源裂缝只有在「中心距 < ``h_source * sol2.get_dc()``」时才被收进来
      （``inf_coeff_ty::create``），所以内存是 O(裂缝数 × 近邻数)。

    失效：内核用 ``inf_coeff_ty::expired()``（源下标 ``>= 裂缝数``）判断，网络一
    增删裂缝，旧矩阵里的项就被跳过 —— 不会崩，但结果**不是**新的。所以网络一变就
    必须重新 :meth:`update`。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、稀疏结构（外层 dest、首项是自身、
    近邻判据）、以及「网络变了必须重建」的失效规则。"""
    core.use(c_void_p, 'new_frac_mat')
    core.use(None, 'del_frac_mat', c_void_p)

    def __init__(self, network=None, sol2=None, handle=None):
        """创建影响系数矩阵。

        Args:
            network (FractureNetwork, optional): 裂缝网络；给了就顺手
                :meth:`update`。默认为 None。
            sol2 (DDMSolution2, optional): DDM 基本解；给了就顺手 :meth:`update`。
                默认为 None。
            handle (c_void_p, optional): 既有矩阵的句柄。默认为 None。

        Notes:
            只有 ``network`` 和 ``sol2`` **都**给了才会调用 :meth:`update`；
            只给一个等于什么都不做（得到一个空矩阵，``size == 0``）。

        Modified by DeepSeek, 2026-11-20: 补「两个都给才 update」与只给一个的结果。"""
        super().__init__(handle, core.new_frac_mat, core.del_frac_mat)
        if network is not None and sol2 is not None:
            self.update(network=network, sol2=sol2)

    def __repr__(self):
        """返回矩阵的简短表示。

        Returns:
            str: ``InfMatrix(handle=..., size=...)``。

        Modified by DeepSeek, 2026-11-20: 补返回格式。"""
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    core.use(c_size_t, 'frac_mat_size', c_void_p)

    @property
    def size(self) -> int:
        """矩阵覆盖的裂缝单元数量（= 外层表的长度）。

        Returns:
            int: ``frac_mat_size`` → ``std::vector::size()``。

        Notes:
            它应当等于 :attr:`FractureNetwork.fracture_number`；
            :meth:`FractureNetwork.update_disp` 与 ``get_induced`` 都按这个等式做断言。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与「应等于 fracture_number」的约束。"""
        return core.frac_mat_size(self.handle)

    core.use(None, 'frac_mat_create', c_void_p, c_void_p, c_void_p)

    def update(self, network, sol2):
        """重建影响系数矩阵（会清掉旧内容）。

        C++: ``frac_mat_create`` → ``zml::frac::create_vvic``：对每条目标裂缝，先算它
        自身的系数，再遍历所有其它裂缝算系数；中心距 ``>= h_source * dc`` 的**不入表**
        （当作无实时影响）。

        Args:
            network (FractureNetwork): 裂缝网络。
            sol2 (DDMSolution2): DDM 基本解（它也提供 ``dc = max(1.5, 4/alpha)``）。

        Raises:
            AssertionError: ``network`` 不是 ``FractureNetwork``，或 ``sol2`` 不是
                ``DDMSolution2``。
            RuntimeError: 内核报错（例如某条裂缝的 ``h <= 1e-20``，C++ 里
                ``ZML_VERIFY(_source_h > 1.0e-20)``）。

        Notes:
            * 复杂度 O(N²)（内部 ``parallel_for``），裂缝多了会明显变慢。
            * 每次网络结构变化后都要调一次；只改 ``dn`` / ``ds`` 不需要重建。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与近邻判据、复杂度、``h`` 必须为正的
        内核断言，以及「何时需要重建」。"""
        assert isinstance(network, FractureNetwork)
        assert isinstance(sol2, DDMSolution2)
        core.frac_mat_create(self.handle, network.handle, sol2.handle)


class FracAlg:
    """提供一些裂缝相关的**基础/遗留**算法（静态方法集合）。

    C++ 对应：``zml/frac/*.h`` 里的自由函数，导出头
    ``zml/dll/exports/frac_alg.h``（本类只绑了 ``frac_alg_update_topology`` 一个；
    其余四个方法是**纯 Python** 的转发，见下）。

    成员状态：

    ==============================  ================================================
    方法                            状态
    ==============================  ================================================
    :meth:`update_topology`         ✅ 正式入口（C++ ``zml::frac::update_topology``）
    :meth:`update_disp`             ⚠️ 已弃用 → 用 ``FractureNetwork.update_disp``
    :meth:`add_frac`                ⚠️ 已弃用 → 用 ``FractureNetwork.add_fracture``
    :meth:`extend_tip`              ⚠️ 已弃用 → 用 ``FractureNetwork.extend_tip``
    :meth:`get_induced`             ⚠️ 已弃用 → 用 ``FractureNetwork.get_induced``
    ==============================  ================================================

    弃用的四个每次调用都发 ``DeprecationWarning``（文案写「2026-2-11 之后移除」），
    然后原样转发到网络对象的同名方法。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、逐成员状态表，并点明只有
    ``update_topology`` 是正式入口、其余四个是纯 Python 转发。"""

    @staticmethod
    def update_disp(network: FractureNetwork, *args, **kwargs):
        """更新位移（**已弃用**）。

        Args:
            network (FractureNetwork): 裂缝网络。
            *args: 原样转给 :meth:`FractureNetwork.update_disp`。
            **kwargs: 原样转给 :meth:`FractureNetwork.update_disp`。

        Returns:
            与 :meth:`FractureNetwork.update_disp` 相同（内核迭代次数）。

        Warns:
            DeprecationWarning: 每次调用都发。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），说明它是转发 + 弃用警告。"""
        warn(
            'FracAlg.update_disp will be removed after 2026-2-11, '
            'use FractureNetwork.update_disp instead',
            DeprecationWarning, stacklevel=2)
        return network.update_disp(*args, **kwargs)

    @staticmethod
    def add_frac(network: FractureNetwork, p0, p1, lave, *, data=None):
        """添加裂缝（**已弃用**，请用 :meth:`FractureNetwork.add_fracture`）。

        Args:
            network (FractureNetwork): 裂缝网络。
            p0: 起点坐标，转成 ``first=p0``。
            p1: 终点坐标，转成 ``second=p1``。
            lave (float): 平均单元长度（m），转成 ``lave=lave``。
            data (FractureData, keyword-only, optional): 初始数据。默认为 None。

        Returns:
            None: 因为走的是 ``lave`` 分支，``add_fracture`` 本身就返回 None。

        Warns:
            DeprecationWarning: 每次调用都发。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），并说明它只能走 ``lave`` 分支、
        所以返回 None。"""
        warn(
            'FracAlg.add_frac will be removed after 2026-2-11, '
            'use FractureNetwork.add_fracture instead',
            DeprecationWarning, stacklevel=2)
        return network.add_fracture(first=p0, second=p1, lave=lave, data=data)

    @staticmethod
    def extend_tip(network: FractureNetwork, *args, **kwargs):
        """扩展裂缝尖端（**已弃用**）。

        Args:
            network (FractureNetwork): 裂缝网络。
            *args: 原样转给 :meth:`FractureNetwork.extend_tip`。
            **kwargs: 原样转给 :meth:`FractureNetwork.extend_tip`。

        Returns:
            None: 与 :meth:`FractureNetwork.extend_tip` 一致。

        Warns:
            DeprecationWarning: 每次调用都发。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），说明转发与弃用警告。"""
        warn(
            'FracAlg.extend_tip will be removed after 2026-2-11, '
            'use FractureNetwork.extend_tip instead',
            DeprecationWarning, stacklevel=2)
        return network.extend_tip(*args, **kwargs)

    @staticmethod
    def get_induced(network: FractureNetwork, fa_xy, fa_yy, matrix):
        """把诱导应力写进裂缝属性（**已弃用**）。

        Args:
            network (FractureNetwork): 裂缝网络。
            fa_xy (int): 接收剪应力的**属性 ID**。
            fa_yy (int): 接收法向应力的**属性 ID**。
            matrix (InfMatrix): 影响系数矩阵。

        Returns:
            None: 与 :meth:`FractureNetwork.get_induced` 的「用法 1」一致。

        Warns:
            DeprecationWarning: 每次调用都发。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），说明它只覆盖「写属性」那条
        用法、参数是属性 ID。"""
        warn(
            'FracAlg.get_induced will be removed after 2026-2-11, '
            'use FractureNetwork.get_induced instead',
            DeprecationWarning, stacklevel=2)
        return network.get_induced(fa_xy=fa_xy, fa_yy=fa_yy, matrix=matrix)

    core.use(None, 'frac_alg_update_topology',
             c_void_p,
             c_void_p, c_size_t, c_double, c_double,
             c_size_t, c_size_t, c_size_t)

    @staticmethod
    def update_topology(seepage: Seepage, network: FractureNetwork, *,
                        layer_n=1, z_min=-1, z_max=1,
                        ca_area=IDX_INF, fa_width=IDX_INF,
                        fa_dist=IDX_INF):
        """按裂缝网络更新 ``Seepage`` 的拓扑（分层切割法）。

        C++: ``frac_alg_update_topology`` → ``zml::frac::update_topology``
        （``zml/frac/update_topology.h``）。对每条裂缝的每一层建一个 Cell：

        * Cell 位置 = 裂缝中点 + 该层中面的 z；
        * Cell 的 ``ca_area`` 属性 = ``layer_h * 裂缝长度``；
        * 同一条裂缝**跨层**的 Face 写 ``fa_width = 裂缝长度``、``fa_dist = layer_h``；
        * 同层**相邻裂缝**之间的 Face 写 ``fa_width = layer_h``、
          ``fa_dist = (两条裂缝长度) / 2``。

        Args:
            seepage (Seepage): 渗流模型（C++ 是 ``seepage::model_ty``）。
            network (FractureNetwork): 裂缝网络。
            layer_n (int, keyword-only, optional): 每条裂缝在 z 方向分几层，
                ``>= 1``。默认为 1。
            z_min (float, keyword-only, optional): z 范围下限（m）。默认为 -1。
            z_max (float, keyword-only, optional): z 范围上限（m），必须
                ``> z_min``。默认为 1。
            ca_area (float, keyword-only, optional): Cell 面积属性的 ID。
                默认 ``IDX_INF`` = 不记录。默认为 ``IDX_INF``。
            fa_width (float, keyword-only, optional): Face 宽度属性的 ID。
                默认 ``IDX_INF`` = 不记录。默认为 ``IDX_INF``。
            fa_dist (float, keyword-only, optional): Face 长度/间距属性的 ID。
                默认 ``IDX_INF`` = 不记录。默认为 ``IDX_INF``。

        Raises:
            AssertionError: ``seepage`` / ``network`` 类型不对。
            RuntimeError: 内核校验失败（``layer_n < 1``、``z_min >= z_max``）。

        Notes:
            * ⚠️ C++ 注释明确写了前提：**「只允许新增裂缝单元，不允许修改已有单元」**，
              否则这个「按编号顺序追加 Cell」的策略就是错的（注释日期 2024-12-20）。
            * 只**增**不删：实现是 ``while model.node_number < 裂缝数 * layer_n``，
              多出来的 Cell 不会被回收。
            * 三个属性 ID 给默认值 ``IDX_INF`` 时，``set_attr`` 因 ID ``>= 1000``
              被内核忽略 —— 也就是**只建拓扑、不记属性**。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、逐项几何量的写入规则（fa_width /
        fa_dist 在跨层与同层之间是**互换**的）、默认 ``IDX_INF`` 等于不记属性、只增不删，
        以及 C++ 注释里的「只许新增单元」前提。"""
        assert isinstance(seepage, Seepage)
        assert isinstance(network, FractureNetwork)
        core.frac_alg_update_topology(seepage.handle, network.handle,
                                      layer_n,
                                      z_min, z_max,
                                      ca_area, fa_width, fa_dist)
