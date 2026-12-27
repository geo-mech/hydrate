"""甲烷水合物动力学算子验证：0D 封闭单元的公式、守恒与吸热。

运行::

    python zmlx/demos/operators/hydrate_kinetic.py

脚本做三件事：

1. 抽查算子内的公式辅助函数与 TOUGH+HYDRATE v1.5 参考值（Pe、盐温降、
   Peng-Robinson 密度、饱和蒸气压）；
2. 建一个单格封闭水合物模型，调用 ``disable_builtin_reaction`` 静态关闭模型
   自带反应，确认 ``tfc.iterate`` 不再改变水合物质量；
3. 把流体温度抬到 285 K 后调用 ``HydrateKineticOperator``，核对分解量、甲烷/
   水质量守恒（16/124 与 108/124）、反应流体降温以及结果字段。

算子的完整契约见 ``zmlx/operators/hydrate_kinetic.py`` 的模块 docstring。

Created by DeepSeek, 2026-12-26
"""

import numpy as np

from zmlx import create_cube, hydrate, tfc
from zmlx.fluids import create_ch4, create_h2o
from zmlx.operators.hydrate_kinetic import (
    MG,
    HydrateKineticOperator,
    disable_builtin_reaction,
    pe_vec,
    pr_z_phi,
    psat_vec,
    salt_shift_mass,
)

# T+H v1.5 参考值（由 T_Hydrate_Properties.f90 / IAPWS-IF97 独立公式给出）
PE_REF_T = np.array([271.6, 272.5, 273.15, 274.0, 274.7, 275.2, 280.0, 290.0])
PE_REF_PA = np.array([2478864.18944742, 2556140.29447992, 2625343.53151667,
                      2814159.75862816, 3034930.8915676, 3198273.3431472,
                      5184949.23467974, 16024551.6726892])
SALT_SHIFT_0P01 = 1.54650172  # 质量分数 0.01 的 NaCl 温降 [K]
PR_RHO_REF = 38.232           # 4.8503435 MPa / 279.33672 K 的 CH4 密度 [kg/m3]
PSAT_274P15 = 657.088         # 274.15 K 的饱和蒸气压 [Pa]


def create_model():
    """单格封闭水合物模型：1 m3 立方体、P=4 MPa、T=1.2 C、S_w=S_h=0.5。

    Created by DeepSeek, 2026-12-26
    """
    mesh = create_cube(x=(-0.5, 0.5), y=(-0.5, 0.5), z=(-0.5, 0.5))
    kw = hydrate.create_kwargs(
        gravity=(0, 0, 0), dt_min=1.0e-6, dt_max=10.0, cfl=0.1,
        mesh=mesh, porosity=0.30, pore_modulus=1.0e8, denc=1.82e6,
        temperature=273.15 + 1.2, p=4.0e6,
        s={'h2o': 0.5, 'ch4_hydrate': 0.5},
        perm=2.96e-13, dist=0.001, heat_cond=3.1,
        ch4_def=create_ch4(t_min=270.0, t_max=350.0, p_min=1.0e5, p_max=45.0e6),
        h2o_def=create_h2o(t_min=270.0, t_max=330.0, p_min=1.0e5, p_max=45.0e6),
    )
    return tfc.create(**kw)


def fluid_masses(model):
    """返回单格的 (水合物质量, 气相甲烷质量, 液相水质量) [kg]。"""
    c = model.get_cell(0)
    return (c.get_fluid(2).get_component(0).mass,
            c.get_fluid(0).mass,
            c.get_fluid(1).mass)


def check_formulas():
    """抽查 Pe、盐温降、PR 密度与饱和蒸气压；返回最大相对偏差。"""
    np.testing.assert_allclose(pe_vec(PE_REF_T), PE_REF_PA, rtol=1.0e-10)
    assert abs(salt_shift_mass(np.array([0.01]))[0] - SALT_SHIFT_0P01) < 1.0e-6
    z, phi = pr_z_phi(np.array([4.8503435e6]), np.array([279.33672]))
    rho = 4.8503435e6 * 0.016043 / (z[0] * 8.314 * 279.33672)
    assert abs(rho - PR_RHO_REF) < 0.01 and 0.0 < phi[0] < 1.0
    assert abs(psat_vec(np.array([274.15]))[0] - PSAT_274P15) < 0.1
    return max(float(np.max(np.abs(pe_vec(PE_REF_T) / PE_REF_PA - 1.0))),
               abs(rho / PR_RHO_REF - 1.0))


def run_decomposition():
    """关闭内置反应 → 抬温到 285 K → 推进一步动力学算子，返回核对结果。"""
    model = create_model()
    disable_builtin_reaction(model)
    tid = model.get_cell_key('temperature')
    ft = model.get_flu_key('temperature')
    c = model.get_cell(0)

    before_iter = fluid_masses(model)
    tfc.iterate(model, dt=1.0, strict=True)
    assert fluid_masses(model) == before_iter, '关闭内置反应后 tfc.iterate 不应改水合物'

    for i in range(c.fluid_number):
        c.get_fluid(i).set_attr(ft, 285.0)
    mh0, mg0, mw0 = fluid_masses(model)
    op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
    result = op(model, dt=1.0)
    assert result.accepted, result.max_residual
    dm = float(result.dm[0])
    assert dm > 0.0
    assert 0.0 < dm <= mh0
    mh1, mg1, mw1 = fluid_masses(model)
    assert abs((mh0 - mh1) - dm) < 1.0e-10
    assert abs((mg1 - mg0) - MG * dm) < 1.0e-10
    assert abs((mw1 - mw0) - (1.0 - MG) * dm) < 1.0e-10
    tf = c.get_fluid(0).get_attr(ft)
    assert tf < 285.0, '分解吸热应使反应流体降温'
    return dict(dm=dm, temperature_after=tf, residual=result.max_residual,
                p_after=c.pre, T_cell=c.get_attr(tid))


def main():
    err = check_formulas()
    out = run_decomposition()
    print(f'公式抽查最大相对偏差: {err:.2e}')
    print(f"0D 分解: dm={out['dm']:.6f} kg, T流体={out['temperature_after'] - 273.15:.3f} C, "
          f"p={out['p_after'] / 1e6:.4f} MPa, 残差={out['residual']:.2e}")


if __name__ == '__main__':
    main()
