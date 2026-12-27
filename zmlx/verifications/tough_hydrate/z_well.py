"""TOUGH+HYDRATE 定质量流量生产井（GENER COM 型）的外部算子。

T+H 的 ``GENER`` 里 ``COM1 -Q`` 表示在井单元（如 ``A00 0``）以恒定总质量流量
``Q`` [kg/s] 产出流体；产出的气相/液相比例由井单元处的流度（相渗/粘度）决定，
见参考输出 ``Wells_Time_Series`` 的 ``Q_G``/``Q_A`` 列（两者之和恒为 ``Q``）。

实现思路（不改 ``zmlx`` 内核，不逐时改 ``irate`` 等静态属性）：
- 井单元仍是一个普通单元，初始状态、网格几何完全按 T+H 的 ELEME/CONNE；
- 每个时间步在流动求解**前**把井单元的参考孔隙体积 ``v0`` 临时增加
  ``Δv = Q·dt/ρ_mix``（``ρ_mix`` 由上游邻格的两相流度加权密度估计）——这相当于
  在隐式流动方程里加了一个体积汇，邻格流体被吸入井单元，相流量按上游流度分配；
- 流动求解后、扩散/毛管交换**前**读走被吸入的那部分质量（记入产出统计），把井单元
  的质量恢复到本步流动前的值，并调节 ``v0`` 保持流动解出的压力；
- 由实际吸入质量对 ``Δv`` 做反馈修正，目标总质量率为 ``Q``。
- 3Qp/3Qpk 的 6/12 kW 加热用 ``model.add_injector(... ca_mc, ca_t, value=power)``
  （恒功率点加热，tfc 的 ``_inj`` 段执行，等价于能量方程里的源项）。

工程约束与假设（与 T+H 的差异见 README）：
- 只处理气、液两相且液相单组分（无盐）的算例（2Qp、3Qp、2D、3Qpk 均满足）；
- 产出液相中的溶解态甲烷（T+H 的 ``Q_CH4A``）在本目录的基础模型里没有溶解气组分，
  因此只统计/产出气相甲烷与液态水。总质量率为反馈控制，需核对实际流量；
- 面流度由上游邻格决定。井格保留反应引起的组分变化，流动新增的质量全被采出。
  先将流动后的气、水、固体和岩石按热容混合，采出流按混合温度带走显热，
  以 273.15 K 作能量参考。这里未实现 T+H 的完整产出焓。

已知局限（2026-12-27 记录，见 README）：
- 尝试过“质量汇按井格自身流度分配（步首相态）+ 井格状态自由演化”的改写，
  2Qp 稳定、3Qp 在算子分裂下（初始 30% 游离气、产出 93% 质量是气相、井格
  每步要吞吐 0.3 m^3 量级的体积）井格压力/温度来回振荡（井格温度升到 105 C），
  故保留这一版稳定的体积汇实现。
- 2Qp 井格气饱和度偏高（末态 0.57 vs T+H 0.14）：每步恢复流动前的质量，
  使平衡反应在井格生成的气体滞留。该差异主要局限在井格本身（1 个单元），
  对 32 格径向剖面的影响见 README 的误差表。
- 步长上限（2026-12-27 查清）：井算子每步用 `Δv = Q·dt/ρ` 的体积汇把流体吸入井格，
  再由 `after()` 读走，因此需要 dt 不大于约 5 倍井格流体周转时间
  `τ = ρ·V_pore / Q`。2Qp（V_pore=0.02356 m³、Q=1 kg/s、τ≈23.6 s）在 dt≤120 s 稳定
  且终值一致，dt≥140 s（≈6τ）出现周期 2 压力/温度振荡并最终负质量/NaN；关掉内置
  水合物反应、或把 Q 减半即稳定。2D（V_pore=3 m³、Q=0.1 kg/s、τ=3e4 s）在 dt≥3000 s
  时产水量已偏离目标（dt=30000 s 达目标 2.7 倍），高 CFL 下显式通量分配也不准。
  机理与消融证据见 `TIME_STEP_STUDY.md` §9.1–§9.2。不要在固定外部 dt 的循环里用
  `check_dt` 来兜底（它只缩流动的 dt，整步不一致，见 §9.4）。

Created by DeepSeek, 2026-12-26
Modified by Codex, 2026-12-27: 统一气相相渗分母，记录真实流量与显热，拒绝倒流。
"""
import math

import numpy as np

from zmlx import tfc


def _kr(s, sir, n, sir_a):
    """Modified by Codex, 2026-12-27: 两相均按 RPCAP 9 的水相残余量归一。"""
    return min(1.0, max(0.0, (s - sir) / (1.0 - sir_a))) ** n


class RateWell:
    """定总质量流量生产井算子。

    Args:
        model: Seepage 模型。
        cell: 井单元序号（默认 0，即 T+H 的 ``A00 0``）。
        rate: 总质量产出速率 [kg/s]（T+H 输入为正值，产出为负号）。
        kr_sirA, kr_sirG, kr_n: 该算例 ``RPCAP`` 的相渗参数（T+H type 9）。
        heat: 点加热功率 [W]（3Qp 为 6000，3Qpk 为 12000；2Qp/2D 为 0）。

    Attributes:
        produced_gas, produced_water: 累计产出质量 [kg]。
        records: ``(time, rate_gas, rate_water)`` 列表（仅当 ``record=True``）。
    """

    def __init__(self, model, cell=0, rate=1.0, *, kr_sirA=0.08,
                 kr_sirG=0.01, kr_n=4.0, heat=0.0, record=False):
        """Modified by Codex, 2026-12-27: 累计以 273.15 K 为基准的产出显热。"""
        if not (rate > 0 and math.isfinite(rate)):
            raise ValueError('rate 必须是正的有限数')
        self.cell = int(cell)
        self.rate = float(rate)
        self.kr_sirA = float(kr_sirA)
        self.kr_sirG = float(kr_sirG)
        self.kr_n = float(kr_n)
        self.heat = float(heat)
        self.record = bool(record)
        self.model = model
        self._cell_obj = model.get_cell(self.cell)
        # 井单元相邻的面（用于估计上游流度与密度）
        self._faces = []
        for k in range(model.face_number):
            f = model.get_face(k)
            a, b = f.cells
            if a.index == self.cell or b.index == self.cell:
                self._faces.append(k)
        if not self._faces:
            raise ValueError('井单元没有相邻面')
        self.scale = 1.0
        self.produced_gas = 0.0
        self.produced_water = 0.0
        self.produced_sensible_j = 0.0
        # 属性键（用于产出流的焓输运：井单元温度与上游邻格温度的显热差）
        self._tid = model.get_cell_key('temperature')
        self._ft = model.get_flu_key('temperature')
        self._fc = model.get_flu_key('specific_heat')
        self._mc = model.get_cell_key('mc')
        self.records = []
        self._base = None
        self._v0_base = self._cell_obj.v0
        self._dv = 0.0
        if self.heat != 0.0:
            model.add_injector(cell=self.cell,
                               ca_mc=model.get_cell_key('mc'),
                               ca_t=model.get_cell_key('temperature'),
                               value=self.heat)

    # ------------------------------------------------------------------
    def _mixture_density(self):
        """由上游邻格的两相流度加权估计流入流体的质量密度 [kg/m^3]。

        Modified by Codex, 2026-12-27: 与建模用的气相相渗归一化一致。
        """
        num = 0.0
        den = 0.0
        for k in self._faces:
            f = self.model.get_face(k)
            a, b = f.cells
            other = b if a.index == self.cell else a
            vg = other.get_fluid(0).vol
            vw = other.get_fluid(1).vol
            v = vg + vw
            if v <= 1.0e-30:
                continue
            s_w = vw / v
            s_g = 1.0 - s_w
            kw = _kr(s_w, self.kr_sirA, self.kr_n, self.kr_sirA)
            kg = _kr(s_g, self.kr_sirG, self.kr_n, self.kr_sirA)
            mu_w = max(other.get_fluid(1).vis, 1.0e-12)
            mu_g = max(other.get_fluid(0).vis, 1.0e-12)
            mob_w = kw / mu_w
            mob_g = kg / mu_g
            rho_w = max(other.get_fluid(1).den, 1.0)
            rho_g = max(other.get_fluid(0).den, 1.0e-6)
            mob = mob_w + mob_g
            if mob <= 1.0e-30:
                mix = rho_w
            else:
                mix = (mob_w * rho_w + mob_g * rho_g) / mob
            w = max(f.cond, 1.0e-30)
            num += w * mix
            den += w
        return num / den if den > 0 else 1000.0

    def before(self, model, dt=None):
        """流动求解前：临时增大井单元 v0，形成体积汇。"""
        cell = self._cell_obj
        if dt is None:
            dt = tfc.get_dt(model)
        if dt <= 0:
            return
        g = cell.get_fluid(0)
        liq = cell.get_fluid(1)
        comps = []
        if liq.component_number > 1:
            comps = [liq.get_component(i).mass for i in range(liq.component_number)]
            m_liq = sum(comps)
        else:
            m_liq = liq.mass
        self._base = (g.mass, m_liq, comps)
        self._v0_base = cell.v0
        rho_mix = self._mixture_density()
        dv = self.rate * dt / rho_mix * self.scale
        if not math.isfinite(dv) or dv < 0:
            dv = 0.0
        self._dv = dv
        cell.v0 = self._v0_base + dv

    def after(self, model, dt=None):
        """流动求解后取走吸入的质量，保留流动求得的井压。

        Modified by Codex, 2026-12-27: 检查倒流，按更新前各相显热混合并累计产出显热。
        """
        if self._base is None:
            return
        if dt is None:
            dt = tfc.get_dt(model)
        cell = self._cell_obj
        g = cell.get_fluid(0)
        liq = cell.get_fluid(1)
        base_g, base_liq, comps = self._base
        dg = g.mass - base_g
        dl = (sum(liq.get_component(i).mass for i in range(len(comps)))
              if comps else liq.mass) - base_liq
        if not math.isfinite(dg + dl) or min(dg, dl) < -1e-10:
            raise RuntimeError(f'井格流入质量异常，气 {dg} kg、水 {dl} kg，请缩小步长重算')
        # 流动求解后的井单元压力（此时 v0 已临时增大）：作为井底流压保留
        p_flow = cell.pre
        # 流动已把来流的温度混入井格。先以全部流入后的质量混合，再让产出
        # 以混合温度离开。若先恢复质量再按岩温覆盖各相，会漏记流体初始显热。
        if dg + dl > 1e-12:
            phases = [g, liq]
            buf = model.temps.get('solid_buffer')
            if buf is not None and self.cell < buf.fluid_number:
                phases.append(buf.get_fluid(self.cell))
            t0 = cell.get_attr(self._tid)
            cap = cell.get_attr(self._mc)
            if t0 is None or cap is None or cap <= 0 or not math.isfinite(t0 + cap):
                raise RuntimeError('井格岩温或热容无效')
            stored = 0.0
            for phase in phases:
                cp = phase.get_attr(self._fc)
                temp = phase.get_attr(self._ft)
                if cp is None or cp <= 0 or temp is None or not math.isfinite(cp + temp):
                    raise RuntimeError('井格相温度或比热无效')
                capacity = phase.mass * cp
                stored += capacity * (temp - t0)
                cap += capacity
            tn = t0 + stored / cap
            self.produced_sensible_j += (dg * g.get_attr(self._fc)
                                         + dl * liq.get_attr(self._fc)) * (tn - 273.15)
            cell.set_attr(self._tid, tn)
            for phase in phases:
                phase.set_attr(self._ft, tn)

        # 恢复井单元质量；v0 调到使当前压力等于 p_flow（而不是回到原值），
        # 这样井单元的物性/相平衡状态是物理的（例如能按井底压力分解自身水合物），
        # 而井单元仍是“流进多少就产走多少”的产出节点。
        g.mass = base_g
        if comps:
            for i, m in enumerate(comps):
                liq.get_component(i).mass = m
        else:
            liq.mass = base_liq
        kk = cell.k
        if kk > 1.0e-30 and math.isfinite(p_flow) and p_flow > 0:
            cell.v0 = max(1.0e-10, cell.fluid_vol - kk * p_flow)
        else:
            cell.v0 = max(1.0e-10, self._v0_base)
        self._base = None
        produced = dg + dl
        self.produced_gas += dg
        self.produced_water += dl
        if self.record:
            self.records.append((tfc.get_time(model), dg / dt if dt > 0 else 0.0,
                                 dl / dt if dt > 0 else 0.0))
        target = self.rate * dt
        if dt > 0 and produced > 1.0e-12:
            ratio = target / produced
            self.scale *= min(1.5, max(0.5, ratio)) ** 0.5
            self.scale = min(5.0, max(0.05, self.scale))

    def attach(self, opts):
        """把 before/after 挂到 tfc.iterate 的选项上。

        - ``before`` 进 ``cond_updaters``（固体弹出之后、流动求解之前）；
        - ``after`` 放在 ``diffusions`` 最前（流动之后、毛管交换之前）。
        """
        opts.setdefault('cond_updaters', []).insert(0, self.before)
        opts.setdefault('diffusions', []).insert(0, self.after)
        return opts
