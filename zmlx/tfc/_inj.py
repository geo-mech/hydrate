"""
执行注入器（每步、``tfc.iterate`` 的第 4 段）。

:func:`iterate` 调用每个模型的 ``apply_injectors``：按注入器定义（``fluid`` / ``value`` /
``ca_mc`` / ``ca_t`` 等）改 Cell 的流体质量或能量。注入器由 ``create(injectors=...)``
或 ``model.add_injector(...)`` 添加。

注入器迭代.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。

C++ 对应：``zml/seepage/injector.h`` —— ``apply_injectors`` 按注入器的
``fluid`` / ``value`` / ``ca_mc`` / ``ca_t`` 等字段改 Cell 的质量或能量。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应头文件。
"""
from zmlx.exts import clock, ThreadPool
from zmlx.tfc._base import Seepage, get_dt, get_time


@clock
def iterate(*models, pool=None):
    """
    按模型当前时间与步长执行注入器。

    读模型属性 ``time`` / ``dt``，传给 ``model.apply_injectors``（注入器自己的
    ``time`` / ``value`` 由注入器对象维护，不是模型属性）。


    Args:
        *models: Seepage 模型（可多个）。
        pool: 线程池；多个模型时并行。

    Returns:
        None
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 读 time / dt 两个模型属性。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if len(models) <= 1:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        if model.injector_number > 0:
            # 实施流体的注入操作.
            model.apply_injectors(dt=get_dt(model), time=get_time(model), pool=pool)

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕
