"""低压下（1 kPa 量级，水的三相点附近）水的液-固相变反应.

相平衡数据来自同目录的 ``p2t_h2o_liq_sol.txt``（第 0 列压力，单位 Pa；
第 1 列温度，单位 K），由 :func:`create` 读入后交给
:func:`zmlx.reactions.freeze.create`（平衡态相变）。

反应类型与符号：**相变（液态水 ⇌ 冰）**，**可逆**；``heat=336000`` J/kg 是**吸收**
的热量（沿"冰 → 液"方向，即融化），经 freeze → melt → endothermic 取负后成为内核的
``dheat``（< 0）。

**实现说明**：只是一条通用 ``reaction_ty``——
``p2t`` = 数据文件的 ``(vp, vt)``、``components`` 两项、``t2q``、``dheat``、
``t0 = 273.15``。**这张低压液-固相平衡表与冰水相变内核无对应实现**
（``update_ice`` 导出中被注释掉）。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

参考文献：Phase equilibria in the system CO2-H2O I: New equilibrium relations at
low temperatures.

Modified by DeepSeek, 2026-11-20: 补模块说明（数据文件与内部实现）。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 液-固相平衡表只在 Python 侧，
    内核里仅是一条 ``reaction_ty``，且没有冰相变实现；并补模块级参数单位约定。

⚠️ 已知数据缺陷（2026-12-22 审计，待权威数据修复）：
    ``p2t_h2o_liq_sol.txt`` 三相点（273.16 K / 611.657 Pa）以下的 27 行与
    冰–汽饱和支重合，不能当作液–固平衡曲线使用（例如 100 Pa 会给出
    “熔化温度” 253.79 K）。随包原始附件也不含可核验的冰–液支；不得凭空
    拟合补表。使用该函数时请限制到三相点以上，或先替换为权威熔化曲线。
"""
import os

from zmlx.io.load_col import load_col as loadcol
from zmlx.reactions.freeze import create as create_freeze


def create(liq, sol, fa_t, fa_c, t2q=None):
    """
    创建低气压（1 kPa 量级，水的三相点附近）下「液态水 ⇌ 冰」的相变反应。

    Args:
        liq: 液态水的组分 ID（高温相）。
        sol: 冰的组分 ID（低温相）。
        fa_t (int): 温度属性 ID（本函数**必给**，无默认值）。
        fa_c (int): 比热属性 ID（本函数**必给**，无默认值）。
        t2q (tuple, optional): ``(t, q)`` 自定义速率曲线；不给时用默认的
            平衡态速率（``rate=1.0``，约 1 s⁻¹ 每 K 偏移）。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 相平衡曲线读自同目录 ``p2t_h2o_liq_sol.txt``（压力 Pa、温度 K）；
        * 参考温度 273.15 K、潜热 336000 J/kg；
        * 内部走 :func:`zmlx.reactions.freeze.create`：``liq → sol`` 为凝固方向，
          逆过程为融化；
        * 数据文件是在**调用本函数时**才读的（用 ``__file__`` 定位，与当前工作目录
          无关；导入模块本身不读文件）；
        * 落到内核是一条 ``reaction_ty``：``p2t`` = 文件里的 ``(vp, vt)``、
          ``dheat = −336000``、``t0 = 273.15``、``t2q`` 见上一节。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（数据文件、单位与内部实现）。

    Modified by DeepSeek, 2026-11-20: 补「何时读文件」与内核侧字段（p2t/dheat/t0）。
    """
    fname = os.path.join(os.path.dirname(__file__), 'p2t_h2o_liq_sol.txt')
    vp = loadcol(fname, 0)
    vt = loadcol(fname, 1)
    return create_freeze(
        flu=liq, sol=sol,
        vp=vp, vt=vt,
        temp=273.15, heat=336000.0,
        fa_t=fa_t, fa_c=fa_c,
        t2q=t2q)


if __name__ == '__main__':
    print(create(0, 1, 0, 1))
