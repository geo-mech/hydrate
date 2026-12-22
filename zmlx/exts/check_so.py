"""
尝试加载内核库文件（排查加载失败时用）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-12-22: 用 main() 包住加载逻辑并按平台选择
    zml.dll / zml.so，import 本诊断模块不再触发 CDLL 加载或抛 WinError 193。
"""

import ctypes
import os
import sys


def main():
    """加载当前平台的 zml 内核库并打印 get_version() 返回值."""
    # 库文件路径（推荐用绝对路径）
    filename = 'zml.dll' if sys.platform.startswith('win') else 'zml.so'
    so_path = os.path.join(os.path.dirname(__file__), filename)

    # 加载内核库
    dll = ctypes.CDLL(so_path)

    dll.get_version.restype = ctypes.c_int
    print(dll.get_version())


if __name__ == '__main__':
    main()
