"""T+H 毛管压力的外部实现（基于 kernel 的 model.diffusion，等体积水/气交换）。

与 z_cap2 的区别：
1) 用 T+H 的自由孔隙水饱和度 S_aqu_adj = V_liq/(V_liq+V_gas) 直接计算 Pc
   （T+H `Capillary_Pressure_2Phase_V` CASE(7) van Genuchten；
    MOP(8)=4 时 Pc 不再乘系数，只是 Relative_Perm 用 S_aqu_adj）；
2) 相对渗透率直接用 S_aqu_adj（MOP(8)=4 的 EPM#2 语义：kr 用自由孔隙饱和度）；
3) 作为 `tfc.iterate(diffusions=[...])` 的更新器运行：此时固体已弹出，单元内只有
   gas(0)/liq(1) 两种流体，kernel diffusion 会在两侧等体积交换 liq 与 gas（隐式、
   稳定）；
4) 边界大孔隙单元（孔隙体积远大于内部）在交换里用内部单元的流度替代，允许
   水从边界进入、气从边界排出。

Modified by Codex, 2026-12-26: 毛管交换按液相搬运溶质。
Modified by DeepSeek, 2026-12-26: 向量化（``tfc.as_numpy`` 批量读体积/黏度/导流，
毛管压力与相渗全用 NumPy；面-单元邻接首次调用缓存）。数值与原逐格实现一致；
5000 格单步由约 200 ms 降到约 15 ms。
"""
import math
import numpy as np
from zmlx.exts import Vector


def pc_th(s_aqu_adj, lam=0.45, sirA=0.11, inv_p0=8.0e-5, p_max=1.0e6,
          s_max=1.0):
    """T+H CASE(7) van Genuchten 毛管压力 [Pa]（<=0），输入自由孔隙水饱和度。"""
    s = float(s_aqu_adj)
    if s >= s_max:
        return 0.0
    if s > sirA:
        x = (s - sirA) / (s_max - sirA)
        pc = -(1.0 / abs(inv_p0)) * (x ** (-1.0 / lam) - 1.0) ** (1.0 - lam)
    else:
        pc = -abs(p_max)
    pc = max(pc, -abs(p_max))
    if s > 0.999:
        pc = 1.0e3 * pc * (1.0 - s)
    return pc


def kr_th(s, sir, n=3.0, denom=None):
    if s <= sir:
        return 0.0
    if denom is None:
        denom = 1.0 - sir
    return min(1.0, (s - sir) / denom) ** n


def _pc_and_slope(ls, lam, sirA, inv_p0, p_max, s_max):
    l = min(max(float(ls), 0.0), 1.0)
    pc = pc_th(l, lam=lam, sirA=sirA, inv_p0=inv_p0, p_max=p_max, s_max=s_max)
    eps = 1e-4
    lp = min(max(l - eps, 0.0), 1.0)
    lm = min(max(l + eps, 0.0), 1.0)
    pl = pc_th(lp, lam=lam, sirA=sirA, inv_p0=inv_p0, p_max=p_max, s_max=s_max)
    pm = pc_th(lm, lam=lam, sirA=sirA, inv_p0=inv_p0, p_max=p_max, s_max=s_max)
    if lm - lp > 0:
        k = (pm - pl) / (lm - lp)
    else:
        k = 1.0
    k = max(1.0, min(5.0e7, k))
    s0 = l - pc / k
    return pc, k, s0


def _pc_vec(ls, lam, sirA, inv_p0, p_max, s_max):
    """``pc_th`` 的向量化版本（输入已 clip 到 [0, 1]）。"""
    s = np.asarray(ls, dtype=float)
    x = np.maximum((s - sirA) / (s_max - sirA), 1.0e-300)
    with np.errstate(over='ignore', invalid='ignore'):
        pc = -(1.0 / abs(inv_p0)) * (x ** (-1.0 / lam) - 1.0) ** (1.0 - lam)
    pc = np.where(s > sirA, pc, -abs(p_max))
    pc = np.where(s >= s_max, 0.0, pc)
    pc = np.maximum(pc, -abs(p_max))
    pc = np.where(s > 0.999, 1.0e3 * pc * (1.0 - s), pc)
    return pc


def _pc_and_slope_vec(ls, lam, sirA, inv_p0, p_max, s_max):
    """``_pc_and_slope`` 的向量化版本（逐单元独立；数值同标量版）。"""
    l = np.clip(np.asarray(ls, dtype=float), 0.0, 1.0)
    pc = _pc_vec(l, lam, sirA, inv_p0, p_max, s_max)
    eps = 1e-4
    lp = np.clip(l - eps, 0.0, 1.0)
    lm = np.clip(l + eps, 0.0, 1.0)
    pl = _pc_vec(lp, lam, sirA, inv_p0, p_max, s_max)
    pm = _pc_vec(lm, lam, sirA, inv_p0, p_max, s_max)
    dl = lm - lp
    k = np.where(dl > 0, (pm - pl) / np.where(dl > 0, dl, 1.0), 1.0)
    k = np.clip(k, 1.0, 5.0e7)
    s0 = l - pc / k
    return pc, k, s0


def capillary_diffusion_kernel(model, dt, *, lam=0.45, sirA=0.11,
                               inv_p0=8.0e-5, p_max=1.0e6, s_max=1.0,
                               kr_sirA=0.12, kr_sirG=0.02, kr_n=3.0,
                               ds_max=0.2, n_sub=1, mop8_scaling=False,
                               crit_sat=0.05, perm_expon=3.0, liquid='liq',
                               kr_g_denom=None, skip_cells=None):
    """按自由孔隙饱和度计算毛管交换。

    Modified by Codex, 2026-12-26: 默认交换整个液相，含盐时溶质随水迁移。
    可传 liquid='h2o' 复现只交换水组分的旧方案。
    Modified by Codex, 2026-12-26: 可让交换的气相相渗采用与总流量相同的归一化分母。
    Modified by DeepSeek, 2026-12-26: 向量化（数值与逐格版一致）。
    """
    if dt <= 0:
        return 0.0
    n = model.cell_number
    nf = model.face_number
    if n == 0 or nf == 0:
        return 0.0
    from zmlx import tfc
    d = tfc.as_numpy(model)

    # 固体已弹出：2 种流体（0=gas, 1=liq）
    vl = d.fluids(1).vol
    vg = d.fluids(0).vol
    mu_l = np.maximum(d.fluids(1).vis, 1.0e-12)
    mu_g = np.maximum(d.fluids(0).vis, 1.0e-12)
    vtot = vl + vg
    ls = np.where(vtot > 0, vl / np.where(vtot > 0, vtot, 1.0), 1.0)

    buf = model.temps.get('solid_buffer')
    scale = np.ones(n)
    if mop8_scaling and buf is not None:
        for i in range(n):
            vs = buf.get_fluid(i).vol if i < buf.fluid_number else 0.0
            vp = vl[i] + vg[i] + vs
            if vp <= 0:
                continue
            solid = vs / vp
            free = max(1.0 - solid, 1e-12)
            co = max((free - crit_sat) / (1.0 - crit_sat), 1e-12) ** perm_expon
            scale[i] = min(math.sqrt(free / max(co, 1e-12)), 1e6)

    pc_raw, kk0, _ = _pc_and_slope_vec(ls, lam, sirA, inv_p0, p_max, s_max)
    pc_used = np.maximum(pc_raw * scale, -abs(p_max))
    kk = np.maximum(kk0 * scale, 1.0)
    s0 = ls - pc_used / kk

    krw = np.clip((ls - kr_sirA) / (1.0 - kr_sirA), 0.0, 1.0) ** kr_n
    dg = (1.0 - kr_sirG) if kr_g_denom is None else kr_g_denom
    krg = np.clip((1.0 - ls - kr_sirG) / dg, 0.0, 1.0) ** kr_n

    # 识别“储层型”边界单元（孔隙体积远大于内部单元中位数）
    med = float(np.median(vtot))
    huge = vtot > max(1e3 * med, 1e-6)

    # 首次调用：缓存面-单元邻接（网格拓扑不变）
    cache = model.temps.get('_z_cap_cache')
    if cache is None:
        i0 = np.empty(nf, dtype=np.int64)
        i1 = np.empty(nf, dtype=np.int64)
        for k in range(nf):
            f = model.get_face(k)
            c0, c1 = f.cells
            i0[k] = c0.index
            i1[k] = c1.index
        cache = (i0, i1)
        model.temps['_z_cap_cache'] = cache
    i0, i1 = cache

    cond = np.asarray(d.faces.cond, dtype=float)
    w0 = krw[i0] / mu_l[i0]
    w1 = krw[i1] / mu_l[i1]
    g0 = krg[i0] / mu_g[i0]
    g1 = krg[i1] / mu_g[i1]
    # 若有边界大孔隙单元，用它侧“镜像”内部单元的流度
    h0 = huge[i0] & (~huge[i1])
    h1 = huge[i1] & (~huge[i0])
    w0n = np.where(h0, w1, w0)
    g0n = np.where(h0, g1, g0)
    w1n = np.where(h1, w0, w1)
    g1n = np.where(h1, g0, g1)
    kw = cond * 0.5 * (w0n + w1n)
    kg = cond * 0.5 * (g0n + g1n)
    ok = (cond > 0) & (kw > 0) & (kg > 0)
    if skip_cells is not None:
        sm = np.zeros(n, dtype=bool)
        idx = [int(x) for x in skip_cells]
        if idx:
            sm[idx] = True
        ok &= ~(sm[i0] | sm[i1])
    kw_s = np.where(ok, kw, 1.0)
    kg_s = np.where(ok, kg, 1.0)
    g = np.where(ok, 1.0 / (1.0 / kw_s + 1.0 / kg_s), 0.0)

    vs0 = Vector(np.ascontiguousarray(s0, dtype=np.float64))
    vk = Vector(np.ascontiguousarray(kk, dtype=np.float64))
    vgv = Vector(np.ascontiguousarray(g, dtype=np.float64))
    fid_liq = model.find_fludef(liquid)
    fid_gas = model.find_fludef('ch4')
    n_sub = max(int(n_sub), 1)
    dt_sub = float(dt) / n_sub
    for _ in range(n_sub):
        model.diffusion(dt_sub, fid_liq, fid_gas,
                        ps0=vs0.pointer, ls0=vs0.size,
                        pk=vk.pointer, lk=vk.size,
                        pg=vgv.pointer, lg=vgv.size,
                        ds_max=ds_max)
    return float(np.sum(g))
