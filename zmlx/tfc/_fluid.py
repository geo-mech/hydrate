"""
流体属性更新（每步、``tfc.iterate`` 的第 3 段）。

:func:`iterate` 对每个模型的每种流体调用 ``update_den`` / ``update_vis``，按 ``FluDef``
里存的 p-T 插值表刷新 ``den`` / ``vis``；受 tag ``disable_update_den`` /
``disable_update_vis`` 控制，``vis`` 会被模型的 ``vis_min`` / ``vis_max`` 夹住。

迭代更新流体的性质

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。

C++ 对应：``zml/seepage/update_den.h`` / ``zml/seepage/update_vis.h`` ——
按 ``FluDef`` 的 P-T 表刷新密度/粘度，``update_vis`` 还会把结果夹到
``[vis_min, vis_max]``。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应头文件与粘性夹取。
"""


from zmlx.exts import clock, ThreadPool
from zmlx.tfc._base import Seepage, get_vis_min, get_vis_max


@clock
def iterate(*models, pool=None):
    """
    迭代更新流体的性质（密度、粘性）。

    对每个模型：

    - ``update_den``：用 Cell 的孔隙压力（原生 ``pore`` + 流体体积）与**流体**温度，
      按 ``FluDef.den(p, T)`` 更新密度；
    - ``update_vis``：用 Cell 的 ``pre`` **属性**（迭代压力）与**流体**温度更新
      粘性（``FluDef.vis(p, T)``）；``pre`` 不存在时内核回退到孔隙压力（见
      ``Seepage.update_vis``）。

    ⚠️ 它**不更新** ``specific_heat`` 属性（那是初始化时从 ``FluDef`` 复制的常数）。

    开关：``disable_update_den`` / ``disable_update_vis``（模型 tag）分别跳过密度 /
    粘性更新。

    ⚠️ 温度用的是**流体**属性（``f_`` 前缀的 ``temperature``），不是 Cell 的
    ``temperature``；两者由 ``set_cell`` 写成同一初值，之后可能分离。


    Args:
        *models: Seepage 模型（可多个）。
        pool: 线程池；多个模型时并行。

    Returns:
        None
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 说明密度/粘性各自按 p,T 查
    ``FluDef``；补「不更新 specific_heat」、Cell 温度不参与，以及
    disable_update_den / disable_update_vis 两个 tag 开关。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if len(models) == 1:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        if model.not_has_tag('disable_update_den') and model.fludef_number > 0:
            model.update_den(
                relax_factor=0.3,
                fa_t=model.get_flu_key('temperature'),
                pool=pool
            )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕

    for model in models:
        if model.not_has_tag('disable_update_vis') and model.fludef_number > 0:
            # 更新流体的粘性系数(注意，当有固体存在的时候，务必将粘性系数的最大值设置为1.0e30)
            model.update_vis(
                ca_p=model.get_cell_key('pre'),  # 压力属性
                fa_t=model.get_flu_key('temperature'),  # 温度属性
                relax_factor=1.0,
                min=get_vis_min(model),
                max=get_vis_max(model),
                pool=pool
            )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕
