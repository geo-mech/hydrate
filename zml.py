"""已弃用的旧入口名 ``zml``（2027-5-25 删除）—— 请改用 ``import zmlx``。

本文件只是兼容层：``import zml`` 仍然能拿到 ``zmlx`` 的全部名字。
"""
import sys

from zmlx.system import warn

warn(
    'zml will be removed after 2027-5-25, please use zmlx instead',
    DeprecationWarning,
    stacklevel=2,
)

from zmlx import *  # noqa: F401,F403,E402  # 兼容：`import zml` 拿到 zmlx 的全部名字
from zmlx import main

if __name__ == "__main__":
    main(sys.argv)
