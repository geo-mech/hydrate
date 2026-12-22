"""
生产压力控制：按「时间 → 压力」的制度控制生产 Cell。

:func:`add_setting` 给某个 Cell 登记一条制度；每步 :func:`iterate` 按当前时间插值出目标
压力，再**只增大**该 Cell 的原生孔隙体积（``pore.v0``）把压力拉下去 —— 因此只能用于
生产（排出流体），不能注入。设置存在模型 text 的 ``'prod_settings'`` 里。

控制用来生产的Cell的压力.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。

Modified by DeepSeek, 2026-12-15: ``add_setting`` 的输入校验从 assert 改为
TypeError / ValueError（含实际长度与要求）；index 越界时发 UserWarning 并忽略该条，
不再静默丢弃。
"""


from zmlx.algs.interp import interp1
from zmlx.exts import clock
from zmlx.system import warn
from zmlx.tfc._base import Seepage, get_configs, get_time, put_configs

text_key = 'prod_settings'


def _modify_pore(cell: Seepage.CellData, target_fp):
    """
    通过调整pore的方式来控制压力
    """
    target_fv = max(0.0, cell.p2v(target_fp))
    dv = cell.fluid_vol - target_fv
    if dv > 0:  # 只允许增加，从而使得只是用来生产流体
        cell.v0 = max(0.0, cell.v0 + dv)


def get_settings(model: Seepage):
    """
    读取模型 text 里 ``'prod_settings'`` 的生产压力控制设置。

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
    把生产压力控制设置整体写回模型 text 的 ``'prod_settings'``。

    Args:
        model: Seepage 模型。
        data: dict 组成的 list（与 :func:`get_settings` 的返回同构）。

    Modified by DeepSeek, 2026-11-20: 补存储键与参数（原为占位说明）。
    """
    assert isinstance(model, Seepage), f'set_settings expect Seepage, but got {type(model).__name__}'
    put_configs(model, text_key=text_key, data=data)


def add_setting(model: Seepage,
                index=None, pos=None, t=None, p=None):
    """
    为一个 Cell 添加「时间 → 目标压力」的产出控制制度。

    求解时按 ``interp1(x=t, y=p, xq=当前时间)`` 插值出目标压力，再调整该 Cell 的
    原生孔隙（``pore.v0``）把压力拉过去；**只允许排出流体**（体积只增不减），
    所以它只能用于生产，不能用于注入。

    Args:
        model: Seepage 模型。
        index: Cell 序号；负数按 ``index + cell_number`` 处理。为 None 时用 ``pos``。
        pos: 位置 ``(x, y, z)``；``index`` 为 None 时取离它最近的 Cell。
        t: 时间序列 [s]，长度 >= 2，按时间顺序给出。
        p: 对应的目标压力序列 [Pa]，长度必须与 ``t`` 相同。

    Returns:
        None

    Notes:
        ``index`` / ``t`` / ``p`` 任一缺失时**不添加**该条设置，并发出 UserWarning
        （消息里给出正确写法）—— 原先这里是静默返回，最容易造成「井不产但也不报错」。
        同一个 Cell 只接受第一条设置（已存在则忽略后来的）。
        设置存在模型 text 的 ``'prod_settings'`` 里。

    Modified by DeepSeek, 2026-11-20: 补完整 docstring —— 插值方式、只排不注的
    限制、``index`` 负值/``pos`` 兜底、静默不添加与「每个 Cell 只一次」的规则
    （原为 12 字占位说明）。

    Modified by DeepSeek, 2026-11-27: 缺键时从「静默 return」改为发 UserWarning
    （含 index/t/p 的当前值、必需键与恒压写法示例）；行为仍是「不添加」，
    因此不改变任何已正确调用者的结果。

    Modified by DeepSeek, 2026-12-15: index 非整数 → TypeError；t / p 不等长或
    长度 < 2 → ValueError（原先靠 assert，python -O 会跳过）；index 越界（含负值
    调整后仍越界）发 UserWarning 并忽略该条；缺失项的警告在 index 为 None 时显示
    原始 pos 值。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'prods.add_setting: model 必须是 Seepage，实际是 {type(model).__name__}')
    if index is None and pos is not None:
        # 当index没有给定的时候，使用pos来找到最为接近的index
        cell = model.get_nearest_cell(pos=pos)
        if cell is not None:
            index = cell.index

    if index is None or t is None or p is None:  # 这些数据必须给定.
        # ⚠️ 原先这里是**静默 return**：写漏一个键，生产制度就悄悄没加上，模型照算，
        #    结果只是「井不产」。对按自然语言拼参数的调用方（人和 AI 都一样）来说，
        #    这是最难查的一类错误，所以改成一条明确的警告，并把正确写法直接给出来。
        warn(
            f'tfc 的 prods 设置不完整，这一条被忽略：'
            f'index（或 pos）={index if index is not None else pos!r}, t={t!r}, p={p!r}。'
            f'index（或 pos）、t、p **三个都要给**；恒压生产请写成 '
            f'prods=[{{"index": i, "t": [0, 1e20], "p": [3e6, 3e6]}}] '
            f'（t 是时间序列 [s]，p 是对应的井底压力 [Pa]，长度必须相同）。',
            stacklevel=2)
        return

    if isinstance(index, bool) or not isinstance(index, int):
        raise TypeError(
            f'tfc 的 prods 设置里 index 必须是整数（Cell 序号），'
            f'实际是 {type(index).__name__}: {index!r}')

    original_index = index
    if index < 0:
        index += model.cell_number

    if not (0 <= index < model.cell_number):
        warn(
            f'tfc 的 prods 设置 index={original_index!r} 超出模型 Cell 范围 '
            f'[0, {model.cell_number})，这一条被忽略；请检查 index（或 pos）是否正确。',
            stacklevel=2)
        return

    if len(t) != len(p) or len(t) < 2:
        raise ValueError(
            f'tfc 的 prods 设置里 t 与 p 必须是等长序列且长度 >= 2；'
            f'当前 len(t)={len(t)}, len(p)={len(p)}。'
            f't 是时间序列 [s]，p 是对应的井底压力 [Pa]。')

    data = get_settings(model)
    # 检查idx是否已经被设置了
    exists = False
    for item in data:
        if index == item.get('index'):
            exists = True
            break
    if not exists:  # 只有当不存在的时候，才去设置
        data.append({'index': index, 'time': t, 'pressure': p})
        set_settings(model, data=data)


@clock
def iterate(*models):
    """
    根据此刻的时间来更新pore。

    读模型属性 ``time``；按生产制度（时间→压力）插值出目标压力，再改 Cell 的
    **原生 pore.v0**（不是 ``pre`` 属性，也不直接写 ``cond``）。
    注意：
        后续，这个函数有效率优化的空间。这里，可能会有一个比较长的
        向量以文本的形式存储。这可能会带来一定的计算消耗。

    Modified by DeepSeek, 2026-11-19: 补说明 —— 读 time 模型属性、改的是原生
    pore.v0，而不是 pre 属性。
    """
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'

        time = get_time(model)
        data = get_settings(model)
        if len(data) == 0:
            continue

        assert isinstance(data, list)
        for item in data:
            try:
                assert isinstance(item, dict)
                index = item.get('index')
                if index < model.cell_number:
                    t = item.get('time')
                    p = item.get('pressure')
                    target_fp = interp1(x=t, y=p, xq=time)  # 获取此刻的目标压力
                    if target_fp > 0:  # 压力必须大于0
                        _modify_pore(cell=model.get_cell(index), target_fp=target_fp)
            except Exception as err:  # 打印错误，但是不中断执行.
                print(err)
