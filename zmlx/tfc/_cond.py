"""
导流系数更新（Face cond 迭代）.

本模块是 gr 的**唯一自动执行入口**：``tfc`` 每走一步都调用 :func:`iterate`，
在 ``model.gr_number > 0`` 时把每条Face的 cond 按 ``g0 * gr(v/fv0)``
改写（C++ ``update_cond``）。因此：

- ``gr_number == 0`` ⇒ 整段跳过，cond 不会被自动改写（手工设的 cond 长期有效）；
- ``gr_number > 0`` ⇒ 先看 ``fv0`` / ``g0`` / ``igr`` 三个**键**是否都已注册：
  任一没注册，``iterate`` 对整个模型都不调用 ``update_cond``；三个键都在时，
  逐 Face / Cell 的**属性值**仍可能缺（缺 g0/igr 的 Face、被取到的 Cell 缺 fv0），
  这些会被 C++ 静默跳过（不报错，cond 停在上一次的值）；
- 更新**只针对cond**：``ikr``（相渗选型）与 ``dr`` 不受影响。

关于 ``g0``（基准导流系数）
--------------------------

``g0`` 是 **Face 的自定义属性**（不是 ``Face`` 的成员变量，也不是 C++ bond 的字段），
它是 gr 折减的**基准**：内核把 cond 向 ``max(1e-50, g0) * gr(v / fv0)`` 逐步松弛
（``relax_set``；tfc 每步用 ``relax_factor=0.3``，不是一步到位）。只有在 ``gr(1) = 1``
时，它才恰好等于“流体体积等于 fv0、即无固相且流体充满孔隙”时刻的 ``cond``
（``create_krf`` 生成的曲线满足这一点；任意手写曲线不一定）。
量纲与 ``cond`` 相同，都是 **m³**（``dv = cond·dp·dt/vis``，所以 ``cond`` 本身不含
粘性；乘除之后才是 m³/(Pa·s)）。C++ ``update_cond`` 的算法是::

    cond ← relax_set(cond, max(1e-50, g0) * gr(v / fv0), relax_factor)

三个要点：

- **谁写**：``tfc.set_face(..., bk_g=True)``（默认）、``tfc.set_model`` /
  ``tfc.create``（``bk_g`` 规则见各自文档；``create`` 未给 ``gr`` 时默认不写）、
  ``tfc.add_face``（转给 ``set_face``），以及改了几何/渗透率后重算基准的
  ``Seepage.update_g0(...)``。手工写用
  ``face.set_attr(model.reg_face_key('g0'), 值)``。
- **谁消费**：真正用它算数的是 C++ ``update_cond``（``g0`` 乘上 ``gr`` 后写回
  ``cond``）。Python 侧没有 ``Face.g0`` 属性，读值用
  ``face.get_attr(model.get_face_key('g0'))``；未设置/已删除时读到 ``None``
  （底层哨兵 ``1e200``）。
- **约定**：``g0 < 0`` 表示"这条 Face 不参与 gr 更新"（静默跳过）；``> 1e30``
  同样跳过（兜住哨兵与荒谬值）。

``tfc.set_face`` 里 ``g0`` 与 ``cond`` 是**同时**写同一个值
（``g0 = cond = area*perm/length``）；之后只改 ``cond``、或只改几何/渗透率，
``g0`` 不会自动跟着变 —— 这正是需要 ``Seepage.update_g0`` 的场合。

更完整的"诞生 / 消费 / 重算"链路与两套属性编号的陷阱（``TherFlowConfig`` 的
``AttrKeys`` 固定编号 vs 模型的 ``b_g0`` 注册键），见 ``Seepage.update_cond`` /
``Seepage.update_g0`` 的文档，以及「帮助 → 架构」的 gr 一节。Face 的其它标准键
（``area`` / ``length`` / ``perm`` / ``g_heat`` / ``rate`` / ``inertia``）的写入方与
消费方，见 :mod:`zmlx.tfc._main` 的模块文档。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-19: 新增「关于 g0」一节 —— 定义（fv0 时的 cond）、
存储方式（Face 自定义属性，非成员）、写入/读取入口、负值约定，以及与 cond 的
同步关系；末尾指向 ``zmlx.tfc._main`` 的完整 Face 属性表。

Modified by DeepSeek, 2026-11-19: 复核修正 —— 区分“三个键是否注册”和“单条实体
是否缺属性”；g0/cond 量纲改为 m³；补 gr(1)=1 的前提与 fv0 含固体的约定。

C++ 对应：``zml/seepage/update_cond.h``（``update_cond``：把 cond 向
``g0 * gr(v/fv0)`` 松弛）与 ``zml/seepage/update_g0.h``（按几何/渗透率重算
基准导流系数）。本模块只负责每步调用与「三个键是否注册」的判断。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应头文件。
"""
from zmlx.exts import clock, ThreadPool
from zmlx.tfc._base import Seepage


@clock
def iterate(*models, pool=None):
    """
    根据gr更新cond

    对每个模型：``model.gr_number > 0`` 且 ``fv0`` / ``g0`` / ``igr`` 三个键都存在时，
    调用 ``model.update_cond(..., relax_factor=0.3)``；随后执行用户登记的
    ``model.temps['cond_updaters']`` 中的额外更新器。详细语义见本模块文档。

    Args:
        *models: Seepage 模型（可多个）。
        pool: 线程池；多个模型时并行。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if len(models) <= 1:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        if model.gr_number > 0:
            # 此时，各个Face的导流系数是可变的
            #       (并且，这里由于已经弹出了固体，因此计算体积使用的是流体的数值).
            # 注意：
            #     在建模的时候，务必要设置Cell的v0属性，Face的g0属性和igr属性，
            #     并且，在model中，应该有相应的gr和它对应。
            if model.get_cell_key('fv0') is not None and model.get_face_key('g0') is not None and model.get_face_key(
                    'igr') is not None:
                model.update_cond(
                    ca_v0=model.get_cell_key('fv0'),
                    fa_g0=model.get_face_key('g0'),
                    fa_igr=model.get_face_key('igr'),
                    relax_factor=0.3,
                    pool=pool
                )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        updaters = model.temps['cond_updaters']
        if updaters is not None:
            for update in updaters:  # 施加cond的更新操作
                assert callable(
                    update), f'The update in cond_updaters must be callable. However, it is: {update}'
                update(model)
