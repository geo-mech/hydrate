"""动态系统绑定（SpringSys/DynSys）.

本模块有三层内容，全部是 ``zml.dll`` 的薄封装：

- :class:`DynSys`：自由度级的线性动力学求解器（C++ ``dyn_sys::model_ty``）。
- :class:`SpringSys`：质点-弹簧-阻尼器模型（C++ ``spring_sys::model_ty<3>``），负责把
  弹簧力组装成 :class:`DynSys` 的线性问题并回写状态。
- :class:`FemAlg`：用 ``Mesh3`` 组装二维平面 ``DynSys`` 的有限元工具（C++
  ``fem_alg_create2`` / ``fem_alg_add_strain2``）。

C++ 对应（内核只读，定义在仓库根的 ``zml/`` 下）:
    DynSys
        ``zml/dyn_sys/model.h`` 的 ``model_ty``（pos / vel / mass / p2f 四个数组）、
        ``force2pos.h``（力 → 位移的线性关系 ``x = k f + c``）、
        ``pos2force.h`` / ``linear_expr.h``（位移 → 力的线性表达式
        ``f = Σ K_ij x_j + b_i``）、``linear_problem.h``（组装稀疏线性方程组并调用求解器）、
        ``update_vel.h``（速度更新）、``compute_pos.h``（单自由度位置公式）、
        ``partition.h``（按耦合关系分组）、``create2.h`` / ``add_strain2.h``（二维 FEM 组装）。
    SpringSys
        ``zml/spring_sys/model.h`` 的 ``model_ty``、``node.h`` / ``virtual_node.h`` /
        ``spring.h`` / ``damper.h``（四类元件）、``create_spring_force.h``（弹簧力线性化）、
        ``iterate.h``（export / update / apply_dampers / modify_pos）、
        ``apply_k_reduction.h``、``get_spring_tension.h``、``get_spring_len.h``、
        ``get_virtual_pos.h``；阻尼衰减公式在 ``zml/slowdown.h``。
    DLL 导出
        ``zml/dll/exports/dynsys.h``（``dynsys_*``）、``zml/dll/exports/springsys.h``
        （``springsys_*``）、``zml/dll/exports/fem_alg.h``（``fem_alg_*``）。

物理 / 算法模型:
    :class:`DynSys` 是**自由度（DOF）级**的线性动力学模型：每个自由度存一个位置 ``pos``、
    一个速度 ``vel``、一个质量 ``mass``，以及一条「受力 = 位置的线性函数」的表达式
    （``p2f``，:class:`~zmlx.exts._lexpr.LinearExpr`）::

        f_i = Σ_j K_ij x_j + b_i                     （p2f 的 vik + c）

    配合 ``x = 0.5·dt²/m · f + (x0 + v0·dt)`` 消去 f，得到关于新位置 x 的线性方程组::

        (1/k - K_ii)·x_i - Σ_{j≠i} K_ij·x_j = c_i/k + b_i ,  k = 0.5·dt²/m

    **积分格式（以 C++ 为准，不是显式）**: 位置是**隐式**的 —— 力与未来时刻的位置联立求解
    （每个时间步**一次**线性求解，``zml/dyn_sys/linear_problem.h`` 的 ``solve_pos``），
    因此线性刚度不会带来稳定性步长限制；速度更新是**半隐式**的 —— 用**新位置**下的力做
    ``v += f·dt/m``（``zml/dyn_sys/update_vel.h``）。代码里没有子步、没有迭代收敛判据，
    每次 :meth:`DynSys.iterate` 就是一个时间步。

    :class:`SpringSys` 把「质点 + 弹簧 + 阻尼器」离散成上面的 DOF 系统：实际 Node 有质量/
    位置/速度/外力，VirtualNode 是若干实节点位置的**线性组合**（不参与求解、不增加未知量），
    Spring 只能连两个 VirtualNode，Damper 只能连两个实际 Node。每个时间步的顺序是：
    必要时重建 ``p2f`` → 导出质量/位置/速度 → :meth:`DynSys.iterate` → 回写位置/速度 →
    用 ``apply_dampers`` 做粘性衰减。

单位（统一 SI，内核不做换算）:
    - 位置 ``pos``：m；速度 ``vel``：m/s；质量 ``mass``：kg；力 / 弹簧张力：N。
    - 弹簧刚度 ``k``：N/m；自然长度 ``len0``：m。
    - 阻尼系数 ``vis``：N·s/m（即 N/(m/s)）。
    - 时间步长 ``dt``：s。
    - :class:`DynSys` 是纯数学层：单位由组装者保证（``zmlx.fem`` / ``SpringSys`` 都用 SI）。

自由度索引规则:
    - :class:`DynSys` 的 DOF 就是 0 基连续整数，``size`` 即 DOF 个数；没有维度信息。
    - :class:`SpringSys` 与 ``FemAlg.create2`` 用 **``node_id * 3 + dim``**（3 维）/
      **``node_id * 2 + dim``**（``create2`` 的二维）映射到 DOF，``dim`` = 0/1/2 对应
      x/y/z（``zml/spring_sys/iterate.h``、``zml/dyn_sys/create2.h``）。
    - Python 侧读接口用 :func:`zmlx.exts._utils.get_index` 归一化：支持负索引，越界时
      **读返回 None、写静默忽略**。

数据所有权与生命周期:
    :class:`DynSys` / :class:`SpringSys` 拥有内核对象（``new_*`` / ``del_*``，对象销毁时
    由 :class:`~zmlx.exts._utils.HasHandle` ``delete``；传入 ``handle`` 包装的除外）。
    ``Node`` / ``VirtualNode`` / ``Spring`` / ``Damper`` 只保存 ``model`` + ``index``，不是
    内核对象的拥有者。⚠️ :meth:`DynSys.get_p2f` 返回的 :class:`~zmlx.exts._lexpr.LinearExpr`
    内部指向模型 ``std::vector<pos2force_ty>`` 的元素（``&get_p2f(idx)``），**不拥有**它：
    改 :attr:`DynSys.size`（resize 会重新分配）或销毁 DynSys 之后该对象失效。

线程安全:
    - 同一个 :class:`DynSys` / :class:`SpringSys` **不能并发调用**：``iterate`` 会复用实例
      内部的临时数组（``rows/cols/vals/x/b/f2p``），``export_*`` / ``update_*`` 也直接读写
      模型状态；C++ 内部用 ``parallel_for`` 并行，但前提是调用方保证没有别的线程在改同一
      对象。
    - 一个 :class:`SpringSys` 与它配套的 :class:`DynSys` 应在同一线程内成对使用。
    - 线性求解器实例本身也**不可共享**（见 ``zmlx/exts/_sol.py`` 的线程安全说明）。

异常:
    内核的 ``ZML_VERIFY`` / ``ZML_CATCH`` 不向 C 抛异常，而是把消息压入内核错误队列；
    ``core.use`` 包装的调用返回后 ``check_error()`` 抛 ``RuntimeError``（``_dll.py``）。
    因此 C++ 里的 ``return -1`` 之类的错误码在 Python 侧通常表现为 ``RuntimeError``。

已知缺陷（Python 侧，本文件未修代码）:
    - :meth:`DynSys.read_pos` / :meth:`read_vel` / :meth:`read_mass` /
      :meth:`read_p2f_c` 调的是 ``core.seepage_cells_read``（``Seepage`` 的 4 参数导出），
      而不是各自声明的 ``dynsys_read_*``；正常调用会因参数个数不符抛 ``TypeError``。
    - :attr:`SpringSys.Damper.nodes` 的 setter 用 ``value[0].handle`` 做校验，但
      :class:`SpringSys.Node` 没有 ``handle`` 属性，默认（未加 ``-O``）会抛
      ``AttributeError``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 三层结构与 C++ 出处、DynSys 的线性方程与
**隐式位置 / 半隐式速度**积分格式、各物理量单位、自由度索引与 ``node_id*3+dim`` 映射、
视图对象与 ``get_p2f`` 返回的 LinearExpr 的所有权/失效条件、实例级线程安全、内核错误转
``RuntimeError``，以及两个 Python 侧已知缺陷（``read_*`` 走错导出、``Damper.nodes`` 断言）。
"""
import ctypes
from ctypes import c_void_p, c_char_p, c_double, c_size_t, c_int
from typing import Optional, Iterable

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
from zmlx.exts._lexpr import LinearExpr
from zmlx.exts._mesh import Mesh3
from zmlx.exts._sol import ConjugateGradientSolver, FuncSol
from zmlx.exts._utils import (
    HasHandle, Iterator, Object, attr_in_range, f64_ptr, const_f64_ptr, get_index, log, make_parent, check_ipath
)
from zmlx.exts._vec import Vector


class DynSys(HasHandle):
    """
    质量-弹性动力学系统。用以实现固体计算的模型。对于任何固体的变形及运动问题，
    都可以归结为两个概念，即质量和弹性。对于任何一个自由度，
    都可以定义“质量”和“位置”。

    由于整个体系是线性的，因此，某个自由度的“受力”一定是一个或者多个自由度“位置”的线性函数，即
        f = ax + b                                                       (1)
    其中f代表各个自由度的“受力”，x代表各个自由度的“位置”，f和x均为N阶向量，
    其中N为自由度的数量。
    a是一个N*N的稀疏矩阵，b为一个长度为N的常向量。

    同时，在给定时间步长dt之后，一个自由度在dt之后的“位置”，也是dt之后“受力”的线性函数。
    根据牛顿第二定律，有
        x=x0 + v0*dt + 0.5*(f/m)*dt*dt                                   (2)
    整理可得:
        x = cf + d                                                       (3)
    其中 c=0.5*dt*dt/m, d=x0 + v0*dt. 其中m为各个自由度的质量，
    x0为上一次更新之后的各个自由度的位置, v0为各个自由度的速度. 其中
    m, x0, v0均为长度为N的向量.

    以上方程(1)和(3)构成了以向量x和向量f为未知量的N阶的线性方程组，
    求解之后，即可得到t0+dt时刻之后，整个体系各个自由度的“位置”向量x和
    “受力”向量f，并进一步得到各个自由度的速度v.

    以上步骤完成一次迭代。

    C++ 对应 ``zml/dyn_sys/model.h`` 的 ``dyn_sys::model_ty``；每一次
    :meth:`iterate` 就是它的一次 ``iterate(dt, solver)``。上面的式 (2) 对应
    ``zml/dyn_sys/force2pos.h`` 的 ``k = 0.5·dt²/m``、``c = x0 + v0·dt``；式 (1) 对应
    ``pos2force.h``（即 ``linear_expr``）里的 ``f_i = Σ K_ij·x_j + b_i``；两式联立后
    ``zml/dyn_sys/linear_problem.h`` 组装并求解::

        (1/k - K_ii)·x_i - Σ_{j≠i} K_ij·x_j = c_i/k + b_i

    求解成功后，速度用**新位置**算出的力更新：``v += f·dt / max(m, 1e-20)``
    （``zml/dyn_sys/update_vel.h``）—— 所以位置是隐式的、速度是半隐式的。

    数据成员（每个 DOF 一套）:
        - :attr:`size`：DOF 个数，即 ``pos`` / ``vel`` / ``mass`` / ``p2f`` 四个数组的长度。
        - :meth:`get_pos` / :meth:`set_pos`：位置（m）。
        - :meth:`get_vel` / :meth:`set_vel`：速度（m/s）。
        - :meth:`get_mass` / :meth:`set_mass`：质量（kg）。
        - :meth:`get_p2f`：位移 → 力的线性表达式（``f = Σ K_ij x_j + c``），**即刚度矩阵
          的行**；修改它就会改变线性问题。
        - :meth:`get_lexpr_value`：在当前 ``pos`` 下求任意线性表达式的值。

    Note:
        - ⚠️ :meth:`set_size`（resize）**不会**初始化质量：``std::vector<double>`` 扩容出的
          新元素是 **0**。质量 0 在 ``force2pos`` 里被 ``max(1e-100, mass)`` 兜住，会得到
          极大的 ``k``，结果没有物理意义 —— 迭代前必须给每个 DOF 设质量。
        - ``dt`` 必须 > 0：C++ 不做校验，``dt = 0`` 时 ``k = 0``，``1/k`` 会变成 ``inf``。
        - 没有内置阻尼：需要耗散时自己改速度（``DynSys`` 层没有 ``apply_dampers``，
          那是 :class:`SpringSys` 的功能）。
        - 没有收敛判据：每次 :meth:`iterate` 就是一个时间步，步数由调用方控制。
        - 单位由组装者保证（本层是纯数学层，内核不做换算）。

    Modified by DeepSeek, 2026-11-20: 在原方程说明之后补 C++ 出处与联立后的线性方程组、
    隐式位置/半隐式速度的结论、四个数据成员、质量默认 0 / dt > 0 / 无阻尼 / 无收敛判据等
    使用约束（原有段落保留）。
    """
    core.use(c_void_p, 'new_dynsys')
    core.use(None, 'del_dynsys', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        初始化动力学系统。

        Args:
            path (str, optional): 序列化文件路径，若存在则从文件加载
            handle: 已存在的底层对象句柄

        Raises:
            AssertionError: 指定了 ``path`` 但文件不存在（``check_ipath`` 用的是 assert，
                不是 ``FileNotFoundError``）；或 ``handle`` 为假值。

        Note:
            ``handle`` 为 None 时调用 ``new_dynsys`` 新建空系统（``size = 0``）；提供
            ``handle`` 时只包装、不接管所有权。给了 ``path`` 时调用 :meth:`load`。
            ``self.solver`` 初始为 None，第一次 :meth:`iterate` 时才由 :meth:`get_sol`
            惰性创建。

        Modified by DeepSeek, 2026-11-20: 纠正异常类型（FileNotFoundError → AssertionError），
        并补 new_dynsys / solver 惰性创建。
        """
        super().__init__(handle, core.new_dynsys, core.del_dynsys)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        self.solver = None
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def get_sol(self):
        """
        返回本系统使用的线性求解器实例，必要时惰性创建。

        Returns:
            求解器实例（有 ``fn`` / ``ctx`` 属性，类型由
            :func:`zmlx.exts._leq.make_solver` 的默认代码决定）。

        Note:
            第一次调用时执行 ``make_solver()``，缓存到 ``self.solver``，并通过
            ``add_solver_log`` 记一条日志；之后再调用直接返回同一个实例。
            该实例**不能跨线程共享**（内部持有 Eigen 矩阵与预条件器，见 ``_sol.py``）。
            :meth:`iterate` 的 ``solver=None`` 走的就是这里。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），说明惰性创建、缓存与不可共享。
        """
        if self.solver is None:
            from zmlx.exts._leq import make_solver, add_solver_log
            self.solver = make_solver()
            add_solver_log(f"create linear solver ({self.solver}) for {self}")
        return self.solver

    def __repr__(self) -> str:
        """
        返回系统的详细字符串表示。

        Returns:
            str: 包含系统信息的详细字符串
        """
        return f'{type(self).__name__}(handle={int(self.handle)}, size={self.size})'

    def __str__(self) -> str:
        """
        返回系统的字符串表示。
        Returns:
            str: 包含系统信息的字符串
        """
        return f'{type(self).__name__}(size={self.size})'

    core.use(None, 'dynsys_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存系统状态到文件。

        Args:
            path (str): 文件保存路径，支持格式：
                - .txt: 跨平台文本格式（不可读）
                - .xml: 可读XML格式（体积大）
                - 其他: 高效二进制格式（平台相关）

        Note:
            自动创建父目录，会覆盖已存在的文件。格式由 C++ ``archive::write`` 按扩展名
            选择（``zml/archive.h``，导出 ``dynsys_save``）；序列化内容包括 ``pos`` /
            ``vel`` / ``mas`` / ``p2f``（``zml/dyn_sys/model.h`` 的 ``serialize``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、格式选择与序列化字段。
        """
        if isinstance(path, str):
            make_parent(path)
            core.dynsys_save(self.handle, make_c_char_p(path))

    core.use(None, 'dynsys_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        从文件加载系统状态。

        Args:
            path (str): 序列化文件路径

        Raises:
            AssertionError: 路径不是字符串，或 ``os.path.isfile`` 为假（``check_ipath``
                用的是 assert）。
            RuntimeError: 内核读文件失败（``ZML_CATCH`` 把消息压入错误队列后由
                ``check_error`` 抛出）。

        Note:
            非字符串路径会被静默忽略；加载会**整体替换** ``pos`` / ``vel`` / ``mas`` /
            ``p2f``，因此 `size` 也随之变成文件里的大小。

        Modified by DeepSeek, 2026-11-20: 纠正异常类型（原写 ValueError/RuntimeError），
        并补“非字符串静默忽略”和 size 被替换。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.dynsys_load(self.handle, make_c_char_p(path))

    core.use(None, 'dynsys_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'dynsys_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        序列化到文件映射对象。

        Args:
            fmt (str): 序列化格式，可选 'text', 'xml', 'binary'

        Returns:
            FileMap: 包含序列化数据的文件映射
        """
        fmap = FileMap()
        core.dynsys_write_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从文件映射加载数据。

        Args:
            fmap (FileMap): 包含序列化数据的文件映射
            fmt (str): 数据格式，需与写入时一致

        Raises:
            AssertionError: 当fmap参数类型错误时抛出

        Note:
            ``fmt`` 直接透传给 C++ ``archive::read_filemap``（``text`` / ``xml`` /
            ``binary``），必须与 :meth:`to_fmap` 时一致；导出函数是 ``dynsys_read_fmap``。

        Modified by DeepSeek, 2026-11-20: 纠正异常类型（TypeError → AssertionError），补 C++ 出处。
        """
        assert isinstance(fmap, FileMap)
        core.dynsys_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        文件映射属性（二进制格式序列化）。

        Getter返回FileMap对象，Setter从FileMap加载数据
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        self.from_fmap(value, fmt='binary')

    core.use(c_int, 'dynsys_iterate', c_void_p, c_double, FuncSol, c_void_p)

    def iterate(self, dt: float, solver = None) -> int:
        """
        执行单次时间步长迭代。

        对应 C++ ``zml/dyn_sys/model.h`` 的 ``model_ty::iterate(dt, sol)``（导出
        ``dynsys_iterate``）。一次调用的完整过程：

        1. 用当前 ``pos`` / ``vel`` / ``mass`` 为每个 DOF 建立
           ``x = k·f + c``（``k = 0.5·dt²/max(1e-100, m)``，``c = x0 + v0·dt``）。
        2. 组装 ``(1/k - K_ii)·x_i - Σ_{j≠i} K_ij·x_j = c_i/k + b_i`` 的 COO 三元组，
           以当前 ``pos`` 作为初值调用线性求解器（``with_guess = True``）。
        3. 求解成功（``code == 0``）才把解写回 ``pos``；随后**无条件**用（新的）位置算出的
           力更新速度：``v += f·dt / max(m, 1e-20)``；``dt <= 1e-100`` 时跳过速度更新。

        Args:
            dt (float): 时间步长（秒），必须 > 0（C++ 不校验；dt = 0 会使 ``1/k`` 变成 inf）。
            solver: 线性方程组求解器实例。None 时用 :meth:`get_sol` 的默认求解器；
                非 None 时要求有 ``fn`` / ``ctx`` 属性（见 ``zmlx/exts/_sol.py``）。

        Returns:
            int: 迭代状态码（0表示成功）；非 0 是求解器返回的失败码（位置**没有**被更新，
            但速度仍会按旧位置下的力更新一次）。C++ 侧捕获到异常时本该返回 -1，但异常消息
            会先进入内核错误队列，Python 侧通常表现为 ``RuntimeError``。

        Raises:
            RuntimeError: 内核错误队列非空（``ZML_VERIFY`` 失败、求解器内部异常等）。
            AttributeError: ``solver`` 既不是 None 又没有 ``fn`` / ``ctx``。

        Note:
            - 每个 DOF 的 ``mass`` 必须事先设置：默认是 0，``force2pos`` 会用 1e-100 兜底，
              得到没有物理意义的大刚度。
            - ``p2f`` 是「当前位置下的线性化」，C++ 不会在 ``iterate`` 里重建它；刚度变化后
              需要调用方自己更新（:class:`SpringSys` 由 :meth:`SpringSys.export_p2f` 负责）。
            - 没有收敛判据，也不做子步。
            - 与求解器的接口（C++ 签名见 ``zml/linear_eqs/c_solver.h``）：
              ``dynsys_iterate(handle, dt, c_solve_fn fn, void* ctx)``，本方法把
              ``solver.fn`` / ``solver.ctx`` 原样传入；``fn`` 的签名是
              ``(ctx, n, nnz, rows, cols, vals, x, b, with_guess) -> int``，返回 0 表示成功
              （详见 ``zmlx/exts/_sol.py`` 的 ``FuncSol``）。
            - 本层**没有**边界条件概念：要固定某个 DOF，惯用做法是把它（或对应节点的）
              ``mass`` 设得极大 —— ``k = 0.5·dt²/m → 0``，该 DOF 近似保持
              ``x = x0 + v0·dt``；约束是“软”的，不是精确消元。

        Modified by DeepSeek, 2026-11-20: 按 C++ ``model.h`` / ``linear_problem.h`` /
        ``update_vel.h`` 补三步流程、隐式位置 + 半隐式速度、返回码与失败时“位置不更新但速度
        更新”、solver 的 fn/ctx 要求、dt>0 与 mass 必须预设，以及 fn 的 C 签名与“无边界
        条件概念（用大质量近似固定）”（原仅 4 行）。
        """
        if solver is None:
            solver = self.get_sol()
        return core.dynsys_iterate(self.handle, dt, solver.fn, solver.ctx)

    core.use(c_size_t, 'dynsys_size', c_void_p)

    def get_size(self) -> int:
        """
        系统的自由度数量

        Returns:
            int: DOF 个数，等于 ``pos`` / ``vel`` / ``mass`` / ``p2f`` 四个数组的长度。

        Note:
            对应 C++ ``model_ty::size()``（导出 ``dynsys_size``）；只读 —— 改大小请用
            :meth:`set_size` / :attr:`size`。

        Modified by DeepSeek, 2026-11-20: 补返回值、四个数组与对应 C++ 方法。
        """
        return core.dynsys_size(self.handle)

    core.use(None, 'dynsys_resize', c_void_p, c_size_t)

    def set_size(self, value: int):
        """
        系统的自由度数量

        Args:
            value (int): 新的 DOF 个数（>= 0）。

        Note:
            C++ ``resize`` 会同时 resize ``pos`` / ``vel`` / ``mass`` / ``p2f``：
            已有元素保留，新增元素**清零**（质量也是 0，迭代前必须设置），
            缩小时直接截断。导出函数是 ``dynsys_resize``。

        Modified by DeepSeek, 2026-11-20: 补 resize 语义（保留前缀、新增为 0、质量也清零）。
        """
        core.dynsys_resize(self.handle, value)

    @property
    def size(self) -> int:
        """
        系统的自由度数量（读写属性）。

        Returns:
            int: DOF 个数。

        Note:
            读走 ``dynsys_size``，写走 ``dynsys_resize``（语义见 :meth:`set_size`）。

        Modified by DeepSeek, 2026-11-20: 补返回值与读写对应的两个导出。
        """
        return self.get_size()

    @size.setter
    def size(self, value: int):
        """
        系统的自由度数量

        Args:
            value (int): 新的 DOF 个数；resize 后新增元素为 0（含 mass）。

        Modified by DeepSeek, 2026-11-20: 补 Args 与 resize 语义。
        """
        self.set_size(value)

    core.use(c_double, 'dynsys_get_pos', c_void_p, c_size_t)

    def get_pos(self, index) -> Optional[float]:
        """
        获取指定自由度的当前位置。

        Args:
            index (int): 自由度索引（0 <= idx < size）

        Returns:
            float: 当前位置值

        Note:
            索引经 :func:`~zmlx.exts._utils.get_index` 归一化：支持负索引，越界返回
            ``None``。单位由组装者约定（``SpringSys`` / ``FemAlg`` 都是 m）。对应导出
            ``dynsys_get_pos``。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界规则、单位与 C++ 出处。
        """
        index = get_index(index, self.size)
        if index is not None:
            return core.dynsys_get_pos(self.handle, index)
        else:
            return None

    core.use(None, 'dynsys_set_pos', c_void_p, c_size_t, c_double)

    def set_pos(self, index: int, value: float):
        """
        设置指定自由度的位置。

        Args:
            index (int): 自由度索引（0 <= idx < size）
            value (float): 新位置值

        Note:
            支持负索引；越界或 ``index is None`` 时**静默忽略**（不抛异常）。单位 m
            （``SpringSys`` / ``FemAlg`` 的约定）。对应导出 ``dynsys_set_pos``。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界静默忽略与单位。
        """
        idx_ = get_index(index, self.size)
        if idx_ is not None:
            core.dynsys_set_pos(self.handle, idx_, value)

    core.use(None, 'dynsys_write_pos', c_void_p, c_void_p)

    def write_pos(self, pointer):
        """
        批量写入pos

        方向：**模型 → 指针**（``dynsys_write_pos``，C++ 内部 ``parallel_for``）。

        Args:
            pointer: 输出缓冲区，通常是长度 >= :attr:`size` 的 ``float64`` numpy 数组
                （``f64_ptr`` 也接受 ``Vector`` / ``POINTER(c_double)``）。

        Note:
            ``pointer[k] = pos[k]``，长度不够会越界写，请自行保证。单位 m。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区类型/长度要求与单位。
        """
        core.dynsys_write_pos(self.handle, f64_ptr(pointer))

    core.use(None, 'dynsys_read_pos', c_void_p, c_void_p)

    def read_pos(self, pointer):
        """
        批量读取pos

        方向：**指针 → 模型**（把 ``pointer[k]`` 写进第 k 个 DOF 的 ``pos``）。

        Args:
            pointer: 输入缓冲区（``const_f64_ptr`` 能转换的数组 / ``Vector`` /
                ``POINTER(c_double)``），长度须 >= :attr:`size`。

        Raises:
            TypeError: ⚠️ 当前实现调用的是 ``core.seepage_cells_read``（``Seepage`` 的
                4 参数导出），而不是 C++ 的 ``dynsys_read_pos``，正常调用会因参数个数不符
                直接失败。这是 Python 侧的转发错误，待修（本文件只补文档、不改代码）。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区要求，并标注实际调用的导出
        与 C++ 对应关系不一致（read_pos → 应为 dynsys_read_pos）。
        """
        core.seepage_cells_read(self.handle, const_f64_ptr(pointer))

    core.use(c_double, 'dynsys_get_vel', c_void_p, c_size_t)

    def get_vel(self, index):
        """
        获取指定自由度的当前速度。

        Args:
            index (int): 自由度索引（0 <= idx < size）

        Returns:
            float: 当前速度值

        Note:
            支持负索引，越界返回 ``None``。单位 m/s（由组装者约定）。对应导出
            ``dynsys_get_vel``。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界、单位与 C++ 出处。
        """
        index = get_index(index, self.size)
        if index is not None:
            return core.dynsys_get_vel(self.handle, index)
        else:
            return None

    core.use(None, 'dynsys_set_vel', c_void_p, c_size_t, c_double)

    def set_vel(self, index, value: float):
        """
        设置指定自由度的速度。

        Args:
            index (int): 自由度索引（0 <= idx < size）
            value (float): 新速度值

        Note:
            支持负索引；越界静默忽略。单位 m/s。对应导出 ``dynsys_set_vel``。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界静默忽略与单位。
        """
        index = get_index(index, self.size)
        if index is not None:
            core.dynsys_set_vel(self.handle, index, value)

    core.use(None, 'dynsys_write_vel', c_void_p, c_void_p)

    def write_vel(self, pointer):
        """
        批量写入vel

        方向：**模型 → 指针**（``dynsys_write_vel``）。

        Args:
            pointer: 输出缓冲区，长度须 >= :attr:`size`（``f64_ptr`` 能转换的类型）。

        Note:
            ``pointer[k] = vel[k]``；单位 m/s。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区长度与单位。
        """
        core.dynsys_write_vel(self.handle, f64_ptr(pointer))

    core.use(None, 'dynsys_read_vel', c_void_p, c_void_p)

    def read_vel(self, pointer):
        """
        批量读取vel

        方向：**指针 → 模型**（把 ``pointer[k]`` 写进第 k 个 DOF 的 ``vel``）。

        Args:
            pointer: 输入缓冲区（``const_f64_ptr`` 能转换的数组 / ``Vector`` /
                ``POINTER(c_double)``），长度须 >= :attr:`size`。

        Raises:
            TypeError: ⚠️ 当前实现调用的是 ``core.seepage_cells_read``，而不是 C++ 的
                ``dynsys_read_vel``，正常调用会因参数个数不符失败（Python 侧转发错误）。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区要求，并标注导出名写错。
        """
        core.seepage_cells_read(self.handle, const_f64_ptr(pointer))

    core.use(c_double, 'dynsys_get_mass', c_void_p, c_size_t)

    def get_mass(self, index) -> Optional[float]:
        """
        获取指定自由度的质量。

        Args:
            index (int): 自由度索引（0 <= idx < size）

        Returns:
            float: 质量值

        Note:
            支持负索引，越界返回 ``None``；单位 kg。新建 / resize 出的 DOF 质量是 **0**
            （``std::vector<double>`` 的默认值），迭代前必须设置。对应导出
            ``dynsys_get_mass``。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界、单位、默认 0 与 C++ 出处。
        """
        index = get_index(index, self.size)
        if index is not None:
            return core.dynsys_get_mass(self.handle, index)
        else:
            return None

    core.use(None, 'dynsys_set_mass', c_void_p, c_size_t, c_double)

    def set_mass(self, index, value: float):
        """
        设置指定自由度的质量。

        Args:
            index (int): 自由度索引（0 <= idx < size）
            value (float): 新质量值

        Note:
            支持负索引；越界静默忽略。单位 kg。本方法**不做**夹取（C++ 直接 ``at(idx) =
            value``）；迭代时 ``force2pos`` 用 ``max(1e-100, m)``、``update_vel`` 用
            ``max(1e-20, m)`` 兜底，所以 0 或负数不会除零，但结果没有物理意义。

        Modified by DeepSeek, 2026-11-20: 补负索引/越界、单位与两处兜底 max 的取值。
        """
        index = get_index(index, self.size)
        if index is not None:
            core.dynsys_set_mass(self.handle, index, value)

    # 别名，弃用
    get_mas = get_mass
    # 别名，弃用
    set_mas = set_mass

    core.use(None, 'dynsys_write_mass', c_void_p, c_void_p)

    def write_mass(self, pointer):
        """
        批量写入mass

        方向：**模型 → 指针**（``dynsys_write_mass``）。

        Args:
            pointer: 输出缓冲区，长度须 >= :attr:`size`（``f64_ptr`` 能转换的类型）。

        Note:
            ``pointer[k] = mass[k]``；单位 kg。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区长度与单位。
        """
        core.dynsys_write_mass(self.handle, f64_ptr(pointer))

    core.use(None, 'dynsys_read_mass', c_void_p, c_void_p)

    def read_mass(self, pointer):
        """
        批量读取mass

        方向：**指针 → 模型**（把 ``pointer[k]`` 写进第 k 个 DOF 的 ``mass``）。

        Args:
            pointer: 输入缓冲区（``const_f64_ptr`` 能转换的数组 / ``Vector`` /
                ``POINTER(c_double)``），长度须 >= :attr:`size`。单位 kg。

        Raises:
            TypeError: ⚠️ 当前实现调用的是 ``core.seepage_cells_read``，而不是 C++ 的
                ``dynsys_read_mass``，正常调用会因参数个数不符失败（Python 侧转发错误）。

        Modified by DeepSeek, 2026-11-20: 补数据方向、单位，并标注导出名写错。
        """
        core.seepage_cells_read(self.handle, const_f64_ptr(pointer))

    core.use(c_void_p, 'dynsys_get_p2f', c_void_p, c_size_t)

    def get_p2f(self, index) -> Optional[LinearExpr]:
        """
        获取位置到受力的线性关系表达式。

        Args:
            index (int): 自由度索引（0 <= idx < size）

        Returns:
            LinearExpr: 描述受力与位置关系的线性表达式

        Note:
            - 表达式形如 ``f_i = c + Σ_k K_ik·x_k``（``p2f`` 的 ``c`` + ``vik``），即刚度矩阵
              的第 i 行；写它等于改线性问题（``relax1.py`` 就是这么施加内力的）。
            - 返回的是**内核对象视图**：``dynsys_get_p2f`` 返回
              ``&model_ty::get_p2f(idx)``，本方法用 ``LinearExpr(handle=...)`` 包装，
              **不拥有**它、不会 ``delete``。改 :attr:`size`（resize）或销毁 DynSys 后，
              已取得的 ``LinearExpr`` 失效。
            - 支持负索引；越界返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 补 ``f_i = c + ΣK_ik x_k`` 的含义、视图语义与失效
        条件、负索引/越界（原仅一句）。
        """
        index = get_index(index, self.size)
        if index is not None:
            handle = core.dynsys_get_p2f(self.handle, index)
            if handle:
                return LinearExpr(handle=handle)
            else:
                return None
        else:
            return None

    core.use(None, 'dynsys_write_p2f_c', c_void_p, c_void_p)

    def write_p2f_c(self, pointer):
        """
        批量写入p2f的常数项

        方向：**模型 → 指针**（``dynsys_write_p2f_c``）：``pointer[k] = p2f[k].c``。

        Args:
            pointer: 输出缓冲区，长度须 >= :attr:`size`。

        Note:
            ``p2f`` 的 ``c`` 就是力表达式里的 ``b_i``（单位 N）。

        Modified by DeepSeek, 2026-11-20: 补数据方向、``c`` 的含义与单位。
        """
        core.dynsys_write_p2f_c(self.handle, f64_ptr(pointer))

    core.use(None, 'dynsys_read_p2f_c', c_void_p, c_void_p)

    def read_p2f_c(self, pointer):
        """
        批量读取p2f的常数项

        方向：**指针 → 模型**（把 ``pointer[k]`` 写进第 k 个 DOF 的 ``p2f`` 常数项
        ``c``，即 ``f_i`` 表达式里的 ``b_i``）。

        Args:
            pointer: 输入缓冲区（``const_f64_ptr`` 能转换的数组 / ``Vector`` /
                ``POINTER(c_double)``），长度须 >= :attr:`size`。单位 N。

        Raises:
            TypeError: ⚠️ 当前实现调用的是 ``core.seepage_cells_read``，而不是 C++ 的
                ``dynsys_read_p2f_c``，正常调用会因参数个数不符失败（Python 侧转发错误）。

        Modified by DeepSeek, 2026-11-20: 补数据方向、``c`` 的含义与单位，并标注导出名写错。
        """
        core.seepage_cells_read(self.handle, const_f64_ptr(pointer))

    core.use(c_double, 'dynsys_get_lexpr_value', c_void_p, c_void_p)

    def get_lexpr_value(self, lexpr: LinearExpr) -> float:
        """
        计算线性表达式在当前状态的取值。

        Args:
            lexpr (LinearExpr): 需要计算的线性表达式

        Returns:
            float: 表达式的当前计算值

        Example:
            用于计算应力、应变等派生量

        Note:
            对应 C++ ``get_lexpr_value(lexpr)``：把表达式里的每个自变量下标 ``idx`` 代成
            ``pos[idx]``（即 :meth:`get_pos`），所以表达式里的下标必须位于 ``[0, size)``，
            否则 C++ 触发越界断言。表达式不必是本模型的 ``p2f``，但通常用
            ``SpringSys.virtual_x/y/z`` 或 ``DynSys.get_p2f`` 构造。

        Modified by DeepSeek, 2026-11-20: 补“代入当前 pos”、下标范围要求与构造来源。
        """
        assert isinstance(lexpr, LinearExpr)
        return core.dynsys_get_lexpr_value(self.handle, lexpr.handle)


class SpringSys(HasHandle):
    """
    质点弹簧系统模拟器，用于测试弹性体变形。

    C++ 对应 ``zml/spring_sys/model.h`` 的 ``spring_sys::model_ty<3>``（DLL 导出里固定
    3 维，见 ``zml/dll/exports/springsys.h``）；各类元件在 ``zml/spring_sys/node.h`` /
    ``virtual_node.h`` / ``spring.h`` / ``damper.h``，组装与推进在
    ``zml/spring_sys/iterate.h``。

    Note:
        系统由以下组件构成：
        - Node: 具有质量、位置、速度的实际节点
        - VirtualNode: 由实际节点位置定义的虚拟位置
        - Spring: 连接两个VirtualNode的弹性元件
        - Damper: 连接两个实际Node的阻尼元件

    建模要点:
        - 实际 Node 的 DOF 编号是 ``node_id * 3 + dim``（dim = 0/1/2 → x/y/z），一个节点
          贡献 3 个自由度（``zml/spring_sys/iterate.h`` 的 ``get_dof``）。
        - VirtualNode 的位置是 3 条 :class:`~zmlx.exts._lexpr.LinearExpr`（x/y/z），
          用实节点 DOF 的线性组合表示；**不参与求解**，加多少个都不增加未知量。
        - Spring 只能连两个 VirtualNode（连实 Node 时 Python 会先各建一个 VirtualNode），
          同一对 VirtualNode 之间可以叠多根弹簧。
        - Damper 只能连两个**实** Node，作用在速度上（见 :meth:`apply_dampers`）。

    单位（SI，内核不换算）:
        Node ``pos`` m、``vel`` m/s、``force`` N、``mass`` kg；Spring ``len0`` m、``k`` N/m、
        ``tension`` N；Damper ``vis`` N·s/m；``dt`` s。

    边界条件（沿用 demo 的做法，不是内核开关）:
        - **固定某点**：把该 Node 的 ``mass`` 设成很大的值（demo 用 ``1e10``；C++ 注释也
          建议「设很大的质量来固定位置」，``set_mass`` 上限 1e100）。
        - **约束某一维坐标**：:meth:`modify_pos`（把该维位置截断到 ``[left, right]``，
          ``left == right`` 就是固定该维）。
        - **整体阻尼**：``modify_vel``（乘一个 [0,1] 的系数）或加 Damper；
          :meth:`apply_dampers` 是沿阻尼器连线方向对相对速度做解析衰减。

    内核默认值:
        Node：``pos/vel/force = 0``、``mass = 1e-50``（``node_ty`` 空构造）；
        Spring：``len0 = k = 0``、link 无效；Damper：``vis = 0``、link 为 ``(0, 0)``；
        自定义属性槽的有效标记是 ``ZML_ATTR_INF = 1e200``、最多 ``ZML_ATTR_NMAX = 1000`` 个
        （``zml/attr.h``）。``k <= 0`` 的弹簧不产生力（``create_spring_force`` 直接返回空）。

    数据所有权与生命周期:
        :class:`SpringSys` 拥有内核 ``model_ty<3>``（``new_springsys`` / ``del_springsys``）。
        ``Node`` / ``VirtualNode`` / ``Spring`` / ``Damper`` 只存 ``model`` + ``index``；
        没有 ``clear`` 的 Python 绑定，删除元件请自行重建模型。

    线程安全:
        同一实例不能并发调用（``iterate`` / ``export_*`` / ``update_*`` 都直接读写模型）；
        一个 SpringSys 与配套的 DynSys 应在同一线程内成对使用。

    迭代:
        :meth:`iterate` 不返回状态码（内部 ``dynsys.iterate`` 的返回值被丢弃），也不做收敛
        判断；每次调用推进一个 ``dt``。

    Modified by DeepSeek, 2026-11-20: 在原“组件构成”之后补 C++ 出处、DOF 映射、单位、
    边界条件做法、内核默认值、所有权、线程安全与 iterate 的返回语义。
    """

    class Node(Object):
        """
        具有质量、位置、速度属性的节点。是弹簧系统的基本概念，
        建模时需要将实体离散为一个个的node，将质量集中到这些node上。

        C++ 对应 ``zml/spring_sys/node.h`` 的 ``node_ty<3>``。每个 Node 存 ``pos`` /
        ``vel`` / ``force`` 三个三维向量（``list`` / ``tuple`` 形式读写）和一个集中质量
        ``mass``；一个 Node 在 DynSys 里占 3 个 DOF（``index*3 + dim``）。

        Args:
            model (SpringSys): 所属弹簧系统实例
            index (int): 节点索引（需满足 0 <= index < model.node_number）

        Raises:
            AssertionError: 当参数类型或索引范围不合法时抛出

        Note:
            与 :class:`DynSys` 的 DOF 不同，这里的 ``index`` 是**节点**编号（不是 DOF 编号）；
            负索引虽能通过 Python 的 ``index < node_number`` 检查，但 C++ 会按极大的
            ``size_t`` 取元素并触发断言，请不要用负数。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、字段、DOF 映射与负索引风险。
        """

        def __init__(self, model, index):
            assert isinstance(model, SpringSys)
            assert isinstance(index, int)
            assert index < model.node_number
            self.model = model
            self.index = index

        core.use(c_double, 'springsys_get_node_pos',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(None, 'springsys_set_node_pos',
                 c_void_p, c_size_t, c_size_t,
                 c_double)

        @property
        def pos(self):
            """
            节点在三维空间的位置 <单位m>

            Returns:
                list[float]: 三维坐标列表 [x, y, z]

            Note:
                对应导出 ``springsys_get_node_pos``（逐维读 ``node_ty::get_pos(dim)``）。

            Modified by DeepSeek, 2026-11-20: 补 C++ 出处。
            """
            return [
                core.springsys_get_node_pos(self.model.handle, self.index, i)
                for i in range(3)]

        @pos.setter
        def pos(self, value):
            """
            节点在三维空间的位置 <单位m>

            Args:
                value (list[float]): 新的三维坐标 [x, y, z]

            Raises:
                AssertionError: 当输入维度不等于3时抛出

            Note:
                内核 ``node_ty::set_pos`` 还要求每个分量有限且 ``|v| < 1e20``，否则触发内核
                断言（``zml/spring_sys/node.h``）。

            Modified by DeepSeek, 2026-11-20: 补内核的有限性 / 1e20 上限。
            """
            assert len(value) == 3
            for i in range(3):
                core.springsys_set_node_pos(self.model.handle, self.index, i,
                                            value[i])

        core.use(c_double, 'springsys_get_node_vel',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(None, 'springsys_set_node_vel',
                 c_void_p, c_size_t, c_size_t,
                 c_double)

        @property
        def vel(self):
            """
            节点的速度  <单位m/s>

            Returns:
                tuple[float, float, float]: (vx, vy, vz)。

            Note:
                与 :attr:`pos` 不同，这里返回的是 **tuple**（getter 用三个标量拼成）；对应
                导出 ``springsys_get_node_vel``。

            Modified by DeepSeek, 2026-11-20: 补 Returns 类型（tuple）与 C++ 出处。
            """
            return (
                core.springsys_get_node_vel(self.model.handle, self.index, 0),
                core.springsys_get_node_vel(self.model.handle, self.index, 1),
                core.springsys_get_node_vel(self.model.handle, self.index, 2))

        @vel.setter
        def vel(self, value):
            """
            节点的速度  <单位m/s>

            Args:
                value (list[float] | tuple[float, float, float]): 新的速度 [vx, vy, vz]。

            Raises:
                AssertionError: 当输入维度不等于3时抛出。

            Note:
                内核要求每个分量有限且 ``|v| < 1e20``（``node_ty::set_vel``）。

            Modified by DeepSeek, 2026-11-20: 补 Args / Raises 与内核 1e20 上限。
            """
            assert len(value) == 3
            for i in range(3):
                core.springsys_set_node_vel(self.model.handle, self.index, i,
                                            value[i])

        core.use(c_double, 'springsys_get_node_force',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(None, 'springsys_set_node_force',
                 c_void_p, c_size_t, c_size_t,
                 c_double)

        @property
        def force(self):
            """
            在节点上施加的外部力  <单位N>

            Returns:
                tuple[float, float, float]: (fx, fy, fz)。

            Note:
                这个力是**外力**：:meth:`SpringSys.export_p2f` 会把它写进 ``p2f`` 的常数项
                ``c``（``dynsys.get_p2f(i).set_c(node.get_force(dim))``），弹簧力另加。对应
                导出 ``springsys_get_node_force``。

            Modified by DeepSeek, 2026-11-20: 补 Returns 类型与“外力 → p2f 常数项”的关系。
            """
            return (
                core.springsys_get_node_force(self.model.handle, self.index, 0),
                core.springsys_get_node_force(self.model.handle, self.index, 1),
                core.springsys_get_node_force(self.model.handle, self.index, 2))

        @force.setter
        def force(self, value):
            """
            在节点上施加的外部力  <单位N>

            Args:
                value (list[float] | tuple[float, float, float]): 新的外力 [fx, fy, fz]。

            Raises:
                AssertionError: 当输入维度不等于3时抛出。

            Note:
                内核要求每个分量有限且 ``|f| < 1e20``（``node_ty::set_force``）。改了外力
                之后要重新 :meth:`SpringSys.export_p2f`（或让 ``dynsys.size`` 变化）才会
                进入线性问题。

            Modified by DeepSeek, 2026-11-20: 补 Args / Raises、内核上限与“需重新 export_p2f”。
            """
            assert len(value) == 3
            for i in range(3):
                core.springsys_set_node_force(
                    self.model.handle, self.index, i, value[i])

        core.use(None, 'springsys_set_node_mass',
                 c_void_p, c_size_t, c_double)
        core.use(c_double, 'springsys_get_node_mass',
                 c_void_p, c_size_t)

        @property
        def mass(self):
            """
            节点的集中质量  <单位kg>

            Returns:
                float: 质量值。

            Note:
                内核初值 ``1e-50``；``set_mass`` 会把值夹到 ``[1e-50, 1e100]``
                （``zml/spring_sys/node.h``）。“把质量设很大”是固定该节点的惯用做法。

            Modified by DeepSeek, 2026-11-20: 补初值、[1e-50, 1e100] 夹取与固定边界的用法。
            """
            return core.springsys_get_node_mass(self.model.handle, self.index)

        @mass.setter
        def mass(self, value):
            """
            节点的集中质量  <单位kg>

            Args:
                value (float): 新的质量值；内核会夹到 ``[1e-50, 1e100]``。

            Note:
                设成很大的值（如 ``1e10``）可近似固定该节点，见 :class:`SpringSys` 的
                “边界条件”一节。

            Modified by DeepSeek, 2026-11-20: 补 Args、夹取范围与固定边界的用法。
            """
            core.springsys_set_node_mass(self.model.handle, self.index, value)

    class VirtualNode(Object):
        """
        虚拟节点类：其位置可以用实际的多个node的空间位置的线性组合来表示的虚拟位置。
        用以辅助建立Node之间的力的关系，不具有质量和速度的属性。
        虚拟节点的位置不会作为未知量参与到迭代中，因此增加虚拟节点的数量，
        不会明显降低计算的速度。

        C++ 对应 ``zml/spring_sys/model.h`` 里的
        ``virtual_node_ty = std::array<dyn_sys::linear_expr_ty, dimension>``，即 3 条线性
        表达式（x/y/z）；表达式的自变量是实节点的 **DOF** 编号 ``node_id*3 + dim``，常数项
        是坐标（``zml/spring_sys/virtual_node.h`` 的 ``create_virtual_node``）。

        Args:
            model (SpringSys): 所属弹簧系统实例
            index (int): 虚拟节点索引
                （需满足 0 <= index < model.virtual_node_number）

        Raises:
            AssertionError: 当参数类型或索引范围不合法时抛出

        Note:
            虚拟节点的位置由 :attr:`pos` **实时**按当前实节点位置求值（``get_virtual_pos``），
            没有自己的状态；只是弹簧力线性化的中间量。

        Modified by DeepSeek, 2026-11-20: 补 C++ 表示（3 条 linear_expr）与“无状态、实时求值”。
        """

        def __init__(self, model, index):
            assert isinstance(model, SpringSys)
            assert isinstance(index, int)
            assert index < model.virtual_node_number
            self.model = model
            self.index = index

        core.use(None, 'springsys_get_virtual_node',
                 c_void_p, c_size_t,
                 c_size_t, c_size_t)

        def __getitem__(self, idim):
            """
            获取指定维度的位置表达式

            Args:
                idim (int): 维度索引（0=x, 1=y, 2=z）

            Returns:
                LinearExpr: 对应维度的线性表达式

            Note:
                返回的是**副本**（新建 ``LinearExpr`` 后由 C++
                ``springsys_get_virtual_node`` 赋值过来），改它不会改模型；要改请用
                ``virtual_node[idim] = ...``。``idim`` 超出 0..2 会触发内核 ``at()`` 断言。

            Modified by DeepSeek, 2026-11-20: 补“返回副本”、越界行为与 C++ 导出。
            """
            lexpr = LinearExpr()
            core.springsys_get_virtual_node(
                self.model.handle, self.index, idim, lexpr.handle)
            return lexpr

        core.use(None, 'springsys_set_virtual_node',
                 c_void_p, c_size_t,
                 c_size_t, c_size_t)

        def __setitem__(self, idim, lexpr):
            """
            设置指定维度的位置表达式

            Args:
                idim (int): 维度索引（0=x, 1=y, 2=z）
                lexpr (LinearExpr): 新的线性表达式

            Raises:
                AssertionError: 当lexpr类型错误时抛出

            Note:
                C++ ``set_virtual_node`` 存完后会对该表达式做 ``merge_and_remove_idle``：
                合并同类项、丢掉 ``|系数| <= 1e-50`` 的项（``zml/dyn_sys/linear_expr.h``）。
                表达式的自变量应使用实节点 DOF 下标 ``node_id*3 + dim``。

            Modified by DeepSeek, 2026-11-20: 补 C++ 的 merge / 1e-50 裁剪与自变量下标约定。
            """
            assert isinstance(lexpr, LinearExpr)
            core.springsys_set_virtual_node(
                self.model.handle, self.index, idim, lexpr.handle)

        @property
        def x(self):
            """x轴位置表达式（等效于self[0]）"""
            return self[0]

        @x.setter
        def x(self, value):
            """设置x轴位置表达式（等效于self[0] = value）"""
            self[0] = value

        @property
        def y(self):
            """y轴位置表达式（等效于self[1]）"""
            return self[1]

        @y.setter
        def y(self, value):
            """设置y轴位置表达式（等效于self[1] = value）"""
            self[1] = value

        @property
        def z(self):
            """z轴位置表达式（等效于self[2]）"""
            return self[2]

        @z.setter
        def z(self, value):
            """设置z轴位置表达式（等效于self[2] = value）"""
            self[2] = value

        core.use(c_double, 'springsys_get_virtual_node_pos',
                 c_void_p, c_size_t,
                 c_size_t)

        @property
        def pos(self):
            """
            获取虚拟节点当前计算位置。

            Returns:
                list[float]: 三维坐标 [x, y, z]，单位：米

            Note:
                该位置根据关联的实际节点实时计算得出

                对应导出 ``springsys_get_virtual_node_pos`` → C++
                ``get_virtual_pos``：``c + Σ 系数·node[pos][dim]``，即把表达式代入当前实节点
                位置（``zml/spring_sys/get_virtual_pos.h``）。

            Modified by DeepSeek, 2026-11-20: 补“取当前实节点位置代入表达式”的 C++ 出处。
            """
            return [
                core.springsys_get_virtual_node_pos(
                    self.model.handle, self.index, i) for i in range(3)]

    class Spring(Object):
        """
        弹簧，用以连接两个virtual_node，在两者之间建立线性的弹性关系。
        注意，Spring只能用以连接两个virtual_node，
        不能连接在两个实际的node上。如果要用弹簧连接实际的node，
        则必须首先在实际node的位置建立virtual_node，然后
        连接相应的virtual_node。
        注意：两个虚拟节点之间，可以添加多个不同的弹簧，这些弹簧会同时发挥作用。

        Args:
            model (SpringSys): 所属弹簧系统实例
            index (int): 弹簧索引
                （需满足 0 <= index < model.spring_number）

        Note:
            - 只能连接VirtualNode，连接Node时会自动创建对应VirtualNode
            - 同一对虚拟节点可添加多个不同参数的弹簧

        C++ 对应 ``zml/spring_sys/spring.h`` 的 ``spring_ty``：一条 ``link_ty``（两个虚拟节点
        编号）、自然长度 ``len0``、刚度 ``k`` 和一组自定义属性。内核初值 ``len0 = k = 0``、
        ``link`` 为 ``(size_t_max, size_t_max)``（即无效）。张力公式是
        ``tension = k * (len - len0)``（``get_tension``），力由
        ``create_spring_force`` 在当前状态线性化后写进 ``p2f``。

        Modified by DeepSeek, 2026-11-20: 在原 Note 之后补 C++ 出处、字段初值与张力公式。
        """

        def __init__(self, model, index):
            assert isinstance(model, SpringSys)
            assert isinstance(index, int)
            assert index < model.spring_number
            self.model = model
            self.index = index

        core.use(None, 'springsys_set_spring_len0',
                 c_void_p, c_size_t,
                 c_double)
        core.use(c_double, 'springsys_get_spring_len0',
                 c_void_p, c_size_t)

        @property
        def len0(self):
            """
            获取/设置弹簧自然长度。

            Returns:
                float: 当前自然长度值，单位：米

            Note:
                C++ ``set_len0`` 把值夹到 ``[0, 1e20]``（``zml/spring_sys/spring.h``）。
                改 ``len0`` 后要重新 :meth:`SpringSys.export_p2f` 才会改变线性问题。

            Modified by DeepSeek, 2026-11-20: 补 [0, 1e20] 夹取与“需重新 export_p2f”。
            """
            return core.springsys_get_spring_len0(
                self.model.handle, self.index)

        @len0.setter
        def len0(self, value):
            """
            设置弹簧自然长度。

            Args:
                value (float): 新自然长度值，单位：米

            Note:
                内核夹到 ``[0, 1e20]``；负值会变成 0。改完需重新
                :meth:`SpringSys.export_p2f` 才生效。

            Modified by DeepSeek, 2026-11-20: 补夹取范围与“需重新 export_p2f”。
            """
            core.springsys_set_spring_len0(
                self.model.handle, self.index, value)

        core.use(c_double, 'springsys_get_spring_tension',
                 c_void_p, c_size_t)

        @property
        def tension(self):
            """
            获取当前张力值。

            Returns:
                float: 瞬时张力值，单位：牛（N）

            Note:
                正值表示拉力，负值表示压力

                实现是 ``k * (当前长度 - len0)``（``zml/spring_sys/get_spring_tension.h``）；
                “当前长度”用两个 VirtualNode 的表达式代入**当前**实节点位置求得
                （``get_spring_len``）。若 ``link`` 或 ``k`` 无效，结果没有意义。

            Modified by DeepSeek, 2026-11-20: 补张力公式与“当前长度”的求值方式。
            """
            return core.springsys_get_spring_tension(
                self.model.handle, self.index)

        core.use(None, 'springsys_set_spring_k',
                 c_void_p, c_size_t, c_double)
        core.use(c_double, 'springsys_get_spring_k',
                 c_void_p, c_size_t)

        @property
        def k(self):
            """
            获取/设置弹性系数。

            Returns:
                float: 当前弹性系数，单位：牛/米（N/m）

            Note:
                C++ ``set_k`` 把值夹到 ``[0, 1e20]``；``k <= 1e-50`` 的弹簧在
                ``create_spring_force`` 里**不产生力**（直接返回空），改完 ``k`` 需重新
                :meth:`SpringSys.export_p2f`。

            Modified by DeepSeek, 2026-11-20: 补 [0, 1e20] 夹取、k<=1e-50 不产生力与需重新导出。
            """
            return core.springsys_get_spring_k(self.model.handle,
                                               self.index)

        @k.setter
        def k(self, value):
            """
            设置弹性系数。

            Args:
                value (float): 新弹性系数值，单位：牛/米（N/m）

            Note:
                内核夹到 ``[0, 1e20]``；改完需重新 :meth:`SpringSys.export_p2f` 才生效。

            Modified by DeepSeek, 2026-11-20: 补夹取范围与“需重新 export_p2f”。
            """
            core.springsys_set_spring_k(self.model.handle, self.index, value)

        core.use(c_size_t, 'springsys_get_spring_link_n',
                 c_void_p, c_size_t)
        core.use(c_size_t, 'springsys_get_spring_link',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(None, 'springsys_set_spring_link',
                 c_void_p, c_size_t,
                 c_size_t, c_size_t)

        @property
        def virtual_nodes(self):
            """
            获取/设置连接的虚拟节点对。

            Returns:
                tuple[VirtualNode, VirtualNode]: 当前连接的虚拟节点元组

            Note:
                设置时若传入Node对象，会自动转换为对应位置的VirtualNode

                - C++ 用 ``link.first != link.second`` 判断“是否已连接”
                  （``springsys_get_spring_link_n``）：新建弹簧的 link 是
                  ``(size_t_max, size_t_max)``，两端相等，所以返回 ``(None, None)``。
                - setter 要求两个都是**本模型**的 VirtualNode 且索引不同（否则 assert）；
                  C++ 还会校验编号 < ``virtual_node_number``。

            Modified by DeepSeek, 2026-11-20: 补“未连接时返回 (None, None)”的判定依据与 setter 校验。
            """
            n = core.springsys_get_spring_link_n(
                self.model.handle, self.index)
            if n != 2:
                return None, None

            i0 = core.springsys_get_spring_link(
                self.model.handle, self.index, 0)
            i1 = core.springsys_get_spring_link(
                self.model.handle, self.index, 1)

            return (self.model.get_virtual_node(i0),
                    self.model.get_virtual_node(i1))

        @virtual_nodes.setter
        def virtual_nodes(self, value):
            assert len(value) == 2
            assert isinstance(value[0], SpringSys.VirtualNode)
            assert isinstance(value[1], SpringSys.VirtualNode)
            assert value[0].model.handle == self.model.handle
            assert value[1].model.handle == self.model.handle
            assert value[0].index != value[1].index
            core.springsys_set_spring_link(self.model.handle, self.index,
                                           value[0].index, value[1].index)

        @property
        def pos(self):
            """
            计算弹簧中心点空间坐标。

            Returns:
                tuple[float, float, float]|None: 三维坐标(x,y,z)元组，单位：米
                          当任一节点无效时返回None

            Note:
                本方法在 **Python 侧**计算：取两端 VirtualNode 的 :attr:`VirtualNode.pos`
                再取平均；不调用内核导出。两个虚拟节点失效（``(None, None)``）时返回 ``None``。

            Modified by DeepSeek, 2026-11-20: 补“Python 侧取平均、不走内核导出”的实现说明。
            """
            virtual_nodes = self.virtual_nodes
            if len(virtual_nodes) == 2:
                if virtual_nodes[0] is not None and virtual_nodes[
                    1] is not None:
                    a = virtual_nodes[0].pos
                    b = virtual_nodes[1].pos
                    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (
                            a[2] + b[2]) / 2
                else:
                    return None
            else:
                return None

        core.use(c_double, 'springsys_get_spring_attr',
                 c_void_p, c_size_t,
                 c_size_t)

        def get_attr(self, index, default_val=None, **valid_range):
            """
            获取弹簧自定义属性值。

            Args:
                index (int): 自定义属性索引
                default_val: 默认返回值（当属性无效时）
                valid_range: 有效性范围校验（如min=0, max=100）

            Returns:
                float: 属性值或default_val（当值超出有效范围时）

            Note:
                - 内核属性槽的“未设置”标记是 ``ZML_ATTR_INF = 1e200``（``zml/attr.h``），
                  未设置的槽读出来就是 1e200，一般会落在 ``valid_range`` 之外，于是返回
                  ``default_val``。
                - ``valid_range`` 由 :func:`zmlx.exts._utils.attr_in_range` 处理：缺省范围是
                  ``[-1e100, 1e100]``；``min`` / ``max`` 是已弃用别名（会发
                  ``DeprecationWarning``），新代码用 ``left`` / ``right``。
                - ``index is None`` 直接返回 ``default_val``。

            Modified by DeepSeek, 2026-11-20: 补 1e200 未设置标记、attr_in_range 的缺省范围与
            min/max 弃用别名、index is None 的行为（原仅 Args/Returns）。
            """
            if index is None:
                return default_val
            value = core.springsys_get_spring_attr(self.model.handle,
                                                   self.index, index)
            if attr_in_range(value, **valid_range):
                return value
            else:
                return default_val

        core.use(None, 'springsys_set_spring_attr',
                 c_void_p, c_size_t,
                 c_size_t, c_double)

        def set_attr(self, index, value):
            """
            设置弹簧自定义属性值。

            Args:
                index (int): 自定义属性索引
                value (float): 新属性值（设为None时重置为默认值1e200）

            Returns:
                Spring: 自身实例，支持链式调用

            Note:
                - ``value=None`` 时写入 1e200（即“未设置”标记 ``ZML_ATTR_INF``），不是插值。
                - 内核只接受 ``index < ZML_ATTR_NMAX = 1000``，更大的索引被**静默忽略**；
                  ``index is None`` 时本方法直接返回 ``self``。
                - 属性只是随弹簧一起序列化的用户数据，内核不会自动解释（
                  ``apply_k_reduction`` / ``adjust_len0`` 会把某个槽当作阈值/系数用）。

            Modified by DeepSeek, 2026-11-20: 补 1e200 的含义、index < 1000 的上限与
            “内核不解释属性”的说明。
            """
            if index is None:
                return self
            if value is None:
                value = 1.0e200
            core.springsys_set_spring_attr(
                self.model.handle, self.index, index, value)
            return self

    class Damper(Object):
        """
        阻尼器元件，连接两个实际节点并施加粘性阻力。

        Args:
            model (SpringSys): 所属弹簧系统实例
            index (int): 阻尼器索引（需满足 0 <= index < model.damper_number）

        Raises:
            AssertionError: 当参数类型或索引范围不合法时抛出

        Note:
            - 只能连接实际节点(Node)，连接VirtualNode会导致断言失败
            - 阻尼力方向与节点相对速度方向相反

              C++ 对应 ``zml/spring_sys/damper.h`` 的 ``damper_ty``：一条 ``link_ty``（两个
              实节点编号）+ 一个粘性系数 ``vis``（N·s/m，内核夹到 ``[0, 1e20]``，初值 0）。
              ⚠️ 它**不修改** ``Node.force``：:meth:`SpringSys.apply_dampers` 沿两节点连线
              方向对速度做解析衰减（``zml/spring_sys/iterate.h`` + ``zml/slowdown.h``），
              只改速度分量。

        Modified by DeepSeek, 2026-11-20: 纠正“施加粘性阻力”的实现方式 —— 实际作用于速度
        而非 node.force；补 C++ 出处、vis 单位与夹取范围（原 Note 末条保留原意）。
        """

        def __init__(self, model, index):
            assert isinstance(model, SpringSys)
            assert isinstance(index, int)
            assert index < model.damper_number
            self.model = model
            self.index = index

        core.use(None, 'springsys_set_damper_link',
                 c_void_p, c_size_t,
                 c_size_t, c_size_t)
        core.use(c_size_t, 'springsys_get_damper_link',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(c_size_t, 'springsys_get_damper_link_n',
                 c_void_p, c_size_t)

        @property
        def nodes(self):
            """
            获取/设置连接的实际节点对。

            Returns:
                tuple[Node, Node]|(None, None): 当前连接的节点元组，
                无效时返回(None, None)

            Note:
                C++ 用 ``link.first != link.second`` 判断“是否已连接”
                （``springsys_get_damper_link_n``）；新建阻尼器的 link 是 ``(0, 0)``，两端
                相等，所以返回 ``(None, None)``（不是 ``(Node(0), Node(0))``）。

            Modified by DeepSeek, 2026-11-20: 补 (None, None) 的判定依据与默认 link (0, 0)。
            """
            n = core.springsys_get_damper_link_n(self.model.handle, self.index)
            if n != 2:
                return None, None

            i0 = core.springsys_get_damper_link(
                self.model.handle, self.index, 0)
            i1 = core.springsys_get_damper_link(
                self.model.handle, self.index, 1)

            return self.model.get_node(i0), self.model.get_node(i1)

        @nodes.setter
        def nodes(self, value):
            """
            设置连接的实际节点对。

            Args:
                value (tuple[Node, Node]): 包含两个Node实例的元组

            Raises:
                AssertionError: 当节点类型错误、属于不同系统或索引相同时抛出
                AttributeError: ⚠️ 当前实现用 ``value[0].handle`` 做“属于同一模型”的校验，
                    但 :class:`SpringSys.Node` 没有 ``handle`` 属性；默认（未加 ``-O``）调用
                    会先抛 ``AttributeError``。这是 Python 侧的缺陷（正确写法应比较
                    ``value[0].model.handle``）。

            Note:
                C++ ``set_damper_link`` 还会校验两个编号 < ``node_number`` 且不相等。

            Modified by DeepSeek, 2026-11-20: 补 AttributeError 缺陷（Node 无 handle）、
            C++ 的编号校验。
            """
            assert len(value) == 2
            assert isinstance(value[0], SpringSys.Node)
            assert isinstance(value[1], SpringSys.Node)
            assert value[0].handle == self.model.handle
            assert value[1].handle == self.model.handle
            assert value[0].index != value[1].index
            core.springsys_set_damper_link(
                self.model.handle, self.index, value[0].index, value[1].index)

        core.use(None, 'springsys_set_damper_vis',
                 c_void_p, c_size_t, c_double)
        core.use(c_double, 'springsys_get_damper_vis',
                 c_void_p, c_size_t)

        @property
        def vis(self):
            """
            获取当前粘性阻尼系数。

            Returns:
                float: 阻尼系数值，单位 N·s/m（即 N/(m/s)）

            Note:
                内核初值 0；``set_vis`` 夹到 ``[0, 1e20]``（``zml/spring_sys/damper.h``）。

            Modified by DeepSeek, 2026-11-20: 补单位、初值与夹取范围。
            """
            return core.springsys_get_damper_vis(
                self.model.handle, self.index)

        @vis.setter
        def vis(self, value):
            """
            设置粘性阻尼系数。

            Args:
                value (float): 新阻尼系数值，单位 N·s/m；内核夹到 ``[0, 1e20]``。

            Note:
                只在 :meth:`SpringSys.apply_dampers` 里使用（沿连线方向衰减相对速度），
                不会写进 ``Node.force``。

            Modified by DeepSeek, 2026-11-20: 补单位、夹取范围与作用位置。
            """
            core.springsys_set_damper_vis(
                self.model.handle, self.index, value)

    core.use(c_void_p, 'new_springsys')
    core.use(None, 'del_springsys', c_void_p)

    def __init__(self, path=None, handle=None):
        """
        初始化弹簧系统实例。

        Args:
            path (str, optional): 序列化文件路径，当handle为None时有效
            handle (c_void_p, optional): 已有系统句柄，用于包装已有对象

        Note:
            当handle为None时会创建新系统，若指定path参数则从文件加载

            新建系统是空的（没有 Node / VirtualNode / Spring / Damper）；``handle`` 提供了
            只包装、不接管所有权。``path`` 非字符串时静默忽略；给 ``path`` 而文件不存在时
            由 :meth:`load` 的 ``check_ipath`` 抛 ``AssertionError``。

        Modified by DeepSeek, 2026-11-20: 补新建为空系统、handle 不接管所有权、path 非字符串
        静默忽略与文件不存在的异常类型。
        """
        super().__init__(handle, core.new_springsys,
                         core.del_springsys)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self):
        return (
            f'{type(self).__name__}(handle={int(self.handle)}, '
            f'node_n={self.node_number}, '
            f'virtual_node_n={self.virtual_node_number}, '
            f'spring_n={self.spring_number})')

    @staticmethod
    def virtual_x(node):
        """
        创建x轴方向的位置线性表达式。

        Args:
            node (Node|VirtualNode): 实际或虚拟节点

        Returns:
            LinearExpr: x轴位置表达式

        Note:
            实节点走 ``LinearExpr.create(node.index * 3 + 0)``，即「第 ``node.index`` 个节点
            的 x 自由度」这个自变量；虚拟节点直接返回其 x 表达式。DOF 编号规则见
            ``zml/spring_sys/iterate.h`` 的 ``get_dof``。

        Modified by DeepSeek, 2026-11-20: 补 DOF 编号 node*3+0 的由来与虚拟节点的直通行为。
        """
        if isinstance(node, SpringSys.VirtualNode):
            return node.x
        if isinstance(node, SpringSys.Node):
            node = node.index
        return LinearExpr.create(node * 3 + 0)

    @staticmethod
    def virtual_y(node):
        """
        创建y轴方向的位置线性表达式。

        Args:
            node (Node|VirtualNode): 实际或虚拟节点

        Returns:
            LinearExpr: y轴位置表达式

        Note:
            实节点走 ``LinearExpr.create(node.index * 3 + 1)``。

        Modified by DeepSeek, 2026-11-20: 补 DOF 编号 node*3+1。
        """
        if isinstance(node, SpringSys.VirtualNode):
            return node.y
        if isinstance(node, SpringSys.Node):
            node = node.index
        return LinearExpr.create(node * 3 + 1)

    @staticmethod
    def virtual_z(node):
        """
        创建z轴方向的位置线性表达式。

        Args:
            node (Node|VirtualNode): 实际或虚拟节点

        Returns:
            LinearExpr: z轴位置表达式

        Note:
            实节点走 ``LinearExpr.create(node.index * 3 + 2)``。

        Modified by DeepSeek, 2026-11-20: 补 DOF 编号 node*3+2。
        """
        if isinstance(node, SpringSys.VirtualNode):
            return node.z
        if isinstance(node, SpringSys.Node):
            node = node.index
        return LinearExpr.create(node * 3 + 2)

    core.use(None, 'springsys_save',
             c_void_p, c_char_p)

    def save(self, path):
        """
        序列化保存系统状态到文件。

        Args:
            path (str): 保存路径，扩展名决定格式：
                - .txt: 跨平台文本格式（不可读）
                - .xml: 可读XML格式（体积大速度慢）
                - 其他: 二进制格式（最快最小，但跨平台不兼容）

        Note:
            自动创建父目录，二进制格式在Windows/Linux之间不兼容

            C++ 侧是 ``archive::write(path, *p_self)``（导出 ``springsys_save``），序列化
            ``nodes`` / ``virtual_nodes`` / ``springs`` / ``dampers`` / ``attrs``
            （``zml/spring_sys/model.h``）；非字符串路径静默忽略。

        Modified by DeepSeek, 2026-11-20: 补序列化字段与 C++ 出处、非字符串静默忽略。
        """
        if isinstance(path, str):
            assert isinstance(path, str)
            make_parent(path)
            core.springsys_save(self.handle, make_c_char_p(path))

    core.use(None, 'springsys_load',
             c_void_p, c_char_p)

    def load(self, path):
        """
        从文件加载序列化系统状态。

        Args:
            path (str): 文件路径，格式由扩展名决定（参考save方法说明）

        Raises:
            AssertionError: 路径不是字符串或文件不存在（``check_ipath`` 用 assert）。
            RuntimeError: 内核读文件失败（``ZML_CATCH`` → 错误队列 → ``check_error``）。

        Note:
            加载前会验证文件路径有效性

            加载会整体替换当前的节点 / 虚拟节点 / 弹簧 / 阻尼器 / 自定义属性；非字符串
            路径静默忽略。导出函数是 ``springsys_load``。

        Modified by DeepSeek, 2026-11-20: 补 Raises（原无）、整体替换语义与 C++ 导出名。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.springsys_load(self.handle, make_c_char_p(path))

    core.use(None, 'springsys_print_node_pos',
             c_void_p, c_char_p)

    def print_node_pos(self, path):
        """
        将节点坐标输出到指定文件。

        Args:
            path (str): 输出文件路径

        Note:
            文件格式为每行包含一个节点的x,y,z坐标，空格分隔

            ⚠️ 实际是 **制表符**（``\\t``）分隔，不是空格；每个节点一行，共
            ``node_number`` 行，坐标保留 C++ ``to_string`` 的默认精度
            （``zml/dll/exports/springsys.h`` 的 ``springsys_print_node_pos``）。

        Modified by DeepSeek, 2026-11-20: 纠正“空格分隔”为制表符分隔，并补行数与精度说明。
        """
        assert isinstance(path, str)
        core.springsys_print_node_pos(self.handle, make_c_char_p(path))

    def iterate(self, dt, dynsys, solver):
        """
        执行系统动力学迭代。

        Args:
            dt (float): 时间步长（单位：秒）
            dynsys (DynSys): 动态系统实例，用于存储状态变量
            solver (Solver): 微分方程求解器

        Note:
            迭代过程包含以下步骤：
            1、尝试创建DynSys(只有当DynSys的size不正确的时候才去更新)
            2、更新DynSys (借助给定的solver)
            3、从DynSys读取数据，更新弹簧各个Node的位置和速度

            具体（对应 ``zml/spring_sys/iterate.h``）：

            1. ``dynsys.size != node_number * 3`` 时先 ``dynsys.size = node_number * 3``
               并调用 :meth:`export_p2f` 重建刚度表达式；**size 相等时不会重建** ——
               也就是说 ``k`` / ``len0`` / ``link`` / ``node.force`` 改了之后，必须自己再调
               一次 :meth:`export_p2f`，否则线性问题仍是旧的。
            2. :meth:`export_mas_pos_vel`：把每个 Node 的 mass / pos / vel 写进 DynSys。
            3. ``dynsys.iterate(dt, solver)``：一次隐式位置 + 半隐式速度的求解。
            4. :meth:`update_pos_vel`：把解回写到 Node 的 pos / vel。
            5. :meth:`apply_dampers`：用阻尼器沿连线方向衰减速度（``dt`` 参与）。

        Returns:
            None（``dynsys.iterate`` 的状态码被丢弃；求解失败不会从本方法返回）。

        Raises:
            AssertionError: ``dynsys`` 不是 :class:`DynSys`。
            RuntimeError: 内核错误（含求解器内部异常）。

        Note（续）:
            - 调用前务必给所有 Node 设 ``mass``（默认 1e-50，几乎等于没有质量），并且把
              ``force`` / 边界（``modify_pos``、大质量）配置好。
            - 一个 ``dynsys`` 只能配一个 SpringSys（size 必须等于 ``3*node_number``）。

        Modified by DeepSeek, 2026-11-20: 把原来 3 行步骤展开为 5 步 C++ 流程，并强调
        “p2f 只在 size 变化时重建”、Returns 为 None、异常与配套约束（原有 3 步保留）。
        """
        assert isinstance(dynsys, DynSys)
        if dynsys.size != self.node_number * 3:
            dynsys.size = self.node_number * 3
            self.export_p2f(dynsys)
        self.export_mas_pos_vel(dynsys)
        dynsys.iterate(dt, solver)
        self.update_pos_vel(dynsys)
        self.apply_dampers(dt)

    core.use(c_size_t, 'springsys_get_node_n',
             c_void_p)

    @property
    def node_number(self):
        """
        获取实际节点数量。

        Returns:
            int: 当前系统内实际节点总数
        """
        return core.springsys_get_node_n(self.handle)

    core.use(c_size_t, 'springsys_get_virtual_node_n',
             c_void_p)

    @property
    def virtual_node_number(self):
        """
        获取虚拟节点数量。

        Returns:
            int: 当前系统内虚拟节点总数
        """
        return core.springsys_get_virtual_node_n(self.handle)

    core.use(c_size_t, 'springsys_get_spring_n',
             c_void_p)

    @property
    def spring_number(self):
        """
        获取弹簧元件数量。

        Returns:
            int: 当前系统内弹簧总数
        """
        return core.springsys_get_spring_n(self.handle)

    core.use(c_size_t, 'springsys_get_damper_n',
             c_void_p)

    @property
    def damper_number(self):
        """
        获取阻尼器元件数量。

        Returns:
            int: 当前系统内阻尼器总数
        """
        return core.springsys_get_damper_n(self.handle)

    def get_node(self, index):
        """
        通过索引获取实际节点对象。

        Args:
            index (int): 节点索引（0 <= index < node_number）

        Returns:
            Node|None: 节点对象，索引无效时返回None

        Note:
            支持负索引（``-1`` = 最后一个）；越界返回 ``None``。返回的是 ``model + index``
            的轻量视图，不复制数据。

        Modified by DeepSeek, 2026-11-20: 补负索引、越界与视图语义。
        """
        index = get_index(index, self.node_number)
        if index is not None:
            return SpringSys.Node(self, index)
        else:
            return None

    def get_virtual_node(self, index):
        """
        通过索引获取虚拟节点对象。

        Args:
            index (int): 虚拟节点索引（0 <= index < virtual_node_number）

        Returns:
            VirtualNode|None: 虚拟节点对象，索引无效时返回None

        Note:
            支持负索引；越界返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界。
        """
        index = get_index(index, self.virtual_node_number)
        if index is not None:
            return SpringSys.VirtualNode(self, index)
        else:
            return None

    def get_spring(self, index):
        """
        通过索引获取弹簧对象。

        Args:
            index (int): 弹簧索引（0 <= index < spring_number）

        Returns:
            Spring|None: 弹簧对象，索引无效时返回None

        Note:
            支持负索引；越界返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界。
        """
        index = get_index(index, self.spring_number)
        if index is not None:
            return SpringSys.Spring(self, index)
        else:
            return None

    def get_damper(self, index):
        """
        通过索引获取阻尼器对象。

        Args:
            index (int): 阻尼器索引（0 <= index < damper_number）

        Returns:
            Damper|None: 阻尼器对象，索引无效时返回None

        Note:
            支持负索引；越界返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 补负索引与越界。
        """
        index = get_index(index, self.damper_number)
        if index is not None:
            return SpringSys.Damper(self, index)
        else:
            return None

    @property
    def nodes(self) -> Iterable['SpringSys.Node']:
        """
        实际节点迭代器。

        Returns:
            Iterator[Node]: 遍历所有实际节点的迭代器
        """
        return Iterator(self, self.node_number,
                        lambda m, ind: m.get_node(ind))

    @property
    def virtual_nodes(self) -> Iterable['SpringSys.VirtualNode']:
        """
        虚拟节点迭代器。

        Returns:
            Iterator[VirtualNode]: 遍历所有虚拟节点的迭代器
        """
        return Iterator(self, self.virtual_node_number,
                        lambda m, ind: m.get_virtual_node(ind))

    @property
    def springs(self) -> Iterable['SpringSys.Spring']:
        """
        弹簧元件迭代器。

        Returns:
            Iterator[Spring]: 遍历所有弹簧的迭代器
        """
        return Iterator(self, self.spring_number,
                        lambda m, ind: m.get_spring(ind))

    @property
    def dampers(self) -> Iterable['SpringSys.Damper']:
        """
        阻尼器元件迭代器。

        Returns:
            Iterator[Damper]: 遍历所有阻尼器的迭代器
        """
        return Iterator(self, self.damper_number,
                        lambda m, ind: m.get_damper(ind))

    core.use(c_size_t, 'springsys_add_node',
             c_void_p)

    def add_node(self, pos=None, vel=None, force=None, mass=None):
        """
        创建新实际节点并设置初始参数。

        Args:
            pos (list[float], optional): 初始位置 [x,y,z]（单位：米）
            vel (list[float], optional): 初始速度 [vx,vy,vz]（单位：米/秒）
            force (list[float], optional): 初始受力 [fx,fy,fz]（单位：牛）
            mass (float, optional): 节点质量（单位：千克）

        Returns:
            Node: 新建节点实例

        Note:
            未给的参数保留内核默认值：pos / vel / force = 0、**mass = 1e-50**
            （``zml/spring_sys/node.h`` 的空构造）。``mass`` 会被夹到 ``[1e-50, 1e100]``；
            pos / vel / force 每个分量要求有限且 ``|v| < 1e20``，否则 C++ 断言失败。
            编号 = 添加前的 :attr:`node_number`。

        Modified by DeepSeek, 2026-11-20: 补默认值（尤其 mass = 1e-50）、夹取/上限与编号规则。
        """
        node = self.get_node(core.springsys_add_node(self.handle))
        if node is not None:
            if pos is not None:
                node.pos = pos
            if vel is not None:
                node.vel = vel
            if force is not None:
                node.force = force
            if mass is not None:
                node.mass = mass
        return node

    core.use(c_size_t, 'springsys_add_virtual_node',
             c_void_p)

    def add_virtual_node(self, node=None, x=None, y=None, z=None):
        """
        添加一个虚拟节点，并返回虚拟节点对象

        Args:
            node (Node, optional): 基于实际节点创建位置表达式
            x (LinearExpr, optional): 直接设置x轴表达式
            y (LinearExpr, optional): 直接设置y轴表达式
            z (LinearExpr, optional): 直接设置z轴表达式

        Returns:
            VirtualNode: 新建虚拟节点实例

        Note:
            添加一个虚拟节点，并返回虚拟节点对象。当给定参数node时，
            则在该node的位置创建一个虚拟节点。
            或者，给定x、y、z三个参数，则会分别对虚拟节点的x、y和z进行具体配置。

            - 给 ``node`` 相当于 ``virtual_x/y/z(node)``（三个轴都指向该节点的 DOF）；
              ``node`` 只接受 :class:`SpringSys.Node`（assert）。
            - 同时给 ``node`` 和 ``x/y/z`` 时，先按 ``node`` 初始化，再被 ``x/y/z`` 覆盖。
            - 未配置的轴保持内核默认：空表达式（常数 0），即该轴位置恒为 0。
            - 编号 = 添加前的 :attr:`virtual_node_number`。

        Modified by DeepSeek, 2026-11-20: 在原 Note 之后补三类参数的关系、覆盖顺序、
        未配置轴的默认值与编号规则。
        """
        virtual_node = self.get_virtual_node(
            core.springsys_add_virtual_node(self.handle))
        if virtual_node is not None:
            if node is not None:
                assert isinstance(node, SpringSys.Node)
                virtual_node.x = SpringSys.virtual_x(node)
                virtual_node.y = SpringSys.virtual_y(node)
                virtual_node.z = SpringSys.virtual_z(node)
            if x is not None:
                assert isinstance(x, LinearExpr)
                virtual_node.x = x
            if y is not None:
                assert isinstance(y, LinearExpr)
                virtual_node.y = y
            if z is not None:
                assert isinstance(z, LinearExpr)
                virtual_node.z = z
        return virtual_node

    core.use(c_size_t, 'springsys_add_spring', c_void_p)

    def add_spring(self, virtual_nodes=None, len0=None, k=None):
        """
        创建并配置新弹簧元件。

        Args:
            virtual_nodes (tuple, optional): 连接的虚拟节点对，支持以下类型：
                - (VirtualNode, VirtualNode): 直接使用现有虚拟节点
                - (Node, Node): 自动转换为对应虚拟节点
            len0 (float, optional): 弹簧初始长度（单位：米），未设置时保留默认值
            k (float, optional): 刚度系数（单位：牛/米），未设置时保留默认值

        Returns:
            Spring: 新建弹簧实例

        Raises:
            AssertionError: 当节点类型不符合要求时抛出

        Note:
            当传入Node实例时会自动创建对应的虚拟节点

            ⚠️ 每传一个 Node 都会 **新建一个 VirtualNode**（不是复用），成批建弹簧时建议
            先自己 ``add_virtual_node`` 再传 VirtualNode。未给的 ``len0`` / ``k`` 保留内核
            默认值 0（``k = 0`` 的弹簧不产生力）。编号 = 添加前的 :attr:`spring_number`。

        Modified by DeepSeek, 2026-11-20: 补“每次为 Node 新建 VirtualNode”的坑、默认 0 与
        编号规则（原 Note 保留）。
        """
        spring = self.get_spring(core.springsys_add_spring(self.handle))
        if spring is not None:
            if virtual_nodes is not None:
                assert len(virtual_nodes) == 2
                a = virtual_nodes[0]
                b = virtual_nodes[1]
                if isinstance(a, SpringSys.Node):
                    a = self.add_virtual_node(node=a)
                if isinstance(b, SpringSys.Node):
                    b = self.add_virtual_node(node=b)
                assert (isinstance(a, SpringSys.VirtualNode) and
                        isinstance(b, SpringSys.VirtualNode))
                spring.virtual_nodes = (a, b)
            if len0 is not None:
                spring.len0 = len0
            if k is not None:
                spring.k = k
        return spring

    core.use(c_size_t, 'springsys_add_damper',
             c_void_p)

    def add_damper(self, nodes=None, vis=None):
        """
        创建并配置新阻尼器元件。

        Args:
            nodes (tuple[Node, Node]): 连接的实际节点对
            vis (float, optional): 粘性阻尼系数（单位：牛/(米/秒)），
                未设置时保留默认值

        Returns:
            Damper: 新建阻尼器实例

        Raises:
            AssertionError: 当节点类型不符合要求时抛出
            AttributeError: ⚠️ 给 ``nodes`` 时，``Damper.nodes`` 的 setter 当前会访问不存在的
                ``Node.handle``，默认（未加 ``-O``）会抛 ``AttributeError``（见
                :attr:`Damper.nodes` 的说明）。

        Note:
            必须连接实际节点(Node)，连接虚拟节点会导致断言失败

            未给的 ``vis`` 保留内核默认值 0（等于没有阻尼）；编号 = 添加前的
            :attr:`damper_number`。

        Modified by DeepSeek, 2026-11-20: 补 AttributeError 缺陷、vis 默认 0 与编号规则
        （原 Note 保留）。
        """
        damper = self.get_damper(core.springsys_add_damper(self.handle))
        if damper is not None:
            if nodes is not None:
                damper.nodes = nodes
            if vis is not None:
                damper.vis = vis
        return damper

    core.use(None, 'springsys_modify_vel',
             c_void_p, c_double)

    def modify_vel(self, scale):
        """
        全局调整节点运动速度。

        Args:
            scale (float): 速度缩放系数（范围：0.0-1.0）

        Note:
            将所有实际节点的速度向量乘以该系数，用于模拟能量耗散

            C++ ``springsys_modify_vel`` 先用 ``get_modified(scale, 0, 1)`` **夹到 [0, 1]**
            （``zml/get_modified.h``），再对每个节点 ``vel *= scale``；所以传 >1 不会加速，
            传负数会变成 0。``scale = 1`` 是无操作。

        Modified by DeepSeek, 2026-11-20: 补 [0,1] 夹取、逐节点乘速度与 scale=1 的无操作语义。
        """
        core.springsys_modify_vel(self.handle, scale)

    core.use(None, 'springsys_get_pos',
             c_void_p, c_void_p, c_void_p, c_void_p)

    def get_pos(self, x=None, y=None, z=None):
        """
        获取所有实际节点的坐标数据。

        Args:
            x (Vector, optional): 用于存储x坐标的向量，未提供时自动创建
            y (Vector, optional): 用于存储y坐标的向量，未提供时自动创建
            z (Vector, optional): 用于存储z坐标的向量，未提供时自动创建

        Returns:
            tuple[Vector, Vector, Vector]: 包含x,y,z坐标向量的元组

        Note:
            返回向量长度等于节点数量，坐标单位：米

            C++ 会先 ``clear()`` 再逐个 ``push_back``，所以传入的 Vector 里原有内容会被
            丢弃、长度变成 :attr:`node_number`（``zml/dll/exports/springsys.h``）。

        Modified by DeepSeek, 2026-11-20: 补传入 Vector 会被 clear/重填、长度与单位。
        """
        if not isinstance(x, Vector):
            x = Vector()
        if not isinstance(y, Vector):
            y = Vector()
        if not isinstance(z, Vector):
            z = Vector()
        core.springsys_get_pos(self.handle, x.handle, y.handle, z.handle)
        return x, y, z

    core.use(None, 'springsys_get_len',
             c_void_p, c_void_p)

    def get_len(self, buffer=None):
        """
        获取所有弹簧的当前长度。

        Args:
            buffer (Vector, optional): 用于存储长度的向量，未提供时自动创建

        Returns:
            Vector: 包含所有弹簧长度的向量，单位：米

        Note:
            向量索引与弹簧索引一一对应

            C++ 会把 Vector resize 到 :attr:`spring_number` 再逐个求值；长度用两个
            VirtualNode 的表达式代入**当前**节点位置计算（``get_spring_len``）。

        Modified by DeepSeek, 2026-11-20: 补 resize 语义与“按当前节点位置求值”。
        """
        if not isinstance(buffer, Vector):
            buffer = Vector()
        core.springsys_get_len(self.handle, buffer.handle)
        return buffer

    core.use(None, 'springsys_get_k',
             c_void_p, c_void_p)

    def get_k(self, buffer=None):
        """
        获取所有弹簧的刚度系数。

        Args:
            buffer (Vector, optional): 用于存储刚度的向量，未提供时自动创建

        Returns:
            Vector: 包含所有弹簧刚度系数的向量，单位：牛/米

        Note:
            C++ 把 Vector resize 到 :attr:`spring_number` 后逐个拷贝 ``spring.k``。

        Modified by DeepSeek, 2026-11-20: 补 resize 语义与取值来源。
        """
        if not isinstance(buffer, Vector):
            buffer = Vector()
        core.springsys_get_k(self.handle, buffer.handle)
        return buffer

    core.use(None, 'springsys_set_k',
             c_void_p, c_void_p)

    def set_k(self, k):
        """
        批量设置所有弹簧的刚度系数。

        Args:
            k (Vector): 包含新刚度系数的向量，长度必须等于弹簧数量

        Note:
            向量索引必须与弹簧索引严格对应

            ⚠️ C++ 只遍历 ``min(弹簧数, 向量长度)`` 个，并且**只接受 > 0 的值**：
            ``k[i] <= 0`` 的弹簧保持原刚度（``zml/spring_sys/model.h`` 的 ``set_k``）。
            改完之后要重新 :meth:`export_p2f`。

        Modified by DeepSeek, 2026-11-20: 补 min(count) 截断、非正值被忽略与需重新导出。
        """
        assert isinstance(k, Vector)
        core.springsys_set_k(self.handle, k.handle)

    core.use(None, 'springsys_get_len0',
             c_void_p, c_void_p)

    def get_len0(self, buffer=None):
        """
        获取所有弹簧的初始长度。

        Args:
            buffer (Vector, optional): 用于存储长度的向量，未提供时自动创建

        Returns:
            Vector: 包含所有弹簧初始长度的向量，单位：米

        Note:
            向量索引与弹簧索引一一对应

            C++ 把 Vector resize 到 :attr:`spring_number` 后逐个拷贝 ``spring.len0``。

        Modified by DeepSeek, 2026-11-20: 补 resize 语义与取值来源。
        """
        if not isinstance(buffer, Vector):
            buffer = Vector()
        core.springsys_get_len0(self.handle, buffer.handle)
        return buffer

    core.use(None, 'springsys_set_len0',
             c_void_p, c_void_p)

    def set_len0(self, len0):
        """
        批量设置所有弹簧的初始长度。

        Args:
            len0 (Vector): 包含新初始长度的向量，长度必须等于弹簧数量

        Note:
            向量索引必须与弹簧索引严格对应

            ⚠️ C++ 只遍历 ``min(弹簧数, 向量长度)`` 个，并且**只接受 > 0 的值**：
            ``len0[i] <= 0`` 的弹簧保持原长度（``zml/spring_sys/model.h`` 的 ``set_len0``）。
            单根弹簧的 setter 则允许 0（会夹到 ``[0, 1e20]``）。

        Modified by DeepSeek, 2026-11-20: 补 min(count) 截断、非正值被忽略与单根 setter 的差异。
        """
        assert isinstance(len0, Vector)
        core.springsys_set_len0(self.handle, len0.handle)

    core.use(c_size_t, 'springsys_apply_k_reduction',
             c_void_p, c_size_t)

    def apply_k_reduction(self, sa_tmax):
        """
        根据张力阈值实施刚度折减。

        Args:
            sa_tmax (int): 弹簧自定义属性索引，代表最大承受张力（单位：牛）

        Returns:
            int: 发生刚度折减的弹簧数量

        Note:
            当弹簧张力超过该属性值时，刚度将调整为原值的1%

            - ⚠️ C++ 实际是 ``k *= 0.00001``，即折减为原值的 **1e-5**（0.001%），不是 1%
              （``zml/spring_sys/apply_k_reduction.h``）。
            - 阈值来自 ``spring.get_attr(sa_tmax)``：若 ``<= 0`` 或 ``>= 1e30``（含未设置的
              1e200）则跳过该弹簧；张力用 ``k*(当前长度-len0)`` 计算，且只对**张力为正**
              超过阈值的情况折减。
            - 折减直接改弹簧刚度，之后需要重新 :meth:`export_p2f`。

        Modified by DeepSeek, 2026-11-20: 纠正折减比例（1% → 1e-5），补阈值有效性、
        正张力条件与需重新 export_p2f。
        """
        return core.springsys_apply_k_reduction(self.handle, sa_tmax)

    core.use(None, 'springsys_adjust_len0',
             c_void_p, c_size_t)

    def adjust_len0(self, sa_times):
        """
        根据属性值调整弹簧初始长度。

        Args:
            sa_times (int): 弹簧自定义属性索引，代表长度调整系数

        Note:
            - 仅当属性值在[0.5, 2.0]范围内时生效
            - 新长度 = 原长度 × 调整系数
            - 超出范围的调整系数会被自动忽略

            ⚠️ C++ 的判据是**严格不等号** ``0.5 < times < 2.0``（端点不生效），且未设置
            （=1e200）的槽也会被忽略（``zml/spring_sys/model.h`` 的 ``adjust_len0``）。
            调整后需重新 :meth:`export_p2f`。

        Modified by DeepSeek, 2026-11-20: 纠正区间端点的开闭（严格不等号），补未设置槽与
        需重新 export_p2f（原 Note 3 条保留）。
        """
        core.springsys_adjust_len0(self.handle, sa_times)

    core.use(None, 'springsys_export_mas_pos_vel',
             c_void_p, c_void_p)

    def export_mas_pos_vel(self, dynsys):
        """
        导出节点物理量到动态系统。

        Args:
            dynsys (DynSys): 目标动态系统实例

        Note:
            导出数据包含：
            - 节点质量（单位：千克）
            - 节点位置（单位：米）
            - 节点速度（单位：米/秒）
            应在每个时间步开始时调用

            DOF 映射是 ``idx = node_id*3 + dim``；C++ 要求
            ``dynsys.size() == node_number*3``，否则触发内核断言（``zml/spring_sys/iterate.h``）。
            本方法**不**改 ``p2f``，刚度表达式的重建由 :meth:`export_p2f` 负责。

        Modified by DeepSeek, 2026-11-20: 补 DOF 映射、size 必须等于 3*node_number 与
        “不改 p2f”的边界（原 4 行保留）。
        """
        core.springsys_export_mas_pos_vel(self.handle, dynsys.handle)

    core.use(None, 'springsys_export_p2f',
             c_void_p, c_void_p)

    def export_p2f(self, dynsys):
        """
        将弹簧系统的刚度矩阵导出到动态系统。

        Args:
            dynsys (DynSys): 目标动态系统实例，用于存储刚度矩阵

        Note:
            - 当系统发生显著变形时需要调用此方法
            - 更新动态系统的系数矩阵P和力向量F
            - 应在每个时间步开始前调用以确保矩阵最新

            实际做法（C++ ``spring_sys::export_p2f``）：先对每个 DOF 把 ``p2f`` 清空
            （``reset(0)``）然后 ``c = node.force[dim]``，再把每根弹簧的力在当前状态下
            线性化（``create_spring_force``）后**累加**到相关 DOF 的表达式里，最后
            ``merge_and_remove_idle``。所以：

            - ``p2f`` 的常数项来自 ``node.force``（外力）＋ 弹簧在当前位移下的常数贡献；
            - ``k`` / ``len0`` / ``link`` / ``force`` 改了之后**必须**重调本方法，
              :meth:`iterate` 只在 ``dynsys.size`` 变化时才自动调；
            - ``dynsys.size`` 必须等于 ``node_number*3``；
            - ``k <= 1e-50`` 的弹簧不产生力（表达式为空）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 的实际组装过程（reset → 外力 → 逐弹簧线性化
        累加 → merge）、哪些改动需要重调、size 要求与 k<=1e-50 的跳过（原 3 条保留）。
        """
        core.springsys_export_p2f(self.handle, dynsys.handle)

    core.use(None, 'springsys_update_pos_vel',
             c_void_p, c_void_p)

    def update_pos_vel(self, dynsys):
        """
        从动态系统读取数据更新节点位置和速度。

        Args:
            dynsys (DynSys): 动态系统实例，包含最新的状态变量

        Note:
            - 将动态系统中存储的位置和速度同步到所有实际节点
            - 应在每个时间步迭代完成后调用

            DOF 映射 ``idx = node_id*3 + dim``；C++ 要求
            ``dynsys.size() == node_number*3``，否则触发内核断言。只回写 pos / vel，
            不改 ``mass`` / ``force``。

        Modified by DeepSeek, 2026-11-20: 补 DOF 映射、size 要求与“只回写 pos/vel”。
        """
        core.springsys_update_pos_vel(self.handle, dynsys.handle)

    core.use(None, 'springsys_apply_dampers',
             c_void_p, c_double)

    def apply_dampers(self, dt):
        """
        应用阻尼器作用，计算粘性阻尼力并更新系统状态。

        Args:
            dt (float): 时间步长，单位：秒

        Note:
            - 根据阻尼器连接的节点速度差计算阻尼力
            - 阻尼力公式：F = vis * (v2 - v1)
            - 会直接修改节点的受力状态

            ⚠️ C++ 的实际实现**不修改** ``node.force``，而是直接在**速度**上做耗散
            （``zml/spring_sys/iterate.h`` 的 ``apply_dampers`` + ``zml/slowdown.h``）：

            1. 取两节点连线方向 ``dir = unit(pos1 - pos0)``；
            2. 把速度投影到 ``dir`` 上得到 ``v0`` / ``v1``，令 ``f = (v1 - v0)·vis``；
            3. 加速度为 ``a = f/m``，用
               ``get_velocity_after_slowdown_by_viscosity`` 解析衰减（半衰式
               ``v·0.5^(t/halfT)``，``halfT = 0.6931437·v/a``）；
            4. 把衰减后的沿轴速度差加回两个节点的速度向量。

            所以它是「按粘性系数沿连线方向衰减相对速度」，垂直方向分量不变；只在
            ``vis > 1e-20`` 且 link 有效时生效（``dt`` 参与衰减）。不设置 ``node.force``。

        Modified by DeepSeek, 2026-11-20: 纠正“修改节点受力状态”的说法 —— 实际修改速度；
        补 C++ 出处与四步实现（原 3 条保留）。
        """
        core.springsys_apply_dampers(self.handle, dt)

    core.use(None, 'springsys_modify_pos',
             c_void_p, c_size_t, c_double,
             c_double)

    def modify_pos(self, idim, left, right):
        """
        约束节点在指定维度的坐标范围。

        Args:
            idim (int): 维度索引 (0=x, 1=y, 2=z)
            left (float): 最小允许坐标值，None表示无下限
            right (float): 最大允许坐标值，None表示无上限

        Note:
            - 当坐标超出范围时会被自动截断到边界值
            - 设置left=right可固定节点在该维度的坐标
            - 默认边界值为±1e100（近似无约束）

            - ``left`` / ``right`` 都为 None 时本方法**直接返回**，不调用内核。
            - C++ ``spring_sys::modify_pos`` 在 ``left > right`` 时会先交换两者；``idim >=
              3`` 时直接返回（不报错）（``zml/spring_sys/iterate.h``）。
            - 只改位置、不改速度，也不改质量；固定边界更常用“大质量”或本方法。

        Modified by DeepSeek, 2026-11-20: 补双 None 直接返回、left>right 交换、idim>=3 忽略
        与“只改位置”（原 3 条保留）。
        """
        if left is None and right is None:
            return
        if left is None:
            left = -1e100
        if right is None:
            right = 1e100
        core.springsys_modify_pos(self.handle, idim, left, right)


class FemAlg:
    """
    二维有限元组装的静态工具类（C++ ``zml/dyn_sys/create2.h`` / ``add_strain2.h``，
    DLL 导出 ``zml/dll/exports/fem_alg.h``）。

    它把 ``Mesh3`` 的每个节点离散成 **2 个 DOF**（x、y 位移），用逐面的单元刚度矩阵组装出
    一个 :class:`DynSys`，供线弹性静力 / 动力计算使用（``zmlx/fem/`` 与 ``zmlx/demos/mech``
    就是这条路线）。质量按「面积 × 厚度 × 密度 ÷ 该面节点数」摊到节点上。

    Note:
        本类只有静态方法，没有实例状态；``model`` 的单位仍是 SI（m、kg、s、N）。

    Modified by DeepSeek, 2026-11-20: 补类文档（此前无），说明二维 2-DOF 离散、与
    ``zml/fem`` / ``zml/demos/mech`` 的关系与 C++ 出处。
    """

    core.use(None, 'fem_alg_create2',
             c_void_p, c_void_p, c_void_p, c_size_t,
             c_size_t, c_size_t)

    @staticmethod
    def create2(mesh: Mesh3, fa_den, fa_h, face_stiffs: Vector):
        """
        创建二维的动力学模型。 其中mesh为网格.

        Args:
            mesh: 网格对象，其中主要用到的是Face的数据
            fa_den: 密度属性ID
            fa_h: 厚度属性ID
            face_stiffs: 所有face的刚度矩阵

        Returns:
            动力学系统对象

        Note:
            对应 C++ ``dyn_sys::create2``（导出 ``fem_alg_create2``）：

            - ``model.size = mesh.node_number * 2``，DOF 编号 ``node_id*2 + dim``；
            - 初始 ``pos`` 取网格节点坐标、``vel = 0``；
            - 质量：对每个 Face 取 ``area * h * den / 该面节点数`` 摊给它的节点，同一个节点
              的 x / y 两个 DOF 用同一个质量；
            - ``p2f`` 先清零，再按 Face 累加单元刚度块：``layer = length / face_n`` 是每个面
              在 ``face_stiffs`` 里占用的长度，``dof = 面节点数*2``，要求
              ``dof*dof <= layer``；常数项写成 ``c -= k * 当前坐标``，使当前位形对应零应变；
            - 每个面都要有合法的 ``den``（``0 < den < 1e30``）与 ``h``（``0 <= h <= 1e10``），
              否则 C++ 断言失败。

            ``face_stiffs`` 是 :class:`~zmlx.exts._vec.Vector`（``double`` 数组），长度必须
            是 ``face_n`` 的整数倍。返回的 :class:`DynSys` 可直接
            ``iterate(dt, solver)``；需要加初应变时再调 :meth:`add_strain2`。

        Modified by DeepSeek, 2026-11-20: 补 DOF 布局、质量摊派公式、刚度块布局
        （layer / dof*dof）、den/h 的合法范围与“当前位形零应变”的常数项写法
        （原仅 4 行 Args/Returns）。
        """
        dyn = DynSys()
        core.fem_alg_create2(dyn.handle, mesh.handle,
                             ctypes.cast(face_stiffs.pointer, c_void_p),
                             face_stiffs.size,
                             fa_den, fa_h)
        return dyn

    core.use(None, 'fem_alg_add_strain2',
             c_void_p, c_void_p, c_void_p,
             c_size_t, c_size_t)

    @staticmethod
    def add_strain2(dyn, mesh, fa_strain, face_stiffs):
        """
        叠加初应变产生的等效节点力（二维）。

        Args:
            dyn (DynSys): 由 :meth:`create2` 建好的系统（``size == 2*mesh.node_number``）。
            mesh (Mesh3): 建 ``dyn`` 时用的同一网格。
            fa_strain: 面属性 ID，取该面的应变值（无量纲）。
            face_stiffs (Vector): 与 :meth:`create2` 相同的逐面刚度矩阵数组。

        Raises:
            AssertionError: ``dyn`` / ``mesh`` / ``face_stiffs`` 类型不符。
            RuntimeError: 内核断言失败（size 不匹配、应变超出 ``[-0.5, 0.5]``、
                ``length`` 不是 ``face_n`` 的整数倍等）。

        Note:
            对应 C++ ``dyn_sys::add_strain2``（导出 ``fem_alg_add_strain2``）：对每个 Face
            取应变 ``strain``，令位移 ``vp = [x*strain, y*strain]``（用网格节点原始坐标），
            算出内力 ``vf = K·vp``，再把 ``vf`` **加到** ``p2f`` 的常数项 ``c`` 上。因此可以
            反复调用以叠加不同的应变工况，不改变刚度系数、只改右端项。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无 Args/Raises/算法），说明
        应变位移构造、``vf = K·vp`` 与“只改常数项、可叠加”。
        """
        assert isinstance(dyn, DynSys)
        assert isinstance(mesh, Mesh3)
        assert isinstance(face_stiffs, Vector)
        core.fem_alg_add_strain2(dyn.handle, mesh.handle,
                                 ctypes.cast(face_stiffs.pointer, c_void_p),
                                 face_stiffs.size, fa_strain)
