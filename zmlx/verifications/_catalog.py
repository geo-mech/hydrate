"""验证算例目录，按需加载实际计算程序。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 登记六个两相流验证。
Modified by Codex, 2026-12-21: 登记甲烷水合物的四项单元验证。
Modified by Codex, 2026-12-21: 登记一维降压开采及离散敏感性验证。
Modified by Codex, 2026-12-21: 登记物性对照及封闭气体算例。
Modified by Codex, 2026-12-21: 登记孔隙储量及导流反馈算例。
Modified by Codex, 2026-12-21: 登记 DynSys 的四个基础算例。
Modified by Codex, 2026-12-21: 登记有限元单元与组装算例。
Modified by WorkBuddy, 2026-12-21: 登记第三批与第二梯队验证算例。
Modified by DeepSeek, 2026-12-22: 登记变密度甲烷水合物封闭单元算例。
Modified by Codex, 2026-12-26: 登记 Stokes 解析解与网格加密验证。
Modified by WorkBuddy, 2026-12-26: 登记两相变黏度 Stokes 方腔耦合算例。
"""

from importlib import import_module

from zmlx.verifications._checks import Case

CASES = {
    "darcy": ("flow.darcy_1d", "达西流与流向反转"),
    "stokes": ("flow.stokes", "Stokes 流的 Donea–Huerta 基准与三维制造解"),
    "stokes_transport": ("flow.stokes_transport", "Stokes 方腔流驱动示踪剂输运与守恒"),
    "hydrostatic": ("flow.hydrostatic", "静水柱与撤去重力对照"),
    "mass_balance": ("flow.mass_balance", "封闭双单元压力弛豫"),
    "compressible_darcy": ("flow.compressible_darcy", "可压缩气体一维稳态渗流"),
    "theis_radial": ("flow.theis_radial", "径向非稳态流 Theis 解"),
    "layered_series": ("flow.layered_series", "层状介质串联的稳态渗流与导热"),
    "conduction": ("thermal.conduction_1d", "恒温加热与时间收敛"),
    "insulated": ("thermal.insulated", "绝热杆与空间收敛"),
    "heat_exchange": ("thermal.heat_exchange", "封闭单元流固换热"),
    "thermal_advection": ("thermal.advection_1d", "一维局部热平衡热前沿"),
    "conduction_2d": ("thermal.conduction_2d", "二维瞬态导热模态收敛"),
    "injection": ("multiphase.injection", "注油与注水的物性和收支"),
    "components": ("multiphase.components", "两相三组分输运与守恒"),
    "tracer_breakthrough": ("multiphase.tracer_breakthrough", "一维被动示踪剂突破"),
    "fractional_flow": ("multiphase.fractional_flow", "相对渗透率与分流量"),
    "buckley_leverett": ("multiphase.buckley_leverett", "一维 Buckley–Leverett 水驱油"),
    "segregation": ("multiphase.segregation", "密度差驱动的重力分异"),
    "capillary": ("multiphase.capillary", "异质单元的毛管压力平衡"),
    "stokes_2ph": ("multiphase.stokes_2ph", "两相变黏度 Stokes 方腔的显式耦合"),
    "solute_diffusion": ("transport.solute_diffusion", "一维溶质分子扩散"),
    "advection_dispersion": ("transport.advection_dispersion", "一维对流-弥散 Ogata-Banks 解"),
    "hydrate_equilibrium": ("hydrate.equilibrium", "甲烷水合物相平衡与反应方向"),
    "co2_equilibrium": ("hydrate.co2_equilibrium", "二氧化碳水合物相平衡与插值方向"),
    "co2_mass": ("hydrate.co2_mass", "二氧化碳水合物封闭单元相变"),
    "hydrate_mass": ("hydrate.mass", "恒温浴下的水合物分解与生成"),
    "hydrate_adiabatic": ("hydrate.adiabatic", "绝热封闭单元分解与温降"),
    "hydrate_cycle": ("hydrate.cycle", "水合物分解与再生成循环"),
    "hydrate_variable_density": ("hydrate.variable_density", "变密度甲烷水合物封闭单元相变"),
    "hydrate_drawdown": ("hydrate.drawdown", "一维降压开采与井端收支"),
    "hydrate_convergence": ("hydrate.convergence", "降压开采的网格与时间步敏感性"),
    "reaction_kinetics": ("chemistry.reaction_kinetics", "恒速不可逆反应动力学"),
    "reaction_heat": ("chemistry.reaction_heat", "绝热吸热反应的温降与能量守恒"),
    "dissolution_equilibrium": ("chemistry.dissolution_equilibrium", "封闭单元的溶解度平衡与析出"),
    "ice_water_phase": ("chemistry.ice_water_phase", "冰-水绝热融化与冻结的能量平衡"),
    "methane": ("properties.methane", "甲烷物性与高压适用范围"),
    "water_hydrate": ("properties.water_hydrate", "液态水与甲烷水合物物性"),
    "closed_gas": ("properties.closed_gas", "封闭单元的甲烷压力与密度自洽性"),
    "pore_cycle": ("storage.pore_cycle", "封闭孔隙的压缩与回弹"),
    "pore_diffusion": ("storage.pore_diffusion", "孔隙模量与压力扩散"),
    "gas_depletion": ("storage.gas_depletion", "甲烷降压与有限容积采气"),
    "conductance": ("storage.conductance", "固相占位与导流能力"),
    "dyn_free": ("dynsys.dyn_free", "DynSys 自由运动与分段恒力"),
    "dyn_oscillator": ("dynsys.dyn_oscillator", "DynSys 单自由度振动与数值耗散"),
    "dyn_chain": ("dynsys.dyn_chain", "DynSys 多自由度组装与动量守恒"),
    "dyn_support": ("dynsys.dyn_support", "DynSys 大质量约束与准静力平衡"),
    "fem_rigid": ("fem.fem_rigid", "有限元刚度矩阵与刚体运动"),
    "fem_affine": ("fem.fem_affine", "有限元常应变、应力与应变能"),
    "fem_plane": ("fem.fem_plane", "平面拉压与泊松效应"),
    "fem_solid": ("fem.fem_solid", "三维单轴拉压与支座反力"),
    "fem_bending": ("fem.fem_bending", "纯弯梁的线性应力场与网格收敛"),
}


def evaluate(name):
    """运行一个已登记的算例，保留执行异常及已完成的判据。

    Created by Codex, 2026-12-21
    """
    module, title = CASES[name]
    case = Case(name, title)
    return case.run(lambda c: import_module(f"zmlx.verifications.{module}.main").solve(c))
