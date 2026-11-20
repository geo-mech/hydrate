"""IO 基础模块（文件追加、文本读写、TaskFolder 等核心函数）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from zmlx.system import warn
import os
import sys
from io import StringIO


from zmlx.exts import make_dirs, make_parent, np


def load_txt(*args, **kwargs):
    """把文本文件读取到 **list**（不是 numpy 数组）。

    Args:
        *args: 透传给 ``numpy.loadtxt`` 的位置参数（通常第一个是文件名或文件对象）。
        **kwargs: 透传给 ``numpy.loadtxt``（如 ``dtype``、``usecols``、``delimiter``）。

    Returns:
        list: 二维数据是嵌套 list，一维数据是普通 list。

    Notes:
        与 ``numpy.loadtxt`` 的唯一区别就是返回类型（内部做了 ``.tolist()``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return np.loadtxt(*args, **kwargs).tolist()


def load_col(fname=None, index=0, dtype=float, text=None):
    """从数据文件（或直接给的文本）中读取一列数据。

    Args:
        fname: 文件路径；``text`` 给出时忽略。
        index: 列序号（从 0 开始），默认 0。
        dtype: 数据类型，默认 ``float``。
        text: 直接给文本内容（内部用 ``io.StringIO`` 包装成文件对象）。

    Returns:
        list: 该列数据的 list（内部调用 :func:`load_txt`）。

    Raises:
        AssertionError: ``text`` 与 ``fname`` 都为 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises。
    """
    if text is not None:
        fname = StringIO(text)
    assert fname is not None
    return load_txt(fname, dtype=dtype, usecols=index)


def append_file(filename, text, encoding=None):
    """
    在给定文件的末尾附加文本
    Args:
        filename: 文件名（当为None的时候则不执行操作）
        text: 要附加的文本或者其它可以通过file来write的数据
        encoding: 编码格式
    return:
        None
    """
    try:
        if filename is not None:
            with open(make_parent(filename), 'a', encoding=encoding) as file:
                file.write(text)
    except Exception as err:
        warn(
            f'meet exception in append_file. filename={filename}. error={err}')


def get_text_back(filename, max_length=None):
    """读取文本文件的全部内容，或只读取末尾 ``max_length`` 个字符。

    Args:
        filename: 文件路径（按 UTF-8 读，解码错误忽略）。
        max_length: 需要的末尾字符数；为 None 时返回整个文件。

    Returns:
        str | None: 文件内容；读取失败时把错误打印到 stderr 并返回 None。

    Notes:
        ``max_length`` 分支用 ``seek(0, 2)`` 定位文件末尾再回退，因此读大文件的
        末尾时不必把全文都建出来。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    try:
        # 添加errors参数处理解码问题
        with open(filename, 'r', encoding='utf-8', errors='ignore') as file:
            if max_length is None:
                return file.read()

            file.seek(0, 2)
            file_size = file.tell()
            start_pos = max(0, file_size - max_length)
            file.seek(start_pos)
            return file.read()[-max_length:]

    except Exception as e:
        print(f"Error reading file: {str(e)}", file=sys.stderr)
        return None


class TaskFolder:
    """当前任务的输出文件夹（自动在数据目录下建好并打时间标签）。

    构造时依次做三件事：用 :func:`zmlx.io.path.get_path` 解析目录、用 ``make_dirs``
    创建它、再用 :func:`zmlx.algs.fsys.print_tag` 写入时间标签。

    Args:
        *names: 相对于数据目录的路径片段（透传给 :func:`get_path`）。
        **kwargs: 透传给 :func:`get_path`（如 ``key`` / ``tag``）。

    Modified by DeepSeek, 2026-11-20: 补类说明与 Args。
    """

    def __init__(self, *names, **kwargs):
        from zmlx.io.path import get_path
        from zmlx.algs.fsys import print_tag
        # 找到数据目录
        self.folder = get_path(*names, **kwargs)

        # 创建目录
        if not os.path.isdir(self.folder):
            make_dirs(self.folder)

        # 创建时间标签
        print_tag(self.folder)

    def __call__(self, *args):
        """返回目录内的文件路径，并确保上一级目录存在。

        Args:
            *args: 相对路径片段；为空时返回任务目录本身。

        Returns:
            str: 拼好的路径（父目录已创建）。

        Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
        """
        from zmlx.algs.fsys import join_paths
        if len(args) > 0:
            return make_parent(join_paths(self.folder, *args))
        else:
            return self.folder
