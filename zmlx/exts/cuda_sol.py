"""CUDA GPU 稀疏线性求解器 Python 封装.

基于 CuPy/cupyx 实现 GPU 上的稀疏线性求解，
提供与 FuncSol 兼容的接口.

支持的求解方法:
    - direct:   cuSOLVER LU 直接分解 (默认)
    - cg:       ConjugateGradient (SPD)
    - bicgstab: BiCGSTAB (一般)
    - gmres:    GMRES (一般)
    - bicg:     BiCG (一般)

使用方式:
    from zmlx.exts.cuda_sol import CudaSolver
    solver = CudaSolver(method='cg', tol=1e-10)
    err = solver.solve(rows, cols, vals, x, b)

C++ 对应:
    **没有** —— 本模块不调用 C++ 内核（``zml/linear_eqs/*.h`` 里没有 GPU 求解器），
    求解全部在 CuPy 里完成。它只是把回调做成 ``zmlx.exts._sol.FuncSol`` 的形状
    （``int(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``，与
    ``zml/linear_eqs/c_solver.h`` 的 ``c_solve_fn`` 一致），因此可以传给
    ``FlowSol.iterate(..., solver=...)`` / ``ThermalSol.iterate(..., solver=...)`` /
    ``DynSys.iterate(dt, solver=...)``（``Seepage.iterate`` 会转发给 ``FlowSol``）。

求解器家族:
    ``direct`` 是**直接法**（cuSOLVER，一次分解）；``cg`` / ``bicgstab`` / ``gmres`` /
    ``bicg`` 是**迭代法**（cupyx 的迭代求解器）。方法名在**求解时**才分派：拼错不会在
    构造时报错，而是求解时打印 ``unknown method`` 并返回 ``-2``。

稀疏矩阵格式:
    **COO 三元组**（不是 CSR）：``rows`` / ``cols`` / ``vals`` 长度都是 ``nnz``，
    ``n`` 由 ``len(b)`` 给出；行/列是 **0 基**（``cp.sparse.coo_matrix`` 的约定），
    并被强制转成 ``int32``；重复项在 ``tocsr()`` 时求和。与 ``zmlx.exts._sol`` 的
    约定一致，所以同一个调用点换求解器不用改矩阵格式。

容差 / 最大迭代:
    - ``tol``：只对迭代法有效，默认 ``1e-10`` —— 这是**本模块的 Python 默认值**，
      不是 Eigen 的默认值（本模块不经过 Eigen）。
    - ``maxiter``：只对迭代法有效，默认 ``None`` = 交给 CuPy 的默认值。
    - ``direct`` 把 ``tol`` / ``maxiter`` 都忽略掉。
    - 迭代法不收敛时 ``info != 0``：打印一条消息并返回 ``-1``。

复数 / 浮点:
    只走 **real float64**：``vals`` / ``x`` / ``b`` 都 ``cp.asarray(..., dtype=float64)``，
    ``rows`` / ``cols`` 转成 ``int32``。**没有**复数或单精度通道。

可用性检测 / 回退:
    **没有**显式检测，也**没有**回退：
    - 模块导入时**不** ``import cupy``（那句在 ``_solve_core`` 里），所以没装 CuPy /
      没有 GPU 时本模块照样能导入；
    - 第一次真正求解时才 import；若失败（``ImportError``、CUDA 不可用、显存不足等），
      :meth:`CudaSolver.solve` 与 C 回调都会捕获异常、``print`` 到 stderr 并返回 ``-1``；
    - **不会**自动换回 CPU 求解器（要回退得调用方自己选）。

线程安全 / 生命周期:
    - ``self._fn`` 是构造时生成的 ``CFUNCTYPE`` 回调，**必须**保活；否则 C 侧拿到的是
      悬空函数指针。
    - 回调闭包捕获实例（``solver_instance``），``ctx`` 只为签名兼容，回调里不使用。
    - 本模块不加锁；同一实例/同一 CUDA 上下文被多线程并发求解时的行为由 CuPy/CUDA
      决定，本仓未验证。
    - :attr:`CudaSolver.handle` 是 ``id(self)``，不是 C 指针。

失败行为:
    统一用返回码：``0`` = 成功；``-1`` = 失败（迭代不收敛**或**过程中抛了异常）；
    ``-2`` = ``method`` 不认识。**不抛异常**（异常都被 ``try/except`` 吞掉并打印到
    stderr）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 无 C++ 内核对应但复用 ``c_solve_fn``
的 ABI、方法名在求解时才分派、COO / 0 基 / int32 / 重复项求和、``tol`` 是本模块默认值
而不是 Eigen 默认、CuPy 延迟导入且无可用性检测/无回退、回调保活与线程说明、
返回码 0/-1/-2。
"""


import sys
from ctypes import c_double, c_int, c_void_p, CFUNCTYPE, POINTER

import numpy as np


# ── C callback ────────────────────────────────────────────────────────

def _make_solve_callback(solver_instance):
    """生成 C 兼容回调，把 FuncSol 参数转给 ``solver_instance._solve_core``.

    Args:
        solver_instance (CudaSolver): 被闭包捕获的实例。回调**只用它**调用
            ``_solve_core``，不看 ``ctx``。

    Returns:
        CFUNCTYPE: 签名为 ``int(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``
        的 C 函数指针对象。调用方**必须**保持引用（本模块存在 ``self._fn`` 里），
        否则被 GC 回收后 C 侧再调用会崩溃。

    Notes:
        - 把 ctypes 指针转成 numpy 视图（``np.ctypeslib.as_array``，不复制），
          ``x`` 同时作为解缓冲区传下去，``with_guess`` 的 int 被转成 ``bool``。
        - 任何异常都会被捕获：``print`` 到 stderr 并返回 ``-1``。
        - 返回码与 :meth:`CudaSolver.solve` 一致：``0`` / ``-1`` / ``-2``。

    Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有）—— Args/Returns/Notes，
    回调保活、``with_guess`` 转 bool、异常吞掉。
    """

    @CFUNCTYPE(c_int, c_void_p, c_int, c_int,
               POINTER(c_int), POINTER(c_int), POINTER(c_double),
               POINTER(c_double), POINTER(c_double), c_int)
    def callback(ctx, n, nnz, rows_p, cols_p, vals_p, x_p, b_p, with_guess):
        try:
            rows_np = np.ctypeslib.as_array(rows_p, shape=(nnz,))
            cols_np = np.ctypeslib.as_array(cols_p, shape=(nnz,))
            vals_np = np.ctypeslib.as_array(vals_p, shape=(nnz,))
            b_np = np.ctypeslib.as_array(b_p, shape=(n,))
            x_np = np.ctypeslib.as_array(x_p, shape=(n,))
            return solver_instance._solve_core(
                n, rows_np, cols_np, vals_np, b_np, x_np, bool(with_guess))
        except Exception as e:
            print(f'CudaSolver error: {e}', file=sys.stderr)
            return -1

    return callback


# ── CudaSolver ────────────────────────────────────────────────────────

class CudaSolver:
    """基于 CuPy 的 GPU 稀疏求解器.

    支持 direct / cg / bicgstab / gmres / bicg 五种方法.

    Args:
        method: 求解方法 ('direct', 'cg', 'bicgstab', 'gmres', 'bicg')
        tol: 收敛容差 (仅迭代法有效，默认 1e-10)
        maxiter: 最大迭代次数 (仅迭代法有效，默认 None = CuPy 内置默认)

    C++ 对应:
        **没有** —— 全部在 CuPy 里实现（见模块文档）。本类只负责提供
        ``fn`` / ``ctx``，让需要 ``FuncSol`` 的 C 接口也能用 GPU 求解。

    Notes:
        - ``method`` 只在 :meth:`_solve_core` 里分派，构造时**不校验**；写错会在求解时
          打印 ``unknown method`` 并返回 ``-2``。
        - ``direct`` 用 ``cupyx.scipy.sparse.linalg.spsolve``，忽略 ``tol`` /
          ``maxiter`` / ``with_guess``。
        - 迭代法把 ``x`` 当前值当 ``x0``（仅当 ``with_guess`` 为真），并把 ``tol`` /
          ``maxiter`` 原样传给 cupyx。
        - 没有 ``set_tolerance`` / ``get_tolerance``：容差只在构造时给定。
        - 没有显式可用性检测、没有回退：CuPy 缺失或 CUDA 不可用时求解返回 ``-1``。

    Modified by DeepSeek, 2026-11-20: 补 C++ 对应（无）、method 构造时不校验、
    direct 与迭代法的参数差异、无 set/get_tolerance、无可用性检测与回退。
    """

    def __init__(self, method='direct', tol=1e-10, maxiter=None):
        """创建 GPU 求解器并生成 C 回调.

        Args:
            method: 'direct' / 'cg' / 'bicgstab' / 'gmres' / 'bicg' 之一（**不校验**）。
            tol: 迭代法容差，默认 1e-10；``direct`` 不用。
            maxiter: 迭代法最大迭代次数，默认 None（= CuPy 默认）；``direct`` 不用。

        Returns:
            None（构造器）。

        Raises:
            不抛出：这里不 ``import cupy``，也不做参数校验。

        Notes:
            - ``self._handle = id(self)``：只作 ``ctx`` 用，进程内唯一、**不是** C 指针。
            - ``self._fn = _make_solve_callback(self)``：生成的 ``CFUNCTYPE`` 回调
              **必须**保活（存在实例属性里）。
            - 参数只是存进 ``_method`` / ``_tol`` / ``_maxiter``；真正的分派与 CuPy 导入
              发生在第一次求解时。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有）—— 参数去向、不校验、
        不 import cupy、回调保活。
        """
        self._handle = id(self)
        self._fn = _make_solve_callback(self)
        self._method = method
        self._tol = tol
        self._maxiter = maxiter

    def _solve_core(self, n, rows, cols, vals, b, x_out, with_guess):
        """在 GPU 上完成一次求解（内部实现：:meth:`solve` 与 C 回调都走这里）.

        Args:
            n (int): 矩阵维度。
            rows (np.ndarray): COO 行号（会被转成 ``cp.int32``）。
            cols (np.ndarray): COO 列号（``cp.int32``）。
            vals (np.ndarray): COO 数值（``cp.float64``）。
            b (np.ndarray): 右端项（``cp.float64``）。
            x_out (np.ndarray): 解缓冲区（numpy float64 视图），成功时写入解；
                迭代法且 ``with_guess`` 为真时，其中现有的值会先被拷到 GPU 当 ``x0``。
            with_guess (bool): 是否用 ``x_out`` 的当前值作迭代初值。

        Returns:
            int: ``0`` = 成功；``-1`` = 迭代法不收敛（``info != 0``，已打印）；
            ``-2`` = ``method`` 不认识（已打印 ``unknown method``）。

        Raises:
            本方法**自己**不捕获异常：``import cupy`` 失败、CUDA 不可用、``spsolve``
            报错等都会向上抛，由 :meth:`solve` 或回调里的 ``try/except`` 兜住并转成
            ``-1``。

        Notes:
            - ``direct`` 分支忽略 ``tol`` / ``maxiter`` / ``with_guess``。
            - 迭代法分支：``x0 = cp.asarray(x_out)``（仅 ``with_guess`` 为真），
              ``tol`` / ``maxiter`` 原样透传给 cupyx。
            - 不收敛的消息打印到 **stdout**（其他错误打印到 **stderr**）—— 两者不一样。
            - 成功时 ``cp.asnumpy(x_g, out=x_out)`` 把结果写回**同一个** numpy 缓冲区。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有）—— Args/Returns/Raises/
        Notes，说明 x0 的来源、direct 与迭代法的区别、异常向上抛、不收敛打印到 stdout。
        """
        import cupy as cp

        vals_g = cp.asarray(vals, dtype=cp.float64)
        rows_g = cp.asarray(rows, dtype=cp.int32)
        cols_g = cp.asarray(cols, dtype=cp.int32)
        b_g = cp.asarray(b, dtype=cp.float64)

        A = cp.sparse.coo_matrix(
            (vals_g, (rows_g, cols_g)), shape=(n, n)).tocsr()

        method = self._method

        if method == 'direct':
            from cupyx.scipy.sparse.linalg import spsolve
            x_g = spsolve(A, b_g)

        elif method == 'cg':
            from cupyx.scipy.sparse.linalg import cg
            x0 = cp.asarray(x_out, dtype=cp.float64) if with_guess else None
            x_g, info = cg(A, b_g, x0=x0, tol=self._tol, maxiter=self._maxiter)
            if info != 0:
                print(f'CudaSolver CG: not converged (info={info})')
                return -1

        elif method == 'bicgstab':
            from cupyx.scipy.sparse.linalg import bicgstab
            x0 = cp.asarray(x_out, dtype=cp.float64) if with_guess else None
            x_g, info = bicgstab(A, b_g, x0=x0, tol=self._tol, maxiter=self._maxiter)
            if info != 0:
                print(f'CudaSolver BiCGSTAB: not converged (info={info})')
                return -1

        elif method == 'gmres':
            from cupyx.scipy.sparse.linalg import gmres
            x0 = cp.asarray(x_out, dtype=cp.float64) if with_guess else None
            x_g, info = gmres(A, b_g, x0=x0, tol=self._tol, maxiter=self._maxiter)
            if info != 0:
                print(f'CudaSolver GMRES: not converged (info={info})')
                return -1

        elif method == 'bicg':
            from cupyx.scipy.sparse.linalg import bicg
            x0 = cp.asarray(x_out, dtype=cp.float64) if with_guess else None
            x_g, info = bicg(A, b_g, x0=x0, tol=self._tol, maxiter=self._maxiter)
            if info != 0:
                print(f'CudaSolver BiCG: not converged (info={info})')
                return -1

        else:
            print(f'CudaSolver: unknown method {method}')
            return -2

        cp.asnumpy(x_g, out=x_out)
        return 0

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """求解 Ax = b.

        Args:
            rows, cols, vals: COO 三元组 (int32/float64)
            x: 解向量缓冲区 (in/out, float64, 长度 n)
            b: 右端项 (float64, 长度 n)
            with_guess: 是否使用 x 当前值作为迭代初值
        Returns:
            int: 0 = 成功, 非 0 = 失败

        Notes:
            - 非 numpy 输入用 ``np.ctypeslib.as_array`` 转成**视图**（不复制），长度取
              ``len(...)``；所以传入的 ctypes 数组必须支持 ``len()``。
            - ``n`` 取 ``len(b)``；COO 的重复项在 ``tocsr()`` 时求和，索引须在
              ``[0, n)`` 内（CuPy 侧未做越界检查）。
            - 返回码：``0`` 成功；``-1`` 失败（迭代不收敛 —— 消息打到 **stdout**；
              或过程中抛了异常 —— 消息打到 **stderr**）；``-2`` ``method`` 不认识
              （由 :meth:`_solve_core` 打印到 **stdout**）。
            - ``direct`` 忽略 ``with_guess``；迭代法在 ``with_guess=True`` 时把 ``x``
              的当前值当 ``x0``。
            - **不抛异常**、也**不回退**到 CPU 求解器：CuPy 缺失/CUDA 不可用都只是
              返回 ``-1``。

        Modified by DeepSeek, 2026-11-20: 补返回码 0/-1/-2 的完整含义、``as_array`` 是视图、
        重复项求和、direct 与迭代法对 ``with_guess`` 的不同处理，以及"不抛异常、不回退"。
        """
        if not isinstance(rows, np.ndarray):
            rows = np.ctypeslib.as_array(rows, shape=(len(rows),))
        if not isinstance(cols, np.ndarray):
            cols = np.ctypeslib.as_array(cols, shape=(len(cols),))
        if not isinstance(vals, np.ndarray):
            vals = np.ctypeslib.as_array(vals, shape=(len(vals),))
        if not isinstance(b, np.ndarray):
            b = np.ctypeslib.as_array(b, shape=(len(b),))
        if not isinstance(x, np.ndarray):
            x = np.ctypeslib.as_array(x, shape=(len(x),))

        try:
            return self._solve_core(len(b), rows, cols, vals, b, x, with_guess)
        except Exception as e:
            print(f'CudaSolver error: {e}', file=sys.stderr)
            return -1

    @property
    def fn(self):
        """FuncSol C 函数指针.

        Returns:
            CFUNCTYPE: 构造时生成并保存在 ``self._fn`` 的回调对象
            （``int(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``）。
            永远不是 ``None`` —— 这里不依赖 CuPy 是否可用（cupy 在求解时才 import）。

        Notes:
            与 :attr:`ctx` 成对使用。回调对象随实例一起被 GC，实例释放后不要把这对
            指针再交给 C 侧。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来只有一行）—— 返回类型、
        来源 ``self._fn``、不依赖 CuPy 可用性、与 ``ctx`` 配对、生命周期。
        """
        return self._fn

    @property
    def ctx(self):
        """上下文指针 (= id(self)), 与 fn 配对.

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
        """返回调试用的字符串表示（类型名、method、tol 与 ``id(self)``）。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        return (f'{type(self).__name__}(method={self._method}, '
                f'tol={self._tol}, handle={self._handle})')
