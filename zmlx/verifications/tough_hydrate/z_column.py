"""淡水一维柱的毛管驱动与水相显热输运。

适用于 1T、1P、1P_ice 和 VB。0 号格为唯一开放边界，最右端封闭。
在流动与毛管交换之间没有井、反应或外部热源。液相只有水且比热恒定。

Created by Codex, 2026-12-26
"""
import numpy as np
from z_cap4 import kr_th, pc_th


def phase_data(s, mu_w, mu_g):
    """给出自由孔隙水饱和度对应的 Pw−Pg 和两相流度，RPCAP 9 的分母均为 0.88。

    Created by Codex, 2026-12-26
    """
    return pc_th(s), kr_th(s, 0.12) / mu_w, kr_th(1 - s, 0.02, denom=0.88) / mu_g


def capillary_drive(left, right, *, boundary=False):
    """由总达西通量得到公共驱动压差 fw·Δ(Pw−Pg)，边界面取内侧流度。

    Created by Codex, 2026-12-26
    """
    p0, w0, g0 = left
    p1, w1, g1 = right
    if boundary:
        w0, g0 = w1, g1
    return (p0 - p1) * (w0 + w1) / (w0 + w1 + g0 + g1)


def water_temperature(old, new, temperature):
    """按一个流动步的净水质量通量隐式迎风更新显热，温度数组首项为热库温度。

    从封闭端向左累加各格质量增量可得各面净流入量 q，向右为正。
    质量方程消去流出项后，每格满足
    m_old (T_new − T_old) = Σ m_in (T_upstream,new − T_new)。
    这样相同水量的往返交换不会重复传热。水质量由内核更新，此处只修正温度。

    Created by Codex, 2026-12-26
    """
    q = np.cumsum((new - old)[::-1])[::-1]
    mat = np.diag(old.astype(float, copy=False))
    rhs = old * temperature[1:]
    if q[0] > 0:
        mat[0, 0] += q[0]
        rhs[0] += q[0] * temperature[0]
    for k in range(1, len(q)):
        receiver, donor = (k, k - 1) if q[k] > 0 else (k - 1, k)
        mat[receiver, receiver] += abs(q[k])
        mat[receiver, donor] -= abs(q[k])
    return np.linalg.solve(mat, rhs)


def add_column_transport(model, opts):
    """在流动前设置毛管驱动，交换后用净水量重算水相温度。

    Created by Codex, 2026-12-26
    """
    n = model.cell_number
    if model.face_number != n - 1 or any(
            [c.index for c in model.get_face(k).cells] != [k, k + 1]
            or model.get_face(k).dr != 0 for k in range(n - 1)):
        raise ValueError('需要从 0 起依次向右连接且没有外加压差的单列网格')
    if any(model.get_cell(i).get_fluid(1).component_number != 1 for i in range(n)):
        raise ValueError('净水量携热只适用于单组分水相')
    tid = model.get_flu_key('temperature')
    old = np.empty(n - 1)
    temperature = np.empty(n)

    def before(m):
        """在固体弹出后保存初态，并在求解总流量前设置面驱动压差。

        Created by Codex, 2026-12-26
        """
        previous = None
        for i in range(n):
            cell = m.get_cell(i)
            gas, water = cell.get_fluid(0), cell.get_fluid(1)
            saturation = water.vol / (water.vol + gas.vol)
            current = phase_data(saturation, water.vis, gas.vis)
            temperature[i] = water.get_attr(tid)
            if i:
                old[i - 1] = water.mass
                m.get_face(i - 1).dr = capillary_drive(previous, current, boundary=i == 1)
            previous = current

    def after(m, dt):
        """毛管交换完成后、热传导和反应之前更新活动单元水温。

        Created by Codex, 2026-12-26
        """
        water = [m.get_cell(i).get_fluid(1) for i in range(1, n)]
        new = np.array([w.mass for w in water])
        for w, t in zip(water, water_temperature(old, new, temperature)):
            w.set_attr(tid, float(t))

    opts['cond_updaters'].append(before)
    opts['diffusions'].append(after)
