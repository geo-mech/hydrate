"""孔隙储量算例共用的参数与等温推进。

Created by Codex, 2026-12-21
"""

from zmlx import FluDef, create_cube, tfc

MODULI = (50e6, 100e6, 200e6)
PHI, TEMP, PERM = 0.25, 280., 1e-14
P0, RHO, MU = 5e6, 1000., 0.001


def create(x, modulus, *, pressure=P0, gas=None, solid=None, gr=None, receiver=None):
    """建立截面为一平方米的等温柱，仅在使用甲烷时更新密度和黏度。

    Created by Codex, 2026-12-21
    """
    mesh = create_cube(x=x, y=[0., 1.], z=[0., 1.])
    if receiver is not None:
        mesh.get_cell(0).vol = receiver / PHI
    fluids = [gas if gas is not None else FluDef(den=RHO, vis=MU, specific_heat=4200., name="water")]
    if solid is not None:
        fluids.append(FluDef(den=900., vis=1e15, specific_heat=2100., name="solid"))
    return tfc.create(
        mesh, fludefs=fluids, s=[1.] if solid is None else [1 - solid, solid],
        p=pressure, temperature=TEMP, porosity=PHI, pore_modulus=modulus, perm=PERM,
        gr=gr, has_solid=solid is not None, disable_update_den=gas is None,
        disable_update_vis=gas is None, disable_ther=True, disable_heat_exchange=True, strict=True)


def advance(model, dt, step):
    """逐步检查积分时间，避免缩步后误用指定的采样时刻。

    Created by Codex, 2026-12-21
    """
    tfc.iterate(model, dt=dt, strict=True)
    if abs(tfc.get_time(model) - step * dt) > 1e-8:
        raise ValueError("实际积分时间与预期不符")
