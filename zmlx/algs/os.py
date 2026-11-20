"""操作系统级别的工具函数（文件删除监控、桌面路径获取等）.

Modified by Claude, 2026-08-12
"""

import math
import os
import time
import timeit


def sample_delete(folder, ratio_keep=None, count_keep=None):
    """
    对给定的文件夹进行抽样删除，删除的数量由ratio_keep和count_keep指定
    Args:
        folder: 需要进行抽样删除的文件夹
        ratio_keep: 保留的比例，0<ratio_keep<=1
        count_keep: 保留的数量，count_keep>0

    Returns:
        None
    """
    from zmlx.ui import gui
    gui.command()
    if ratio_keep is None and count_keep is None:
        return
    files = []
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            sample_delete(folder=path, ratio_keep=ratio_keep,
                          count_keep=count_keep)
            continue
        if not os.path.isfile(path):
            continue
        if not os.path.splitext(name)[0].isdigit():
            continue
        else:
            files.append(path)
    if len(files) < 10:
        return
    if ratio_keep is None:
        ratio_keep = 1
    else:
        assert 0 < ratio_keep <= 1
    if count_keep is not None:
        assert count_keep > 0
        ratio_keep = min(ratio_keep, count_keep / len(files))
    n_del = math.floor(len(files) * (1 - ratio_keep))
    if n_del > 5:
        count = 0
        for i in range(n_del):
            assert n_del > 0
            idx = round(i * len(files) / n_del)
            if idx < len(files):
                try:
                    path = files[idx]
                    if os.path.isfile(path):
                        os.remove(files[idx])
                        count += 1
                except Exception:
                    pass
        print(f'Succeed delete {count} Files in Folder {folder}')


def get_new_files(folder, mt: float = 0.0):
    """在给定的文件夹内，查找修改时间不早于给定时间的文件。

    Args:
        folder: 文件夹的路径；不存在或不是目录时返回空列表。
        mt: 时间阈值（``time.time()`` 语义的秒数），默认 0 表示查找所有文件。

    Returns:
        list[str]: 匹配文件的完整路径；会**递归**遍历子目录，``mtime >= mt`` 即算
        命中（等于阈值也包含）。

    Modified by DeepSeek, 2026-11-20: 修正错字（「晚间」→「文件」），补 Args/Returns
    （递归、mtime >= mt、目录不存在返回空列表）。
    """
    if not os.path.isdir(folder):
        return []
    files = []
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            files.extend(get_new_files(folder=path, mt=mt))
            continue
        if os.path.isfile(path):
            if os.path.getmtime(path) >= mt:
                files.append(path)
            continue
    return files


def monitor_files(folder, func, ratio: float = 0.1):
    """持续监控一个文件夹，发现新文件时调用给定的函数。

    Args:
        folder: 文件夹的路径；不存在时直接返回。只把 ``mtime >= t1`` 的文件交给
            ``func``，``t1`` 初始为进入函数的时间、每次扫描后更新为当前时间。
        func: 回调，签名 ``func(files)``，``files`` 是本次新文件的路径列表；为 None
            时直接返回。
        ratio: 控制忙闲比例：只有 ``busy_t <= idle_t * ratio`` 时才去扫描，因此它
            是「忙时间相对闲时间」的上限，不是严格的百分比。默认 0.1。

    Returns:
        None

    Notes:
        死循环，**不会自行退出**；每轮都调 ``gui.break_point()``，所以在 GUI 里可以
        用暂停/停止按钮结束。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（死循环、ratio 的实际
    语义、回调签名）。
    """
    from zmlx.ui import gui
    if not os.path.isdir(folder):
        return
    if func is None:
        return

    idle_t = 0
    busy_t = 0
    t1 = time.time()
    while True:
        gui.break_point()
        if busy_t > idle_t * ratio:
            t_beg = timeit.default_timer()
            time.sleep(0.1)
            idle_t += (timeit.default_timer() - t_beg)
            continue
        else:
            t_beg = timeit.default_timer()
            files = get_new_files(folder, t1)
            t1 = time.time()
            time.sleep(0.1)
            if len(files) > 0:
                func(files)
            busy_t += (timeit.default_timer() - t_beg)


def get_desktop_path(*args):
    """获取桌面路径，并把给定的相对路径拼到桌面路径后面。

    查找顺序：``~/Desktop`` → ``~/桌面`` →（仅 Windows）注册表
    ``HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Shell Folders``
    的 ``Desktop`` 值。

    Args:
        *args: 相对于桌面的路径片段（按 ``os.path.join`` 拼接）。

    Returns:
        str | None: ``<桌面>/<args...>``；Windows 上注册表分支因 ``winreg`` 导入失败
        而不可用时返回 None。

    Raises:
        FileNotFoundError: 非 Windows 系统且主目录下找不到 ``Desktop`` / ``桌面``。
        其它注册表异常（非 ImportError）也不会被捕获。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises 与查找顺序，并去掉原
    文档里对 ``*args`` 的重复描述。
    """
    # 获取用户主目录
    home_dir = os.path.expanduser("~")
    # 根据不同系统生成可能的桌面路径
    possible_desktop_names = ["Desktop", "桌面"]  # 兼容中英文系统
    for name in possible_desktop_names:
        desktop_path = os.path.join(home_dir, name)
        if os.path.exists(desktop_path):
            return os.path.join(desktop_path, *args)
    # 如果未找到，尝试通过注册表获取（仅Windows）
    if os.name == "nt":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
            )
            desktop_path = winreg.QueryValueEx(key, "Desktop")[0]
            return os.path.join(desktop_path, *args)
        except ImportError:
            return None
    raise FileNotFoundError("无法找到桌面路径")


def get_desktop():
    """
    返回本机Desktop文件夹的路径
    Returns:
        str: Desktop文件夹的路径
    """
    return get_desktop_path()


if __name__ == '__main__':
    print(get_desktop())
