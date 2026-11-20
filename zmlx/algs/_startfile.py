"""跨平台文件打开（替代 os.startfile）.

Modified by Claude, 2026-08-12
"""

import os
import subprocess


def startfile(path):
    """用系统默认程序打开文件（替代只在 Windows 可用的 ``os.startfile``）。

    Args:
        path: 文件路径。

    Returns:
        None

    Notes:
        - Windows：``os.startfile``；
        - Linux：``xdg-open``，macOS：``open``，两者都以 ``check=True`` 调用，命令
          失败时抛 ``CalledProcessError``（命令不存在则抛 ``FileNotFoundError``）；
        - 其它平台什么都不做（静默返回）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（原只有「打开文件」一句）。
    """
    from zmlx.exts import in_linux, in_windows, in_macos
    if in_windows():
        os.startfile(path)
    elif in_linux():
        subprocess.run(['xdg-open', path], check=True)
    elif in_macos():
        subprocess.run(['open', path], check=True)


def test():
    from zmlx.io.path import opath
    startfile(opath())


if __name__ == '__main__':
    test()
