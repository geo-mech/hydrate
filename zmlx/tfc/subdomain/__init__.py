"""
子域分解求解：把大模型拆成多个子域（或多个模型），组间顺序、组内并行。

接口速查见 ``subdomain/ReadMe.md``：:func:`create` 组装子域模型（dict）、
:func:`iterate` 推进一步、:func:`split` 按数据冲突分组、:func:`create_virtual_groups`
生成只持有 Cell 引用的虚拟模型。

一种基于子域分解的求解方法

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""


from zmlx.tfc.subdomain._model import create, create_group, is_group, iterate
from zmlx.tfc.subdomain._split import split
from zmlx.tfc.subdomain._virtual_groups import create_virtual_groups
