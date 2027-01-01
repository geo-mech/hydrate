# 数值验证图册

[验证方法与总报告](REPORT.md) · [水合物相变与降压开采](report/hydrate.md) · [TOUGH+HYDRATE 对照](tough_hydrate/README.md) · [步长试验](tough_hydrate/TIME_STEP_STUDY.md)

**基础验证**覆盖 10 组、52 个算例。随包参考运行的 506 项检查均在容差内。点击分组可看全部对照图和判据，点击大图可直接查看代表算例。每个算例页开头有**模型概念示意图**（`model.png`）与**主要参数表**，分组报告各节也嵌入该图。下方逐例列出物理问题和关键结果。

| 分组报告 | 算例 / 检查 | 代表算例 | 参考运行结果 |
|---|---:|---|---|
| [水合物](report/hydrate.md) | 9 / 98 | [降压开采大图](hydrate/drawdown/result.png) | 2400 s 累计产气 0.916963 kg |
| [单相流](report/flow.md) | 8 / 85 | [Stokes 流大图](flow/stokes/result.png) | 速度收敛阶 1.94–1.99 |
| [传热](report/thermal.md) | 5 / 32 | [二维导热大图](thermal/conduction_2d/result.png) | 最细网格误差 0.0117 K |
| [两相流](report/multiphase.md) | 8 / 89 | [水驱油大图](multiphase/buckley_leverett/result.png) | 突破时刻 0.81379 PVI，理论值 0.82843 |
| [组分输运](report/transport.md) | 2 / 16 | [对流与弥散大图](transport/advection_dispersion/result.png) | 剖面最大偏差 5.3×10⁻⁴ |
| [反应与相变](report/chemistry.md) | 4 / 48 | [冰水相变大图](chemistry/ice_water_phase/result.png) | 融化与冻结均达到 273.15 K |
| [物性](report/properties.md) | 3 / 24 | [甲烷密度大图](properties/methane/result.png) | 默认经验式在约 39 MPa 后出现密度下降 |
| [孔隙储量](report/storage.md) | 4 / 30 | [双室采气大图](storage/gas_depletion/result.png) | 末段累计采气量误差 ≤ 8.38×10⁻⁶ kg |
| [动力系统](report/dynsys.md) | 4 / 29 | [单自由度振动大图](dynsys/dyn_oscillator/result.png) | 步长加密后每周期能量损失从 38.85% 降至 3.04% |
| [有限元](report/fem.md) | 5 / 55 | [纯弯梁大图](fem/fem_bending/result.png) | 线性单元位移收敛阶 1.92，应力收敛阶 1.06 |

![十组基础算例的检查数与最大偏差占容差的比例](report/figures/coverage.png)

[查看大图](report/figures/coverage.png) · 每组只画最接近上限的一项。最长的横条为单相流组的 80.3%，表示该项偏差用掉了容差的 80.3%。各项容差不同，不能据此给物理模型的精度排名。

## TOUGH+HYDRATE 外部对照

[15 例完整报告](tough_hydrate/README.md)另行比较 6 个平衡、5 个动力学和 4 个定流量井算例。外部对照不计入上面的 506 项检查。下图中 2Qp 分解释放量偏高，井口甲烷却偏低，两者需要分别核对。

![四个井例的甲烷分解释放、井口甲烷与井口水偏差](tough_hydrate/figures/wells.png)

[井口收支大图](tough_hydrate/figures/wells.png) · [15 例终值与时序大图](tough_hydrate/figures/methane.png) · [3Qp 步长试验](tough_hydrate/TIME_STEP_STUDY.md)

## 单相流与传热

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [达西流与流向反转](flow/darcy_1d/ReadMe.md) | 改变压差方向、消除压差、加倍渗透率 | 正向输运 4.999486 m³，理论值 5 m³ |
| [Stokes 流](flow/stokes/ReadMe.md) | Donea–Huerta 基准、变黏度、三维制造解（含三维 Mesh3 加密阶、三维变黏度）、depth 与无限厚度极限及求解器规模测试 | 速度观测阶 1.94–1.99，压力 1.75–1.98（三维 Mesh3 取三级）；三维 Mesh3 误差与紧凑数组逐位一致；无限厚度三维与二维差 ≤1e-18 m/s |
| [Stokes 方腔输运](flow/stokes_transport/ReadMe.md) | 面流量重建、通量平衡、体积与示踪剂守恒、独立顺序迎风对照 | 独立迎风最大偏差 6.11×10⁻¹⁶；截面净流量 ≤ 4.23×10⁻¹⁶ m³/s |
| [静水柱](flow/hydrostatic/ReadMe.md) | 重力与压力梯度平衡，撤去重力后恢复流动 | 平衡阶段最大压力漂移 2.21×10⁻⁹ Pa |
| [封闭双单元](flow/mass_balance/ReadMe.md) | 质量守恒、连续解与后向欧拉解 | 最大质量残差 4.55×10⁻¹³ kg |
| [可压缩气体一维稳态渗流](flow/compressible_darcy/ReadMe.md) | 从线性初压推进到 p² 线性稳态，核对进出口质量流量 | 稳态压力最大偏差 246 Pa，两端流量与解析解相差约 0.32% |
| [径向非稳态流 Theis 解](flow/theis_radial/ReadMe.md) | 二维径向定产量注入压力升幅 | 500 s 全域最大偏差 7.00×10⁴ Pa（4% 井底尺度内） |
| [层状介质串联](flow/layered_series/ReadMe.md) | 两层不同渗透率/导热系数的稳态串联与界面调和平均 | 压力偏差 0.31 Pa，流量最大相对偏差 6.3×10⁻⁶，两端实测热功率均约 8 W |
| [恒温加热](thermal/conduction_1d/ReadMe.md) | 固定网格，时间步减半 | 时间观测阶 0.990 和 0.979 |
| [一维局部热平衡热前沿](thermal/advection_1d/ReadMe.md) | 恒流量热水注入的对流热前沿速度与能量收支 | 前沿相对误差 2.90%，能量收支相对残差 1.54×10⁻⁸ |
| [二维瞬态导热模态收敛](thermal/conduction_2d/ReadMe.md) | 二维余弦模态的网格加密与观测阶 | 观测阶 1.959 和 1.990，最细网格误差 0.0117 K |
| [绝热杆](thermal/insulated/ReadMe.md) | 固定时间离散，网格加密 | 空间观测阶 1.980 和 1.995 |
| [封闭单元流固换热](thermal/heat_exchange/ReadMe.md) | 温差衰减、能量守恒 | 最大能量残差 4.51×10⁻¹⁰ J |

## 两相流与组分输运

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [注油与注水的物性和收支](multiphase/injection/ReadMe.md) | 直接调用驱替示例，检查注入器选相 | 注入 1 L 油为 0.05 kg，1 L 水为 1 kg |
| [两相三组分输运与守恒](multiphase/components/ReadMe.md) | 分组分核算两端质量、来油组成及首步/后续累计输运量 | 各组分最大质量残差 8.53×10⁻¹⁴ kg，瞬态输运最大相对偏差 3.43×10⁻⁸ |
| [一维被动示踪剂突破](multiphase/tracer_breakthrough/ReadMe.md) | 单相对流前缘位置与 1 PVI 突破 | 前缘最大相对误差 1.05%，实测 1 PVI 时末单元体积分数 0.511 |
| [相对渗透率与分流量](multiphase/fractional_flow/ReadMe.md) | 两相流量与含水率 | 21 个取样点的最大含水率误差 1.15×10⁻⁹ |
| [一维 Buckley–Leverett 水驱油](multiphase/buckley_leverett/ReadMe.md) | 剖面、前缘、突破时刻与突破后 Welge 含水率/平均饱和度 | 160 单元突破于 0.81379 PVI，理论值 0.82843；1.2/1.5 PVI 指标与 Welge 解最大偏差 1.13/1.37 个百分点 |
| [密度差驱动的重力分异](multiphase/segregation/ReadMe.md) | 翻转、撤去重力，按准不可压解核对分异速率 | 10000 s 下端水饱和度偏差 1.14×10⁻⁴ |
| [异质单元的毛管压力平衡](multiphase/capillary/ReadMe.md) | 两条不同的毛管压力曲线 | 平衡油饱和度为 2/3 和 1/3 |
| [两相变黏度 Stokes 方腔](multiphase/stokes_2ph/ReadMe.md) | 变黏度闭环守恒、均匀两相不变性、低 Courant 顺序迎风对照 | 低 Courant 顺序迎风最大偏差 4.24×10⁻¹⁶；等黏度与均匀两相流场变化 0 |

## 组分输运：分子扩散与对流-弥散

[组分输运专题](transport/ReadMe.md)检验浓度梯度驱动的分子扩散及流动与扩散的耦合。扩散浓度按质量分数定义，面导流系数与物理扩散系数的换算见算例说明。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [一维溶质分子扩散](transport/solute_diffusion/ReadMe.md) | 浓度阶梯的 Fick 扩散、通量换算与守恒 | 3×10⁵ s 剖面最大偏差 3.50×10⁻⁴，溶质质量残差 8.9×10⁻¹⁶ kg |
| [一维对流-弥散](transport/advection_dispersion/ReadMe.md) | Ogata–Banks 瞬态剖面、前缘位置与组分守恒 | 两时刻剖面最大偏差 5.3×10⁻⁴，前缘相对误差 5.8×10⁻⁴ |

## 甲烷和二氧化碳水合物相变

前六个算例关闭输运单独检查局部反应。后两个在[相同的三相物性和计量关系](hydrate/ReadMe.md)下引入渗流、导热、流固换热和井端采出。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [相平衡与反应方向](hydrate/equilibrium/ReadMe.md) | 双向插值、反应方向和开关 | 平衡时最大反应量 1.42×10⁻¹⁴ kg |
| [二氧化碳相平衡与插值方向](hydrate/co2_equilibrium/ReadMe.md) | 22 点原表、双向插值、内核速率及反应方向 | 速率最大偏差 1.93×10⁻¹³ s⁻¹，生成与分解方向正确 |
| [恒温浴下的分解与生成](hydrate/mass/ReadMe.md) | 两种水合数、三种限量物质 | 各相质量变化最大偏差约 1.14×10⁻¹³ kg |
| [二氧化碳封闭单元相变](hydrate/co2_mass/ReadMe.md) | 气相/水相限量生成与固相限量分解 | 各相质量变化最大偏差 1.4×10⁻¹³ kg，供热偏差 5.1×10⁻⁶ J |
| [绝热封闭单元分解](hydrate/adiabatic/ReadMe.md) | 分解量、温降、升压与吸热 | 初始过热 2 K 时分解 0.83027 kg，降温 0.60792 K |
| [分解与再生成循环](hydrate/cycle/ReadMe.md) | 独立平衡解逐次核对十次加热分解、撤热再生成及加热末温压 | 循环末最大质量漂移 3.13×10⁻¹³ kg，加热末分解量最大偏差 2.70×10⁻¹³ kg |
| [变密度甲烷水合物相变](hydrate/variable_density/ReadMe.md) | 密度随温压更新的封闭单元平衡，三个热脉冲及 1 MJ 加密步长；仅末段平衡验收，0–10 s 早期瞬态未收敛 | 末段分解量最大偏差 3.07×10⁻⁵ kg，末段压力最大偏差 11.88 Pa |
| [一维降压开采](hydrate/drawdown/ReadMe.md) | 压力扩散解析解、井端计量与热量收支 | 40 个单元、步长 10 s，2400 s 累计产气 0.916963 kg |
| [网格与时间步敏感性](hydrate/convergence/ReadMe.md) | 加密网格、缩小时间步并独立核对耦合产量 | 末两级采气量相对差为 1.10% 和 0.93%，三项时间外推量相对独立解偏差均小于 0.036% |

## 化学反应、溶解与冰-水相变

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [恒速不可逆反应动力学](chemistry/reaction_kinetics/ReadMe.md) | 定温恒速反应的线性质量变化、计量与方向开关 | 10 s 剩余反应物偏差 3.8×10⁻⁷ kg，总质量残差 0 |
| [绝热吸热反应的温降与能量守恒](chemistry/reaction_heat/ReadMe.md) | 绝热批式的线性失重、流体温降与显热-反应热收支 | 10 s 温降 1.25 K，绝热能量最大残差 5.7×10⁻⁸ J |
| [封闭单元的溶解度平衡](chemistry/dissolution_equilibrium/ReadMe.md) | 未饱和溶解、过饱和析出与溶质不足的溶解度上限 | 终态质量偏差 ≤7×10⁻⁹ kg，三组总质量残差 4.3×10⁻¹⁴ kg |
| [冰-水绝热融化与冻结](chemistry/ice_water_phase/ReadMe.md) | 两相封闭单元的潜热、显热平衡与可逆性 | 268/278 K 初态均达 273.15 K；总质量残差 1.1×10⁻¹³ kg，能量残差 4.4×10⁻⁷ J |

## 物性与状态更新

[物性专题](properties/ReadMe.md)将代码实现检查与外部数据对照分开。命令行的 `PASS` 只针对列出的数值判据，模型偏差与适用性警告另行输出。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [甲烷物性](properties/methane/ReadMe.md) | 插值、参考物性和高压变化趋势 | 默认经验式在约 39.068 MPa 后密度随压力下降 |
| [水和水合物物性](properties/water_hydrate/ReadMe.md) | 液态水、固相常数与外部参考 | 680 个点上水黏度相对 NIST 表最大绝对偏差 15.38% |
| [封闭气体](properties/closed_gas/ReadMe.md) | 温度阶跃后压力与密度的自洽性 | 末 20 步最大压力偏差 52.5 Pa |

## 孔隙储量与导流反馈

[孔隙储量专题](storage/ReadMe.md)检验给定孔隙模型下的渗流响应。孔隙模量只控制局部储量，算例没有求解骨架应力和位移。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [压缩与回弹](storage/pore_cycle/ReadMe.md) | 零压孔隙体积变化和定质量压力响应 | 循环结束后压力偏移小于 10⁻⁸ Pa |
| [压力扩散](storage/pore_diffusion/ReadMe.md) | 三组孔隙模量的压力剖面和累计出水量 | 40 分钟后最大压力误差 249 Pa |
| [甲烷降压](storage/gas_depletion/ReadMe.md) | 变密度甲烷在两室间转移的平衡压力与采出量 | 末段累计采气量最大误差 8.38×10⁻⁶ kg 以内 |
| [固相占位](storage/conductance/ReadMe.md) | 有无导流曲线时的导流能力 | 固相占 75% 时，指定曲线趋于 6.25%，省略曲线保持 100% |

## DynSys 动力系统

[DynSys 专题](dynsys/ReadMe.md)直接构造质量、受力和初始状态，分别对比连续解析解与离散方程。有限元单元刚度和网格组装另见下一节。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [自由运动与分段恒力](dynsys/dyn_free/ReadMe.md) | 平移、加载、卸载、反向加载 | 最大位置误差 1.31×10⁻¹⁴ m |
| [单自由度振动](dynsys/dyn_oscillator/ReadMe.md) | 数值耗散与时间步收敛 | 每周期 40 步加密到 640 步，能量损失从 38.85% 降到 3.04% |
| [多自由度组装](dynsys/dyn_chain/ReadMe.md) | 叠加、合并、质心和总动量 | 总动量最大偏差 2.11×10⁻¹⁵ kg·m/s |
| [大质量约束](dynsys/dyn_support/ReadMe.md) | 有限质量支座漂移与静力极限 | 支座质量 10²⁰ kg、步长 1000 s 时自由度静位移最大误差 2.20×10⁻⁸ m |

## 小变形线弹性有限元

[有限元专题](fem/ReadMe.md)覆盖 10 种实体与平面单元。旋转、倾斜或畸变网格可能受形函数梯度变换修正影响，建议复算旧结果。

| 算例 | 核对什么 | 参考运行的关键结果 |
|---|---|---|
| [刚度与刚体运动](fem/fem_rigid/ReadMe.md) | 刚度谱、平移和微小转动 | 转动应变能绝对值最大 1.95×10⁻¹² J |
| [常应变与能量](fem/fem_affine/ReadMe.md) | 张量参考解和刚度矩阵能量 | 能量最大相对误差 1.33×10⁻¹⁵ |
| [平面拉压](fem/fem_plane/ReadMe.md) | 平面应力和应变、泊松效应 | 全节点最大位移误差 2.04×10⁻¹² m |
| [三维拉压](fem/fem_solid/ReadMe.md) | 四面体和六面体、反力和能量 | 轴向反力最大偏差 5.43×10⁻⁴ N |
| [矩形梁纯弯曲](fem/fem_bending/ReadMe.md) | 线性应力梯度、二次单元精确性与线性单元收敛阶 | 二次单元误差 ≤1.2×10⁻¹²，线性单元位移/应力收敛阶 1.92/1.06 |

## 复算

安装包含本子包的 IggHydrate，或在含 `zmlx/` 的源码目录运行下列命令。需要可加载的计算内核、NumPy 和 SciPy，导图还需 Matplotlib。

```bash
python -m zmlx.verifications
python -m zmlx.verifications --list
python -m zmlx.verifications --case darcy
python -m zmlx.verifications --case injection buckley_leverett
python -m zmlx.verifications --case hydrate_equilibrium co2_equilibrium hydrate_mass co2_mass hydrate_adiabatic hydrate_cycle
python -m zmlx.verifications --case hydrate_drawdown hydrate_convergence
python -m zmlx.verifications --case methane water_hydrate closed_gas
python -m zmlx.verifications --case pore_cycle pore_diffusion gas_depletion conductance
python -m zmlx.verifications --case dyn_free dyn_oscillator dyn_chain dyn_support
python -m zmlx.verifications --case fem_rigid fem_affine fem_plane fem_solid fem_bending
python -m zmlx.verifications --case layered_series solute_diffusion advection_dispersion
python -m zmlx.verifications --case reaction_kinetics reaction_heat dissolution_equilibrium ice_water_phase
python -m zmlx.verifications --case conduction insulated thermal_advection --output my_results
```

第一条运行全部算例。单独运行一个算例时会打印每项实测值和允许偏差。所有选中算例通过返回 0，超限或运行异常返回非零值。命令关闭当前进程的内核并行，不需要打开界面。

默认只打印结果。指定 `--output` 后，每个通过的算例写入单独的新目录，如 `my_results/conduction/`。如果目标算例目录已存在，换一个输出位置即可。安装目录里的参考文件不会被更新。

- `result.json` 含环境、输入、判据和绘图数据。每项按 `abs(value - expected) <= tolerance` 判定，已取绝对误差的指标以 0 为参考值。非有限值、意外缩步或没有判据均视为失败。
- `result.png` 使用该次计算的采样值生成。对数图的虚线表示理论斜率，位置为方便比较而平移。
- 程序独立计算参考解，不读取随包的结果作为通过条件。不同机器的浮点末位可能不同。检查跨版本兼容性时仍要在相同条件下直接比较两次计算。

## 容差来源与裕度

判据容差分为五类：解析解或独立参考、守恒或恒等、离散一致性或收敛阶、实现或查表一致性、经验验收或模型近似。前三类按浮点舍入、解析对照或离散对照留余量；经验验收阈值用于有限边界、物性表离散或有限时长近似，要求相对参考运行保留倍级裕度。2026-12-21 对新增算例前的 271 项做了“实际误差 / 允许容差”审计：198 项不超过 10%，原 7 项超过 80% 的贴边经验阈值已调整到约 2 倍裕度（涉及 darcy、mass_balance、conduction、insulated、hydrate_mass、gas_depletion，实测值不变）。

## 结果适用范围

参考数据采集于 2026-12-21，Windows x64，Python 3.13.13，内核构建号 261211，关闭并行。单相流与传热的 44 项检查使用 zmlx 1.9.90，两相流算例最初 51 项检查使用 zmlx 1.9.92（增加示踪剂、扩展 Buckley–Leverett 和新增瞬态判据后，当时共 78 项）。水合物单元的 27 项检查使用 zmlx 1.9.93，一维降压柱的 29 项检查使用 zmlx 1.9.94，物性专题的 24 项检查使用 zmlx 1.9.95，孔隙储量的 30 项检查使用 zmlx 1.9.96，DynSys 的 29 项检查使用 zmlx 1.9.97。有限元原有的 37 项检查使用含梯度修正的开发代码（采集时版本标识仍为 1.9.97）。上述六个算例在容差审计后已用 zmlx 1.9.99 重新导出（仅放宽经验容差）。第一批新增的传热、两相流、水合物与化学反应 4 个算例（29 项检查）使用 zmlx 1.9.103；第二批新增的流动与传热 3 个算例最初使用 zmlx 1.9.104（15 项检查），其中可压缩气体达西算例从 4 项扩至 8 项后已重新导出（采集时版本标识为 1.9.107）；第三批新增的溶质扩散、绝热反应热、纯弯梁 3 个算例和扩展后的 Buckley–Leverett（合计 51 项检查：6+15+18+12）使用 zmlx 1.9.105；第二梯队新增的层状串联、对流-弥散、溶解度平衡与冰-水相变 4 个算例（32 项检查：6+7+9+10）使用 zmlx 1.9.106。示踪剂、热对流及冰水相变算例修订后已重新导出，分别为 8、5、14 项检查（采集时版本标识为 1.9.107）。二氧化碳水合物的相平衡和封闭单元算例分别为 13 和 7 项检查，使用修订后的验证代码重新导出（采集时版本标识为 1.9.108）。封闭甲烷、双室采气、层状介质、溶质扩散、对流弥散及绝热反应热六例在独立参考计算修订后重新导出（版本标识 1.9.108）。两相三组分算例增加瞬态输运独立对照后重新导出，现共 11 项检查（采集时版本标识 1.9.108）。水合物分解与再生成循环算例增加独立平衡对照后重新导出，现共 10 项检查（采集时版本标识 1.9.108）。变密度甲烷与水合物相变算例新增 15 项检查（采集时版本标识 1.9.109）。各算例的 JSON 记录内核 SHA-256 及依赖版本，便于核对复算环境。2026-12-26：17 个原为旧内核（261211）快照的算例（`buckley_leverett`、`co2_mass`、`conduction`、`darcy`、`hydrate_adiabatic`、`hydrate_convergence`、`hydrate_cycle`、`hydrate_drawdown`、`hydrate_mass`、`hydrate_variable_density`、`hydrostatic`、`ice_water_phase`、`insulated`、`pore_cycle`、`reaction_heat`、`theis_radial`、`thermal_advection`）在 zmlx 1.10.13、内核构建 261226、Python 3.13.2 / NumPy 2.4.0rc1 下重新导出，判据参考与容差不变，131 项数值的变化均在旧容差内（见 `zmlx/data/KNOWN_ISSUES.md` 第 4 节）；同日新增的 `stokes`（32 项，含 1.10.14 增设的三维变黏度与 depth 极限 7 项）、`stokes_transport`（9 项）、`stokes_2ph`（11 项，含 1.10.14 增设的流场相对初值变化经验判据）分别由 zmlx 1.10.9、1.10.11、1.10.14 采集。

容差仅适用于所列模型、边界、网格和时间步。网格宽度或时间步减半时，观测阶按 `log₂(E粗 / E细)` 计算，E 是对应的最大绝对误差。注入、毛管平衡、水合物、封闭气体和孔隙储量算例调用 `tfc.iterate`，其余算例分别检验单项过程。一维降压开采采用恒物性模型。变物性甲烷的验证覆盖封闭单元、双室降压和变密度水合物封闭相变，尚未覆盖变密度水合物降压开采、完整的热流固化学耦合、并行一致性或与现场数据的符合程度。
