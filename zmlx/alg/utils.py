"""已弃用的模块，请改用 zmlx.alg.base.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.alg.base import (
    clamp,
    divide_list,
    fsize2str,
    is_sorted,
    join_cols,
    join_rows,
    less,
    linspace,
    make_index,
    mass2str,
    mean,
    rand_dir3,
    time2str,
    year_to_seconds,
)
from zmlx.system import warn

__all__ = [
    "clamp",
    "divide_list",
    "fsize2str",
    "is_sorted",
    "join_cols",
    "join_rows",
    "less",
    "linspace",
    "make_index",
    "mass2str",
    "mean",
    "rand_dir3",
    "time2str",
    "warn",
    "year_to_seconds",
]

_ = [year_to_seconds]


warn(f'The module {__name__} will be removed after 2026-5-17',
              DeprecationWarning, stacklevel=2)
