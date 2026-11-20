"""搜索路径管理（增删查改搜索路径列表）.

Modified by Claude, 2026-08-12
"""

import os


def get_paths():
    """返回当前保存的搜索路径列表。

    从环境变量 ``path`` 按行读取，只保留确实存在的目录。⚠️ 这个 ``path`` 是**本软件
    自己的**搜索路径列表（``env/path`` 文件），与系统 ``PATH`` 无关，因此显式传
    ``use_environ=False``（Windows 查环境变量不区分大小写，否则会读到整个系统 PATH）。

    Returns:
        list[str]: 有效目录列表；读不到或出错时返回空列表。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与 ``use_environ=False`` 的原因
    （原只有一句）。
    """
    try:
        from zmlx.exts import app_data
        paths = []
        # ⚠️ use_environ=False：``path`` 是本软件自己的搜索路径列表（env/path
        #    文件），与系统的 ``PATH`` 无关；Windows 查环境变量不区分大小写，
        #    不排除的话会读到整个系统 PATH。
        for line in app_data.getenv(key='path', default='',
                                    use_environ=False).splitlines():
            line = line.strip()
            if os.path.isdir(line):
                paths.append(line)
        return paths
    except Exception:
        return []


def add_path(paths, path):
    """把一个路径追加到搜索路径列表（就地修改，先去重）。

    Args:
        paths: 已有的搜索路径列表（会被就地 ``append``）。
        path: 要添加的路径。

    Returns:
        None

    Notes:
        用 ``os.path.samefile`` 判断是否已存在，因此 ``path`` 必须是**真实存在**的
        路径，否则会抛 ``FileNotFoundError``。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    for existed in paths:
        if os.path.samefile(existed, path):
            return
    paths.append(path)


def save_paths(paths):
    """把搜索路径列表写回环境变量 ``path``（一行一个，持久化）。

    Args:
        paths: 目录列表。

    Returns:
        None

    Notes:
        写入异常被静默忽略。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（原只有一句）。
    """
    try:
        from zmlx.exts import app_data
        app_data.setenv('path', '\n'.join(paths))
    except Exception:
        pass


def choose_path():
    """弹出对话框让用户选择一个目录，并追加到搜索路径。

    Returns:
        None

    Notes:
        没有 GUI 时直接返回；选中目录后依次调用 :func:`get_paths` /
        :func:`add_path` / :func:`save_paths` 持久化，并提示「下次启动软件时生效」。

    Modified by DeepSeek, 2026-11-20: 补 Returns/Notes（原只有一句）。
    """
    from zmlx.ui import gui
    if not gui.exists():
        return
    folder = gui.get_existing_directory('请选择文件夹', os.getcwd())
    if len(folder) > 0 and os.path.isdir(folder):
        try:
            paths = get_paths()
            add_path(paths, folder)
            save_paths(paths)
            gui.information('成功',
                            f'成功添加了搜索路径: \n<{folder}> \n\n下次启动软件时生效!')
        except Exception as e:
            print(e)
