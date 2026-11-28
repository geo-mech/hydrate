"""
砂运移（**实验性**）。

:func:`add_setting` 登记一对「沉降砂 / 流动砂」；每步 :func:`iterate` 先看 ``slots`` 里
有没有 ``update_sand`` 自定义实现，没有就退回 :func:`iterate_1`：算 Face 剪切力、归到
Cell、再用 Cell 上存的曲线求目标浓度，最后由 ``model.update_sand`` 搬运体积。
⚠️ 内置实现的梯度计算有已知误差。

用于模拟砂的沉降及脱离（测试中）。

存在已知问题，即梯度的计算不准确。造成无法很好地计算砂子的脱离

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""


from zmlx.exts import Seepage, clock, const_f64_ptr, np
from zmlx.tfc._base import add_config, as_numpy, get_configs, put_configs

# 存储的text
text_key = 'sand_settings'


def get_face_pressure_gradient(model: Seepage, fluid=None):
    """
    计算各个face的位置流体压力的梯度，并作为一个numpy的数组返回。
    如果给定了流体，则会排除掉流体的静水压力，从而获得能够驱动流体流动的压力梯度

    Args:
        model: Seepage 模型。
        fluid: 可选；给定流体时会扣掉它的静水压力。

    Returns:
        numpy 数组（长度 = face_number）

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    assert isinstance(model, Seepage), f'get_face_pressure_gradient expect Seepage, but got {type(model).__name__}'
    result = model.get_face_gradient(ca=const_f64_ptr(as_numpy(model).cells.pre))
    if fluid is not None:
        density = model.get_face_average(
            ca=const_f64_ptr(as_numpy(model).fluids(fluid).den))
        faces = as_numpy(model).faces
        result -= faces.gravity * density / faces.dist
    return result


def get_settings(model: Seepage):
    """
    读取模型 text 里 ``'sand_settings'`` 的砂运移设置。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 设置列表；没有时返回空 list

    Modified by DeepSeek, 2026-11-20: 补存储键与返回值（原为占位说明）。
    """
    assert isinstance(model, Seepage), f'get_settings expect Seepage, but got {type(model).__name__}'
    return get_configs(model, text_key=text_key)


def set_settings(model: Seepage, data):
    """
    把砂运移设置整体写回模型 text 的 ``'sand_settings'``。

    Args:
        model: Seepage 模型。
        data: dict 组成的 list（与 :func:`get_settings` 的返回同构）。

    Modified by DeepSeek, 2026-11-20: 补存储键与参数（原为占位说明）。
    """
    assert isinstance(model, Seepage), f'set_settings expect Seepage, but got {type(model).__name__}'
    return put_configs(model, data=data, text_key=text_key)


def add_setting(
        model: Seepage, *, sol_sand, flu_sand, ca_i0, ca_i1,
        use_average=False):
    """
    添加一条砂运移设置（实验性）。

    每步先算 Face 处的剪切力，再用 Cell 上存的曲线（剪切力 → 流动砂浓度）
    求目标浓度，最后由 ``model.update_sand`` 在「流动的砂」与「沉降的砂」之间
    搬运体积。

    Args:
        model: Seepage 模型。
        sol_sand: 沉降的砂（FluDef 对象或名字）。
        flu_sand: 流动的砂的流体列表，长度 >= 2（第一个用于算压力梯度）。
        ca_i0: Cell 属性 ID（或键名），存第一条曲线的编号。
        ca_i1: Cell 属性 ID（或键名），存第二条曲线的编号。
        use_average: 由 Face 剪切力归到 Cell 时取平均值（True）还是最大值（False）。
            默认 False。

    Returns:
        None（设置存在模型 text 的 ``'sand_settings'`` 里）

    Notes:
        :func:`iterate` 会先看 ``slots`` 里有没有 ``update_sand``，有就优先用它；
        否则退回内置的 ``iterate_1``（其梯度计算仍有已知误差）。

    Modified by DeepSeek, 2026-11-20: 补完整 docstring —— 参数含义、``ca_i0`` /
    ``ca_i1`` 是「曲线编号」的存储键而不是体积分数、slots 优先的调用规则
    （原为 4 字占位说明）。
    """
    assert isinstance(model, Seepage), f'add_setting expect Seepage, but got {type(model).__name__}'
    return add_config(
        model, text_key=text_key,
        sol_sand=sol_sand,
        flu_sand=flu_sand,
        ca_i0=ca_i0, ca_i1=ca_i1, use_average=use_average)


def get_gradient(model: Seepage, fluid=None, use_average=False):
    """
    由 Face 的剪切力归到 Cell：``use_average=True`` 取相邻 Face 的平均，否则取最大。

    Args:
        model: Seepage 模型。
        fluid: 参与计算的流体（传给压力梯度）。
        use_average: True 取平均、False 取最大。

    Returns:
        numpy 数组（长度 = cell_number）

    Modified by DeepSeek, 2026-11-20: 补参数与返回（原为 13 字）。
    """
    assert isinstance(model, Seepage), f'get_gradient expect Seepage, but got {type(model).__name__}'
    assert np is not None

    face_f = get_face_pressure_gradient(model=model, fluid=fluid)
    face_f = np.abs(face_f)
    if use_average:
        cell_f = model.get_cell_average(fa=const_f64_ptr(face_f))
    else:
        cell_f = model.get_cell_max(fa=const_f64_ptr(face_f))
    return cell_f


def iterate_1(model: Seepage):
    """
    按设置逐条更新砂（内部调用 ``model.update_sand``），不检查 slots。


    Args:
        model: Seepage 模型。

    Returns:
        None
    Modified by DeepSeek, 2026-11-20: 补说明（原为 3 字）。
    """
    assert isinstance(model, Seepage), f'iterate_1 expect Seepage, but got {type(model).__name__}'
    for item in get_settings(model):
        assert isinstance(item, dict)

        sol_sand = item.get('sol_sand')
        flu_sand = item.get('flu_sand')
        ca_i0 = item.get('ca_i0')
        ca_i1 = item.get('ca_i1')
        use_average = item.get('use_average')

        if isinstance(sol_sand, str):
            sol_sand = model.find_fludef(name=sol_sand)

        if isinstance(flu_sand, str):
            flu_sand = model.find_fludef(name=flu_sand)

        assert len(flu_sand) >= 2
        grad = get_gradient(model, fluid=[flu_sand[0]],
                            use_average=use_average)

        # 更新砂的体积
        model.update_sand(
            sol_sand=sol_sand,
            flu_sand=flu_sand,
            ca_i0=ca_i0, ca_i1=ca_i1,
            force=const_f64_ptr(grad)
        )


@clock
def iterate(*models, check_slots=False):
    """
    更新砂. 先检查slots是否有更新砂的函数, 如果有, 则调用该函数. 否则, 调用iterate_1(还存在问题).
    Args:
        check_slots: bool = False, 默认为False
    """
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        if check_slots:
            slots = model.temps.get('slots')
            if slots is not None:
                assert isinstance(slots, dict)
                fn = slots.get('update_sand')
                if callable(fn):
                    fn(model)
                    continue
        iterate_1(model)
