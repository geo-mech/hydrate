"""用独立自由度和线性弹簧直接构造 DynSys，避开有限元组装。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.exts import DynSys


def create(mass, x, v, load, springs=()):
    """逐项叠加内力，保留并联弹簧产生的重复系数。

    Created by Codex, 2026-12-21
    """
    model = DynSys()
    model.size = len(mass)
    for i, m in enumerate(mass):
        model.set_mass(i, m)
        model.set_pos(i, x[i])
        model.set_vel(i, v[i])
        model.get_p2f(i).c = load[i]
    for i, j, k in springs:
        model.get_p2f(i).add(i, -k).add(j, k)
        model.get_p2f(j).add(j, -k).add(i, k)
    return model


def state(model):
    """读取位置、速度和实际受力，不依赖 iterate 返回码。

    Created by Codex, 2026-12-21
    """
    values = np.array([[model.get_pos(i), model.get_vel(i), model.get_lexpr_value(model.get_p2f(i))]
                       for i in range(model.size)])
    if not np.isfinite(values).all():
        raise ValueError("DynSys 状态含有非有限值")
    return values.T
