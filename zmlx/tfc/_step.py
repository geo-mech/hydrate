"""
按步数触发回调（从 ``start`` 开始、每 ``step`` 步一次、到 ``stop`` 为止）。

:func:`add_setting` 把设置写进模型 text 的 ``'step_iteration'``；每步 :func:`iterate`
读 ``step`` 属性决定是否触发，回调参数里的 ``'@model'`` / ``'@step'`` 会被替换。
**回调默认不带参数**，要接模型请写 ``args=['@model']``。

根据step，按照给定的间隔来执行操作

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""


from zmlx.exts import Seepage, clock

from zmlx.tfc._base import get_step, get_configs, add_config
from zmlx.tfc._slots import get_slots

text_key = 'step_iteration'


def get_settings(model: Seepage):
    """
    读取模型 text 里 ``'step_iteration'`` 的步进触发设置。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 设置列表；没有时返回空 list

    Modified by DeepSeek, 2026-11-20: 补存储键与返回值（原为占位说明）。
    """
    assert isinstance(model, Seepage), f'get_settings expect Seepage, but got {type(model).__name__}'
    return get_configs(model, text_key=text_key)


def add_setting(
        model: Seepage, *, start=0, step=1, stop=999999999, name=None,
        args=None, kwds=None):
    """
    按步数间隔触发槽函数：在 ``start <= current_step < stop`` 且
    ``(current_step - start) % step == 0`` 时调用一次。

    Args:
        model: Seepage 模型。
        start: 起始步数（含），默认 0。
        step: 间隔步数（必须 > 0），默认 1（每步都触发）。
        stop: 终止步数（不含），默认 999999999。
        name: 槽的名字（``model.temps['slots']`` 的键，会与标准槽合并）。
        args: 位置参数，**原样传给回调**（默认空，回调不接收参数）；其中字符串
            ``'@model'`` / ``'@step'`` 会替换成模型对象 / 当前步数。要接模型就写
            ``args=['@model']``。
        kwds: 关键字参数，替换规则同 ``args``。

    Returns:
        None（设置存在模型 text 的 ``'step_iteration'`` 里）

    Notes:
        ``name is None``、``start >= stop`` 或 ``step <= 0`` 时**静默不添加**，
        不报错。

    Modified by DeepSeek, 2026-11-20: 补完整 docstring —— 触发规则、``@model`` /
    ``@step`` 替换、静默不添加的边界条件（原为 4 字占位说明）。
    """
    assert isinstance(model, Seepage), f'add_setting expect Seepage, but got {type(model).__name__}'
    if name is None or start >= stop or step <= 0:
        return
    add_config(
        model, text_key=text_key,
        start=start, step=step, stop=stop,
        name=name, args=args, kwds=kwds
    )


@clock
def iterate(*models):
    """
    触发当前步的槽回调（按 ``step`` 间隔）。

    读模型属性 ``step``（当前步数）；设置项里的 ``start`` / ``step`` / ``stop``
    决定是否触发，参数里的 ``@model`` / ``@step`` 会被替换成实际值。

    Modified by DeepSeek, 2026-11-19: 重写 docstring —— 读 step 模型属性，并说明
    start / step / stop 的触发规则。
    """

    def equal(a, b):
        if isinstance(a, str) and isinstance(b, str):
            return a == b
        else:
            return False

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        slots = get_slots(model.temps.get('slots'))

        settings = get_settings(model)
        if len(settings) == 0:
            continue

        current_step = get_step(model)

        for setting in settings:
            assert isinstance(setting, dict)

            start = setting.get('start')
            step = setting.get('step')
            stop = setting.get('stop')

            if start <= current_step < stop:
                if (current_step - start) % step == 0:
                    name = setting.get('name')
                    func = slots.get(name)
                    if func is not None:
                        args = setting.get('args')
                        if args is None:
                            args = []
                        kwds = setting.get('kwds')
                        if kwds is None:
                            kwds = {}
                        # 替换@model
                        args = [model if equal(item, '@model') else item for item in
                                args]
                        kwds = {key: model if equal(value, '@model') else value for
                                key, value in kwds.items()}
                        # 替换@step
                        args = [current_step if equal(item, '@step') else item for
                                item in args]
                        kwds = {
                            key: current_step if equal(value, '@step') else value
                            for key, value in kwds.items()}
                        func(*args, **kwds)
