"""
基于流动(渗流)、传热、化学相关的功能 (TFC耦合基础)。核心是对Seepage类的扩展。

**先读**：``zmlx/tfc/ReadMe.md`` —— 最短正确路径、三条硬规则（推进用
``tfc.iterate`` 而不是 ``model.iterate``、``p`` 必给、未知参数的行为）、模块地图
与配方。下面三段是包级的「属性 / tag / 键」摘要，细节见 ``zmlx.tfc._main`` 与
``zmlx.tfc._cond`` 的模块文档。

建模时与 ``gr``（导流折减）相关的三个属性（``set_face`` / ``create`` 会自动维护）：

- Face 的 ``g0``：**基准**导流系数，Face 的自定义属性（不是成员变量）；
- Face 的 ``igr``：选用哪条 gr 曲线（``add_gr`` 返回的编号）；
- Cell 的 ``fv0``：初始**总**流体体积（含固体；全饱和时即初始压力下的孔隙体积），
  gr 的自变量分母。

三个**键**都注册后，每步由 ``tfc._cond.iterate`` 按
``cond = relax_set(cond, max(1e-50, g0) * gr(v/fv0), 0.3)`` 改写 Face 的 ``cond``；
单条 Face/Cell 缺属性时仍会被静默跳过。``g0`` 的完整说明（写入入口、``bk_g``
默认值、负值约定）见 ``zmlx.tfc._cond`` 的模块文档。

Face 的全部标准键（``area`` / ``length`` / ``perm`` / ``g0`` / ``igr`` / ``g_heat`` /
``rate`` / ``inertia``）及其写入方 / 消费方，见 ``zmlx.tfc._main`` 的模块文档；
其中 ``rate`` / ``inertia`` 是 tfc 不写的两个键（只在算惯性时由用户自己赋值）。

Cell 的标准键（``temperature`` / ``mc`` / ``pre`` / ``vol`` / ``fv0`` / ``g_heat``，
以及历史遗留、tfc 不用的 ``temp_variable``）同样见 ``zmlx.tfc._main``；其中
``temperature`` / ``mc`` / ``g_heat`` 是热链路的三件套，``pre`` 是流动迭代写回的
压力（**不是** ``cell.pre`` 那个按孔隙弹性算出的压力）。

流体的标准键只有 ``temperature`` / ``specific_heat``（前缀 ``f_``，都是 FluData 的
自定义属性；``mass`` / ``den`` / ``vis`` / ``vol`` 是原生量，其中 ``vol = mass/den``）。
流体 ``temperature`` 与 Cell ``temperature`` 是两个属性；``specific_heat`` 是初始化时
从 ``FluDef.specific_heat`` 复制的常数，之后不随 p/T 更新。

模型的属性（前缀 ``m_``，同样是自定义属性）里最常用的是 ``dt`` / ``time`` / ``step``
（时间推进）、``cfl`` / ``flow_cfl`` / ``thermal_cfl``（CFL）、``dt_min`` / ``dt_max``
（步长硬约束）、``vis_min`` / ``vis_max``（粘性上下限）；``dv_relative`` 已弃用
（等价 ``cfl``，2027-6-17 移除）；``dt_next`` **不是**属性（存在 text 配置里）。

模型的 tag 是**字符串开关**（内核 ``has_tags_ty`` 的 ``std::set``，随模型存档）：常用
``has_solid`` / ``disable_flow`` / ``disable_ther`` / ``disable_heat_exchange`` /
``disable_update_den`` / ``disable_update_vis`` / ``disable_update_dt`` / ``check_dt`` /
``recommend_dt``；``has_inertia`` 是遗留 tag；``implicit_upwind`` 是默认关闭的
相迎风开关（开启后按本步各相势差迭代选上游）。详见 ``zmlx.tfc._main`` 的模块文档。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-19: 补 g0 / igr / fv0 三件套与 gr 更新的关系（包级入口）；
并指向 ``zmlx.tfc._main`` 的完整 Face / Cell / 流体 / 模型属性与 tag 表。

Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 改为初始总流体体积（含固体，
初始压力下的孔隙体积）；公式补 relax_set 与 v/fv0；区分“三个键注册”和
“单条实体缺属性”。

Modified by DeepSeek, 2026-11-20: 文档开头补「先读 tfc/ReadMe.md」的指引入口
（三条硬规则 + 模块地图 + 配方），避免读者只看到属性表、不知道从哪开始写模型。

Modified by DeepSeek, 2026-12-01: 更正 ``_main`` 再导出层的注释 —— 它已恢复
``_base`` 的整份公开 API，``tfc.seepage.get_cell_mask`` 等名字重新可用。

Modified by DeepSeek, 2026-12-30: 模型 tag 摘要补 ``implicit_upwind`` 开关。
"""


import zmlx.tfc._cap as capillary
import zmlx.tfc._cond as cond
import zmlx.tfc._diff as diffusion
import zmlx.tfc._keys as attr_keys
import zmlx.tfc._main as seepage
import zmlx.tfc._sand as sand
import zmlx.tfc._step as step_iteration
import zmlx.tfc._time as timer
import zmlx.tfc._time as timer_cfg
import zmlx.tfc._vis as adjust_vis
from zmlx.exts import SelfPath

# `_main` 是 ``tfc.seepage`` 的再导出层（同样带出 `_base` 的整份公开 API）；
# 这里再补一次，保证 ``zmlx.tfc`` 的包级接口（Cell / Face / Seepage 属性等）与以前一致。
from zmlx.tfc._base import *  # noqa: F401,F403
from zmlx.tfc._check import check_seepage
from zmlx.tfc._keys import *  # noqa: F401,F403
from zmlx.tfc._main import *  # noqa: F401,F403
from zmlx.tfc._plt import show_cells
from zmlx.tfc._traj import get_cells_along, get_cells_along_seg  # 曲线在Seepage模型中留下的轨迹

get_path = SelfPath(__file__)

if __name__ == "__main__":
    print(get_path())
