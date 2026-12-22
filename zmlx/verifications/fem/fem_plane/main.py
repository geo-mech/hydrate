"""平面拉压与泊松效应。

Created by Codex, 2026-12-21
"""

from zmlx.verifications.fem._elements import PLANAR
from zmlx.verifications.fem._patch import verify


def solve(case):
    """对照平面应力和应变的八种单元在同一轴向面力下的变形、应力、反力与应变能。

    Created by Codex, 2026-12-21
    """
    verify(case, PLANAR, 2)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fem_plane", solve))
