"""反应算法（加载、添加、创建反应定义）.

本模块实现「dict 描述的反应 → ``Seepage.Reaction`` → 挂到模型上」这条链路，也是
:func:`zmlx.tfc.create` / :func:`zmlx.tfc.get_inited` 的 ``reactions=[...]`` 参数的
底层入口（``tfc`` 模块本身就是逐个调用本模块的 :func:`add_reaction` 把它们加进模型）：

* :func:`load_reactions`：把 JSON 文件 / list / dict 整理成 ``list[dict]``；
* :func:`add_reaction`：把 dict（或现成的 ``Reaction``）加入模型 —— **推荐入口**，
  也是本模块里唯一还需要用到的公开函数；
* :func:`create_reaction`、:func:`add_inhibitor`：已弃用，分别用 ``add_reaction``
  和 :func:`zmlx.reactions.inh.create_inh` 代替。

水合物、相变、溶解等具体反应的定义都在同级模块（``ch4_hydrate`` / ``melt`` /
``dissolution`` ……）里，它们返回的 dict 直接交给本模块的 :func:`add_reaction` 即可。

关于反应速率、反应热、p2t/t2q 曲线的单位与符号约定，以
:class:`zmlx.exts.Seepage.Reaction` 的 docstring 为准（本模块只是按那份约定组装数据）。

**C++ 对应**：反应的数据结构、速率/温度计算与二分求解都在
``zml/seepage/reaction.h``（``reaction_ty``），Python 的 ``Seepage.Reaction`` 是它的绑定；
DLL 导出见 ``zml/dll/exports/reaction.h``。本模块的 dict 键与 C++ 字段的对应关系：

====================  ==========================  ==============================
dict 键               C++ 字段                    含义
====================  ==========================  ==============================
``name``              ``name``                    反应名
``temp``              ``t0``                      参考温度 [K]（``heat`` 的参考点）
``heat``              ``dheat``                   1 kg 反应的热量 [J/kg]，正=放热
``p2t``               ``p2t``                     压力 [Pa] → 平衡温度 [K]
``t2q`` / ``t2qr``    ``t2q`` / ``t2qr``          ΔT [K] → 正向 / 逆向速率 [1/s]
``components``        ``components``              组分（index/fa_t/fa_c/weight）
``inhibitors``        ``inhibitors``              抑制剂（sol/liq/c2t/c2q/exp/exp_r）
``idt`` / ``wdt``     ``na_dtemp`` / ``dtemp_weight``  逐 Cell 温度修正
``irate``             ``na_rate_times``           逐 Cell 速率缩放
====================  ==========================  ==============================

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明（与 tfc ``reactions=`` 的关系、推荐入口），
    并补齐 load_reactions / add_inhibitor / create_reaction / add_reaction 的
    Args、Returns 与 dict 格式说明。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应 —— ``zml/seepage/reaction.h`` 的
    ``reaction_ty`` 字段表与 ``zml/dll/exports/reaction.h`` 导出，明确 dict 键到
    C++ 字段的映射（temp→t0、heat→dheat、idt/wdt→na_dtemp/dtemp_weight、
    irate→na_rate_times）。

Modified by DeepSeek, 2026-11-20: 更正一处**事实错误** —— ``p2t`` 为空时 C++ 的
    ``t_eq`` 按 0 处理（``reaction_ty::get_rate`` 里 ``if (!p2t.empty())`` 直接跳过
    减法，字段注释也是 "if this curve is empty, then t_eq is zero"），并不等于
    ``temp``；``temp``/``t0`` 只是 ``heat`` 的参考温度与温度记账基点。
"""
from zmlx.system import warn
import os

from collections.abc import Iterable

from zmlx.exts import Seepage, parse_fid
from zmlx.io import json_ex


def load_reactions(option, folder):
    """
    从文件夹导入多个反应定义，并统一整理成 ``list[dict]``。

    Args:
        option: 反应定义，支持四种形态：
            1. ``str`` —— ``folder`` 下的 JSON 文件名（相对路径），读入后按读到的
               类型继续处理；
            2. ``list`` —— 元素为 JSON 文件名（``str``）或已读入的 ``dict``，
               非 ``dict`` 的元素会被跳过；
            3. ``dict`` —— 单个反应定义，会被包成 ``[option]``；
            4. 其它类型 —— 返回空列表。
        folder (str): ``option`` 中 JSON 文件名所相对的文件夹（一般是模型所在目录）。

    Returns:
        list[dict]: 反应定义的列表，可直接作为 ``reactions`` 参数交给
            :func:`zmlx.tfc.create`；没有可用内容时返回 ``[]``。

    Notes:
        本函数**只做解析**，不创建 ``Seepage.Reaction``，也不修改模型；
        建反应、注册属性由 :func:`add_reaction` 完成。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns，说明与 add_reaction、tfc.create
        的配合关系。
    """
    if isinstance(option, str):  # 导入配置文件
        option = json_ex.read(os.path.join(folder, option))

    if isinstance(option, list):
        result = []
        for opt in option:
            if isinstance(opt, str):
                opt = json_ex.read(os.path.join(folder, opt))
            if isinstance(opt, dict):
                result.append(opt)
        return result
    elif isinstance(option, dict):
        return [option]
    else:
        return []


def __add_inhibitor(
        reaction: Seepage.Reaction, sol, liq, c=None, t=None, *, use_vol=False,
        c2q=None, exp=None, exp_r=None, c2t=None):
    """
    添加一种抑制剂。

    Args:
        reaction: 需要添加inhibitor的反应
        sol (int): 抑制剂对应的组分ID。
        liq (int): 流体的组分ID。
        c: 抑制剂浓度向量 (弃用)
        t: 化学反应平衡温度向量 (弃用)
        use_vol (bool, optional): 是否使用体积。默认为False。
        c2t: 从浓度到平衡温度调整量的映射
        exp_r: 逆向反应的浓度指数
        exp: 正向反应的浓度指数
        c2q: 从浓度到反应速率的矫正量
    """
    idx = reaction.inhibitor_n
    reaction.inhibitor_n = idx + 1
    inh = reaction.get_inhibitor(idx)
    inh.sol = parse_fid(sol)
    inh.liq = parse_fid(liq)

    if c is not None and t is not None:
        c2t = c, t
        warn(
            'The arguments c and t will be removed after 2026-5-30, '
            'please use c2t instead',
            DeprecationWarning, stacklevel=3)

    if c2t is not None:
        c, t = c2t
        inh.c2t.set_xy(c, t)

    inh.use_vol = use_vol

    if c2q is not None:
        c, q = c2q
        inh.c2q.set_xy(c, q)

    if exp is not None:
        inh.exp = exp

    if exp_r is not None:
        inh.exp_r = exp_r


def add_inhibitor(*args, **kwargs):
    """
    给一个已有的反应追加一种「抑制剂」（或催化剂）—— **已弃用**。

    只是私有 ``__add_inhibitor`` 的转发，额外发一条 ``DeprecationWarning``：
    计划 **2026-5-31 之后删除**。新代码请用
    :func:`zmlx.reactions.inh.create_inh` 构造 inhibitor dict，再随反应 dict 的
    ``inhibitors=[...]`` 一起交给 :func:`add_reaction`。

    Args:
        reaction (Seepage.Reaction): 要添加抑制剂的反应对象，会被就地修改
            （``inhibitor_n`` 加 1 并写入新 Inhibitor）。
        sol (int): 抑制剂（溶质）的流体/组分 ID，可为 ``(流体ID, 组分ID)``。
            浓度按 ``sol 的质量 / liq 的质量`` 计算（0~1）。
        liq (int): 溶液（液体）的流体 ID。
        c (list, optional): 抑制剂浓度向量。**已弃用**，请改用 ``c2t``。
        t (list, optional): 平衡温度调整量向量。**已弃用**，请改用 ``c2t``。
        use_vol (bool, optional): 浓度是否按**体积分数**计；默认 ``False``，
            即质量分数。
        c2t (tuple, optional): ``(c, t)`` —— 浓度（0~1）→ 基准温度的调整量，
            t 的单位是 **K**（基准温度升高 = 实际 dT 减小）。
        c2q (tuple, optional): ``(c, q)`` —— 浓度 → 反应速率的**直接叠加**矫正，
            q 的单位是 **1/s**（加到 t2q 算出的速率上）。
        exp (float, optional): 正向速率的浓度指数，速率乘以 ``c**exp``；
            默认 0（不起作用）。
        exp_r (float, optional): 逆向速率的浓度指数；默认 0（不起作用）。

    Returns:
        None: 结果直接写进 ``reaction``。

    Notes:
        每次调用都会发 ``DeprecationWarning``。
        反应速率中抑制剂的完整作用顺序见 :class:`zmlx.exts.Seepage.Reaction`。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与弃用替代方案（此前无 docstring）。
    """
    warn('function add_inhibitor will be removed after 2026-5-31',
                  DeprecationWarning, stacklevel=2)
    return __add_inhibitor(*args, **kwargs)


def __create_reaction(model, **opts):
    """
    根据给定的参数，创建一个反应
        （可能需要读取model中的流体定义，以及会在model中注册属性）
    返回的是一个Seepage.Reaction对象.
    可以参考这个函数对数据的定义，来生成相关的数据.
    特别需要注意：
        此函数再创建Seepage.Reaction的时候，可能会修改model本身
    """
    data = Seepage.Reaction()

    # 定义反应的名字
    name = opts.get('name')
    if isinstance(name, str):
        data.name = name
    else:
        if name is not None:
            warn(
                f'The name of reaction should be string while now it is {name}',
                UserWarning, stacklevel=3)

    # 定义和 heat 对应的参考温度（**不是** p2t 为空时的平衡温度：C++ 在 p2t 为空时
    # 按 t_eq = 0 处理；这里的 temp 只是 heat 的参考点与温度记账基点），单位为 K
    temp = opts.get('temp')
    if temp is not None:
        data.temp = temp
    else:
        warn(
            f'The temp of reaction (name={name}) should be given while now it is None',
            UserWarning, stacklevel=3)

    # 反应的热量（发生1kg的反应所释放的热量） J/kg
    heat = opts.get('heat')
    if heat is not None:
        data.heat = heat
    else:
        warn(
            f'The heat of reaction (name={name}) should be given while now it is None',
            UserWarning, stacklevel=3)

    # 定义不同压力下的"基准温度"（p2t 为空时内核按 t_eq = 0，**不会**回退到 temp；
    # 要「与压力无关的平衡温度」请显式给常数曲线，见下面注释）
    #    （例如：1MPa基准温度0度、2MPa基准温度10度；某个位置1MPa1度，和2MPa11度对应速率就会一样）
    #  特别地：
    #     对于溶液中的反应，这种和压力关系不大的，就设置特殊p2t曲线，让t常数:
    #           p=[0, 100e6], t=[0, 0]
    p2t = opts.get('p2t')
    if p2t is not None:
        p, t = p2t
        data.p2t.set_xy(p, t)
    else:
        warn(
            f'The p2t of reaction (name={name}) should be given while now it is None',
            UserWarning, stacklevel=3)

    # 不同温度下的基准的“正向速率” (在此基础上，后续需要根据inhibitors浓度来进行矫正);
    #    q>0，代表反应正向；q<0，逆向的；
    # 最原始的，假设各个浓度都是1的时候的速率。
    t2q = opts.get('t2q')
    if t2q is not None:
        t, q = t2q  # 一条曲线，x为温度，y为速率 （内部插值是线性插值，一定给足够密集的插值点，原始比较系数的插值点，要加密）
        data.t2q.set_xy(t, q)
    else:
        warn(
            f'The t2q of reaction (name={name}) should be given while now it is None',
            UserWarning, stacklevel=3)

    # 逆向反应的速率 (在此基础上，后续需要根据inhibitors浓度来进行矫正)
    #     q>0，代表逆应正向；q<0，正向的；
    t2qr = opts.get('t2qr')
    if t2qr is not None:
        t, qr = t2qr  # 一条曲线，x为温度，y为速率
        data.t2qr.set_xy(t, qr)

    components = opts.get('components')  # 反应的组分(反应的方程式)
    if components is not None:
        assert isinstance(components, Iterable)
        for comp in components:
            kind = comp.get('kind')  # 类型的name或者ID
            if isinstance(kind, str):
                kind = model.find_fludef(kind)

            # 权重，左侧为负值，右侧为正值，且左侧权重之和等于-1，右侧权重之和等于1
            # 权重是质量权重
            weight = comp.get('weight')
            assert -1.0 <= weight <= 1.0

            fa_t = comp.get('fa_t')  # 温度属性的ID
            if fa_t is None:
                fa_t = 'temperature'  # 后续动态注册属性id
            if isinstance(fa_t, str):
                fa_t = model.reg_flu_key(fa_t)

            fa_c = comp.get('fa_c')  # 比热属性的ID
            if fa_c is None:
                fa_c = 'specific_heat'  # 后续动态注册属性id
            if isinstance(fa_c, str):
                fa_c = model.reg_flu_key(fa_c)

            data.add_component(
                index=kind, weight=weight, fa_t=fa_t, fa_c=fa_c)
    else:
        warn(
            f'The components of reaction (name={name}) should be given while now it is None',
            UserWarning, stacklevel=3)

    # 抑制剂（催化剂），请参考Seepage.Reaction.Inhibitor的定义和说明
    inhibitors = opts.get('inhibitors')
    if inhibitors is not None:
        assert isinstance(inhibitors, Iterable)
        for inh in inhibitors:
            sol = inh.get('sol')  # 溶质的流体的name或者ID（优先给定name）
            if isinstance(sol, str):
                sol = model.find_fludef(sol)

            liq = inh.get('liq')  # 溶液在model的流体体系中的name或者ID（优先给定name）
            if isinstance(liq, str):
                liq = model.find_fludef(liq)

            # 是否使用体积来计算浓度（默认是质量浓度）；
            #    有不少化学反应，有的浓度mol/L，需要把它转化成比例（0-1之间的数）
            use_vol = inh.get('use_vol', False)

            # 浓度对基准温度的矫正 (x为浓度，y为温度矫正，单位是K)
            #   c2t = c, t
            #      c 是一列数，从小到大排列，代表浓度（根据use_vol确定是否是质量浓度还是体积浓度）
            #      t 对对应的基准温度的调整量。比如说，p2t这个曲线，在压力1MPa，基准温度是1度；根据c2t，可能把基准温度调整2度~
            # 基准温度提高了，相当于实际温度降低.
            #     最初的用途：水合物模拟的时候，模拟盐度对相平衡曲线的影响。
            c2t = inh.get('c2t')

            # “催化剂”的浓度对反应速率的直接矫正 (x为浓度，y为速率矫正，单位是1/s)。
            # 反应速率的定义，请参考Seepage.Reaction的定义和注释
            c2q = inh.get('c2q')

            # 对正向反应速率的矫正指数。 默认值是0，默认情况下不起作用
            exp = inh.get('exp')

            # 对逆向反应速率的矫正指数。 默认值是0，默认情况下不起作用
            exp_r = inh.get('exp_r')

            # 生成抑制剂数据并且添加
            __add_inhibitor(
                data, sol=sol, liq=liq,
                use_vol=use_vol,
                c=inh.get('c'), t=inh.get('t'),  # 属性c和t弃用，用c2t替代
                c2t=c2t,
                c2q=c2q,
                exp=exp,
                exp_r=exp_r,
            )

    # 在使用p2t计算了基准温度之后，针对具体的Cell，再对基准温度进行的调整量（这允许对不同的Cell设置不同的基准温度）
    # 具体参考 Seepage.Reaction.idt属性的解释
    idt = opts.get('idt')
    if idt is not None:
        if isinstance(idt, str):
            idt = model.reg_cell_key(idt)
        data.idt = idt

    # 参考Seepage.Reaction.wdt的定义
    wdt = opts.get('wdt')
    if wdt is not None:
        data.wdt = wdt

    # 参考Seepage.Reaction.irate的定义
    irate = opts.get('irate')
    if irate is not None:
        if isinstance(irate, str):
            irate = model.reg_cell_key(irate)
        data.irate = irate

    # 返回生成的反应数据。注意，由于在生成数据的过程中，对模型进行了修改(注册某些属性)，因此，这里返回的data，
    # 应该立即被添加到model中，否则对model做的那些修改将是没有意义的。
    return data


def create_reaction(model, **opts):
    """
    根据 ``opts`` 创建一个反应对象 —— **已弃用**（转发私有的 ``__create_reaction``）。

    ``opts`` 的键和含义与 :func:`add_reaction` docstring 里列出的 dict 格式完全相同。

    Args:
        model (Seepage): 目标模型。创建过程中会向它注册流体属性
            （``reg_flu_key``）和 Cell 属性（``reg_cell_key``）。
        **opts: 反应定义；``name`` / ``temp`` / ``heat`` / ``p2t`` / ``t2q`` /
            ``components`` 等键见 :func:`add_reaction`。

    Returns:
        Seepage.Reaction: 新建的反应对象，**尚未**加入模型。

    Notes:
        每次调用都会发 ``DeprecationWarning``，计划 **2026-5-31 之后删除**；
        新代码请直接用 ``add_reaction(model, dict)``（或
        ``tfc.create(reactions=[...])``）。
        由于创建时会向 ``model`` 注册属性，返回的对象应**立即** ``model.add_reaction``，
        否则这些注册就没有意义了。

    Modified by DeepSeek, 2026-11-20: 补弃用说明、Args/Returns 与「立即加入模型」的约束。
    """
    warn('function create_reaction will be removed after 2026-5-31',
                  DeprecationWarning, stacklevel=2)
    return __create_reaction(model, **opts)


def add_reaction(model: Seepage, data, need_id=False):
    """
    把一个反应加入模型 ``model``（**推荐的反应入口**）。

    ``data`` 可以是建好的 ``Seepage.Reaction``，也可以是描述反应的 ``dict``；
    后者先由私有的 ``__create_reaction`` 转成 ``Reaction`` 再添加。dict 的键：

    * ``name`` (str, optional): 反应名，仅用于识别与提示，建议给。
    * ``temp`` (float): 与 ``heat`` 对应的参考温度，单位 **K**（必需）。
    * ``heat`` (float): 发生 1 kg 反应（1 kg 左侧 → 1 kg 右侧）**释放**的热量，
      单位 **J/kg**；吸热反应须为负值（必需）。
      用 :mod:`zmlx.reactions.endothermic` 等工厂生成时，符号由工厂负责。
    * ``p2t`` (tuple): ``(p, t)``，不同压力下的基准温度；p 单位 **Pa**，
      t 单位 **K**（必需）。与压力无关的反应可给 ``([0, 100e6], [T, T])``。
    * ``t2q`` (tuple): ``(t, q)``，**正向**反应速率曲线；x 为「实际温度 − 基准温度」
      （单位 K），y 为速率（单位 **1/s**，q<0 表示逆向）。必需。
    * ``t2qr`` (tuple, optional): **逆向**反应速率曲线，格式同 ``t2q``；
      给出后净速率 = ``t2q(dT) - t2qr(dT)``。
    * ``components`` (list[dict]): 反应方程式各项（必需）。每项含：
      ``kind``（流体名或 ID，可为 ``(流体ID, 组分ID)``）、
      ``weight``（质量权重，左侧为负、右侧为正，左侧之和 -1、右侧之和 +1）、
      ``fa_t`` / ``fa_c``（温度/比热属性 ID，默认按 ``'temperature'`` /
      ``'specific_heat'`` 动态注册）。
    * ``inhibitors`` (list[dict], optional): 抑制剂定义，格式见
      :func:`zmlx.reactions.inh.create_inh`。
    * ``idt`` (int|str, optional): Cell 属性 ID（给 ``str`` 会自动
      ``reg_cell_key``），用于逐 Cell 调整基准温度。
    * ``wdt`` (float, optional): ``idt`` 的缩放权重，默认 1。
    * ``irate`` (int|str, optional): Cell 属性 ID，用于逐 Cell 缩放反应速率
      （值 <= 0 的 Cell 上反应不发生）。

    Args:
        model (Seepage): 目标模型。
        data: ``Seepage.Reaction`` 或上述格式的 ``dict``。
        need_id (bool, optional): 为 ``True`` 时返回反应的序号，否则返回反应对象；
            默认 ``False``。

    Returns:
        Reaction or int: 添加到模型上的反应对象（``need_id=True`` 时为它的 ID）。

    Notes:
        * dict 里缺少 ``temp`` / ``heat`` / ``p2t`` / ``t2q`` / ``components``
          时会逐项发 ``UserWarning``（缺失的项不会被设置，反应可能不可用）；
        * 创建过程中会向 ``model`` 注册流体/Cell 属性，因此本函数**立即**把反应
          加入了模型；返回的对象是模型内那个反应的视图（等价于
          ``model.get_reaction(model.reaction_number - 1)``），对它调用 ``react``
          或改属性都直接作用于模型里的数据；
        * 典型用法：``tfc.create(reactions=[ch4_hydrate.create(...)], ...)``，
          或 ``reaction = add_reaction(model, dict); reaction.react(model, dt)``。

        **C++ 侧到底怎么算**（``zml/seepage/reaction.h``，用户看不到 C++ 源码，
        这里写清）：

        * **权重归一化**：C++ ``adjust_weights`` 会把正权重之和归一到 1、负权重之和
          归一到 -1，所以 ``weight`` 的绝对值只表达比例；左右两侧的和都不能为 0。
        * **反应温度**：先按组分算质量加权温度 ``T = Σ(m·c·T) / Σ(m·c)``
          （``c`` 是流体 ``specific_heat``、``m`` 是质量），再依次减去：
          Cell 的 ``dtemp × wdt``（``idt`` / ``wdt``）、抑制剂的 ``c2t(浓度)``、
          ``p2t(孔隙压力)``。``p2t`` 为空时 C++ **不减**基准温度（``t_eq`` 取 0，
          见 ``reaction_ty::p2t`` 的注释），``temp`` 只决定 ``heat`` 的参考温度。
        * **净速率**：``qf = t2q(T)``、``qr = t2qr(T)``，``rate = qf - qr``；
          抑制剂的 ``exp`` / ``exp_r`` 分别乘 ``c**exp`` / ``c**exp_r``，``c2q``
          **直接加到** 速率上；最后乘 Cell 的 ``irate``（C++ 夹到 ``[-1, 1e3]``）。
        * **求解方式**：C++ 在可用质量范围 ``[dm_min, dm_max]`` 内对
          ``q = rate(T(q))`` 做 **64 步二分**，得到本步的反应量 ``dm``（1 kg 左侧
          → 右侧的份额）；温度按 ``mct += dm × dheat`` 更新（``dheat`` 正 = 放热）。
        * **组分限制**：参与反应的流体必须是**非混合物**（C++ 要求
          ``fluid.length == 0``），且 ``specific_heat`` 属性 > 1e-3，否则 C++ 抛错
          （Python 侧表现为断言/异常）。

    Modified by DeepSeek, 2026-11-20: 补完整 dict 格式、单位、返回值、警告与注册副作用。

    Modified by DeepSeek, 2026-11-20: 补 C++ 算法 —— 权重归一化、反应温度的加权平均
    与修正顺序、净速率与抑制剂指数、64 步二分、dm/温度更新，以及「组分必须是非混合物」
    的限制（依据 ``zml/seepage/reaction.h``）。
    """
    if not isinstance(data, Seepage.Reaction):
        data = __create_reaction(model, **data)
    return model.add_reaction(data=data, need_id=need_id)
