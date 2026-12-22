"""
用于管理毛管压力驱动下的流动。

这里，我们将毛管压力理解为驱动相邻Cell之间流体交换的“驱动压力”。
在这个驱动下，Cell内流体的组分会进行交换，但是，
各个Cell内流体的“总的体积”均不会发生任何改变。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-12-15: ``add_setting`` 缺 ``fid0`` / ``fid1`` 或既无
``data`` 又无 ``gravity`` 时发 UserWarning（仍不添加）；给了 ``data`` 却没给
``get_idx`` 或曲线编号越界时改为 ValueError（原为 assert / 调用时 attribute 错误）。
"""


from zmlx.exts import Interp1, Seepage, Vector, clock, const_f64_ptr, f64_ptr, np
from zmlx.tfc._base import as_numpy, get_dt, get_face_diff, get_face_sum

# 用于存储毛管压力驱动下的流动设置（不可以修改，否则之前的设置失效）
text_key = 'cap_settings'


def get_settings(model: Seepage):
    """
    读取模型 text 里 ``'cap_settings'`` 的毛管力设置。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 设置列表；没有时返回空 list

    Modified by DeepSeek, 2026-11-20: 补存储键与返回值（原为占位说明）。
    """
    settings = []

    # from buffer
    buf = model.get_buffer(text_key)
    ind = 0
    while ind + 6 < buf.size:
        # 流体0
        a0 = round(buf[ind + 0])
        b0 = round(buf[ind + 1])
        c0 = round(buf[ind + 2])
        # 流体1
        a1 = round(buf[ind + 3])
        b1 = round(buf[ind + 4])
        c1 = round(buf[ind + 5])
        # 属性
        ca_ipc = round(buf[ind + 6])
        ind += 7
        #
        settings.append(
            {'fid0': [a0, b0, c0],
             'fid1': [a1, b1, c1],
             'ca_ipc': ca_ipc}
        )

    # from text
    text = model.get_text(text_key)
    if len(text) > 0:
        temp = eval(text)
        assert isinstance(temp, list)
        settings = settings + temp

    # return all
    return settings


def set_settings(model: Seepage, settings):
    """
    把毛管力设置整体写回模型 text 的 ``'cap_settings'``。

    Args:
        model: Seepage 模型。
        data: dict 组成的 list（与 :func:`get_settings` 的返回同构）。

    Modified by DeepSeek, 2026-11-20: 补存储键与参数（原为占位说明）。
    """
    assert isinstance(settings, list)
    model.set_text(text_key, f'{settings}')


def _make_s2p(text):
    """
    根据文本来创建从饱和度到毛管压力的插值
    """
    vv = [[float(w) for w in line.split()] for line in text.splitlines() if
          len(line) > 2]
    s = [v[0] for v in vv]
    p = [v[1] for v in vv]
    assert len(s) == len(p) and len(s) >= 2
    for i in range(1, len(s)):
        assert s[i - 1] < s[i]
        assert p[i - 1] < p[i]
    return Interp1(x=s, y=p)


def add_setting(model: Seepage, fid0=None, fid1=None,
                get_idx=None, data=None,
                gravity=None):
    """
    添加一条毛管压力驱动的流体交换设置。

    毛管压力定义为 ``fid0 的压力 - fid1 的压力``，驱动相邻 Cell 交换流体组分；
    交换**不改变**各 Cell 的流体总体积。

    Args:
        model: Seepage 模型（或已建好的网格）。
        fid0: 第一种流体（ID 或名字）；与 ``fid1`` 构成一对。
        fid1: 第二种流体（ID 或名字）。
        get_idx: ``get_idx(x, y, z) -> int``，返回该位置使用的毛管压力曲线编号
            （从 0 开始）。**给了 ``data`` 就必须给**（内部逐 Cell 调用它）。
        data: 毛管压力曲线列表，按编号排列；每项可以是 ``Interp1``、从饱和度到
            压力的文本，或 ``(s, p)`` 两个序列。与 ``gravity`` 至少给一个，
            否则函数直接返回、不生效。
        gravity: 是否叠加浮力（重力）项；与 ``data`` 至少给一个。

    Returns:
        None（设置存在模型 text 的 ``'cap_settings'`` 里；``add`` 是它的别名）

    Modified by DeepSeek, 2026-11-20: 补完整 Args —— 原 docstring 是散段落，
    没有写清 ``get_idx`` 在给了 ``data`` 时是必填、``data`` / ``gravity`` 二选一，
    也没有返回说明。

    Modified by DeepSeek, 2026-12-15: 缺 ``fid0`` / ``fid1``、缺 ``data`` 与
    ``gravity`` 时发 UserWarning 说明该条被忽略；``data`` 非空但 ``get_idx`` 为
    None 时抛 ValueError；``get_idx`` 返回的曲线编号越界时抛 ValueError（含 Cell 号
    与有效范围）。
    """
    if fid0 is None or fid1 is None:  # 必须指定一对流体
        from zmlx.system import warn
        warn(
            f'tfc 的 caps 设置不完整，这一条被忽略：fid0={fid0!r}, fid1={fid1!r}。'
            f'fid0 与 fid1 都要给（流体 ID 或名字），它们构成毛管压力的一对流体。',
            stacklevel=2)
        return

    if data is None and gravity is None:
        # 必须有毛管压力或者重力，否则，这个函数是不起作用的.
        from zmlx.system import warn
        warn(
            f'tfc 的 caps 设置既没有 data 也没有 gravity，这一条被忽略：'
            f'fid0={fid0!r}, fid1={fid1!r}。请给毛管压力曲线 data 或 gravity。',
            stacklevel=2)
        return

    if data is not None and get_idx is None:
        raise ValueError(
            'tfc 的 caps 设置给了 data（毛管压力曲线）就必须给 get_idx：'
            'get_idx(x, y, z) -> 曲线编号（从 0 开始）。')

    # 获取现在已经有的设置.
    settings = get_settings(model)
    assert isinstance(settings, list)
    count = len(settings)

    if data is not None:  # 给定的毛管压力的数据
        # 在cell中注册一个key，用来存储pc的id
        ca_ipc = model.reg_cell_key(f'ipc_{count}')
        # 将data添加到model
        ipcs = []
        for curve_id in range(len(data)):
            if isinstance(data[curve_id], Interp1):
                c = data[curve_id]
            elif isinstance(data[curve_id], str):
                c = _make_s2p(data[curve_id])
            else:
                s, p = data[curve_id]  # 从饱和度到压力的插值.
                c = Interp1(x=s, y=p)
            idx = model.add_pc(c, need_id=True)
            ipcs.append(idx)

        # 设置cell的pc的id
        for cell_id in range(model.cell_number):
            idx = round(get_idx(*model.get_cell(cell_id).pos))
            if not (0 <= idx < len(data)):
                raise ValueError(
                    f'tfc 的 caps 设置：第 {cell_id} 个 Cell 的 get_idx 返回 '
                    f'{idx!r}，超出 data 的曲线编号范围 [0, {len(data)})。')
            ipc = ipcs[idx]
            model.get_cell(cell_id).set_attr(ca_ipc, ipc)  # 设置pc的id
    else:  # 此时，不再考虑毛细管压力.
        ca_ipc = None

    # 将设置添加到model
    settings.append({
        'ca_ipc': ca_ipc, 'fid0': fid0, 'fid1': fid1,
        'gravity': gravity})
    set_settings(model, settings)


# 兼容之前的名字
add = add_setting


def _get_face_density_diff(
        model: Seepage, fid0, fid1):
    """
    获得face位置两种流体的密度差
    """
    ca = as_numpy(model).fluids(fid0).den - as_numpy(model).fluids(fid1).den
    fa = np.zeros(shape=model.face_number, dtype=float)
    get_face_sum(
        model, ca=const_f64_ptr(ca), fa=f64_ptr(fa))
    return fa / 2


def _get_face_gra(model: Seepage):
    """
    获取face两侧pos*gravity的差异
    """
    ca = as_numpy(model).cells.g_pos
    fa = np.zeros(shape=model.face_number, dtype=float)
    get_face_diff(
        model, ca=const_f64_ptr(ca),
        fa=f64_ptr(fa))
    return fa


def iterate_1(
        model=None, dt=None, fid0=None, fid1=None,
        ca_ipc=None, ds=0.05, gravity=None):
    """
    在毛管力驱动下的流动。如果只给定model，则根据model的设置进行迭代。
    Args:
        model: Seepage 对象
        dt: 时间步长
        fid0: 流体1的ID
        fid1: 流体2的ID
        ca_ipc: cell的属性，定义cell选择毛管压力曲线的id
        ds: 线性化的时候饱和度的变化幅度
        gravity: 驱动流体交换的重力加速度
    """
    assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
    if dt is None:
        dt_used = get_dt(model)
    else:
        dt_used = dt

    if dt_used <= 1.0e-30:
        return

    if fid0 is not None and fid1 is not None:

        # 准备临时变量
        vs0 = model.temps.get('capillary.vs0')
        if vs0 is None:
            vs0 = Vector()
            model.temps['capillary.vs0'] = vs0

        vk = model.temps.get('capillary.vk')
        if vk is None:
            vk = Vector()
            model.temps['capillary.vk'] = vk

        vg = model.temps.get('capillary.vg')
        if vg is None:
            vg = Vector()
            model.temps['capillary.vg'] = vg

        # 毛管压力
        if ca_ipc is not None:
            model.get_linear_dpre(
                fid0=fid0, fid1=fid1,
                ca_ipc=ca_ipc, vs0=vs0,
                vk=vk, ds=ds, cell_ids=None)
        else:
            vs0.size = 0
            vk.size = 0

        # 重力
        if gravity is not None and gravity > 0:
            g = _get_face_gra(model) * _get_face_density_diff(
                model, fid0, fid1) * gravity
            ppg = const_f64_ptr(g)
            lpg = len(g)
        else:
            ppg = 0
            lpg = 0

        # 在重力和毛管力都没有定义的情况下，不需要计算
        if lpg == 0 and vs0.size == 0 and vk.size == 0:
            return

        if ca_ipc is not None:  # 定义了毛管力
            model.get_linear_dpre(
                fid0=fid0, fid1=fid1, ca_ipc=ca_ipc,
                vs0=vs0, vk=vk, ds=ds, cell_ids=None)
            model.get_cond_for_exchange(
                fid0=fid0, fid1=fid1,
                buffer=vg)
            model.diffusion(
                dt_used, fid0=fid0, fid1=fid1,
                ps0=vs0.pointer, ls0=vs0.size,
                pk=vk.pointer, lk=vk.size,
                pg=vg.pointer, lg=vg.size,
                ppg=ppg, lpg=lpg,
                ds_max=ds * 0.5)
        else:  # 没有定义毛管力，则仅仅考虑重力的效果
            if lpg > 0:  # 可以考虑重力
                # print(f'Iterate the Capillary By Gravity = {gravity}')
                model.get_cond_for_exchange(
                    fid0=fid0, fid1=fid1,
                    buffer=vg)  # 用来交换的g
                assert lpg == model.face_number
                model.diffusion(
                    dt_used, fid0=fid0, fid1=fid1,
                    pg=vg.pointer, lg=vg.size,
                    ppg=ppg, lpg=lpg, ds_max=ds * 0.5
                )
    else:  # 读取设置
        settings = get_settings(model)
        for setting in settings:
            assert isinstance(setting, dict)
            fid0 = setting.get('fid0')
            if isinstance(fid0, str):
                fid0 = model.find_fludef(fid0)
                assert fid0 is not None
            fid1 = setting.get('fid1')
            if isinstance(fid1, str):
                fid1 = model.find_fludef(fid1)
                assert fid1 is not None
            gravity = setting.get('gravity')
            iterate_1(
                model=model, dt=dt_used, fid0=fid0, fid1=fid1,
                ca_ipc=setting.get('ca_ipc'),
                ds=ds, gravity=gravity)  # 执行迭代.


@clock
def iterate(*models, **opts):
    """
    在毛管力驱动下的流动。如果只给定model，则根据model的设置进行迭代。
    Args:
        models: Seepage 对象
    """
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        iterate_1(model, **opts)
