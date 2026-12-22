"""
在桌面上创建界面启动的快捷方式

Modified by Claude, 2026-08-12
"""
import os.path
import sys
from os.path import abspath, dirname

this_dir: str = abspath(__file__)
sys.path.append(dirname(dirname(dirname(this_dir))))

if __name__ == '__main__':
    from zmlx.algs.sys import create_ui_lnk_on_desktop
    from zmlx import get_path

    icon = get_path("..", "tools", "app.ico")
    if not os.path.isfile(icon):
        icon = None
    create_ui_lnk_on_desktop(icon=icon)
