"""
对于某一个流体组分，计算扩散过程。

@2025-10-2

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

实现说明：内核。实现上把「浓度」当温度、「溶液质量」
当热容（mc），复用内核的求解器；因此 ``fa_g`` /
``area`` / ``length`` 的语义与传热一致。

Modified by DeepSeek, 2026-11-20: 补内核头文件出处与「借用热求解器」的实现方式。
"""

from typing import Optional

from zmlx.exts import calc_recommended_dt, clock
from zmlx.system import warn
from zmlx.tfc._base import (
    Map,
    Seepage,
    ThreadPool,
    add_config,
    add_dt_next,
    as_numpy,
    get_cfl,
    get_configs,
    get_dt,
    get_func_opts,
    put_configs,
    reg_cell_tmp,
    reg_face_tmp,
)
from zmlx.tfc._opts import merge_opts

# 存储的text
text_key = 'diffusion_settings'


def get_settings(model: Seepage) -> list:
    """
    读取扩散过程的设置（一个模型可以定义多条，按添加顺序逐层求解）。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 每条含 ``flu0`` / ``flu1`` / ``fa_g`` / ``fa_d`` 等键

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 30 字）。
    """
    return get_configs(model, text_key=text_key)


def set_settings(model: Seepage, data: Optional[list] = None):
    """
    把扩散设置整体写回模型 text 的 ``'diffusion_settings'``。

    Args:
        model: Seepage 模型。
        data: dict 组成的 list（与 :func:`get_settings` 的返回同构）。

    Modified by DeepSeek, 2026-11-20: 补存储键与参数（原为占位说明）。
    """
    return put_configs(model, data=data, text_key=text_key)


def add_setting(
        model: Seepage, flu0=None, flu1=None, ca_m1=None,
        fa_g=None, fa_d=None, ca_c=None, cfl=None,
        fa_s=None, fa_l=None, d=None,
):
    """
    添加一条扩散设置（存放在模型 text 的 ``'diffusion_settings'`` 里，按添加顺序逐层求解）。

    浓度约定为**质量分数**：``浓度 = 溶质质量 / 溶液质量``（不是 mol/L），
    因此 ``fa_d`` 的单位与化学里常用的扩散系数不完全等价，给值时要注意：
    若物理分子扩散系数为 ``D``（m²/s）、溶液密度为 ``ρ``（kg/m³）、孔隙度为
    ``φ``，则本接口的 ``d`` / ``fa_d`` 应取 **``d = ρ φ D``**（单位 kg/(m·s)），
    即 ``d = (ρ φ) × D``；直接传物理 ``D`` 会使有效扩散慢约 ``ρ φ`` 倍
    （水溶液常见量级约 200 倍）。详见 `zmlx/verifications/transport` 的算例说明。

    Args:
        model: Seepage 模型。
        flu0: **溶质**的流体 ID（int / list[int] / 名字字符串）。必填。
        flu1: **溶液**（溶剂）的流体 ID 或名字。与 ``ca_m1`` 至少给一个；
            给了它时会用它的质量作为浓度分母，并在内部注册临时 Cell 键。
        ca_m1: Cell 键，存溶液质量；``flu1`` 为 None 时必填（由外部维护）。
        fa_g: Face 键，扩散**导流系数**（``g = area * d / length``）。给了就直接用。
        fa_d: Face 键，扩散**系数**；``fa_g`` 为 None 时必填，否则无法计算导流。
        ca_c: Cell 键，存浓度；None 时内部注册临时键。
        cfl: 求解用的 CFL 数；None 时取模型的 ``cfl`` 属性。
        fa_s: Face 的面积键，默认 ``'area'``。
        fa_l: Face 的长度键，默认 ``'length'``。
        d: **面扩散系数**（常数，或 ``f(x, y, z)``；单位 kg/(m·s)），不是通常的
            分子扩散系数 D（m²/s）。按质量分数浓度约定，应取 ``d = ρ φ D``
            （ρ 为溶液密度、φ 为孔隙度）。给了它就会注册一个新的 Face
            键 ``diff_<flu0>_<flu1>``（或 ``diff_<flu0>_<ca_m1>``）并写满所有 Face，
            然后把它当作 ``fa_d`` 用。

    Raises:
        AssertionError: ``flu0`` / ``flu1`` / ``ca_m1`` 的组合不满足，或
            ``fa_g`` 与 ``fa_d`` 都没给。

    Modified by DeepSeek, 2026-11-20: 补完整 Args 与浓度定义 —— 原 docstring 写
    「具体的参数，参考 iterate 函数的参数」，而本模块的 ``iterate`` 当时没有
    docstring，指针是断的。
    """
    assert flu0 is not None, "flu0 (溶质) 必须指定"
    assert flu1 is not None or ca_m1 is not None, \
        "flu1 (溶液) 或者其质量(ca_m1)必须给定，否则无法计算浓度"

    if d is not None:  # 给定了扩散系数，则设置给各个Face
        if fa_d is None:
            if flu1 is not None:
                key = f"diff_{flu0}_{flu1}"
            else:
                assert ca_m1 is not None, "ca_m1 (溶液质量) 必须指定"
                key = f"diff_{flu0}_{ca_m1}"
            assert model.get_face_key(key) is None, f"Diffusion key ({key}) already exists"
            fa_d = model.reg_face_key(key=key)  # 新注册

        assert fa_d is not None, "fa_d (扩散系数属性) 必须指定"

        for face in model.faces:
            if callable(d):
                value = d(*face.pos)
            else:
                value = d
            face.set_attr(fa_d, value)

    assert fa_g is not None or fa_d is not None, \
        "fa_g (face的扩散常数) 或者 fa_d(扩散系数)，必须给定一个"

    add_config(
        model, text_key=text_key,
        flu0=flu0, flu1=flu1, ca_m1=ca_m1,
        fa_g=fa_g, fa_d=fa_d, ca_c=ca_c,
        cfl=cfl, fa_s=fa_s, fa_l=fa_l
    )


def iterate_1(*local_opts, pool=None, key_opt=None, **global_opts):
    """
    计算扩散过程. 如果具体的参数没有给出，则会尝试从model的配置中去获取。

    Args:
        key_opt: 用来存储计算结果的key.
        pool: 线程池.

    Returns:
        None

    Notes:
        这里，我们关于溶质浓度，采用的是质量分数的定义，即浓度=溶质质量/溶液质量.
        此单位和化学中普遍采用的mol/L并不完全一样。关
        于浓度定义的差异，可能会影响到扩散系数的单位，
        因此，在给定fa_d属性的时候，需要考虑到这个差异。

        若没有给定 ``fa_g``（Face 的扩散导流），则用 ``fa_d``（扩散系数）现算::

            g = fa_s * fa_d / fa_l

        其中 ``fa_s`` 默认取 Face 的 ``area``、``fa_l`` 默认取 ``length``。
        也就是说**扩散也消费 area / length 这两个几何属性**；改了几何要重新设置它们。

    Modified by DeepSeek, 2026-11-19: Notes 补扩散对 area / length 的消费
    （g = area*fa_d/length）及两个默认键名。
    """
    assert key_opt is not None
    models = []  # 所有的模型

    for local_opt in local_opts:
        # 解析出model
        if isinstance(local_opt, dict):
            model = local_opt.pop('model', None)
            assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        else:
            assert isinstance(local_opt, Seepage)
            model = local_opt
            local_opt = {}

        # 记录模型
        models.append(model)

        # 获得内部定义的选项
        inner_opts = get_func_opts(model, key_opt)

        # 默认选项
        default_opts = dict(
            recommend_dt=model.has_tag('recommend_dt'),
            dt=get_dt(model),
        )

        # 所有用来迭代的选项
        opts = merge_opts(default_opts, inner_opts, global_opts, local_opt)

        # 确定cfl
        cfl = opts.get('cfl')
        if cfl is None:
            cfl = opts.get('dv_rela')
            if cfl is not None:
                warn("dv_rela is deprecated (remove after 2027-6-17), use cfl instead.",
                     DeprecationWarning, stacklevel=3)
        if cfl is None:
            cfl = get_cfl(model)
        assert cfl is not None
        opts['cfl'] = cfl  # 将cfl写入opts，后续使用

        if model.face_number == 0:
            model.temps[key_opt] = None
            continue

        flu0 = opts.get('flu0')
        # 确定“溶质”和“溶液”的ID
        if isinstance(flu0, str):  # 此时，代表溶质
            flu0 = model.find_fludef(name=flu0)
            assert flu0 is not None, f'Cannot find fludef with name {flu0}'

        if isinstance(flu0, int):
            flu0 = [flu0]

        opts['flu0'] = flu0

        flu1 = opts.get('flu1')

        if isinstance(flu1, str):
            flu1 = model.find_fludef(name=flu1)
            assert flu1 is not None, f'Cannot find fludef with name {flu1}'

        if isinstance(flu1, int):
            flu1 = [flu1]

        opts['flu1'] = flu1

        ca_m1 = opts.get('ca_m1')

        # 确定m1，即溶液的质量（在迭代的时候，假设m1是不变的。注意：这其实是一个近似!）
        if flu1 is None:  # 没有给定“溶液”，此时，必须在迭代之前，在外部给定溶液的质量
            assert ca_m1 is not None, \
                'ca_m1 must be given when solution is not given'
            m1 = as_numpy(model).cells.get(ca_m1)  # 要读取这个属性，因此，属性的值必须给定
        else:  # 使用溶液的质量
            m1 = as_numpy(model).fluids(*flu1).mass
            if ca_m1 is None:
                ca_m1 = reg_cell_tmp(model, 0)
                opts['ca_m1'] = ca_m1
            as_numpy(model).cells.set(ca_m1, m1)

        opts['m1'] = m1  # 后面恢复的时候用

        # 根据当前的"溶质"质量，计算当前的浓度c，并且存储为Cell的属性ca_c
        assert flu0 is not None
        c = as_numpy(model).fluids(*flu0).mass / m1  # 浓度
        ca_c = opts.get('ca_c')
        if ca_c is None:
            ca_c = reg_cell_tmp(model, 1)
            opts['ca_c'] = ca_c
        as_numpy(model).cells.set(ca_c, c)  # 设置浓度属性(对应于温度)

        fa_g = opts.get('fa_g')

        if fa_g is None:  # 没有给定fa_g，此时，需要根据fa_d来计算fa_g
            fa_d = opts.get('fa_d')
            assert fa_d is not None, 'fa_d must be given when fa_g is not given'
            fa_g = reg_face_tmp(model, 0)  # 此时，g就是临时变量
            d = as_numpy(model).faces.get(fa_d)
            fa_s = opts.get('fa_s')
            if fa_s is None:
                fa_s = 'area'  # 要读取，因此，不能临时注册
            s = as_numpy(model).faces.get(fa_s)
            fa_l = opts.get('fa_l')
            if fa_l is None:
                fa_l = 'length'  # 要读取，因此，不能临时注册
            l = as_numpy(model).faces.get(fa_l)
            g = s * d / l
            as_numpy(model).faces.set(fa_g, g)

        # 迭代计算浓度
        sol = model.temps.get('diffusion_sol')
        if sol is None:
            sol = Seepage.ThermalSol()
            model.temps['diffusion_sol'] = sol
        assert isinstance(sol, Seepage.ThermalSol)

        # 将浓度视为是温度场，将溶液的质量视为能量和温度的比值(即mc)，去迭代温度(修改浓度属性)
        dt = opts['dt']
        assert dt is not None, 'dt must be given'

        # 迭代，或者启动线程
        opts['result'] = sol.get_report()
        model.temps[key_opt] = opts
        sol.iterate(
            model, dt=dt, ca_t=ca_c, ca_mc=ca_m1, fa_g=fa_g, solver=None,
            pool=pool, report=opts['result'],
            cfl=opts['cfl'], # Add cfl since 2026-6-17
        )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        opts = model.temps[key_opt]
        if opts is None:
            continue

        assert isinstance(opts, dict)
        result = opts.get('result')
        assert isinstance(result, Map)
        result = result.to_dict()

        # 根据浓度（ca_c属性，会在sol.iterate中被修改）计算质量m
        ca_c = opts['ca_c']
        c = as_numpy(model).cells.get(ca_c)
        flu0 = opts['flu0']
        m1 = opts['m1']
        as_numpy(model).fluids(*flu0).mass = c * m1  # 更新“溶质”的质量

        # 处理dt
        if opts['recommend_dt']:
            target_cfl = opts['cfl']
            if 0 < target_cfl < 1.0e3:
                real_cfl: Optional[float] = result.get('cfl')
                assert real_cfl is not None
                real_dt: Optional[float] = result.get('dt')
                assert real_dt is not None
                dt_next = calc_recommended_dt(prev_dt=real_dt, prev_cfl=real_cfl, target_cfl=target_cfl)
                opts['dt_next'] = dt_next  # 存储在option里面


@clock
def iterate(*models, pool=None, **global_opts):
    """
    执行扩散过程（由 :func:`zmlx.tfc._main.iterate` 每步调用）。

    按设置条数**逐层**求解：第 k 层把所有模型里的第 k 条设置一起交给
    :func:`iterate_1`；没有设置的模型跳过。每层结束时把浓度换算回溶质质量
    （``mass = c * m1``），并在 ``recommend_dt`` 生效时按 ``cfl`` 提交
    ``dt_next`` 建议。

    Args:
        *models: 要迭代的 Seepage 模型。
        pool: 线程池，透传给 ``ThermalSol.iterate``。
        **global_opts: 额外的求解选项，优先级**低于**每条设置里已存的键
            （``cfl`` / ``dt`` / ``recommend_dt`` 等，见 :func:`iterate_1`），
            高于默认值。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 docstring —— 说明分层执行的顺序、浓度→质量的
    回写、dt_next 建议，以及 global_opts 与设置项之间的优先级（此前完全无文档）。
    """
    all_settings = [get_settings(model) for model in models]
    count = 0
    for data in all_settings:
        count = max(count, len(data))
    if count == 0:
        return

    for layer in range(count):  # 逐层去进行扩散
        local_opts = []
        for i in range(len(models)):
            layer_n = len(all_settings[i])
            if layer < layer_n:
                data = all_settings[i][layer]
                assert data.get('flu0') is not None, \
                    'flu0 must be given in the setting'
                opts = dict(model=models[i], **data)
                local_opts.append(opts)
        assert len(local_opts) > 0
        key_opt = f'diffusion_opt_{layer}'
        for model in models:
            model.temps[key_opt] = None
        iterate_1(*local_opts, pool=pool, key_opt=key_opt, **global_opts)

    # 计算建议的时间步长
    for model in models:
        dt_next = None
        for layer in range(count):
            key_opt = f'diffusion_opt_{layer}'
            opts = model.temps[key_opt]
            if opts is None:
                continue
            value = opts.get('dt_next')
            if value is not None:
                if dt_next is None:
                    dt_next = value
                else:
                    dt_next = min(value, dt_next)
        if dt_next is not None:
            add_dt_next(model, dt_next, "diffusion")
