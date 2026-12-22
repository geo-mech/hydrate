"""
配置合并工具。

:func:`merge_opts` 把多个 dict（None / 非 dict 会被跳过）与关键字参数依次合并，
**后面的覆盖前面的**；``tfc.iterate`` / ``solve`` 与各模块的设置用它决定优先级。

配置合并工具.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。

Modified by DeepSeek, 2026-12-15: 新增选项键校验（:data:`ITERATE_OPT_KEYS` /
:data:`SOLVE_OPT_KEYS` / :func:`check_opts`）—— ``iterate`` / ``solve`` / ``set_solve``
的 ``strict=True`` 用它把拼错的选项变成 ``TypeError``；默认路径保持原有的静默容忍。
"""

import difflib

#: ``tfc.iterate`` 认识的选项键（``**global_opts`` 以及 ``*local_opts`` 里 dict 的键；
#: 局部 dict 还可以多一个 ``model``，在调用 merge_opts 之前已被 pop）。
ITERATE_OPT_KEYS = (
    'condition', 'time_max', 'dt', 'slots', 'cond_updaters', 'diffusions',
    'react_bufs',
)

#: ``tfc.solve`` / ``tfc.set_solve`` 的 ``**opt_sol`` 认识的键。
#: ``folder`` / ``fname`` / ``slots`` / ``opt_iter`` 等是 ``solve`` 的命名参数，
#: 不能写进 ``**opt_sol``。
SOLVE_OPT_KEYS = (
    'time_max', 'time_forward', 'step_max', 'step_forward',
    'save_dt_min', 'save_dt_max', 'monitor', 'show_cells',
)

#: 常见错误写法 → 正确写法（比 difflib 准，优先匹配）。
_OPT_ALIASES = {
    'iterate': {
        'cond': 'condition',
        'condition_func': 'condition',
        'max_time': 'time_max',
        'time': 'time_max',
        't_max': 'time_max',
        'slot': 'slots',
        'slot_funcs': 'slots',
        'cond_updater': 'cond_updaters',
        'diffusion': 'diffusions',
        'diffusion_funcs': 'diffusions',
        'react_buf': 'react_bufs',
    },
    'solve': {
        'max_time': 'time_max',
        'time': 'time_max',
        't_max': 'time_max',
        'time_fwd': 'time_forward',
        'max_step': 'step_max',
        'max_steps': 'step_max',
        'step': 'step_max',
        'step_fwd': 'step_forward',
        'monitors': 'monitor',
        'show_cell': 'show_cells',
    },
}

#: ``solve`` 的命名参数（写进 ``**opt_sol`` 不会生效，提示时要说清楚）。
_SOLVE_NAMED_ARGS = (
    'model', 'folder', 'fname', 'gui_mode', 'close_after_done', 'extra_plot',
    'show_state', 'gui_iter', 'state_hint', 'save_dt', 'export_mass',
    'export_fa_keys', 'time_unit', 'slots', 'opt_iter',
    'hide_console_when_done', 'seepage_ext', 'plot_gui_only', 'forever',
)


def _allowed_for(kind: str):
    """按 ``kind``（``'iterate'`` / ``'solve'``）取允许的选项键元组。"""
    if kind == 'iterate':
        return ITERATE_OPT_KEYS
    if kind == 'solve':
        return SOLVE_OPT_KEYS
    raise ValueError(f'unknown option kind: {kind!r}')


def unknown_opts(opts, kind: str):
    """返回 ``opts`` 中 ``kind`` 不认识的键（保持原始顺序）。

    Args:
        opts: 选项字典（``merge_opts`` 的结果或调用方传入的 ``**kw``）。
        kind: ``'iterate'`` 或 ``'solve'``。

    Returns:
        list: 不认识的键名列表；全都认识时为空列表。

    Created by DeepSeek, 2026-12-15
    """
    allowed = _allowed_for(kind)
    return [key for key in opts if key not in allowed]


def _unknown_opts_message(kind: str, unknown) -> str:
    """为未知选项生成带拼写建议的错误信息（不含 ``strict=True`` 前缀）。

    Created by DeepSeek, 2026-12-15
    """
    allowed = _allowed_for(kind)
    aliases = _OPT_ALIASES[kind]
    hints = []
    for name in unknown:
        key = str(name).strip().lower()
        target = aliases.get(key)
        if target is not None:
            hints.append(f'{name} → 应写 {target}')
            continue
        if kind == 'solve' and key in _SOLVE_NAMED_ARGS:
            hints.append(f'{name} 是 tfc.solve 的命名参数（直接传给 solve，不要写进 **opt_sol）')
            continue
        matches = difflib.get_close_matches(key, list(allowed), n=2, cutoff=0.5)
        if len(matches) > 0:
            hints.append(f'{name} → 是不是 {"/".join(matches)}？')
    message = (f'tfc.{kind}() 收到未知选项: '
               + ', '.join(str(name) for name in unknown)
               + '（它们不会生效，等于没有设置）')
    if len(hints) > 0:
        message += '；' + '；'.join(hints)
    message += '。可用选项: ' + ', '.join(allowed)
    return message


def check_opts(opts, kind: str, *, strict: bool = False):
    """检查选项字典里的未知键：默认原样容忍并返回列表，``strict=True`` 时抛异常。

    为什么默认不抛：``tfc.iterate`` 历史上会静默接受未知键（有些外部脚本会把自己的
    选项一并传进来），默认改成报错会破坏这些调用。调用方想「宁可报错也不要写错」
    时传 ``strict=True``，即可在第一次调用就发现 ``time_mx`` 这类拼写错误。

    Args:
        opts: 选项字典。
        kind: ``'iterate'`` 或 ``'solve'``。
        strict: 为 True 时，只要存在未知键就抛 ``TypeError``（消息含拼写建议）。

    Returns:
        list: 未知键名列表（``strict=False`` 时；``strict=True`` 且无未知键时为空）。

    Raises:
        TypeError: ``strict=True`` 且 ``opts`` 含未知键时。

    Created by DeepSeek, 2026-12-15
    """
    unknown = unknown_opts(opts, kind)
    if len(unknown) > 0 and strict:
        raise TypeError('strict=True: ' + _unknown_opts_message(kind, unknown))
    return unknown


def merge_opts(*opts, **kwargs):
    """
    合并多个字典：后面的覆盖前面的，``**kwargs`` 最后覆盖。

    Args:
        *opts: 一个或多个 dict；None 与非 dict 会被**跳过**。
        **kwargs: 最后叠加的键值。

    Returns:
        dict: 新字典（不修改入参）

    Modified by DeepSeek, 2026-11-20: 补 Args 细节（原 Args 为空）。
    """
    res = {}
    for opt in opts:
        if isinstance(opt, dict):
            res.update(opt)
    res.update(kwargs)
    return res


def test():
    """
    自测入口（直接运行本模块时调用），不参与正式流程。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    a = dict(x=1, y=2, z=3)
    b = dict(y=4)
    c = None
    d = 123
    opts = merge_opts(a, b, c, d, q=6)
    print(opts)


if __name__ == '__main__':
    test()
