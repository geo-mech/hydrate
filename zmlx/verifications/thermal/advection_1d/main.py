"""一维局部热平衡热前沿（对流）。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 从模型读取岩石热容，计入大储量出口单元。
"""

import numpy as np

from zmlx import FluDef, create_cube, linspace, tfc

LENGTH, N, PHI, Q = 2.0, 200, 0.2, 1e-4
RHO, CP_F, MU = 1000.0, 4200.0, 1e-3
DEN_R = 2.0e6
K, DIST = 2.0, 0.001
T0, T1 = 300.0, 350.0
DT, STEPS = 10.0, 100


def _front(x, temp, mid):
    """按温度中点线性插值求热前沿位置。"""
    idx = np.where((temp[:-1] >= mid) & (temp[1:] < mid))[0]
    if not len(idx):
        raise ValueError("温度剖面中未找到热前沿")
    i = idx[0]
    return float(np.interp(mid, [temp[i + 1], temp[i]], [x[i + 1], x[i]]))


def solve(case):
    """恒流量注入热水，比较局部热平衡下的热前沿速度与能量收支。

    Modified by Codex, 2026-12-21: 按每个单元的 mc 计算岩石显热，分项记录能量并收紧容差。
    """
    case.inputs.update(length_m=LENGTH, cells=N, porosity=PHI, rate_m3_s=Q,
                       density_kg_m3=RHO, fluid_cp_J_kgK=CP_F, rock_denc_J_m3K=DEN_R,
                       conductivity_W_mK=K, exchange_distance_m=DIST,
                       initial_K=T0, injected_K=T1, dt_s=DT, steps=STEPS)
    dx = LENGTH / N
    mesh = create_cube(x=linspace(0.0, LENGTH, N + 1), y=[-0.5, 0.5], z=[-0.5, 0.5])
    for cell in mesh.cells:
        if cell.pos[0] > LENGTH - 1.2 * dx:
            cell.vol = 1e6
    fluid = FluDef(den=RHO, vis=MU, specific_heat=CP_F, name="h2o")
    model = tfc.create(mesh, fludefs=[fluid], porosity=PHI, pore_modulus=1e8, p=1e6,
                       temperature=T0, s=1.0, perm=1e-12,
                       disable_update_den=True, disable_update_vis=True,
                       disable_ther=False, disable_heat_exchange=False,
                       heat_cond=K, dist=DIST, denc=DEN_R, strict=True)
    # 关闭面导热，只保留流体与岩石的局部换热和对流输运。
    face_key = model.get_face_key("g_heat")
    for face in model.faces:
        face.set_attr(face_key, 0.0)
    hot = model.get_cell(0).get_fluid(0).get_copy()
    hot.set_attr(model.reg_flu_key("temperature"), T1)
    model.add_injector(cell=model.get_cell(0), fluid_id=0, flu=hot, opers=[(0, Q)])

    x = np.array([cell.pos[0] for cell in model.cells])
    ft = model.get_flu_key("temperature")
    ct = model.get_cell_key("temperature")
    history = []
    for i in range(STEPS):
        tfc.iterate(model, dt=DT, strict=True)
        if abs(tfc.get_time(model) - (i + 1) * DT) > 1e-9:
            raise RuntimeError("传热推进未按指定步长执行")
        if (i + 1) % (STEPS // 5) == 0:
            tf = np.array([c.get_fluid(0).get_attr(ft) for c in model.cells])
            history.append((tfc.get_time(model), float(_front(x, tf, 0.5 * (T0 + T1)))))

    tf = np.array([c.get_fluid(0).get_attr(ft) for c in model.cells])
    tr = np.array([c.get_attr(ct) for c in model.cells])
    mass = np.array([c.get_fluid(0).mass for c in model.cells])
    mc = model.get_cell_key("mc")
    rock_capacity = np.array([c.get_attr(mc) for c in model.cells], dtype=float)
    if not np.all(np.isfinite(rock_capacity) & (rock_capacity > 0)):
        raise ValueError("岩石热容必须为有限正数")
    front = _front(x, tf, 0.5 * (T0 + T1))
    capacity = PHI * RHO * CP_F + DEN_R
    speed = Q * RHO * CP_F / capacity
    expected = speed * (DT * STEPS)
    injected = Q * RHO * CP_F * (T1 - T0) * DT * STEPS
    fluid_heat = float(np.sum(mass * CP_F * (tf - T0)))
    rock_heat = float(np.sum(rock_capacity * (tr - T0)))
    stored = fluid_heat + rock_heat
    # 经验验收：前沿分辨率约 0.4 个网格，取 5% 相对误差作为上限。
    case.check("热前沿位置相对误差", abs(front - expected) / expected, 0, 0.05)
    case.check("热前沿能量收支相对误差", abs(stored - injected) / injected, 0, 1e-5)
    case.check("温度越界最大幅度", max(0.0, float(tf.max() - T1), float(T0 - tf.min()),
                                    float(tr.max() - T1), float(T0 - tr.min())), 0, 1e-6, "K")
    case.check("流体-岩石最大温差", float(np.abs(tf - tr).max()), 0, 1.0, "K")
    late = history[2:]
    slope = (late[-1][1] - late[0][1]) / (late[-1][0] - late[0][0])
    case.check("中后期热前沿速度相对误差", abs(slope - speed) / speed, 0, 0.03)
    case.samples.update(x_m=x.tolist(), fluid_K=tf.tolist(), rock_K=tr.tolist(),
                        injected_J=injected, fluid_heat_J=fluid_heat, rock_heat_J=rock_heat,
                        outlet_rock_capacity_J_K=float(rock_capacity[-1]),
                        history=history, expected_front_m=expected, speed_m_s=speed)
