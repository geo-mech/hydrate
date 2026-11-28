"""
默认求解器代码（**纯 Python，不调用内核**）。

存一段「创建求解器」的 Python 代码字符串；:func:`make_solver` 每次调用都用
``exec`` / ``eval`` 在**局部命名空间**里执行它，返回一个新实例（带 ``fn`` / ``ctx``，
供 :meth:`zmlx.exts.Seepage.iterate` 等的 ``solver=`` 参数使用）。每次新建实例是为了
避免多个线程/多个模型共用一个求解器时互相踩状态。

支持两种格式：

1. 完整语句（先试 ``exec``）::

       from zmlx.exts._sol import ICCGSolver
       solver = ICCGSolver(tolerance=1e-12)

2. 简单表达式（退而用 ``eval``）：``"ICCGSolver(tolerance=1e-12)"``；
   ``eval`` 的命名空间预置了 ``_sol`` 里的 6 个常用求解器类。

⚠️ 全局默认值 ``_default_code`` 是进程级状态：:func:`set_default_solver_code`
不是线程安全的；多线程下请各自传 ``code`` 或自己构造求解器。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补两种代码格式、局部命名空间/线程安全的原因、
eval 预置的求解器类，以及 ``set_default_solver_code`` 的进程级竞争。
"""


_default_code = (
    'from zmlx.exts._sol import ConjugateGradientSolver\n'
    'solver = ConjugateGradientSolver(tolerance=1e-20)'
)


def set_default_solver_code(code):
    """
    设置进程级的默认求解器代码（:func:`make_solver` 在 ``code=None`` 时用它）。

    Args:
        code: Python 代码字符串（格式见模块文档）。

    Returns:
        None

    Notes:
        只改模块级变量 ``_default_code``，**不是**线程安全的；设置后对所有后续
        调用生效，包括其他线程/模型。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与进程级语义。
    """
    global _default_code
    _default_code = code


def get_default_solver_code():
    """
    返回当前的默认求解器代码字符串。

    Returns:
        str: :func:`make_solver` 在 ``code=None`` 时会执行的代码。

    Modified by DeepSeek, 2026-11-20: 补 Returns（原为 1 行）。
    """
    return _default_code


def _make_eval_space():
    """创建 eval 命名空间，包含常见求解器类."""
    from zmlx.exts._sol import (
        BiCGSTABSolver,
        ConjugateGradientSolver,
        ICCGSolver,
        ILUBiCGSTABSolver,
        SimplicialLDLTSolver,
        SparseLUSolver,
    )
    return {
        'ConjugateGradientSolver': ConjugateGradientSolver,
        'ICCGSolver': ICCGSolver,
        'SparseLUSolver': SparseLUSolver,
        'SimplicialLDLTSolver': SimplicialLDLTSolver,
        'BiCGSTABSolver': BiCGSTABSolver,
        'ILUBiCGSTABSolver': ILUBiCGSTABSolver,
    }


def make_solver(code=None):
    """
    执行代码，创建一个**局部**的求解器实例。

    先按完整语句 ``exec(code)`` 执行并取命名空间里的 ``solver``；失败则按表达式
    ``eval(code)`` 求值（命名空间预置 6 个常用求解器类）。两条路都要求结果带
    ``fn`` 与 ``ctx`` 属性。

    Args:
        code: Python 代码字符串；None 时用 :func:`get_default_solver_code`。

    Returns:
        求解器实例（有 ``fn`` / ``ctx``，见 ``_sol.py`` 的说明）。

    Raises:
        ValueError: 代码执行失败，或结果不是求解器（没有 ``fn`` / ``ctx``）。

    Modified by DeepSeek, 2026-11-20: 补两级回退顺序、Returns 与 ValueError。
    """
    c = code or _default_code
    # 1) 完整语句 (exec，无需预定义空间，效率最高)
    d = {}
    try:
        exec(c, d)
        r = d.get('solver')
        if r is not None and hasattr(r, 'fn') and hasattr(r, 'ctx'):
            return r
    except Exception:
        pass
    # 2) 简单表达式 (eval，需预导入求解器类)
    try:
        r = eval(c, _make_eval_space())
        if hasattr(r, 'fn') and hasattr(r, 'ctx'):
            return r
    except (SyntaxError, NameError):
        pass
    raise ValueError(f'Not a solver: {c}')


def add_solver_log(msg):
    """
    把一条求解器日志追加到 ``app_data['_solver_logs']``（供诊断用）。

    Args:
        msg: 日志内容（通常为 str）。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 docstring。
    """
    from zmlx.system import app_data
    logs = app_data.get("_solver_logs")
    if isinstance(logs, list):
        logs.append(msg)
    else:
        logs = [msg]
        app_data.set("_solver_logs", logs)


def _test():
    # eval 表达式
    print('default:', get_default_solver_code())
    s = make_solver()
    print('solver:', s)
    # exec 语句
    s2 = make_solver(
        'from zmlx.exts._sol import ICCGSolver\n'
        'solver = ICCGSolver(tolerance=1e-12, shift=0.001)')
    print('exec:', s2)
    # eval with param
    set_default_solver_code('BiCGSTABSolver(tolerance=1e-8)')
    s3 = make_solver()
    print('eval:', s3)


if __name__ == '__main__':
    _test()
