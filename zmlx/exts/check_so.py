"""
尝试加载内核库文件（排查加载失败时用）。

Modified by Claude, 2026-08-12
"""

import ctypes
import os

# so 文件路径（推荐用绝对路径）
so_path = os.path.join(os.path.dirname(__file__), "zml.so")

# 加载内核库
dll = ctypes.CDLL(so_path)

dll.get_version.restype = ctypes.c_int
print(dll.get_version())
