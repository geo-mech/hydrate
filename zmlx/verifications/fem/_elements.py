"""构造二维和三维单元，定义可独立积分的体积及采样位置。

Created by Codex, 2026-12-21
"""

from importlib import import_module

import numpy as np

E, NU = 1e9, 0.25
PLANAR = [f"planar_{mode}_{shape}" for mode in ("stress", "strain")
          for shape in ("cst", "t6", "quad4", "quad8")]
NAMES = PLANAR + ["c3d4", "c3d8"]


def element(name):
    """加载被测单元的刚度、应变和应力实现。

    Created by Codex, 2026-12-21
    """
    return import_module("zmlx.fem.elements." + name)


def geometry(name, skew):
    """以保体积剪切变换生成斜单元，返回节点、单位厚度下体积和额外采样位置。

    Created by Codex, 2026-12-21
    """
    nodes = np.array([[0., 0.], [2., 0.], [2. + skew, 1.], [skew, 1.]])
    if name.startswith("c3d"):
        bottom = np.column_stack([nodes, np.zeros(4)])
        points = np.vstack([bottom, bottom + [0.4 * skew, -0.6 * skew, 1.]])
        if name == "c3d4":
            return points[[0, 1, 3, 4]], 1 / 3, [()]
        return points, 2., [(), (0.5, -0.25, 0.4), (-0.4, 0.3, -0.6)]
    triangle = name.endswith(("cst", "t6"))
    if triangle:
        nodes = nodes[[0, 1, 3]]
    if name.endswith(("quad8", "t6")):
        nodes = np.vstack([nodes, (nodes + np.roll(nodes, -1, axis=0)) / 2])
    if triangle:
        return nodes, 1., [()] if name.endswith("cst") else [(), (0.2, 0.3, 0.5), (0.6, 0.3, 0.1)]
    return nodes, 2., [(), (0.5, -0.25), (-0.4, 0.3)]
