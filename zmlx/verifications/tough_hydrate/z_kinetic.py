"""兼容层：T+H 动力学算子已迁入 :mod:`zmlx.operators.hydrate_kinetic`。

本目录的 ``run_kinetic.py`` / ``run_wells.py`` / ``test_verification.py`` 继续使用
旧名（``THKineticOperator`` / ``KineticResult`` / ``MG`` 与各辅助函数）；
新代码请直接::

    from zmlx.operators.hydrate_kinetic import HydrateKineticOperator

操作契约（公式、参数单位、读写字段、失败语义、验证与已知限制）见
``zmlx/operators/hydrate_kinetic.py`` 的模块 docstring。

Created by DeepSeek, 2026-12-26（2026-12-26 晚迁入 zmlx.operators 后改为转发层）
"""
from zmlx.operators.hydrate_kinetic import (
    MG,
    HydrateKineticOperator,
    HydrateKineticResult,
    disable_builtin_reaction,
    pe_vec,
    pr_z_phi,
    psat_vec,
    salt_shift_mass,
)

# 旧名字别名（外部验证脚本沿用）
THKineticOperator = HydrateKineticOperator
KineticResult = HydrateKineticResult

__all__ = [
    'MG',
    'HydrateKineticOperator',
    'HydrateKineticResult',
    'THKineticOperator',
    'KineticResult',
    'disable_builtin_reaction',
    'pe_vec',
    'salt_shift_mass',
    'psat_vec',
    'pr_z_phi',
]
