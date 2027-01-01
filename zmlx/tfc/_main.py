"""
基于Seepage，定义热-流-化耦合的公共的函数.

**本文档的结构**（先看这里，再去读对应小节）：
    1. 模型属性表（``m_`` 前缀）：``dt`` / ``time`` / ``step`` / CFL / 步长上下限 …；
    2. 模型 tag 表（字符串开关）：``has_solid`` / ``disable_flow`` / ``disable_ther`` …；
    3. Face 的属性表：``area`` / ``length`` / ``perm`` / ``g0`` / ``igr`` / ``g_heat`` …；
    4. Cell 的属性表：``temperature`` / ``mc`` / ``pre`` / ``vol`` / ``fv0`` / ``g_heat``；
    5. 流体的属性表：``temperature`` / ``specific_heat``（与 Cell 的同名属性不同）。

  公开函数（``create`` / ``solve`` / ``iterate`` / ``iterate_until`` / ``set_model`` /
  ``set_cell`` / ``set_face`` …）的文档在各自的 docstring 里；写模型的最短路径与
  三条硬规则见 ``zmlx/tfc/ReadMe.md``。

模型的属性关键词（**都是 Seepage 的自定义属性**，不是原生字段；模型的原生成员是
cells / faces / fludefs / reactions / injectors / gravity 等。读写用
``model.get_attr('键名')`` / ``model.set_attr('键名', 值)``，或 tfc 的
``get_attr`` / ``set_attr``；模型里注册后的键名带 ``m_`` 前缀：``dt`` → ``m_dt``）：

    dt：时间步长 [s]。由 set_dt 写（用户 / create 的 dt_ini / get_inited / 每步结束按
          dt_next 更新）；被 _time、_inj、_heating、_cap、_apply_reactions、_diff、
          iterate_flow、iterate_thermal、solve 主循环读取。属性不存在时 get_dt 返回
          **1.0e-10**（不是 0）。
    time：模拟时间 [s]（累计值）。由 set_time 写：每步结束 time += dt，get_inited 也可；
          被 _time（定时器触发）、_inj（注采时刻）、_prod（生产制度插值）、solve 主循环、
          _plt（时间轴）读取。默认 0.0。
    step：迭代步数（整数）。由 set_step 写：每步结束 +1；被 _step（按步触发的槽）、
          solve 主循环读取。默认 0。
    cfl：**全局** CFL 数（无量纲，默认 0.1）。由 create(cfl=...) / set_cfl 写（setter
          夹到 [2e-10, 0.5e20]）；被 iterate_flow / iterate_thermal / _diff 读取（分项
          cfl 未设时回退到它），再作为参数传给内核求解器（内核**不读**这个属性）。
    flow_cfl：流动的 CFL；由 create(flow_cfl=...) / set_flow_cfl 写；被 iterate_flow
          读取，未设时回退 cfl。
    thermal_cfl：传热的 CFL；由 create(thermal_cfl=...) / set_thermal_cfl 写；被
          iterate_thermal 读取，未设时回退 cfl。
    dv_relative：**已弃用**（2027-6-17 后移除），等价于 cfl；仅为兼容旧模型保留，
          get_cfl 在 cfl 缺失时会把它当 cfl 并发出 DeprecationWarning。
    dt_min / dt_max：时间步长的**硬约束** [s]，默认 1.0e-15 / 1.0e10。由
          create(dt_min=, dt_max=) / get_inited / set_dt_min / set_dt_max 写；被
          get_dt_next（建议步长夹在 [dt_min, dt_max]）读取。
    vis_min / vis_max：流体粘性的有效范围 [Pa·s]，默认 1.0e-7 / 1.0e30；由
          set_vis_min / set_vis_max 写；被 _fluid.iterate 传给 update_vis（内核把粘性
          夹在这个范围内）。

    ⚠️ ``dt_next`` **不是**模型属性：它以 text 配置（``text_key='dt_next'``）存在模型里，
    见 get_dt_next / add_dt_next；每步结束时用它更新 dt（``disable_update_dt`` 时跳过）。

模型属性的消费链（``tfc`` 每步，见本模块的 iterate / solve）::

    _time.iterate       ← time, dt（触发定时器）
    _step.iterate       ← step
    _inj.iterate        ← time, dt
    _prod.iterate       ← time
    _heating.iterate    ← dt
    _cap.iterate        ← dt
    _apply_reactions    ← dt
    iterate_flow        ← dt, flow_cfl（或 cfl）
    _diff.iterate       ← dt, cfl
    iterate_thermal     ← dt, thermal_cfl（或 cfl）
    每步结束            → time += dt、step += 1；未禁用时 dt ← dt_next（夹在 dt_min/dt_max）

这些属性是 tfc / 用户层的记账，**内核不读**：dt / cfl 都是每次调用
``FlowSol.iterate`` / ``ThermalSol.iterate`` 时作为参数传进去的。模型属性与
Cell / Face / FluData 的属性一样存在内核的 ``_Myattrs`` 里（内核；
缺失读哨兵 1e200，见内核；Python 的 get_attr 默认范围 (-1e100,1e100)
会把它当作不存在，返回 default）。

模型的tag（**字符串标签**，不是属性；存在内核的 has_tags_ty（``std::set<std::string>``）
里，无键名 / 前缀、可任意自定义。读写用 model.add_tag('x') / has_tag('x') / del_tag('x') /
get_tags() / clear_tags()；随模型存档（版本 >= 8）。**内核只解释 ``implicit_upwind``，
其余 tag 由 Python tfc 当开关**）：

    has_solid：模型含固体（强约定：**最后一种流体**是固体）。由 create(has_solid=True)
          写；被 _solid.backup / _solid.restore 读：每步在 cond / flow / diffusion 之前
          把固体临时弹出、之后放回，让 v 与质量只统计流体；fv0 **不**在 backup 中改动，
          仍是初始总流体体积（含固体，全饱和时即初始压力下的孔隙体积），因此 v/fv0 就是
          “流体体积分数”（gr 的自变量）。默认无。
    disable_flow：禁止流动迭代。被 iterate_flow 读（opts['disable_flow']）；create
          没有这个参数，需 add_tag('disable_flow') 或 tags=['disable_flow']。默认无。
    disable_ther：禁止**传热求解**（热传导），不影响固-流换热；由
          create(disable_ther=True) 写；被 iterate_thermal 读。默认无。
    disable_heat_exchange：禁止**流体-固体换热**；由 create(disable_heat_exchange=True)
          写；被 _exchange_heat 读。默认无。
    disable_update_den：禁止密度更新；由 create(disable_update_den=True) 写；被
          _fluid.iterate 读。默认无。
    disable_update_vis：禁止粘性更新；由 create(disable_update_vis=True) 写；被
          _fluid.iterate 读。默认无。
    disable_update_dt：每步结束**不**用 dt_next 更新 dt；create 没有该参数，需 add_tag；
          被本模块的 iterate 读。默认无（自动步长开）。
    check_dt：是否把 cfl 传给内核求解器做步长检查；需手工 add_tag（demo / 场景里的惯例）；
          被 iterate_flow / iterate_thermal 读（不设时 cfl=None，内核完全接受给定 dt）。
          ⚠️ ``_diff`` 不受它控制：``_diff.iterate_1`` 总是把 cfl 传给 ThermalSol。
    recommend_dt：求解后是否提交 dt_next 建议；被 iterate_flow / iterate_thermal /
          _diff 读。⚠️ tfc.iterate 内部固定传 recommend_dt=True，所以正常流程它总是
          生效；只有直接调 iterate_flow / iterate_thermal / _diff.iterate_1 时该 tag
          才有差别。
    has_inertia：**遗留**标签，只被弃用的 TherFlowConfig.iterate 读（决定是否传
          fa_s / fa_q / fa_k）；新 tfc 由 ``get_face_key`` 能否拿到 area / rate /
          inertia 三个 ID 来决定走静态还是动态分支，不需要这个 tag。
    implicit_upwind：流动求解的相迎风开关（默认关闭）。不设时按上一步各相流量选上游；
          设后按本步各相势差迭代选上游（压力每轮重解，最多 32 轮，不收敛则报错），
          通常 1–2 轮收敛。只影响流动求解，不改变输出格式；该 tag 由内核直接读取并
          随模型存档。可用 create(tags=['implicit_upwind']) 或 model.add_tag('implicit_upwind') 开启。
          开启后各相按本步收敛的流度与驱动压差分别输运（重力已含在各相流量里，净流量
          为零时气水仍可相向流动），不再执行旧的 exchange_by_dr；带 check_dt 时某相
          流出量超过存量会缩步重算，固定步长下则报错。

    ⚠️ 除上面这些，tag 完全自由（如 'my_flag'）；不要用 tag 存数值，数值请用模型属性。
    ⚠️ has_solid 的约定很强：必须保证最后一种流体是固体，否则 pop_fluids 会弹错对象。

流体的属性关键词（**都是 FluData 的自定义属性**，不是 FluData 的成员；FluData 的原生
物理量只有 ``mass`` / ``den`` / ``vis``，``vol`` 是由 mass/den 算出来的。读写用
``flu.get_attr(model.get_flu_key('键名'))`` / ``flu.set_attr(...)``，模型里注册后的
键名带 ``f_`` 前缀：``temperature`` → ``f_temperature``）：

    temperature：流体温度 [K]。由 set_cell / set_cell_ini 写初值（与 Cell 温度同值），
          之后 `_heating`（加热流体）和 `exchange_heat`（流体-固体换热）会改写它；
          被 update_den / update_vis（按 p,T 查密度/粘性）、exchange_heat、_heating 读取。
          ⚠️ 它与 Cell 的 ``temperature`` 是**两个**属性：set_cell 初值相同，之后可能
          分离；**粘性/密度用的是这个流体温度**。
    specific_heat：流体比热 [J/(kg·K)]，是**常数**。由 set_cell_ini → set_fluid_property
          从 ``FluDef.specific_heat`` 复制进来（混合物递归到组分；顶层属性按质量加权
          平均）。之后**不会**随 p/T 更新，也不会因为改 FluDef 而自动同步。
          被 exchange_heat（流体侧热容 = mass*c）与 _heating（dT = power*dt/(mass*c)）读取。

FluData 的原生物理量（不是属性键）：mass [kg]（[1e-100,1e100]）、den [kg/m³]
（[1e-5,1e10]）、vis [Pa·s]（[1e-7,1e30]）、vol [m³]（= mass/den，算出来的；
setter 改的是 mass）。``update_den`` / ``update_vis`` 每步改的是原生 den/vis，
**不改** ``specific_heat`` 属性。

流体的属性消费链（``tfc`` 每步）::

    _fluid.iterate      ← 流体 temperature（update_den / update_vis 按 p,T 查表）
    _heating.iterate    ← specific_heat（算 dT）+ temperature（写回）
    _exchange_heat      ← temperature / specific_heat（写回 temperature）
    _cond / flow        ← 原生 mass / vol / den / vis

``FluDef``（定义侧：模型级、所有 Cell 共用）与 ``FluData``（实例侧：每个 Cell 每相
一份）不是一回事：``FluDef`` 的 ``den`` / ``vis`` 是 p,T 的插值函数、
``specific_heat`` 是常数；实例侧的同名量是当前值 / 从定义复制来的常数。

Cell的属性（**全部是 Cell 的自定义属性**，不是 ``Cell`` 的成员变量；``Cell`` 只有
``pos`` / ``pore``（原生弹性孔隙：v0、k；压力 p 由 v 现算）/ ``fluids`` 这几个内核
成员。读写用
``cell.set_attr(model.reg_cell_key('键名'), 值)`` / ``cell.get_attr(...)``，模型里注册后的
键名带 ``n_`` 前缀：``temperature`` → ``n_temperature``）：

    temperature：温度 [K]。由 set_cell / set_cell_ini 写初值，之后每步由
          ThermalSol.iterate 改写；Seepage.heating / Injector（注热）也会写它。
          被 ThermalSol（ca_t）、Seepage.exchange_heat（ca_t）、heating、注热读写。
          ⚠️ 流体自己的温度是**另一个**属性（FluData 的 temperature，前缀 f_）；
          update_vis 用的是流体温度，不是这个 Cell 温度（set_cell 会把两者写成
          同一个初值，但之后可能分离）。
    mc：热容 [J/K]（= vol * denc，denc 是基质体积热容 J/(m³·K)）。由 set_cell_ini
          按 vol*denc 写；被 ThermalSol（ca_mc）、exchange_heat（na_mc）、heating、
          注热读取。缺它时热模型会读到哨兵 1e200（不报错，温度几乎不变）。
    pre：**迭代压力** [Pa] —— 流动求解写回的结果，不是孔隙弹性算出的压力。
          由 iterate_flow（ca_p='pre'）在每步流动结束后写；被 update_vis（ca_p）
          读取（没有该属性时内核改用孔隙压力），也可用于输出/诊断。
          ⚠️ ``cell.pre``（以及 ``as_numpy(cells).pre``）是按孔隙弹性算出的压力，
          **不是**这个自定义属性；读属性要用
          ``cell.get_attr(model.get_cell_key('pre'))``。
    vol：网格体积 [m³]（几何体积，**不是**孔隙体积）。由 add_mesh / set_cell 写；
          被 set_cell_ini 用来算 mc 和孔隙体积（vol*porosity），也被用户/绘图读取。
          内核不直接读它；孔隙体积存在原生 pore 里（v0 对应 p=0 时的体积）。
    fv0：**初始时刻的流体总体积** [m³]（含作为“最后一种流体”的固体；全饱和时
          就是初始压力下的孔隙体积，不是 p=0 的 pore.v0）。由 set_cell（bk_fv）
          写入；只被 update_cond（ca_v0）读取，是 gr 的自变量分母（v/fv0）。
          ⚠️ tfc 的 ``create(gr=create_krf(...))`` 约定 fv0 = 初始压力下的孔隙
          体积（含固体）：每步 ``_solid.backup`` 弹出固体后，v 只统计流体，v/fv0
          正好是 ``create_krf`` 的“流体体积分数”。不要先弹出固体再备份 fv0，
          否则固相占位被扣掉，gr 看不到固体，cond 不会按固体饱和度折减。
    g_heat：**流体-固体之间的换热系数** [W/K]（= vol*heat_cond/dist²）。
          由 set_cell 写；只被 Seepage.exchange_heat（ca_g）读取。
          ⚠️ 与 Face 的同名 g_heat（相邻 Cell 的导热通量，ThermalSol 用）不是一回事。
    temp_variable：历史遗留的"临时槽"，tfc **不写也不读**；可忽略，也可自行复用。

这些属性都需要"用户自己保证存在"：内核用 ``get_attr`` 读取，缺失时得到哨兵
``1e200``（不报错）；只有 ``exchange_heat`` / ``update_cond`` / ``update_vis`` 等少数
地方会先 ``has_attr`` 判断再跳过。``tfc.set_model`` / ``create`` 会写
``temperature`` / ``mc`` / ``g_heat``（``vol`` 由 ``add_mesh`` 提供、``pre`` 由流动
求解写回）；``fv0`` 只在 ``bk_fv=True`` 时写（``create`` 未给 ``gr`` 时默认
``bk_fv=False``）；``temp_variable`` 始终不写。

Cell 属性的消费链（``tfc`` 每步的调用顺序，见本模块的 ``iterate``）::

    _fluid.iterate       ← pre（算粘性；缺失则用孔隙压力）+ **流体**温度
    _heating.iterate     ← **流体**温度（不是 Cell 的 temperature）
    _prod.iterate        ← 改原生 pore.v0（不碰 Cell 属性）
    _cond.iterate        ← fv0
    iterate_flow         → 写 pre（ca_p）
    iterate_thermal      ← temperature / mc（并写回 temperature）
    _exchange_heat       ← temperature / mc / g_heat（并写回 temperature）
    Injector（注热）      ← mc / temperature（写 temperature）

因此：``temperature`` / ``mc`` / ``g_heat`` 是热链路的三件套；``pre`` 是流动链路的
输出（不是孔隙压力）；``vol`` 是几何记账；``fv0`` 是 gr 的分母。

Face的属性（**全部是 Face 的自定义属性**，不是 ``Face`` 的成员变量；``Face`` 只有
``cond`` / ``dr`` / ``ikr`` / ``dv`` 这几个内核成员。读写用
``face.set_attr(model.reg_face_key('键名'), 值)`` / ``face.get_attr(...)``，模型里注册后的
键名带 ``b_`` 前缀：``area`` → ``b_area``、``g0`` → ``b_g0``）：

Face 的内核成员（不是自定义属性，不能按 ``b_`` 键读写）：

    cond：当前导流系数 [m³]（“粘性为 1”时的体积导流；求解时再乘 kr/vis，见
          ``update_bonds_g``）。由 set_face / update_cond 写，流动求解读。
    dr：额外驱动压差 [Pa]（可正可负，默认 0；重力项不写回它，由 flow_sol 每步另算）。
    ikr：每种流体用哪条相渗曲线（``get_ikr(fid)`` / ``set_ikr(fid, 编号)``，按流体
          序号存；未设置时第 i 种流体默认用第 i 条曲线）。
    dv：上一步各流体通过该 Face 的体积 [m³]（流动求解写；update_cond 用 dv 的方向
          判断“上游”端，从而决定用哪一侧 Cell 的 v/fv0）。

    area：横截面积 [m²]。由 add_mesh / set_face 写入（set_face 只在显式给 area 时写；
          set_model 调 set_face 时**不传**它，所以模型里必须已有这个键值）；被 set_face
          用来算 cond 与 g_heat、被 update_g0 用来算 g0、被 _diff 用来算扩散导流
          （g = area*d/length），也是惯性项的"受力面积"（FlowSol 的 fa_s）。
          ⚠️ 静态达西分支不直接读它（流的是 cond）；只有 ``fa_s``/``fa_q``/``fa_k``
          三个 ID 都有效、内核走含惯性的动态分支时，``area`` 才作为受力面积被读。
    length：长度 [m]（流体经过这个Face需要流过的距离）。写入方同 area（set_model
          同样不传它）；被 set_face（cond、g_heat）、update_g0 和 _diff 消费。必须 > 0。
    perm：渗透率 [m²]。由 set_face / set_model 写入；只被 set_face 自己（算 cond）
          和 update_g0（重算 g0）消费 —— **流动求解不直接读它**。改了它不会自动改
          cond / g0，要重算并同步（见 Seepage.update_g0 的说明）。
    g0：**基准**导流系数 [m³]（与 cond 同量纲）—— “流体体积等于 fv0、即无固相且
          流体充满孔隙时这条 Face 的 cond”；gr 折减以它为基准：
          cond = relax_set(cond, max(1e-50, g0) * gr(v/fv0), relax_factor)。
          由 set_face / set_model 的 bk_g 备份（默认 True；create 的默认值是
          “看有没有 gr”）；g0<0 或 g0>1e30 约定为“此 Face 不更新”；改了几何/
          渗透率后用 Seepage.update_g0(...) 重算（只写 g0，不改 cond）。
          它不是 Face 成员，模型键名是 'b_g0'。⚠️ 严格说，只有 gr(1)=1 时
          g0 才恰好等于 v=fv0 时刻的 cond；create_krf 生成的曲线满足这一点。
    igr：该 Face 用哪条 gr 曲线的**编号**（Seepage.add_gr 的返回值）。由
          create(gr=...) / set_model / set_face(igr=...) 写入；只被 update_cond
          消费。曲线本体存在 Seepage 上，Face 只存一个编号（属性是 double，内核用
          ``llround`` 取整）；负值、越界、指向空曲线都会让该 Face 被**静默跳过**
          （cond 停在上一次的值）。
    g_heat：Face 的**导热通量** [W/K]（不是热传导系数，已经含了几何）：dH = g_heat*dT。
          由 set_face(heat_cond=...) 按 area*heat_cond/length 写入；只被
          ThermalSol.iterate（fa_g）消费。⚠️ 不要和 Cell 的同名 g_heat 混
          （那个是流体-固体换热系数）。
    rate：Face 内流体的**体积流量** q [m³/s]，只用于惯性。
          ⚠️ tfc **不写**这个键：要算惯性，请自己 reg_face_key('rate') 并逐 Face
          赋初值（0 即可；缺失时内核读到哨兵后也按 0 处理）。它既是初值也是结果 ——
          动态迭代每步会把新的 dv/dt 写回它。
    inertia：惯性系数 k [kg/m²]（定义 momentum = m*v = k*q）。同样由用户自己注册、
          赋值，tfc 不写。area（受力面积 s）、rate（流量 q）、inertia（系数 k）三者
          的属性ID都有效时，内核才走"含惯性"的分支；缺一个就退化为静态达西流
          （见 FlowSol.iterate 的 Notes）。
          ⚠️ “三个 ID 有效”不等于“三条属性都写了”：若某条 Face 缺 area / rate /
          inertia，内核会读到哨兵并按 clamp 处理（area→1e10、rate→0、
          inertia→1e-30），不报错，但结果没有物理意义。

Face 属性的消费链（``tfc`` 每步的调用顺序，见本模块的 ``iterate``）::

    _solid.backup
    _cond.iterate        ← g0 / igr（+ Cell 的 fv0）
    iterate_flow         ← cond（+ 惯性时 area / rate / inertia）
    _apply_diffusions    ← 各模块自定义的扩散属性
    _diff.iterate        ← area / length（+ 扩散系数）
    _solid.restore
    _sand.iterate
    iterate_thermal      ← g_heat
    _exchange_heat       ← **Cell** 的 g_heat（不是 Face 那个）
    _apply_reactions

因此：只改 perm / length 不会自动改 cond 或 g0；改了几何或渗透率之后，要么重新
set_face，要么先 Seepage.update_g0 重算 g0、再让下一次 update_cond 把 cond 拉过去。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-19: Face属性表补全 —— 逐个写清 area / length / perm /
g0 / igr / g_heat / rate / inertia 的含义、单位、存储方式（自定义属性 vs 内核成员）、
写入方与消费方，并补每步的消费链；同时区分 Cell 与 Face 的同名 g_heat。

Modified by DeepSeek, 2026-11-19: Cell 属性表补全 —— temperature / mc / pre / vol /
fv0 / g_heat / temp_variable 的含义、单位、写入方/消费方，并补每步消费链；区分
Cell.pre（原生、按孔隙弹性算）与 pre 属性、Cell 温度与流体温度、Cell 与 Face 两个
g_heat。

Modified by DeepSeek, 2026-11-19: 流体属性表补全 —— temperature / specific_heat 的
含义、单位、写入方/消费方、与 FluDef 的区别、FluData 原生物理量，并补每步消费链。

Modified by DeepSeek, 2026-11-19: 模型属性表补全 —— dt / time / step / cfl / flow_cfl /
thermal_cfl / dv_relative / dt_min / dt_max / vis_min / vis_max 的含义、单位、默认值、
写入方/消费方，并补每步消费链；说明 dt_next 是 text 配置而非属性、内核不读模型属性。

Modified by DeepSeek, 2026-11-19: 模型 tag 表补全 —— 10 个约定 tag 的含义、写入方/
消费方、存储位置（内核 has_tags_ty、字符串集合、随存档）与 has_solid 的强约定；
补上原表漏掉的 check_dt / recommend_dt / has_inertia。

Modified by DeepSeek, 2026-11-19: 复核修正 —— cond / g0 的量纲改为 m³（不是
m³/(Pa·s)）；fv0 明确为初始压力下的孔隙体积（含固体，不是“弹出固体后”的流体
体积）；area 只有动态分支直接读；check_dt 不约束 _diff；补齐键注册与属性缺失的
区别、Face 的 4 个内核成员（cond/dr/ikr/dv）以及 rate/inertia 缺值时的 clamp。

Modified by DeepSeek, 2026-11-20: 文档开头补「本文结构」索引（5 张表 + 公开函数去向 +
ReadMe 指路），方便读者在 13K 字的属性表里定位。

Modified by DeepSeek, 2026-12-01: 恢复 ``from zmlx.tfc._base import *``（v1.9.55 曾收窄为
只导入 _main 自己用到的 27 个名字）。该收窄让 ``tfc.seepage.get_cell_mask`` /
``get_attr`` / ``get_p`` 等 16 个再导出名字全部失效 —— 仓内 4 个文件、外部
igg-hydrate-works 19 个文件因此报 ``module 'zmlx.tfc._main' has no attribute ...``。

Modified by DeepSeek, 2026-12-30: 补 ``implicit_upwind`` tag 表项，并把“内核不解释任何
tag”改成“内核只解释 implicit_upwind，其余由 tfc 读取”。

Modified by ZCode, 2026-12-30: implicit_upwind 条目改为 C++ 0.1.35 分相输运的最终语义。
"""

import difflib
import sys
from collections.abc import Iterable
from numbers import Real
from typing import List, Tuple, Union

from zmlx.algs import join_cols, join_paths, print_tag
from zmlx.exts import FluDef, SeepageMesh, Tensor3, app_data, get_average_perm, make_parent
from zmlx.exts import get_distance as point_distance
from zmlx.reactions import add_reaction
from zmlx.system import is_headless, warn
from zmlx.tfc import _cap, _cond, _diff, _fluid, _heating, _inj, _prod, _sand, _solid, _step, _time
# ``zmlx.tfc.seepage``（包 __init__ 里的 ``import zmlx.tfc._main as seepage``）是**历史再导出层**：
# 外部代码（含 igg-hydrate-works 下的项目）大量使用 ``seepage.get_cell_mask`` /
# ``seepage.get_attr`` / ``seepage.get_v`` 这类写法。v1.9.55 曾把它收窄成「只导入 _main
# 自己用到的名字」，使 ``tfc.seepage.get_*`` 全部失效（2026-12 回退为整体再导出）。
# 本文件的 F401 / F403 / F405 例外见 pyproject.toml 的 per-file-ignores。
from zmlx.tfc._base import *  # noqa: F401,F403
from zmlx.tfc._keys import cell_keys, face_keys, flu_keys
from zmlx.tfc._opts import SOLVE_OPT_KEYS, check_opts, merge_opts
from zmlx.tfc._plt import show_cells
from zmlx.ui import gui, progress, show_attrs
from zmlx.utils import Field, GuiIterator, SaveManager, SeepageCellMonitor, get_gui_iter


@clock
def _apply_diffusions(*models):
    """
    应用模型中的扩散计算

    Args:
        *models: Seepage 模型对象列表

    Returns:
        None

    该函数通过遍历模型列表，检查每个模型是否有定义的扩散计算（通过检查 diffusions 是否为空）。
    如果满足条件，则调用模型的 get_diffusion 方法获取扩散计算对象，并使用模型的时间步长（dt）
    调用扩散计算对象的 react 方法进行扩散计算。
    """
    for model in models:
        diffusions = model.temps.get('diffusions')
        if diffusions is None:
            continue
        for update in diffusions:
            update(model, get_dt(model))


@clock
def _exchange_heat(*models, pool=None):
    """
    模型中流体和固体之间交换热

    实现说明：内核（``exchange_heat``）——按
    ``g_heat``（Cell 的流固换热系数）与两边温差交换能量。

    Args:
        models: Seepage 模型对象列表
        pool: 可选的线程池对象，用于并行计算（默认为 None）

    Returns:
        None

    该函数通过遍历模型列表，检查每个模型是否启用了热交换功能（通过检查标签 'disable_heat_exchange'），
    并检查模型中是否有定义的流体定义（通过检查 fludef_number 是否大于 0）。如果满足条件，则调用模型的
    exchange_heat 方法进行热交换计算。计算时使用模型的时间步长（dt），以及热交换相关的单元格属性键
    （ca_g, ca_t, ca_mc）和流体属性键（fa_t, fa_c）。如果提供了线程池对象，则并行计算热交换。

    Notes:
        开关：模型带 ``disable_heat_exchange`` tag 时跳过；没有流体定义
        （``fludef_number == 0``）时也跳过。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— disable_heat_exchange tag 与
    fludef_number 两个跳过条件。

    Modified by DeepSeek, 2026-11-20: 补实现说明（内核
    与 Cell 的 ``g_heat`` 语义）。
    """
    if len(models) <= 1:
        pool = None

    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        if model.not_has_tag('disable_heat_exchange') and model.fludef_number > 0:
            model.exchange_heat(
                dt=get_dt(model),
                ca_g=model.get_cell_key('g_heat'),
                ca_t=model.get_cell_key('temperature'),
                ca_mc=model.get_cell_key('mc'),
                fa_t=model.get_flu_key('temperature'),
                fa_c=model.get_flu_key('specific_heat'),
                pool=pool
            )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕


@clock
def _apply_reactions(*models, pool=None):
    """
    应用模型中的化学反应

    Args:
        *models: Seepage 模型对象列表
        pool: 可选的线程池对象，用于并行计算（默认为 None）

    Returns:
        None

    该函数通过遍历模型列表，检查每个模型是否有定义的化学反应（通过检查 reaction_number 是否大于 0）。
    如果满足条件，则调用模型的 get_reaction 方法获取化学反应对象，并使用模型的时间步长（dt）和其他参数
    调用化学反应对象的 react 方法进行化学反应计算。如果提供了线程池对象，则并行计算化学反应。
    """
    if len(models) <= 1:
        pool = None

    reaction_number = 0
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        reaction_number = max(reaction_number, model.reaction_number)

    for idx in range(reaction_number):
        for model in models:
            assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
            opts = model.temps['iterate_opts']
            if idx < model.reaction_number:
                reaction = model.get_reaction(idx)
                assert isinstance(reaction, Seepage.Reaction)
                react_bufs = opts.get('react_bufs')
                buf = None
                if react_bufs is not None:
                    if idx < len(react_bufs):
                        # 使用这个buf
                        #   (必须确保这个buf是一个double类型的指针，并且长度等于cell_number)
                        buf = react_bufs[idx]
                reaction.react(model, get_dt(model), buf=buf, pool=pool)

        if isinstance(pool, ThreadPool):
            pool.sync()  # 等待放入pool中的任务执行完毕


def iterate(*local_opts: Union[Seepage, dict], pool: Optional[ThreadPool] = None,
            strict: bool = False, model: Optional[Seepage] = None,
            **global_opts) -> int:
    """
    在时间上向前迭代一次：按固定顺序执行 TFC 的全部过程。tfc 设计的最终目标，
    就是模型的求解只需要调用这一个函数。

    Args:
        *local_opts: 每个模型一个参数，可以是 ``Seepage`` 对象，也可以是
            ``dict(model=..., **选项)``（逐个模型覆盖全局选项）。
        pool: 线程池。模型数 > 1 时用于并行（为 None 会发 UserWarning）。
        strict: 为 True 时，``**global_opts`` / 局部 dict 里出现下面列表之外的键会直接抛
            ``TypeError``（消息含拼写建议），不会带着「没生效的选项」继续跑；默认 False
            保持历史行为（静默接受、记录到 ``model.temps['ignored_iterate_opts']``，
            ``tfc.check_seepage`` 会提示）。给 AI 生成或手写的新脚本建议用
            ``tfc.iterate(model, strict=True, ...)``。
        model: 可选的关键字写法，等价于把单个模型放进位置参数：
            ``tfc.iterate(model=m, ...)`` 与 ``tfc.iterate(m, ...)`` 完全等价。
            它主要是兼容既有外部脚本的写法；与位置参数同时给会抛 ``TypeError``，
            多个模型请全部用位置参数。
        **global_opts: 所有模型共享的选项，见下方「可用的选项」。

    可用的选项（``**global_opts`` / 每个 dict 里的键，后者覆盖前者）：
        condition (callable)：``condition(model) -> bool``；返回 False 时本步
            **跳过**该模型（被跳过的模型不计入返回值）；
        time_max (float)：模型时间 ``>= time_max`` 时跳过该模型 [s]；
        dt (float)：本步强制使用的步长 [s]；给 ``int`` 也行（内部会转成
            float，与 ``3600.0`` 等价）；
            不给时沿用模型里的 ``dt``；
        slots (dict)：槽函数字典（名字 -> 可调用对象），供 ``_time`` / ``_step`` /
            ``_sand`` 等按名字取用；未给时只用标准槽；
        cond_updaters (list[callable])：gr 更新之后额外调用 ``update(model)``，
            用于自定义 cond 修正；
        diffusions (list[callable])：额外的扩散更新器，按 ``update(model, dt)``
            调用（在 ``_cap`` 之前）。
        react_bufs (list)：化学反应用的缓冲区列表（每项对应一个反应，通常是
            ``get_pointer64(array)`` 得到的指针，数组长度 >= ``cell_number``）；
            不传时反应的 ``buf=None``。

    Returns:
        int: 实际迭代的模型数量；所有模型都被 condition / time_max 跳过时返回 0

    基本的使用方法：
        iterate(model: Seepage): 迭代一个模型;
        iterate(model1, model2, ..., modelN, *, pool=the_thread_pool): 并行地迭代多个模型.

    Notes:
        每一步按固定顺序执行：_time → _step → _fluid → _inj → _prod → _heating →
        _solid.backup → _cond → iterate_flow → diffusions → _cap → _diff →
        _solid.restore → _sand → iterate_thermal → _exchange_heat →
        _apply_reactions → 更新 time / step / dt。

        各段的开关由模型 tag 控制（disable_flow / disable_ther /
        disable_heat_exchange / disable_update_den / disable_update_vis /
        disable_update_dt / has_solid），见本模块的 tag 表。

        副作用：调用前清空 ``dt_next`` 建议；结束时 ``time += dt``、``step += 1``，
        并在未禁用时用 ``dt_next`` 更新下一步的 ``dt``（夹在 dt_min / dt_max 之间）。
        本次的选项字典会存到 ``model.temps['iterate_opts']``。默认情况下**不认识的键
        不会报错**（可能只是留在里面不生效）；未知键名同时记录到
        ``model.temps['ignored_iterate_opts']``，``tfc.check_seepage`` 会给出提示。
        ``strict=True`` 时未知键直接抛 ``TypeError``。

    示例::

        # 单模型：走一步
        tfc.iterate(model)

        # 指定步长，最多走到 1e6 秒
        tfc.iterate(model, dt=3600.0, time_max=1.0e6)

        # 两个模型并行
        tfc.iterate(model1, model2, pool=ThreadPool())

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 每步的执行顺序，以及控制各段开关的 tag。

    Modified by DeepSeek, 2026-11-20: 补「可用的选项」表（condition / time_max /
    dt / slots / cond_updaters / diffusions 此前只存在于函数体）、返回值语义、
    dt_next 的副作用与「不认识的选项不报错」的行为；补用法示例。

    Modified by DeepSeek, 2026-11-27: ``dt`` 不再要求必须是 float —— 传 int
    （如 ``dt=3600``）时转成 float 使用，与 ``dt=3600.0`` 结果一致；非实数
    （如字符串）改为抛 TypeError。原先的 assert 在 ``python -O`` 下会被去掉，
    等于校验形同虚设。

    Modified by DeepSeek, 2026-12-15: 新增 ``strict`` 选项键校验（未知键抛 TypeError，
    带拼写建议）；默认路径仍静默容忍，但把未知键名记到
    ``model.temps['ignored_iterate_opts']`` 供 ``check_seepage`` 复查。
    Modified by DeepSeek, 2026-12-15: 无效的位置参数 / dict 里的 model 从 assert 改为 TypeError（python -O 也不会跳过校验）。
    Modified by DeepSeek, 2026-12-15: 「可用的选项」补 ``react_bufs``。

    Modified by DeepSeek, 2026-12-15: 支持 ``iterate(model=m, ...)`` 关键字写法 ——
    此前 ``model=`` 会落进 ``**global_opts`` 被静默忽略、实际迭代 0 个模型（外部
    igg-hydrate-works 里有多个这样的调用）；现在与位置参数 ``iterate(m, ...)`` 等价。
    """
    if gui.exists():  # 添加断点，从而使得在这里可以暂停和终止
        gui.break_point()

    # 需要被迭代的模型列表
    models = []

    if model is not None:
        if len(local_opts) > 0:
            raise TypeError(
                'tfc.iterate: 已经用位置参数传了模型，就不要再传 model=...；'
                '多个模型请全部用位置参数，例如 tfc.iterate(model1, model2)。')
        local_opts = (model,)

    for local_opt in local_opts:
        if not isinstance(local_opt, (Seepage, dict)):
            raise TypeError(
                f'tfc.iterate: 每个位置参数必须是 Seepage 或选项 dict，'
                f'实际是 {type(local_opt).__name__}: {local_opt!r}')
        # 解析出model
        if isinstance(local_opt, dict):
            local_opt = local_opt.copy()  # 使得这个列表，后续还可以使用
            model = local_opt.pop('model', None)
            if not isinstance(model, Seepage):
                raise TypeError(
                    f'tfc.iterate: 选项 dict 里的 model 必须是 Seepage，'
                    f'实际是 {type(model).__name__}: {model!r}')
        else:
            model = local_opt
            local_opt = {}

        # 所有用来迭代的选项
        opts = merge_opts(global_opts, local_opt)

        # 未知选项校验：默认只记录（check_seepage 会提示），strict=True 直接报错。
        model.temps['ignored_iterate_opts'] = check_opts(opts, 'iterate', strict=strict)

        # 判断是否满足迭代的条件. 如果满足条件，则继续迭代；否则，跳过该模型。
        condition = opts.pop('condition', None)
        if callable(condition):
            if not condition(model):  # 不满足需要迭代的条件，则直接退出迭代
                continue

        time_max = opts.pop('time_max', None)  # 允许时间的最大值
        if time_max is not None:
            if get_time(model) >= time_max:
                continue

        # 设置slots
        model.temps['slots'] = merge_opts(
            global_opts.get('slots'), local_opt.get('slots'))

        # 设置cond_updaters
        model.temps['cond_updaters'] = opts.get('cond_updaters')

        # 设置额外的diffusions
        model.temps['diffusions'] = opts.get('diffusions')

        # 迭代的选项
        model.temps['iterate_opts'] = opts

        dt = opts.get('dt')
        if dt is not None:  # 在参数中给定了dt，则直接使用给定的dt
            # 只要求「实数」：3600 这种 int 是很自然的写法，不该因为不是 float 就失败
            # （2026-11-27 起 int 会自动转成 float，结果与传 3600.0 完全一致）。
            if isinstance(dt, bool) or not isinstance(dt, Real):
                raise TypeError(f'dt must be a real number (int/float), but got '
                                f'{type(dt).__name__}: {dt!r}')
            set_dt(model, float(dt))

        # 记录模型，这些模型将在后续被迭代
        models.append(model)

    if len(models) == 0:  # 不需要迭代
        return 0

    if len(models) <= 1:  # 不需要并行
        pool = None
    elif pool is None:
        warn(
            'The pool is None, but there are more than 1 models to iterate.', UserWarning, stacklevel=2)

    # 首先，要清空dt_next.
    for model in models:
        clear_dt_next(model)

    # 执行定时器函数 (此过程会读取model.temps['slots'])
    _time.iterate(*models)

    # 执行step迭代 (读取model.temps['slots'])
    _step.iterate(*models)

    # 迭代流体的性质
    _fluid.iterate(*models, pool=pool)

    # 流体注入
    _inj.iterate(*models, pool=pool)

    # 尝试修改边界的压力，从而使得流体生产 (使用模型内部定义的time)
    #   since 2024-6-12
    _prod.iterate(*models)

    # 对流体进行加热
    _heating.iterate(*models)

    # 备份固体
    #  注意，在solid_buffer.backup和solid_buffer.restore之间，最后一种物质不存在
    _solid.backup(*models, pool=pool)

    # 更新cond(基于gr以及cond_updaters)
    _cond.iterate(*models, pool=pool)

    # 迭代流体. 注意在迭代之后，可能会添加dt_next的配置.
    #   注意，此处添加recommend_dt选项(即便model中没有这个tag)，用于自动步长管理.
    iterate_flow(*models, pool=pool, recommend_dt=True)

    # 执行所有的扩散操作，这一步需要在没有固体存在的条件下进行
    _apply_diffusions(*models)

    # 执行毛管力相关的操作
    _cap.iterate(*models)

    # 执行新版本的扩散操作
    _diff.iterate(*models, pool=pool, recommend_dt=True)

    # 恢复备份的固体
    _solid.restore(*models, pool=pool)

    # 更新砂子的体积（检查在slots中是否有自定义的update_sand）
    _sand.iterate(*models, check_slots=True)

    # 更新传热。
    #   注意，此处添加recommend_dt选项(即便model中没有这个tag)，用于自动步长管理.
    iterate_thermal(*models, pool=pool, recommend_dt=True)

    # 热交换
    _exchange_heat(*models, pool=pool)

    # 化学反应
    _apply_reactions(*models, pool=pool)

    # 更新模型的time和step状态
    for model in models:
        assert isinstance(model, Seepage), f'The model is not Seepage. model type = {type(model)}'
        t0 = get_time(model)
        dt = get_dt(model)
        assert isinstance(t0, float) and isinstance(dt, float)
        set_time(model, t0 + dt)
        set_step(model, get_step(model) + 1)

    # 更新时间步长（设置动态时间步长）
    for model in models:
        if not model.has_tag('disable_update_dt'):
            dt = get_dt_next(model, clear=False)  # 不清空dt_next（在下一轮迭代的之前清空）.
            assert isinstance(dt, float), f'dt must be float. dt = {dt}'
            set_dt(model, dt)  # 修改dt为下一步建议使用的值

    return len(models)  # 执行迭代的model的数量


def parallel_iterate(*args, **kwargs):
    """
    :func:`iterate` 的弃用别名（2026-12-9 后移除）；直接改用 :func:`iterate`。

    参数原样转发，行为与 :func:`iterate` 完全一致。

    Returns:
        int: 与 :func:`iterate` 相同 —— 实际迭代的模型数量

    Modified by DeepSeek, 2026-11-20: 补 docstring —— 说明它是转发 shim、移除日期
    与替代函数（此前完全没有文档）。
    """
    warn(
        'parallel_iterate is deprecated (will be removed after 2026-12-9), use iterate instead',
        DeprecationWarning, stacklevel=2)
    return iterate(*args, **kwargs)


def iterate_until(*local_opts: Union[Seepage, dict], pool: Optional[ThreadPool] = None,
                  target_time: float = 1.0e200,
                  n_loop_max: int = 9999999999,
                  model: Optional[Seepage] = None, **global_opts):
    """
    反复调用 :func:`iterate`，直到所有模型都达到 ``target_time``（或跑满
    ``n_loop_max`` 次）。返回实际循环次数与累计迭代的模型次数。

    Args:
        *local_opts: 与 :func:`iterate` 相同（``Seepage`` 或选项 dict）。
        pool: 线程池，透传给每轮的 :func:`iterate`。
        target_time: 目标时间 [s]。``>= 1e30`` 视为「无限」（永远达不到），
            此时函数会发 UserWarning，并要求 ``n_loop_max < 999999999``，
            否则抛 ValueError —— 这是防止无限循环的保护。
        n_loop_max: 最多循环多少次；默认 9999999999。
        model: 可选的关键字写法，等价于把单个模型放进位置参数；
            与位置参数同时给会抛 ``TypeError``。
        **global_opts: 透传给 :func:`iterate` 的全局选项
            （``dt`` / ``slots`` / ``cond_updaters`` / ``diffusions`` 等）。

    Returns:
        tuple[int, int]: ``(n_loop, n_iter)`` —— 实际执行的循环轮数、累计迭代的
        模型次数。第一轮就全部满足条件时返回 ``(0, n)``；跑满 ``n_loop_max``
        仍未达到目标时返回 ``(n_loop_max, n_iter)``。

    示例::

        n_loop, n_iter = tfc.iterate_until(model, target_time=365 * 24 * 3600)
        print(f'循环 {n_loop} 轮，共迭代 {n_iter} 个模型步')

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns / 示例 —— 说明 ``target_time``
    的 1e30 哨兵、``n_loop_max`` 的保护条件（不满足时抛 ValueError），以及返回的是 **(n_loop, n_iter) 二元组**
    （此前只写了一句“并行地迭代”，调用方很容易把它当 int 用）。
    Modified by DeepSeek, 2026-12-15: 无限目标时间下的 n_loop_max 限制从 assert 改为 ValueError。

    Modified by DeepSeek, 2026-12-15: 支持 ``iterate_until(model=m, ...)`` 关键字
    写法（等价于位置参数）；与位置参数同时给抛 TypeError。
    """
    if model is not None:
        if len(local_opts) > 0:
            raise TypeError(
                'tfc.iterate_until: 已经用位置参数传了模型，就不要再传 model=...；'
                '多个模型请全部用位置参数。')
        local_opts = (model,)

    if target_time < 1.0e30:
        def condition(m: Seepage):
            return get_time(m) < target_time
    else:  # 目标时间永远无法达到
        warn('target_time is infinite, so the condition is None.', UserWarning, stacklevel=2)
        # 此时，由于不检查时间终点，因此，必须对迭代次数有限制，以防止死循环
        if not n_loop_max < 999999999:
            raise ValueError(
                f'target_time 为无穷大（>= 1e30）时必须限制循环次数：'
                f'n_loop_max 应小于 999999999，当前为 {n_loop_max!r}')
        condition = None

    n_iter = 0  # 执行迭代的model的数量
    for n_loop in range(n_loop_max):
        n = iterate(*local_opts, pool=pool, condition=condition, **global_opts)
        if n == 0:  # 所有的目标都已经实现了
            return n_loop, n_iter
        else:
            n_iter += n
    return n_loop_max, n_iter


def parallel_sync(*args, **kwargs):
    """
    :func:`iterate_until` 的弃用别名（2026-12-9 后移除）；直接改用
    :func:`iterate_until`。

    参数原样转发，行为与 :func:`iterate_until` 完全一致（返回 ``(n_loop, n_iter)``）。
    此前这里的 docstring 是从 :func:`iterate_until` 复制来的，容易误读成本函数自己有
    独立语义，特此更正。

    Modified by DeepSeek, 2026-11-20: docstring 改为「转发 shim + 移除日期 +
    替代函数」，并说明返回值与 iterate_until 相同（原文本是复制来的）。
    """
    warn(
        'parallel_sync is deprecated (will be removed after 2026-12-9), use iterate_until instead',
        DeprecationWarning, stacklevel=2)
    return iterate_until(*args, **kwargs)


def print_cells(path: Optional[str], model: Optional[Seepage], ca_keys=None, fa_keys=None,
                fmt='%.18e', export_mass=False):
    """
    把 Cell 的属性写成文本表格（供 ``solve`` 的 ``cells/`` 目录使用）。

    列顺序：x, y, z, 压力, 温度, 流体总体积/总质量, 各流体饱和度, 额外 Cell 属性,
    额外流体属性。

    Args:
        path: 输出文件路径；为 None 时直接返回（不写文件）。
        model: Seepage 模型；不是 Seepage 时直接返回。
        ca_keys: 额外的 Cell 属性键（ID）列表。
        fa_keys: 额外的流体属性，形如 ``[(流体ID, 属性名), ...]``。
        fmt: numpy.savetxt 的格式串，默认 ``'%.18e'``。
        export_mass: True 时第 6 列及饱和度按**质量**统计，否则按体积。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与列顺序（原为 175 字、无 Args）。
    """
    if not isinstance(model, Seepage) or path is None:
        return

    assert np is not None

    # 找到所有的流体的ID
    fluid_ids = []
    for i0 in range(model.fludef_number):
        f0 = model.get_fludef(i0)
        if f0.component_number == 0:
            fluid_ids.append([i0, ])
            continue
        for i1 in range(f0.component_number):
            assert f0.get_component(i1).component_number == 0
            fluid_ids.append([i0, i1])

    cells = as_numpy(model).cells
    v = cells.fluid_mass if export_mass else cells.fluid_vol

    vs = []
    for fluid_id in fluid_ids:
        f = as_numpy(model).fluids(*fluid_id)
        s = (f.mass if export_mass else f.vol) / v
        vs.append(s)

    # 返回温度(未必有定义)
    ca_t = model.get_cell_key('temperature')
    if ca_t is not None:
        t = cells.get(ca_t)
    else:
        t = np.zeros(shape=v.shape)

    # 即将保存的数据
    d = join_cols(
        cells.x, cells.y, cells.z, cells.pre, t, v, *vs,
        *([] if ca_keys is None else
          [cells.get(key) for key in ca_keys]),
        *([] if fa_keys is None else
          [as_numpy(model).fluids(*idx).get(key) for idx, key in
           fa_keys]),
    )

    # 保存数据
    np.savetxt(path, d, fmt=fmt)


def _prepare_model(
        model: Optional[Seepage] = None,
        folder: Optional[str] = None,
        fname: Optional[str] = None
) -> Tuple[Optional[Seepage], Optional[str]]:
    if model is None:
        if fname is not None:
            assert os.path.isfile(fname), f'The file not exist: {fname}'
            model = Seepage(path=fname)
            if folder is None:
                folder = os.path.splitext(fname)[0]
    else:
        if fname is not None:  # 此时，尝试保存到此文件
            model.save(make_parent(fname))  # 保存
            if folder is None:
                folder = os.path.splitext(fname)[0]

    # 打印标签
    if folder is not None:
        print_tag(folder=folder)

    return model, folder


def solve(
        model: Optional[Seepage] = None,
        folder=None,
        fname=None,
        gui_mode=None,
        close_after_done=None,
        extra_plot=None,
        show_state=True, gui_iter=None, state_hint=None,
        save_dt=None,
        export_mass=True, export_fa_keys=None,
        time_unit='y',
        slots=None,
        opt_iter=None,  # 用于在iterate的时候的额外的关键词参数.
        hide_console_when_done=False,
        seepage_ext: str = '.seepage',
        plot_gui_only=None,  # 是否只在gui模式下绘图
        forever: bool = False,
        strict: bool = False,
        **opt_sol
):
    """
    反复调用 :func:`iterate` 推进模型，并按时间间隔把结果写盘；返回 None。

    停止条件是「时间到」或「步数到」二者取先到：``time_max`` / ``time_forward``
    与 ``step_max`` / ``step_forward`` 都通过 ``**opt_sol`` 给出（见下方选项表）。
    都不给时内部仍按 ``time_max = 1e100`` / ``step_max = 999999999999`` 处理，
    但在**无头模式**（没有界面）下会直接抛 ``ValueError`` —— 那等于永远算不完，
    而不是「算得久」；确实要无限推进请显式传 ``forever=True``（见 Args）。
    界面里手动调 ``solve`` 不受此限制（可以随时点「停止」）。

    求解选项有两个来源，后者覆盖前者：

    1. 模型 text 配置 ``'solve'``（用 :func:`set_solve` 随模型保存的默认值）；
    2. 本次调用的命名参数与 ``**opt_sol``。

    ⚠️ ``**opt_sol`` 里**不认识的键默认会被静默忽略**（不报错、也不生效）。
    把 ``time_max`` 拼错，等价于「没有时间上限」。给新脚本建议传 ``strict=True``：
    未知键直接抛 ``TypeError``（带拼写建议）；默认 False 时未知键名记录到
    ``model.temps['ignored_solve_opts']`` 并由 ``tfc.check_seepage`` 提示。

    Args:
        model: 要推进的模型；为 None 时必须给 ``fname``，此时从该文件加载模型。
        folder: 结果目录；None 表示**不写盘**（只在内存里推进）。给了 ``fname``
            而 folder 为 None 时，folder 取 ``fname`` 去掉扩展名后的路径。
        fname: 模型存档路径。``model`` 为 None 时用它**加载**；``model`` 不为
            None 时先把当前模型**保存**到该路径，再照常推进。
        gui_mode: 已弃用（2027-07-15 后移除）。是否由 solve 自己启动 GUI；
            新代码请用 ``gui.execute(lambda: tfc.solve(model, ...))`` 包裹。
        close_after_done: 配合已弃用的 ``gui_mode``：GUI 算完是否自动关闭。
            注意：只传 ``close_after_done``（不传 ``gui_mode``）也会被当成
            ``gui_mode=True``，从而走已弃用的「solve 自己起 GUI」路径并发出警告。
        extra_plot: 一个可调用对象，或可调用对象组成的可迭代对象；每个绘图周期
            调用一次，用于刷新自定义图。异常只打印、不中断求解。
        show_state: 是否定期打印 ``step`` / ``dt`` / ``time``（每 50 步一次，结束时一次）。
        gui_iter: 复用的 ``GuiIterator``；None 时内部用
            ``get_gui_iter(iterate, plot=plot)`` 新建。
        state_hint: 打印状态行时加的前缀；None 表示不加。
        save_dt: 写盘间隔 [s]。可以是固定数值，也可以是 ``f(t) -> 间隔``；
            None 表示 ``clamp(0.05 * t, save_dt_min, save_dt_max)``。
        export_mass: 写 ``cells/`` 时导出**质量**（True）还是体积（False）。
        export_fa_keys: 额外的流体属性列，形如 ``[(流体ID, 属性名), ...]``。
        time_unit: 时间单位 ``'y'``（年，默认）/ ``'d'`` / ``'h'``；影响文件名里的
            时间换算与默认写盘间隔。
        slots: 槽函数字典，透传给每步的 :func:`iterate`（优先级高于
            ``opt_iter['slots']``）。
        opt_iter: 每步 ``iterate`` 的额外关键字参数（``dt`` / ``cond_updaters`` /
            ``diffusions`` / ``slots`` 等，见 :func:`iterate`）。
        hide_console_when_done: 算完后是否隐藏控制台窗口。
        seepage_ext: 模型文件的扩展名，默认 ``'.seepage'``。
        plot_gui_only: 是否只在 GUI 下绘图（透传给 ``gui_iter.gui_only``）。
        forever: 是否显式允许「没有终止条件」的无头求解，默认 False。
            默认情况下，**无头模式**（没有打开界面）里 ``time_max`` /
            ``time_forward`` / ``step_max`` / ``step_forward`` 一个都没给时会直接
            抛 ``ValueError`` —— 那不是「算得久」，而是**永远算不完**（脚本会一直卡
            在那里，只能杀进程）。确实需要无限推进（例如自己写循环、靠
            ``monitor`` 观察）时传 ``forever=True`` 显式关闭该检查。
            界面里手动调 ``solve`` 不受影响（界面上可以随时点「停止」）。
        strict: 为 True 时，``**opt_sol`` / ``opt_iter`` 里出现未知键直接抛
            ``TypeError``（消息含拼写建议），在开始推进之前就失败；默认 False 保持
            历史行为（静默忽略，并把键名记到 ``model.temps['ignored_solve_opts']`` /
            ``model.temps['ignored_iterate_opts']`` 供 ``check_seepage`` 复查）。
            给 AI 生成或手写的新脚本建议显式传 ``strict=True``。
        **opt_sol: 求解控制项，见下方「可用的 opt_sol 键」。

    可用的 ``opt_sol`` 键（默认不认识的键被**静默忽略**，``strict=True`` 时报错）：
        time_max (float)：推进到的绝对时间 [s]；
        time_forward (float)：从当前时间起再推进多少秒（等价 ``time_max = t0 + 它``）；
        step_max (int)：推进到的绝对步数；
        step_forward (int)：从当前步数起再推进多少步；
        save_dt_min / save_dt_max (float)：写盘间隔的下限 / 上限 [s]
            （默认分别是 0.01 / 5 个 ``time_unit``）；
        monitor (dict | list[dict])：监测点，必需键 ``cell_ids``，可选
            ``plot_rate``（要画产率曲线的流体序号列表）；
        show_cells (dict)：按给定参数调用 :func:`show_cells` 绘图。

    Notes:
        ``folder`` 不为 None 时的写盘布局::

            folder/models/            模型快照（扩展名 seepage_ext）
            folder/cells/             文本格式的 Cell 数据（print_cells）
            folder/figures/           matplotlib 自动保存目录
            folder/monitor_<i>.txt    第 i 个监测点的数据

        达到停止条件后仍会做最后一次绘图与保存（``save(check_dt=False)``）。
        ``folder=None`` 时所有保存回调拿到 ``path=None``，模型不落盘
        （``Seepage.save`` 对非字符串路径直接跳过）。

    示例::

        # 非 GUI：算到 365 天，结果写到 output/
        tfc.solve(model, folder='output', time_max=365 * 24 * 3600)

        # 只算 1000 步，不写盘
        tfc.solve(model, step_max=1000)

        # 把求解配置随模型保存，之后直接 solve(model)
        tfc.set_solve(model, time_forward=365 * 24 * 3600)
        tfc.solve(model, folder='output')

    Returns:
        None（结果写在 ``folder`` 里，模型对象就地更新）

    Modified by DeepSeek, 2026-11-20: 补全 Args 与 ``opt_sol`` 选项表 ——
    时间/步数上限、写盘间隔、monitor / show_cells 此前只存在于函数体；说明两个
    选项来源的覆盖顺序、未知键被静默忽略的后果、写盘目录布局与停止条件；
    补 ``folder=None`` 不落盘、``fname`` 的加载/保存双重语义与用法示例。

    Modified by DeepSeek, 2026-11-27: 新增 ``forever`` 参数与「无头模式必须给
    终止条件」的检查 —— 原先 ``tfc.solve(model)`` 在脚本里会以 1e100 的时间上限
    无限推进，且没有任何提示（实测会一直打印 step 行、永不返回）。现在这种调用
    直接抛 ValueError（消息里给三种正确写法），确实要无限推进时传 forever=True。

    Modified by DeepSeek, 2026-12-15: 新增 ``strict`` 选项键校验（``opt_sol`` 与
    ``opt_iter`` 的未知键直接抛 TypeError）；默认路径仍静默忽略但记录未知键名到
    ``model.temps``，由 ``check_seepage`` 提示。
    Modified by DeepSeek, 2026-12-15: seepage_ext / gui_iter 的校验从 assert 改为 ValueError / TypeError。
    """
    model, folder = _prepare_model(model=model, folder=folder, fname=fname)
    if not isinstance(model, Seepage):
        return

    assert model is not None

    # step 1. 读取求解选项
    text = model.get_text(key='solve')
    if len(text) > 0:
        opt1 = eval(text)
    else:
        opt1 = {}
    opt_sol = merge_opts(opt1, opt_sol)
    model.temps['ignored_solve_opts'] = check_opts(opt_sol, 'solve', strict=strict)

    # 创建monitor(同时，还保留了之前的配置信息)
    monitors = opt_sol.get('monitor')
    if isinstance(monitors, dict):
        monitors = [monitors]
    elif monitors is None:
        monitors = []

    for item in monitors:
        if isinstance(item, dict):
            item['monitor'] = SeepageCellMonitor(
                get_t=lambda: get_time(model),
                cell=[model.get_cell(i) for i in item.get('cell_ids')])

    if save_dt is None:
        save_dt_min = opt_sol.get(
            'save_dt_min',
            0.01 * SaveManager.get_unit_length(
                time_unit=time_unit))
        save_dt_max = opt_sol.get(
            'save_dt_max',
            5 * SaveManager.get_unit_length(
                time_unit=time_unit))

        def save_dt(time):
            return clamp(time * 0.05, save_dt_min, save_dt_max)

    # 执行数据的保存
    if not isinstance(seepage_ext, str) or len(seepage_ext) < 2 or not seepage_ext.startswith('.'):
        raise ValueError(
            f'tfc.solve: seepage_ext 应为带点号的扩展名（如 ".seepage"），'
            f'实际是 {seepage_ext!r}')
    save_model = SaveManager(
        join_paths(folder, 'models'), save=model.save,
        ext=seepage_ext,
        time_unit=time_unit,
        unit_length='auto',
        dtime=save_dt,
        get_time=lambda: get_time(model),
    )

    # 打印cell
    save_cells = SaveManager(
        join_paths(folder, 'cells'),
        save=lambda name: print_cells(
            name, model=model, export_mass=export_mass, fa_keys=export_fa_keys),
        ext='.txt',
        time_unit=time_unit,
        unit_length='auto',
        dtime=save_dt,
        get_time=lambda: get_time(model),
    )

    # 保存所有
    def save(*args, **kw):
        save_model(*args, **kw)
        save_cells(*args, **kw)

    # 用来绘图的设置(show_cells)
    data = opt_sol.get('show_cells')
    if isinstance(data, dict):
        def do_show():
            show_cells(model, **data)
    else:
        do_show = None

    def plot():
        """
        所有需要绘图的操作

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if do_show is not None:
            do_show()

        try:
            for index in range(len(monitors)):
                item1 = monitors[index]
                assert isinstance(item1, dict)
                monitor = item1.get('monitor')
                assert isinstance(monitor, SeepageCellMonitor)
                plot_rate = item1.get('plot_rate')
                if plot_rate is not None:
                    for idx in plot_rate:
                        monitor.plot_rate(index=idx, caption=f'Rate_{index}.{idx}')  # 显示生产曲线
        except Exception as e:
            print(f'Error when plot the monitor. Error = {e}', file=sys.stderr)

        if extra_plot is not None:  # 一些额外的，非标准的绘图操作
            if callable(extra_plot):
                try:
                    extra_plot()
                except Exception as err:
                    print(f'Error when run the extra plot. Function = {extra_plot.__name__}, Error = {err}',
                          file=sys.stderr)
            elif isinstance(extra_plot, Iterable):
                for extra_plot_i in extra_plot:
                    if callable(extra_plot_i):
                        try:
                            extra_plot_i()
                        except Exception as err:
                            print(f'Error when run the extra plot. Function = {extra_plot_i.__name__}, Error = {err}',
                                  file=sys.stderr)

    def save_monitors():
        if folder is not None:
            for index in range(len(monitors)):
                item2 = monitors[index]
                assert isinstance(item2, dict)
                monitor = item2.get('monitor')
                assert isinstance(monitor, SeepageCellMonitor)
                monitor.save(join_paths(folder, f'monitor_{index}.txt'))

    # 执行最终的迭代
    if gui_iter is None:
        gui_iter = get_gui_iter(iterate, plot=plot)
    else:  # 使用已有的配置(这样，方便多个求解过程，使用全局的iter)
        if not isinstance(gui_iter, GuiIterator):
            raise TypeError(
                f'tfc.solve: gui_iter 应为 GuiIterator，'
                f'实际是 {type(gui_iter).__name__}')
        gui_iter.iterate = iterate
        gui_iter.plot = plot

    if plot_gui_only is not None:
        gui_iter.gui_only = plot_gui_only

    # 求解到的最大的时间
    time_max = opt_sol.get('time_max')
    time_forward = opt_sol.get('time_forward')
    if time_max is None and time_forward is not None:
        time_max = get_time(model) + time_forward
    if time_max is None:  # 给定默认值
        time_max = 1.0e100

    # 求解到的最大的step
    step_max = opt_sol.get('step_max')
    step_forward = opt_sol.get('step_forward')  # 向前迭代的步数
    if step_max is None and step_forward is not None:
        step_max = get_step(model) + step_forward
    if step_max is None:  # 给定默认值
        step_max = 999999999999

    # 无头模式下**没有任何终止条件**：不是「算得久」，是永远算不完。
    # 这种调用几乎都是漏写（GUI 里可以手动停，脚本里只能杀进程），所以直接报错；
    # 确实需要无限推进时显式传 forever=True。配置也可以来自 set_solve（已合并进 opt_sol）。
    #
    # ⚠️ 两种「将来会开界面」的路径要放行（否则会误伤老脚本）：
    #   1. 已经处在界面里（gui.exists()）；
    #   2. solve 自己起界面（gui_mode=True，或只给 close_after_done 的旧写法）——
    #      但只在**不是无头模式**时才算数：无头下 gui.execute 不会建窗口，仍然没人能停。
    _plan_gui = bool(gui_mode) or (close_after_done is not None and gui_mode is None)
    _gui_will_open = gui.exists() or (_plan_gui and not is_headless())
    if (not forever and not _gui_will_open
            and time_max >= 1.0e100 and step_max >= 999999999999):
        raise ValueError(
            'tfc.solve() 没有终止条件：当前没有界面，且 time_max / time_forward / '
            'step_max / step_forward 一个都没给（模型上也没有用 tfc.set_solve 设过）。'
            '这样会无限推进下去，脚本永远不会返回。请给一个上限，例如：\n'
            "    tfc.solve(model, time_max=365 * 24 * 3600)   # 绝对时间 [s]\n"
            "    tfc.solve(model, time_forward=3600)          # 再推进 3600 s\n"
            "    tfc.solve(model, step_max=1000)              # 最多 1000 步\n"
            '确实需要无限推进时，显式传 forever=True。'
        )

    # 状态提示
    if state_hint is None:
        state_hint = ''
    else:
        state_hint = state_hint + ': '

    def do_show_state():
        if show_state:
            print(
                f'{state_hint}step={get_step(model)}, dt={get_dt(model, as_str=True)}, '
                f'time={get_time(model, as_str=True)}')

    time0: float = get_time(model)
    step0: int = get_step(model)

    def get_ratio():
        """
        估计计算完成的比例

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        r1 = (get_time(model) - time0) / max(1.0e-10, time_max - time0)
        r2 = (get_step(model) - step0) / max(1, step_max - step0)
        return min(1.0, max(r1, r2, 0.0))

    def gui_show():
        """
        在界面控件上显示模型的状态

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if gui.exists():
            show_attrs(
                step=dict(name='步数', value=get_step(model)),
                dt=dict(name='步长', value=get_dt(model, as_str=True)),
                time=dict(name='时间', value=get_time(model, as_str=True)),
            )
            progress(label='计算进度', val_range=[0, 1000], value=round(get_ratio() * 1000))

    # 准备iterate的参数
    if opt_iter is None:  # 用于迭代的额外的参数
        opt_iter = {}
    if slots is not None:  # 优先级高于opt_iter
        opt_iter['slots'] = slots
    model.temps['ignored_iterate_opts'] = check_opts(opt_iter, 'iterate', strict=strict)

    def main_loop():  # 主循环
        if folder is not None:  # 设置 matplotlib 自动保存路径
            app_data.put('matplotlib_autosave', join_paths(folder, 'figures'))

        if gui.exists():
            if folder is not None:  # 显示求解的目录
                gui.title(f'Solve Seepage: {folder}')
            else:
                gui.title('Solve Seepage: Data Folder Not Set')

        while get_time(model) < time_max and get_step(model) < step_max:
            gui_iter(model, **opt_iter)
            save()

            for item3 in monitors:  # 更新所有的监控点
                monitor = item3.get('monitor')
                # ⚠️ 采样间隔要跟着**本步实际用的 dt**走，不能写死 3600.0：
                #    monitor.update(dt) 的 dt 是「记录数据的最小时间间隔」
                #    （见 SeepageCellMonitor.update）。写死 1 小时会让采样率与
                #    物理步长脱钩 —— dt_max 大于 1 小时时每步都记，小于 1 小时
                #    时最多每小时才记一次，产率曲线随之失真。
                # ⚠️ 但仍要留一个**下限**：步长通常远小于 1 小时，若完全跟随
                #    步长就等于「每步都记」，vt/vm 会随步数线性膨胀（长算例的
                #    内存与存档都会成倍增长）。取 1 小时既保留了原先的采样密度，
                #    又能在步长大于 1 小时时按步记录。
                monitor.update(dt=max(get_dt(model), 3600.0))

            gui_show()

            if get_step(model) % 50 == 0:
                do_show_state()
                save_monitors()

        # 显示并保存最终的状态
        gui_show()
        do_show_state()
        save_monitors()

        if hide_console_when_done:  # 求解完成后，隐藏控制台
            gui.hide_console()

        gui_iter.plot_all()
        save(check_dt=False)  # 保存最终状态

    if close_after_done is not None and gui_mode is None:
        # 如果指定了close_after_done，那么一定是要使用界面
        gui_mode = True

    if gui_mode is None:  # 默认不使用界面
        gui_mode = False

    if close_after_done is None:  # 默认计算技术要关闭界面
        close_after_done = True

    if gui.exists():  # 是在gui中被调用的，此时不需要再生成界面
        gui_mode = False

    if gui_mode:  # 警告：solve 内部启动 GUI 将在 1 年内弃用
        warn(
            'tfc.solve(gui_mode=True) is deprecated and will be removed after 2027-07-15. '
            'Please use gui.execute() to wrap the solve call instead:\n'
            '    gui.execute(lambda: tfc.solve(model, ...), close_after_done=False)\n'
            'See demo examples: zmlx/demos/hydrate/prod_v2_inj_hot_water.py, '
            'zmlx/demos/hydrate/prod_v2_electric_heating.py, '
            'zmlx/demos/flow_2ph/wat_disp_oil.py',
            DeprecationWarning, stacklevel=2)
        gui.execute(func=main_loop, close_after_done=close_after_done)
    else:
        main_loop()


def get_inited(
        fludefs=None, reactions=None, gravity=None, path=None,
        time=None, dt=None, dv_relative=None,
        dt_max=None, dt_min=None,
        keys=None, tags=None, model_attrs=None):
    """
    创建一个模型，初始化必要的属性
    Args:
        fludefs: 流体定义列表，默认值为 None
        reactions: 化学反应定义列表，默认值为 None
        gravity: 重力向量，默认值为 None
        path: 模型路径，默认值为 None
        time: 初始时间，默认值为 None
        dt: 初始时间步长，默认值为 None
        dv_relative: 相对体积变化率，默认值为 None
        dt_max: 最大时间步长，默认值为 None
        dt_min: 最小时间步长，默认值为 None
        keys: 模型键值对，默认值为 None
        tags: 模型标签列表，默认值为 None
        model_attrs: 模型额外属性列表，默认值为 None

    Returns:
        Seepage 模型对象

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: gravity 长度不是 3 时从 assert 改为 ValueError。
    Modified by DeepSeek, 2026-12-15: fludefs 传单个 FluDef 时抛 TypeError（提示放进列表）。
    """
    model = Seepage(path=path)

    if keys is not None:
        # 预定义一些keys;
        # 主要目的是为了保证两个Seepage的keys的一致，
        # 在两个Seepage需要交互的时候，很重要.
        model.set_keys(**keys)

    if tags is not None:
        # 预定义的tags; since 2024-5-8
        model.add_tag(*tags)

    if model_attrs is not None:
        # 添加额外的模型属性  since 2024-5-8
        for key, value in model_attrs:
            set_attr(model, key=key, value=value)

    # 添加流体的定义和反应的定义 (since 2023-4-5)
    model.clear_fludefs()  # 首先，要清空已经存在的流体定义.
    if fludefs is not None:
        if isinstance(fludefs, FluDef):
            raise TypeError(
                'fludefs 必须是流体定义的列表，例如 '
                "fludefs=[create_h2o(name='h2o')]；不要直接传单个 FluDef。")
        for flu in fludefs:
            model.add_fludef(FluDef.create(flu))

    model.clear_reactions()  # 清空已经存在的定义.
    if reactions is not None:
        for r in reactions:
            add_reaction(model, r)

    if gravity is not None:
        if len(gravity) != 3:
            raise ValueError(
                f'gravity 必须是长度为 3 的向量 [gx, gy, gz]（单位 m/s²），'
                f'实际是 {gravity!r}')
        model.gravity = gravity
        if point_distance(gravity, [0, 0, -10]) > 1.0:
            print(f'Warning: In general, gravity should be [0,0, -10], '
                  f'but here it is {gravity}, '
                  f'please make sure this is the setting you need', file=sys.stderr)

    if time is not None:
        set_time(model, time)

    if dt is not None:
        set_dt(model, dt)

    if dt_min is not None:
        set_dt_min(model, dt_min)

    if dt_max is not None:
        set_dt_max(model, dt_max)

    if dv_relative is not None:
        set_dv_relative(model, dv_relative)

    return model


def add_injector(model: Seepage, data):
    """
    向模型中添加注入器
    Args:
        model: 渗流模型
        data: 注入器的定义字典

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if data is None:
        return
    elif isinstance(data, dict):
        model.add_injector(**data)
    else:
        for item in data:
            add_injector(model, data=item)


def create(
        mesh: Optional[SeepageMesh] = None,
        *,
        disable_update_den: bool = False,
        disable_update_vis: bool = False,
        disable_ther: bool = False,
        disable_heat_exchange: bool = False,
        fludefs=None,
        has_solid: bool = False,
        reactions=None,
        gravity=None,
        dt_max=None, dt_min=None, dt_ini=None,
        dv_relative=None, cfl=None, flow_cfl=None, thermal_cfl=None,
        gr=None, bk_fv=None, bk_g=None, caps=None,
        keys: Optional[Dict[str, int]] = None,
        tags: Optional[List[str]] = None,
        kr=None,
        default_kr=None,
        model_attrs: Optional[Dict[str, float]] = None,
        prods=None,
        warnings_ignored=None, injectors=None, texts=None,
        strict: bool = False,
        **kwargs) -> Seepage:
    """
    创建一个渗流模型。
    Args:
        mesh: SeepageMesh网格对象，默认值为 None
        disable_update_den: 是否禁用密度更新，默认值为 False
        disable_update_vis: 是否禁用粘度更新，默认值为 False
        disable_ther: 是否禁用热更新，默认值为 False
        disable_heat_exchange: 是否禁用热交换，默认值为 False
        fludefs: 流体定义列表，默认值为 None
        has_solid: 是否包含固体(将最后一种流体作为固体)，默认值为 False
        reactions: 化学反应定义列表，默认值为 None
        gravity: 重力向量，默认值为 None
        dt_max: 最大时间步长，默认值为 None
        dt_min: 最小时间步长，默认值为 None
        dt_ini: 初始时间步长，默认值为 None
        dv_relative: 在一个dt内，流过的最大体积和网格体积的比值，用以控制dt的大小，默认值为 None
        cfl: CFL系数，默认值为 None
        flow_cfl: 流动CFL系数，默认值为 None
        thermal_cfl: 热导CFL系数，默认值为 None
        gr: 以``g0``为基准、按"v/fv0"（流体体积/初始压力下的孔隙体积）折减导流能力的曲线
            （**不是**相渗 ``kr``）。通常由``zmlx.krs.create_krf(...)``生成
            （``as_interp=True``）。
            给了它之后：
            <br>- 会被``add_gr``存进模型，并把返回的编号写进所有Face的``igr``属性；
            <br>- ``bk_fv``/``bk_g``未显式指定时会自动为True（备份``fv0``/``g0``），
              这三样是``update_cond``的前提；
            <br>- ``tfc``每步都会按``cond = g0*gr(v/fv0)``改写cond。
            <br>默认值为None（不启用，此时cond不会被自动改写）。
        bk_fv: 是否备份初始的流体体积（Cell的``fv0``属性，gr更新的**分母**基准；
             应包含作为最后一种流体的固体），默认值为 None；None 表示自动取
             ``gr_number > 0``（与``bk_g``相同）。若配了gr却显式设 False，
             ``fv0``键可能没注册，``_cond.iterate`` 会整个模型都不更新。
        bk_g: 是否备份初始的导流能力（Face的``g0``属性），默认值为 None。
             None 表示**自动**：取 ``gr_number > 0`` —— 给了``gr``就备份
             （``g0 = area*perm/length``），没给就不写。``g0``是gr更新的基准，
             配了gr却不备份的话，整个模型都不会进入``update_cond``（``g0``键可能
             根本没注册）；即使键已注册，没有值的Face也会被逐条静默跳过
             （见``Seepage.update_cond``）。
        caps: 毛管压力的定义，默认值为 None
        keys: 模型键值对(预先定义好，不需要后续在动态添加了)，默认值为 None
        tags: 标签列表（任意字符串；tfc 约定的 tag 如 has_solid / disable_flow /
            check_dt 见本模块的 tag 表），默认值为 None
        kr: 相对渗透率曲线的列表（**不是**"渗透率变化率"），默认值为 None。<br>
            每项是<b>二元</b>或<b>三元</b>组：
            <br>- ``(编号, Interp1)``：直接给曲线对象；
            <br>- ``(编号, 饱和度数组, kr数组)``：给 (x, y) 数据。
            <br>编号通常是 int（编号 i 默认就是"第 i 种流体的相渗"，见
            ``Seepage.set_kr``）；也可以是流体的<b>名字</b>，内部走 ``find_fludef``
            并要求唯一。⚠️ 但 ``zmlx.fluids.create_*()`` 造出的 FluDef **默认没有名字**
            （``name == ''``），此时按名字设置会失败且报错很不直观
            （``find_fludef`` 返回 None，最终抛 ``TypeError``），
            所以用名字时请先显式设置 ``fludef.name``。
        default_kr: 默认相对渗透率曲线（兜底曲线），默认值为 None（不修改）。<br>
            当某流体的相渗编号越界、或该位置是空槽时，用它计算。<br>
            ⚠️ 不设置时模型自带一条 ``(s³−0.2³)/(1−0.2³)``，**不是** 0 或 s 本身。
        prods: 控制流体的产出，默认值为 None
        warnings_ignored: 忽略的警告列表，默认值为 None
        injectors: 注入器定义列表，默认值为 None
        texts: 文本列表，默认值为 None
        strict: 是否把「未知的建模参数」当成错误，默认 False（只发警告）。
            为 True 时，``create(**kwargs)`` 里出现 ``set_model`` 不认识的键会直接抛
            ``TypeError``（消息含拼写建议），而不是建出一个「参数没生效」的模型。
            给「宁可报错也不要错模型」的调用方用（例如 AI 生成的脚本）。
        model_attrs: 模型额外属性列表，默认值为 None

    Notes:
        建模参数（``porosity`` / ``perm`` / ``heat_cond`` / ``p`` / ``s`` 等）通过
        ``**kwargs`` 透传给 :func:`set_model`，最终由 :func:`set_face` 写成 Face 的
        ``perm`` / ``cond`` / ``g_heat``（给了 ``heat_cond`` 时）和 ``igr``（``gr``
        不为 None 时）；``g0`` 还要 ``bk_g=True`` 才写。
        ``area`` / ``length`` 由 :func:`add_mesh` 从网格写入（所以要先有 mesh / 网格）；
        没有 mesh 时请自己保证 Face 已有这两个属性。``rate`` / ``inertia``
        **不在这里写**：要算惯性请自己注册并赋值（见本模块模块文档的 Face 属性表）。
        Cell 侧由 :func:`set_model` → :func:`set_cell` 写 ``temperature`` / ``mc`` /
        ``g_heat``（``vol`` 由 ``add_mesh`` 提供）；``fv0`` 只在 ``bk_fv=True`` 时写
        （``create`` 未给 ``gr`` 时 ``bk_fv`` 默认为 False，所以不会备份 ``fv0``）。
        流体侧由 :func:`set_cell_ini` 写 ``temperature``，并从 ``FluDef`` 复制
        ``specific_heat`` / 当前 den、vis。

    建模参数（经 ``**kwargs`` 透传给 :func:`set_model`）：
        这些参数**不在本函数的签名里**，但它们是建模时最常用的量；都可给常数，
        也可给 ``f(x, y, z) -> 值`` 的分布（由 ``Field`` 包装后逐 Cell 调用）：
            porosity (float)：孔隙度，默认 0.1；
            perm (float)：渗透率 [m²]，默认 1e-14；
            p (float)：初始压力 [Pa]，**没有默认值**（见下方 ⚠️）；
            s (dict | list | float)：各相初始饱和度（按流体名 / 序号），默认 None；
            temperature (float)：初始温度 [K]，默认 280；
            denc (float)：土体体积热容 [J/(m³·K)]，默认 1e6；
            dist (float)：流体-土体换热距离 [m]，默认 0.1（越小换热越快）；
            pore_modulus (float)：孔隙刚度 [Pa]，默认 1000e6；
            heat_cond (float)：导热系数 [W/(m·K)]，默认 1.0；
            sample_dist (float)：取样距离 [m]；
            pore_modulus_range：孔隙刚度范围 [Pa]；
            use_mass (bool)：按质量（而非体积）填充流体，默认 False。

        ⚠️ **``p`` 必须给**（``create`` 自身没有 ``p`` 参数，透传给 ``set_model``，
        而 ``set_model`` 的默认值是 None）：不给 ``p`` 时
        ``set_cell_ini`` 会跳过 ``set_pore`` 与 ``fill``，Cell 里没有孔隙压力、
        也没有流体（``fluid_vol`` / ``pre`` 停在哨兵值 1e-100），模型看起来建成了，
        但流动算不出东西。同理，不给 ``s`` 只建孔隙、不填流体。

        ⚠️ 写错参数名（如 ``poro=`` / ``k=``）**默认不会抛异常**：它会被
        ``set_model`` 的 ``**ignores`` 丢掉。现在会发一条 UserWarning（带
        「``poro`` → 应写 ``porosity``」这类拼写提示）并记进
        ``model.temps['ignored_kwargs']``，``tfc.check_seepage`` 也能复查到；
        想让这类错误**直接失败**，传 ``strict=True``（此时抛 TypeError）。

    Returns:
        Seepage 模型对象

    Modified by DeepSeek, 2026-11-19: bk_g / bk_fv 的说明补全 —— None 的自动规则
    （gr_number > 0）、与 gr 的依赖关系、不备份时 update_cond 静默跳过的后果；
    gr 的说明改为"以 g0 为基准的导流折减曲线"（原句把 g0 放在定语里、难读）；
    另补 Notes：``**kwargs`` 透传到 set_model/set_face 写哪些 Face 属性，以及
    Cell 侧由 set_cell 写 temperature / mc / fv0 / g_heat、流体侧由 set_cell_ini
    写 temperature 并复制 specific_heat / den / vis；tags 参数补 tfc 约定 tag 指引。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 含固体；无 gr 时 bk_fv=False
    所以不写 fv0；显式 False 会让整个模型跳过 update_cond；g_heat/igr 只在有参数时写。

    Modified by DeepSeek, 2026-11-20: 新增「建模参数」小节 —— 把只存在于
    ``set_model`` 签名里的 porosity / perm / p / s / temperature / denc / dist /
    pore_modulus / heat_cond 等按「量 + 单位 + 默认值」列表；补两条会写出错误
    模型的告警：``p`` 不给时 Cell 不建孔隙也不填流体（fluid_vol 停在 1e-100）、
    参数名写错只会往 stderr 打一行 Warning 而不抛异常。

    Modified by DeepSeek, 2026-11-27: 新增 ``strict`` 参数（未知建模参数直接抛
    TypeError）；未知参数的说明从「stderr 一行 Warning」改为「UserWarning + 拼写
    建议 + 记进 model.temps['ignored_kwargs']」。
    Modified by DeepSeek, 2026-12-15: gravity / kr / prods / texts 的输入校验从 assert 改为 TypeError / ValueError（消息含实际值与要求）。
    Modified by DeepSeek, 2026-12-15: mesh 非 SeepageMesh / fludefs 传单个 FluDef 时
    抛 TypeError（含实际类型或正确写法）。
    """
    model = Seepage()
    if warnings_ignored is None:  # 忽略掉的警告
        warnings_ignored = set()

    if keys is not None:
        # 预定义一些keys; 主要目的是为了保证两个Seepage的keys的一致，
        # 在两个Seepage需要交互的时候，很重要.
        model.set_keys(**keys)

    if tags is not None:
        # 预定义的tags; since 2024-5-8
        model.add_tag(*tags)

    if disable_update_den:
        model.add_tag('disable_update_den')

    if disable_update_vis:
        model.add_tag('disable_update_vis')

    if disable_ther:
        model.add_tag('disable_ther')

    if disable_heat_exchange:
        model.add_tag('disable_heat_exchange')

    if has_solid:
        model.add_tag('has_solid')

    if model_attrs is not None:
        # 添加额外的模型属性  since 2024-5-8
        for key, value in model_attrs:
            set_attr(model, key=key, value=value)

    # 添加流体的定义和反应的定义 (since 2023-4-5)
    model.clear_fludefs()  # 首先，要清空已经存在的流体定义.
    if fludefs is not None:
        if isinstance(fludefs, FluDef):
            raise TypeError(
                'fludefs 必须是流体定义的列表，例如 '
                "fludefs=[create_h2o(name='h2o')]；不要直接传单个 FluDef。")
        for flu in fludefs:
            model.add_fludef(FluDef.create(flu))

    model.clear_reactions()  # 清空已经存在的定义.
    if reactions is not None:
        for r in reactions:
            add_reaction(model, r)

    # 设置重力
    if gravity is not None:
        if len(gravity) != 3:
            raise ValueError(
                f'tfc.create: gravity 必须是长度为 3 的向量 [gx, gy, gz]'
                f'（单位 m/s²），实际是 {gravity!r}')
        model.gravity = gravity
        if point_distance(gravity, [0, 0, -9.8]) > 1.0:
            if 'gravity' not in warnings_ignored:
                warn(f'In general, gravity should be [0, 0, -9.8], '
                              f'but here it is {gravity}, '
                              f'please make sure this is the setting you need',
                              stacklevel=2)

    if dt_max is not None:
        set_dt_max(model, dt_max)

    if dt_min is not None:
        set_dt_min(model, dt_min)

    if dt_ini is not None:
        set_dt(model, dt_ini)

    if dv_relative is not None:
        set_cfl(model, dv_relative)
        warn("dv_relative is deprecated (remove after 2027-6-17), please use cfl instead",
                      DeprecationWarning, stacklevel=2)
    if cfl is not None:
        set_cfl(model, cfl)
    if flow_cfl is not None:
        set_flow_cfl(model, flow_cfl)
    if thermal_cfl is not None:
        set_thermal_cfl(model, thermal_cfl)

    if gr is not None:
        igr = model.add_gr(gr, need_id=True)
    else:
        igr = None

    if kr is not None:  # since 2024-1-26
        # 设置相渗.
        for item in kr:
            if len(item) == 2:
                idx, val = item
                model.set_kr(index=idx, kr=val)
            else:
                if len(item) != 3:
                    raise ValueError(
                        f'tfc.create: kr 的每项应为 (编号, Interp1) 或 '
                        f'(编号, 饱和度数组, kr数组)，实际是 {item!r}')
                idx, x, y = item
                model.set_kr(index=idx, saturation=x, kr=y)

    if default_kr is not None:  # since 2024-5-8
        model.set_default_kr(default_kr)

    if mesh is not None:
        add_mesh(model, mesh)

    if bk_fv is None:  # 未给定数值，则自动设定
        bk_fv = model.gr_number > 0

    if bk_g is None:  # 未给定数值，则自动设定
        bk_g = model.gr_number > 0

    # 对模型的细节进行必要的配置
    set_model(
        model,
        mesh=mesh,  # Add mesh since 2025-6-23
        igr=igr, bk_fv=bk_fv, bk_g=bk_g, strict=strict, **kwargs)

    # 添加注入点 since 24-6-20
    add_injector(model, data=injectors)

    # 添加毛管效应.
    if caps is not None:
        for cap in caps:
            _cap.add_setting(model, **cap)

    if prods is not None:  # 添加用于生产的压力控制.
        if isinstance(prods, dict):
            prods = [prods, ]
        for item in prods:
            if not isinstance(item, dict):
                raise TypeError(
                    f'tfc.create: prods 的每一项必须是 dict（如 '
                    f'{{"index": 0, "t": [0, 1e20], "p": [3e6, 3e6]}}），'
                    f'实际是 {type(item).__name__}: {item!r}')
            _prod.add_setting(model, **item)

    # 添加文本属性
    if texts is not None:
        if not isinstance(texts, dict):
            raise TypeError(
                f'tfc.create: texts 必须是 dict（键 → 文本），'
                f'实际是 {type(texts).__name__}')
        for key, value in texts.items():
            model.set_text(key=key, text=value)

    return model


def add_mesh(model: Seepage, mesh: SeepageMesh):
    """
    根据给定的mesh，添加Cell和Face到Model. 并对Cell和Face设置基本的属性.
        对于Cell，仅仅设置位置和体积这两个属性.
        对于Face，仅仅设置面积和长度这两个属性.

    Args:
        model (Seepage): Seepage 模型对象
        mesh (SeepageMesh): 要添加的网格对象

    Returns:
        None

    该函数通过遍历网格中的单元格和面，将它们添加到模型中，并设置相应的属性。

    Notes:
        只写 Face 的 ``area`` / ``length``（Cell 只写 ``pos`` / ``vol``），
        **不写** ``perm`` / ``cond`` / ``g0`` / ``g_heat``。所以 ``create(mesh=...)``
        之后还要再走 :func:`set_model` / :func:`set_face` 才有 ``cond``；
        单独调用本函数得到的模型还不能直接做流动计算。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 只写 area/length，不写
    perm/cond/g0/g_heat。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: model 类型校验从 assert 改为 TypeError。
    Modified by DeepSeek, 2026-12-15: mesh 非 SeepageMesh（例如误传路径字符串）时抛
    TypeError，消息里含实际类型与对象。
    """
    if not isinstance(model, Seepage):
        raise TypeError(
            f'add_mesh: model 必须是 Seepage，实际是 {type(model).__name__}')
    if mesh is not None and not isinstance(mesh, SeepageMesh):
        raise TypeError(
            f'add_mesh: mesh 必须是 SeepageMesh（create_cube / create_xz 的返回值），'
            f'实际是 {type(mesh).__name__}: {mesh!r}')

    if mesh is not None:
        ca_vol = cell_keys(model).vol
        fa_s = face_keys(model).area
        fa_l = face_keys(model).length

        cell_n0 = model.cell_number

        for c in mesh.cells:
            cell = model.add_cell()
            cell.pos = c.pos
            cell.set_attr(ca_vol, c.vol)

        for f in mesh.faces:
            face = model.add_face(
                model.get_cell(f.link[0] + cell_n0),
                model.get_cell(f.link[1] + cell_n0))
            face.set_attr(fa_s, f.area)
            face.set_attr(fa_l, f.length)


class _AttrId:
    """
    Mesh的属性ID

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """

    def __init__(self, begin=None, end=None):
        """
        初始化属性ID的范围

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        self.begin = begin
        self.end = end

    def get(self, o):
        """
        获得属性值

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert self.begin is not None
        if self.end is None:
            return o.get_attr(self.begin)
        else:
            return [o.get_attr(i) for i in range(self.begin, self.end)]

    def get_bool(self, o):
        value = self.get(o)
        if isinstance(value, list):
            return [1.0e-10 <= abs(item) <= 1.0e10 for item in value]
        else:
            return 1.0e-10 <= abs(value) <= 1.0e10

    def get_round(self, o):
        value = self.get(o)
        if isinstance(value, list):
            return [round(item) for item in value]
        else:
            return round(value)


#: ``set_model``（也就 ``create`` 的 ``**kwargs``）认识的建模参数。
#: 只用于「写错参数名」时的提示与 ``tfc.check_seepage`` 的复查，不参与真正的参数解析。
_SET_MODEL_ARGS = (
    'porosity', 'pore_modulus', 'denc', 'dist', 'temperature', 'p',
    's', 'use_mass', 'perm', 'heat_cond', 'sample_dist',
    'pore_modulus_range', 'igr', 'bk_fv', 'bk_g', 'mesh',
)

#: ``create`` 自己的命名参数（**不**经过 ``**kwargs``）。写进 ``**kwargs`` 会被忽略，
#: 所以提示时要把「你是不是想写 create 的参数」也说出来（``fludef`` → ``fludefs`` 之类）。
_CREATE_ARGS = (
    'mesh', 'disable_update_den', 'disable_update_vis', 'disable_ther',
    'disable_heat_exchange', 'fludefs', 'has_solid', 'reactions', 'gravity',
    'dt_max', 'dt_min', 'dt_ini', 'dv_relative', 'cfl', 'flow_cfl',
    'thermal_cfl', 'gr', 'bk_fv', 'bk_g', 'caps', 'keys', 'tags', 'kr',
    'default_kr', 'model_attrs', 'prods', 'injectors', 'texts',
)

#: 常见「换了个说法」的参数名 → 真正的参数名（比 difflib 准，优先匹配）。
_MODEL_ARG_ALIASES = {
    'permeability': 'perm', 'permability': 'perm', 'permeabilty': 'perm',
    'permeablity': 'perm', 'k': 'perm', 'kh': 'perm',
    'phi': 'porosity', 'poro': 'porosity', 'porositiy': 'porosity',
    'pressure': 'p', 'initial_pressure': 'p', 'p_init': 'p', 'p0': 'p',
    'temp': 'temperature', 'temprature': 'temperature', 't': 'temperature',
    'saturation': 's', 'sat': 's', 's_init': 's',
    'denc_vol': 'denc', 'heat_capacity': 'denc',
    'heat_conductivity': 'heat_cond', 'thermal_conductivity': 'heat_cond',
    'pore_modulus_pa': 'pore_modulus', 'bulk_modulus': 'pore_modulus',
    # create 的命名参数（不经过 **kwargs）
    'fludef': 'fludefs', 'fluid': 'fludefs', 'fluids': 'fludefs',
    'fluid_defs': 'fludefs', 'tag': 'tags', 'reaction': 'reactions',
    'injector': 'injectors', 'prod': 'prods', 'text': 'texts',
    'dtmax': 'dt_max', 'dtmin': 'dt_min',
}


def _warn_ignored_args(model: Seepage, ignores: dict, strict: bool = False):
    """报告 ``set_model`` 忽略掉的未知参数，并把它们记到模型上供事后复查。

    为什么不能只 ``print`` 一行：``create(poro=0.3)`` 这类拼写错误**不会抛异常**，
    模型照样建出来、也算得动，只是那个参数完全没生效 —— 结果错了却看不出原因。
    对不熟悉 API 的使用者（尤其是按自然语言猜参数名的 AI）来说，这是最贵的一类错误。
    这里做三件事：

    1. 用 ``warn``（而不是裸 ``print``）报告，GUI / 脚本里都能被 warnings 机制看到，
       并且会按 ``tag='ignored_kwargs'`` 记进日志（当天只记一次）；
    2. 用 ``difflib`` 给出最接近的合法参数名（如 ``permeabilty`` → ``perm``）；
    3. 把名字记进 ``model.temps['ignored_kwargs']``，让 :func:`zmlx.tfc.check_seepage`
       在建模之后还能复查到（不依赖人有没有看见那行警告）。

    Args:
        model: 正在被设置的模型（只读它的 ``temps``，并写回 ``ignored_kwargs``）。
        ignores: ``set_model`` 的 ``**ignores`` 字典。
        strict: 为 True 时**不警告、直接抛 TypeError**（由 ``create(strict=True)`` /
            ``set_model(strict=True)`` 传入）。给「宁可报错也不要错模型」的调用方用，
            例如 AI 生成的脚本。

    Returns:
        None

    Raises:
        TypeError: ``strict=True`` 且 ``ignores`` 非空时。

    Created by DeepSeek, 2026-11-27
    """
    names = list(ignores.keys())
    hints = []
    for name in names:
        key = str(name).strip().lower()
        if key in _MODEL_ARG_ALIASES:
            target = _MODEL_ARG_ALIASES[key]
            if target in _SET_MODEL_ARGS:
                hints.append(f'{name} → 应写 {target}')
            else:
                hints.append(f'{name} → 应写 {target}（它是 tfc.create 的命名参数，'
                             f'不经过 **kwargs，请直接作为关键字传给 create）')
            continue
        matches = difflib.get_close_matches(key, _SET_MODEL_ARGS + _CREATE_ARGS, n=2, cutoff=0.5)
        if len(matches) > 0:
            hints.append(f'{name} → 是不是 {"/".join(matches)}？')
    message = ('zmlx.tfc.set_model 忽略了未知参数: ' + ', '.join(str(n) for n in names) +
               '（它们不会生效，模型会「跑得通但结果不对」）')
    if len(hints) > 0:
        message += '；' + '；'.join(hints)
    message += '。可用的建模参数: ' + ', '.join(_SET_MODEL_ARGS)
    if strict:
        raise TypeError('strict=True：' + message)
    try:
        old = model.temps.get('ignored_kwargs') or []
        model.temps['ignored_kwargs'] = list(dict.fromkeys(list(old) + names))
    except Exception:  # noqa: BLE001 - 记录失败不该掩盖真正的参数错误
        pass
    warn(message, tag='ignored_kwargs', stacklevel=3)


def set_model(
        model: Seepage, *, porosity=0.1,
        pore_modulus=1000e6, denc=1.0e6, dist=0.1,
        temperature=280.0,
        p=None,
        s=None,
        use_mass: bool = False,
        perm=1e-14, heat_cond=1.0,
        sample_dist=None, pore_modulus_range=None,
        igr=None, bk_fv=True,
        bk_g=True, mesh=None, strict: bool = False,
        **ignores):
    """
    设置模型的网格，并顺便设置其初始的状态.

    Args:
        model (Seepage): Seepage 模型对象
        porosity: 孔隙度；
        pore_modulus: 空隙的刚度，单位Pa；正常取值在100MPa到1000MPa之间；
        denc: 土体的体积热容（密度×比热），单位 J/(m^3·K)；
                假设土体密度2000kg/m^3，比热1000，denc取值就是2.0e6 J/(m^3·K)；
        dist: 一个单元包含土体和流体两个部分，dist是土体和流体换热的距离。
                这个值越大，换热就越慢。如果希望土体和流体的温度非常接近，
                就可以把dist设置得比较小。一般，可以设置为网格大小的几分之一；
        temperature: 温度K
        p: 压力Pa
        s: 各个相的饱和度，tuple/list/dict；
        use_mass: 是否使用质量填充，默认值为False
        perm: 渗透率 m^2
        heat_cond: 热传导系数 W/(m·K)，默认 1.0；会写成 Face 的
            ``g_heat = area*heat_cond/length`` 和 Cell 的 ``g_heat = vol*heat_cond/dist²``
            （两个 g_heat 含义不同，见本模块模块文档）
        sample_dist: 样本距离，单位m；
        pore_modulus_range: 空隙的刚度范围，单位Pa；
        igr: **gr（导流折减曲线）**的编号 —— 写进每个Face的``igr``属性，表示"该Face用
            ``model.get_gr(igr)``这条gr"（**不是**相渗``kr``）。所有Face共用这一个值；
            要让不同区域用不同曲线，请在调用之后逐个Face改写``igr``属性。
        bk_fv: 是否备份初始的流体体积到Cell的``fv0``属性（gr更新的**分母**基准）
        bk_g: 是否备份初始的face的导流系数到Face的``g0``属性（gr更新的基准），
            默认True。⚠️ 与``create``的自动规则不同：直接调``set_model``时
            默认**总是**备份（即使模型里还没有gr，此时``g0``只是存着、不会被用）。
        mesh: 网格对象
        strict: 为 True 时，未知参数**直接抛 TypeError**（而不是只发警告），
            默认 False。给「宁可报错也不要错模型」的调用方用（例如 AI 生成的脚本）。
        **ignores: 其他忽略的参数

    Notes:
        每一个参数，都可以是一个具体的数值，或者是一个和x，y，z坐标相关的一个分布
            (判断是否定义了obj.__call__这样的成员函数，有这个定义，则视为一个分布，
            否则是一个全场一定的值)

        对每个Face会调用 :func:`set_face`，但**只传** ``perm`` / ``heat_cond`` /
        ``igr`` / ``bk_g``；因此 ``area`` / ``length`` 必须已经存在（通常由
        :func:`add_mesh` 或之前的 :func:`set_face` 写入，否则抛 ``ValueError``）。
        本函数写 ``perm`` / ``cond`` / ``g_heat``（``heat_cond`` 不为 None 时），
        ``bk_g=True`` 时再写 ``g0``，``igr`` 不为 None 时写 ``igr``；``rate`` /
        ``inertia`` 不在这里写（见本模块模块文档的 Face 属性表）。
        Cell 侧由 :func:`set_cell` 写 ``temperature`` / ``mc`` / ``g_heat``
        （``vol`` 必须已存在）；``fv0`` 在 ``bk_fv=True`` 时写（本函数默认 True）。
        流体侧由 :func:`set_cell_ini` 写 ``temperature``，并从 ``FluDef`` 复制
        ``specific_heat`` / 当前 den、vis。

        在使用这个函数之前，请确保Cell需要已经正确设置了位置，并且具有网格体积vol这个自定义属性；
        对于Face，需要设置面积s和长度length这两个自定义属性。否则，此函数的执行会出现错误.

        ⚠️ ``p`` 的默认值是 None，而 :func:`set_cell_ini` 只有在 ``p`` 不为 None
        时才调用 ``set_pore`` 与 ``fill``：不给 ``p`` 的 Cell **没有孔隙压力、也没有
        流体**（``fluid_vol`` / ``pre`` 停在哨兵值 1e-100），流动求解拿不到初始状态。

        ⚠️ 写错参数名会被 ``**ignores`` 接收：现在会经 :func:`_warn_ignored_args`
        发一条 UserWarning（含「是不是 perm？」这类猜测），并把名字记进
        ``model.temps['ignored_kwargs']``；建模后用 ``tfc.check_seepage(model)``
        可以再查一次（不再依赖有没有看到那行警告）。

    Returns:
        None（就地修改 ``model``）

    Modified by DeepSeek, 2026-11-27: 未知参数原先只往 stderr ``print`` 一行（模块名
    还写成已弃用的 ``zmlx.config.seepage``），现在改为 ``warn`` + 拼写建议 +
    记录到 ``model.temps['ignored_kwargs']``；补 Returns。

    Modified by DeepSeek, 2026-11-20: 补 ``p=None`` 的后果（不建孔隙、不填流体）；
    说明 ``**ignores`` 提示信息里的旧模块名（当时的提示串还写着
    ``zmlx.config.seepage.set_model``，该串已于 2026-11-27 修正）。

    Modified by DeepSeek, 2026-11-19: bk_g 补充默认值 True 及其与 create 自动规则的
    差异（直接调用 set_model 时总是备份 g0）；heat_cond 补齐两个 g_heat 的公式；
    igr 的说明改为 gr（导流折减曲线、不是相渗 kr）；Notes 补「本函数经 set_face
    写哪些 Face 属性」以及 Cell 侧 set_cell 写的 temperature / mc / fv0 / g_heat、
    流体侧 set_cell_ini 写的 temperature 与复制的 specific_heat / den / vis。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 含固体；g0/g_heat/igr 都只在
    对应参数/开关开启时写。
    Modified by DeepSeek, 2026-12-15: model / mesh 类型与数量校验、_AttrId 场缺 mesh 的校验从 assert 改为 TypeError / ValueError（带实际值/原因）。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'set_model: model 必须是 Seepage，实际是 {type(model).__name__}')
    if len(ignores) > 0:
        _warn_ignored_args(model, ignores, strict=strict)

    if mesh is not None:
        if not isinstance(mesh, SeepageMesh):
            raise TypeError(f'set_model: mesh 必须是 SeepageMesh，实际是 {type(mesh).__name__}')
        if mesh.cell_number != model.cell_number:
            raise ValueError(
                f'set_model: mesh 的 Cell 数（{mesh.cell_number}）与模型的 '
                f'Cell 数（{model.cell_number}）不一致；请确认 mesh 已用 add_mesh 加进模型')
        if mesh.face_number != model.face_number:
            raise ValueError(
                f'set_model: mesh 的 Face 数（{mesh.face_number}）与模型的 '
                f'Face 数（{model.face_number}）不一致；请确认 mesh 已用 add_mesh 加进模型')

    def as_field(value):
        if isinstance(value, _AttrId):
            return _AttrId
        else:
            return Field(value)

    porosity = as_field(porosity)
    pore_modulus = as_field(pore_modulus)
    denc = as_field(denc)
    dist = as_field(dist)
    temperature = as_field(temperature)
    p = as_field(p)
    s = as_field(s)
    perm = as_field(perm)
    heat_cond = as_field(heat_cond)
    igr = as_field(igr)
    bk_fv = as_field(bk_fv)
    bk_g = as_field(bk_g)

    if mesh is None:
        for field_name, field_value in (
                ('porosity', porosity), ('pore_modulus', pore_modulus),
                ('denc', denc), ('dist', dist), ('temperature', temperature),
                ('p', p), ('s', s), ('perm', perm), ('heat_cond', heat_cond),
                ('igr', igr), ('bk_fv', bk_fv), ('bk_g', bk_g)):
            if isinstance(field_value, _AttrId):
                raise ValueError(
                    f'set_model: 参数 {field_name} 使用了 _AttrId（网格属性索引），'
                    f'必须同时传 mesh=...（当前 mesh=None）')

    comp_names = list_comp(model)

    for cell in model.cells:
        assert isinstance(cell, Seepage.Cell)
        pos = cell.pos

        if mesh is not None:
            mesh_c = mesh.get_cell(cell.index)
        else:
            mesh_c = None

        if isinstance(porosity, _AttrId):
            assert mesh_c is not None
            porosity_val = porosity.get(mesh_c)
        else:
            porosity_val = porosity(*pos)

        if isinstance(pore_modulus, _AttrId):
            assert mesh_c is not None
            pore_modulus_val = pore_modulus.get(mesh_c)
        else:
            pore_modulus_val = pore_modulus(*pos)

        if isinstance(denc, _AttrId):
            assert mesh_c is not None
            denc_val = denc.get(mesh_c)
        else:
            denc_val = denc(*pos)

        if isinstance(temperature, _AttrId):
            assert mesh_c is not None
            temperature_val = temperature.get(mesh_c)
        else:
            temperature_val = temperature(*pos)

        if isinstance(p, _AttrId):
            assert mesh_c is not None
            p_val = p.get(mesh_c)
        else:
            p_val = p(*pos)

        if isinstance(dist, _AttrId):
            assert mesh_c is not None
            dist_val = dist.get(mesh_c)
        else:
            dist_val = dist(*pos)

        if isinstance(bk_fv, _AttrId):
            assert mesh_c is not None
            bk_fv_val = bk_fv.get_bool(mesh_c)
        else:
            bk_fv_val = bk_fv(*pos)

        if isinstance(heat_cond, _AttrId):
            assert mesh_c is not None
            heat_cond_val = heat_cond.get(mesh_c)
        else:
            heat_cond_val = heat_cond(*pos)
            # todo: 当热传导系数各向异性的时候，取平均值，这可能并不是最合适的.  @2024-8-11
            if isinstance(heat_cond_val, Tensor3):
                heat_cond_val = (heat_cond_val.xx +
                                 heat_cond_val.yy +
                                 heat_cond_val.zz) / 3.0

        if isinstance(s, _AttrId):
            assert mesh_c is not None
            s_val = s.get(mesh_c)
        else:
            s_val = s(*pos)
            if isinstance(s_val, dict):
                s_val = get_sat(comp_names, s_val)

        # 设置cell
        set_cell(
            cell,
            porosity=porosity_val,
            pore_modulus=pore_modulus_val,
            denc=denc_val,
            temperature=temperature_val,
            p=p_val,
            s=s_val,
            use_mass=use_mass,
            dist=dist_val,
            bk_fv=bk_fv_val,
            heat_cond=heat_cond_val,
            pore_modulus_range=pore_modulus_range,
        )

    for face in model.faces:
        assert isinstance(face, Seepage.Face)
        p0 = face.get_cell(0).pos
        p1 = face.get_cell(1).pos

        if mesh is not None:
            mesh_f = mesh.get_face(face.index)
        else:
            mesh_f = None

        if isinstance(perm, _AttrId):
            assert mesh_f is not None
            perm_val = perm.get(mesh_f)
        else:
            perm_val = get_average_perm(p0, p1, perm, sample_dist)

        if isinstance(heat_cond, _AttrId):
            assert mesh_f is not None
            heat_cond_val = heat_cond.get(mesh_f)
        else:
            heat_cond_val = get_average_perm(p0, p1, heat_cond, sample_dist)

        if isinstance(igr, _AttrId):
            assert mesh_f is not None
            igr_val = igr.get_round(mesh_f)
        else:
            igr_val = igr(*face.pos)

        if isinstance(bk_g, _AttrId):
            assert mesh_f is not None
            bk_g_val = bk_g.get_bool(mesh_f)
        else:
            bk_g_val = bk_g(*face.pos)

        set_face(
            face, perm=perm_val,
            heat_cond=heat_cond_val,
            igr=igr_val, bk_g=bk_g_val
        )


def set_cell_ini(cell: Seepage.Cell, ca_mc, ca_t, fa_t, fa_c, pos=None, vol=1.0,
                 porosity=0.1, pore_modulus=1000e6, denc=1.0e6,
                 temperature=280.0,
                 p=1.0,
                 s=None,
                 use_mass: bool = False,
                 pore_modulus_range=None):
    """
    配置初始状态。必须保证给定温度和压力。
    Args:
        cell: Cell对象。
        ca_mc (int): 自定义属性的索引，用于存储质量和比热的乘积，即单位温度变化的时候，内能的变化量。
        ca_t (int): 自定义属性的索引，用于存储温度。
        fa_t (int): 流体 ``temperature`` 属性的ID（K）。
        fa_c (int): 流体 ``specific_heat`` 属性的ID（J/(kg·K)，会被写）。
        pos (list or None, optional): Cell的位置，默认为None。
        vol (float, optional): Cell的体积，默认为1.0。
        porosity (float, optional): 孔隙度，默认为0.1。
        pore_modulus (float, optional): 孔隙模量，默认为1000e6。
        denc (float, optional): 密度和比热的乘积（体积热容），
            单位 J/(m^3·K)，默认为1.0e6。
        temperature (float, optional): 温度，默认为280.0。
        p (float, optional): 压力，默认为1.0。
        s (list or None, optional): 饱和度数组，默认为None。
        use_mass (bool, optional): 是否使用质量填充，默认为False。
        pore_modulus_range (tuple or None, optional): 孔隙模量的有效范围，
            默认为None。
    Raises:
        ValueError: 如果孔隙模量不在有效范围内，或者孔隙度小于1.0e-6。

    Notes:
        写 Cell 的 ``temperature``（ca_t）与 ``mc``（= vol*denc），并通过
        ``set_pore`` 写原生孔隙的 v0 / k（p 用来反推 v0，本身不是存储字段）；
        同时把**流体**温度也写成 ``temperature``。
        **不写** ``vol`` / ``fv0`` / ``g_heat`` —— 它们由外层 :func:`set_cell` 负责。
        流体侧：写每个流体的 ``temperature``；``p`` 不为 None 时还会通过
        ``set_fluid_property`` 从 model 的 ``FluDef`` 取 ``specific_heat``（属性）与
        den/vis（p,T 插值，原生量）。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 本函数写 temperature / mc / 原生
    pore 与流体温度，不写 vol / fv0 / g_heat；补流体侧 specific_heat / den / vis 的
    来源；fa_t / fa_c 的名称改为流体 temperature / specific_heat 属性（原写
    "温度 / 组分的索引"）。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— set_pore 只存 v0/k（p 用于反推
    v0，不是字段）；p 不为 None 时才调用 set_fluid_property。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: cell / pore_modulus / porosity 的校验从 assert 改为 TypeError / ValueError（消息含实际值）。
    """
    model = cell.model
    if not isinstance(model, Seepage):
        raise TypeError('set_cell_ini: cell 必须属于 Seepage 模型（cell.model 不是 Seepage）')

    if pos is not None:
        cell.pos = pos

    if temperature is not None:
        cell.set_attr(ca_t, temperature)

    if vol is not None and denc is not None:
        cell.set_attr(ca_mc, vol * denc)

    if pore_modulus is not None:
        if pore_modulus_range is None:
            low, high = 1.0e6, 10000e6
        else:
            low, high = pore_modulus_range[0], pore_modulus_range[1]
        if not (low < pore_modulus < high):
            raise ValueError(
                f'pore_modulus 必须在 ({low:g}, {high:g}) Pa 之间，'
                f'实际是 {pore_modulus!r}')

    if porosity is not None:
        if not (porosity > 1.0e-6):
            raise ValueError(f'porosity 必须大于 1e-6，实际是 {porosity!r}')

    # 确保在给定的这个p下，孔隙度等于设置的值.
    if p is not None and vol is not None and porosity is not None and pore_modulus is not None:
        cell.set_pore(p, vol * porosity, pore_modulus, vol * porosity)

    # 设置流体的结构
    cell.set_fluid_components(model)

    # 设置组分的温度.
    if temperature is not None:
        for i in range(cell.fluid_number):
            flu = cell.get_fluid(i)
            assert flu is not None
            flu.set_attr(fa_t, temperature)

    # 更新流体的比热、密度和粘性系数
    if p is not None:
        cell.set_fluid_property(p=p, fa_t=fa_t, fa_c=fa_c, model=model)

    if s is not None and cell.fluid_number > 0:
        def get_s(indexes):
            assert len(indexes) > 0
            temp = s
            for ind in indexes:
                if is_array(temp):
                    temp = temp[ind] if ind < len(temp) else 0.0
                else:
                    temp = temp if ind == 0 else 0.0
            return temp

        s2 = []
        vi = []

        def set_flu(flu):
            assert isinstance(flu, Seepage.FluData)
            if flu.component_number == 0:
                s2.append(get_s(vi))
            else:
                for ind in range(flu.component_number):
                    vi.append(ind)
                    set_flu(flu.get_component(ind))
                    vi.pop(-1)

        for fid in range(cell.fluid_number):
            vi.append(fid)
            set_flu(cell.get_fluid(fid))
            vi.pop(-1)

        # 调用上一级的fill函数来填充流体
        if p is not None:
            cell.fill(p, s2, use_mass=use_mass)


def set_cell(
        cell: Seepage.Cell, pos=None, vol=None,
        porosity=0.1, pore_modulus=1000e6,
        denc=1.0e6, dist=0.1,
        temperature=280.0, p=1.0,
        s=None,
        use_mass: bool = False,
        pore_modulus_range=None, bk_fv=True, heat_cond=1.0):
    """
    设置Cell的初始状态.

    Args:
        cell: Seepage.Cell 类型的单元格对象
        pos: 单元格的位置，可选参数
        vol: 单元格的体积，可选参数
        porosity: 孔隙度，默认值为0.1
        pore_modulus: 孔隙模量，默认值为1000e6
        denc: 体积热容（密度×比热），单位 J/(m^3·K)，默认值为1.0e6
        dist: 换热距离，单位 m，默认值为0.1；这个值越大，换热就越慢
        temperature: 温度，默认值为280.0
        p: 压力，默认值为1.0
        s: 饱和度，可选参数
        use_mass: 是否使用质量填充，默认值为False
        pore_modulus_range: 孔隙模量范围，可选参数
        bk_fv: 是否把初始总流体体积（含作为最后一种流体的固体）备份到 ``fv0``，
            默认值为True
        heat_cond: 热传导系数，默认值为1.0

    Returns:
        None

    该函数通过设置单元格的位置、体积、孔隙度、孔隙模量、体积热容、换热距离、温度、压力、饱和度等属性，
    来初始化单元格的状态。

    Notes:
        **本函数写哪些 Cell 属性**（键都是模型注册键，前缀 ``n_``）：

        - ``vol``：给了 ``vol`` 就写（否则读已有的）。
        - ``temperature`` / ``mc``：通过 :func:`set_cell_ini` 写（``mc = vol*denc``），
          同时写**流体**温度。
        - ``fv0``：``bk_fv=True``（默认）时写当前**总**流体体积（含固体）。
        - ``g_heat``：总是重算并写 ``vol*heat_cond/dist²``（流体-固体换热系数）。
        - ``pre`` / ``temp_variable``：**不写**（``pre`` 由流动求解写回）。
        - 流体侧：``set_cell_ini`` 写每个流体的 ``temperature``；``p`` 不为 None 时
          还会调 ``set_fluid_property`` 从 ``FluDef`` 复制 ``specific_heat``（属性）
          并算 ``den`` / ``vis``（原生量）。

        ⚠️ ``g_heat`` 与 Face 的同名键（导热通量，``ThermalSol`` 消费）不是一回事。
        ⚠️ ``fv0`` 应保留**初始压力下的孔隙体积**（全饱和时就是含固体的总流体
        体积，不是 p=0 的 pore.v0），这样每步 ``_solid.backup`` 弹出固体后
        ``v/fv0`` 才是 ``create_krf`` 的流体体积分数；不要先弹出固体再备份
        ``fv0``，否则固相占位被扣掉，gr 不会按固体饱和度折减。

    Modified by DeepSeek, 2026-11-19: Notes 扩为逐键列出本函数写哪些 Cell 属性
    （vol / temperature / mc / fv0 / g_heat，以及 pre / temp_variable 不写），
    并说明 g_heat 与 Face 同名键的区别；补流体侧写入（temperature / specific_heat /
    den / vis）。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 是含固体的初始总流体体积
    （初始压力下的孔隙体积），不要先 pop 再备份。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: cell 类型校验从 assert 改为 TypeError。
    """
    if not isinstance(cell, Seepage.Cell):
        raise TypeError(f'set_cell: cell 必须是 Seepage.Cell，实际是 {type(cell).__name__}')
    ca = cell_keys(cell.model)
    fa = flu_keys(cell.model)  # 流体的属性id

    if pos is not None:
        cell.pos = pos
    else:
        pos = cell.pos

    if vol is not None:
        cell.set_attr(ca.vol, vol)
    else:
        vol = cell.get_attr(ca.vol)
        assert vol is not None

    if isinstance(s, dict):  # 查表：应该尽量避免此语句执行，效率较低
        s = get_sat(list_comp(cell.model), s)

    set_cell_ini(
        cell,
        ca_mc=ca.mc, ca_t=ca.temperature,
        fa_t=fa.temperature, fa_c=fa.specific_heat,
        pos=pos, vol=vol, porosity=porosity,
        pore_modulus=pore_modulus,
        denc=denc,
        temperature=temperature,
        p=p,
        s=s,
        use_mass=use_mass,
        pore_modulus_range=pore_modulus_range
    )

    if bk_fv:  # 备份流体体积
        cell.set_attr(ca.fv0, cell.fluid_vol)

    # 流体的固体之间的换热的系数
    cell.set_attr(ca.g_heat, vol * heat_cond / (dist ** 2))


def set_face(
        face: Seepage.Face, area=None, length=None,
        perm=None, heat_cond=None, igr=None, bk_g=True):
    """
    对一个Face进行配置

    Args:
        face: Seepage.Face 类型的面对象
        area: 面的面积 [m²]；不给时读 Face 上已有的 ``area``（必须已存在）
        length: 面的长度 [m]（两端 Cell 之间的流动距离）；不给时读已有的 ``length``
        perm: 渗透率 [m²]；不给时读已有的 ``perm``
        heat_cond: 热传导系数 W/(m·K)，可选参数。给了才写 Face 的
            ``g_heat = area*heat_cond/length``（导热通量，ThermalSol 消费）
        igr: 该Face使用的gr编号（``model.add_gr(...)`` 返回的那个数），
            可选参数。写进Face的 ``igr`` 属性，由 ``Seepage.update_cond``
            按 ``cond = g0 * gr(v/fv0)`` 改写cond时使用。
            不给时该Face不会被gr更新（除非别处已设过）；越界不会报错，
            只是静默跳过这条Face。
        bk_g: 是否备份初始的cond到 ``g0`` 属性，默认值为True。``g0`` 是gr更新的
            基准（``update_cond`` 用 ``g0 * gr(s)``），因此只要启用了gr就必须备份。
    Returns:
        None

    该函数通过设置面的面积、长度、渗透率、热传导系数等属性，来初始化面的状态。
    注意它是"低层"接口：``cond`` 在这里被直接写成 ``area*perm/length``，
    之后是否随gr变化，取决于 ``igr`` 与模型里是否存在gr。

    Notes:
        本函数写哪些属性（键都是模型注册键，``Face`` 没有同名成员）：

        - ``area`` / ``length`` / ``perm``：给了参数就写；没给就读 Face 上已有的值
          （**必须已存在**，否则抛 ``ValueError``）。
        - ``cond``：总是重算并写入 ``area*perm/length``（内核成员，不是自定义属性）。
        - ``g0``：``bk_g=True``（默认）时把同一个值写入 Face 的 ``g0`` 自定义属性。
        - ``g_heat``：**只有**给了 ``heat_cond`` 才写（``area*heat_cond/length``）。
        - ``igr``：**只有**给了 ``igr`` 才写。
        - ``rate`` / ``inertia``：本函数**不碰**（惯性相关的两个键要自己注册、赋值）。

        ``cond`` 与 ``g0`` 是**同时**写入的（同一个值 ``area*perm/length``）：
        ``cond`` 是当前导流，``g0`` 是gr折减的**基准**。``g0`` 是Face的自定义
        属性，**不是** ``Face`` 的成员变量 —— 读它用
        ``face.get_attr(model.get_face_key('g0'))``。

        ⚠️ 之后只改 ``cond``、或只改几何/渗透率，``g0`` 不会自动跟着变：
        要让新值成为基准，用 ``Seepage.update_g0(...)`` 重算（它只写g0、不改
        cond，cond要等下一次 ``update_cond`` 才跟上），或手工
        ``face.set_attr(model.reg_face_key('g0'), 新值)``。

        ⚠️ 启用gr的模型里每条Face都必须有 ``g0``：``bk_g=False`` 不会写这个基准；
        若该 Face 之前也没有 g0，``update_cond`` 会静默跳过它（不报错，cond停在
        上一次的值）；若之前有旧值，则继续用旧基准。更隐蔽的是：如果 ``g0`` 键
        从未注册，``_cond.iterate`` 会**整个模型都不调用** ``update_cond``。

    Modified by DeepSeek, 2026-11-19: 新增 Notes —— 逐个列出本函数写哪些 Face 属性
    （area/length/perm/cond/g0/g_heat/igr，以及 rate/inertia 不碰）、cond 与 g0
    同时写入、g0 不是 Face 成员、改几何后要用 update_g0 重算基准、以及
    bk_g=False 的后果；heat_cond 补公式与单位。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— bk_g=False 时若 g0 键从未注册，
    整个模型都不会进入 update_cond；若键已注册且该 Face 有旧 g0，则继续用旧值。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: face 类型、area / length / perm 范围或缺失的校验从 assert 改为 TypeError / ValueError（消息含实际值）。
    """
    if not isinstance(face, Seepage.Face):
        raise TypeError(f'set_face: face 必须是 Seepage.Face，实际是 {type(face).__name__}')
    fa = face_keys(face.model)

    if area is not None:
        if not (0 <= area <= 1.0e30):
            raise ValueError(f'set_face: area 必须在 [0, 1e30] m² 内，实际是 {area!r}')
        face.set_attr(fa.area, area)
    else:
        area = face.get_attr(fa.area)
        if area is None:
            raise ValueError(
                'set_face: Face 上还没有 area，请传 area=... 或先 add_mesh 写入几何')
        if not (0 <= area <= 1.0e30):
            raise ValueError(f'set_face: 已有 area 不在 [0, 1e30] m² 内：{area!r}')

    if length is not None:
        if not (0 < length <= 1.0e30):
            raise ValueError(f'set_face: length 必须在 (0, 1e30] m 内，实际是 {length!r}')
        face.set_attr(fa.length, length)
    else:
        length = face.get_attr(fa.length)
        if length is None:
            raise ValueError(
                'set_face: Face 上还没有 length，请传 length=... 或先 add_mesh 写入几何')
        if not (0 < length <= 1.0e30):
            raise ValueError(f'set_face: 已有 length 不在 (0, 1e30] m 内：{length!r}')

    if perm is not None:
        if callable(perm):
            # 当单独调用set_face的时候，可能会遇到这种情况
            p0 = face.get_cell(0).pos
            p1 = face.get_cell(1).pos
            perm = get_average_perm(p0, p1, perm, point_distance(p0, p1))

        if isinstance(perm, Tensor3):
            # 当单独调用set_face的时候，可能会遇到这种情况
            p0 = face.get_cell(0).pos
            p1 = face.get_cell(1).pos
            perm = perm.get_along([p1[i] - p0[i] for i in range(3)])
            perm = max(perm, 0.0)
        if not (0 <= perm <= 1.0e10):
            raise ValueError(f'set_face: perm 必须在 [0, 1e10] m² 内，实际是 {perm!r}')
        face.set_attr(fa.perm, perm)
    else:
        perm = face.get_attr(fa.perm)
        if perm is None:
            raise ValueError('set_face: Face 上还没有 perm，请传 perm=...（单位 m²）')
        if not (0 <= perm <= 1.0e10):
            raise ValueError(f'set_face: 已有 perm 不在 [0, 1e10] m² 内：{perm!r}')

    g0 = area * perm / length
    face.cond = g0

    if bk_g:  # 备份初始时刻的cond，从而在后续可以根据gr去更新
        face.set_attr(fa.g0, g0)

    if heat_cond is not None:
        face.set_attr(fa.g_heat, area * heat_cond / length)

    if igr is not None:
        face.set_attr(fa.igr, igr)


def add_cell(model: Seepage, *args, **kwargs):
    """
    添加一个新的Cell，并返回Cell对象

    Args:
        model: Seepage 模型对象
        *args: 传递给 set_cell 函数的位置参数
        **kwargs: 传递给 set_cell 函数的关键字参数

    Returns:
        cell: 新添加的 Cell 对象

    该函数通过调用模型的 add_cell 方法创建一个新的单元格，
    然后使用 set_cell 函数设置该单元格的初始状态，并返回这个单元格对象。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: model 类型校验从 assert 改为 TypeError。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'add_cell: model 必须是 Seepage，实际是 {type(model).__name__}')
    cell = model.add_cell()
    set_cell(cell, *args, **kwargs)
    return cell


def add_face(model: Seepage, cell0, cell1, *args, **kwargs):
    """
    添加一个Face，并且返回

    Args:
        model: Seepage 模型对象
        cell0: 第一个单元格对象
        cell1: 第二个单元格对象
        *args: 传递给 set_face 函数的位置参数
        **kwargs: 传递给 set_face 函数的关键字参数

    Returns:
        face: 新添加的 Face 对象

    该函数通过调用模型的 add_face 方法创建一个新的面，
    然后使用 set_face 函数设置该面的初始状态，并返回这个面对象。

    注意：
        参数全部转给 :func:`set_face`，因此默认 ``bk_g=True`` —— 新面的
        ``cond`` 与 ``g0`` 会**同时**写入。对启用gr的模型（例如裂缝扩展时
        不断加面），这正是让新面加入"每步按 g0*gr(v/fv0) 更新cond"的方式；
        若传 ``bk_g=False``，不会写这个面的基准：若它之前也没有 g0，
        ``update_cond`` 会静默跳过它；若 ``g0`` 键从未注册，整个模型都不会更新。

    Modified by DeepSeek, 2026-11-19: 补充 g0 备份行为（转发 set_face 的 bk_g
    默认值）及其对 gr 更新的影响。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— bk_g=False 且 g0 键未注册时整个
    模型都不会更新；键已注册时才是逐条跳过。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    Modified by DeepSeek, 2026-12-15: model 类型校验从 assert 改为 TypeError。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'add_face: model 必须是 Seepage，实际是 {type(model).__name__}')
    face = model.add_face(cell0, cell1)
    if face is not None:  # 应该是必然不为None的
        set_face(face, *args, **kwargs)
    return face


def append_cells_and_faces(model: Seepage, other: Seepage):
    """
    把另一个模型（other）的所有 Cell 和 Face 追加到当前模型（model）后面。

    Args:
        model: 目标模型（就地修改）。
        other: 来源模型（只读）。

    Returns:
        None

    Notes:
        Face 的端点会按 ``cell_n0 + 原索引`` 重新映射；属性（含自定义属性）随
        ``add_cell(data=...)`` / ``add_face(data=...)`` 一起复制。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 65 字）。
    Modified by DeepSeek, 2026-12-15: model / other 类型校验从 assert 改为 TypeError。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'append_cells_and_faces: model 必须是 Seepage，实际是 {type(model).__name__}')
    if not isinstance(other, Seepage):
        raise TypeError(f'append_cells_and_faces: other 必须是 Seepage，实际是 {type(other).__name__}')
    # Add all the cells
    cell_n0 = model.cell_number
    for c in other.cells:
        model.add_cell(data=c)

    # Add all the faces
    for f in other.faces:
        assert isinstance(f, Seepage.Face)
        c0 = f.get_cell(0)
        c1 = f.get_cell(1)
        model.add_face(
            model.get_cell(cell_n0 + c0.index),
            model.get_cell(cell_n0 + c1.index), data=f)


def set_solve(model: Seepage, *, strict: bool = False, **kw):
    """
    把求解控制项写进模型的 text 配置 ``'solve'``（与已有配置合并，同名键覆盖）。

    :func:`solve` 启动时会先读这份配置作为默认值，再用调用时的关键字覆盖它。
    适合把「这个模型怎么算」随模型一起保存：例如在 demo 的 ``main`` 里
    ``tfc.set_solve(model, time_forward=...)``，之后 ``tfc.solve(model, folder=...)``
    就不用重复传参。

    Args:
        model: Seepage 模型；配置存在它的 text 属性里，随 ``model.save`` 一起存档。
        strict: 为 True 时，``**kw`` 里出现 ``solve`` 的 ``opt_sol`` 选项之外的键直接抛
            ``TypeError``（带拼写建议），不写入模型；默认 False 保持历史行为。
        **kw: 求解控制项，键与 :func:`solve` 的 ``**opt_sol`` 相同：
            ``time_max`` / ``time_forward`` / ``step_max`` / ``step_forward`` /
            ``monitor`` / ``show_cells`` / ``save_dt_min`` / ``save_dt_max``。

    ⚠️ 默认不认识的键会被原样存进模型，:func:`solve` 既不报错、也不会使用它；
    参数名写错等于没设置。传 ``strict=True`` 可以让未知键当场抛 ``TypeError``。

    Returns:
        None

    示例::

        tfc.set_solve(model, time_forward=365 * 24 * 3600, save_dt_max=30 * 24 * 3600)
        tfc.solve(model, folder='output')   # 时间上限来自上面的配置

    Modified by DeepSeek, 2026-11-20: 补完整 docstring —— 说明写入位置、与
    :func:`solve` 的默认值/覆盖关系、可用的键、未知键被静默保存的后果。

    Modified by DeepSeek, 2026-12-15: 新增 ``strict`` 选项键校验（未知键抛 TypeError）；
    默认路径不变（仍原样保存）。
    Modified by DeepSeek, 2026-12-15: model 类型校验从 assert 改为 TypeError。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'set_solve: model 必须是 Seepage，实际是 {type(model).__name__}')
    check_opts(kw, 'solve', strict=strict)
    text = model.get_text(key='solve')
    if len(text) > 0:
        options = eval(text)
    else:
        options = {}
    options.update(kw)
    model.set_text(key='solve', text=options)
