# TOUGH+HYDRATE 15 个随包算例在 zmlx 中的复刻尝试（外部工作目录）

[验证图册](../ReadMe.md) · [15 例对照与曲线](README.md) · [井口收支](README.md#井口收支复核)

> ⚠️ 本文件是**外部工作阶段的原始过程记录**，其中的 `D:\AI_Workspace\zml\hydrate_bench` 是当时的临时工作
> 目录、`C:/Users/zhaob/...` 是本机路径；当前仓库内的版本、用法与交接信息以同目录 `README.md` 和
> `HANDOFF.md` 为准。

- 工作目录：`D:\AI_Workspace\zml\hydrate_bench`（**仓库之外，未写回仓库**）
- zmlx 来源（只读导入）：`C:/Users/zhaob/OneDrive/MyProjects/zml/projects/zml`，版本 `1.10.9`
- 参考程序：复制自 `C:/Users/zhaob/Desktop/TOUGH-Hydrate/build/TH.exe`，在 `ref/runs/` 下自行重跑 15 个随包算例（15/15 成功）
- Python：`D:/WinPython/WPy64-31520/python/python.exe`

## 1. 目录与复现

```
D:\AI_Workspace\zml\hydrate_bench
├─ ref/TH.exe, ref/inputs/, ref/runs/<case>/    # 参考可执行文件、输入、参考运行输出
├─ scripts/
│  ├─ z_common.py     # 读取 T+H Hydrate_Status / 终态单元表
│  ├─ z_cap.py        # T+H van Genuchten 毛管曲线 -> tfc._cap 设置（尝试用）
│  ├─ z_1T.py         # Test_1T（含通用 T+H kr 曲线 th_kr()）
│  ├─ z_1P.py         # Test_1P / Test_1P_ice 共用
│  ├─ z_1TbS.py       # Test_1TbS（含盐、生成水合物）
│  ├─ z_3T.py         # Test_3T（1D 径向热激）
│  ├─ collect.py      # 汇总 4 个 1D 算例 -> results/summary.json
│  └─ plot_compare.py # -> results/figs/compare_profiles.png
├─ results/summary.json, results/figs/, results/z_3T_cfl1.log
```

```bash
cd D:\AI_Workspace\zml\hydrate_bench
set PYTHONPATH=C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml
python scripts\ref_run.py          # 可选：重跑参考算例
python scripts\collect.py          # 跑 1T/1P/1P_ice/1TbS 并写 summary.json（约 18 s）
python scripts\plot_compare.py     # 剖面图
python scripts\z_3T.py cfl=1.0     # 3T，约 55k 步 / 115 s
```

## 2. zmlx 模型与 T+H 输入的对应关系

| T+H 输入 | zmlx 实现 | 说明 |
|---|---|---|
| 岩性：`ρ_r=2600, c_r=1000, φ=0.3, k=2.96e-13, kt=3.1` | `porosity=0.3, perm=2.96e-13, heat_cond=3.1, pore_modulus=1e8` | 渗透率/热导/孔隙压缩性直接对应 |
| 岩石体积热容 | `denc=1.82e6` | T+H 的 density/specific-heat 是**颗粒**物性，体积热容要乘 `(1-φ)`：0.7×2600×1000。用 2.6e6 会让 1T/1P 偏慢（1T 释放量 -5.6% → 改 1.82e6 后 +1.0%） |
| 固定 P/T 边界单元（ELEME 中 `ina`/带 `*` 的单元） | 边界格：`porosity=1e10`（压力近似固定）+ `denc=1e20`（温度固定）+ 初始 `s/T/p` | 与仓库 `prod_v2.py` 的边界约定一致 |
| RPCAP 相渗 type 9 | `kr=[(0, s, kg), (1, s, kw)]`，`kg=clamp((s-0.02)/(1-0.12))^3`，`kw=clamp((s-0.12)/(1-0.12))^3` | 由 `T+C 手册 §6.3.1.9` 还原；核内用 `v_fid/Σv`（含固体），与 T+H 的 OPM 模型一致 |
| 水合物平衡反应 | `hydrate.create_kwargs` 默认反应（`ch4_hydrate` 相平衡表即取自 T+H 手册，`heat=437 kJ/kg`） | 与 T+H 的 `Reactn_Heat≈418 kJ/kg` 同量级（差 4.5%） |
| 冰相变 | 默认反应列表含 `h2o_ice` 相变 | 1P_ice 直接可用 |
| 盐（NaCl） | `has_inh=True`，`s` 中加 `'inh'`（体积分数 `X/2.165`），`sol_dt=0` | 平衡温度偏移用 `zmlx.reactions.alpha.salinity` 曲线 |
| CH4/H2O 物性适用范围 | `ch4_def/h2o_def` 把采样域扩到 270–350 K、0.1–45 MPa | 默认域（270–290 K、1–40 MPa）在 45 ℃ 边界处会被夹到端点 |
| van Genuchten 毛管压力（RPCAP type 7） | **无法等效复刻**：试了 `tfc._cap.add_setting`，但它是“两流体按系列导流交换体积”，且饱和度按 `v_水/(v_水+v_气)`（不含固体），实测对结果几乎无影响 | 内核流动物理里没有相压力偏移 `P_l = P - Pc(S_l)`；这是目前最大的能力缺口 |

## 3. 已实现算例的定量对照

### 3.1 Test_1T（1D 热激，平衡，0.5 水合物，45 ℃ 温水边界，2.546 d）

| 指标 | zmlx | T+H | 偏差 |
|---|---|---|---|
| 剩余水合物 | 39.05 kg | 40.33 kg | −3.2% |
| 累计释放 CH4 | 12.76 kg | 12.63 kg | +1.1% |
| 终态温度（10 格） | — | — | RMSE 0.18 K，最大 0.33 K |
| 终态 S_hyd（10 格） | — | — | RMSE 0.010，最大 0.026（前缘位置一致，第 8 格） |

结论：**热传导控制的一维平衡热激算例复刻很好**（累计量 1% 级、温度 0.2 K 级、前缘位置一致）。残余差异：zmlx 近边界气相饱和度明显更高（0.32 vs T+H 0.08），即缺少毛管压力导致的水相回吸/相分布差异；总产气量受此影响很小。

### 3.2 Test_1P（1D 降压，平衡，初温 7.2 ℃（手册未写，输入为 7.20），边界 2.7 MPa/1 ℃，10 d）

| 指标 | zmlx | T+H | 偏差 |
|---|---|---|---|
| 剩余水合物 | 92.30 kg | 69.07 kg | +33.6% |
| 累计释放 CH4 | 5.89 kg | 8.80 kg | −33.1% |
| 终态温度 | — | — | RMSE 0.15 K（两者都接近 2.7 MPa 平衡温度） |
| 终态 S_hyd | — | — | RMSE 0.165（T+H 近边界 1–3 格已解离完，zmlx 几乎均匀解离） |

根因诊断（已核对压力场）：zmlx 终态压力 2.89→2.79 MPa（边界 2.70），T+H 几乎均匀 2.704–2.706 MPa。T+H 近边界水饱和度 0.95（毛管压力把水从边界吸入柱子），zmlx 近边界水只 0.48–0.51 且气相滞留（SG≈0.2 → 气相/水相渗低）导致压力降不下来、解离被抑制。**这是缺少毛管压力的直接后果，不是时间步问题**（时间步加密结果不变）。

### 3.3 Test_1P_ice（1D 降压到 0.5 MPa，平衡，出现冰，10 d）

| 指标 | zmlx | T+H | 偏差 |
|---|---|---|---|
| 剩余水合物 | 0 kg | 0 kg | 都完全解离 |
| 累计释放 CH4 | 17.801 kg | 17.847 kg | −0.26% |
| 终态温度 | — | — | RMSE 0.12 K |
| 终态水合物/冰存在范围 | 冰在 9 格（2–10） | 冰在 6 格（5–10） | 总量接近但冰的分布更平滑、更靠近边界 |

结论：**总产气与温度吻合到 0.3% / 0.1 K 级**；冰的空间分布形态差异仍源于缺少毛管压力（以及 T+H 分段式离解前缘的离散效应）。

### 3.4 Test_1TbS（1D 冷却生成水合物，平衡，含 NaCl 1e-3，8.5 ℃ → 冷端 1.2 ℃；对比到 T+H 实际终止时刻 329.3 d）

| 指标 | zmlx | T+H | 偏差 |
|---|---|---|---|
| 生成水合物质量 | 73.37 kg | 111.76 kg | −34.4% |
| 消耗 CH4 | 9.47 kg | 14.44 kg | −34.4% |
| 终态温度 | — | — | RMSE 0.44 K |
| 终态 S_hyd | — | — | RMSE 0.228；zmlx 水合物只在 1–4 格，T+H 到 5 格且冷端 SH 0.82–0.89 |
| 冷端盐浓度 X_inh | 0.070（1 格） | 0.0178 | zmlx 水被耗尽（Sw→0.007），盐高度浓缩 |

根因：生成水合物向右侧恒压边界吸水（T+H 水量守恒下靠毛管吸力持续供水，盐被稀释）；zmlx 无毛管吸力，水几乎不流动，只能消耗格子内初始水，导致生成量少、盐浓缩更厉害。**定性复现（生成放热、盐浓缩、生成局限于冷端），定量差约 1/3。**

### 3.5 Test_3T（1D 径向 32 格，热激，平衡，内边界 4.51 MPa/45 ℃，初始 9.11 MPa/SH=0.5/12 ℃，4.705 d，cfl=1.0）

| 指标 | zmlx | T+H | 偏差 |
|---|---|---|---|
| 初始水合物 | 4.334e7 kg | 4.344e7 kg | — |
| 剩余水合物 | 4.280e7 kg | 4.311e7 kg | −0.7%（但总分解量只占 0.1% 级，此指标不敏感） |
| 累计释放 CH4 | 6.94e4 kg | 4.21e4 kg | +65% |
| 解离区范围 | SH=0 到 r≈1.14 m | SH=0 到 r≈0.34 m | 解离前缘约远 3 倍 |
| 近边界温度 | r=0.06 m 处 22.3 ℃ | 8.1 ℃ | zmlx 近边界明显偏热 |
| 终态剖面（31 格） | — | — | T RMSE 3.32 K；S_hyd RMSE 0.128 |
| 压力剖面 | 4.74→9.12 MPa | 4.77→8.99 MPa | 基本一致 |

说明：径向网格（`create_cylinder` 1D 环）与参考几何一致；zmlx 自动步长被 CFL 限制在约 7.5 s（T+H 34 步走完 4.7 d），需约 5.5 万步/115 s；加密（cfl 1 vs 10）终态一致，说明不是时间步误差。差异集中在近井解离前缘与温度：T+H 的能量/相变耦合方式（隐含 Newton + 26 相态切换）及 T+H 的 CH4 溶解/热力学细节与 zmlx 的“64 步二分平衡反应 + 算子分裂”不同，导致热量分配不同。**定性正确（压力/温度/相分布形态），累计产气 +65%、前缘偏大。**

### 3.6 剖面图

（图 `compare_profiles.png` 属外部工作阶段产物，原在临时目录
`D:\AI_Workspace\zml\hydrate_bench\results\figs\`，不随本目录入库。）

## 4. 其余 10 个算例的现状与阻塞点

| 算例 | 状态 | 阻塞点/建议 |
|---|---|---|
| Test_1Tk / 1Pk / 1TbSk / 1TbSk2 / 3Qpk / VBk | 未实现 | 动力学反应：Kim-Bishnoi 型 `Q_H=-K0·exp(-ΔEa/RT)·F_A·A(S_H)·(f_eq-f)`，取决于 P、T、S_H；zmlx 反应速率只接受 `t2q(dT)` 一维曲线，无法表达 SH^(2/3) 面积因子和逸度差。可用等效 `t2q(dT)` 近似（每个算例单独标定斜率），但只能定性 |
| Test_2Qp / 3Qp / 2D | 未实现 | 定质量流量井（`GENER COM1 -Q`，按流度分配气/水）：zmlx `tfc.prods` 只能定压生产、`injectors` 只能注入（value>0）；需在外部脚本里用 slot 回调按流度从井格移除质量。2D 2500 格还需评估耗时 |
| Test_VB / VBk | 未实现 | 瞬态边界 P(t)、T(t)（T 2→1 ℃，P 3.5→2.7 MPa）：`prods` 支持 P(t)，T(t) 可用分段推进 + 改边界格 `temperature` 属性实现；VB 先做，VBk 仍需动力学 |
| Test_2D | 未实现 | 同 2Qp 的定流量井 + 50×50 网格 |
| Test_3Qpk | 未实现 | = 3Qp 网格 + 定流量井 + 井筒加热（`GENER HEAT 6 kW`），需先解决定流量井 |
| Test_1TbSk2 | 未实现 | 4 组分/5 方程（盐水 + 动力学 + 4.5 ℃） |

## 5. 结论

1. **能复刻的**：以热传导为主、边界条件简单的 1D 平衡算例复刻得好——`Test_1T`（产气 +1.1%，温度 RMSE 0.18 K，SH RMSE 0.010）、`Test_1P_ice`（产气 −0.26%，温度 RMSE 0.12 K）；总水合物质量尺度上的 `3T` 也在 1% 内。
2. **偏差大的**：流动/相分布由毛管压力主导的算例（`1P` −33%、`1TbS` −34%）和近井强压力梯度算例（`3T` 累计产气 +65%）。统一根因是 **zmlx 内核没有把相间毛管压力纳入流动势**；Python 层的 `tfc._cap` 是“两相交换体积”的近似，不能替代。盐度反应、冰相变、T+H 相渗曲线、边界格处理都已可用且验证有效。
3. **额外发现（供后续写回仓库时参考）**：
   - T+H 的 `denc` 必须按 `(1-φ)ρ_r c_r` 换算（1.82e6），不是 2.6e6；
   - 用 `ch4_def/h2o_def` 扩展物性插值域可避免 45 ℃ 边界处的端点夹取；
   - 大范围径向网格上 zmlx 自动步长会被近边界 CFL 压到 ~7.5 s/步（T+H 同算例 34 步），可接受但需知道耗时；
   - zmlx 的 `_cap` 机制在 `hydrate.create_kwargs(caps=...)` 里会被 `_opt.create_opts` 内置的 `caps=[]` 顶掉（TypeError: multiple values），只能在 `tfc.create` 之后手动调用 `zmlx.tfc._cap.add_setting`。
4. **下一步建议**（等主仓库可写回时）：
   - 先决定是否补“相压力毛管压力”内核能力（大改，但决定 1P/1TbS/2Qp/2D 等能否定量复刻）；
   - 或者在外部用 slot 实现定流量井 + 瞬态边界，把剩余 8 个平衡算例补齐，形成完整 benchmark 脚本，暂不追求 <5% 精度。

---

## 6. 第二阶段进展（2026-12-26 下午，深入根因与方案）

> 本节之后的内容取代第 3 节的部分结论；`summary.json` 仍是第一版（旧参数）结果。

### 6.1 已定位并修复的四个根因

1. **hydrate 相平衡曲线不一致**（影响最大）
   - zmlx `reactions/ch4_hydrate.py` 的 `vt/vp` 表在 0~12 ℃ 比 T+H 源码
     `Hydrate_Equilibrium_Pressure` 高 2~3%（Teq 低 0.15~0.35 K）；1P 在 2.7 MPa 下
     zmlx 的 Teq=0.117 ℃，T+H 为 0.432 ℃。
   - 已按 `T_Hydrate_Properties.f90` 的 A/B/C 分段多项式移植到外部 `scripts/z_th.py`，
     并同时按 T+H 的 `Hydrate_Dissociation_Heat(T)=33.72995*(13521-4.02T)` 覆盖反应热。
   - 效果：`Test_1P` 小步长（dt≤120 s）收敛解 = 8.686 kg CH4，与 T+H **无毛管消融**
     （8.685 kg）几乎逐位一致；修复前为 9.375 kg（+8%）。

2. **时间步/算子分裂误差**（比想象的大）
   - zmlx 的 `tfc.iterate` 是 流动→传热→反应 的算子分裂；dt 太大时 1P 严重偏低
     （dt=7200 s → 5.89 kg；dt=600 → 7.77 kg；dt=120 → 8.69 kg；T+H 8.80 kg）。
   - T+H 本身用全隐式 Newton；其 MaxTimeStep 灵敏度实验显示 T+H 在 10 d 内的解已收敛
     到 8.805~8.818 kg。
   - 结论：后续所有算例必须用足够小/受控的 dt（或改造推进循环），不能直接沿用
     `tfc.solve` 的自适应大跨步。

3. **边界单元的介质（`MA12` 列）决定是否透水**
   - ELEME 的 `[15:20]` 是材料域编号：`Test_1TbS` 的 `A00 0` 是域 2 (`BOUND`，perm=0，
     不透水只导热)，`A0011` 是域 1 (`DIRT1`，恒压边界)；而 `Test_1T` 等 `A00 0` 是域 1。
   - 之前把 1TbS 左边界当透水大大水库，导致冷水灌入、盐不浓缩；改为面 perm=0 后
     52.2 d 剖面 SH=[0.624,0.627,0.628,0.569,0] vs T+H 无毛管=[0.598,0.587,0.566,0.514,0.061]，
     生成量 67.6 vs 64.2 kg（+5%，修复前 73.4/−34% 偏差来自另一设置）。

4. **径向网格几何必须逐连接对齐 TOUGH+**
   - `create_cylinder` 用单元中心平均半径缩放面面积、用相邻中心距当连接长度；
     TOUGH+ 的 CONNE 直接给 D1、D2、Area（3T 首层距离 0.05916 vs create_cylinder 0.035，
     差 1.7 倍）。
   - 已实现 `scripts/z_mesh.py` 直接解析 ELEME/CONNE 构造完全一致的 `SeepageMesh`。
   - 效果（3T，cfl=10）：累计释放 CH4 从 6.94e4（+65%）降到 4.99e4 kg（+18.6%），
     压力剖面与解离前缘位置已接近 T+H（前缘差约 0.2 个单元），近壁温度仍偏高 4 K。

### 6.2 毛管压力：外部实现与当前边界

- 试过 `tfc._cap`（内核 `diffusion` 交换）：它按 `V_liq/(V_liq+V_gas)` 归一且用两相串联
  导流，对 1P 几乎无效。
- 已写 `scripts/z_cap2.py`：按 T+H 的 `S_A=V_liq/V_pore(含固体)` 计算 van Genuchten Pc，
  逐单元线性化后映射回 kernel 的 `ls`，导流用 T+H OPM 相渗与真实粘度串联，再调用
  `model.diffusion`。`Test_1P`（dt=120）加毛管后：释放 8.63 kg（T+H 8.80/−1.9%），
  终态剖面 SA1=0.941（T+H 0.9485）、SA2=0.911（0.921）、SH4..10≈0.35~0.36（T+H 0.356~0.363），
  剖面已明显接近 T+H 全模型。
- 但 `diffusion` 强制 **等体积反向交换**（每格总流体体积不变），在 `Test_1TbS` 这种
  “生成水合物消耗流体、同时右侧补水补气”的算例里会错误地把气挤出去：加毛管后
  生成量降到 58 kg / 盐不浓缩（T+H 全模型 52 d 已 108 kg、终态 SH≈0.89 且 SA≈SG≈0.056）。
- 因此毛管压力还要改成 **水相单独受液压力势 `P_l=P-Pc` 驱动** 的实现（见 §6.3）。

### 6.3 下一步设计（按优先级）

1. **物性表按 T+H 重新生成**（不改仓库，外部构造 `FluDef` 传 `h2o_def/ch4_def`）：
   - 水：IAPWS-97 密度、IAPWS-2008 粘度（T+H 在 0.5~7 ℃ 粘度为 1.76e-3，zmlx 公式
     1.47e-3，低 17%）、比热/焓；
   - 甲烷：Peng-Robinson 密度/逸度 + Quinones 粘度（T+H 粘度比 zmlx 低约 10%，密度高约 2%）；
   - 水合物：Ballard(2002) 密度（916~920）与 T+H 的热容/导热；
   - 目标：把 1T/3T 最后 1~3% / 18% 的差降下来（先验证 1P 在 dt=120 是否仍逐位贴住 no-Pc）。
2. **毛管压力改为“水相势 P-Pc”方案**：
   - 方案 A（推荐）：外部推进循环里，每步在 flow 求解前用 T+H 的 Pc 生成一个仅作用于
     水相的通量/虚拟压力修正；若内核 `dr` 只能对两相共用，则在 flow 后按
     `q_w=cond*kr_w/μ_w*Δ(P-Pc)` 只搬运液相质量（让总流体体积变化，交给下一步压力求解
     重新平衡气/水流量），小步长子步稳定化；需在 1P（体积近似恒定）与 1TbS（强烈消耗）
     两个算例上同时验证。
   - 方案 B：把 `zml/seepage/flow_properties.h` 的驱动压改为分相 `dr+dispersion/Pc`，
     在外部目录复制 kernel 头文件自行编译一个实验 DLL（暂不采用，最后一步才考虑）。
3. **剩余平衡算例**：
   - `1P_ice`、`3T`（精确几何）用 §6.1/6.2 框架重跑；
   - `VB`（瞬态 P/T 边界）：`prods` 的 p(t) + 分段/定时改边界格温度；
   - `2Qp/3Qp/2D`（定质量流量井）：在 `march` 循环里用 slot 按流度比例从井格移除气/液
     （`COM1 -Q` 的语义），2D 用 `z_mesh` 解析的 2500 格网格；
   - `3Qp`：在 3Qpk 基础上把反应换为平衡（同网格/井/加热）。
4. **动力学 6 个算例**（1Tk/1Pk/1TbSk/1TbSk2/3Qpk/VBk）：
   - 按 T+H 式 (2.6) 的 Kim-Bishnoi 速率 `Q_H=-K0 exp(-ΔEa/RT) F_A A(S_H) (f_eq-f)`，
     其中 `A(S_H)∝S_H^{2/3}`、逸度差用 Peng-Robinson 逸度；zmlx 内核只接受 `t2q(dT)`，
     可在外部每步用 SH、T、P 计算等效速率并写成 `t2q` 斜率/`irate` 逐格缩放，
     或用外部自定义反应步替代内置反应；先用 1Tk/1Pk 验证与 T+H 轨迹。
5. **收尾**：全部脚本在 `D:/AI_Workspace/zml/hydrate_bench`，逐案记录偏差与残留原因；
   等主仓库允许写回时再筛选应进核心的部分（毛管压力/物性表/动力学属于通用能力，
   基准算例属外部插件）。

---

## 7. 第三阶段进展（2026-12-26 傍晚，误差进一步降低 + 新覆盖 2 个算例）

> 仓库 `projects/zml` 与 `zml/` 未做任何改动；所有新实现均在
> `D:/AI_Workspace/zml/hydrate_bench/scripts/`。

### 7.1 新发现并实现的关键物理/参数

1. **EPM #2 渗透率折减（MOP(8)=4 / 2，全部 15 个算例的 MOP(8) 均非 0）**
   - `Hydrate_EOS.f90`：`CO = ((1 - S_solid - CritSat)/(1 - CritSat))^PermExpon`，
     ROCKS 第二行给出 `CritSat=0.05`、`PermExpon=3.0`；`k_face` 用 MOP(11)=2 的
     调和加权（`wt1=d2/(d1+d2)`）且边界（Dirichlet）连接按内部单元流度。
   - zmlx 自带的 `gr` 默认是 `faic=0.2, n=2`，与 T+H 不同。把 `gr` 换为
     `create_krf(faic=0.05, n=3.0)` 后 **3T 的累计产气误差从 +18.6% 降到 −3.2%**，
     `SH` 剖面 RMSE 0.003（几乎逐点重合）。3T 的 MOP(8)=2（毛细压力需乘
     `sqrt((1-S_solid)/CO)`）已在 `z_cap4` 中支持。
   - 另尝试了外部逐面调和加权 `z_cond.update_cond_epm`：3T 反而 +10.6%，
     说明 T+H 的边界连接与内部权重细节与当前近似不一致；项目前保留内核 `gr`
     作为 3T 的最佳配置（`z_cond.py` 留在外部备查）。

2. **毛管压力的正确实现 `z_cap4.py`（基于 kernel `model.diffusion` 的等体积水/气交换）**
   - T+H 用 **自由孔隙水饱和度** `S_a_adj = V_liq/(V_liq+V_gas)` 计算 Pc
     （van Genuchten CASE(7)：λ=0.45, S_ir=0.11, 1/P0=8e-5（1P/1T/1TbS）
     或 5e-5（3T）, Pmax=1e6, Smax=1.0），MOP(8)=4 时 Pc 不缩放；
   - 相对渗透率同样用 `S_a_adj`（MOP(8)=4 的 EPM#2 语义）；
   - 交换导流 `g = 1/(1/gw + 1/gg)`，`gw=cond·krw/μw`、`gg=cond·krg/μg`；
     边界大孔隙单元用内部单元流度镜像，允许水从边界进入、气从边界排出。
   - 之前在外部写的“水相单边势”显式算子（`z_cap3.py`）会因单元孔隙柔度
     k≈3e-10 m³/Pa 造成压力冲击与棋盘振荡；即使做柔度限幅也只能收敛到
     比 T+H 弱的水/气置换。`z_cap4`（等体积交换、隐式）稳定且有效：
     - **1P**：终态水饱和度 SA1=0.945（T+H 0.9485）、内部 SA≈0.557/SG≈0.082
       （T+H 0.5725/0.0645），累计产气 −1.05%，T RMSE 0.035 K；
     - **1P_ice**：SA 剖面细胞 1-3 为 0.966/0.947/0.939（T+H 0.968/0.955/0.948），
       累计产气 −0.21%；
     - **1TbS**：52.3 d 生成量由 67.6 kg 提到 97.3 kg（T+H 107.7，−9.6%），
       跑到 T+H 终止时刻 329.3 d 得到 **110.57 kg vs T+H 111.76 kg（−1.1%）**。

3. **T+H 物性表 `z_fluid.py`（外部构造 FluDef，不改仓库默认）**
   - 水：密度用 T+H 的 IAPWS-97 区域 1（34 项系数逐项移植）；粘度用 Vogel
     方程（0~50 ℃ 与 T+H 输出偏差 <0.5%；T+H 在原代码里的 IAPWS-2008 Hij
     逐项写法与输出差 2~4 倍，未查清为何，故采用等价精度更高的 Vogel 式）。
   - CH4：密度用 Peng-Robinson（Tc=190.56 K, Pc=4.600155 MPa, ω=0.011），
     与 T+H 的 `Dens_Gas` 输出逐位吻合（4.85 MPa/6.19 ℃: 38.228 vs 38.232；
     2.71 MPa/0.44 ℃: 20.677 vs 20.679 kg/m³；zmlx 原经验式低 2~4%）。
     粘度暂未移植 T+H 的 Chung 型公式（zmlx 原式偏高约 10%）。
   - 对 1P 的累积产气影响很小（8.703→8.708 kg），主要改善水相迁移率与压力场
     的物性一致性；1T 的两种物性结果完全相同（12.837 kg）。

4. **饱和相关导热系数 `z_therm.py`（MOP(10)=0）**
   - `k = k_dry + (sqrt(S_aqu)+sqrt(S_hyd))*(k_wet-k_dry) + phi*S_ice*k_ice
     + phi*S_gas*0.02`，k_dry=0.5、k_wet=3.1；界面按 T+H 调和加权
     `C0*C1/(wt1*C0+wt2*C1)`（wt1=d2/(d1+d2)），通过缩放初始 face/cell
     `g_heat` 实现。
   - 作用：1P_ice 与 1TbS 的固相/气相热导率变化更真实（1TbS 52d 生成量由
     81.4→97.3 kg）；但 1T 的热激算例中它使温度剖面略偏低（RMSE 0.46→0.84 K），
     说明 1T 仍有别的热平衡差异（流体焓/分解热/边界换热），暂以基线配置为最佳。

5. **新增 Test_VB（1D 降压 + 瞬态 P/T 边界，平衡）`z_VB.py`**
   - 左边界按 T+H 表格线性插值 P(t)、T(t)（3.5→2.7 MPa，2→1 ℃）；无右边界；
     用 cond_updater 每步调边界 Cell 的 `v0`（使 `p=(v-v0)/k` 等于目标压力）并
     设置 Cell/Fluid 温度；`z_cap4` 可选开启。
   - T+H 终值 5.852 kg CH4；zmlx（T+H 物性 + EPM2 gr，无毛管）5.361 kg（−8.4%），
     温度剖面 RMSE 0.045 K；内部细胞 4-10 的 SH/SA/SG 与 T+H 几乎一致
     （0.3627/0.530/0.107 vs 0.363/0.542/0.096），但近边界 Cell 1 的 SH 仍为
     0.30（T+H 为 0，已完全分解），SH RMSE 0.080。根因是边界附近 69 kPa 的
     残余压差（T+H 仅 4.7 kPa）使 Cell 1 的相平衡状态落在解离/生成边界附近，
     与毛管/导流在边界处的处理有关，待进一步查。

### 7.2 第三阶段各算例最终定量结果（`results/stage3_summary.json`）

| 算例 | 最佳外部配置 | zmlx vs T+H（累计量） | 相对误差 | T RMSE (K) | S_H RMSE |
|---|---|---|---|---|---|
| **Test_1T** | 精确 Pe + TH 相渗；dt≤100 s | 12.837 / 12.628 kg CH4 | **+1.66%** | 0.464 | 0.015 |
| **Test_1P** | TH 物性 + EPM2 gr + z_cap4 + dt=120 s | 8.708 / 8.800 kg CH4 | **−1.05%** | 0.035 | 0.0455 |
| **Test_1P_ice** | EPM2 gr + z_cap4 + dt=120 s | 17.809 / 17.847 kg CH4 | **−0.21%** | 0.085 | 0（SH 均为 0） |
| **Test_1TbS** | EPM2 gr + z_cap4 + z_therm + dt=1200 s（到 329.3 d） | 110.57 / 111.76 kg 水合物 | **−1.06%** | — | 剖面偏平、盐度偏低（待查） |
| **Test_3T** | CONNE 精确网格 + TH Pe + EPM2 gr | 4.075e4 / 4.210e4 kg CH4 | **−3.22%** | 0.752 | 0.0031 |
| **Test_VB** | TH 物性 + EPM2 gr + 瞬态边界（无毛管） | 5.361 / 5.852 kg CH4 | **−8.38%** | 0.045 | 0.0803 |

对比第二阶段：1P 由 −33%→−1.0%；3T 由 +65%→−3.2%；1TbS 由 −37%→−1.1%；
1P_ice 保持 −0.2%；新增 VB（−8.4%）。

### 7.3 仍未闭合的问题与下一步

1. **3T 近壁 Cell 1 温度偏高 3.8 K（12.25 vs 8.09 ℃）**：只有第 1 格异常，
   其余 30 格温度都在 0.1~0.3 K 内；与内边界连接的热/流权重或边界单元处理有关。
2. **1TbS 终态剖面**：总量对上但冷端水合物 0.80 vs T+H 0.89、盐度 0.005 vs
   0.018，说明水合物生成沿程更均匀、盐浓缩不足；需要检查盐输运与边界补给的
   耦合（也可能与毛管强度/相渗曲线有关）。
3. **1P_ice 冰分布**：总量与 SA/SG 对上，但冰在 5~10 格更均匀（0.42~0.45），
   T+H 为 0.15~0.43 非单调；冻结前缘历史与冰相变热/比热参数需再对。
4. **VB 近边界 Cell 1 解离不足**：残余压差 69 kPa（T+H 4.7 kPa）；
   考虑修正边界连接的毛管/导流处理。
5. **剩余算例**：2Qp/3Qp/3Qpk/2D（定质量流量井）、6 个动力学算例
   （1Tk/1Pk/1TbSk/1TbSk2/3Qpk/VBk）尚未实现：前者需在外部实现按流度分配
   的定质量流量井，后者需移植 T+H 的 Kim-Bishnoi 速率+PR 逸度。
6. **写回**：全部脚本仍在 `D:/AI_Workspace/zml/hydrate_bench`，等张老师通知后
   再筛选通用能力（毛管、EPM#2、物性表、导热）与外部基准脚本的归属。

### 7.4 第三阶段新增文件

- `scripts/z_cap4.py`：T+H 毛管（自由孔隙饱和度 + van Genuchten + kernel diffusion）
- `scripts/z_cond.py`：EPM#2 调和加权导流（备选；3T 结果不如内核 gr）
- `scripts/z_therm.py`：MOP(10)=0 饱和导热系数更新
- `scripts/z_fluid.py`：IAPWS-97 水密度 + Vogel 水粘度 + PR 甲烷密度 FluDef
- `scripts/z_VB.py`：Test_VB 瞬态边界算例
- `scripts/z_drive.py`：统一 solve/march（cap4、therm、epm cond_updaters）
- `scripts/final_eval.py` / `results/stage3_summary.json`：第三阶段最终汇总
- 实验脚本：`exp_1P_cap3*.py`、`exp_1P_cap4.py`、`exp_1P_thfluid.py`、
  `exp_1Pice.py`、`exp_1T_cap4.py`、`exp_1TbS_cap4.py`、`exp_1TbS_full.py`、
  `exp_3T.py`、`exp_3T2.py`
