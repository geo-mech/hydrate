"""
按模型时间触发回调。

:func:`add_setting` 把「时刻 → 回调名」写进模型 text 的 ``'timers'``；每步
:func:`iterate` 在 ``[t0, t0 + dt)`` 区间内触发一次，回调参数里的 ``'@time'`` /
``'@model'`` 会被替换。**回调默认不带参数**，要接模型请写 ``args=['@model']``。

定义，在模型执行到某一个时刻的时候来执行的操作

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""


from zmlx.exts import Seepage, clock
from zmlx.tfc._base import get_time, get_dt, get_configs
from zmlx.tfc._slots import get_slot, get_slots

text_key = 'timers'


def get_settings(model: Seepage):
    """
    读取模型 text 里 ``'timers'`` 的定时器设置。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 设置列表；没有时返回空 list

    Modified by DeepSeek, 2026-11-20: 补存储键与返回值（原为占位说明）。
    """
    return get_configs(model, text_key=text_key)


def add_setting(
        model: Seepage, *,
        time, name, args=None, kwds=None):
    """
    在模型时间到达 ``time`` 时触发一次槽函数。

    触发条件是 ``t0 <= time < t0 + dt``（``t0`` / ``dt`` 为本步的模型属性），
    因此同一个时刻只会触发一次。到点后按 ``name`` 在 ``model.temps['slots']``
    （会与标准槽合并）里找函数；找不到就静默跳过。

    Args:
        model: Seepage 模型。
        time: 触发时刻 [s]（模型时间）。
        name: 槽的名字（``model.temps['slots']`` 的键）。
        args: 位置参数列表，**原样传给回调**（默认空列表）；其中的字符串
            ``'@time'`` 会替换成本次触发时刻，``'@model'`` 替换成模型对象。
            回调需要模型时写 ``args=['@model']``。
        kwds: 关键字参数字典，替换规则同 ``args``。

    Returns:
        None（设置存在模型 text 的 ``'timers'`` 里，按时间排序）

    示例::

        def show(model):
            print(tfc.get_time(model))

        # 槽函数要通过 solve / iterate 的 slots 选项传入（每步会重设 temps['slots']）
        tfc.timer.add_setting(model, time=3600.0, name='show', args=['@model'])
        tfc.solve(model, slots={'show': show}, time_max=7200.0)

    Modified by DeepSeek, 2026-11-20: 补完整 docstring —— 触发区间、槽查找、
    ``@time`` / ``@model`` 替换、存储位置与示例（原为 4 字占位说明）。
    Modified by DeepSeek, 2026-11-20: 修正示例 —— 回调默认**不带参数**，要接模型
    必须写 ``args=['@model']``；slots 必须经 solve / iterate 传入（实测直接写
    ``model.temps['slots']`` 会被 iterate 覆盖，且省略 args 会 TypeError）。
    """
    setting = get_settings(model)
    x = dict(time=time, name=name)
    if args is not None:
        x['args'] = args
    if kwds is not None:
        x['kwds'] = kwds
    setting.append(x)
    setting = sorted(setting, key=lambda item: item['time'])
    model.set_text(text_key, setting)


def get(x: dict, key, default=None):
    """
    从 dict 取值；值为 None 时返回 ``default``。

    Args:
        x: 来源字典。
        key: 键。
        default: 键不存在或值为 None 时的返回值。

    Returns:
        取到的值或 ``default``

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 14 字）。
    """
    value = x.get(key)
    if value is None:
        return default
    else:
        return value


def replace(data, table):
    """
    递归替换参数里的占位符字符串（用于 ``@time`` / ``@model``）。

    Args:
        data: 字符串 / list / dict；非上述类型原样返回。
        table: 占位符到实际值的映射。

    Returns:
        替换后的新对象（dict / list 会新建，不就地修改）

    Modified by DeepSeek, 2026-11-20: 补递归规则与返回值（原为 15 字）。
    """
    if isinstance(data, str):  # 此时，尝试替换字符串
        return table.get(data, data)
    elif isinstance(data, (list, tuple)):
        return [replace(item, table) for item in data]
    elif isinstance(data, dict):
        return {key: replace(value, table) for key, value in data.items()}
    else:
        return data


@clock
def iterate(*models):
    """
    触发当前时间区间 ``[t0, t0+dt)`` 内的定时器回调。

    读模型属性 ``time``（t0）与 ``dt``（步长）；到点的回调从 ``model.temps['slots']``
    里取，参数里的 ``@time`` / ``@model`` 会被替换成实际值。

    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 读 time / dt 两个模型属性。
    """
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        # 所有的回调函数
        slots = get_slots(model.temps.get('slots'))

        t0 = get_time(model)
        t1 = t0 + get_dt(model)

        if t0 >= t1:
            continue

        settings = get_settings(model)
        if len(settings) == 0:
            continue

        for setting in settings:
            assert isinstance(setting, dict)
            time = setting.get('time')
            if t0 <= time < t1:
                table = {'@time': time, '@model': model}  # 需要替换的数据表格
                func = get_slot(setting.get('name'), slots=slots)
                if func is not None:
                    args = get(setting, 'args', [])
                    kwds = get(setting, 'kwds', {})
                    args = replace(args, table)
                    kwds = replace(kwds, table)
                    func(*args, **kwds)
