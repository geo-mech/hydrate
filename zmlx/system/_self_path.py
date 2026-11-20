"""SelfPath 工具（获取调用者文件路径）。

Modified by Claude, 2026-08-12
"""
import os

from zmlx.system._fsys import make_parent


class SelfPath:
    """
    返回基于当前文件的路径。

    用法是把 ``SelfPath(__file__)`` 存成模块级变量（各包 ``__init__.py`` 里常见的
    ``get_path = SelfPath(__file__)``），之后 ``get_path('a.txt')`` 就得到与
    ``__file__`` 同目录的 ``a.txt``。

    Args:
        this_file: 基准文件名（通常是 ``__file__``），构造时取它的绝对目录。

    Modified by DeepSeek, 2026-11-20: 补类说明与 Args（原只有一句）。
    """

    def __init__(self, this_file):
        self.this_dir = os.path.dirname(os.path.abspath(this_file))

    def __call__(self, *args, mkdir: bool = False) -> str:
        """返回相对于本文件所在目录的路径。

        Args:
            *args: 相对路径片段，按 ``os.path.join`` 拼接。
            mkdir: 为 True 时确保**父目录**存在（调用 ``make_parent``），默认 False。

        Returns:
            str: 拼好的路径；拼接结果不是字符串时返回空字符串 ``''``。

        Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
        """
        res = os.path.join(self.this_dir, *args)
        if isinstance(res, str):
            if mkdir:
                make_parent(res)
            return res
        else:
            return ""
