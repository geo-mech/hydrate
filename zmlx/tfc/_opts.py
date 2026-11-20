"""
配置合并工具。

:func:`merge_opts` 把多个 dict（None / 非 dict 会被跳过）与关键字参数依次合并，
**后面的覆盖前面的**；``tfc.iterate`` / ``solve`` 与各模块的设置用它决定优先级。

配置合并工具.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""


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
