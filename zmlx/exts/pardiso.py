"""Intel MKL PARDISO 直接求解器 Python 封装.

通过独立的 pardiso.dll 提供 PARDISO 稀疏直接求解器,
与 zml.dll 无依赖. 支持 SPD (mtype=2, LDL^T) 和通用 (mtype=11, LU) 模式.

使用方式:
    from zmlx.exts.pardiso import PARDISOSolver
    solver = PARDISOSolver()           # 默认 SPD 模式
    err = solver.solve(rows, cols, vals, x, b)

    # 作为 FuncSol callback 使用:
    # solver.fn  → C 函数指针
    # solver.ctx → 上下文指针 (solver.handle)

C++/DLL 对应:
    本模块**不在** C++ 内核（仓库根的 ``zml/``）里 —— 内核只有 Eigen 的 6 个求解器
    （``zml/linear_eqs/*.h``）。``pardiso.dll`` 的源码就在本目录的 ``pardiso.cpp``
    （与 ``pardiso.dll`` 一起构建），导出（``extern "C"``）**只有 3 个符号**：
        ``new_pardiso_sol(mtype)``   创建 state（内部调 ``pardisoinit``）
        ``del_pardiso_sol(state)``   释放（若分解过，先用 phase=-1 释放 MKL 内部内存）
        ``pardiso_sol_solve(...)``   与 ``c_solve_fn`` 完全相同的签名，可直接当 FuncSol
    因此 :attr:`PARDISOSolver.fn` / :attr:`PARDISOSolver.ctx` 可以直接交给
    ``FlowSol.iterate(..., solver=...)`` / ``ThermalSol.iterate(..., solver=...)`` /
    ``DynSys.iterate(dt, solver=...)``（``Seepage.iterate`` 会转发给 ``FlowSol``）。
    ⚠️ ``pardiso.py`` 里还调用了 ``pardiso_sol_set_msglvl``，但**当前 DLL 没有这个导出**
    （见 :class:`PARDISOSolver` 的 ``msglvl`` 说明）。

求解器家族:
    **直接法**：固定走 PARDISO 的三个阶段 —— 分析 (phase=11) → 分解 (phase=22) →
    求解 (phase=33)。没有容差、没有最大迭代次数，也不需要初值
    （``pardiso_sol_solve`` 的 ``with_guess`` 形参写成 ``int /*with_guess*/``，被忽略）。

稀疏矩阵格式:
    与 ``zmlx.exts._sol`` 一致 —— **COO 三元组**，不是 CSR：``rows[k]`` / ``cols[k]`` /
    ``vals[k]`` 是第 k 个非零元的行号 / 列号 / 数值，三者长度都等于 ``nnz``；
    ``n`` 由 ``len(b)`` 给出。行/列索引是 **0 基**：``pardiso.cpp`` 的 ``coo_to_csr``
    显式校验 ``0 <= rows[k], cols[k] < n``，随后统一 ``+1`` 转成 PARDISO 的 1 基。
    - 同一 ``(i, j)`` 重复出现会被**求和**（``coo_to_csr`` 里 sort + merge）。
    - 越界索引返回 ``-3``（不抛异常、也不会因此崩溃）。
    - 数组必须是 ctypes 能当指针传的对象（典型是 ``(c_int*nnz)()`` /
      ``(c_double*nnz)()``；也可以 ``np.ctypeslib.as_ctypes(arr)``）。⚠️ **直接传
      ``numpy.ndarray`` 会抛 ``ctypes.ArgumentError``**，因为 ``solve`` 里给
      ``pardiso_sol_solve`` 声明的 argtypes 是 ``POINTER(c_int)`` /
      ``POINTER(c_double)``。
    - ``mtype == 2`` 时**只保留 ``row >= col`` 的下三角项**，上三角项被**丢弃**；
      所以给完整对称矩阵是安全的，但上三角的值不参与计算。
    - 若按上面规则过滤后一个非零元都不剩（例如只给了严格上三角），返回 ``-4``。

mtype（原样透传给 MKL PARDISO，语义由 MKL 定义）:
    - ``2``  : 实对称正定，只存下三角（**本类默认值**）；
    - ``-2`` : 实对称（不定），存完整矩阵（``zmlx/ui/plugins/solver_menu.py`` 用的就是它）；
    - ``11`` : 实非对称，完整矩阵 → LU 分解。
    ``pardiso.cpp`` 只对 ``mtype == 2`` 做了下三角过滤，其余取值一律保留全部三元组。

容差 / 最大迭代:
    都没有（直接法）。``pardiso.cpp`` 里固定的 ``iparm``：``iparm[0]=1``（使用用户传入的
    iparm）、``iparm[1]=2``（重排，注释写 "sequential METIS"）、``iparm[7]=1``（1 步迭代
    精化）。这些值本模块**不可调** —— DLL 没有导出对应的 setter。

复数 / 浮点:
    只支持 **real double**：``vals`` / ``x`` / ``b`` 都是 ``double``，``pardiso.cpp`` 内部是
    ``std::vector<double>``。**没有**复数版本。

线程安全 / 生命周期:
    - 每个 :class:`PARDISOSolver` 持有自己的 ``pardiso_sol_state``（含 ``pt[64]`` 和缓存的
      CSR 数组），同一个句柄**不能并发求解**；本模块不加锁。
    - :meth:`PARDISOSolver.solve` 会把本次的 CSR 缓存在 state 里（``n_cached``），供
      ``del_pardiso_sol`` 用 phase=-1 释放；所以实例存活期间 MKL 内部内存会一直占着。
    - ⚠️ ``__del__`` 会调用 ``del_pardiso_sol`` 释放句柄 —— **包括**构造时外部传入
      ``handle`` 的情况（前提：DLL 已加载且句柄非空）。这与 ``zmlx.exts._sol`` 里
      ``HasHandle`` 的语义相反（那边传入 handle 时不接管所有权），混用时要注意别让
      两边都去释放同一个句柄。

可用性与回退:
    ``pardiso.dll`` 在**导入本模块时**加载（``_dll = _load_pardiso_dll()``）：先按
    :func:`_find_mkl_bin` 找 MKL 运行时并预加载，再找 ``pardiso.dll``（模块同目录优先，
    然后系统搜索路径）。加载失败**只发一条 ``warn``、不抛异常**，``_dll`` 变成 ``None``；
    之后 :attr:`PARDISOSolver.fn` 返回 ``None``、:meth:`PARDISOSolver.solve` 直接返回
    ``-999``、``handle`` / ``ctx`` 为 ``None``。**没有**自动回退到 ``zmlx.exts._sol``
    或 ``scipy`` —— 要回退得由调用方自己选求解器。

失败行为（以 ``pardiso.cpp`` 为准）:
    :meth:`PARDISOSolver.solve` 用返回码表示结果，不抛异常：
        ``0``    成功；
        ``-1``   句柄为空（``p_self == nullptr``）；
        ``-2``   ``n <= 0`` 或 ``nnz <= 0``；
        ``-3``   有行列索引越界；
        ``-4``   过滤后没有剩下任何非零元；
        ``>0``   MKL PARDISO 在 phase 11/22/33 返回的 ``error``（原样返回）；
        ``-999`` **仅 Python 侧**：``pardiso.dll`` 未加载（``_dll is None``），
                 不会调用 DLL。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 以本目录 ``pardiso.cpp`` 与导出的
3 个符号为准的 C++/DLL 说明、COO 三元组与 0 基、mtype 语义与 mtype=2 的下三角过滤、
直接法无容差、iparm 固定值、只支持 real double、线程/生命周期（含 ``__del__`` 接管外部
handle）、可用性与"不回退"，以及 -1/-2/-3/-4/-999 与 PARDISO 正错误码的完整失败码表。
"""


from zmlx.system import warn
import ctypes
import os
import sys
from ctypes import c_double, c_int, c_void_p, POINTER, cast

from zmlx.exts._sol import FuncSol

# ── DLL 加载 ──────────────────────────────────────────────────────────

def _find_mkl_bin():
    """查找 MKL 运行时 DLL 所在目录.

    依次尝试三种安装形态（与 ``_preload_mkl`` / ``_load_pardiso_dll`` 配套）：

    1. conda / pip 装到解释器根目录：``<sys.prefix>/Library/bin/mkl_rt.3.dll``；
    2. pip 装到 site-packages：遍历 ``sys.path`` 找
       ``<path>/mkl/Library/bin/mkl_rt.{3,2,1}.dll``；
    3. 环境变量 ``MKLROOT`` 下的 ``bin/`` 目录。

    Returns:
        str | None: 找到时返回**目录**路径（不是 dll 路径）；都没找到返回 ``None``。

    Notes:
        只判断文件/目录是否存在，不校验 DLL 能否加载（能否加载由
        :func:`_preload_mkl` 里的 ``ctypes.CDLL`` 决定）。
        版本搜索顺序固定为 ``mkl_rt.3.dll`` → ``mkl_rt.2.dll`` → ``mkl_rt.1.dll``。

    Modified by DeepSeek, 2026-11-20: 补三级搜索顺序、Returns 与"只查存在性"。
    """
    # 1. conda/pip mkl
    lib = os.path.join(sys.prefix, 'Library', 'bin')
    dll = os.path.join(lib, 'mkl_rt.3.dll')
    if os.path.isfile(dll):
        return lib

    # 2. pip mkl (site-packages/mkl/Library/bin/)
    for sp in sys.path:
        for name in ('mkl_rt.3.dll', 'mkl_rt.2.dll', 'mkl_rt.1.dll'):
            p = os.path.join(sp, 'mkl', 'Library', 'bin', name)
            if os.path.isfile(p):
                return os.path.dirname(p)

    # 3. %MKLROOT%
    mklroot = os.environ.get('MKLROOT', '')
    if mklroot:
        for sub in ('bin',):
            d = os.path.join(mklroot, sub)
            if os.path.isdir(d):
                return d

    return None


def _preload_mkl():
    """预加载 MKL 运行时 DLL, 确保 pardiso.dll 能找到依赖.

    先用 :func:`_find_mkl_bin` 定位目录，然后：

    1. 若当前平台有 ``os.add_dll_directory``（Python 3.8+ on Windows），把该目录加进
       DLL 搜索路径；``OSError`` 被吞掉（不影响后续尝试）；
    2. 按 ``mkl_rt.3.dll`` → ``mkl_rt.2.dll`` → ``mkl_rt.1.dll`` 顺序 ``ctypes.CDLL``
       预加载**第一个存在的**，加载失败（``OSError``）也吞掉，然后**立即**
       ``return``（不再试后面的版本名）。

    Returns:
        str | None: 成功走到预加载分支时返回 MKL 目录（即使 ``CDLL`` 失败也返回该目录）；
        没找到 MKL 目录时返回 ``None``（隐式返回）。

    Notes:
        本函数只是"尽力而为"：真正的失败会推迟到 ``pardiso.dll`` 加载时由
        :func:`_load_pardiso_dll` 报告。没有返回值检查，调用方
        （:func:`_load_pardiso_dll`）也不看它的结果。

    Modified by DeepSeek, 2026-11-20: 补两步流程、版本顺序、异常被吞掉、Returns
    与"尽力而为"的定位。
    """
    mkl_bin = _find_mkl_bin()
    if mkl_bin is not None:
        if hasattr(os, 'add_dll_directory'):
            try:
                os.add_dll_directory(mkl_bin)
            except OSError:
                pass
        for name in ('mkl_rt.3.dll', 'mkl_rt.2.dll', 'mkl_rt.1.dll'):
            p = os.path.join(mkl_bin, name)
            if os.path.isfile(p):
                try:
                    ctypes.CDLL(p)
                except OSError:
                    pass
                return mkl_bin


def _load_pardiso_dll():
    """加载 pardiso.dll.

    先调 :func:`_preload_mkl` 让 MKL 运行时先就位（否则 ``pardiso.dll`` 的依赖解析会
    失败），然后：

    1. 优先加载本模块同目录的 ``pardiso.dll``（``os.path.realpath(__file__)`` 所在目录）；
    2. 该文件不存在时退回 ``'pardiso.dll'``，交给系统搜索路径。

    Returns:
        ctypes.CDLL | None: 加载成功返回 CDLL；失败返回 ``None``。

    Raises:
        不抛出：``OSError`` 被捕获，改为一条 ``zmlx.system.warn``
        （``Cannot load pardiso.dll: ...``）。注意这里是 ``warn`` 而不是沉默 ——
        导入 :mod:`zmlx.exts.pardiso` 时就会打印（实测：缺少 MKL 运行时的机器上
        ``_dll`` 为 ``None``，同时看到这条警告）。

    Notes:
        模块级 ``_dll = _load_pardiso_dll()`` 只在**导入时**执行一次。加载失败后
        :class:`PARDISOSolver` 仍可实例化，但 ``fn`` 为 ``None``、``solve`` 返回 -999。

    Modified by DeepSeek, 2026-11-20: 补查找顺序、Returns、不抛异常与"导入时执行一次"。
    """
    _preload_mkl()
    here = os.path.dirname(os.path.realpath(__file__))
    dll_path = os.path.join(here, 'pardiso.dll')
    if not os.path.isfile(dll_path):
        dll_path = 'pardiso.dll'  # try system search
    try:
        return ctypes.CDLL(dll_path)
    except OSError as e:
        import warnings
        warn(f'Cannot load pardiso.dll: {e}')
        return None


_dll = _load_pardiso_dll()

# ── PARDISOSolver ─────────────────────────────────────────────────────

class PARDISOSolver:
    """Intel MKL PARDISO 稀疏直接求解器.

    支持两种矩阵类型:
    - mtype=2  (默认): SPD → LDL^T 分解
    - mtype=11:        一般非对称 → LU 分解

    Args:
        mtype: 矩阵类型, 2=SPD, 11=general. 原样透传给 MKL PARDISO；负值表示
            "存完整矩阵"，例如 ``-2`` = 实对称不定（``zmlx/ui/plugins/solver_menu.py``
            默认就传 -2）。
        msglvl: PARDISO 消息级别 (0=静默, 1=统计信息).
            ⚠️ 当前 ``pardiso.dll`` **没有** ``pardiso_sol_set_msglvl`` 这个导出
            （实测该 DLL 只导出 ``new_pardiso_sol`` / ``del_pardiso_sol`` /
            ``pardiso_sol_solve`` 三个符号），所以传非 0 的 ``msglvl`` 会在
            :meth:`__init__` 里抛 ``AttributeError``。保持默认 0。
        handle: 已存在的 C 侧求解器句柄. 提供时**不再**调用 ``new_pardiso_sol``，
            也不会设置 ``msglvl``（那句只在"新建句柄"的分支里）。

    C++/DLL 对应:
        源码是本目录的 ``pardiso.cpp``（独立 DLL，不依赖 zml.dll，也不在 C++ 内核
        ``zml/linear_eqs/`` 里）。求解流程固定为 phase 11 分析 → phase 22 分解 →
        phase 33 求解；``iparm[0]=1`` / ``iparm[1]=2`` / ``iparm[7]=1`` 由源码写死、
        不可调。

    输入格式:
        **COO 三元组**（不是 CSR）：``rows`` / ``cols`` / ``vals`` 长度都是 ``nnz``，
        行/列为 **0 基**，重复项求和，越界返回 ``-3``。``mtype == 2`` 时只保留
        ``row >= col`` 的下三角项（上三角被丢弃），过滤后一个都不剩则返回 ``-4``。

    Notes:
        - 本类**不继承** ``HasHandle``：句柄存在 ``self._handle`` 里，由
          :meth:`__del__` 调 ``del_pardiso_sol`` 释放 —— **包括**构造时由外部传入
          ``handle`` 的情况。
        - 同一实例不可并发求解（MKL 的 handle 不是线程安全的）；本类不加锁。
        - ``pardiso.dll`` 加载失败时（``_dll is None``）仍可实例化：``handle`` /
          ``ctx`` 为 ``None``、``fn`` 为 ``None``、:meth:`solve` 返回 ``-999``，
          **不会**自动回退到别的求解器。

    Modified by DeepSeek, 2026-11-20: 补 mtype 负值的含义、``msglvl`` 对应的导出在
    当前 DLL 里不存在（会 AttributeError）、handle 分支不做 msglvl 设置、
    C++/DLL 出处与阶段/iparm、COO 格式与 mtype=2 的下三角过滤、不继承 HasHandle
    且 ``__del__`` 会释放外部句柄、以及"无回退"。
    """

    def __init__(self, mtype=2, msglvl=0, handle=None):
        """创建 PARDISO 求解器，并在需要时分配 C 侧状态.

        Args:
            mtype (int): 矩阵类型，直接传给 ``new_pardiso_sol(mtype)``（C 侧是
                ``MKL_INT``，即 ``int``）。默认 2。
            msglvl (int): 消息级别。非 0 时调用 ``pardiso_sol_set_msglvl`` —— 该符号
                在当前 ``pardiso.dll`` 里不存在，因此非 0 会抛 ``AttributeError``。
            handle: 已存在的 C 侧句柄。给定时走"包装已有对象"分支：不新建状态、
                不设置 ``msglvl``，但 :meth:`__del__` 仍会释放它。

        Raises:
            AttributeError: ``msglvl != 0``、句柄是新建的，而 DLL 没有
                ``pardiso_sol_set_msglvl`` 导出（= 当前 DLL 的情况）。

        Notes:
            这里没有显式的 DLL 可用性检查：``_dll is None`` 时只是把
            ``self._handle`` 设为 ``None``，实例照样构造成功。

        Modified by DeepSeek, 2026-11-20: 补 docstring（原来没有）—— mtype/msglvl
        的去向、handle 分支、msglvl 的 ``AttributeError`` 与 DLL 缺失时的行为。
        """
        self._mtype = mtype
        if handle is not None:
            self._handle = handle
        elif _dll is not None:
            fn = _dll.new_pardiso_sol
            fn.restype = c_void_p
            fn.argtypes = [c_int]
            self._handle = fn(mtype)
            if self._handle is not None and msglvl != 0:
                _dll.pardiso_sol_set_msglvl(self._handle, msglvl)
        else:
            self._handle = None

    @property
    def handle(self):
        """C 侧求解器句柄 (opaque pointer).

        Returns:
            int | None: ``pardiso_sol_state*`` 的地址（ctypes 返回的整数/``c_void_p``）；
            ``pardiso.dll`` 未加载或 ``new_pardiso_sol`` 返回空时为 ``None``。

        Notes:
            句柄由本实例"拥有"（:meth:`__del__` 会释放它），不要再交给别的包装对象，
            否则可能被释放两次。

        Modified by DeepSeek, 2026-11-20: 补返回类型、为 None 的情形与所有权。
        """
        return self._handle

    @property
    def fn(self):
        """FuncSol C 函数指针, 用于传递给需要 solver callback 的底层函数.

        Returns:
            FuncSol | None: ``pardiso_sol_solve`` 的 ``CFUNCTYPE`` 视图；``pardiso.dll``
            未加载时返回 ``None``（**不是**抛异常）。可直接交给
            ``FlowSol.iterate(..., solver=...)`` /
            ``ThermalSol.iterate(..., solver=...)`` /
            ``DynSys.iterate(dt, solver=...)``（``Seepage.iterate`` 转发给 ``FlowSol``），
            与 :attr:`ctx` 成对使用。

        Notes:
            C 侧签名与 ``zmlx.exts._sol.FuncSol`` 完全相同：
            ``fn(ctx, n, nnz, rows, cols, vals, x, b, with_guess)``，返回 0 成功。
            ``pardiso_sol_solve`` 的 restype/argtypes 只在 :meth:`solve` 里设置，
            ``fn`` 这里只是 ``cast`` 成 ``FuncSol`` 的形状。

        Modified by DeepSeek, 2026-11-20: 补返回类型（None 而不是异常）、C 侧签名、
        与 ctx 配对、被哪些 iterate 消费，以及 argtypes 只在 solve 里设置。
        """
        if _dll is None:
            return None
        return cast(_dll.pardiso_sol_solve, FuncSol)

    @property
    def ctx(self):
        """上下文指针, 与 fn 配对传递给 C callback 的 ctx 参数.

        Returns:
            值就是 :attr:`handle`（``pardiso_sol_state*``，通常为整数）；
            ``pardiso.dll`` 未加载时为 ``None``。

        Notes:
            必须和 :attr:`fn` 成对使用。``None`` 传到 C 侧会命中
            ``if (!s) return -1;``，所以 DLL 未加载时不要拿这对指针去求解。

        Modified by DeepSeek, 2026-11-20: 补它等于 handle、DLL 缺失时为 None，
        以及 None 句柄在 C 侧对应返回 -1。
        """
        return self._handle

    def solve(self, rows, cols, vals, x, b, with_guess=False):
        """求解 Ax = b (直接法, 忽略 with_guess).

        Args:
            rows: COO 行号 (ctypes 数组, int32, 长度 nnz, **0 基**;
                传 numpy.ndarray 会抛 ``ctypes.ArgumentError``)
            cols: COO 列号 (ctypes 数组, int32, 长度 nnz, 0 基)
            vals: 稀疏矩阵值 (ctypes 数组, c_double, 长度 nnz)
            x: 解向量 (in/out, ctypes 数组, c_double, 长度 n). 成功时被覆盖为解；
                失败时通常保持原值（C 侧只在 phase 33 才把解写进 x；phase 33 内部报错时
                是否已部分写入取决于 MKL）。
            b: 右端项 (ctypes 数组, c_double, 长度 n)
            with_guess: 忽略 (直接法不使用初值；C 侧形参写成 ``int /*with_guess*/``)

        Returns:
            int: ``0`` = 成功；``-999`` = ``pardiso.dll`` 未加载（本函数直接返回，
                不会调用 DLL）；``-1`` = 句柄为空；``-2`` = ``n <= 0`` 或
                ``nnz <= 0``；``-3`` = 行列索引越界；``-4`` = 过滤后没有非零元
                （例如 mtype=2 却只给了严格上三角）；``> 0`` = MKL PARDISO 在
                phase 11/22/33 报的 ``error``（原样返回）。

        Notes:
            - ``n`` 取 ``len(b)``、``nnz`` 取 ``len(rows)``，C 侧只按这两个数读数组，
              所以必须与数组实际长度一致。
            - ``mtype == 2`` 时只保留 ``row >= col`` 的下三角项，上三角被丢弃；
              同一 ``(i, j)`` 重复出现会被求和。
            - 每次调用都重新走"分析 + 分解 + 求解"三阶段（没有复用分解的接口），
              所以同一矩阵反复求解并不省时间。
            - 不抛异常：所有失败都用返回码表示。数组在调用期间必须保持存活。

        Modified by DeepSeek, 2026-11-20: 补 COO / 0 基、完整返回码表（-999 / -1 / -2 /
        -3 / -4 / PARDISO 正错误码）、失败时不写 x、mtype=2 的下三角过滤，以及
        "每次重新分析+分解"。
        """
        if _dll is None:
            return -999
        fn = _dll.pardiso_sol_solve
        fn.restype = c_int
        fn.argtypes = [c_void_p, c_int, c_int,
                       POINTER(c_int), POINTER(c_int), POINTER(c_double),
                       POINTER(c_double), POINTER(c_double), c_int]
        return fn(self._handle,
                  len(b), len(rows),
                  rows, cols, vals, x, b,
                  1 if with_guess else 0)

    def __del__(self):
        """释放 C 侧句柄（前提：DLL 已加载且句柄非空）.

        Notes:
            - 调 ``del_pardiso_sol(handle)``；C 侧若分解过（``n_cached > 0``）会先用
              phase=-1 让 MKL 释放内部内存，再 ``delete`` 状态对象。
            - 整个过程包在 ``try/except`` 里，异常被吞掉；之后把 ``self._handle``
              置 ``None``，避免重复释放。
            - ⚠️ **外部传入的 ``handle`` 也会在这里被释放** —— 与
              ``zmlx.exts._sol`` 里 ``HasHandle`` 的语义相反（那边传入 handle 时不接管
              所有权）。同一个句柄不要被两个包装对象持有。
            - 不保证在解释器退出时一定执行（析构顺序不确定，模块全局 ``_dll`` 可能
              已经不在了）。

        Modified by DeepSeek, 2026-11-20: 补 docstring —— 释放流程（phase=-1 + delete）、
        异常被吞、"外部句柄也会被释放"这一与 HasHandle 相反的语义，以及退出时不保证执行。
        """
        if _dll is not None and self._handle is not None:
            try:
                fn = _dll.del_pardiso_sol
                fn.restype = None
                fn.argtypes = [c_void_p]
                fn(self._handle)
            except Exception:
                pass
            self._handle = None

    def __repr__(self):
        """返回调试用的字符串表示（mtype 与句柄）.

        Returns:
            str: 形如 ``PARDISOSolver(mtype=2 (SPD), handle=...)``。

        Notes:
            只有 ``mtype == 2`` 显示 ``SPD``，其它值（包括 ``-2`` 这种对称不定、
            ``11`` 这种非对称）一律显示 ``general`` —— 标签不精确，但不影响行为。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        mode = 'SPD' if self._mtype == 2 else 'general'
        return (f'{type(self).__name__}(mtype={self._mtype} ({mode}), '
                f'handle={self._handle})')
