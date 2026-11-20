"""线性求解器模块 (Linear Solvers).

提供 6 种 Eigen 稀疏线性求解器的 Python 封装:
- 直接法: SparseLU, SimplicialLDLT
- 迭代法: ConjugateGradient, ICCG (预条件 CG), BiCGSTAB, ILU-BiCGSTAB

所有求解器统一通过 C callback 模式与 zml.dll 通信:
  solver.fn   → C 函数指针 (FuncSol 类型)
  solver.ctx  → 上下文指针 (传递给 fn 的第一个参数)

使用示例:
    solver = ConjugateGradientSolver(tolerance=1e-10)
    err = solver.solve(rows, cols, vals, x, b)
    # 或将 fn/ctx 传递给需要 solver callback 的底层函数

C++ 对应（内核只读，定义在仓库根的 ``zml/`` 下）:
    抽象基类
        ``zml/linear_eqs/solver.h`` 的 ``solver_ty``：
        ``solve(n, nnz, rows, cols, vals, x, b, with_guess)``，返回 0 = 成功。
    fn/ctx 适配层
        ``zml/linear_eqs/c_solver.h`` 的 ``c_solver_ty``；它的 ``c_solve_fn`` 就是本模块
        的 :data:`FuncSol`。C++ 侧把 ``fn(ctx, ...)`` 原样转发给用户回调，``_Myfn`` 为空
        时返回 -1。⚠️ 内核里**没有**名为 ``C_Solver`` 的类，Python 侧也不需要对应类 ——
        直接把求解器实例的 :attr:`fn` / :attr:`ctx` 交给
        ``FlowSol.iterate(..., solver=...)`` / ``ThermalSol.iterate(..., solver=...)`` /
        ``DynSys.iterate(dt, solver=...)``（``Seepage.iterate`` 会转发给 ``FlowSol``）。
    具体实现（每个类一个头文件）
        ``sparse_lu_solver.h`` / ``simplicial_ldlt_solver.h`` / ``bicgstab_solver.h`` /
        ``cg_solver.h`` / ``iccg_solver.h`` / ``ilu_bicgstab_solver.h``。
    DLL 导出（``zml/dll/exports/``）
        ``lu_sol.h`` / ``ldlt_sol.h`` / ``bicgstab_sol.h`` / ``cg_sol.h`` / ``iccg_sol.h`` /
        ``ilu_bicgstab_sol.h``：``new_*_sol`` / ``del_*_sol`` / ``*_sol_solve``；迭代法另有
        ``*_sol_set_tolerance`` / ``*_sol_get_tolerance``，ICCG 另有 ``iccg_sol_set_shift``，
        ILU-BiCGSTAB 另有 ``ilu_bicgstab_sol_set_droptol`` /
        ``ilu_bicgstab_sol_set_fillfactor``。直接法（SparseLU / SimplicialLDLT）**没有**
        容差导出，所以本模块的这两个类也没有 ``set_tolerance`` / ``get_tolerance``。

稀疏矩阵格式（重要，别按 CSR 理解）:
    传给 :meth:`solve` 的是**三元组 (COO)**，不是 CSR：``rows[k]`` / ``cols[k]`` /
    ``vals[k]`` 分别是第 k 个非零元的行号、列号、数值，三个数组长度**都等于** ``nnz``；
    ``n`` 由 ``len(b)`` 给出、``nnz`` 由 ``len(rows)`` 给出。
    - 行/列索引是 **0 基**：C++ 直接 ``emplace_back(rows[i], cols[i], vals[i])`` 交给
      ``Eigen::SparseMatrix::setFromTriplets``，没有做 ``-1`` 偏移。
    - 同一 ``(i, j)`` 出现多次时，``setFromTriplets`` 会**求和**（不是后者覆盖前者）。
    - 越界索引（``< 0`` 或 ``>= n``）C++ **不做检查**，后果未定义 —— 必须由调用方保证。
    - 数组必须是 ctypes 能当指针传的对象：典型是 ``(c_int*nnz)()`` / ``(c_double*nnz)()``
      这类 ctypes 数组（也可以 ``np.ctypeslib.as_ctypes(arr)`` 或
      ``arr.ctypes.data_as(POINTER(c_int))``）。⚠️ **直接传 ``numpy.ndarray`` 会抛
      ``ctypes.ArgumentError``**（实测：``expected LP_c_long instance instead of
      numpy.ndarray``），因为 ``*_sol_solve`` 的 argtypes 声明的是 ``POINTER(c_int)`` /
      ``POINTER(c_double)``。C 侧只按指针读，数组在调用期间必须保持存活。
      （``zmlx.exts.scipy_sol`` / ``cuda_sol`` 是纯 Python 实现，那两套反而接受 numpy 数组。）
    - 对称矩阵注意：CG 显式声明 ``Eigen::Lower | Eigen::Upper``（要完整对称矩阵）；
      ICCG 与 SimplicialLDLT 只读**下三角**（ICCG 显式 ``Eigen::Lower``；SimplicialLDLT
      未显式指定、沿用 Eigen 默认 ``Lower``）—— 这两种至少要给出下三角（含对角线）项。

容差与最大迭代:
    - 迭代法（CG / ICCG / BiCGSTAB / ILU-BiCGSTAB）的 ``tolerance`` 直接透传给 Eigen 迭代
      求解器的 ``setTolerance`` / ``tolerance()``；未设置时就是 **Eigen 的内置默认**（内核
      没有设过，本模块也不写具体数字）。
    - **没有**「最大迭代次数」的导出：C++ 既没有 set 也没有 get，用 Eigen 迭代器默认值。
    - 直接法（SparseLU / SimplicialLDLT）没有容差，一次分解得到机器精度解。

复数 / 浮点:
    只支持 **real double**（``c_double`` / C++ ``double``）：``vals`` / ``x`` / ``b`` 都是
    8 字节浮点，矩阵是 ``Eigen::SparseMatrix<double>``。**没有**复数或单精度版本。

线程安全:
    每个实例自己持有 ``Eigen::SparseMatrix``（``_MyA``）、临时三元组（``_Mytriplets``）和
    求解器对象；:meth:`solve` 每次都 ``clear()`` 三元组、重建矩阵并重新 ``compute()``，
    所以**同一个实例不能并发调用**（会互相覆盖矩阵与预条件器）。要并行就给每个线程/每个
    模型一个实例 —— ``zmlx.exts._leq.make_solver()`` 每次都新建，``FlowSol.get_sol()`` /
    ``ThermalSol.get_sol()`` 每个模型缓存一个。

失败行为:
    :meth:`solve` 用返回码表示结果、不抛异常：``0`` = 成功；``1`` = ``compute()`` 失败
    （分解 / 预条件器构造失败）；``2`` = ``solve()`` 之后 ``info() != Success``（迭代法
    不收敛、直接法数值问题）；``-1`` = 内核捕获到 C++ 异常（``ZML_TRY/ZML_CATCH``）。
    这些导出都经 ``zmlx.exts._dll.DllCore.run`` 包装（调用后 ``check_error()``），内核错误
    队列非空时仍会抛 ``RuntimeError``。若 zml.dll 根本没加载，``core.new_*_sol`` 为 None，
    构造实例会因 ``HasHandle`` 里的 ``assert callable(create)`` 抛 ``AssertionError``；
    此时取 :attr:`fn` 也会因 ``core.dll is None`` 抛 ``AttributeError``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— C++ 出处（``linear_eqs/*.h`` 与
``dll/exports/*_sol.h``）、矩阵格式纠正（是 COO 三元组 / 0 基 / 重复项求和，原来注释里的
"CSR 行偏移数组"是错的）、容差与最大迭代的真实来源、只支持 real double、同一实例不可并发、
返回码 0/1/2/-1 与 ``RuntimeError`` 的含义，以及 ``C_Solver`` 在内核里对应 ``c_solver_ty``。
"""


from ctypes import c_double, c_int, c_void_p, cast, CFUNCTYPE, POINTER

from zmlx.exts._dll import core
from zmlx.exts._utils import HasHandle

# ===========================================================================
# C callback 类型定义
# ===========================================================================

# FuncSol 是 zml.dll 中 c_solver_ty 对应的 C 函数指针类型
# （C++ 定义见仓库根 zml/linear_eqs/c_solver.h 的 c_solve_fn；
#   各 *_sol_solve 导出见 zml/dll/exports/*_sol.h）.
#
# C 侧签名:
#   int solve(void* ctx,           // 求解器实例指针 (solver.handle)
#             int n,               // 方程数量 (矩阵维度)
#             int nnz,             // 三元组 (COO) 条数, = len(rows) = len(cols) = len(vals)
#             const int* rows,     // 每个非零元的行号 (长度 nnz, 0 基)
#             const int* cols,     // 每个非零元的列号 (长度 nnz, 0 基)
#             const double* vals,  // 每个非零元的数值 (长度 nnz)
#             double* x,           // 解向量 (长度 n, in/out)
#             const double* b,     // 右端项 (长度 n)
#             int with_guess)      // 是否使用 x 中的初值 (1=是, 0=否)
#
# 返回值: 0 = 成功, 非 0 = 失败/不收敛
#
# ⚠️ rows/cols 是"逐非零元的行号/列号"(COO 三元组), 不是 CSR 的行偏移数组
#    (CSR 的偏移数组长度应为 n+1, 而这里的 rows 长度是 nnz).
#    C++ 侧用 Eigen::Triplet + setFromTriplets 组装矩阵, 索引为 0 基, 重复项会被求和.
#
# 通过 solver.fn 获取该类型的函数指针, solver.ctx 获取上下文指针,
# 二者组成一对传递给需要 solver callback 的底层 C 函数.

FuncSol = CFUNCTYPE(
    c_int,                  # 返回值: 0=成功
    c_void_p,               # ctx: 求解器实例句柄
    c_int,                  # n: 方程数
    c_int,                  # nnz: 三元组 (COO) 条数
    POINTER(c_int),         # rows: 每个非零元的行号 (0 基)
    POINTER(c_int),         # cols: 每个非零元的列号 (0 基)
    POINTER(c_double),      # vals: 每个非零元的数值
    POINTER(c_double),      # x: 解向量 (in/out)
    POINTER(c_double),      # b: 右端项
    c_int                   # with_guess: 1=使用初值
)


# ===========================================================================
# SparseLU — 通用 LU 直接分解
# ===========================================================================

class SparseLUSolver(HasHandle):
    """Eigen SparseLU 直接求解器.

    基于 Eigen::SparseLU 实现, 通过 LU 分解直接求解 Ax=b.

    特点:
    - 结果精确到机器精度 (不依赖迭代收敛)
    - 适用于任意方阵, 不要求对称或正定
    - 不需要设置容差和初值 (with_guess 参数被忽略)
    - 适用于小到中等规模问题 (n < 1e4), 大规模问题建议用迭代法

    与 ConjugateGradientSolver 的区别:
    - 直接法: 一次分解, 精确求解, 内存占用大
    - 迭代法: 逐步逼近, 速度快, 但依赖矩阵条件和初值

    C++ 对应:
        ``zml/linear_eqs/sparse_lu_solver.h`` 的 ``sparse_lu_solver_ty``
        （内部是 ``Eigen::SparseLU<Eigen::SparseMatrix<double>>``）；
        DLL 导出在 ``zml/dll/exports/lu_sol.h``（``new_lu_sol`` / ``del_lu_sol`` /
        ``lu_sol_solve``）。

    实现细节（来自 C++）:
        - 每次 :meth:`solve` 都用传入的三元组重建稀疏矩阵并重新 ``compute()``，
          不复用上一次的 LU 分解；
        - 输入是 **COO 三元组**（``rows``/``cols``/``vals`` 长度都是 ``nnz``，0 基），
          重复项按 ``setFromTriplets`` 的规则**求和**；
        - ``with_guess`` 在 C++ 里写成 ``int /*with_guess*/``，**确实被完全忽略**；
        - C++ 没有导出容差接口（直接法不需要），所以本类也没有
          ``set_tolerance`` / ``get_tolerance``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、COO 三元组格式与重复项求和、
    为何没有容差接口。
    """

    # DLL 函数注册
    core.use(c_void_p, 'new_lu_sol')           # 创建 SparseLU 实例
    core.use(None, 'del_lu_sol', c_void_p)     # 销毁实例

    def __init__(self, handle=None):
        """创建 LU 直接求解器.

        Args:
            handle: 已存在的 C 侧求解器句柄 (通常由 DLL 内部创建).
                    为 None 时自动创建新实例 (调用 ``new_lu_sol``).
                    传入 handle 时**不接管所有权**：``HasHandle`` 会把释放函数置空，
                    析构时**不会**调用 ``del_lu_sol``，由调用方负责释放。

        Raises:
            AssertionError: zml.dll 未加载时 ``core.new_lu_sol`` 为 None，
                ``HasHandle`` 里的 ``assert callable(create)`` 会失败；
                传入的 ``handle`` 为假值时（``assert handle``）也会失败。

        Modified by DeepSeek, 2026-11-20: 补句柄所有权语义（传入 handle 时不释放）
        与 DLL 缺失时的 ``AssertionError``。
        """
        super().__init__(handle, core.new_lu_sol, core.del_lu_sol)

    def __repr__(self):
        """返回调试用的字符串表示（类型名与句柄）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return f'{type(self).__name__}(handle={int(self.handle)})'

    # solve 函数注册
    core.use(c_int, 'lu_sol_solve',
             c_void_p, c_int, c_int,
             POINTER(c_int), POINTER(c_int), POINTER(c_double),
             POINTER(c_double), POINTER(c_double), c_int)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """直接求解 Ax = b (LU 分解).

        Args:
            rows: 第 k 个非零元的行号 (ctypes 数组, 如 ``(c_int*nnz)()``;
                长度 nnz, dtype=int32, **0 基**). 注意它不是 CSR 的行偏移数组.
                传 numpy.ndarray 会抛 ``ctypes.ArgumentError``.
            cols: 第 k 个非零元的列号 (ctypes 数组, int32, 长度 nnz, 0 基)
            vals: 第 k 个非零元的数值 (ctypes 数组, c_double, 长度 nnz)
            x: 解向量 (ctypes 数组, c_double, 长度 n).
               直接法忽略 with_guess, x 被覆盖为精确解.
            b: 右端项向量 (ctypes 数组, c_double, 长度 n)
            with_guess: 已忽略. 直接法不使用初值.

        Returns:
            int: ``0`` 成功; ``1`` = ``compute()`` 失败 (LU 分解失败);
                ``2`` = 求解后 ``info() != Success``; ``-1`` = 内核捕获到 C++ 异常
                (``ZML_TRY/ZML_CATCH``).

        Notes:
            - ``n`` 取 ``len(b)``、``nnz`` 取 ``len(rows)``，C++ 只按这两个数读数组，
              所以两者必须与数组实际长度一致。
            - 索引必须落在 ``[0, n)``；C++ 不做越界检查。
            - 同一 ``(i, j)`` 重复出现时会被求和。
            - 数组在调用期间必须保持存活（ctypes 只传指针，不复制）。

        Modified by DeepSeek, 2026-11-20: 纠正矩阵格式（"CSR 行偏移数组" → COO 行号）、
        补返回码 1/2/-1 的区别、n/nnz 的取法、越界不检查与重复项求和。
        """
        return core.lu_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0
        )

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功；
        直接法会忽略 ``with_guess``。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``lu_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.lu_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``lu_sol_ty*`` 实例的地址；C 侧把它作为
        ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle


# ===========================================================================
# SimplicialLDLT — 对称正定 LDL^T 分解
# ===========================================================================

class SimplicialLDLTSolver(HasHandle):
    """Eigen SimplicialLDLT 稀疏 Cholesky 直接求解器.

    基于 LDL^T 分解, 比 SparseLU 快 2-5 倍, 但仅适用于对称正定 (SPD) 矩阵.

    典型应用:
    - FEM 刚度矩阵 (Ku = f)
    - 渗流压力泊松方程 (∇·(k∇p) = q)
    - 任何经过对称正定性验证的矩阵

    限制:
    - 矩阵必须是对称正定的, 否则分解失败或结果错误
    - 同样适用于小到中等规模 (n < 1e4)

    C++ 对应:
        ``zml/linear_eqs/simplicial_ldlt_solver.h`` 的 ``simplicial_ldlt_solver_ty``
        （内部是 ``Eigen::SimplicialLDLT<Eigen::SparseMatrix<double>>``）；
        DLL 导出在 ``zml/dll/exports/ldlt_sol.h``（``new_ldlt_sol`` / ``del_ldlt_sol`` /
        ``ldlt_sol_solve``）。

    实现细节（来自 C++）:
        - 每次 :meth:`solve` 都重建矩阵并重新分解；输入是 **COO 三元组**（长度 nnz，
          0 基，重复项求和）；
        - ``with_guess`` 在 C++ 里是 ``int /*with_guess*/``，被完全忽略；
        - 非正定 / 分解失败时不会抛异常，而是由 :meth:`solve` 返回 ``1``；
        - ⚠️ 对称性：C++ 没有显式指定 ``UpLo``，沿用 ``Eigen::SimplicialLDLT`` 的默认
          ``Lower``（只读**下三角**）。所以传入的 COO 至少要包含下三角（含对角线）项；
          只给上三角时结果可能错误。给完整对称矩阵最稳妥（上三角部分不会被用到）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、COO 格式、失败返回 1、
    以及"只读下三角（Eigen 默认 UpLo=Lower）"这一容易踩的坑。
    """

    core.use(c_void_p, 'new_ldlt_sol')
    core.use(None, 'del_ldlt_sol', c_void_p)

    def __init__(self, handle=None):
        """创建 LDLT 直接求解器.

        Args:
            handle: 已存在的求解器句柄.
                为 None 时自动创建 (调用 ``new_ldlt_sol``)。
                传入 handle 时**不接管所有权**（``HasHandle`` 不设置释放函数），
                析构时不会调用 ``del_ldlt_sol``，由调用方负责释放。

        Raises:
            AssertionError: ``handle`` 为假值，或 zml.dll 未加载导致
                ``core.new_ldlt_sol`` 为 None（``assert callable(create)``）。

        Modified by DeepSeek, 2026-11-20: 补句柄所有权与 DLL 缺失时的行为。
        """
        super().__init__(handle, core.new_ldlt_sol, core.del_ldlt_sol)

    def __repr__(self):
        """返回调试用的字符串表示（类型名与句柄）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return f'{type(self).__name__}(handle={int(self.handle)})'

    core.use(
        c_int, 'ldlt_sol_solve',
        c_void_p, c_int, c_int,
        POINTER(c_int), POINTER(c_int), POINTER(c_double),
        POINTER(c_double), POINTER(c_double), c_int)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """直接求解 Ax = b (LDL^T 分解).

        Args:
            rows: 第 k 个非零元的行号 (0 基, 长度 nnz; ctypes 数组, 如 ``(c_int*nnz)()``) — 传 numpy 数组会抛 ArgumentError
            cols: 第 k 个非零元的列号 (0 基, 长度 nnz; ctypes 数组)
            vals: 第 k 个非零元的数值 (c_double ctypes 数组, 长度 nnz)
            x: 解向量 (in/out, 长度 n; ctypes 数组). 直接法忽略 with_guess, 返回时被覆盖为解.
            b: 右端项 (长度 n; ctypes 数组)
            with_guess: 已忽略.

        Returns:
            int: ``0`` 成功; ``1`` = 分解 (``compute``) 失败 (例如矩阵非正定);
                ``2`` = 求解后 ``info() != Success``; ``-1`` = 内核捕获到 C++ 异常.

        Notes:
            - ``n = len(b)``、``nnz = len(rows)``；索引须在 ``[0, n)`` 内 (C++ 不检查)。
            - 三者是 COO 三元组而非 CSR；重复的 ``(i, j)`` 会被求和。
            - 只用到下三角（Eigen 默认 ``UpLo=Lower``），见类文档的说明。

        Modified by DeepSeek, 2026-11-20: 补 COO 格式、返回码 1/2 的区别与只读下三角。
        """
        return core.ldlt_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0)

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功；
        直接法会忽略 ``with_guess``。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``ldlt_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.ldlt_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``ldlt_sol_ty*`` 实例的地址；C 侧把它作为
        ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle


# ===========================================================================
# BiCGSTAB — 双共轭梯度稳定化 (非对称)
# ===========================================================================

class BiCGSTABSolver(HasHandle):
    """Eigen BiCGSTAB 迭代求解器.

    双共轭梯度稳定化方法, 适用于一般非对称方阵.

    适用场景:
    - 对流主导的输运问题 (非对称矩阵)
    - CG/ICCG 不收敛时作为备选

    与 CG 的区别:
    - CG: 仅适用于 SPD 矩阵, 收敛更快 (对于 SPD)
    - BiCGSTAB: 适用于任意方阵, 但每次迭代代价更高

    C++ 对应:
        ``zml/linear_eqs/bicgstab_solver.h`` 的 ``bicgstab_solver_ty``
        （内部是 ``Eigen::BiCGSTAB<Eigen::SparseMatrix<double>>``，无预条件器）；
        DLL 导出在 ``zml/dll/exports/bicgstab_sol.h``（``new_bicgstab_sol`` /
        ``del_bicgstab_sol`` / ``bicgstab_sol_solve`` / ``bicgstab_sol_set_tolerance`` /
        ``bicgstab_sol_get_tolerance``）。

    实现细节（来自 C++）:
        - 每次 :meth:`solve` 都重建矩阵并重新 ``compute()``（不带预条件器）；
        - 输入是 **COO 三元组**（长度 nnz，0 基，重复项求和），要给出**完整矩阵**
          （不假定对称，两个三角都会被用到）；
        - ``with_guess`` 为真时走 ``solveWithGuess(b, x)``，否则 ``solve(b)``；
        - 不收敛不抛异常，由 :meth:`solve` 的返回码表示（见下）。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、COO 格式、完整矩阵要求、
    初值分支与"不收敛靠返回码"。
    """

    core.use(c_void_p, 'new_bicgstab_sol')
    core.use(None, 'del_bicgstab_sol', c_void_p)

    def __init__(self, tolerance=None, handle=None):
        """创建 BiCGSTAB 求解器.

        Args:
            tolerance: 收敛容差 (不指定时用 Eigen 的内置默认值；C++ 侧只在传入非 None
                时才调用 ``set_tolerance``，否则保持 Eigen 构造时的默认值).
            handle: 已存在的求解器句柄. 如果提供, tolerance 必须为 None.
                传入 handle 时**不接管所有权**：析构时不会调用 ``del_bicgstab_sol``。

        Raises:
            AssertionError: ``handle`` 与 ``tolerance`` 同时给出（C++ 包装层的
                ``assert tolerance is None``）；或 ``handle`` 为假值；
                或 zml.dll 未加载（``assert callable(create)``）。

        Modified by DeepSeek, 2026-11-20: 容差默认值改述为"Eigen 的内置默认值"
        （不再写未核实的 ~1e-6）。

        Modified by DeepSeek, 2026-11-20: 补"只在非 None 时才设置"、句柄所有权，
        以及三类 AssertionError 的来源。
        """
        super().__init__(handle, core.new_bicgstab_sol,
                         core.del_bicgstab_sol)
        if handle is None:
            if tolerance is not None:
                self.set_tolerance(tolerance)
        else:
            assert tolerance is None

    def __repr__(self):
        """返回调试用的字符串表示（类型名、句柄与当前容差）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'tolerance={self.get_tolerance()})')

    core.use(None, 'bicgstab_sol_set_tolerance', c_void_p, c_double)

    def set_tolerance(self, tolerance):
        """设置收敛容差（直接透传给 Eigen 的 ``setTolerance``）。

        值越小结果越精确，但迭代次数与耗时越多；收敛判据的具体形式由 Eigen 的
        迭代求解器决定，本方法只做透传。

        Args:
            tolerance (float): 新的容差阈值，应为正值。

        Returns:
            None. C++ 侧是 ``void``（导出 ``bicgstab_sol_set_tolerance``），
            值直接写进内部的 ``Eigen::BiCGSTAB``，无返回值。

        Notes:
            C++ 出处：``zml/linear_eqs/bicgstab_solver.h`` 的 ``set_tolerance``
            （``_Mysol.setTolerance(tolerance)``）；导出
            ``zml/dll/exports/bicgstab_sol.h`` 的 ``bicgstab_sol_set_tolerance``。
            本方法不做取值校验，0 / 负数也照样透传（后果由 Eigen 决定）。

        Modified by DeepSeek, 2026-11-20: 补"透传给 Eigen、值越小越精确"以及参数说明。

        Modified by DeepSeek, 2026-11-20: 补 ``Returns``（void）、C++ 出处与"不做校验"。
        """
        core.bicgstab_sol_set_tolerance(self.handle, tolerance)

    core.use(c_double, 'bicgstab_sol_get_tolerance', c_void_p)

    def get_tolerance(self):
        """返回当前收敛容差。

        值来自 C++ 侧 ``get_tolerance()``，也就是直接传给 Eigen
        ``setTolerance`` 的阈值；从未调用过 :meth:`set_tolerance` 时返回 Eigen 的
        内置默认值。

        Returns:
            float: 当前容差阈值 (C++ ``get_tolerance()`` 的返回值)。

        Notes:
            C++ 出处：``bicgstab_solver.h`` 的 ``get_tolerance``
            （``return _Mysol.tolerance();``）；导出
            ``zml/dll/exports/bicgstab_sol.h`` 的 ``bicgstab_sol_get_tolerance``。
            导出层在 C++ 异常时返回 ``0``（``ZML_CATCH; return 0;``），所以拿到 0 时要
            怀疑是内核异常而不是真的"零容差"。

        Modified by DeepSeek, 2026-11-20: 补来源（Eigen 的 tolerance）与未设置时的
        默认值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与异常时返回 0 的约定。
        """
        return core.bicgstab_sol_get_tolerance(self.handle)

    core.use(c_int, 'bicgstab_sol_solve',
             c_void_p, c_int, c_int,
             POINTER(c_int), POINTER(c_int), POINTER(c_double),
             POINTER(c_double), POINTER(c_double), c_int)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """迭代求解 Ax = b.

        Args:
            rows: 第 k 个非零元的行号 (0 基, 长度 nnz; ctypes 数组, int32)
            cols: 第 k 个非零元的列号 (0 基, 长度 nnz; ctypes 数组, int32)
            vals: 第 k 个非零元的数值 (长度 nnz; ctypes 数组, c_double)
            x: 解向量 (in/out, 长度 n; ctypes 数组). with_guess=True 时使用其中值作初值.
            b: 右端项 (长度 n)
            with_guess: 是否使用 x 的当前值作为迭代初值 (C++ 里为真时调
                ``solveWithGuess``, 否则 ``solve``).

        Returns:
            int: ``0`` = 收敛成功; ``1`` = ``compute()`` 失败 (预条件/初始化失败);
                ``2`` = ``info() != Success`` (不收敛); ``-1`` = 内核捕获到 C++ 异常.

        Notes:
            - ``n = len(b)``、``nnz = len(rows)``；三者是 COO 三元组（不是 CSR），
              重复的 ``(i, j)`` 会被求和；索引必须在 ``[0, n)`` 内（C++ 不检查）。
            - 需要**完整矩阵**（非对称也可；两个三角都会被用到）。
            - ``with_guess=False`` 时 x 的初值被忽略，但**仍然被覆盖**为解。
            - 不收敛只是返回码，不抛异常；是否可接受由调用方决定。

        Modified by DeepSeek, 2026-11-20: 补 COO 格式、返回码 1/2/-1 的区别、
        ``with_guess`` 在 C++ 里的两个分支与"不抛异常"。
        """
        return core.bicgstab_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0
        )

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``bicgstab_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.bicgstab_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``bicgstab_sol_ty*`` 实例的地址；C 侧把它
        作为 ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle


# ===========================================================================
# ILU-BiCGSTAB — 不完全 LU 预条件 BiCGSTAB
# ===========================================================================

class ILUBiCGSTABSolver(HasHandle):
    """ILUT 预条件 BiCGSTAB 迭代求解器.

    ILU (Incomplete LU) 预条件 + BiCGSTAB, 比普通 BiCGSTAB 收敛快 5-50 倍.

    调节参数:
    - tolerance: 收敛容差
    - droptol: ILU 分解时的丢弃容差 (控制预条件器的稀疏度)
    - fillfactor: ILU 填充因子 (控制内存占用)

    典型使用:
        solver = ILUBiCGSTABSolver(tolerance=1e-10, droptol=1e-3, fillfactor=5)

    C++ 对应:
        ``zml/linear_eqs/ilu_bicgstab_solver.h`` 的 ``ILUbicgstab_solver_ty``
        （内部是 ``Eigen::BiCGSTAB<Eigen::SparseMatrix<double>,
        Eigen::IncompleteLUT<double>>``，即 ILUT 预条件）；DLL 导出在
        ``zml/dll/exports/ilu_bicgstab_sol.h``（``new_ilu_bicgstab_sol`` /
        ``del_ilu_bicgstab_sol`` / ``ilu_bicgstab_sol_solve`` /
        ``ilu_bicgstab_sol_set_tolerance`` / ``ilu_bicgstab_sol_get_tolerance`` /
        ``ilu_bicgstab_sol_set_droptol`` / ``ilu_bicgstab_sol_set_fillfactor``）。

    默认值（来自 C++ 注释，内核未显式设置，沿用 Eigen 的构造默认）:
        - ``droptol`` 默认 ~1e-10（C++ 注释："default ~1e-10"）；
        - ``fillfactor`` 默认 ~10（C++ 注释："default ~10"，不是 5）；
        - ``tolerance`` 默认就是 Eigen 迭代器的内置默认（C++ 注释未给数字）；
        - 不传这些参数时本类不会调用对应的 set 方法，保持内核/Eigen 的默认值。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、ILUT/Eigen 类型，
    并把 fillfactor 的默认值说法从"~5-10"改为 C++ 注释里的 ~10。
    """

    core.use(c_void_p, 'new_ilu_bicgstab_sol')
    core.use(None, 'del_ilu_bicgstab_sol', c_void_p)

    def __init__(self, tolerance=None, droptol=None, fillfactor=None, handle=None):
        """创建 ILU-BiCGSTAB 求解器.

        Args:
            tolerance: 收敛容差。为 None 时不调用 ``set_tolerance``，
                保持 Eigen 的内置默认值。
            droptol: ILU 丢弃容差, 控制预条件器稀疏度. 典型值 1e-2 ~ 1e-4
                （C++ 注释称默认 ~1e-10）. 为 None 时保持 Eigen 默认.
            fillfactor: ILU 填充因子, 控制预条件器内存. 典型值 3~10
                （C++ 注释称默认 ~10）. 为 None 时保持 Eigen 默认.
            handle: 已存在的求解器句柄. 提供时三个参数都必须为 None
                （``assert tolerance is None and droptol is None and fillfactor is None``），
                且**不接管所有权**（析构时不调用 ``del_ilu_bicgstab_sol``）。

        Raises:
            AssertionError: 同时给出 ``handle`` 与任一调节参数；``handle`` 为假值；
                或 zml.dll 未加载（``assert callable(create)``）。

        Notes:
            参数只在非 None 时逐个设置，所以可以只改其中一项：
            ``ILUBiCGSTABSolver(fillfactor=20)`` 会保留 droptol 的内核默认。

        Modified by DeepSeek, 2026-11-20: 补默认值来源（C++ 注释 / Eigen 默认）、
        "只在非 None 时设置"、句柄所有权与 AssertionError。
        """
        super().__init__(handle, core.new_ilu_bicgstab_sol,
                         core.del_ilu_bicgstab_sol)
        if handle is None:
            if tolerance is not None:
                self.set_tolerance(tolerance)
            if droptol is not None:
                self.set_droptol(droptol)
            if fillfactor is not None:
                self.set_fillfactor(fillfactor)
        else:
            assert tolerance is None and droptol is None and fillfactor is None

    def __repr__(self):
        """返回调试用的字符串表示（类型名、句柄与当前容差）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'tolerance={self.get_tolerance()})')

    core.use(None, 'ilu_bicgstab_sol_set_tolerance', c_void_p, c_double)
    core.use(c_double, 'ilu_bicgstab_sol_get_tolerance', c_void_p)

    def set_tolerance(self, v):
        """设置收敛容差（直接透传给 Eigen 的 ``setTolerance``）。

        值越小结果越精确，但迭代次数与耗时越多；收敛判据的具体形式由 Eigen 的
        迭代求解器决定，本方法只做透传。

        Args:
            v (float): 新的容差阈值，应为正值。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``ilu_bicgstab_solver.h`` 的 ``set_tolerance``
            （``_Mysol.setTolerance(tolerance)``）；导出
            ``ilu_bicgstab_sol_set_tolerance``。本方法不做取值校验。

        Modified by DeepSeek, 2026-11-20: 补"透传给 Eigen、值越小越精确"以及参数说明。

        Modified by DeepSeek, 2026-11-20: 补 ``Returns``（void）与 C++ 出处。
        """
        core.ilu_bicgstab_sol_set_tolerance(self.handle, v)

    def get_tolerance(self):
        """返回当前收敛容差。

        值来自 C++ 侧 ``get_tolerance()``，也就是直接传给 Eigen
        ``setTolerance`` 的阈值；从未调用过 :meth:`set_tolerance` 时返回 Eigen 的
        内置默认值。

        Returns:
            float: 当前容差阈值。

        Notes:
            C++ 出处：``ilu_bicgstab_solver.h`` 的 ``get_tolerance``
            （``return _Mysol.tolerance();``）；导出 ``ilu_bicgstab_sol_get_tolerance``。
            导出层在 C++ 异常时返回 ``0``。

        Modified by DeepSeek, 2026-11-20: 补来源（Eigen 的 tolerance）与未设置时的
        默认值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与异常时返回 0 的约定。
        """
        return core.ilu_bicgstab_sol_get_tolerance(self.handle)

    core.use(None, 'ilu_bicgstab_sol_set_droptol', c_void_p, c_double)

    def set_droptol(self, v):
        """设置 ILU 丢弃容差 (控制预条件器稀疏度).

        Args:
            v (float): ILUT 的 drop tolerance。值越大预条件器越稀疏（更快、更粗）；
                典型 1e-2 ~ 1e-4。C++ 注释称 Eigen 默认 ~1e-10。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``ilu_bicgstab_solver.h`` 的 ``set_droptol``
            （``_Mysol.preconditioner().setDroptol(tol)``）；导出
            ``ilu_bicgstab_sol_set_droptol``。只影响**下一次** ``compute()``
            （每次 :meth:`solve` 都会重新 compute，所以下一次求解即生效）。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes、C++ 出处与生效时机
        （原来只有一句话）。
        """
        core.ilu_bicgstab_sol_set_droptol(self.handle, v)

    core.use(None, 'ilu_bicgstab_sol_set_fillfactor', c_void_p, c_int)

    def set_fillfactor(self, v):
        """设置 ILU 填充因子 (控制预条件器内存).

        Args:
            v (int): ILUT 的 fill factor（C 侧类型是 ``int``）。越大越精确、越占内存；
                典型 3~10。C++ 注释称 Eigen 默认 ~10。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``ilu_bicgstab_solver.h`` 的 ``set_fillfactor``
            （``_Mysol.preconditioner().setFillfactor(n)``）；导出
            ``ilu_bicgstab_sol_set_fillfactor``。同样只影响下一次 ``compute()``。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes、C++ 出处与生效时机
        （原来只有一句话）。
        """
        core.ilu_bicgstab_sol_set_fillfactor(self.handle, v)

    core.use(c_int, 'ilu_bicgstab_sol_solve',
             c_void_p, c_int, c_int,
             POINTER(c_int), POINTER(c_int), POINTER(c_double),
             POINTER(c_double), POINTER(c_double), c_int)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """ILU 预条件 BiCGSTAB 求解.

        Args:
            rows: 第 k 个非零元的行号 (0 基, 长度 nnz; ctypes 数组, int32)
            cols: 第 k 个非零元的列号 (0 基, 长度 nnz; ctypes 数组, int32)
            vals: 第 k 个非零元的数值 (长度 nnz; ctypes 数组, c_double)
            x: 解向量 (in/out, 长度 n; ctypes 数组)
            b: 右端项 (长度 n)
            with_guess: 是否使用 x 作为初值 (真时走 ``solveWithGuess``)。

        Returns:
            int: ``0`` = 收敛; ``1`` = ``compute()`` 失败 (ILUT 预条件构造失败);
                ``2`` = ``info() != Success`` (不收敛); ``-1`` = 内核捕获到 C++ 异常.

        Notes:
            - ``n = len(b)``、``nnz = len(rows)``；COO 三元组（非 CSR），
              重复项求和，索引须在 ``[0, n)`` 内（C++ 不检查）。
            - 需要完整矩阵（非对称也可）。
            - 每次调用都会重新 ``compute()``，所以 :meth:`set_droptol` /
              :meth:`set_fillfactor` / :meth:`set_tolerance` 在下一次求解即生效。

        Modified by DeepSeek, 2026-11-20: 补 COO 格式、返回码 1/2/-1、完整矩阵要求，
        以及与 set_droptol/set_fillfactor 的生效关系。
        """
        return core.ilu_bicgstab_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0)

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``ilu_bicgstab_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.ilu_bicgstab_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``ilu_bicgstab_sol_ty*`` 实例的地址；
        C 侧把它作为 ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle


# ===========================================================================
# ConjugateGradient — 共轭梯度 (SPD)
# ===========================================================================

class ConjugateGradientSolver(HasHandle):
    """Eigen 共轭梯度 (CG) 迭代求解器.

    适用于对称正定 (SPD) 稀疏矩阵的标准迭代法.

    特点:
    - 每次迭代代价低 (仅一次矩阵-向量乘)
    - 收敛速度取决于条件数 (条件数越小越快)
    - 仅适用于 SPD 矩阵, 否则可能发散

    典型应用: 压力泊松方程, 热传导, 扩散方程.

    C++ 对应:
        ``zml/linear_eqs/cg_solver.h`` 的 ``cg_solver_ty``（内部是
        ``Eigen::ConjugateGradient<Eigen::SparseMatrix<double>,
        Eigen::Lower | Eigen::Upper>``，**不带预条件器**，两个三角都读）；
        DLL 导出在 ``zml/dll/exports/cg_sol.h``（``new_cg_sol`` / ``del_cg_sol`` /
        ``cg_sol_solve`` / ``cg_sol_set_tolerance`` / ``cg_sol_get_tolerance``）。

    实现细节（来自 C++）:
        - 每次 :meth:`solve` 都重建矩阵并重新 ``compute()``；
        - 输入是 **COO 三元组**（长度 nnz，0 基，重复项求和）；模板参数显式写了
          ``Lower | Upper``，所以**必须给出完整对称矩阵**——只给上三角或只给下三角，
          缺失的那一半会被当成 0；
        - ``with_guess`` 为真时走 ``solveWithGuess``，否则 ``solve``；
        - 不收敛不抛异常，由返回码表示。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、COO 格式、"必须完整对称矩阵"
    （来自模板参数 ``Lower | Upper``）与不抛异常。
    """

    core.use(c_void_p, 'new_cg_sol')
    core.use(None, 'del_cg_sol', c_void_p)

    def __init__(self, tolerance=None, handle=None):
        """创建 CG 求解器.

        Args:
            tolerance: 收敛容差 (不指定时用 Eigen 的内置默认值；C++ 侧只在非 None 时
                调用 ``set_tolerance``).
            handle: 已存在的求解器句柄. 提供时 ``tolerance`` 必须为 None；
                且**不接管所有权**（析构时不调用 ``del_cg_sol``）。

        Raises:
            AssertionError: ``handle`` 与 ``tolerance`` 同时给出；``handle`` 为假值；
                或 zml.dll 未加载（``assert callable(create)``）。

        Modified by DeepSeek, 2026-11-20: 容差默认值改述为"Eigen 的内置默认值"
        （不再写未核实的 ~1e-6）。

        Modified by DeepSeek, 2026-11-20: 补"只在非 None 时设置"、句柄所有权与
        AssertionError 来源。
        """
        super().__init__(handle, core.new_cg_sol,
                         core.del_cg_sol)
        if handle is None:
            if tolerance is not None:
                self.set_tolerance(tolerance)
        else:
            assert tolerance is None

    def __repr__(self):
        """返回调试用的字符串表示（类型名、句柄与当前容差）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'tolerance={self.get_tolerance()})')

    core.use(None, 'cg_sol_set_tolerance',
             c_void_p, c_double)

    def set_tolerance(self, tolerance):
        """设置收敛容差（直接透传给 Eigen 的 ``setTolerance``）。

        值越小结果越精确，但迭代次数与耗时越多；收敛判据的具体形式由 Eigen 的
        迭代求解器决定，本方法只做透传。

        Args:
            tolerance (float): 新的容差阈值，应为正值。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``cg_solver.h`` 的 ``set_tolerance``（``_Mysol.setTolerance``）；
            导出 ``zml/dll/exports/cg_sol.h`` 的 ``cg_sol_set_tolerance``。
            本方法不做取值校验。

        Modified by DeepSeek, 2026-11-20: 补"透传给 Eigen、值越小越精确"以及参数说明。

        Modified by DeepSeek, 2026-11-20: 补 ``Returns``（void）与 C++ 出处。
        """
        core.cg_sol_set_tolerance(self.handle, tolerance)

    core.use(c_double, 'cg_sol_get_tolerance', c_void_p)
    core.use(c_int, 'cg_sol_solve',
             c_void_p, c_int, c_int,
             POINTER(c_int), POINTER(c_int), POINTER(c_double),
             POINTER(c_double), POINTER(c_double), c_int)

    def get_tolerance(self):
        """返回当前收敛容差。

        值来自 C++ 侧 ``get_tolerance()``，也就是直接传给 Eigen
        ``setTolerance`` 的阈值；从未调用过 :meth:`set_tolerance` 时返回 Eigen 的
        内置默认值。

        Returns:
            float: 当前容差阈值。

        Notes:
            C++ 出处：``cg_solver.h`` 的 ``get_tolerance``（``return _Mysol.tolerance();``）；
            导出 ``cg_sol_get_tolerance``。导出层在 C++ 异常时返回 ``0``。

        Modified by DeepSeek, 2026-11-20: 补来源（Eigen 的 tolerance）与未设置时的
        默认值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与异常时返回 0 的约定。
        """
        return core.cg_sol_get_tolerance(self.handle)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """CG 迭代求解 Ax = b.

        Args:
            rows: 第 k 个非零元的行号 (0 基, 长度 nnz; ctypes 数组, int32)
            cols: 第 k 个非零元的列号 (0 基, 长度 nnz; ctypes 数组, int32)
            vals: 第 k 个非零元的数值 (长度 nnz; ctypes 数组, c_double)
            x: 解向量 (in/out, 长度 n; ctypes 数组)
            b: 右端项 (长度 n)
            with_guess: 是否使用 x 当前值作为初值.

        Returns:
            int: ``0`` = 收敛成功; ``1`` = ``compute()`` 失败;
                ``2`` = ``info() != Success`` (不收敛); ``-1`` = 内核捕获到 C++ 异常.

        Notes:
            - ``n = len(b)``、``nnz = len(rows)``；COO 三元组（非 CSR），
              重复项求和，索引须在 ``[0, n)`` 内（C++ 不检查）。
            - ⚠️ 需要**完整对称矩阵**（C++ 模板参数为 ``Lower | Upper``）；只给一半
              三角会把缺失的一半当成 0，结果错误且不一定报错。
            - 矩阵必须 SPD，否则可能不收敛（返回 2）甚至发散。

        Modified by DeepSeek, 2026-11-20: 补 COO 格式、返回码 1/2/-1、
        "必须完整对称矩阵"（来自 C++ 模板参数）与 SPD 要求。
        """
        return core.cg_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0
        )

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``cg_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.cg_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``cg_sol_ty*`` 实例的地址；C 侧把它作为
        ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle


# ===========================================================================
# ICCG — 不完全 Cholesky 预条件 CG
# ===========================================================================

class ICCGSolver(HasHandle):
    """ICCG = Incomplete Cholesky 预条件共轭梯度.

    比普通 CG 收敛快 5-50 倍, 用于病态 SPD 矩阵.

    原理:
    - 对矩阵 A 做不完全 Cholesky 分解: A ≈ LL^T
    - 用 L^{-1} A L^{-T} 替代 A 进行 CG 迭代
    - 近似分解大幅改善条件数, 加速收敛

    shift 参数:
    - 控制 IC 分解的正则化强度
    - 典型值 ~1e-3 (正值增加稳定性, 但降低预条件器精度)
    - 分解失败时 (负对角线) 尝试增大 shift

    典型应用:
    - FEM 刚度矩阵 (病态时 CG 收敛极慢)
    - 强非均质多孔介质渗流 (渗透率对比度 > 1e6)

    C++ 对应:
        ``zml/linear_eqs/iccg_solver.h`` 的 ``iccg_solver_ty``（内部是
        ``Eigen::ConjugateGradient<Eigen::SparseMatrix<double>, Eigen::Lower,
        Eigen::IncompleteCholesky<double>>``）；DLL 导出在
        ``zml/dll/exports/iccg_sol.h``（``new_iccg_sol`` / ``del_iccg_sol`` /
        ``iccg_sol_solve`` / ``iccg_sol_set_tolerance`` / ``iccg_sol_get_tolerance`` /
        ``iccg_sol_set_shift``）。注意：**ICCG 没有 set/get droptol 或 fillfactor**
        （那是 ILU-BiCGSTAB 的），IC 的可调项只有 ``tolerance`` 和 ``shift``。

    实现细节（来自 C++）:
        - 每次 :meth:`solve` 都重建矩阵并重新 ``compute()``（含 IC 分解）；
        - 输入是 **COO 三元组**（长度 nnz，0 基，重复项求和）；
        - ⚠️ 模板参数是 ``Eigen::Lower``：只读**下三角**。所以至少要给下三角
          （含对角线）项；只给上三角会得到错误结果；
        - ``shift`` 是 ``preconditioner().setInitialShift(shift)``，用于近奇异 / 病态
          矩阵的正则化；C++ 注释写作 "default ~1e-3"，但内核并未显式设置，实际用的是
          Eigen 的构造默认（本仓未验证具体数字）；
        - ``with_guess`` 为真时走 ``solveWithGuess``；
        - 不收敛不抛异常，由返回码表示。

    Modified by DeepSeek, 2026-11-20: 补 C++ 出处、COO 格式、只读下三角、shift 的
    真实默认值（C++ 注释 vs Eigen 默认）、没有 droptol/fillfactor 的澄清。
    """

    core.use(c_void_p, 'new_iccg_sol')
    core.use(None, 'del_iccg_sol', c_void_p)

    def __init__(self, tolerance=None, shift=None, handle=None):
        """创建 ICCG 求解器.

        Args:
            tolerance: 收敛容差. 为 None 时不调用 ``set_tolerance``，保持 Eigen 默认.
            shift: IC 正则化参数 (C++ 注释写作 ~1e-3). 分解失败时尝试增大.
                为 None 时不调用 ``set_shift``，保持 Eigen 的构造默认.
            handle: 已存在的求解器句柄. 提供时 ``tolerance`` 与 ``shift`` 必须都为 None
                （``assert tolerance is None and shift is None``）；
                且**不接管所有权**（析构时不调用 ``del_iccg_sol``）。

        Raises:
            AssertionError: ``handle`` 与 ``tolerance``/``shift`` 同时给出；
                ``handle`` 为假值；或 zml.dll 未加载（``assert callable(create)``）。

        Modified by DeepSeek, 2026-11-20: 补"只在非 None 时设置"、句柄所有权、
        AssertionError 来源与 shift 默认值的保守说法。
        """
        super().__init__(handle, core.new_iccg_sol, core.del_iccg_sol)
        if handle is None:
            if tolerance is not None:
                self.set_tolerance(tolerance)
            if shift is not None:
                self.set_shift(shift)
        else:
            assert tolerance is None and shift is None

    def __repr__(self):
        """返回调试用的字符串表示（类型名、句柄与当前容差）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'tolerance={self.get_tolerance()})')

    core.use(None, 'iccg_sol_set_tolerance', c_void_p, c_double)
    core.use(c_double, 'iccg_sol_get_tolerance', c_void_p)

    def set_tolerance(self, v):
        """设置收敛容差（直接透传给 Eigen 的 ``setTolerance``）。

        值越小结果越精确，但迭代次数与耗时越多；收敛判据的具体形式由 Eigen 的
        迭代求解器决定，本方法只做透传。

        Args:
            v (float): 新的容差阈值，应为正值。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``iccg_solver.h`` 的 ``set_tolerance``（``_Mysol.setTolerance``）；
            导出 ``iccg_sol_set_tolerance``。本方法不做取值校验。

        Modified by DeepSeek, 2026-11-20: 补"透传给 Eigen、值越小越精确"以及参数说明。

        Modified by DeepSeek, 2026-11-20: 补 ``Returns``（void）与 C++ 出处。
        """
        core.iccg_sol_set_tolerance(self.handle, v)

    def get_tolerance(self):
        """返回当前收敛容差。

        值来自 C++ 侧 ``get_tolerance()``，也就是直接传给 Eigen
        ``setTolerance`` 的阈值；从未调用过 :meth:`set_tolerance` 时返回 Eigen 的
        内置默认值。

        Returns:
            float: 当前容差阈值。

        Notes:
            C++ 出处：``iccg_solver.h`` 的 ``get_tolerance``
            （``return _Mysol.tolerance();``）；导出 ``iccg_sol_get_tolerance``。
            导出层在 C++ 异常时返回 ``0``。

        Modified by DeepSeek, 2026-11-20: 补来源（Eigen 的 tolerance）与未设置时的
        默认值。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与异常时返回 0 的约定。
        """
        return core.iccg_sol_get_tolerance(self.handle)

    core.use(None, 'iccg_sol_set_shift', c_void_p, c_double)

    def set_shift(self, v):
        """设置 IC 正则化参数.

        Args:
            v (float): shift 值（C 侧 ``double``）。C++ 注释称默认 ~1e-3；
                增大可提高稳定性（近奇异矩阵更不容易分解失败），但降低预条件器精度、
                可能增加迭代次数。

        Returns:
            None. C++ 侧是 ``void``，无返回值。

        Notes:
            C++ 出处：``iccg_solver.h`` 的 ``set_shift``
            （``_Mysol.preconditioner().setInitialShift(shift)``）；导出
            ``iccg_sol_set_shift``。只影响**下一次** ``compute()``（每次
            :meth:`solve` 都会重新 compute，所以下一次求解即生效）。
            本方法没有 getter —— C++ 未导出 ``iccg_sol_get_shift``。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes、C++ 出处、生效时机
        与"无 getter"（原来只有一句话）。
        """
        core.iccg_sol_set_shift(self.handle, v)

    core.use(c_int, 'iccg_sol_solve',
             c_void_p, c_int, c_int,
             POINTER(c_int), POINTER(c_int), POINTER(c_double),
             POINTER(c_double), POINTER(c_double), c_int)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """IC 预条件 CG 求解.

        Args:
            rows: 第 k 个非零元的行号 (0 基, 长度 nnz; ctypes 数组, int32)
            cols: 第 k 个非零元的列号 (0 基, 长度 nnz; ctypes 数组, int32)
            vals: 第 k 个非零元的数值 (长度 nnz; ctypes 数组, c_double)
            x: 解向量 (in/out, 长度 n; ctypes 数组)
            b: 右端项 (长度 n)
            with_guess: 是否使用 x 作为初值.

        Returns:
            int: ``0`` = 收敛; ``1`` = ``compute()`` 失败 (IC 分解失败，例如出现负对角线
                —— 此时可增大 ``shift`` 重试); ``2`` = ``info() != Success`` (不收敛);
                ``-1`` = 内核捕获到 C++ 异常.

        Notes:
            - ``n = len(b)``、``nnz = len(rows)``；COO 三元组（非 CSR），
              重复项求和，索引须在 ``[0, n)`` 内（C++ 不检查）。
            - 只读**下三角**（C++ 模板参数 ``Eigen::Lower``）；至少要给下三角
              （含对角线）项。
            - 矩阵应为 SPD；IC 分解失败时返回 1，而不是抛异常。

        Modified by DeepSeek, 2026-11-20: 补 COO 格式、返回码 1/2/-1、
        "只读下三角"与"IC 失败返回 1 可加大 shift"。
        """
        return core.iccg_sol_solve(
            self.handle,
            len(b), len(rows),
            rows, cols, vals, x, b,
            1 if with_guess else 0)

    @property
    def fn(self):
        """返回 C 侧的求解回调函数指针（``FuncSol`` 类型）。

        与 :attr:`ctx` 配对，传给需要线性求解器的 C 接口 —— 例如
        ``Seepage.iterate(..., solver=...)``、``ThermalSol.iterate(..., solver=...)``
        或 ``DynSys.iterate(dt, solver=...)``。C 侧按
        ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 调用（即
        :meth:`solve` 的 C 版本，``ctx`` 取代 ``self``），返回值 0 表示成功。

        Returns:
            FuncSol: ``CFUNCTYPE`` 形式的 C 函数指针，指向内核导出的
                ``iccg_sol_solve``，不是 Python 方法。

        Notes:
            ``fn`` 本身是 DLL 里的静态函数，但 ``ctx`` 指向本实例；实例释放后不要
            再把这对指针交给 C 侧使用。

        Modified by DeepSeek, 2026-11-20: 补与 ``ctx`` 的配对用法、C 侧调用签名、
        被哪些 ``iterate(..., solver=...)`` 消费，以及返回类型。
        """
        return cast(core.dll.iccg_sol_solve, FuncSol)

    @property
    def ctx(self):
        """返回与 :attr:`fn` 配对的上下文指针（求解器实例句柄）。

        值就是 ``self.handle``，即 C++ 侧 ``iccg_sol_ty*`` 实例的地址；C 侧把它作为
        ``fn`` 的第一个参数原样回传，用来定位具体的求解器实例。

        Returns:
            求解器句柄（C 指针；通常是由 ctypes 返回的整数地址），不要手动释放。

        Notes:
            必须和 :attr:`fn` 成对使用：只传 ``fn`` 或只传 ``ctx`` 都无法完成求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 ``handle``、与 ``fn`` 成对使用，
        以及不要手动释放的说明。
        """
        return self.handle
