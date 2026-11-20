"""输出路径管理（工作目录的设置与解析）.

本模块管的是「**输出**放在哪」：:func:`set_path` 把工作目录写进环境变量，
:func:`get_path`（别名 ``opath``）再按「环境变量 → 数据目录 → 当前工作目录」的顺序
解析出路径，并把父目录建好。

这里的「环境变量」是 ``app_data.getenv`` 那一套（**先查系统环境变量**，再回落到
缓存目录下的持久化文件），因此可以用命令行 / CI 临时覆盖某个设置。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明与 get_path / set_path 的 Args/Returns/
Raises（根目录解析顺序、返回 None 的条件）。
"""
from zmlx.system import warn
import os


from zmlx.algs.fsys import in_directory, join_paths
from zmlx.exts import app_data, get_dir, contain_chinese, make_parent, make_dirs


def get_path(*args, tag=None, key=None):
    """返回一个用于输出的文件路径（等同于 UI 界面里设置的工作目录）。

    返回的路径 = 根目录 + ``args``。根目录取自 ``key`` 指定的环境变量；``key`` 为
    None 时，环境变量没设置会回落到默认值 —— 若 ``get_dir()/data`` 存在就用它，
    否则用当前工作目录。

    Args:
        *args: 相对于根目录的路径片段；为空时直接返回根目录本身。
        tag: 若给出，要求根目录下存在同名文件（用来防止误写到别的目录），否则警告
            并返回 None。
        key: 环境变量名；为 None 时等价于 ``'current_work_directory'``。

    Returns:
        str | None: 目标路径（父目录已自动创建）。下列情况返回 None（多数会先发一
        条警告）：根目录取不到、根目录或任一 ``args`` 含中文、``tag`` 文件不存在、
        或目标落在 ``get_dir()/zmlx`` 之内（按代码注释，这是为了避免把输出写进代码
        目录；注意 ``get_dir()`` 是 ``zmlx.exts`` 包所在目录，所以实际比的是
        ``zmlx/exts/zmlx``）。

    Notes:
        ``get_dir()`` 是 ``zmlx.exts`` 包所在目录（**不是** ``zmlx`` 包目录），所以
        上面说的「``data`` 文件夹」与「脚本目录」都以它为基准。
        失败不抛异常，只警告并返回 None，调用方可以继续执行。
        ``opath`` 是本函数的别名。

    Since 24-5-20

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（根目录解析顺序、返回 None
    的全部条件、get_dir 的实际含义）。
    """

    if key is None:
        # 当data文件夹存在的时候，则会优先使用 (有的时候，可能没有创建环境变量的权限)
        data_folder = os.path.join(get_dir(), 'data')
        if not os.path.isdir(data_folder):
            data_folder = os.getcwd()
        key = 'current_work_directory'
        # 读取环境变量
        root = app_data.getenv(key, encoding='utf-8', default=data_folder)
    else:
        # 读取环境变量
        root = app_data.getenv(key, encoding='utf-8')

    if root is None:
        # warn(f'The root is None. (key={key})')
        return None

    if contain_chinese(root):
        warn(f'The root contains Chinese. key={key}, root = {root}')
        return None

    # 检查根目录是否存在需要的tag
    if tag is not None:
        f_name = os.path.join(root, tag)
        if not os.path.isfile(f_name):
            warn(f'The required tag file not exists: {f_name}')
            return None

    # 找到所需要的路径
    if len(args) > 0:
        for arg in args:
            if contain_chinese(arg):
                warn(f'String contains Chinese. args = {args}')
                return None
        path = join_paths(root, *args)
    else:
        path = root

    # 因为是输出目录，因此创建必要的文件夹.
    if not in_directory(path, os.path.join(get_dir(), 'zmlx')):  # 确保不在脚本目录内输出.
        return make_parent(path)
    return None


# 别名
opath = get_path


def set_path(folder=None, tag=None, key=None):
    """设置输出目录（等同于 UI 界面里设置的工作目录）。

    Args:
        folder: 目录路径；为 None 时只发一条警告并返回。它会被转成**绝对路径**；
            含中文时直接断言失败。
        tag: 若给出，会在目录下创建同名标记文件；为保证不覆盖已有数据，要求该目录
            **为空**或标记文件已存在。
        key: 环境变量名；为 None 时等价于 ``'current_work_directory'``。

    Returns:
        None

    Raises:
        AssertionError: ``folder`` 含中文、``tag`` 不是字符串，或目录非空且没有该
            标记文件。

    Notes:
        ``folder`` 不存在时会先尝试创建；目录存在时才真正写环境变量，随后打印一行
        成功提示。
        ⚠️ 这里写的是**持久化文件**（新进程仍然有效）：若系统环境变量里已有同名
        键，:func:`get_path` 会优先用到系统的那一份（见 ``app_data.getenv``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises/Notes（实际写入的是
    持久化文件、可能被系统环境变量掩盖）。
    """
    if folder is None:
        warn('The given folder is None')
        return

    # 转化为绝对路径，这很重要
    folder = os.path.abspath(folder)

    assert not contain_chinese(
        folder), f'Error: folder contains Chinese. folder = {folder}'

    # 尝试创建目录
    if not os.path.isdir(folder):
        make_dirs(folder)

    if os.path.isdir(folder):  # 只有目录存在的时候才执行
        if tag is not None:
            # 当给定tag的时候，需要确保这个目录是一个空目录，
            # 或者此tag已经存在，防止数据被覆盖
            assert isinstance(tag, str), 'The tag should be string'
            f_name = os.path.join(folder, tag)
            if not os.path.exists(f_name):
                assert len(os.listdir(folder)) == 0, 'The folder is NOT empty'
                with open(f_name, 'w') as file:
                    # 写入文件
                    file.write('tag')

        if key is None:
            key = 'current_work_directory'

        # 修改工作目录
        app_data.setenv(
            key,
            folder,  # 这里，写入绝对路径
            encoding='utf-8')

        # 显示消息
        print(f'Succeed set data path (key = {key}) to: "{folder}" ')


if __name__ == '__main__':
    print(get_path())
    print(get_path('x'))
    print(get_path('y', key='Test'))
