"""三维单轴拉压与支座反力。

Created by Codex, 2026-12-21
"""

from zmlx.verifications.fem._patch import verify


def solve(case):
    """对照四面体和六面体在同一轴向面力下的变形、应力、反力与应变能。

    Created by Codex, 2026-12-21
    """
    verify(case, ["c3d4", "c3d8"], 3)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fem_solid", solve))
