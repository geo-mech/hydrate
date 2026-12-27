"""甲烷水合物动力学相变算子：局部反应子步（TOUGH+HYDRATE v1.5 相关式）。

适用范围与物理假设
------------------
- 数据对象为 ``Seepage`` 模型，要求前三种流体依次为气相（CH4）、液相（H2O，
  可含第 2 组分盐与第 2 组分溶解态 CH4）、固相（CH4·6H2O，可含第 2 组分冰），
  与 ``zmlx.scen.hydrate.create_kwargs`` 的默认布局一致。
- 本算子只推进**局部的动力学相变** ``CH4·6H2O <-> CH4(g) + 6 H2O(l)``：
  扩散/流动/传热/物性更新由调用方用 ``tfc.iterate()`` 或其它算子完成。
  调用前须用 ``disable_builtin_reaction(model)`` 静态关闭模型自带的水合物反应
  （把第一个反应的 ``irate`` 置 0），避免重复反应。典型用法::

      disable_builtin_reaction(model)
      op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
      result = op(model, dt)          # 每步在 tfc.iterate(model, dt, ...) 之后调用

- 速率逐项对应 TOUGH+HYDRATE v1.5
  ``T_Hydrate_Properties.f90::Kinetic_Dissociation_Rate``::

      Q_H = -K_intr * exp(-Ea/(R*T)) * Area_Factor * SArea * max(S_H,1e-6)^(2/3)
            * (P_eq(T, salt) * phi_eq - P * phi) * y_CH4      [kg/(m^3_bulk*s)]

  其中 ``K_intr = MW_hydrate * K0 / 1000``；``P_eq`` 为 T+H 的
  ``Hydrate_Equilibrium_Pressure`` 分段多项式，盐度按 ``TemperatureShift`` 平移
  温度参数（盐只进入平衡项，不进 Arrhenius）；``phi_eq/phi`` 为 Peng-Robinson
  （CH4，Tc=190.56 K，Pc=4.600155 MPa，ω=0.011）在 ``P_eq`` 与 ``P`` 处的逸度
  系数；``SArea = 3(1-phi)/R_g``、``R_g = sqrt(45*perm*(1-phi)^2/phi^3)``
  （Kozeny-Carman）；``y_CH4 = 1 - P_sat(T)/P``（IAPWS 区域 4 饱和蒸气压）；
  解离热 ``-33.72995*(13521 - 4.02*T)`` J/kg（吸热，负值）。
- 局部隐式：反应子步内把试探质量变化 ``dm`` 同时代入饱和度、温度（反应组分
  ``m*c`` 加权 + 反应热）、压力（线性化孔隙弹性 ``ΔP=ΔV/(k+G·dt)``）与盐度，
  再代回速率；逐格用带括号保护的割线/二分混合求出 ``Q·V_bulk·dt = dm`` 的根。
  这一步不是全隐式流固热耦合；流动对反应产物体积的反馈默认只通过孔隙压缩
  系数 ``k``（可选 ``flow_relief=True`` 加入线性化面导流 ``G``，默认关闭）。

输入参数（构造 ``HydrateKineticOperator``）
------------------------------------------
- ``K0`` 本征速率常数 [mol/(m^2*Pa*s)]，默认 3.6e4（T+H 输入）；
- ``Ea`` 活化能 [J/mol]，默认 8.1e4；
- ``area_factor`` T+H ``Area_Factor``，默认 1.0；
- ``phi`` 孔隙度、``perm`` 渗透率 [m^2]（用于 SArea 与 V_bulk=V_pore/phi），
  默认 0.30 / 2.96e-13；
- ``n_iter`` 每格最大迭代轮数（默认 24）；
- ``tol`` 接受判据的相对残差阈值（默认 1e-2；``accepted=False`` 时不修改状态）；
- ``phase_factor`` 相态分支面积系数（1.0=气液固三相 AGH 分支默认；0.6 用于
  T+H 的部分两相分支，可传标量或逐格数组）；
- ``mw_hydrate_g_per_mol`` 水合物摩尔质量 [g/mol]，缺省按 CH4·6H2O 计算；
- ``flow_relief``、``kr_sirA/kr_sirG/kr_n``：可选的反应步内线性化流动泄压与
  相渗参数；
- ``cells`` 参与单元的布尔掩码（None=全部；用于排除边界/非活动单元）。
- ``gas_f`` / ``liq_f`` / ``sol_f``：气相/液相/固相流体的序号或 ``FluDef`` 名称；缺省
  ``None`` 时按 ``FluDef.name`` 自动识别（``gas`` / ``liq`` / ``sol``），模型没有命名时
  回退到旧约定 ``0 / 1 / 2``。该参数接收序号（int）或名称（str），名称须在模型内唯一。
- ``water_c`` / ``salt_c`` / ``hydrate_c`` / ``ice_c``：液相与固相内的组分序号；
  缺省 ``None`` 时按组分名称自动识别（``h2o``/``inh``/``ch4_hydrate``/``h2o_ice``），
  没有名称时回退到旧约定（液相组分 0 为水、组分 1 为盐；固相组分 0 为水合物、
  组分 1 为冰）。``salt_c=False`` / ``ice_c=False`` 明确表示没有盐 / 冰。
  ⚠️ 显式给出液相（或固相）的任一索引时，其它未列出的组分**被忽略**（调用方负责）；
  否则启动校验遇到未支持组分（``ch4_in_liq``、``co2_hydrate`` 等）会抛 ``ValueError``，
  不再静默按盐 / 冰处理。

读取与写回的字段
----------------
- 读取：``Cell`` 的 ``v0``、``k``（孔隙弹性）和 ``temperature`` 属性；
  ``FluData`` 的 ``mass``、``den``、``specific_heat`` 与 ``temperature`` 属性
  （温度取各相自身温度，与内核 ``reaction_ty`` 的 ``m*c`` 加权一致）。
- 写回：仅改反应组分的质量（水合物 ``-dm``、气相 CH4 ``+MG·dm``、液相 H2O
  ``+(1-MG)·dm``，其中 ``MG=16/124``）与对应反应组分的 ``temperature``。
  不改盐、冰、岩石和排除格的温度。掩码外 dm 和 rate 均为零。
  不改 ``time``、``step``、``dt``、密度、粘度或导流系数；不写累计量。

失败与一致性
------------
- 输入不合法（``dt<=0``/非有限、温度超出 Pe 适用范围 <148.8 K 等）抛
  ``ValueError``；非有限残差或未收敛时返回 ``accepted=False``，不写回试算状态。
  此保证只覆盖本反应子步，调用者负责更早的流动和传热步骤。
- 首次调用时解析并校验模型结构（结果按模型缓存）：至少 3 种流体；气相必须是单一
  CH4 组分（多组分气相如含 CO2/水蒸气直接抛 ``ValueError``）；液相只支持 h2o 与
  NaCl 等效盐 ``inh``、固相只支持 ``ch4_hydrate`` 与冰 ``h2o_ice``，其余组分在自动
  识别时抛 ``ValueError``。换模型（``op(model2, dt)``）会重新解析。
- 每格独立求解，不跨单元耦合；分解量限制在 ``[-min(m_g/MG, m_w/(1-MG)), m_h]``
  内（端点处按反应物耗尽截断，不算未收敛）。
- 残差归一化 ``|f_end| / (|dm| + 1e-4*m_h)``：远场大库存、极小相对反应的单元
  也保持合理接受判据（见 ``__call__`` 注释）。

验证与已知限制
--------------
- 自包含验证脚本：``zmlx/demos/operators/test_hydrate_kinetic.py``（公式数值、
  独立 PR 实根计算的初始速率相对偏差 <2e-4，双向反应各组分质量误差 <1e-12 kg，
  显热和潜热残差 <1e-6 J，关闭速率、拒步与重试）。不覆盖全域流动和传热。
- 与 TOUGH+HYDRATE v1.5 随包算例的对照（``zmlx/verifications/tough_hydrate``，
  独立入口 ``run_kinetic.py``）：1Tk −5.77%（对加密到 ≤30 s 的 T+H 参考 −1.00%）、
  1Pk −2.36%（对加密参考 −0.18%）、1TbSk −1.00%、1TbSk2 −0.89%、VBk −0.75%。
- 已知限制：T+H 在无游离气单元走 ``Phases2_AqH_Kin`` 分支（以溶解态 CH4 分压
  ``Psat+P_CH4`` 驱动），本算子对所有格统一用游离气分支（``Phases3_AGH_Kin``）；
  本目录基础模型未含溶解态 CH4 时，早期溶解阶段（1Tk 约 0.12 kg CH4）未复现。
  相态面积系数 0.6 的分支可用 ``phase_factor`` 传入。
- 液相含溶解态 CH4（``has_ch4_in_liq``）时，旧版实现会把该组分误当盐度代入
  NaCl 温降；现改为自动识别时抛 ``ValueError``（显式 ``water_c``/``salt_c`` 可绕过，
  但该组分的体积与热容仍未计入）。

Created by DeepSeek, 2026-12-26（原名 ``THKineticOperator``，自
``zmlx/verifications/tough_hydrate/z_kinetic.py`` 迁入并按本目录约定整理；
该验证目录 2026-12-26 晚由 ``tools/verification/tough_hydrate`` 迁入）
Modified by Codex, 2026-12-27: 校验反应参数、先判断收敛再写回，隔离掩码与非反应组分。
"""
import math
from dataclasses import dataclass

import numpy as np

from zmlx import tfc

MG = 16.0 / 124.0  # CH4 mass fraction in CH4·6H2O used by zmlx default ch4_hydrate reaction

# T+H v1.5 ``T_Hydrate_Properties.f90`` 的 ``Hydrate_Equilibrium_Pressure``
# 分段多项式系数（Pe 单位 Pa，T 单位 K；见 ``pe_vec``）。与原 T+H 源码一致，
# 独立于 zmlx 默认 ch4_hydrate 查表曲线（两者在 0~12 C 差 2~3%）。
_A = [-1.94138504464560e5, 3.31018213397926e3, -2.25540264493806e1,
      7.67559117787059e-2, -1.30465829788791e-4, 8.86065316687571e-8]
_B = [-4.38921173434628e1, 7.76302133739303e-1, -7.27291427030502e-3,
      3.85413985900724e-5, -1.03669656828834e-7, 1.09882180475307e-10]
_C = [9.652117566301735e-1, 5.563942679876470e-2, 2.934835672207024e-2,
      7.696735279663661e-3, -6.147609081030884e-3, -1.931115655395969e-3,
      6.350841470341581e-4, 1.682282887657391e-4]  # zmlx 默认 ch4_hydrate 的组分权重（与实际反应对象保持一致）

# ---- T+H Kinetic_Dissociation_Rate / PR / H2O 公式常数 -------------------
_R_ARR = 8.314          # Kinetic_Dissociation_Rate 中硬编码的 8.314
_R_PR = 8.314           # T_RealGas_Properties.f90: Rgas = 8.314d3 J/(kmol K)
_TC_CH4 = 190.56
_PC_CH4 = 4.600155e6
_OM_CH4 = 0.011
_MW_CH4 = 0.016043
_MW_H2O = 0.018015268
_MW_HYD = _MW_CH4 + 6.0 * _MW_H2O          # T+H: CH4 + 6 H2O, kg/mol
# 自动识别用的流体/组分名称（大小写不敏感）
_SALT_NAMES = frozenset(('inh', 'nacl', 'salt'))
_WATER_NAMES = frozenset(('h2o', 'water'))
_HYDRATE_NAMES = frozenset(('ch4_hydrate',))
_ICE_NAMES = frozenset(('h2o_ice',))
_REACTION_COMPONENT_NAMES = frozenset(('ch4',))
_NH4 = np.array([
    1.1670521452767e3, -7.2421316703206e5,
    -1.7073846940092e1, 1.2020824702470e4,
    -3.2325550322333e6, 1.4915108613530e1,
    -4.8232657361591e3, 4.0511340542057e5,
    -2.3855557567849e-1, 6.5017534844798e2,
])


def _poly(c, x):
    v = 0.0
    for a in reversed(c):
        v = v * x + a
    return v


def pe_vec(t_k):
    """T+H 相平衡压力 Pe(T) [Pa]，支持 numpy 数组，规则同 z_th.pe_th。"""
    t = np.asarray(t_k, dtype=float)
    if np.any(t < 148.8):
        raise ValueError('T 超出 T+H Pe 适用范围（<148.8 K）')
    # 高、中、低各段的变量保护
    tc = np.clip(t, 200.0, 330.0)

    # 逐段多项式（向量化 Horner）
    def poly_arr(c, x):
        v = np.zeros_like(x, dtype=float)
        for coef in reversed(c):
            v = v * x + coef
        return v

    # 单一温区快路径：只算该段多项式（结果与完整分段组合逐元素相同）
    t_lo = float(np.min(t))
    t_hi = float(np.max(t))
    if t_lo > 325.4:
        return np.full(np.shape(t), 1.0e10, dtype=float)
    if t_lo > 275.0 and t_hi <= 325.4:
        return 1.0e6 * np.exp(np.clip(poly_arr(_A, tc), -650.0, 650.0))
    if t_lo > 272.0 and t_hi <= 274.5:
        return 1.0e6 * np.exp(np.clip(poly_arr(_C, tc - 273.15), -650.0, 650.0))
    if t_hi <= 271.5:
        return 1.0e6 * np.exp(np.clip(poly_arr(_B, tc), -650.0, 650.0))

    hi = t > 325.4
    mid_a = (t > 275.0) & (~hi)
    mid_ac = (t > 274.5) & (t <= 275.0)
    mid_c = (t > 272.0) & (t <= 274.5)
    mid_bc = (t > 271.5) & (t <= 272.0)
    lo = (t <= 271.5) & (t >= 148.8)
    pa = poly_arr(_A, tc)
    pb = poly_arr(_B, tc)
    pc = poly_arr(_C, tc - 273.15)
    fa = 1.0e6 * np.exp(np.clip(pa, -650.0, 650.0))
    fb = 1.0e6 * np.exp(np.clip(pb, -650.0, 650.0))
    fc = 1.0e6 * np.exp(np.clip(pc, -650.0, 650.0))
    # 275 附近用两段线性混合（与 z_th 一致）
    out = np.where(hi, 1.0e10,
          np.where(mid_a, fa,
          np.where(mid_ac, fa + 2.0 * (275.0 - tc) * (fc - fa),
          np.where(mid_c, fc,
          np.where(mid_bc, fc + 2.0 * (272.0 - tc) * (fb - fc),
                   fb)))))
    return out


def salt_shift_mass(x_mass):
    """液相盐质量分数 -> T+H 的 TemperatureShift [K]（正数，加在 Pe 的温度参数上）。

    与 ``z_1TbS.salt_shift`` 及 T_Hydrate_EOS.f90 的
    ``Max_TShift * ln(1-Xmol)/ln(1-Y_atMax+1e-10)`` 一致（Max_TShift=5 K,
    Y_atMax=0.01, MW_NaCl=58.448, MW_H2O=18.01528）。
    """
    x = np.clip(np.asarray(x_mass, dtype=float), 0.0, 0.999)
    a = x / 58.448
    b = (1.0 - x) / 18.01528
    y = a / np.maximum(a + b, 1.0e-30)
    return 5.0 * np.log1p(-y) / np.log(0.99 + 1.0e-10)


def psat_vec(t_k):
    """IAPWS 区域 4 的水饱和蒸气压 [Pa]（T>=273.15 K；低于 273.15 夹到熔点）。"""
    t = np.maximum(np.asarray(t_k, dtype=float), 273.15)
    n = _NH4
    theta = t + n[8] / (t - n[9])
    a = (theta + n[0]) * theta + n[1]
    b = (n[2] * theta + n[3]) * theta + n[4]
    c = (n[5] * theta + n[6]) * theta + n[7]
    ratio = 2.0 * c / (-b + np.sqrt(np.maximum(b * b - 4.0 * a * c, 0.0)))
    return 1.0e6 * ratio ** 4


def pr_z_phi(p, t):
    """Peng-Robinson（纯 CH4）压缩因子与逸度系数，向量化。

    与 T+H ``Gas_Compressibility`` / ``Gas_Fugacity`` 的 PR 分支同式
    （Tc=190.56 K, Pc=4.600155 MPa, Omega=0.011）。273~320 K 下 CH4 为超临界
    单根，用从 Z=1 出发的 Newton 即可收敛到气相根。
    """
    p = np.asarray(p, dtype=float)
    t = np.asarray(t, dtype=float)
    tr = t / _TC_CH4
    kap = 3.7464e-1 + 1.54226 * _OM_CH4 - 2.6992e-1 * _OM_CH4 ** 2
    alpha = (1.0 + kap * (1.0 - np.sqrt(tr))) ** 2
    a = 4.5724e-1 * alpha * _R_PR ** 2 * _TC_CH4 ** 2 / _PC_CH4
    b = 7.78e-2 * _R_PR * _TC_CH4 / _PC_CH4
    rt = _R_PR * t
    A = a * p / (rt * rt)
    B = b * p / rt
    # Z^3 -(1-B)Z^2 +(A-3B^2-2B)Z -(AB-B^2-B^3)=0
    c2 = -(1.0 - B)
    c1 = A - 3.0 * B * B - 2.0 * B
    c0 = -(A * B - B * B - B ** 3)
    Z = np.ones_like(p)
    # 273~330 K 下为超临界单根，从 1 出发 6 次 Newton 已到机器精度（实测 1e-16）
    for _ in range(6):
        f = ((Z + c2) * Z + c1) * Z + c0
        df = (3.0 * Z + 2.0 * c2) * Z + c1
        Z = np.maximum(Z - f / np.where(np.abs(df) > 1e-20, df, 1e-20),
                       B + 1.0e-12)
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        lnphi = (Z - 1.0 - np.log(Z - B)
                 - A / (B * np.sqrt(8.0))
                 * np.log((Z + 2.414 * B) / (Z - 0.414 * B)))
    return Z, np.exp(np.clip(lnphi, -600.0, 600.0))


def _s_area(phi, perm):
    """T+H 的介质比表面积 PoMed%SArea [m^2/m^3]（Kozeny-Carman 颗粒半径）。"""
    phi = float(phi)
    perm = float(perm)
    if phi <= 1.0e-6 or perm <= 0.0:
        return 0.0
    rg = math.sqrt(45.0 * perm * (1.0 - phi) ** 2 / (phi ** 3))
    return 3.0 * (1.0 - phi) / rg


@dataclass(frozen=True)
class HydrateKineticResult:
    """一次动力学子步调用的结果。"""
    accepted: bool
    dt: float
    dm: np.ndarray            # 每格水合物质量变化（分解为正）[kg]
    rate: np.ndarray          # 步初/末收敛点的体积分解速率（分解为正）[kg/(m^3_bulk*s)]
    iterations: int = 0
    max_residual: float = 0.0


class HydrateKineticOperator:
    """TOUGH+HYDRATE 动力学专用算子（逐格隐式二分）。

    Args:
        K0: 本征速率常数 [mol/(m^2*Pa*s)]，T+H 输入默认 3.6e4。
        Ea: 活化能 [J/mol]，默认 8.1e4。
        area_factor: T+H 的 Area_Factor，默认 1.0。
        phi: 介质孔隙度（用于 SArea 与 V_bulk=V_pore/phi），默认 0.30。
        perm: 介质渗透率 [m^2]（用于 Kozeny-Carman R_g），默认 2.96e-13。
        n_iter: 每格割线与二分迭代的最大轮数，默认 24。
        tol: 残余相对容差（用于判断 accepted），默认 1e-2（仅作溢出保护；正常收敛远小于此）。
        phase_factor: 相态分支面积系数；1.0 为三相 AGH 分支（默认），
            其他分支（T+H 的 Phases2_AqG_Kin 等）为 0.6，可按需传标量/数组。
        cells: 参与单元的布尔掩码（None=全部）。
        gas_f/liq_f/sol_f: 气相/液相/固相流体的序号或 FluDef 名称；None=按名称识别
            （gas/liq/sol），无名称的模型回退到 0/1/2。
        water_c/salt_c/hydrate_c/ice_c: 组分序号或名称；None=按名称识别
            （h2o/inh/ch4_hydrate/h2o_ice），False=明确无该组分（盐/冰）。
            显式给出液相或固相的任一索引时，其它未列出的组分被忽略。
    """

    def __init__(self, *, K0=3.6e4, Ea=8.1e4, area_factor=1.0,
                 phi=0.30, perm=2.96e-13, n_iter=24, tol=1.0e-2,
                 phase_factor=1.0, mw_hydrate_g_per_mol=None,
                 flow_relief=False, kr_sirA=0.12, kr_sirG=0.02, kr_n=3.0,
                 cells=None,
                 gas_f=None, liq_f=None, sol_f=None,
                 water_c=None, salt_c=None, hydrate_c=None, ice_c=None):
        """配置反应参数。

        Modified by Codex, 2026-12-27: 拒绝非法步数、非有限系数和非物理参数。
        """
        self.K0 = float(K0)
        self.Ea = float(Ea)
        self.area_factor = float(area_factor)
        self.phi = float(phi)
        self.perm = float(perm)
        self.n_iter = int(n_iter)
        self.tol = float(tol)
        if (self.n_iter < 1 or self.n_iter != n_iter or isinstance(n_iter, bool)
                or not all(math.isfinite(x) and x >= 0 for x in
                           (self.K0, self.Ea, self.area_factor, self.tol))
                or not 0 < self.phi < 1 or not math.isfinite(self.perm) or self.perm <= 0):
            raise ValueError('动力学参数非法，请检查迭代次数、系数、孔隙度和渗透率')
        self.phase_factor = phase_factor
        # 可选的反应步内线性化流动泄压：ΔP = ΔV/(k + G·dt)，G 为单元到邻格的有效导流，
        # 对应全隐式耦合里流动对反应产物体积的响应（T+H 同一步内联动）。默认关闭：
        # 实测它让 1Tk 早期更贴近加密参考（1590 s 0.762→0.861 kg），但在低渗 1Pk
        # 中 dt>10 s 会与后续流动步形成周期-2 振荡，需要比默认更小的步长。
        # 关闭时退化为只按压缩系数 k 的存储反馈。
        self.flow_relief = bool(flow_relief)
        # 流体/组分索引（None=自动识别；False=明确无该组分）；解析结果见 _resolve
        # ⚠️ 模型结构（流体数、气相单组分、未支持组分等）在首次调用 op(model, dt)
        # 时由 _resolve 校验，不满足抛 ValueError；解析结果按模型缓存。
        self.gas_f = self._check_index_arg('gas_f', gas_f)
        self.liq_f = self._check_index_arg('liq_f', liq_f)
        self.sol_f = self._check_index_arg('sol_f', sol_f)
        self.water_c = self._check_index_arg('water_c', water_c)
        self.salt_c = self._check_index_arg('salt_c', salt_c)
        self.hydrate_c = self._check_index_arg('hydrate_c', hydrate_c)
        self.ice_c = self._check_index_arg('ice_c', ice_c)
        self._idx_model = None      # 解析结果按模型缓存（换模型自动重新解析）
        self._idx = None
        self._topo = None           # _conductance 的面-单元邻接缓存
        # 可参与反应的单元掩码（None = 全部）；用于排除 T+H 的 inactive 边界单元
        self.cells = None if cells is None else np.asarray(cells, dtype=bool)
        self.kr_sirA = float(kr_sirA)
        self.kr_sirG = float(kr_sirG)
        self.kr_n = float(kr_n)
        mw = (_MW_HYD * 1000.0) if mw_hydrate_g_per_mol is None else float(mw_hydrate_g_per_mol)
        if (not math.isfinite(mw) or mw <= 0 or not 0 <= self.kr_sirA < 1
                or not 0 <= self.kr_sirG < 1 or not math.isfinite(self.kr_n) or self.kr_n <= 0):
            raise ValueError('水合物摩尔质量或相对渗透率参数非法')
        # T+H: IntrinsicRateConstant = MW_Hydrate[g/mol] * K0 / 1000
        self.k_intr = mw * self.K0 / 1000.0
        self.s_area = _s_area(self.phi, self.perm)

    def _conductance(self, model, d, idx, v_g, v_w, dt):
        """单元到邻格的有效流量导流 G [m^3/(Pa·s)]（流动项线性化用）。

        与内核 ``flow_properties.h`` 同式：面导流 = ``face.cond`` ×
        (kr_g/μ_g + kr_w/μ_w)，相渗为 T+H RPCAP 9 式，上游取本单元。
        面-单元邻接按模型缓存（网格拓扑不变），其余量用 ``tfc.as_numpy`` 批量读。
        """
        n = model.cell_number
        nf = model.face_number
        cache = self._topo
        if cache is None or cache[0] is not model or len(cache[1]) != nf:
            i0 = np.empty(nf, dtype=np.int64)
            i1 = np.empty(nf, dtype=np.int64)
            for k in range(nf):
                c0, c1 = model.get_face(k).cells
                i0[k] = c0.index
                i1[k] = c1.index
            cache = (model, i0, i1)
            self._topo = cache
        _, i0, i1 = cache
        vfree = np.maximum(v_g + v_w, 1.0e-30)
        s_w = np.clip(v_w / vfree, 0.0, 1.0)
        s_g = 1.0 - s_w
        kw = np.clip((s_w - self.kr_sirA) / (1.0 - self.kr_sirA), 0.0, 1.0) ** self.kr_n
        kg = np.clip((s_g - self.kr_sirG) / (1.0 - self.kr_sirA), 0.0, 1.0) ** self.kr_n
        mu_w = np.maximum(d.fluids(idx['liq']).vis, 1.0e-12)
        mu_g = np.maximum(d.fluids(idx['gas']).vis, 1.0e-12)
        mob = kw / mu_w + kg / mu_g
        cond = np.asarray(d.faces.cond, dtype=float)
        g = np.zeros(n)
        np.add.at(g, i0, cond * mob[i0])
        np.add.at(g, i1, cond * mob[i1])
        return g

    # ------------------------------------------------------------------
    @staticmethod
    def _check_index_arg(name, value):
        """构造参数检查：索引参数只接受 int / 非空名称 / None / False（禁用）."""
        if value is None or isinstance(value, str) or isinstance(value, (int, np.integer)):
            if isinstance(value, bool) and value is True:
                raise ValueError(f'{name} 不能为 True；索引请传 int，禁用请传 False，自动请传 None')
            return value
        if isinstance(value, bool) and value is False:
            return value
        raise ValueError(f'{name} 应为序号（int）、名称（str）、None（自动）或 False（禁用），收到 {value!r}')

    @staticmethod
    def _fludef_names(model):
        """返回 ``[(fluid_name, [comp_name, ...]), ...]``；读不到名字时对应项为 None."""
        try:
            n = int(model.fludef_number)
        except Exception:  # noqa: BLE001 - 无该属性的模型按未命名处理
            return None
        out = []
        for i in range(n):
            try:
                f = model.get_fludef(i)
            except Exception:  # noqa: BLE001
                f = None
            if f is None:
                out.append((None, None))
                continue
            try:
                cns = []
                for j in range(int(f.component_number)):
                    c = f.get_component(j)
                    nm = None if c is None else (getattr(c, 'name', '') or None)
                    cns.append(nm)
                name = getattr(f, 'name', '') or None
                out.append((name, cns))
            except Exception:  # noqa: BLE001
                out.append((None, None))
        return out

    @staticmethod
    def _check_comp(name, value, ncomp):
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)):
            raise ValueError(f'{name} 应是组分序号（int）')
        idx = int(value)
        if not 0 <= idx < ncomp:
            raise ValueError(f'{name}={idx} 超出范围 [0, {ncomp})')
        return idx

    @staticmethod
    def _hits(cnames, names):
        """名称命中序号列表（大小写不敏感）."""
        if not cnames:
            return []
        return [j for j, nm in enumerate(cnames)
                if nm is not None and nm.strip().lower() in names]

    def _resolve(self, model):
        """解析流体/组分索引（显式参数 > 名称 > 旧约定）并校验模型结构。

        Modified by Codex, 2026-12-27: 拒绝水与盐、水合物与冰重复计量同一组分。
        """
        cell = model.get_cell(0)
        nflu = int(cell.fluid_number)
        if nflu < 3:
            raise ValueError(
                'HydrateKineticOperator 需要气相/液相/固相三种流体；'
                f'cell 0 只有 {nflu} 种')
        fd = self._fludef_names(model)
        named = (fd is not None and len(fd) >= nflu
                 and all(fd[i][0] for i in range(nflu)))

        def resolve_fluid(role, fname, explicit, legacy):
            hits = ([i for i in range(nflu)
                     if fd[i][0].strip().lower() == fname] if named else [])
            if isinstance(explicit, str):
                hits = [i for i in range(nflu)
                        if fd is not None and i < len(fd) and fd[i][0]
                        and fd[i][0].strip().lower() == explicit.strip().lower()]
                if len(hits) != 1:
                    raise ValueError(f'{role}_f={explicit!r} 未唯一匹配到流体名称')
                return hits[0]
            if explicit is not None:
                idx = int(explicit)
                if not 0 <= idx < nflu:
                    raise ValueError(f'{role}_f={idx} 超出范围 [0, {nflu})')
                return idx
            if named:
                if len(hits) == 1:
                    return hits[0]
                if len(hits) > 1:
                    raise ValueError(
                        f'流体名称 {fname!r} 不唯一（{hits}）；请显式指定 {role}_f')
                # 命名模型但缺该角色 → 用旧约定位置，随后由组分校验把关
            return legacy

        gas = resolve_fluid('gas', 'gas', self.gas_f, 0)
        liq = resolve_fluid('liq', 'liq', self.liq_f, 1)
        sol = resolve_fluid('solid', 'sol', self.sol_f, 2)
        if len({gas, liq, sol}) != 3:
            raise ValueError(
                f'气相/液相/固相索引重复：gas={gas}, liq={liq}, solid={sol}')

        def comp_names(i):
            if fd is not None and i < len(fd) and fd[i][1] is not None:
                cn = list(fd[i][1])
                if any(x is not None for x in cn):
                    return cn
            return None        # 完全没有组分名 → 按旧约定

        def ncomp(i):
            cn = comp_names(i)
            if cn is not None:
                return len(cn)
            f = cell.get_fluid(i)
            return int(f.component_number) if f is not None else 0

        # 气相：必须单一 CH4 组分（算子只按纯 CH4 处理 PR/Pe/质量）
        gas_n = ncomp(gas)
        gnames = comp_names(gas)
        if gas_n != 1:
            raise ValueError(
                f'气相必须是单一 CH4 组分；当前有 {gas_n} 个组分（{gnames}）。'
                '含 CO2 / 水蒸气等多组分气相不受支持')
        if gnames is not None and gnames[0] is not None \
                and gnames[0].strip().lower() not in _REACTION_COMPONENT_NAMES:
            raise ValueError(
                f'气相组分名为 {gnames[0]!r}；本算子只支持 CH4')

        # 液相：water / salt
        liq_n = ncomp(liq)
        lnames = comp_names(liq)
        explicit_liq = self.water_c is not None or self.salt_c is not None
        if isinstance(self.water_c, str):
            hits = self._hits(lnames, {self.water_c.strip().lower()})
            if len(hits) != 1:
                raise ValueError(f'water_c={self.water_c!r} 未唯一匹配液相组分 {lnames}')
            water_c = hits[0]
        elif self.water_c is not None:
            water_c = self._check_comp('water_c', self.water_c, liq_n)
        elif lnames is not None:
            hits = self._hits(lnames, _WATER_NAMES)
            if len(hits) == 1:
                water_c = hits[0]
            elif len(hits) > 1:
                raise ValueError(f'液相水组分不唯一（{lnames}）；请显式指定 water_c')
            else:
                raise ValueError(
                    f'液相未找到 h2o 组分（名称 {lnames}）；请显式指定 water_c')
        else:
            water_c = 0
        if self.salt_c is False:
            salt_c = None
        elif self.salt_c is True:
            raise ValueError('salt_c 应传组分序号、None（自动）或 False（明确无盐）')
        elif isinstance(self.salt_c, str):
            hits = self._hits(lnames, {self.salt_c.strip().lower()})
            if len(hits) != 1:
                raise ValueError(f'salt_c={self.salt_c!r} 未唯一匹配液相组分 {lnames}')
            salt_c = hits[0]
        elif self.salt_c is not None:
            salt_c = self._check_comp('salt_c', self.salt_c, liq_n)
        elif lnames is not None:
            hits = self._hits(lnames, _SALT_NAMES)
            if len(hits) > 1:
                raise ValueError(f'液相盐组分不唯一（{lnames}）；请显式指定 salt_c')
            salt_c = hits[0] if hits else None
        else:
            salt_c = 1 if liq_n >= 2 else None
        allowed_liq = {water_c} | ({salt_c} if salt_c is not None else set())
        extra_liq = [j for j in range(liq_n) if j not in allowed_liq]
        if extra_liq and not explicit_liq:
            desc = [lnames[j] if (lnames and j < len(lnames)) else j for j in extra_liq]
            raise ValueError(
                f'液相含未支持组分 {desc}（只支持 h2o 与 NaCl 等效盐 inh）。'
                '若要忽略这些组分按现有近似运行，请显式指定 water_c / salt_c')

        # 固相：hydrate / ice
        sol_n = ncomp(sol)
        snames = comp_names(sol)
        explicit_sol = self.hydrate_c is not None or self.ice_c is not None
        if isinstance(self.hydrate_c, str):
            hits = self._hits(snames, {self.hydrate_c.strip().lower()})
            if len(hits) != 1:
                raise ValueError(f'hydrate_c={self.hydrate_c!r} 未唯一匹配固相组分 {snames}')
            hydrate_c = hits[0]
        elif self.hydrate_c is not None:
            hydrate_c = self._check_comp('hydrate_c', self.hydrate_c, sol_n)
        elif snames is not None:
            hits = self._hits(snames, _HYDRATE_NAMES)
            if len(hits) == 1:
                hydrate_c = hits[0]
            elif len(hits) > 1:
                raise ValueError(f'固相水合物组分不唯一（{snames}）；请显式指定 hydrate_c')
            else:
                raise ValueError(
                    f'固相未找到 ch4_hydrate 组分（名称 {snames}）；请显式指定 hydrate_c')
        else:
            hydrate_c = 0
        if self.ice_c is False:
            ice_c = None
        elif self.ice_c is True:
            raise ValueError('ice_c 应传组分序号、None（自动）或 False（明确无冰）')
        elif isinstance(self.ice_c, str):
            hits = self._hits(snames, {self.ice_c.strip().lower()})
            if len(hits) != 1:
                raise ValueError(f'ice_c={self.ice_c!r} 未唯一匹配固相组分 {snames}')
            ice_c = hits[0]
        elif self.ice_c is not None:
            ice_c = self._check_comp('ice_c', self.ice_c, sol_n)
        elif snames is not None:
            hits = self._hits(snames, _ICE_NAMES)
            if len(hits) > 1:
                raise ValueError(f'固相冰组分不唯一（{snames}）；请显式指定 ice_c')
            ice_c = hits[0] if hits else None
        else:
            ice_c = 1 if sol_n >= 2 else None
        allowed_sol = {hydrate_c} | ({ice_c} if ice_c is not None else set())
        extra_sol = [j for j in range(sol_n) if j not in allowed_sol]
        if extra_sol and not explicit_sol:
            desc = [snames[j] if (snames and j < len(snames)) else j for j in extra_sol]
            raise ValueError(
                f'固相含未支持组分 {desc}（只支持 ch4_hydrate 与冰 h2o_ice）。'
                '若要忽略这些组分按现有近似运行，请显式指定 hydrate_c / ice_c')

        if water_c == salt_c or hydrate_c == ice_c:
            raise ValueError('水和盐、水合物和冰分别需要不同的组分索引')
        return dict(
            gas=gas, liq=liq, solid=sol, liq_n=liq_n, solid_n=sol_n,
            water_c=water_c, salt_c=salt_c, hydrate_c=hydrate_c, ice_c=ice_c,
            tid=model.get_cell_key('temperature'),
            ft=model.get_flu_key('temperature'),
            fc=model.get_flu_key('specific_heat'),
            t0=float(getattr(model.get_reaction(0), 'temp', 273.15)))

    def _components(self, model):
        """兼容旧名：解析当前模型的流体/组分索引（不缓存）."""
        return self._resolve(model)

    def _fluid_mass(self, d, fid, comp, ncomp):
        if ncomp > 1 or comp > 0:
            return d.fluids(fid, comp).mass
        return d.fluids(fid).mass

    def _fluid_attr(self, d, fid, comp, ncomp, attr):
        if ncomp > 1 or comp > 0:
            return d.fluids(fid, comp).get(attr)
        return d.fluids(fid).get(attr)

    def _state(self, model, d, idx):
        """读取当前状态数组（全部 numpy，长度 = cell_number）。"""
        n = model.cell_number
        tid, ft, fc, T0 = idx['tid'], idx['ft'], idx['fc'], idx['t0']
        gas_f, liq_f, sol_f = idx['gas'], idx['liq'], idx['solid']
        liq_n, sol_n = idx['liq_n'], idx['solid_n']
        water_c, salt_c = idx['water_c'], idx['salt_c']
        hydrate_c, ice_c = idx['hydrate_c'], idx['ice_c']

        m_g = d.fluids(gas_f).mass
        m_h = self._fluid_mass(d, sol_f, hydrate_c, sol_n)
        if liq_n > 1:
            m_w = d.fluids(liq_f, water_c).mass
            m_salt = d.fluids(liq_f, salt_c).mass if salt_c is not None else np.zeros(n)
        else:
            m_w = d.fluids(liq_f).mass
            m_salt = np.zeros(n)
        # 冰（固相组分 ice_c）在动力学算例中不存在；仍按体积保留
        if ice_c is not None and sol_n > 1:
            v_ice = (d.fluids(sol_f, ice_c).mass
                     / np.maximum(d.fluids(sol_f, ice_c).den, 1.0))
        else:
            v_ice = np.zeros(n)

        # 冻结的密度（内核 reaction 步内只改质量、不改密度）
        rho_g = np.maximum(d.fluids(gas_f).den, 1.0e-12)
        rho_l = np.maximum(d.fluids(liq_f).den, 1.0)
        rho_h = np.maximum(d.fluids(sol_f, hydrate_c).den, 1.0)

        # 与内核 reaction_ty 一致：反应温度取反应组分的 m*c 加权温度（流体属性），
        # 不是 Cell 的岩石温度；反应只改流体温度，岩石由下一步 exchange_heat 交换。
        T_h = self._fluid_attr(d, sol_f, hydrate_c, sol_n, ft)
        T_g = d.fluids(gas_f).get(ft)
        T_w = self._fluid_attr(d, liq_f, water_c, liq_n, ft)
        c_h = self._fluid_attr(d, sol_f, hydrate_c, sol_n, fc)
        c_g = d.fluids(gas_f).get(fc)
        c_w = self._fluid_attr(d, liq_f, water_c, liq_n, fc)
        mct0 = (m_h * c_h * (T_h - T0) + m_g * c_g * (T_g - T0)
                + m_w * c_w * (T_w - T0))

        v0 = np.asarray(d.cells.v0, dtype=float)
        k = np.asarray(d.cells.k, dtype=float)
        return dict(tid=tid, ft=ft, fc=fc, n=n, m_g=m_g, m_w=m_w, m_h=m_h,
                    m_salt=m_salt, v_ice=v_ice, rho_g=rho_g, rho_l=rho_l,
                    rho_h=rho_h, mct0=mct0, c_h=c_h, c_g=c_g, c_w=c_w,
                    v0=v0, k=k, t0=T0)

    # ------------------------------------------------------------------
    def __call__(self, model, dt):
        """计算局部反应，只有全体参与单元通过检查后才写回。

        Modified by Codex, 2026-12-27: 校验掩码、面积和残差，零速率直接跳过，
        保留零根，收敛后只修改参与单元的反应组分。
        """
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError('dt 必须是正的有限秒数')
        if self._idx is not None and self._idx_model is model:
            idx = self._idx
        else:
            idx = self._resolve(model)
            self._idx_model = model
            self._idx = idx
        d = tfc.as_numpy(model)
        s = self._state(model, d, idx)
        n = s['n']
        m_g, m_w, m_h, m_salt = s['m_g'], s['m_w'], s['m_h'], s['m_salt']
        rho_g, rho_l, rho_h = s['rho_g'], s['rho_l'], s['rho_h']
        v_ice, v0, k = s['v_ice'], s['v0'], s['k']
        c_h, c_g, c_w, t0 = s['c_h'], s['c_g'], s['c_w'], s['t0']
        mct0 = s['mct0']
        tid, ft = s['tid'], s['ft']
        phi = self.phi

        # 参与求解的单元：含水合物（分解）或同时有气、水（可能生成）的单元；
        # cells 掩码可排除边界大单元等。T+H 动力学在 SH→0 时仍保留 1e-6 的
        # 面积下限以便成核，这里同样允许 m_h=0 的单元走生成方向。
        active = (m_h > 1.0e-12) | ((m_g > 1.0e-12) & (m_w > 1.0e-12))
        if self.cells is not None:
            if self.cells.shape != (n,):
                raise ValueError('cells 必须是与单元数一致的一维掩码')
            active = active & self.cells
        fp = np.asarray(self.phase_factor, dtype=float)
        if fp.shape not in ((), (n,)) or not np.isfinite(fp).all() or np.any(fp < 0):
            raise ValueError('phase_factor 须为有限非负标量或每个单元一个值')
        active &= (fp > 0) & (self.k_intr > 0) & (self.area_factor > 0) & (self.s_area > 0)
        if not np.any(active):
            zeros = np.zeros(n)
            return HydrateKineticResult(True, dt, zeros, zeros)

        # 可反应范围（与内核 get_dm_range 相同：组分权重 水合物 -1、气 +MG、水 +(1-MG)）
        mg_w = MG
        mw_w = 1.0 - MG
        dm_max = m_h.copy()
        dm_min = -np.minimum(m_g / mg_w, m_w / mw_w)
        dm_min = np.minimum(dm_min, 0.0)

        # 步初反应温度（m*c 加权，与内核 get_rate 相同）
        mc0 = m_h * c_h + m_g * c_g + m_w * c_w
        T_mix0 = t0 + mct0 / np.maximum(mc0, 1.0e-30)
        # 每格步初反应热（T+H: 33.72995*(13521-4.02*T_K) 分解吸热，取负）
        dheat = -33.72995 * (13521.0 - 4.02 * np.asarray(T_mix0, dtype=float))
        area_coef = self.area_factor * self.s_area * fp

        # 步初体积与压力：ΔP = (V − V0)/(k + G·dt)（线性化流动泄压）。
        v_g0 = m_g / rho_g
        v_w0 = (m_w + m_salt) / rho_l
        v_tot0 = v_g0 + v_w0 + m_h / rho_h + v_ice
        p0 = np.asarray(d.cells.pre, dtype=float)
        if self.flow_relief:
            g_cond = self._conductance(model, d, idx, v_g0, v_w0, dt)
            denom_p = k + g_cond * dt
        else:
            denom_p = k
        salt_active = idx['salt_c'] is not None and bool(np.any(m_salt > 0.0))

        def state_from_dm(dm):
            mh2 = m_h - dm
            mg2 = m_g + mg_w * dm
            mw2 = m_w + mw_w * dm
            v_g = mg2 / rho_g
            v_l = (mw2 + m_salt) / rho_l
            v_h = mh2 / rho_h
            v_tot = v_g + v_l + v_h + v_ice
            p = p0 + (v_tot - v_tot0) / denom_p
            # 试探点（例如把气相全部消耗的端点）可能算出非物理负压；夹到正压下限，
            # 避免逸度系数溢出并保证残差随 dm 单调。
            p = np.maximum(p, 1.0e3)
            mc2 = mh2 * c_h + mg2 * c_g + mw2 * c_w
            T2 = t0 + (mct0 + dm * dheat) / np.maximum(mc2, 1.0e-30)
            s_h = v_h / np.maximum(v_tot, 1.0e-30)
            area = area_coef * np.maximum(s_h, 1.0e-6) ** (2.0 / 3.0)
            # 掩码外没有反应，避免其温度影响 Pe 的定义域检查。
            T2 = np.where(active, T2, 273.15)
            if salt_active:
                x_salt = m_salt / np.maximum(mw2 + m_salt, 1.0e-30)
                pe = pe_vec(T2 + salt_shift_mass(x_salt))
            else:
                pe = pe_vec(T2)       # 无盐：shift 恒为 0，跳过盐度换算
            # 气相压力为 p；PR 逸度在 P 与 Peq_Hydr 各算一次（合并成一次批量调用，
            # 逐元素公式不变）
            _, phi_both = pr_z_phi(np.concatenate((p, pe)),
                                   np.concatenate((T2, T2)))
            phi_t = phi_both[:n]
            phi_eq = phi_both[n:]
            y_ch4 = np.clip(1.0 - psat_vec(T2) / np.maximum(p, 1.0), 0.0, 1.0)
            driving = pe * phi_eq - p * phi_t
            rate = (self.k_intr * np.exp(-self.Ea / (_R_ARR * T2))
                    * area * driving * y_ch4)
            v_bulk = v_tot / phi
            return rate, v_bulk, T2, s_h, p

        def residual(dm):
            rate, v_bulk, _, _, _ = state_from_dm(dm)
            return rate * v_bulk * dt - dm

        lo = np.where(active, dm_min, 0.0)
        hi = np.where(active, dm_max, 0.0)
        f_lo = residual(lo)
        f_hi = residual(hi)
        if not (np.isfinite(f_lo[active]).all() and np.isfinite(f_hi[active]).all()):
            return HydrateKineticResult(False, dt, np.zeros(n), np.zeros(n), 0, math.inf)
        bracketed = active & (np.sign(f_lo) != np.sign(f_hi))

        # 带括号保护的割线/二分混合：每轮 1 次残差评估，兼有二分不越界与割线快收敛
        a = lo.copy()
        b = hi.copy()
        fa = f_lo.copy()
        fb = f_hi.copy()
        x = np.clip(0.0, a, b)
        it_used = 0
        if not np.any(bracketed):
            x = np.where(np.abs(f_hi) < np.abs(f_lo), hi, lo)
        else:
            fx = residual(x)
            x_prev = None
            f_prev = None
            for it in range(self.n_iter):
                it_used = it + 1
                same = (fx >= 0.0) == (fa >= 0.0)
                a = np.where(bracketed & same, x, a)
                fa = np.where(bracketed & same, fx, fa)
                b = np.where(bracketed & ~same, x, b)
                fb = np.where(bracketed & ~same, fx, fb)
                if x_prev is None:
                    xn = 0.5 * (a + b)
                else:
                    denom = x - x_prev
                    ok_d = np.abs(denom) > 1e-30
                    slope = np.where(ok_d, (fx - f_prev) / np.where(ok_d, denom, 1.0), 0.0)
                    ok_s = np.abs(slope) > 1e-30
                    xn = np.where(ok_s, x - fx / np.where(ok_s, slope, 1.0), np.nan)
                good = np.isfinite(xn) & (xn > a) & (xn < b) & (b > a)
                xn = np.where(good, xn, 0.5 * (a + b))
                # 初态恰好平衡时，不能再用区间中点替换零根。
                xn = np.where((fx == 0) & (x == 0), x, xn)
                step = np.abs(xn - x)
                x_prev, f_prev = x, fx
                x = xn
                fx = residual(x)
                rel_step = step / np.maximum(np.maximum(np.abs(x), np.abs(x_prev)), 1e-6)
                if it >= 2 and float(np.max(rel_step[bracketed])) < 1e-8:
                    break

        root = x
        edge = np.where(np.abs(f_hi) < np.abs(f_lo), hi, lo)
        dm = np.where(active, np.where(bracketed, root, edge), 0.0)

        rate, v_bulk, T2, s_h, p = state_from_dm(dm)
        f_end = rate * v_bulk * dt - dm
        # 只在真正存在二分根的格上检查残余；被反应物可用量夹到端点的格
        # （例如无游离气时的微弱生成倾向）不算未收敛。
        chk = bracketed & (np.abs(dm) > 1.0e-9 * np.maximum(m_h, 1.0))
        if np.any(chk):
            # 残差按 |dm| 归一；对“大库存、极小相对反应”的远场大格（|dm| 远小于
            # 水合物质量 m_h，如 3Qpk 径向网格的 A0019~A0022），再加 1e-4·m_h 的
            # 下限，避免把 1e-7 相对库存的反应量要求到 1e-8 相对精度。
            denom = np.abs(dm[chk]) + 1.0e-4 * np.maximum(m_h[chk], 0.0) + 1.0e-12
            res = float(np.max(np.abs(f_end[chk]) / denom))
        else:
            res = 0.0

        if not (np.isfinite(f_end[active]).all() and np.isfinite(T2[active]).all()):
            res = math.inf
        rate = np.where(active, rate, 0.0)
        accepted = bool(res <= max(self.tol, 1e-8))
        result = HydrateKineticResult(accepted, dt, dm, rate, it_used, res)
        if not accepted:
            return result

        # 写回质量与温度（与 reaction_ty::react 的记账一致）
        d.fluids(idx['gas']).mass = m_g + mg_w * dm
        if idx['liq_n'] > 1:
            d.fluids(idx['liq'], idx['water_c']).mass = m_w + mw_w * dm
        else:
            d.fluids(idx['liq']).mass = m_w + mw_w * dm
        if idx['solid_n'] > 1:
            d.fluids(idx['solid'], idx['hydrate_c']).mass = m_h - dm
        else:
            d.fluids(idx['solid']).mass = m_h - dm

        # 温度：与内核 reaction_ty 一样只写反应组分的流体温度（不改 Cell 岩石温度；
        # 下一步的 exchange_heat 在流体与岩石之间交换热量）。
        # 向父相写温度会把所有子组分一起改掉，故只写参与计量的叶节点。
        for fluid in (d.fluids(idx['gas']),
                      d.fluids(idx['liq'], idx['water_c']) if idx['liq_n'] else d.fluids(idx['liq']),
                      d.fluids(idx['solid'], idx['hydrate_c']) if idx['solid_n'] else d.fluids(idx['solid'])):
            fluid.set(ft, np.where(active, T2, fluid.get(ft)))
        return result


def disable_builtin_reaction(model, index=0):
    """静态关闭内置反应：``irate=0`` 只设一次（不是逐时校准）。"""
    key = model.reg_cell_key('hyd_rate')
    r = model.get_reaction(index)
    r.irate = key
    tfc.as_numpy(model).cells.set(key, np.zeros(model.cell_number))
    return key
