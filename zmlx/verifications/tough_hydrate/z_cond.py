"""T+H 的 EPM #2 渗透率折减（MOP(8)=2/4, MOP(11)=2 调和加权），作为 cond_updater。

T+H: CO(cell) = max((1 - S_solid - CritSat)/(1 - CritSat), 0)^PermExpon
     k_face = k * CO0*CO1 / (wt1*CO0 + wt2*CO1)   （调和加权，wt1=d2/(d1+d2)）
而 zmlx 自带 gr 是上风/平均流体体积分数，且边界连接（D1≠D2）差异显著。
这里在 `tfc.iterate(cond_updaters=[...])` 中直接写 face.cond = g0 * CO_face。
此时固体已弹出，S_solid 从 model.temps['solid_buffer'] 读取。
"""
import numpy as np


def get_face_weights(model):
    """返回 [(w0,w1), ...]：w0 乘 cells[0] 的导热/渗透率（=d1/(d1+d2)? 见下）。

    与 z_therm 一致：T+H 的 CONI = C0*C1/(wt1*C0 + wt2*C1)，wt1=d2/(d1+d2)。
    这里返回 (wt1, wt2) = (d2/D, d1/D)。
    """
    fw = model.temps.get('face_weights')
    if fw is not None and len(fw) == model.face_number:
        return fw
    from zmlx.tfc import face_keys, cell_keys
    fa = face_keys(model)
    ca = cell_keys(model)
    out = []
    for k in range(model.face_number):
        f = model.get_face(k)
        c0, c1 = f.cells
        a = f.get_attr(fa.area)
        if a <= 0:
            out.append((0.5, 0.5))
            continue
        d0 = 0.5 * c0.get_attr(ca.vol) / a
        d1 = 0.5 * c1.get_attr(ca.vol) / a
        s = d0 + d1
        if s <= 0:
            out.append((0.5, 0.5))
        else:
            out.append((d1 / s, d0 / s))  # wt1=d2/D 对 cell0；wt2=d1/D 对 cell1
    model.temps['face_weights'] = out
    return out


def update_cond_epm(model, *, crit_sat=0.05, perm_expon=3.0, weights=None):
    from zmlx.tfc import face_keys
    fa = face_keys(model)
    n = model.cell_number
    buf = model.temps.get('solid_buffer')
    if buf is None:
        return
    co = np.ones(n)
    vtot = np.zeros(n)
    for i in range(n):
        c = model.get_cell(i)
        # 固体已弹出：流体内只有 gas/liq
        vg = c.get_fluid(0).vol
        vl = c.get_fluid(1).vol
        vtot[i] = vg + vl
        vs = 0.0
        if i < buf.fluid_number:
            vs = buf.get_fluid(i).vol
        vp = vg + vl + vs
        if vp <= 0:
            continue
        solid = vs / vp
        free = max(1.0 - solid, 0.0)
        co[i] = max((free - crit_sat) / (1.0 - crit_sat), 0.0) ** perm_expon
    med = float(np.median(vtot)) if n > 0 else 1.0
    huge = vtot > max(1e3 * med, 1e-6)
    fw = weights if weights is not None else get_face_weights(model)
    g0s = model.temps.get('cond_g0')
    if g0s is None:
        g0s = []
        for k in range(model.face_number):
            f = model.get_face(k)
            v = f.get_attr(fa.g0)
            if v is None:
                v = f.cond
            g0s.append(float(v))
        model.temps['cond_g0'] = g0s
    for k in range(model.face_number):
        f = model.get_face(k)
        c0, c1 = f.cells
        i0, i1 = c0.index, c1.index
        g0 = g0s[k]
        a, b = co[i0], co[i1]
        if huge[i0] and not huge[i1]:
            fac = b
        elif huge[i1] and not huge[i0]:
            fac = a
        elif huge[i0] and huge[i1]:
            fac = 1.0
        else:
            w0, w1 = fw[k]
            den = w0 * a + w1 * b
            fac = (a * b / den) if den > 0 and a > 0 and b > 0 else 0.0
        f.cond = max(1e-50, g0) * fac
    return co
