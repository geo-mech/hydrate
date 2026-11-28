"""ToughReact CO2 反应.

在 zmlx 里复现 ToughReact 的「CO₂ 注入 + 矿物反应」场景：

* :func:`create` —— 造一个二维（x-z 剖面、y 方向 1 m 厚）的 CO₂ 注入模型
  （地温/静水压力、初始盐度、注入井、求解设置），:func:`create_xz_half` 是它的默认网格；
* :func:`extract_reaction` / :func:`fit_kinetics` / :func:`load_mol_weights` /
  :func:`build_components` —— 从 ToughReact 数据库（``aqueous.txt`` /
  ``thermo_data.tdat``）里取出一个反应，拟合速率常数并组装成 ``alg`` 需要的组分；
* :func:`add_caco3_reaction` —— 把 CaCO₃ 溶解/沉淀反应加进已有模型；
  :func:`create_with_reaction` 是「建模 + 加反应」的总入口。

注意：本模块用 ``from zmlx import *`` 取得 ``create_cube`` / ``create_kr`` /
``create_krf`` / ``hydrate`` / ``seepage`` 等符号；数据库路径默认相对**当前工作目录**。

**实现说明**：建模部分（:func:`create` / :func:`create_xz_half`）与反应无关；真正进内核
的只有 :func:`add_caco3_reaction` 里 ``alg.create_reaction`` 建的那一条 ``reaction_ty``
—— ``components``（质量权重）+ ``t2q`` / ``t2qr`` +
``dheat`` + ``p2t = ([0, 100e6], [0, 0])``。``t2q`` / ``t2qr`` 的 x 轴能用**绝对温度**
仅因为 ``p2t`` 恒为 0 K（dT = T − 0）；``heat`` 直接写进 ``dheat``（**不取负**）。
**ToughReact 数据库解析与 Arrhenius 拟合内核里没有对应实现**。另外
:func:`create` 用 ``irate`` 关掉海床上方的水合物反应 —— 那就是内核的
``na_rate_times``（内核把它夹到 ``[-1, 1e3]``，为 0 的 Cell 不反应）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明（模型/数据库两条链路、路径相对工作目录），
    并补齐 create_xz_half / create / extract_reaction / fit_kinetics /
    load_mol_weights / build_components / add_caco3_reaction /
    create_with_reaction 的 Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 只有 add_caco3_reaction 产出
    reaction_ty；t2q 用绝对温度的前提、heat 不取负、irate = na_rate_times。
"""
# co2_react.py  ───────────────────────────────────────────
# --------------------------------------------------------

from typing import Dict, List

import numpy as np

from zmlx import create_cube, create_kr, create_krf, hydrate, seepage
from zmlx.reactions import alg  # 反应模块
from zmlx.system import warn


def create_xz_half(x_max=300.0, depth=300.0, height=100.0,
                   dx=2.0, dz=2.0,
                   hc=150, rc=100,
                   ratio=1.05,
                   dx_max=None, dz_max=None):
    """
    构造 x-z 剖面的半模型网格（y 方向只有 -0.5~0.5，即 1 m 厚）。

    x 方向从 0 到 ``x_max``：``x > rc`` 之后间距按 ``ratio`` 逐级放大，上限
    ``dx_max``；z 方向先向上取 ``height``（海床以上，间距逐级放大 1.5 倍），
    再向下取 ``depth``（海床以下，``z < -hc`` 之后按 ``ratio`` 放大，上限 ``dz_max``）。

    Args:
        x_max (float, optional): x 方向总长度，单位 **m**，默认 300.0。
        depth (float, optional): 海床以下的深度，单位 **m**，默认 300.0。
        height (float, optional): 海床以上的高度，单位 **m**，默认 100.0；
            ``<= 0`` 时不建海床以上的网格。
        dx (float, optional): 近处 x 向网格间距，单位 **m**，默认 2.0。
        dz (float, optional): 近处 z 向网格间距，单位 **m**，默认 2.0。
        hc (float, optional): 开始放大 z 向间距的深度，单位 **m**，默认 150。
        rc (float, optional): 开始放大 x 向间距的距离，单位 **m**，默认 100。
        ratio (float, optional): 网格放大的比例，默认 1.05。
        dx_max (float, optional): x 向最大间距，单位 **m**；默认 ``4*dx``。
        dz_max (float, optional): z 向最大间距，单位 **m**；默认 ``4*dz``。

    Returns:
        Mesh: 由 ``create_cube(x=vx, y=[-0.5, 0.5], z=vz)`` 生成的网格。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与网格放大规则（此前无 docstring）。
    """
    if dx_max is None:
        dx_max = dx * 4.0
    vx = [0, dx]
    while vx[-1] < x_max:
        if vx[-1] > rc:
            dx *= ratio
            dx = min(dx, dx_max)
        vx.append(vx[-1] + dx)

    vy = [-0.5, 0.5]
    vz = [0]

    if height > 0:
        dz_bak = dz
        while vz[-1] < height:
            vz.append(vz[-1] + dz)
            dz *= 1.5
        dz = dz_bak
        vz.reverse()
        vz = [-z for z in vz]

    if dz_max is None:
        dz_max = dz * 4.0
    while vz[-1] < depth:
        if vz[-1] > hc:
            dz *= ratio
            dz = min(dz, dz_max)
        vz.append(vz[-1] + dz)

    vz = [-z for z in vz]
    vz.reverse()
    return create_cube(x=vx, y=vy, z=vz)


def create(mass_rate=50.0 / (3600 * 24), years_inj=20,
           p_seabed=10e6, t_seabed=275.0,
           depth_inj=200.0, x_inj=0.0, y_inj=0.0,
           perm=1.0e-15, free_h=5.0,
           mesh=None, s_ini=None, save_dt_min=None, save_dt_max=None,
           years_max=1e5, co2_temp=290.0, **extra_kwds):
    """
    创建「CO₂ 注入 + 水合物/盐」的二维（x-z 剖面、y 方向 1 m 厚）Seepage 模型。

    模型包含：海床上下地温与静水压力分布、初始水合物抑制剂（盐）浓度、
    顶部/底部的近似刚性边界、注 CO₂ 的注入井，以及求解时间与存储步长设置。

    Args:
        mass_rate (float|tuple, optional): 注入的**质量流量**，单位 **kg/s**；
            默认 ``50/(3600*24)``（约 50 t/d）。若给 ``(t, q)`` 两条曲线，
            则按曲线换算成体积流量并在注入结束时归零。
        years_inj (float, optional): 注入时长，单位 **年**，默认 20。
        p_seabed (float, optional): 海床处压力，单位 **Pa**，默认 10e6。
        t_seabed (float, optional): 海床处温度，单位 **K**，默认 275.0。
        depth_inj (float, optional): 注入点在海床以下的深度，单位 **m**，默认 200。
        x_inj (float, optional): 注入点 x 坐标，单位 **m**，默认 0.0。
        y_inj (float, optional): 注入点 y 坐标，单位 **m**，默认 0.0。
        perm (float, optional): 渗透率，单位 **m²**，默认 1e-15。
        free_h (float, optional): 海床以下禁止生成水合物的厚度，单位 **m**，
            默认 5.0（该区域 ``hyd_rate`` 置 0）。
        mesh (Mesh, optional): 网格；默认用 :func:`create_xz_half` 建 300 m × 300 m。
        s_ini (callable, optional): 初始饱和度 ``f(x, y, z) -> dict``；默认
            ``h2o`` 与 ``inh``（盐）两相。
        save_dt_min (float, optional): 最小存储步长，单位 **s**；默认 1 天。
        save_dt_max (float, optional): 最大存储步长，单位 **s**；默认 1000 天。
        years_max (float, optional): 模拟总时长，单位 **年**，默认 1e5。
        co2_temp (float, optional): 注入 CO₂ 的温度，单位 **K**，默认 290.0。
        **extra_kwds: 透传给 :func:`zmlx.tfc.create` 的其它建模参数
            （在默认 ``kw`` 之后更新，会覆盖同名项）。

    Returns:
        Seepage: 建好的模型（尚未求解）。

    Notes:
        * 地温 ``t = t_seabed - 0.0443*z``、压力 ``p = p_seabed - 1e4*z``
          （z<0 为海床以下，约 44.3 K/km、10 kPa/m）；
        * CO₂ 溶解度用 Cell 属性 ``n_co2_sol`` 固定为 0.06；
        * 相渗 ``create_kr(srg=0.01, srw=0.4, ag=3.5, aw=4.5)``、
          毛管力 ``create_krf(0.2, 3, ...)``；
        * 顶部/底部用极端的 ``denc`` / ``porosity`` 值构造边界 Cell；
        * 注入器的流量是体积流量（``质量流量 / flu_in.den``），注入结束时置 0；
        * 时间单位是秒，参数里的年/天都已在内部换算；
        * ``hyd_rate`` 通过 ``r.irate`` 挂到模型里已有的反应上 —— 那就是内核的
          ``na_rate_times``：内核按 Cell 读倍率、夹到 ``[-1, 1e3]``，``<= 1e-30`` 的
          Cell 完全不反应（所以海床上方 ``hyd_rate = 0`` 的 Cell 不会生成水合物）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位、默认网格与注入曲线，
        此前无 docstring）。

    Modified by DeepSeek, 2026-11-20: 补 ``irate`` ↔ 内核 ``na_rate_times`` 的对应与
        ``hyd_rate = 0`` 的实际效果。
    """
    if mesh is None:
        mesh = create_xz_half(x_max=300)

    def get_t(x, y, z):
        return t_seabed if z >= 0 else t_seabed - 0.0443 * z

    def get_p(x, y, z):
        return p_seabed - 1e4 * z

    if s_ini is None:
        def s_ini(x, y, z):
            return {'h2o': 1 - 0.0315 / 2.165,
                    'inh': 0.0315 / 2.165}

    z0, z1 = mesh.get_pos_range(2)

    def get_denc(x, y, z):
        return 1e20 if abs(z - z0) < 0.1 or z >= -1 else 3e6

    def get_porosity(x, y, z):
        return 1e10 if abs(z - z1) < 1 else 0.3

    kw = hydrate.create_kwargs(has_inh=True, has_co2=True,
                               gravity=[0, 0, -10],
                               has_co2_in_liq=True,
                               sol_dt=-0.3,
                               inh_diff=1e6 / 400)
    kw.update(dict(mesh=mesh,
                   porosity=get_porosity,
                   pore_modulus=200e6,
                   denc=get_denc,
                   temperature=get_t,
                   p=get_p,
                   s=s_ini,
                   perm=perm,
                   heat_cond=2.0,
                   dt_max=3600 * 24 * 365 * 10,
                   dv_relative=0.1,
                   gr=create_krf(0.2, 3, as_interp=True,
                                 k_max=1, s_max=1, count=200)))
    kw.update(extra_kwds)

    solve_opt = {'show_cells': {'dim0': 0, 'dim1': 2,
                                'show_s': ['ch4', 'ch4_hydrate', 'co2',
                                           'co2_in_liq', 'co2_hydrate', 'inh'],
                                'use_mass': True},
                 'time_max': years_max * 365 * 24 * 3600,
                 'save_dt_min': save_dt_min or 365 * 24 * 3600,
                 'save_dt_max': save_dt_max or 365 * 24 * 3600 * 1000}

    model = seepage.create(texts={'solve': solve_opt}, **kw)

    # 固定 CO₂ 溶解度
    key_sol = model.get_cell_key('n_co2_sol')
    for c in model.cells:
        c.set_attr(key_sol, 0.06)

    # 禁止海床上方/近海底区域生成水合物
    ca_rate = model.reg_cell_key('hyd_rate')
    for r in model.reactions:
        r.irate = ca_rate
    for c in model.cells:
        if c.z > -free_h:
            c.set_attr(ca_rate, 0)

    # 多相相渗
    vs, kg, kw_rel = create_kr(srg=0.01, srw=0.4, ag=3.5, aw=4.5)
    i_gas = model.find_fludef('gas')[0]
    i_liq = model.find_fludef('liq')[0]
    model.set_kr(i_gas, vs, kg)
    model.set_kr(i_liq, vs, kw_rel)

    # 注入口
    fid = model.find_fludef('co2')
    cell_inj = model.get_nearest_cell([x_inj, y_inj, -depth_inj])
    flu_in = cell_inj.get_fluid(*fid).get_copy()
    flu_in.set_attr(index=model.reg_flu_key('temperature'),
                    value=co2_temp)

    try:  # 曲线注入
        vt, vq = mass_rate
        opers = [[t, str(q / flu_in.den)]
                 for t, q in zip(vt, vq) if t < years_inj * 365 * 24 * 3600]
        opers.append([years_inj * 365 * 24 * 3600, '0'])
    except Exception:
        vol_q = mass_rate / flu_in.den
        opers = [[0, str(vol_q)], [years_inj * 365 * 24 * 3600, '0']]

    model.add_injector(cell=cell_inj, value=0,
                       fluid_id=fid, flu=flu_in, opers=opers)

    return model


R_GAS = 8.314  # J/mol/K


def extract_reaction(filepath: str, target_species: List[str]) -> Dict:
    """
    从 ``aqueous.txt`` 中取出物种集合与 ``target_species`` 完全相同的反应条目。

    Args:
        filepath (str): ToughReact 的 ``aqueous.txt`` 路径。
        target_species (list[str]): 目标反应的物种名（比较时会去掉空格）。

    Returns:
        dict: ``{'title': 反应名, 'species': 物种名列表, 'stoichs': 化学计量数,
        'log10_k': 8 个温度点的 log₁₀K}``；找不到时返回 ``{}``。

    Notes:
        ``aqueous.txt`` 里每个反应块以标题行开始，随后是
        ``N species in reaction``、N 行「计量数 物种名」，再是 8 个 log₁₀K 值
        （温度 0/25/60/100/150/200/250/300 °C）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与文件格式说明。
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        title = lines[i].strip()
        i += 1
        while i < len(lines) and not lines[i].strip().endswith("species in reaction"):
            i += 1
        if i >= len(lines):
            break

        num = int(lines[i].split()[0])
        i += 1
        sp, st = [], []
        while len(sp) < num and i < len(lines):
            parts = lines[i].split()
            st.extend([float(parts[k]) for k in range(0, len(parts), 2)])
            sp.extend([parts[k + 1] for k in range(0, len(parts), 2)])
            i += 1

        # log₁₀K 行
        logk = []
        while len(logk) < 8 and i < len(lines):
            try:
                logk.extend([float(x) for x in lines[i].split()])
            except ValueError:
                break
            i += 1

        if set(map(str.strip, sp)) == set(map(str.strip, target_species)):
            return dict(title=title, species=sp, stoichs=st, log10_k=logk)
    return {}


def fit_kinetics(T: np.ndarray, log10_k: List[float]):
    """
    由 8 个温度节点的 log₁₀K 拟合 K(T)，并给出正向/逆向速率常数。

    ``ln K`` 对 ``1/T`` 做线性拟合（温度节点 273.15~573.15 K），再在给定的 ``T``
    上求值；正向速率常数用一组**示例** Arrhenius 参数（``A_f=1e6``、
    ``Ea_f=5e4`` J/mol），逆向速率常数取 ``k_r = k_f / K``。

    Args:
        T (np.ndarray): 求值温度，单位 **K**。
        log10_k (list[float]): 8 个温度节点上的 log₁₀K。

    Returns:
        tuple: ``(K_T, k_f, k_r)`` —— ``T`` 上的平衡常数、正向速率常数、
            逆向速率常数。

    Notes:
        ``k_f`` 的绝对大小只是示意，不用于定量标定（注释里已注明
        ``A_f`` / ``Ea_f`` 是占位值）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与「示例参数」的说明。
    """
    T_raw = np.array([273.15, 298.15, 333.15, 373.15,
                      423.15, 473.15, 523.15, 573.15])
    log10_k = np.clip(np.array(log10_k), -100, 100)
    K_raw = 10 ** log10_k
    a, b = np.polyfit(1 / T_raw, np.log(K_raw), 1)
    K_T = np.exp(a / T + b)  # K(T)

    # 任选常数级前向速率系数 (示例)
    A_f, Ea_f = 1e6, 5e4  # 单位对后续无影响，只用于示范
    k_f = A_f * np.exp(-Ea_f / (R_GAS * T))
    k_r = k_f / K_T
    return K_T, k_f, k_r


def load_mol_weights(path="reaction data/thermo_data.tdat") -> Dict[str, float]:
    """
    从 ``thermo_data.tdat`` 读取各物种的摩尔质量。

    Args:
        path (str, optional): tdat 文件路径，默认
            ``"reaction data/thermo_data.tdat"``（相对**当前工作目录**）。

    Returns:
        dict[str, float]: 物种名 → 摩尔质量（单位由文件给出，通常是 g/mol）；
            解析失败的行会被跳过。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与相对路径说明（此前无 docstring）。
    """
    wt = {}
    with open(path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    i = 0
    while i < len(lines):
        name = lines[i].split()[0]
        while i < len(lines) and 'mole wt.=' not in lines[i]:
            i += 1
        if i < len(lines):
            try:
                wt[name] = float(lines[i].split('mole wt.=')[-1].split()[0])
            except Exception:
                pass
        i += 1
    return wt


def build_components(species: List[str], stoichs: List[float],
                     thermo_path="reaction data/thermo_data.tdat"):
    """
    按化学计量数和摩尔质量，把反应组装成 ``alg`` 需要的 ``components`` 列表。

    权重按**质量**计：每项取 ``|计量数| * 摩尔质量``，再分别用左侧总和、
    右侧总和归一化，于是左侧权重之和为 -1、右侧为 +1（:class:`Reaction` 的约定）。
    查不到摩尔质量的物种按水的 18.0 处理。

    Args:
        species (list[str]): 物种名。
        stoichs (list[float]): 与 ``species`` 对应的化学计量数
            （反应物为负、产物为正）。
        thermo_path (str, optional): ``thermo_data.tdat`` 路径，默认
            ``"reaction data/thermo_data.tdat"``（相对当前工作目录）。

    Returns:
        list[dict]: 每项为 ``{'kind': 物种名, 'weight': 质量权重, 'fa_t': 0,
        'fa_c': 0}``；``fa_t`` / ``fa_c`` 固定 0，表示直接用属性 0。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与权重归一化说明
        （此前无 docstring）。
    """
    wts = load_mol_weights(thermo_path)
    abs_w = [abs(n) * wts.get(sp, 18.0)
             for sp, n in zip(species, stoichs)]
    tot_r = sum(w for w, n in zip(abs_w, stoichs) if n < 0)
    tot_p = sum(w for w, n in zip(abs_w, stoichs) if n > 0)
    comp = []
    for sp, n, w in zip(species, stoichs, abs_w):
        comp.append(dict(kind=sp,
                         weight=(-w / tot_r) if n < 0 else (w / tot_p),
                         fa_t=0, fa_c=0))
    return comp


def add_caco3_reaction(model: seepage.Seepage,
                       aqueous_path="reaction data/aqueous.txt",
                       thermo_path="reaction data/thermo_data.tdat",
                       target_species=("Ca++", "HCO3-", "H+")):
    """
    在已建好的模型里嵌入 CaCO₃ 的溶解/沉淀反应。

    Args:
        model (seepage.Seepage): 目标模型（通常由 :func:`create` 建好）。
        aqueous_path (str, optional): ``aqueous.txt`` 路径，默认
            ``"reaction data/aqueous.txt"``（相对当前工作目录）。
        thermo_path (str, optional): ``thermo_data.tdat`` 路径，默认
            ``"reaction data/thermo_data.tdat"``。
        target_species (tuple[str], optional): 目标反应的物种集合，默认
            ``("Ca++", "HCO3-", "H+")``。

    Returns:
        Reaction: 加入模型的反应对象（``model.add_reaction`` 的返回值）。

    Raises:
        RuntimeError: 数据库里找不到指定反应时抛出。

    Notes:
        * 用 ``alg.create_reaction``（**已弃用**）组装，再 ``model.add_reaction``；
        * ``temp=298.15`` K、``heat=2.73e5`` J/kg、``p2t=([0, 100e6], [0, 0])``
          都是示意值，实际使用应按反应焓与相平衡数据替换；
        * ``t2q`` / ``t2qr`` 分别用 :func:`fit_kinetics` 给出的 ``k_f`` / ``k_r``；
        * 与工厂函数（``endothermic`` 等）不同，``create_reaction`` 的 ``heat``
          **直接**写进内核的 ``dheat``、不取负 —— 这里的 ``+2.73e5`` 表示"放热"，
          单位 J/kg；
        * ``t2q`` / ``t2qr`` 的 x 轴是 ``T_dense``（**绝对温度** K），能这么写只因为
          ``p2t`` 恒为 0 K（内核 dT = T − 0）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises 与示意参数说明。

    Modified by DeepSeek, 2026-11-20: 补 ``heat`` 不取负（符号含义）与 t2q 用绝对温度的
        前提（p2t 恒 0）。
    """
    rxn = extract_reaction(aqueous_path, list(target_species))
    if not rxn:
        raise RuntimeError("未在数据库中找到指定反应！")

    T_dense = np.linspace(273.15, 523.15, 100)
    _, kf, kr = fit_kinetics(T_dense, rxn['log10_k'])
    comps = build_components(rxn['species'], rxn['stoichs'], thermo_path)

    reaction = alg.create_reaction(
        model,
        name="CaCO3_dissolution_precip",
        temp=298.15,
        heat=2.73e5,  # 示意焓变，可按需修改
        p2t=([0, 100e6], [0, 0]),
        t2q=(T_dense.tolist(), kf.tolist()),
        t2qr=(T_dense.tolist(), kr.tolist()),
        components=comps
    )
    model.add_reaction(reaction)
    print(f"✓ 反应 {reaction.name} 已成功注入模型")
    return reaction


def create_with_reaction(**kwds):
    """
    外部主接口：先 :func:`create` 建 CO₂ 注入模型，再尝试加入 CaCO₃ 反应。

    Args:
        **kwds: 原样传给 :func:`create` 的参数。

    Returns:
        Seepage: 建好的模型。即使 CaCO₃ 反应加入失败（例如工作目录下缺
        ``reaction data/aqueous.txt``），也仍然返回模型，只是会发一条
        ``UserWarning`` 说明原因。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与「失败也返回模型」的行为。
    """
    mdl = create(**kwds)  # 先建 CO₂-hydrate 模型
    try:
        add_caco3_reaction(mdl)
    except Exception as e:
        warn(f"CaCO₃ 反应未加入: {e}")
    return mdl


if __name__ == "__main__":
    # ------ 可在此处集中修改模型/反应参数 ------
    model = create_with_reaction(
        mass_rate=50.0 / (3600 * 24),  # kg/s
        years_inj=20,
        depth_inj=200.0,
        perm=1e-15,
    )

    # ------ 开始计算 ------
    seepage.solve(model, close_after_done=False, folder=None)
