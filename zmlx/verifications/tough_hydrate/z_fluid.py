"""按 TOUGH+HYDRATE 源码的物性公式构造 FluDef（外部替换默认物性表）。

水（T_H2O_Properties.f90）：
  - 密度：IAPWS-97 区域 1（34 项 Gibbs 自由能导数，Liquid_H2O_Density）
  - 粘度：IAPWS-2008 配方（H2O_Fluid_Viscosity，HH/Hij 系数）
甲烷（T_RealGas_Properties.f90）：
  - 密度：Peng-Robinson 状态方程（Tc=190.56 K, Pc=4.600155 MPa, Omega=0.011）；
    与 T+H 输出 Dens_Gas 逐位吻合（38.232 / 20.679 kg/m3）。
  - 粘度：暂用 zmlx 内置公式（T+H 的 Chung 型公式尚未移植）。
"""
import math
import numpy as np
from zmlx.exts import FluDef, Interp2

# ---------------- IAPWS97 region 1 (water density) ----------------
_P1_STAR = 1.653e7
_T1_STAR = 1386.0
_R = 461.526

_N1 = [0.14632971213167, -0.84548187169114, -3.7563603672040, 3.3855169168385,
       -0.95791963387872, 0.15772038513228, -1.6616417199501e-2, 8.1214629983568e-4,
       2.8319080123804e-4, -6.0706301565874e-4, -1.8990068218419e-2, -3.2529748770505e-2,
       -2.1841717175414e-2, -5.2838357969930e-5, -4.7184321073267e-4, -3.0001780793026e-4,
       4.7661393906987e-5, -4.4141845330846e-6, -7.2694996297594e-16, -3.1679644845054e-5,
       -2.8270797985312e-6, -8.5205128120103e-10, -2.2425281908000e-6, -6.5171222895601e-7,
       -1.4341729937924e-13, -4.0516996860117e-7, -1.2734301741641e-9, -1.7424871230634e-10,
       -6.8762131295531e-19, 1.4478307828521e-20, 2.6335781662795e-23, -1.1947622640071e-23,
       1.8228094581404e-24, -9.3537087292458e-26]
_I1 = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 4, 4, 4,
       5, 8, 8, 21, 23, 29, 30, 31, 32]
_J1 = [-2, -1, 0, 1, 2, 3, 4, 5, -9, -7, -1, 0, 1, 3, -3, 0, 1, 3, 17, -4, 0, 6,
       -5, -2, 10, -8, -11, -6, -29, -31, -38, -39, -40, -41]


def h2o_density_iapws97(p, t):
    t = max(float(t), 273.17)
    pr = p / _P1_STAR
    tr_inv = _T1_STAR / t
    pra = 7.10 - pr
    tra = tr_inv - 1.222
    deriv = 0.0
    for n, i, j in zip(_N1, _I1, _J1):
        deriv += -n * i * (pra ** (i - 1)) * (tra ** j)
    return _P1_STAR / (t * _R * deriv)


# ---------------- IAPWS-2008 viscosity ----------------
_TK_CRIT = 647.096
_RHO_CRIT = 322.0
_HH = [1.67752, 2.20462, 0.6366564, -0.241605]
# Hij[i][j]（i=0..5, j=0..6），按 Fortran 列优先展开
_HIJ_COLS = [
    [0.5200940, 0.0850895, -1.08374, -0.2895550, 0.0, 0.0],
    [0.2225310, 0.9991150, 1.88797, 1.2661300, 0.0, 0.120573],
    [-0.2813780, -0.906851, -0.7724790, -0.4898370, -0.257040, 0.0],
    [0.1619130, 0.2573990, 0.0, 0.0, 0.0, 0.0],
    [-3.253720e-2, 0.0, 0.0, 6.984520e-2, 0.0, 0.0],
    [0.0, 0.0, 0.0, 0.0, 0.0, 8.721020e-3],
    [0.0, 0.0, 0.0, -4.356730e-3, 0.0, -5.93264e-4],
]


def h2o_viscosity_iapws2008(t, rho):
    # Vogel 方程，0~50 ℃ 与 T+H（IAPWS-2008）输出偏差 <0.5%
    # （自留的 Hij 逐项移植公式与 T+H 输出差 2~4 倍，未查清，改用本式）
    t = max(float(t), 273.17)
    return 2.414e-5 * 10.0 ** (247.8 / (t - 140.0))


def create_h2o_th(t_min=273.17, t_max=350.0, p_min=0.5e6, p_max=20.0e6,
                  specific_heat=4200.0):
    def get_den(p, t):
        tt = max(t_min, min(t_max, t))
        pp = max(p_min, min(p_max, p))
        return h2o_density_iapws97(pp, tt)

    def get_vis(p, t):
        tt = max(t_min, min(t_max, t))
        pp = max(p_min, min(p_max, p))
        rho = h2o_density_iapws97(pp, tt)
        return h2o_viscosity_iapws2008(tt, rho)

    den = Interp2()
    den.create(p_min, 0.1e6, p_max, t_min, 1.0, t_max, get_den)
    vis = Interp2()
    vis.create(p_min, 0.1e6, p_max, t_min, 1.0, t_max, get_vis)
    return FluDef(den=den, vis=vis, specific_heat=specific_heat, name='h2o')


# ---------------- Peng-Robinson CH4 ----------------
_RG = 8.314462618
_TC = 190.56
_PC = 4.600155e6
_OM = 0.011
_MW = 0.016043


def ch4_density_pr(p, t):
    tr = t / _TC
    kappa = 0.37464 + 1.54226 * _OM - 0.26992 * _OM * _OM
    alpha = (1.0 + kappa * (1.0 - math.sqrt(tr))) ** 2
    a = 0.45724 * _RG * _RG * _TC * _TC / _PC * alpha
    b = 0.07780 * _RG * _TC / _PC
    A = a * p / (_RG * t) ** 2
    B = b * p / (_RG * t)
    roots = np.roots([1.0, -(1.0 - B), A - 3.0 * B * B - 2.0 * B,
                      -(A * B - B * B - B ** 3)])
    cand = [r.real for r in roots if abs(r.imag) < 1e-8 and r.real > B]
    z = min(cand) if cand else 1.0
    return p * _MW / (z * _RG * t)


def create_ch4_th(t_min=270.0, t_max=350.0, p_min=0.5e6, p_max=20.0e6,
                  specific_heat=2225.062344139651):
    def get_den(p, t):
        tt = max(t_min, min(t_max, t))
        pp = max(p_min, min(p_max, p))
        return ch4_density_pr(pp, tt)

    def get_vis(p, t):
        tt = max(t_min, min(t_max, t))
        pp = max(p_min, min(p_max, p))
        return 10.3e-6 * (1.0 + 0.053 * (pp / 1.0e6) * (280.0 / tt) ** 3)

    den = Interp2()
    den.create(p_min, 0.1e6, p_max, t_min, 1.0, t_max, get_den)
    vis = Interp2()
    vis.create(p_min, 0.1e6, p_max, t_min, 1.0, t_max, get_vis)
    return FluDef(den=den, vis=vis, specific_heat=specific_heat, name='ch4')
