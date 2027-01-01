"""TOUGH+HYDRATE 全耦合算子：用 th.dll（TOUGH+HYDRATE v1.5 共享库）推进 ``Seepage``。

.. important::

   **TOUGH+HYDRATE 是商业软件。** 本仓库和发布包**不随包分发** TOUGH+HYDRATE 的源码，
   也**不发布**由它编译的 ``th.dll``（开发仓不纳入 git，发布仓和 wheel 也不包含）。
   如需使用，请联系作者，按照作者指定的方式取得授权源码并自行编译：把本机编译的
   ``th.dll`` 放在本模块同目录、用 ``dll_path=`` 指定，或设置环境变量
   ``ZMLX_TH_DLL``。编译脚本见 ``zmlx/operators/th_dll/build_dll.sh``（需自备合法
   取得的 T+H v1.5 源码）。请勿将 TOUGH+HYDRATE 源码或 ``th.dll`` 提交到仓库、
   打包发布或再分发，否则可能构成侵权。

本算子是「外部求解器算子」：把 ``Seepage`` 模型当前的网格、岩石物性、初始状态
映射成一份 TOUGH+HYDRATE v1.5 (T+H) 输入卡片，交给以 DLL 形式编译的 T+H 内核
（需按上面说明在本地自行编译，本模块不随包提供该 DLL；重建脚本
``zmlx/operators/th_dll/build_dll.sh``），每次调用推进一个 T+H 接受的隐式时间步，
再把 T+H 的元素状态写回 ``Seepage``。

与 ``tfc.iterate()`` 的算子分裂路径不同，T+H 在**同一个 Newton 系统**里联立求解
质量守恒（H2O、CH4）与能量守恒，相变（水合物生成/分解、冰/水、溶解气）由平衡
（EOS）或动力学在每次 Newton 迭代内闭合，孔隙度随压力/温度变化，相对渗透率/毛管
压力由 T+H 自带模型（RPCAP）给出。详见 ``zmlx/operators/ReadMe.md`` 与本目录 TODO。

适用范围与物理假设
------------------
- 数据对象：``Seepage`` 模型，流体重定义须为 zmlx 水合物默认布局：第 0 种流体为
  气相（唯一组分 ``ch4``），第 1 种为液相（唯一组分 ``h2o``，或含盐时
  ``['h2o', 'inh']`` 两组分，见 ``inhibitor=``），第 2 种为固相（组分含
  ``ch4_hydrate`` 与可选 ``h2o_ice``，按组分名识别，顺序不限）。
  不支持溶解态 CH4 组分（``ch4_in_liq``）、CO2 水合物、出砂，以及模型自带的
  ``prods``/``injectors`` 文本配置（井用本算子的 ``wells=`` 参数给 T+H GENER 源汇）。
- 可选物理开关（缺省全关，即平衡相变、无盐；与 1T 算例一致）：
  ``eos='kinetic'``（``HYDRATE-KINETIC`` 动力学相变 + ``kinetic=`` 参数）、
  ``inhibitor=dict(...)``（NaCl 抑制剂：液相多出 ``inh`` 组分，T+H ``NumCom+1``）、
  ``wells=[dict(cell=, mass_rate=, heat=)]``（T+H ``GENER``：``COM1`` 定质量流率、
  ``HEAT`` 定功率）、``transient_boundaries=[dict(cell=, name=, table=[(t, P, T), ...])]``
  （T+H 非活动 ``V`` 边界单元 + ``INCON >>>BOUNDARIES`` 时间表）。
- 物理模型是 **T+H 的**：CH4 用 Peng-Robinson、H2O 用 IAPWS、相平衡用 T+H 多项式，
  相对渗透率/毛管压力用 T+H RPCAP（默认 type 9：``sirA=0.12, sirG=0.02, n=3``；
  type 7：``0.45, 0.11, 8e-5, 1e6, 1.0``，与随包算例 1T 相同，可用 ``rpcap=`` 覆盖）。
  ``Seepage`` 里自带的流体密度插值表、反应/相变曲线、相渗与毛管曲线、换热/传热
  内部设置**不参与**本算子的计算（导热用 T+H 的 ``thr_w/thr_d`` + MOP(10) 模型）。
- 从 ``Seepage`` 读取并映射的量：网格（单元体积、坐标、面面积/中心距/渗透率）、
  孔隙度（由 ``vol`` 与 ``fv0``/``v0+k·p`` 推出；``fv0 > vol`` 的“大孔隙”边界单元
  映射为 T+H 的 φ=1、体积=孔隙体积的单元）、孔隙压缩系数（``Compr = k/V_pore``，
  即 ``1/pore_modulus``）、体积热容 ``denc``（经 ``mc=vol·denc`` 换算成 T+H 的
  ``SpcHt = denc/((1-φ)·DensG)``，``DensG`` 缺省 2600）、重力向量（折算为
  ``|g|`` 与逐连接 ``BETAX``）、当前状态（压力、温度、各相饱和度）。
- 渗透率：``Seepage`` 只存**逐面** ``perm``；T+H 用**逐单元**渗透率 + 面积加权
  调和平均，因此这里用最小二乘在电阻空间拟合逐单元 ``k_i``：``(1/k_i+1/k_j)/2 ≈
  1/perm_ij``（一致场时精确；分层等不一致场时为最佳拟合，拟合残差见
  ``op.info['perm_fit_max_rel']``）。``perm<=0`` 的面不写入 CONNE（断开）。

初始化状态的映射（INCON）
-------------------------
按单元各相饱和度（>1e-6 视为存在）选 T+H 相态并给主变量（温度以 °C 写入）：
``AqH``（P, S_aqu, T）、``AGH``（S_gas, S_aqu, T）、``Aqu``（P, X_m_A=0, T）、
``AqG``（P, S_aqu, T）、``AIH``（P, S_aqu, S_ice）、``AIG``（P, S_aqu, S_gas）、
``AqI``（P, S_aqu, 0）、``QuP``（S_gas, S_aqu, S_ice）。注意 T+H 的平衡 EOS 在
三相（AGH/QuP 等）态下以 P=Peq(T) 闭合，INCON 给出的 P 不进入主变量；若
``Seepage`` 初态三相且 (P,T) 不在平衡线上，初始化后 T+H 会按平衡关系修正压力。

读写字段
--------
- 读（attach 时一次）：``Cell`` 的 ``vol``/``mc``/``temperature``/``fv0``/``v0``/
  ``k``/原生 ``pre``，``Fluid``/组分 的 ``mass``/``vol``/``den``，``Face`` 的
  ``area``/``length``/``perm`` 与两端 Cell 索引，``model.gravity``。
- 写（每个接受步后）：``Cell`` 的 ``temperature`` 属性；各 ``Fluid`` 与其组分的
  ``mass``、``den``（T+H 相密度）。孔隙体积按 zmlx 自身的线性孔隙律
  ``V_pore = v0 + k·p_TH`` 分配各相体积 ``s·V_pore``，因此写回后
  ``tfc.get_p(model)`` 逐单元等于 T+H 压力、总流体体积等于 ``V_pore``。单组分
  气相/液相把 T+H 相的全部质量记入 ``ch4``/``h2o`` 组分（T+H 的气相水蒸气与
  液相溶解 CH4 被并入载体组分，质量见 ``result.lumped_mass``）。
  同时更新 ``tfc.set_time/set_step/set_dt``（T+H 时间从 attach 时刻起算，叠加到
  模型原时间上）；若模型已有 ``pre`` 自定义属性则同步写入。
- **不**修改：``cond``/``g0``/``gr``、相渗曲线、反应、换热设置、其它属性。

步长、失败与状态保持
--------------------
- ``op(model)``：推进**一个** T+H 接受步；T+H 内部自适应步长（收敛 ≤ ``MOP(16)``
  次迭代则翻倍，失败按 ``dt_reducer`` 缩步，Newton 不收敛/状态不可接受时在步内
  缩步重试），返回 ``ToughHydrateResult``（``accepted``、``dt``、``time``、
  ``n_newton``、``dt_next``、``status``、``finished``）。
- ``op.advance(model, dt)``：用 T+H 的 ``SimulationTimeEnd`` 把步长夹到恰好落在
  ``t+dt``，循环若干步；返回累计 ``dt``/``n_steps``/``n_newton``。
- 失败：``status < 0`` 表示 T+H 的 ``STOP``/致命中止被 DLL 的 longjmp 拦下
  （例如 25 次缩步仍不收敛）；``status == 2`` 表示未初始化。此时 ``accepted=False``，
  ``Seepage`` 状态保持调用前（不写回）；T+H 内部停留在上一个接受步，可重试。
  ``status == 1`` 表示步被接受且 T+H 自身终止条件满足（``advance`` 到达目标时刻、
  达到 ``max_steps``、或因连续单迭代收敛/收敛失败标志终止），``finished=True``。
- 本算子独占推进该模型：不要再与 ``tfc.iterate``/``tfc.solve`` 或其它算子混用同
  一个模型（T+H 不接受外部改状态；要改状态请新建算子实例重新 attach）。
- 边界单元：``inactive_cells=[...]`` 的单元写成 T+H 非活动单元（活动标记 ``I``，固定
  在 INCON 初态，与原 T+H 输入里 ``ina`` 之后的边界单元一致）；``transient_boundaries``
  的单元写成活动标记 ``Vjj`` 并附 INCON ``>>>BOUNDARIES`` 时间表；其余单元按“大孔隙”
  约定（φ→1、体积=孔隙体积）作活动单元。``face_d1`` 给逐面 d1（T+H CONNE 的距离）时
  拟合渗透率与 CONNE 的距离权重都按 T+H 的 ``wt = d2/(d1+d2)`` 写；``cell_media``
  可逐单元覆盖介质（如 1TbS 左边界 ``BOUND``：φ=0、k=0、thr_w=thr_d=100、spcht=1000）。

其他约定
--------
- 每个算子实例在 attach 时复制一份 ``th.dll`` 到工作目录并以独立文件名加载，
  因此同一进程内多个算子/多个模型互不干扰（每个副本各自持有一份 T+H 静态状态）。
  一个算子实例只绑定一个模型。
- 工作目录默认 ``tempfile.mkdtemp(prefix='tough_hydrate_')``；给出 ``work_dir``
  时使用它（attach 前会清理该目录下已知的 T+H 输出文件）。T+H 的标准输出写入
  ``work_dir/tough_hydrate.log``（追加）。
- ``dll_path`` 缺省优先取与 ``tough_hydrate.py`` 同目录的 ``th.dll``（需用户自行
  编译并放置；本仓库/发布包不随包分发 ``zmlx/operators/th.dll``）；同目录没有时退回
  环境变量 ``ZMLX_TH_DLL``。TOUGH+HYDRATE 是商业软件，其源码与编译产物不随本包分发；
  请先联系作者，按作者指定的方式用授权源码自行编译（脚本
  ``zmlx/operators/th_dll/build_dll.sh``），并勿再分发 ``th.dll``。本地编译的 DLL 与
  TH.exe 的 15 个随包算例已逐位一致验证（见 TOUGH-Hydrate 工作区
  ``tests/validate_dll_vs_exe.py``）。

最短用法::

    from zmlx.operators.tough_hydrate import ToughHydrateOperator

    op = ToughHydrateOperator()          # 默认 th.dll、默认 1T 物理配置
    r = op(model)                        # 推进一步 T+H 接受步并写回 model
    print(r.accepted, r.dt, r.time, r.n_newton)
    r2 = op.advance(model, dt=3600.0)    # 推进 1 小时（内部若干步，末步精确落到 t+dt）

验证：
- ``zmlx/demos/operators/tough_hydrate.py``（zmlx 1T / 1P 柱模型 → th.dll 推进；写回一致性
  dp ≤ 2.3e-8 Pa；逐步 ``__call__`` 与 ``advance`` 前缀一致；多实例独立 DLL 副本一致）。
- 15 个 T+H 随包算例的算子复算（demo）：``zmlx/demos/operators/tough_hydrate_cases.py``
  （15 例模型/配置与运行入口，参考数据同目录 ``tough_hydrate_cases_data.json``）＋
  ``test_tough_hydrate_cases.py``。全部 15 例
  （1D/径向/2D、平衡/动力学、含盐、井/加热、冰、瞬态边界）累计 CH4 偏差 −0.02%~+0.34%
  （多数 <0.1%），终态剖面 T RMSE ≤ 1.5e-3 K、相饱和 RMSE ≤ 3e-4（个别 1P 族约 2e-3），
  写回 dp ≤ 4e-8 Pa。需按用例传 ``eos='kinetic'`` / ``inhibitor=`` / ``wells=`` /
  ``inactive_cells=`` / ``transient_boundaries=`` / ``face_d1=`` / ``cell_media=`` /
  ``hydrate_density='ballard'`` 等参数（见各参数说明）。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 明确 TOUGH+HYDRATE 为商业软件，源码与 th.dll 不随仓库/发布包
分发，须联系作者并按作者指定方式用授权源码自行编译；修正 DLL 路径说明并统一缺失提示。
"""
from __future__ import annotations

import ctypes
import os
import shutil
import tempfile
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np

from zmlx import tfc
from zmlx.exts import Seepage

__all__ = ['ToughHydrateOperator', 'ToughHydrateResult', 'DEFAULT_TH_DLL', 'TH_DLL_MISSING_HINT']

_HERE = os.path.dirname(os.path.abspath(__file__))


def _default_dll_path() -> str:
    """th.dll 缺省路径：优先与 ``tough_hydrate.py`` 同目录的 ``th.dll``（需用户自行
    编译，本仓库/发布包不随包分发）；同目录没有时退回环境变量 ``ZMLX_TH_DLL``；都没有
    时返回同目录路径（供报错信息提示）。

    Modified by DeepSeek, 2026-12-30: 文档说明改为需用户自行编译、仓库不随包分发 DLL。
    """
    here = os.path.join(_HERE, 'th.dll')
    if os.path.isfile(here):
        return here
    return os.environ.get('ZMLX_TH_DLL') or here


DEFAULT_TH_DLL = _default_dll_path()

#: ``th.dll`` 缺失时的统一提示：TOUGH+HYDRATE 为商业软件，本仓库不含其源码，也不发布 DLL。
TH_DLL_MISSING_HINT = (
    'TOUGH+HYDRATE 是商业软件：本仓库不包含其源码，也不发布 th.dll。'
    '请先联系作者，按作者指定的方式取得授权源码并自行编译'
    '（zmlx/operators/th_dll/build_dll.sh --src <T+H v1.5 源码目录>），'
    '或用 dll_path=/环境变量 ZMLX_TH_DLL 指向自编译的 DLL；请勿再分发 th.dll。')

_DEFAULT_MOP = (0, 0, 0, 0, 3, 0, 0, 4, 0, 0, 2, 0, 0, 0, 0, 4, 0, 0, 0, 0, 3, 1, 1, 1)
_DEFAULT_RPCAP = ((9, 0.12, 0.02, 3.0), (7, 0.45, 0.11, 8.0e-5, 1.0e6, 1.0))
_DEFAULT_HYDRATE = dict(hyd_n=6.0, hyd_frac=1.0, hyd_k=0.45, hyd_cp=2100.0, hyd_den=920.0)
# 动力学参数（T+H HYDRATE-KINETIC，随包 1Tk/1Pk/1TbSk/1TbSk2/3Qpk/VBk 相同）
_DEFAULT_KINETIC = dict(activation_energy=8.1e4, rate_constant=3.6e4, area_factor=1.0)
# NaCl 抑制剂参数（随包 1TbS/1TbSk/1TbSk2 的 HYDRATE 块）
_DEFAULT_INHIBITOR = dict(max_tshift=5.0, y_at_max_tshift=1.0e-2, mw=58.448,
                          dens=2.6e3, enthalpy=6.6479e4,
                          cp=(41.293, 3.3607e-2, -1.3927e-5))

# T+H 主变量布局（与 T+H 输出的 primary-variable 表逐项核对）：
#   (eos, has_inhibitor) -> {state: (tag, ...)}
#   tag: P/Pg 压力, XmA 液相溶解 CH4 质量分数, YmG 气相 CH4 摩尔分数, Sw/Sg/Sh/Si 饱和度,
#        XiA 液相盐质量分数, T 温度 [°C]
_PV_LAYOUTS = {
    ('equilibrium', False): {
        'Aqu': ('P', 'XmA', 'T'), 'Gas': ('Pg', 'YmG', 'T'),
        'AqG': ('Pg', 'Sw', 'T'), 'AqH': ('P', 'Sw', 'T'),
        'IcG': ('Pg', 'Si', 'T'), 'IcH': ('P', 'Si', 'T'),
        'AGH': ('Sg', 'Sw', 'T'), 'AIG': ('Pg', 'Sw', 'Sg'),
        'AIH': ('P', 'Sw', 'Si'), 'IGH': ('Sg', 'Si', 'T'),
        'QuP': ('Sg', 'Sw', 'Si'), 'AqI': ('P', 'Sw', 'XmA'),
    },
    ('equilibrium', True): {
        'Aqu': ('P', 'XmA', 'XiA', 'T'), 'Gas': ('Pg', 'YmG', 'XiA', 'T'),
        'AqG': ('Pg', 'Sw', 'XiA', 'T'), 'AqH': ('Pg', 'Sw', 'XiA', 'T'),
        'IcG': ('Pg', 'Si', 'XiA', 'T'), 'IcH': ('P', 'Si', 'XiA', 'T'),
        'AGH': ('Sg', 'Sw', 'XiA', 'T'), 'IGH': ('Sg', 'Si', 'XiA', 'T'),
        'AIH': ('P', 'Sw', 'XiA', 'Si'), 'QuP': ('Sg', 'Sw', 'XiA', 'Si'),
    },
    ('kinetic', False): {
        'Aqu': ('P', 'XmA', 'Sh', 'T'), 'Gas': ('Pg', 'YmG', 'Sh', 'T'),
        'AqG': ('Pg', 'Sw', 'Sh', 'T'), 'AqH': ('Pg', 'Sw', 'XmA', 'T'),
        'IcG': ('Pg', 'Si', 'Sh', 'T'), 'IcH': ('P', 'Si', 'Sh', 'T'),
        'AGH': ('Pg', 'Sw', 'Sg', 'T'), 'AIG': ('Pg', 'Sw', 'Sg', 'T'),
        'AIH': ('P', 'Sw', 'Sh', 'T'), 'IGH': ('Pg', 'Si', 'Sh', 'T'),
        'QuP': ('Pg', 'Sw', 'Sg', 'Si'),
    },
    ('kinetic', True): {
        'Aqu': ('P', 'XmA', 'Sh', 'XiA', 'T'), 'Gas': ('Pg', 'YmG', 'Sh', 'XiA', 'T'),
        'AqG': ('Pg', 'Sw', 'Sh', 'XiA', 'T'), 'AqH': ('Pg', 'Sw', 'XmA', 'XiA', 'T'),
        'IcG': ('Pg', 'Si', 'Sh', 'XiA', 'T'), 'IcH': ('P', 'Si', 'Sh', 'XiA', 'T'),
        'AGH': ('Pg', 'Sw', 'Sg', 'XiA', 'T'), 'AIG': ('Pg', 'Sw', 'Sg', 'XiA', 'T'),
        'AIH': ('P', 'Sw', 'Sh', 'XiA', 'T'), 'IGH': ('Pg', 'Si', 'Sh', 'XiA', 'T'),
        'QuP': ('Pg', 'Sw', 'Sg', 'XiA', 'Si'),
    },
}
_EOS_NAME = {'equilibrium': "'HYDRATE-EQUILIBRIUM'", 'kinetic': "'HYDRATE-KINETIC'"}

# attach 前在 work_dir 中清理的 T+H 已知输出文件（前缀匹配）
_STALE_PREFIXES = ('VERS', 'MESH', 'INCON', 'GENER', 'SAVE', 'LINEQ', 'TABLE',
                   'ALLOC', 'Hydrate_Status', 'Int_', 'Plot_Data_Elem',
                   'MaxP_Time_Series', 'SINKS', 'tough_hydrate.log',
                   'TH_INPUT', 'th_case.dll')


# ======================================================================
# 结果类型
# ======================================================================
@dataclass(frozen=True)
class ToughHydrateResult:
    """一次算子调用的结果（不含 tfc 流水线账簿字段）。

    Attributes:
        accepted: 步是否被接受并已写回 ``model``；False 时模型状态保持调用前。
        status: T+H/DLL 原始状态：0 接受且可继续；1 接受且 T+H 自身终止条件满足
            （见 ``finished``）；2 未初始化；<0 致命中止（``-200-k``：步内
            Fortran ``STOP`` 被拦截，k 为中止码）。
        dt: 本次调用接受的总步长 [s]（T+H 内部可能走了多步，见 ``n_steps``）。
        time: 调用结束时 T+H 自 attach 起累计的时间 [s]。
        n_steps: 本调用内 T+H 接受的步数（``__call__`` 恒为 1 或 0）。
        n_newton: 本调用内 Newton 迭代总次数。
        dt_next: T+H 为下一步建议的步长 [s]。
        finished: T+H 自身终止条件已满足（达到 ``advance`` 目标时刻、``max_steps``、
            或 T+H 的收敛失败/停滞标志）；模型已写回，可继续调用但 T+H 会按新请求继续。
        failed: 是否失败（``accepted`` 为 False）。
        lumped_mass: 写回时并入载体组分的质量 [kg]：``{'vapor_h2o': 气相水蒸气,
            'dissolved_ch4': 液相溶解 CH4}``。单组分气相/液相的 ``Seepage`` 没有对应
            组分，这一步把 T+H 相的全部质量记入 ``ch4``/``h2o`` 组分（保证体积、
            压力、饱和度与 T+H 逐位一致）；该字段给出其中被“合并”的部分。
    """

    accepted: bool
    status: int
    dt: float
    time: float
    n_steps: int
    n_newton: int
    dt_next: float
    finished: bool
    failed: bool
    lumped_mass: dict


# ======================================================================
# 输入卡片模板（与 TOUGH-Hydrate/extracted/Sample_T+H/Test_1T 一致）
# ======================================================================
_START_LINES = (
    'START----1----*----2----*----3----*----4----*----5----*----6----*----7----*----8',
    '----*----1 MOP: 123456789*123456789*1234 ---*----5----*----6----*----7----*----8',
)
_HYDRATE_HEAD = 'HYDRATE--1----*----2----*----3----*----4----*----5----*----6----*----7----*----8'
_REC_SEP = '----1----*----2----*----3----*----4----*----5----*----6----*----7----*----8'

_B36 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def _b36(n: int, width: int) -> str:
    out = ''
    for _ in range(width):
        out = _B36[n % 36] + out
        n //= 36
    return out


def _elem_name(i: int) -> str:
    """第 i 个（0 起）T+H 单元名（5 字符）：前缀 'E' + 2 位 36 进制块号 + 2 位序号。

    与 T+H ELEME 读取器的约定一致：第 4~5 字符为 1..99 的序号（<10 时第 4 字符为空格）。
    """
    blk, r = divmod(i, 99)
    if blk >= 36 * 36:
        raise ValueError('单元数超过 5 字符单元名的容量（36*36*99）')
    return 'E' + _b36(blk, 2) + (f' {r + 1}' if r + 1 < 10 else f'{r + 1}')


def _parse_elem_name(name: str) -> int:
    """``_elem_name`` 的逆：由 T+H 单元名（5 字符）还原 Seepage 单元序号。"""
    nm = name.rstrip()
    if len(nm) != 5 or nm[0] != 'E':
        raise ValueError(f'非法单元名 {name!r}')
    blk = _B36.index(nm[1]) * 36 + _B36.index(nm[2])
    r = int(nm[3:5])
    if not (1 <= r <= 99):
        raise ValueError(f'非法单元名 {name!r}')
    return blk * 99 + (r - 1)


def _media_name(i: int) -> str:
    return 'M' + _b36(i, 4)


def _f10(v: float) -> str:
    """E10.4 字段（10 字符）。"""
    s = f'{float(v):10.4E}'
    if len(s) > 10:  # 极小/极大指数多一位数字时退化为 3 位小数
        s = f'{float(v):10.3E}'
    return s


def _f15(v: float) -> str:
    """E15.8 字段（15 字符）。"""
    return f'{float(v):15.8E}'


def _f20(v: float) -> str:
    """E20.13 字段（20 字符）。"""
    return f'{float(v):20.13E}'


# ======================================================================
# ctypes 绑定（与 TOUGH-Hydrate/thdll 相同的 ABI）
# ======================================================================
class _ThDLL:
    """最小 ctypes 绑定：th.dll 的 th_init/th_step 与状态导出。

    th.dll 由商业软件 TOUGH+HYDRATE v1.5 编译，不随本仓库/发布包分发；须由用户按
    作者指定的方式用授权源码在本地自行编译。

    Modified by DeepSeek, 2026-12-30: 补充商业软件与本地自编译说明；DLL 缺失时报错加入
    获取授权源码、自行编译和不得再分发的提示。
    """

    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        if not os.path.exists(self.path):
            raise FileNotFoundError(f'th.dll 不存在: {self.path}。{TH_DLL_MISSING_HINT}')
        lib = ctypes.CDLL(self.path)
        self._lib = lib
        c_int, c_dbl, vp, cp = ctypes.c_int, ctypes.c_double, ctypes.c_void_p, ctypes.c_char_p
        lib.th_init.restype = c_int
        lib.th_init.argtypes = [cp, cp, cp]
        lib.th_is_initialized.restype = c_int
        lib.th_is_initialized.argtypes = []
        lib.th_step.restype = c_int
        lib.th_step.argtypes = [ctypes.POINTER(c_dbl), ctypes.POINTER(c_dbl),
                                ctypes.POINTER(c_int), ctypes.POINTER(c_dbl),
                                ctypes.POINTER(c_dbl)]
        lib.th_get_sizes.argtypes = [ctypes.POINTER(c_int)]
        lib.th_get_sizes.restype = None
        for name in ('th_get_x', 'th_get_index', 'th_get_sat', 'th_get_den',
                     'th_get_massfrac', 'th_get_por', 'th_get_perm', 'th_get_relperm',
                     'th_get_control', 'th_get_names'):
            getattr(lib, name).argtypes = [vp]
            getattr(lib, name).restype = None
        lib.th_get_pt.argtypes = [vp, vp]
        lib.th_get_pt.restype = None
        lib.th_set_time_end.argtypes = [c_dbl]
        lib.th_set_time_end.restype = None
        lib.th_set_max_steps.argtypes = [c_int]
        lib.th_set_max_steps.restype = None
        self._sizes = None

    def init(self, work_dir: str, input_name: str, log_name: Optional[str]) -> int:
        return int(self._lib.th_init(work_dir.encode('utf-8'), input_name.encode('utf-8'),
                                     log_name.encode('utf-8') if log_name else None))

    def step(self) -> Tuple[int, float, float, int, float, float]:
        dt, t = ctypes.c_double(0.0), ctypes.c_double(0.0)
        nn, dtn, mr = ctypes.c_int(0), ctypes.c_double(0.0), ctypes.c_double(0.0)
        rc = self._lib.th_step(ctypes.byref(dt), ctypes.byref(t), ctypes.byref(nn),
                               ctypes.byref(dtn), ctypes.byref(mr))
        return int(rc), float(dt.value), float(t.value), int(nn.value), float(dtn.value), float(mr.value)

    def sizes(self) -> dict:
        if self._sizes is None:
            buf = (ctypes.c_int * 8)()
            self._lib.th_get_sizes(buf)
            keys = ('nelem', 'nvar', 'nphase', 'ncomp', 'nmob', 'nconx', 'nss', 'nelem_active')
            self._sizes = {k: int(buf[i]) for i, k in enumerate(keys)}
        return dict(self._sizes)

    def _get(self, fn, shape):
        buf = np.zeros(shape, dtype=np.float64, order='C')
        fn(buf.ctypes.data_as(ctypes.c_void_p))
        return buf

    def state(self) -> dict:
        """导出当前全部元素状态（温度单位 °C —— T+H 内部温度口径）。"""
        s = self.sizes()
        n, nph = s['nelem'], s['nphase']
        p = np.zeros(n)
        t = np.zeros(n)
        self._lib.th_get_pt(p.ctypes.data_as(ctypes.c_void_p), t.ctypes.data_as(ctypes.c_void_p))
        idx = np.zeros(n, dtype=np.int32)
        self._lib.th_get_index(idx.ctypes.data_as(ctypes.c_void_p))
        return dict(
            p=p, t=t, index=idx,
            sat=self._get(self._lib.th_get_sat, (nph, n)),
            den=self._get(self._lib.th_get_den, (nph, n)),
            massfrac=self._get(self._lib.th_get_massfrac, (s['ncomp'], nph, n)),
            por=self._get(self._lib.th_get_por, (n,)),
        )

    def control(self) -> dict:
        buf = np.zeros(12)
        self._lib.th_get_control(buf.ctypes.data_as(ctypes.c_void_p))
        keys = ('time', 'dt', 'dt_next', 'maxres', 'n_steps', 'n_newton_total',
                'n_cuts', 'nelem', 'nelem_active', 'nconx', 'rel_crit', 'max_steps')
        return {k: float(buf[i]) for i, k in enumerate(keys)}

    def names(self) -> List[str]:
        """T+H 单元名（按元素序号 1..NumElemTot 排列，已去尾空格）。"""
        n = self.sizes()['nelem']
        buf = (ctypes.c_char * (8 * n))()
        self._lib.th_get_names(ctypes.cast(buf, ctypes.c_void_p))
        raw = bytes(buf)
        return [raw[k * 8:(k + 1) * 8].decode('latin1').strip() for k in range(n)]

    def set_time_end(self, t: float) -> None:
        self._lib.th_set_time_end(float(t))

    def set_max_steps(self, n: int) -> None:
        self._lib.th_set_max_steps(int(n))


# ======================================================================
# 从 Seepage 提取数据
# ======================================================================
def _fluid_layout(model: Seepage) -> dict:
    """校验流体布局并返回组分索引：dict(gas_f, liq_f, sol_f, hyd_c, ice_c, inh_c)。"""
    if model.fludef_number < 3:
        raise ValueError(f'ToughHydrateOperator 需要 3 种流体（gas/liq/sol），实际 {model.fludef_number}')
    fd = [model.get_fludef(i) for i in range(3)]

    def comp_names(f):
        return [f.get_component(j).name for j in range(f.component_number)]

    gas_names = comp_names(fd[0])
    liq_names = comp_names(fd[1])
    sol_names = comp_names(fd[2])
    if gas_names != ['ch4']:
        raise ValueError(f'ToughHydrateOperator: 第 0 种流体须为单一组分 ch4 的气相，实际组分 {gas_names}')
    if liq_names not in (['h2o'], ['h2o', 'inh']):
        raise ValueError('ToughHydrateOperator: 第 1 种流体须为 [h2o] 或 [h2o, inh] 的液相，'
                         f'实际组分 {liq_names}')
    if 'ch4_hydrate' not in sol_names:
        raise ValueError(f'ToughHydrateOperator: 第 2 种流体须含组分 ch4_hydrate，实际 {sol_names}')
    ice_c = sol_names.index('h2o_ice') if 'h2o_ice' in sol_names else None
    inh_c = 1 if 'inh' in liq_names else None
    return dict(gas_f=0, liq_f=1, sol_f=2, hyd_c=sol_names.index('ch4_hydrate'),
                ice_c=ice_c, inh_c=inh_c)


def _reject_unsupported(model: Seepage) -> None:
    """检查 v1 不支持的模型配置（井/源汇/加热/出砂），不静默忽略。"""
    if getattr(model, 'injector_number', 0) > 0:
        raise NotImplementedError(
            'ToughHydrateOperator v1 不支持注入器（injectors）；请改用边界单元。')
    for key, name in (('prod_settings', '生产井 prods'), ('fluid_heating', '流体加热'),
                      ('sand_settings', '出砂')):
        try:
            txt = model.get_text(key)
        except Exception:
            txt = None
        if txt:
            raise NotImplementedError(
                f'ToughHydrateOperator v1 不支持{name}（模型含 "{key}" 配置）；'
                '请改用边界单元或等待后续版本。')


def _extract(model: Seepage) -> dict:
    """读取 Seepage 的网格/物性/状态（attach 时一次）。"""
    layout = _fluid_layout(model)
    _reject_unsupported(model)
    an = tfc.as_numpy(model)
    n = model.cell_number
    if n < 1:
        raise ValueError('模型没有单元')

    pos = np.stack([tfc.get_x(model), tfc.get_y(model), tfc.get_z(model)], axis=1)
    k_vol = model.get_cell_key('vol')
    k_mc = model.get_cell_key('mc')
    k_T = model.get_cell_key('temperature')
    if k_vol is None or k_mc is None or k_T is None:
        raise ValueError('Seepage 模型缺少 vol/mc/temperature 属性（请用 tfc.create/set_model 建模）')
    vol = np.array(an.cells.get(k_vol), dtype=float)
    mc = np.array(an.cells.get(k_mc), dtype=float)
    T = np.array(an.cells.get(k_T), dtype=float)
    p = np.array(an.cells.pre, dtype=float)
    v0 = np.array(an.cells.v0, dtype=float)
    kk = np.array(an.cells.k, dtype=float)
    V = v0 + kk * p                              # 当前孔隙体积 = zmlx 线性孔隙律

    f_g, f_l, f_s = layout['gas_f'], layout['liq_f'], layout['sol_f']
    v_gas = np.array(an.fluids(f_g).vol); v_liq = np.array(an.fluids(f_l).vol)
    # 固相按组分拆分（水合物/冰体积 = 组分质量/组分密度）
    m_hyd = np.array(an.fluids((f_s, layout['hyd_c'])).mass)
    rho_hyd = np.array(an.fluids((f_s, layout['hyd_c'])).den)
    v_hyd = m_hyd / rho_hyd
    if layout['ice_c'] is not None:
        m_ice = np.array(an.fluids((f_s, layout['ice_c'])).mass)
        rho_ice = np.array(an.fluids((f_s, layout['ice_c'])).den)
        v_ice = m_ice / rho_ice
    else:
        m_ice = np.zeros(n); v_ice = np.zeros(n)
    if layout['inh_c'] is not None:
        m_liq_tot = np.zeros(n)
        for j in range(model.get_fludef(f_l).component_number):
            m_liq_tot = m_liq_tot + np.array(an.fluids((f_l, j)).mass)
        m_inh = np.array(an.fluids((f_l, layout['inh_c'])).mass)
        xiA = np.where(m_liq_tot > 0, m_inh / np.maximum(m_liq_tot, 1e-300), 0.0)
    else:
        xiA = np.zeros(n)
    vtot = v_gas + v_liq + v_hyd + v_ice
    vtot_safe = np.maximum(vtot, 1e-300)
    sat = np.stack([v_gas / vtot_safe, v_liq / vtot_safe, v_hyd / vtot_safe, v_ice / vtot_safe])
    # 数值噪声：饱和度很小（<1e-9）视为不存在
    sat = np.where(sat < 1e-9, 0.0, sat)
    sat_sum = sat.sum(axis=0)
    sat = np.where(sat_sum > 0, sat / np.maximum(sat_sum, 1e-300), 0.0)
    sat[1] = np.where(sat_sum > 0, sat[1] + (1.0 - sat.sum(axis=0)), sat[1])  # 归一到 1

    # ---- faces ----
    nf = model.face_number
    f0 = np.zeros(nf, dtype=int); f1 = np.zeros(nf, dtype=int)
    for i in range(nf):
        cs = model.get_face(i).cells
        f0[i] = cs[0].index; f1[i] = cs[1].index
    area = np.array(an.faces.get(model.get_face_key('area')), dtype=float)
    length = np.array(an.faces.get(model.get_face_key('length')), dtype=float)
    fperm = np.array(an.faces.get(model.get_face_key('perm')), dtype=float)

    return dict(layout=layout, n=n, pos=pos, vol=vol, mc=mc, T=T, p=p, v0=v0, k=kk, V=V,
                sat=sat, xiA=xiA, m_hyd=m_hyd, m_ice=m_ice,
                f0=f0, f1=f1, area=area, length=length, fperm=fperm,
                gravity=tuple(float(g) for g in model.gravity))


def _fit_element_perm(n: int, f0: np.ndarray, f1: np.ndarray, fperm: np.ndarray,
                      d1: Optional[np.ndarray] = None, length: Optional[np.ndarray] = None
                      ) -> Tuple[np.ndarray, np.ndarray, float]:
    """由逐面 perm 拟合逐单元 perm（电阻空间最小二乘）。

    返回 (k_cell, keep_face, max_rel_err)：keep_face 为 perm>0 的面掩码；被舍弃的
    面不写入 CONNE。拟合模型 ``w0*r_i + w1*r_j = 1/perm_ij``（r = 1/k，
    w0 = d1/(d1+d2)、w1 = d2/(d1+d2) 为 T+H 的界面权重，缺省各 1/2），与 T+H 的
    调和平均导流 ``k_eff = (d1+d2)/(d1/k_i + d2/k_j)`` 完全一致。
    """
    keep = fperm > 0.0
    f0p, f1p, pp = f0[keep], f1[keep], fperm[keep]
    m = len(pp)
    k_cell = np.zeros(n)
    if m == 0:
        return k_cell, keep, 0.0
    if d1 is None or length is None:
        w0 = np.full(m, 0.5); w1 = np.full(m, 0.5)
    else:
        L = np.where(length[keep] > 0, length[keep], 1.0)
        w0 = np.clip(d1[keep] / L, 0.0, 1.0)
        w1 = 1.0 - w0
    b = 1.0 / pp
    # 先验：单元电阻 = 相邻面电阻（加权平均）的倒数均值；图含二分零空间
    # （1D 链/棋盘格上 r_i = +c,-c,... 使权重和不变），因此加极小正则项
    # 把解拉向先验，一致场时先验本身就是精确解。
    r0 = np.zeros(n)
    cnt = np.zeros(n)
    np.add.at(r0, f0p, w0 / pp)
    np.add.at(r0, f1p, w1 / pp)
    np.add.at(cnt, f0p, w0); np.add.at(cnt, f1p, w1)
    r0 = np.where(cnt > 0, r0 / np.maximum(cnt, 1e-12), 0.0)
    lam = 1e-8 * 0.25 * max(1.0, 2.0 * m / max(n, 1))
    try:
        from scipy.sparse import csr_matrix, vstack as sp_vstack
        from scipy.sparse.linalg import lsqr
        rows = np.concatenate([np.arange(m), np.arange(m)])
        cols = np.concatenate([f0p, f1p])
        data = np.concatenate([w0, w1])
        A = csr_matrix((data, (rows, cols)), shape=(m, n))
        A = sp_vstack([A, (lam ** 0.5) * csr_matrix(np.eye(n))]).tocsr()
        b = np.concatenate([b, (lam ** 0.5) * r0])
        r = lsqr(A, b, atol=1e-15, btol=1e-15, iter_lim=5000)[0]
    except Exception:  # pragma: no cover - scipy 缺失时退回稠密最小二乘
        A = np.zeros((m, n))
        A[np.arange(m), f0p] += w0
        A[np.arange(m), f1p] += w1
        A = np.vstack([A, (lam ** 0.5) * np.eye(n)])
        b = np.concatenate([b, (lam ** 0.5) * r0])
        r = np.linalg.lstsq(A, b, rcond=None)[0]
    inc = np.zeros(n, dtype=bool)
    inc[f0p] = True; inc[f1p] = True
    # 未被任何正 perm 面连接的单元：k=0（其面都已断开）；非正的 r 用先验/保守值替代
    r = np.where(r > 0.0, r, np.where(r0 > 0.0, r0, 1.0 / max(pp.max(), 1e-300)))
    k_cell = 1.0 / r
    k_cell[~inc] = 0.0
    # 拟合残差（以面导流系数的相对误差衡量）
    hh = 1.0 / (w0 * r[f0p] + w1 * r[f1p])
    rel = np.abs(hh - pp) / pp
    return k_cell, keep, float(rel.max())


# ======================================================================
# 算子
# ======================================================================
class ToughHydrateOperator:
    """TOUGH+HYDRATE 全耦合算子（见模块 docstring 的完整契约）。

    Args:
        dll_path: 本地自行编译的 th.dll 路径；缺省 ``DEFAULT_TH_DLL``：优先与
            ``tough_hydrate.py`` 同目录的 ``th.dll``（需用户自行编译，本仓库/发布包不
            随包分发），同目录没有时用环境变量 ``ZMLX_TH_DLL``。TOUGH+HYDRATE 是商业
            软件，请联系作者并按作者指定的方式取得授权源码后自行编译，勿再分发 DLL。
        work_dir: T+H 工作目录；缺省自动建临时目录。
        rpcap: (relperm, capillary) 两个元组：``(type, *params)``；缺省
            ``((9, 0.12, 0.02, 3.0), (7, 0.45, 0.11, 8e-5, 1e6, 1.0))``（同 1T 算例）。
        mop: 24 个 MOP 整数；缺省关闭迭代/步长打印（MOP(1)=MOP(2)=0），其余同 1T。
        dt_init / dt_max / dt_reducer: T+H 的初始步长/最大步长/缩步因子 [s]；
            缺省 100 / 86400 / 4（同 1T 算例）。
        rel_crit / abs_crit: Newton 收敛判据（相对/绝对残余）；缺省 1e-5 / 1.0。
        thr_w / thr_d: 岩石饱水/干燥导热系数 [W/(m·K)]；缺省 3.1 / 0.5（同 1T）。
        grain_density: 岩石颗粒密度 [kg/m³]；缺省 2600。
        crit_sat / perm_expon: T+H EPM 固体相渗透率折减参数（MOP(8)=4）；缺省 0.05 / 3.0。
        hydrate: 水合物物性覆盖（``hyd_n`` 水合数、``hyd_frac``、``hyd_k`` [W/(m·K)]、
            ``hyd_cp`` [J/(kg·K)]、``hyd_den`` [kg/m³]）；缺省 6.0 / 1.0 / 0.45 / 2100 / 920。
        hydrate_density: ``'constant'``（缺省，HYDRATE 密度多项式 1 项 = ``hyd_den``）或
            ``'ballard'``（N_Rho=0，T+H 按 Ballard (2002) 式算与 T、P 相关的水合物密度；
            随包 Test_VB / Test_VBk 即此设置）。
        eos: ``'equilibrium'``（缺省，平衡相变）或 ``'kinetic'``（HYDRATE-KINETIC
            动力学相变：NumCom/NumEqu 各 +1，主变量布局随之变化，见 ``_PV_LAYOUTS``）。
        kinetic: 动力学参数 dict（``activation_energy`` [J/mol]、``rate_constant``、
            ``area_factor``）；仅 ``eos='kinetic'`` 时可用，缺省同随包 1Tk：
            8.1e4 / 3.6e4 / 1.0。
        inhibitor: 盐（NaCl 抑制剂）参数 dict 或 None（缺省，无盐）。给出时模型液相
            须为 ``['h2o', 'inh']`` 两组分；T+H 用 ``NumCom+1``、HYDRATE 块写抑制剂行，
            初态主变量 X_iA 取液相盐质量分数 ``m_inh/(m_h2o+m_inh)``，写回时按 T+H 的
            液相盐质量分数拆回 ``h2o``/``inh`` 两组分。缺省参数同 1TbS
            （max_tshift=5.0, y_at_max_tshift=1e-2, mw=58.448, dens=2.6e3,
            enthalpy=6.6479e4, cp=(41.293, 3.3607e-2, -1.3927e-5)）。
        wells: 源汇列表（写入 T+H ``GENER``），每项 dict：``cell``（Seepage 单元序号）、
            ``mass_rate`` [kg/s]（正 = 产出，写 ``COM1 -rate``；负 = 注入）、
            ``heat`` [W]（正 = 加热，写 ``HEAT +heat``），可选 ``name`` / ``heat_name``
            （≤5 字符井名，缺省 Pro01…/Het01…）。
        transient_boundaries: 瞬态边界列表，每项 dict：``cell``、``table`` =
            ``[(t [s], P [Pa], T [°C]), ...]``，可选 ``name``（缺省 ``V01``…）与
            ``vary``（缺省 ``('P', 'T')``；只给 ``('T',)`` 时仅温度随时间变、压力保持
            边界单元 INCON 值）。边界单元在卡片里写成 T+H 非活动单元（ELEME 活动标记
            ``Vjj``，排在活动单元之后）并附 ``INCON >>>BOUNDARIES`` 时间表；其初态仍
            取自 Seepage 模型（INCON 记录），时间表在每步 EOS 中覆盖对应主变量。
        max_steps: T+H 最大时间步数（负数表示 ×1000，-999 → 999000）；缺省 -999。
        log_file: T+H 标准输出日志名（相对 work_dir）；None 关闭重定向。
        output_option / print_frequency: T+H 标准输出档位与打印频率；缺省 1 / 9999
            （保持日志安静）。

    Modified by DeepSeek, 2026-12-30: dll_path 说明改为本地自编译的 DLL，本仓库/发布包
    不随包分发；提醒 TOUGH+HYDRATE 为商业软件且不得再分发 DLL。
    """

    def __init__(self, *, dll_path: Optional[str] = None, work_dir: Optional[str] = None,
                 rpcap: Optional[Sequence[Sequence[float]]] = None,
                 mop: Optional[Sequence[int]] = None,
                 dt_init: float = 100.0, dt_max: float = 86400.0, dt_reducer: float = 4.0,
                 rel_crit: float = 1e-5, abs_crit: float = 1.0,
                 thr_w: float = 3.1, thr_d: float = 0.5, grain_density: float = 2600.0,
                 crit_sat: float = 0.05, perm_expon: float = 3.0,
                 hydrate: Optional[dict] = None, hydrate_density: str = 'constant',
                 eos: str = 'equilibrium', kinetic: Optional[dict] = None,
                 inhibitor: Optional[dict] = None,
                 wells: Optional[Sequence[dict]] = None,
                 inactive_cells: Optional[Sequence[int]] = None,
                 transient_boundaries: Optional[Sequence[dict]] = None,
                 face_d1: Optional[Sequence[float]] = None,
                 cell_media: Optional[dict] = None,
                 max_steps: int = -999, log_file: Optional[str] = 'tough_hydrate.log',
                 output_option: int = 1, print_frequency: int = 9999):
        self.dll_path = dll_path or DEFAULT_TH_DLL
        self.work_dir = work_dir
        self.rpcap = tuple(tuple(float(x) for x in line) for line in
                           (rpcap or _DEFAULT_RPCAP))
        self.mop = tuple(int(x) for x in (mop or _DEFAULT_MOP))
        if len(self.mop) != 24:
            raise ValueError('mop 必须是 24 个整数')
        self.dt_init = float(dt_init); self.dt_max = float(dt_max)
        self.dt_reducer = float(dt_reducer)
        self.rel_crit = float(rel_crit); self.abs_crit = float(abs_crit)
        self.thr_w = float(thr_w); self.thr_d = float(thr_d)
        self.grain_density = float(grain_density)
        self.crit_sat = float(crit_sat); self.perm_expon = float(perm_expon)
        self.hydrate = dict(_DEFAULT_HYDRATE, **(hydrate or {}))
        if hydrate_density not in ('constant', 'ballard'):
            raise ValueError("hydrate_density 须为 'constant'（HYDRATE dens 多项式 1 项 = hyd_den）"
                             "或 'ballard'（N_Rho=0：T+H 按 Ballard (2002) 算水合物密度）")
        self.hydrate_density = hydrate_density
        if eos not in _EOS_NAME:
            raise ValueError(f"eos 必须是 {sorted(_EOS_NAME)} 之一，实际 {eos!r}")
        self.eos = eos
        if kinetic and eos != 'kinetic':
            raise ValueError("kinetic= 参数需要 eos='kinetic'")
        self.kinetic = dict(_DEFAULT_KINETIC, **(kinetic or {})) if eos == 'kinetic' else None
        if inhibitor is True:
            inhibitor = {}
        if inhibitor is not None and not isinstance(inhibitor, dict):
            raise TypeError('inhibitor 须为 True/dict/None')
        self.inhibitor = (dict(_DEFAULT_INHIBITOR, **inhibitor)
                          if inhibitor is not None else None)
        self.wells = []
        for j, w in enumerate(wells or []):
            ww = dict(w)
            if 'cell' not in ww:
                raise ValueError(f'wells[{j}] 缺少 cell')
            ww.setdefault('mass_rate', 0.0)
            ww.setdefault('heat', 0.0)
            self.wells.append(ww)
        self.face_d1 = None if face_d1 is None else np.asarray(face_d1, dtype=float)
        self.cell_media = {int(k): dict(v) for k, v in (cell_media or {}).items()}
        self.inactive_cells = [int(c) for c in (inactive_cells or [])]
        if len(set(self.inactive_cells)) != len(self.inactive_cells):
            raise ValueError('inactive_cells 有重复单元')
        self.transient_boundaries = []
        for j, b in enumerate(transient_boundaries or []):
            bb = dict(b)
            if 'cell' not in bb or 'table' not in bb:
                raise ValueError(f'transient_boundaries[{j}] 需要 cell 与 table')
            bb.setdefault('name', f'V{j + 1:02d}')
            bb.setdefault('vary', ('P', 'T'))
            bb['vary'] = tuple(str(v).upper() for v in bb['vary'])
            if any(v not in ('P', 'T') for v in bb['vary']):
                raise ValueError(f"transient_boundaries[{j}]['vary'] 只能含 'P'/'T'")
            rows = [tuple(float(x) for x in r) for r in bb['table']]
            if len(rows) < 2 or any(len(r) != 3 for r in rows):
                raise ValueError(f'transient_boundaries[{j}][\'table\'] 须为 >=2 行 (t, P, T)')
            if any(rows[k + 1][0] <= rows[k][0] for k in range(len(rows) - 1)):
                raise ValueError(f'transient_boundaries[{j}] 时间表须严格递增')
            bb['table'] = rows
            self.transient_boundaries.append(bb)
        self.max_steps = int(max_steps)
        self.log_file = log_file
        self.output_option = int(output_option)
        self.print_frequency = int(print_frequency)

        self._model = None
        self._th: Optional[_ThDLL] = None
        self._info: Optional[dict] = None
        self._ex: Optional[dict] = None
        self._cell_of_elem: Optional[np.ndarray] = None
        self._time0 = 0.0
        self._step0 = 0
        self._n_steps = 0
        self.info: dict = {}

    # ------------------------------------------------------------------
    # 属性
    # ------------------------------------------------------------------
    @property
    def attached(self) -> bool:
        return self._model is not None

    @property
    def model(self):
        return self._model

    # ------------------------------------------------------------------
    # attach：生成输入、加载 DLL 副本、初始化 T+H
    # ------------------------------------------------------------------
    def _attach(self, model: Seepage) -> None:
        if not isinstance(model, Seepage):
            raise TypeError(f'ToughHydrateOperator 需要 Seepage 模型，实际 {type(model).__name__}')
        ex = _extract(model)
        n = ex['n']
        layout = ex['layout']
        kinetic = (self.eos == 'kinetic')
        salt = self.inhibitor is not None
        if salt and layout['inh_c'] is None:
            raise ValueError('算子给了 inhibitor（含盐）但模型液相只有 h2o 组分；请用 has_inh=True 建模')
        if (not salt) and layout['inh_c'] is not None:
            raise ValueError('模型液相含 inh 组分；请给算子传 inhibitor=True 或 inhibitor=dict(...)')

        # -------- 元素顺序：活动单元 + 非活动单元（固定边界 inactive_cells / 瞬态边界） --------
        tb_cells = [int(b['cell']) for b in self.transient_boundaries]
        if len(set(tb_cells)) != len(tb_cells):
            raise ValueError('transient_boundaries 中有重复单元')
        for c in tb_cells + self.inactive_cells:
            if not (0 <= c < n):
                raise ValueError(f'非活动单元序号越界: {c}')
        inactive = self.inactive_cells + [c for c in tb_cells if c not in self.inactive_cells]
        inactive_set = set(inactive)
        active = [i for i in range(n) if i not in inactive_set]
        # T+H 把非活动单元从 Max_NumElem 起倒序编号：文件里第 1 个非活动记录编号最大
        elem_cells = active + list(reversed(inactive))
        eidx = np.asarray(elem_cells, dtype=int)

        # -------- 孔隙度 / 压缩系数 / 体积热容 --------
        vol = np.asarray(ex['vol'], dtype=float)
        V = np.asarray(ex['V'], dtype=float)
        phi = np.where(vol > 0, V / np.where(vol > 0, vol, 1.0), 1.0)
        big = phi > 1.0 - 1e-9            # “大孔隙”边界单元：φ=1，体积=孔隙体积
        phi = np.where(big, 1.0, phi)
        vol_bulk = np.where(big, V, vol)
        compr = ex['k'] / np.maximum(V, 1e-300)
        denc = ex['mc'] / np.where(vol > 0, vol, 1.0)
        with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
            spcht = np.where(big, 0.0, denc / np.maximum((1.0 - phi) * self.grain_density, 1e-300))

        # -------- 逐单元渗透率（拟合；face_d1 给出时用 T+H 的距离权重） --------
        fd1 = self.face_d1
        if fd1 is not None and len(fd1) != len(ex['f0']):
            raise ValueError(f'face_d1 长度 {len(fd1)} != 模型面数 {len(ex["f0"])}')
        k_cell, keep_face, fit_err = _fit_element_perm(
            n, ex['f0'], ex['f1'], ex['fperm'], d1=fd1, length=ex['length'])

        # -------- 逐单元介质覆盖（边界材料等；键为 Seepage 单元序号） --------
        thr_w_cell = np.full(n, self.thr_w)
        thr_d_cell = np.full(n, self.thr_d)
        for c, ov in self.cell_media.items():
            if not (0 <= c < n):
                raise ValueError(f'cell_media 单元序号越界: {c}')
            if 'phi' in ov: phi[c] = float(ov['phi'])
            if 'perm' in ov: k_cell[c] = float(ov['perm'])
            if 'compr' in ov: compr[c] = float(ov['compr'])
            if 'spcht' in ov: spcht[c] = float(ov['spcht'])
            if 'thr_w' in ov: thr_w_cell[c] = float(ov['thr_w'])
            if 'thr_d' in ov: thr_d_cell[c] = float(ov['thr_d'])

        # -------- 介质分组（按写入卡片的格式化值分组，保证组内完全一致） --------
        media = []           # list of dict
        media_index = np.zeros(n, dtype=int)
        seen = {}
        for k in range(n):
            i = int(eidx[k])
            key = (_f10(phi[i]), _f10(k_cell[i]), _f10(compr[i]), _f10(spcht[i]),
                   _f10(thr_w_cell[i]), _f10(thr_d_cell[i]),
                   _f10(self.crit_sat), _f10(self.perm_expon))
            idx = seen.get(key)
            if idx is None:
                idx = len(media)
                seen[key] = idx
                media.append(dict(phi=float(phi[i]), perm=float(k_cell[i]),
                                  compr=float(compr[i]), spcht=float(spcht[i]),
                                  thr_w=float(thr_w_cell[i]), thr_d=float(thr_d_cell[i])))
            media_index[k] = idx

        # -------- 逐单元初态（INCON 相态与主变量，元素顺序） --------
        st_name, pvs = self._initial_states(
            ex['p'][eidx], ex['T'][eidx], ex['sat'][:, eidx], ex['xiA'][eidx],
            kinetic, salt)

        # -------- 重力与连接（连接用 Seepage 单元名，与元素顺序无关） --------
        gvec = np.asarray(ex['gravity'], dtype=float)
        gmag = float(np.linalg.norm(gvec))
        faces = np.nonzero(keep_face)[0]
        conn = []
        for fi in faces:
            c0, c1 = int(ex['f0'][fi]), int(ex['f1'][fi])
            L = float(ex['length'][fi])
            if fd1 is None:
                d1 = 0.5 * L; d2 = 0.5 * L
            else:
                d1 = float(np.clip(fd1[fi], 0.0, L)); d2 = L - d1
            if gmag > 0 and L > 0:
                dx = ex['pos'][c1] - ex['pos'][c0]
                beta = float(np.dot(gvec, dx)) / (gmag * L)
                beta = max(-1.0, min(1.0, beta))
            else:
                beta = 0.0
            conn.append((c0, c1, d1, d2, float(ex['area'][fi]), beta))

        # -------- 生成输入卡片 --------
        text = self._build_input(ex, elem_cells, eidx, media, media_index, st_name, pvs,
                                 conn, gmag, phi, vol_bulk)

        # -------- 工作目录与 DLL 副本 --------
        work_dir = self.work_dir
        if work_dir is None:
            work_dir = tempfile.mkdtemp(prefix='tough_hydrate_')
        else:
            os.makedirs(work_dir, exist_ok=True)
            self._clean_stale(work_dir)
        work_dir = os.path.abspath(work_dir)
        input_name = 'TH_INPUT'
        with open(os.path.join(work_dir, input_name), 'w', encoding='latin1', newline='\n') as f:
            f.write(text)
        dll_copy = os.path.join(work_dir, 'th_case.dll')
        shutil.copyfile(self.dll_path, dll_copy)
        th = _ThDLL(dll_copy)
        rc = th.init(work_dir, input_name, self.log_file)
        if rc != 0:
            raise RuntimeError(
                f'th.dll 初始化失败（th_init 返回 {rc}）；详见 {work_dir} 下的日志/输入卡片')
        sizes = th.sizes()
        if sizes['nelem'] != n or sizes['nelem_active'] != len(active):
            th = None
            raise RuntimeError(
                f'T+H 单元数与 Seepage 不一致：Seepage {n}（活动 {len(active)}），'
                f'T+H nelem={sizes["nelem"]} active={sizes["nelem_active"]}'
                f'（输入卡片见 {work_dir}/{input_name}）')
        # 元素序号 -> Seepage 单元序号（按卡片里的单元名 E… 反查）
        names = th.names()
        try:
            cell_of_elem = np.asarray([_parse_elem_name(nm) for nm in names], dtype=int)
        except ValueError as e:
            raise RuntimeError(f'T+H 单元名与卡片不一致（{e}）：{names[:6]}') from None
        if sorted(cell_of_elem.tolist()) != list(range(n)):
            raise RuntimeError(f'T+H 单元名不能与 Seepage 单元一一对应：{names[:8]}')

        self._model = model
        self._th = th
        self._ex = ex
        self._cell_of_elem = cell_of_elem
        self._time0 = float(tfc.get_time(model))
        self._step0 = int(tfc.get_step(model))
        self._n_steps = 0
        self.info = dict(
            work_dir=work_dir, n_cells=int(n), n_conn=len(conn), n_media=len(media),
            perm_fit_max_rel=float(fit_err), gravity=gmag,
            n_boundary_like=int(big.sum()),
            eos=self.eos, inhibitor=bool(salt), kinetic=bool(kinetic),
            n_wells=len(self.wells), n_transient_boundaries=len(self.transient_boundaries),
            n_var=int(sizes['nvar']), n_active=len(active),
            dll=dll_copy, input=os.path.join(work_dir, input_name),
            state_names={name: int(sum(1 for s in st_name if s == name))
                         for name in sorted(set(st_name))},
        )

    @staticmethod
    def _clean_stale(work_dir: str) -> None:
        try:
            names = os.listdir(work_dir)
        except OSError:
            return
        for name in names:
            if any(name == p or name.startswith(p) for p in _STALE_PREFIXES):
                path = os.path.join(work_dir, name)
                if os.path.isfile(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass

    # ------------------------------------------------------------------
    # 初态 -> T+H 相态 + 主变量
    # ------------------------------------------------------------------
    @staticmethod
    def _initial_states(p: np.ndarray, T: np.ndarray, sat: np.ndarray, xiA: np.ndarray,
                        kinetic: bool, salt: bool):
        """按饱和度选择 T+H 相态与主变量（温度 °C；主变量顺序见 ``_PV_LAYOUTS``）。"""
        layout = _PV_LAYOUTS[('kinetic' if kinetic else 'equilibrium', bool(salt))]
        n = len(p)
        names: List[str] = []
        pvs: List[List[float]] = []
        tol = 1e-6
        for i in range(n):
            sg, sa, sh, si = (float(x) for x in sat[:, i])
            Tc = float(T[i]) - 273.15
            if si > tol:
                if sh > tol:
                    name = 'QuP' if sg > tol else 'AIH'
                else:
                    name = 'AIG' if sg > tol else 'AqI'
            elif sh > tol:
                name = 'AGH' if sg > tol else 'AqH'
            elif sg > tol:
                name = 'AqG'
            else:
                name = 'Aqu'
            if name not in layout:
                raise ValueError(f'ToughHydrateOperator: eos={("kinetic" if kinetic else "equilibrium")}'
                                 f'/inhibitor={salt} 不支持初态 {name}')
            val = dict(P=float(p[i]), Pg=float(p[i]), XmA=0.0, YmG=0.0,
                       Sw=sa, Sg=sg, Sh=sh, Si=si, XiA=float(xiA[i]), T=Tc)
            names.append(name)
            pvs.append([val[t] for t in layout[name]])
        return names, pvs

    # ------------------------------------------------------------------
    # 输入卡片
    # ------------------------------------------------------------------
    def _gener_lines(self) -> List[str]:
        """T+H ``GENER`` 记录（COM1 定质量流率 / HEAT 定功率）。"""
        out: List[str] = []
        for j, w in enumerate(self.wells):
            cell = int(w['cell'])
            rate = float(w.get('mass_rate', 0.0) or 0.0)
            heat = float(w.get('heat', 0.0) or 0.0)
            if rate != 0.0:
                name = str(w.get('name') or f'Pro{j + 1:02d}')
                out.append(self._gener_line(cell, name, 'COM1', -rate))
            if heat != 0.0:
                name = str(w.get('heat_name') or f'Het{j + 1:02d}')
                out.append(self._gener_line(cell, name, 'HEAT', heat))
        return out

    @staticmethod
    def _gener_line(cell: int, name: str, kind: str, gx: float) -> str:
        # FORMAT(A5,A5,4I5,5X,A4,A1,3E10.4,A4,6X,3E10.4)：LTAB=1，GX 之后留空
        return (f'{_elem_name(cell):5s}{name[:5]:5s}' + f'{0:5d}{0:5d}{0:5d}{1:5d}'
                + ' ' * 5 + f'{kind:4s}' + ' ' + _f10(gx)).ljust(80)

    def _boundaries_lines(self) -> List[str]:
        """INCON 的 ``>>>BOUNDARIES`` 瞬态边界表（格式同随包 Test_VB）。"""
        tbs = self.transient_boundaries
        L: List[str] = ['>>>BOUNDARIES ']
        L.append(f'&Transient_Boundaries   number_of_defined_boundaries = {len(tbs)},')
        L.append(f'                        num_table_defined_boundaries = {len(tbs)}')
        L.append('                        /')
        for j, spec in enumerate(tbs):
            bno = j + 1
            name = str(spec['name'])
            vary = tuple(spec['vary'])
            rows = spec['table']
            pv_numbers = ','.join('3' if v == 'T' else '1' for v in vary)
            L.append(f'&Transient_Boundary_Definition   boundary_number =  {bno}, ')
            L.append(f"                                 boundary_name   = '{name}', ")
            L.append(f'                                 num_PV_to_read  =  {len(vary)}, ')
            L.append(f'                                 PV_numbers      =  {pv_numbers},')
            L.append("                                 data_form = 'Table'")
            L.append('                                 /')
            L.append("     &Tabular_Data_Definition   read_by_row_or_by_col     = 'row',")
            L.append(f'                                number_of_rows            = {len(rows)},')
            L.append('                                tot_number_of_columns     = 4,')
            if len(vary) == 2:
                L.append('                                RowColNum_to_PrimVarNum   = 3, -1, 0,  1,')
            else:
                L.append('                                RowColNum_to_PrimVarNum   = 3, -1, 0, -1,')
            L.append("                                units_of_Primvar(0) = 'sec', units_of_Primvar(1) = 'Pa', units_of_Primvar(3) = 'C',")
            L.append("                                read_format               = '*'")
            L.append('                                /')
            L.append("    'Table columns: Temperature, dummy, time, Pressure'")
            for (t_s, p_val, T_val) in rows:
                if len(vary) == 2:
                    L.append(f'{T_val:12.5e} {-1.0:12.5e} {t_s:12.5e} {p_val:12.5e}')
                else:
                    L.append(f'{T_val:12.5e} {-1.0:12.5e} {t_s:12.5e} {-1.0:12.5e}')
        return L

    def _build_input(self, ex, elem_cells, eidx, media, media_index, st_name, pvs,
                     conn, gmag, phi, vol_bulk) -> str:
        n = ex['n']
        kinetic = (self.eos == 'kinetic')
        salt = self.inhibitor is not None
        ncom = 2 + (1 if salt else 0) + (1 if kinetic else 0)
        nequ = ncom + 1
        gener_lines = self._gener_lines()
        n_ss = max(2, len(gener_lines))
        tb_tag = {c: 'I' for c in self.inactive_cells}
        tb_tag.update({int(b['cell']): str(b['name'])[:3] for b in self.transient_boundaries})
        pos = ex['pos']
        L: List[str] = []
        L.append(f'zmlx ToughHydrateOperator ... TOUGH+HYDRATE v1.5 ({self.eos}) input')
        # ---------------- MEMORY ----------------
        L.append('MEMORY')
        L.append(_EOS_NAME[self.eos])
        L.append(f'{ncom:4d}{nequ:5d}{4:5d}    .FALSE.        ! NumCom, NumEqu, NumPhases, binary_diffusion')
        L.append(f"'Cartesian'{n:6d}{len(conn) + 2:6d}    5  .FALSE.  .FALSE."
                 .ljust(60) + '! coordinate_system, Max_NumElem, Max_NumConx, ElemNameLength, ...')
        L.append(f'{n_ss:4d}                                   ! MaxNum_SS')
        L.append(f'{len(media):4d}                                   ! MaxNum_Media')
        L.append(".FALSE.  .FALSE.  .FALSE.  'Saturation'")
        L.append(".FALSE.  'Continuous'")
        L.append(".FALSE.  ' '  'Continuous'  0")
        # ---------------- ROCKS ----------------
        L.append('ROCKS' + _REC_SEP)
        for j, md in enumerate(media):
            L.append(f'{_media_name(j):5s}{1:5d}'
                     + _f10(self.grain_density) + _f10(md['phi'])
                     + _f10(md['perm']) * 3
                     + _f10(md['thr_w']) + _f10(md['spcht'])
                     + _f10(0.0) + _f10(0.0))
            L.append(_f10(md['compr']) + _f10(0.0) + _f10(md['thr_d'])
                     + _f10(0.0) + _f10(0.0) + _f10(0.0)
                     + _f10(self.crit_sat) + _f10(self.perm_expon)
                     + _f10(0.0) + _f10(0.0) + _f10(0.0))
        L.append('')
        # ---------------- HYDRATE ----------------
        h = self.hydrate
        L.append(_HYDRATE_HEAD)
        L.append('     1                       ! HCom%NCom')
        L.append(f"'CH4'  {h['hyd_n']:.4e} {h['hyd_frac']:.4e}         ! Name, hydration number, mole fraction in composite hydrate")
        L.append('     1                       ! Number of coefficients in thermal conductivity polynomial')
        L.append(f"  {h['hyd_k']:.4e}                     ! Coefficients in the thermal conductivity polynomial")
        L.append('     1                       ! Number of coefficients in the specific heat polynomial')
        L.append(f"  {h['hyd_cp']:.4e}                     ! Coefficients in the specific heat polynomial")
        if self.hydrate_density == 'ballard':
            L.append('     0                       ! Number of coefficients in density polynomial (Ballard 2002)')
        else:
            L.append('     1                       ! Number of coefficients in density polynomial')
            L.append(f"  {h['hyd_den']:.4e}                     ! Coefficients in the density polynomial")
        if salt:
            inh = self.inhibitor
            c0, c1, c2 = inh['cp']
            L.append(f"{'.TRUE.':7s}{inh['max_tshift']:.4e} {inh['y_at_max_tshift']:.4e} "
                     f"{inh['mw']:.4e} {inh['dens']:.4e} {inh['enthalpy']:.4e} "
                     f"{c0:.4e} {c1:.4e} {c2:.4e} ! inhibitor_present, T_MaxOff, C_MaxOff, MW, Dens, H_InhSol, Cp0..2")
        else:
            L.append('.FALSE.                      ! inhibitor_present,T_MaxOff,C_MaxOff,MW_Inhib,D_Inhib,H_InhSol,DifCo_Inh')
        L.append('2                            ! F_EqOption')
        if kinetic:
            kp = self.kinetic
            L.append("'KINETIC'                    ! Type of dissociation")
            L.append(f"{kp['activation_energy']:.4e} {kp['rate_constant']:.4e} {kp['area_factor']:.4e}"
                     "  ! Activation energy, intrinsic rate constant, area factor")
        else:
            L.append("'EQUILIBRIUM'                ! Type of dissociation")
        # ---------------- START ----------------
        L.extend(_START_LINES)
        # ---------------- PARAM ----------------
        L.append('PARAM' + _REC_SEP)
        mop = ''.join(str(m) for m in self.mop)
        L.append(f'{8:2d}{self.output_option:2d}{self.max_steps:4d}{0:4d}{self.print_frequency:4d}'
                 + mop + _f10(0.0) * 3 + f'{0:5d}{0:5d}')
        L.append(_f10(0.0) + _f10(0.0) + _f10(self.dt_init) + _f10(self.dt_max)
                 + '     ' + '     ' + _f10(gmag) + _f10(self.dt_reducer) + _f10(1.0))
        L.append(_f10(self.rel_crit) + _f10(self.abs_crit) + _f10(0.0) + _f10(1.0)
                 + _f10(1.0) + _f10(1.0e-8) + _f10(1.0)
                 + '  ' + f'{st_name[0]:3s}' + '     ' + _f10(0.0) * 3)
        L.append(''.join(_f20(v) for v in pvs[0]))
        # ---------------- ELEME ----------------
        L.append('ELEME')
        for k in range(n):
            cell = int(elem_cells[k])
            line = (f'{_elem_name(cell):5s}{0:5d}{0:5d}{media_index[k] + 1:5d}'
                    + _f10(vol_bulk[cell]) + _f10(0.0) + _f10(0.0)
                    + _f10(pos[cell, 0]) + _f10(pos[cell, 1]) + _f10(pos[cell, 2]))
            if cell in tb_tag:
                tag = tb_tag[cell]
                line += ' ' + (f'{tag:3s}' if len(tag) == 3 else f'{tag:<3s}')
            L.append(line)
        L.append('')
        # ---------------- CONNE ----------------
        L.append('CONNE')
        for (c0, c1, d1, d2, area, beta) in conn:
            L.append(f'{_elem_name(c0):5s}{_elem_name(c1):5s}'
                     f'{0:5d}{0:5d}{0:5d}{1:5d}'
                     + _f10(d1) + _f10(d2) + _f10(area) + _f10(beta) + _f10(0.0))
        L.append('')
        # ---------------- RPCAP ----------------
        L.append('RPCAP' + _REC_SEP)
        for line in self.rpcap:
            L.append(f'{int(line[0]):5d}{"":5s}' + ''.join(_f10(v) for v in line[1:8]))
        # ---------------- GENER ----------------
        L.append('GENER')
        L.extend(gener_lines)
        L.append('')
        # ---------------- INCON ----------------
        L.append('INCON' + _REC_SEP)
        for k in range(n):
            cell = int(elem_cells[k])
            L.append(f'{_elem_name(cell):5s}{0:5d}{0:5d}' + _f15(phi[cell])
                     + '  ' + f'{st_name[k]:3s}' + ' ' * 36 + _f15(0.0) * 4)
            L.append(''.join(_f20(v) for v in pvs[k]))
        if self.transient_boundaries:
            L.append('')
            L.extend(self._boundaries_lines())
        L.append('<<<  ')
        # ---------------- ENDCY ----------------
        L.append('ENDCY' + _REC_SEP)
        return '\n'.join(L) + '\n'

    # ------------------------------------------------------------------
    # 写回
    # ------------------------------------------------------------------
    def _write_back(self, model: Seepage, st: dict) -> dict:
        """把 T+H 元素状态写回 Seepage；返回并入载体组分的质量 [kg]。"""
        ex = self._ex
        n = ex['n']
        layout = ex['layout']
        kinetic = (self.eos == 'kinetic')
        ce = self._cell_of_elem

        def _sc(a):
            # 元素序（T+H 单元 1..n）-> Seepage 单元序：out[cell_of_elem[k]] = a[k]
            a = np.asarray(a, dtype=float)
            out = np.empty(a.shape[:-1] + (n,), dtype=float)
            out[..., ce] = a[..., :n]
            return out

        p = _sc(st['p'])
        T = _sc(st['t']) + 273.15                # T+H 内部温度 °C -> K
        sat = _sc(st['sat'])
        den = _sc(st['den'])
        mf = _sc(st['massfrac'])                 # (ncomp, nphase, n)
        V = ex['v0'] + ex['k'] * p               # zmlx 线性孔隙律：写回后 cell.pre == p

        an = tfc.as_numpy(model)
        f_g, f_l, f_s = layout['gas_f'], layout['liq_f'], layout['sol_f']

        # 相密度：缺相（饱和度为 0）时 T+H 可能给 0 → 保留原密度
        rho_g0 = np.array(an.fluids(f_g).den)
        rho_l0 = np.array(an.fluids(f_l).den)
        rho_h0 = np.array(an.fluids((f_s, layout['hyd_c'])).den)
        rho_i0 = (np.array(an.fluids((f_s, layout['ice_c'])).den)
                  if layout['ice_c'] is not None else None)
        rho_g = np.where(np.isfinite(den[0]) & (den[0] > 0), den[0], rho_g0)
        rho_a = np.where(np.isfinite(den[1]) & (den[1] > 0), den[1], rho_l0)
        rho_h = np.where(np.isfinite(den[2]) & (den[2] > 0), den[2], rho_h0)
        rho_i = (np.where(np.isfinite(den[3]) & (den[3] > 0), den[3], rho_i0)
                 if rho_i0 is not None else None)

        # 相质量 = rho * s * V_pore（单组分相：全部计入该组分；固相按水合物/冰拆分）
        m_gas = den[0] * sat[0] * V
        m_aq = den[1] * sat[1] * V
        m_hyd = den[2] * sat[2] * V
        m_ice = den[3] * sat[3] * V if rho_i is not None else np.zeros(n)
        lumped = dict(
            vapor_h2o=float(np.sum(m_gas * mf[0, 0])) if np.any(sat[0] > 0) else 0.0,
            dissolved_ch4=float(np.sum(m_aq * mf[1, 1])) if np.any(sat[1] > 0) else 0.0,
        )

        tiny = 1e-100
        # 先写 den、再写 mass（vol = mass/den）
        an.fluids(f_g).den = rho_g
        an.fluids(f_l).den = rho_a
        an.fluids((f_s, layout['hyd_c'])).den = rho_h
        if rho_i is not None:
            an.fluids((f_s, layout['ice_c'])).den = rho_i
        an.fluids((f_g, 0)).mass = np.maximum(m_gas, tiny)
        if layout['inh_c'] is not None:
            # 液相两组分：按 T+H 的液相盐质量分数拆 m_inh/m_h2o；等效水相密度使组分
            # 体积之和 = 液相体积（rho_w = (1-w)/(1/rho_a - w/rho_inh)），写回后体积守恒。
            c_inh = 2 + (1 if kinetic else 0)     # T+H 组分序：H2O, CH4, [HYDRATE], INHIBITOR
            w_inh = np.where(np.isfinite(mf[c_inh, 1]), mf[c_inh, 1], 0.0)
            w_inh = np.clip(w_inh, 0.0, 1.0)
            rho_inh = np.array(an.fluids((f_l, layout['inh_c'])).den)
            rho_inh = np.where(rho_inh > 0, rho_inh, 2165.0)
            with np.errstate(divide='ignore', invalid='ignore'):
                denom = 1.0 / rho_a - w_inh / rho_inh
                rho_w = np.where(denom > 1e-9, (1.0 - w_inh) / np.maximum(denom, 1e-300), rho_a)
            an.fluids((f_l, 0)).den = rho_w
            an.fluids((f_l, 0)).mass = np.maximum(m_aq * (1.0 - w_inh), tiny)
            an.fluids((f_l, layout['inh_c'])).mass = np.maximum(m_aq * w_inh, tiny)
        else:
            an.fluids((f_l, 0)).mass = np.maximum(m_aq, tiny)
        an.fluids((f_s, layout['hyd_c'])).mass = np.maximum(m_hyd, tiny)
        if layout['ice_c'] is not None:
            an.fluids((f_s, layout['ice_c'])).mass = np.maximum(m_ice, tiny)
        # 温度
        kT = model.get_cell_key('temperature')
        an.cells.set(kT, np.asarray(T, dtype=float))
        kft = model.get_flu_key('temperature')
        if kft is not None:
            for fid in range(3):
                try:
                    an.fluids(fid).set(kft, np.asarray(T, dtype=float))
                except Exception:
                    pass
        # 若模型已注册 pre 自定义属性则同步写入
        kpre = model.get_cell_key('pre')
        if kpre is not None:
            an.cells.set(kpre, np.asarray(p, dtype=float))
        return lumped

    # ------------------------------------------------------------------
    # 推进
    # ------------------------------------------------------------------
    def _check_model(self, model: Seepage):
        if not isinstance(model, Seepage):
            raise TypeError(f'ToughHydrateOperator 需要 Seepage 模型，实际 {type(model).__name__}')
        if self._model is None:
            self._attach(model)
        elif self._model is not model:
            raise RuntimeError('该 ToughHydrateOperator 已绑定到另一个 Seepage 模型；请新建算子实例')

    def _apply(self, model: Seepage, status: int, dt: float, t: float, nn: int,
               dt_next: float, maxres: float) -> ToughHydrateResult:
        accepted = status in (0, 1)
        finished = status == 1
        if not accepted:
            return ToughHydrateResult(False, status, 0.0, t, 0, 0, 0.0, False, True, {})
        st = self._th.state()
        lumped = self._write_back(model, st)
        self._n_steps += 1
        tfc.set_time(model, self._time0 + t)
        tfc.set_step(model, self._step0 + self._n_steps)
        tfc.set_dt(model, dt)
        return ToughHydrateResult(True, status, dt, t, 1, nn, dt_next, finished, False, lumped)

    def __call__(self, model: Seepage) -> ToughHydrateResult:
        """推进一个 T+H 接受步并写回 ``model``（见模块 docstring）。"""
        self._check_model(model)
        self._th.set_time_end(0.0)              # 单步模式：不设终止时刻
        status, dt, t, nn, dtn, mr = self._th.step()
        return self._apply(model, status, dt, t, nn, dtn, mr)

    def advance(self, model: Seepage, dt: float) -> ToughHydrateResult:
        """推进到 T+H 时间 ``t + dt``（可能多步；末步精确落在目标时刻）。

        通过 T+H 的 ``SimulationTimeEnd`` 把每步步长夹到剩余时间；到达目标后解除
        限制并把结果合并返回（``dt`` 为累计接受步长，``n_steps``/``n_newton`` 为
        累计值，``status`` 取最后一步的原始状态）。
        """
        if not (dt > 0):
            raise ValueError(f'advance 需要 dt > 0，实际 {dt!r}')
        self._check_model(model)
        t_target = self._th.control()['time'] + float(dt)
        self._th.set_time_end(t_target)
        n_steps = 0; n_newton = 0; dt_sum = 0.0
        last = None
        lumped = {}
        while True:
            status, sdt, t, nn, dtn, mr = self._th.step()
            if status not in (0, 1):
                self._th.set_time_end(0.0)
                return ToughHydrateResult(False, status, dt_sum, t, n_steps, n_newton,
                                          dtn, False, True, lumped)
            st = self._th.state()
            lumped = self._write_back(model, st)
            n_steps += 1; n_newton += nn; dt_sum += sdt
            self._n_steps += 1
            last = (status, sdt, t, nn, dtn, mr)
            if status == 1 and t < t_target - 1e-9:
                # T+H 自身终止（非到达目标时刻）
                break
            if t >= t_target - 1e-9:
                break
            if n_steps > 100000:
                break
        self._th.set_time_end(0.0)
        status, sdt, t, nn, dtn, mr = last
        tfc.set_time(model, self._time0 + t)
        tfc.set_step(model, self._step0 + self._n_steps)
        tfc.set_dt(model, sdt)
        finished = (status == 1)
        return ToughHydrateResult(True, status, dt_sum, t, n_steps, n_newton, dtn,
                                  finished, False, lumped)

    def control(self) -> dict:
        """T+H 控制/诊断标量（未 attach 时抛 RuntimeError）。"""
        if self._th is None:
            raise RuntimeError('ToughHydrateOperator 尚未 attach 到模型')
        return self._th.control()
