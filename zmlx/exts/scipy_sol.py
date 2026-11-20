"""SciPy 稀疏直接求解器（SuperLU）Python 封装.

通过 scipy.sparse.linalg.spsolve 求解 Ax=b，提供与 FuncSol 兼容的接口.

使用方式:
    from zmlx.exts.scipy_sol import SciPySolver
    solver = SciPySolver()
    err = solver.solve(rows, cols, vals, x, b)

    # 作为 FuncSol callback 使用:
    # solver.fn  → C 函数指针 (ctypes CFUNCTYPE)
    # solver.ctx → 上下文指针 (solver 实例 id)

C++ 对应:
    **没有** —— 本模块不调用任何 C++ 内核求解器（``zml/linear_eqs/*.h`` 里也没有
    SciPy 求解器），完全由 Python + SciPy 实现。它只是把自己做成
    ``zmlx.exts._sol.FuncSol`` 的形状：回调签名
    ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)`` 与
    ``zml/linear_eqs/c_solver.h`` 的 ``c_solve_fn`` 一致，因此可以传给
    ``FlowSol.iterate(..., solver=...)`` / ``ThermalSol.iterate(..., solver=...)`` /
    ``DynSys.iterate(dt, solver=...)``（``Seepage.iterate`` 会转发给 ``FlowSol``）。
    ⚠️ 这些 ``iterate`` 只要求对象有 ``fn`` / ``ctx`` 两个属性，不检查求解器类型，
    也不检查它是不是真的 C 实现。

求解器家族:
    **直接法**（``spsolve`` → SuperLU）。没有容差、没有最大迭代次数；
    ``with_guess`` 被忽略（直接法不需要初值）。

稀疏矩阵格式:
    **COO 三元组**（不是 CSR）：``rows`` / ``cols`` / ``vals`` 长度都是 ``nnz``，
    ``n`` 由 ``len(b)`` 给出。行/列索引是 **0 基**（``scipy.sparse.coo_matrix`` 的
    约定）。同一 ``(i, j)`` 重复出现时，``coo_matrix`` 在 ``tocsr()`` 时**求和**。
    与 ``zmlx.exts._sol`` 的约定一致，所以同一个调用点换求解器不用改矩阵格式。

容差 / 最大迭代:
    都没有。``spsolve`` 一次分解、直接求解；本类也没有
    ``set_tolerance`` / ``get_tolerance``。

复数 / 浮点:
    按 **real float64** 处理：``vals`` / ``x`` / ``b`` 都是 ``float64`` 的 ctypes
    视图。SciPy 本身支持复数矩阵，但这里的 ``FuncSol`` 签名是
    ``POINTER(c_double)``，**没有**复数通道。

线程安全 / 生命周期:
    - 每个实例在 ``__init__`` 里生成一个 ``CFUNCTYPE`` 回调并保存到 ``self._fn``：
      这个引用**必须**保留，回调被 GC 后 C 侧再调用会崩溃。
    - 回调闭包捕获了实例（``solver_instance``），但**实际没有使用它** —— ``ctx``
      也只是为了让签名与 ``FuncSol`` 一致，回调内部不看 ``ctx``。
    - 同一实例被多线程同时调用没有互斥保护（``spsolve`` 本身是 SciPy 调用，各次调用
      之间不共享矩阵缓存，但本模块不加锁）。
    - :attr:`SciPySolver.handle` 是 ``id(self)``，只在进程内唯一，**不是** C 指针。

失败行为:
    所有异常都被吞掉：``print`` 一条到 stderr，返回 ``-1``（C 回调里同样如此），
    **不抛异常**、也**不自动回退**到别的求解器。依赖在**导入时**固定：
    ``import scipy.sparse`` / ``from scipy.sparse.linalg import spsolve``，SciPy 没装
    时导入本模块直接 ``ImportError``（没有 try/except 兜底）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 没有 C++ 内核对应但复用
``c_solve_fn`` 的 ABI、COO / 0 基 / 重复项求和、直接法无容差、只有 real float64、
回调必须保活、``ctx`` 实际未被使用、失败只返回 -1 且不回退、SciPy 缺失时导入即失败。
"""


import sys
from ctypes import c_double, c_int, c_void_p, cast, CFUNCTYPE, POINTER

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve


# ── C callback 生成 ───────────────────────────────────────────────────

def _make_solve_callback(solver_instance):
    """生成一个 C 兼容的回调函数，在回调内部完成 COO → CSR → SuperLU 求解.

    CFUNCTYPE 工厂函数会将 Python 函数包装为 C 函数指针.

    Args:
        solver_instance (SciPySolver): 被闭包捕获的求解器实例。⚠️ 回调里**并未使用**
            它（见 Notes），保留这个参数只是为了接口对称。

    Returns:
        CFUNCTYPE: 签名为 ``int(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``
        的 C 函数指针对象。调用方**必须**保持它的引用（本模块存在 ``self._fn`` 里），
        否则被 GC 回收后 C 侧再调用就会崩溃。

    Notes:
        - 回调内部把 ctypes 指针转成 numpy 视图（``np.ctypeslib.as_array``，不复制），
          用 COO 建矩阵 → ``tocsr()`` → ``spsolve``，再把结果写回 ``x`` 缓冲区。
        - ``ctx`` 形参被忽略（实例是闭包捕获的），传什么都不会影响求解。
        - 任何异常都会被捕获：``print`` 到 stderr 并返回 ``-1``。
        - ⚠️ 原注释说"转发到 solver_instance.solve()"，但**实际没有调用**：
          回调自己重写了一遍"建矩阵 + spsolve + 写回"的流程。所以改求解逻辑时
          :meth:`SciPySolver.solve` 与这里**两处都要改**。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes —— 回调保活、``ctx`` 被忽略、
    异常吞掉返回 -1，以及"并没有真的调用 solver_instance.solve()"这一与注释不符的事实。
    """

    @CFUNCTYPE(c_int, c_void_p, c_int, c_int,
               POINTER(c_int), POINTER(c_int), POINTER(c_double),
               POINTER(c_double), POINTER(c_double), c_int)
    def callback(ctx, n, nnz, rows_p, cols_p, vals_p, x_p, b_p, with_guess):
        try:
            # ctypes pointer → numpy
            rows_np = np.ctypeslib.as_array(rows_p, shape=(nnz,))
            cols_np = np.ctypeslib.as_array(cols_p, shape=(nnz,))
            vals_np = np.ctypeslib.as_array(vals_p, shape=(nnz,))
            b_np = np.ctypeslib.as_array(b_p, shape=(n,))

            # COO → CSR
            A = sp.coo_matrix((vals_np, (rows_np, cols_np)), shape=(n, n))
            A = A.tocsr()

            # Solve
            result = spsolve(A, b_np)

            # Write solution → x buffer
            x_np = np.ctypeslib.as_array(x_p, shape=(n,))
            x_np[:] = result
            return 0
        except Exception as e:
            print(f'SciPySolver error: {e}', file=sys.stderr)
            return -1

    return callback


# ── SciPySolver ───────────────────────────────────────────────────────

class SciPySolver:
    """基于 scipy.sparse.linalg.spsolve (SuperLU) 的稀疏直接求解器.

    特点:
    - 纯 Python 实现，无需编译
    - COO 三元组输入（与 FuncSol 兼容）
    - 适用于一般稀疏方阵（自动 SuperLU 分解）
    - 小到中等规模（n < 5e4），大规模用迭代法

    与 C++ 求解器的关系:
        本类**没有**对应的 C++/DLL 实现（``zml/linear_eqs/`` 里没有 SciPy 求解器）。
        它只提供 ``fn`` / ``ctx`` 两个属性，让需要 ``FuncSol`` 的 C 接口
        （``FlowSol.iterate`` / ``ThermalSol.iterate`` / ``DynSys.iterate``）也能用
        SciPy 求解。矩阵格式（COO、0 基）与返回码约定都跟 ``zmlx.exts._sol`` 一致。

    Notes:
        - 构造只做两件事：``self._handle = id(self)``、
          ``self._fn = _make_solve_callback(self)``。``_fn`` **必须**保活。
        - 没有容差，也没有 ``set_tolerance`` / ``get_tolerance``（直接法）。
        - 不继承 ``HasHandle``，不持有任何 C 句柄，因此也没有 ``__del__``。

    Modified by DeepSeek, 2026-11-20: 补与 C++ 求解器的关系（无对应实现）、
    ``fn``/``ctx`` 的用途、``_fn`` 保活与"没有容差接口"。
    """

    def __init__(self):
        """创建求解器并生成 C 回调.

        Returns:
            None（构造器）。

        Notes:
            - ``self._handle = id(self)``：只作 ``ctx`` 用，进程内唯一、**不是** C 指针，
              不要跨进程/序列化传递。
            - ``self._fn = _make_solve_callback(self)``：生成 ``CFUNCTYPE`` 回调，
              **必须**存成实例属性保活，否则 C 侧会拿到悬空函数指针。
            - 这里不做 SciPy 可用性检查：``import scipy`` 在模块顶部，SciPy 缺失时
              模块根本导入不进来。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有）—— handle 的含义、
        回调保活与无可用性检查。
        """
        self._handle = id(self)
        self._fn = _make_solve_callback(self)

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """求解 Ax = b (直接法，忽略 with_guess).

        Args:
            rows, cols, vals: COO 三元组（int32/float64 numpy 或 ctypes 数组，长度 nnz）
            x: 解向量缓冲区 (in/out, float64, 长度 n)
            b: 右端项 (float64, 长度 n)
            with_guess: 忽略（直接法）

        Returns:
            int: ``0`` = 成功；``-1`` = 过程中抛了异常（已 ``print`` 到 stderr）。

        Notes:
            - 非 numpy 输入会用 ``np.ctypeslib.as_array`` 转成**视图**（不复制），
              长度取 ``len(...)``；所以传入的 ctypes 数组必须支持 ``len()``。
            - ``n`` 取 ``len(b)``，矩阵按 ``(n, n)`` 构建；COO 的重复项在 ``tocsr()``
              时求和。
            - ``x`` 必须是可写的 float64 缓冲区（numpy 数组或 ctypes 数组）。
            - 不抛异常：连 ``spsolve`` 对奇异矩阵的报错也会被吞掉、只返回 ``-1``。
            - 本方法**不经过** :attr:`fn` —— C 侧回调走的是
              ``_make_solve_callback`` 里那份重复实现（两处逻辑要一起改）。

        Modified by DeepSeek, 2026-11-20: 补 Returns 里 -1 的含义、``as_array`` 是视图、
        重复项求和、不抛异常，以及"不经过 fn"（两处逻辑重复）。
        """
        # 统一转为 numpy
        if not isinstance(rows, np.ndarray):
            rows = np.ctypeslib.as_array(rows, shape=(len(rows) if hasattr(rows, '__len__') else 0,))
        if not isinstance(cols, np.ndarray):
            cols = np.ctypeslib.as_array(cols, shape=(len(cols) if hasattr(cols, '__len__') else 0,))
        if not isinstance(vals, np.ndarray):
            vals = np.ctypeslib.as_array(vals, shape=(len(vals) if hasattr(vals, '__len__') else 0,))
        if not isinstance(b, np.ndarray):
            b_np = np.ctypeslib.as_array(b, shape=(len(b) if hasattr(b, '__len__') else 0,))
        else:
            b_np = b

        n = len(b_np)

        try:
            A = sp.coo_matrix((vals, (rows, cols)), shape=(n, n))
            A = A.tocsr()
            result = spsolve(A, b_np)

            if not isinstance(x, np.ndarray):
                x_np = np.ctypeslib.as_array(x, shape=(n,))
            else:
                x_np = x
            x_np[:] = result
            return 0
        except Exception as e:
            print(f'SciPySolver error: {e}', file=sys.stderr)
            return -1

    @property
    def fn(self):
        """FuncSol C 函数指针.

        Returns:
            CFUNCTYPE: 构造时生成并保存在 ``self._fn`` 的回调对象
            （``int(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``）。
            永远不是 ``None`` —— SciPy 缺失时模块导入就失败了，走不到这里。

        Notes:
            与 :attr:`ctx` 成对使用。回调对象随实例一起被 GC，实例释放后不要把这对
            指针再交给 C 侧。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来只有一行）—— 返回类型、
        来源 ``self._fn``、与 ``ctx`` 配对、生命周期。
        """
        return self._fn

    @property
    def ctx(self):
        """上下文指针（= id(self)），与 fn 配对.

        Returns:
            c_void_p: 包着 ``id(self)`` 的 ``c_void_p``。C 侧只把它原样回传给回调，
            而回调**并不使用**它（实例是闭包捕获的）。

        Notes:
            它不是真正的 C 对象地址，只保证进程内唯一；跨进程或序列化没有意义。
            必须和 :attr:`fn` 成对使用。

        Modified by DeepSeek, 2026-11-20: 补返回类型、回调并不使用它、不是真实 C 指针，
        以及与 ``fn`` 配对。
        """
        return c_void_p(self._handle)

    @property
    def handle(self):
        """实例标识（= ``id(self)``），**不是** C 句柄.

        Returns:
            int: ``id(self)``；进程内唯一，仅用于调试/``ctx``。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有说明）。
        """
        return self._handle

    def __repr__(self):
        """返回调试用的字符串表示（类型名与 ``id(self)``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return f'{type(self).__name__}(handle={self._handle})'
