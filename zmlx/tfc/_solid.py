"""
固相缓冲：把「最后一种流体」临时弹出 / 放回。

带 ``has_solid`` tag 的模型，tfc 每步在流动 / 扩散之前 :func:`backup`（弹出固体，只让
流体参与流动），之后 :func:`restore`（放回）。两个函数必须**成对**调用；``fv0`` 不在这里
改动（仍是初始总流体体积）。

固相缓冲（备份与恢复）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。

C++ 对应：``zml/seepage/pop_fluids.h`` —— ``pop_fluids`` 把最后一种流体弹到
缓冲区，``push_fluids`` 放回。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应头文件。
"""
from zmlx.exts import Seepage, clock, ThreadPool


@clock
def backup(*models, pool=None):
    """
    将最后一种流体备份到  solid_buffer 中

    ⚠️ 只有模型带 ``has_solid`` tag 时才执行；约定**最后一种流体**是固体。
    弹出后（到 :func:`restore` 之前）流动 / 扩散看到的只有流体，因此 v、质量等
    只统计流体；``fv0`` **不**在这里改动，仍是初始总流体体积（含固体，全饱和时
    即初始压力下的孔隙体积），所以 v/fv0 就是 gr 用的“流体体积分数”。

    Args:
        models: 待处理的模型
        pool: 线程池

    Returns:
        None

    Modified by DeepSeek, 2026-11-19: 补说明 —— has_solid tag、最后一种流体是固体、
    以及"弹出期间只统计流体"的后果。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 不在 backup 中改动，仍是
    初始总流体体积（含固体），v/fv0 才是流体体积分数。
    """
    if len(models) == 0:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        if model.has_tag('has_solid'):
            buffer = model.temps.get('solid_buffer', None)
            if buffer is None:
                buffer = Seepage.CellData()
            model.pop_fluids(buffer, pool=pool)
            model.temps['solid_buffer'] = buffer

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕


@clock
def restore(*models, pool=None):
    """
    从solid_buffer中恢复备份的固体物质

    ⚠️ 只有 ``has_solid`` tag 时才执行；必须与 :func:`backup` 成对调用，否则
    ``model.temps['solid_buffer']`` 为空会 assert 失败。

    Args:
        models: 待处理的模型
        pool: 线程池

    Returns:
        None

    Modified by DeepSeek, 2026-11-19: 补说明 —— has_solid tag、必须与 backup 成对。
    """
    if len(models) == 0:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        if model.has_tag('has_solid'):
            buffer = model.temps.get('solid_buffer', None)
            assert isinstance(buffer, Seepage.CellData), 'You must set solid_buffer before iterate'
            model.push_fluids(buffer, pool=pool)

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕
