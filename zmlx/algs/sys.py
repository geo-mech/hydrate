"""处理系统相关的操作（子进程、包安装、路径、网络信息等）。

后续修改的时候需要保证：**此模块不依赖任何第三方模块，也不依赖 zml 内核**（顶层只
导入标准库与 :mod:`zmlx.system`）。

本模块还顺带把 :func:`zmlx.system.warn` / :func:`zmlx.system.deprecated` /
:func:`zmlx.system.first_execute` 转发出去（见 ``_keep``）—— 历史上很多模块是
``import zmlx.algs.sys as warnings`` 之后调 ``warnings.warn`` 的。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明；修正 import_module 的 Returns（原写
None，实际返回模块/属性）；补 get_desktop_path / get_pythonw_path / get_ipinfo /
get_city / add_pth_file / create_deprecated / get_deprecated 的文档。
"""
import importlib
import os
import shutil
import subprocess
import sys
import time
import timeit

from zmlx.system import deprecated, first_execute, warn

_keep = [warn, deprecated, first_execute]


def log_deprecated(name):
    """
    记录一个弃用模块的使用
    Args:
        name: 弃用模块或者函数的名字

    Returns:
        None
    """
    from zmlx.exts import log
    log(f'The deprecated used: {name}', tag=f'{name}.deprecated_used')


def type_assert(o, dtype):
    """
    类型断言

    断言给定的数据o是给定的类型dtype. 相对于assert isinstance，使用这个函数，可以显示错误。
    但是，使用此函数，PyCharm无法识别o的类型，从而无法给出类型提示.
    """
    warn('type_assert function will be removed after 2026-4-15',
                  DeprecationWarning,
                  stacklevel=2)
    assert isinstance(o, dtype), (f'type assert failed: {dtype} required, '
                                  f'but {type(o)} with value = {o} is given')


def timing_show(key, func, *args, **kwargs):
    """
    执行函数，并且显示执行的耗时. 主要用于模型初始化过程中，显示那些耗时的操作

    Args:
        key: 操作的名字
        func: 操作的函数
        *args: 操作的参数
        **kwargs: 操作的参数
    Returns:
        操作的结果
    """
    print(f'{key} ... ', end='')
    t_beg = timeit.default_timer()
    res = func(*args, **kwargs)
    t_end = timeit.default_timer()
    print(' succeed. time used = %.2f s' % (t_end - t_beg))
    return res


def sbatch(*args, c=1, t=None, p='G1Part_sce', job=None):
    """
    在北京超算上面创建一个任务. 其中:
        args: 跟在python后面的参数.
        c: 调用的核心的数量
        t: 休眠时间(当启动多个的时候，加上休眠，确保多个任务不要同时启动)
    """
    if len(args) == 0:
        return
    text = f"""#!/bin/bash
#SBATCH  -n 1
#SBATCH  -c {c}
srun     -n 1  -c {c}  python3 """
    for arg in args:
        text = text + f' {arg}'
    if job is None:
        job = 'jb'
    name = None
    for i in range(100000):
        x = f'{job}{i}.sh'
        if not os.path.exists(x):
            name = x
            break
    assert name is not None
    with open(name, 'w') as file:
        file.write(text)
        file.write('\n')
        file.flush()
    os.system(f"sbatch -p {p} {name}")
    print(f'task submitted: {args}')
    if t is not None:
        time.sleep(t)


def py2pyc(ipath: str, opath: str):
    """
    构建py文件(对于非py文件，则简单复制).

    Args:
        ipath: 输入的路径
        opath: 输出的路径

    Returns:
        None
    """

    if os.path.isfile(ipath):  # 对于Python文件，执行构建操作;
        assert ipath.endswith('.py') and opath.endswith('.pyc')
        try:
            import py_compile
            folder = os.path.dirname(opath)
            if not os.path.isdir(folder):
                os.makedirs(folder, exist_ok=True)
            py_compile.compile(ipath, cfile=opath)
            print(f"Succeed: {ipath} -> {opath}")
        except Exception as e:
            print(f"Failed: {ipath}. {e}", file=sys.stderr)

    elif os.path.isdir(ipath):  # 对于目录，则遍历执行
        for name in os.listdir(ipath):
            path = os.path.join(ipath, name)
            if os.path.isfile(path):  # 对于文件
                if name.endswith('.py'):  # 对于Python文件，则尝试构建
                    py2pyc(ipath=path, opath=os.path.join(opath, name + 'c'))
                else:  # 对于普通的文件，则尝试拷贝
                    try:
                        if not os.path.isdir(opath):
                            os.makedirs(opath, exist_ok=True)
                        if not os.path.samefile(ipath, opath):
                            shutil.copy(path, os.path.join(opath, name))
                            print(
                                f"Succeed: {path} -> {os.path.join(opath, name)}")
                    except Exception as e:
                        print(f"Failed: {path}. {e}", file=sys.stderr)
            elif os.path.isdir(path):  # 对于路径，则递归执行
                if name != '__pycache__' and name != '.git':  # 忽略缓存目录
                    py2pyc(ipath=path, opath=os.path.join(opath, name))
                else:
                    print(f'Ignore: {path}')


def is_conda_env():
    """检测当前是否在 conda 环境中（看 ``sys.prefix/conda-meta`` 是否存在）。

    Returns:
        bool: 存在 ``conda-meta`` 目录返回 True。

    Modified by DeepSeek, 2026-11-20: 补 Returns（原只有一句）。
    """
    return os.path.isdir(os.path.join(sys.prefix, 'conda-meta'))


def _find_conda_exe():
    """查找 conda 可执行文件的完整路径."""
    # 1. CONDA_EXE 环境变量
    exe = os.environ.get('CONDA_EXE')
    if exe and os.path.isfile(exe):
        return exe

    # 2. 从 sys.prefix 推算（env 环境: <base>/envs/<name> → <base>）
    if os.name == 'nt':
        names = ['conda.exe', 'conda.bat']
    else:
        names = ['conda']
    for base in [sys.prefix, os.path.dirname(os.path.dirname(sys.prefix))]:
        for folder in ['Scripts', 'condabin', 'bin']:
            for name in names:
                path = os.path.join(base, folder, name)
                if os.path.isfile(path):
                    return path

    # 3. 回退
    return 'conda'


def conda_install(package_name, name=None, show_exists=True, channel='conda-forge'):
    """使用 conda 安装指定的 Python 包。

    如果提供了 name 参数，会先检查该模块是否已存在，只有在模块不存在时才会安装 package_name。

    Args:
        show_exists: 在包已经存在的时候，是否显示提示信息。
        package_name (str): 要安装的包名称。
        name (str, optional): 要检查的模块名称。如果为 None，则直接安装 package_name。
        channel (str): conda channel，默认 'conda-forge'.

    Returns:
        bool: True 表示安装成功或已存在，False 表示安装失败。
    """
    try:  # 尝试安装
        if name is not None:  # 检查是否已经安装
            from importlib.util import find_spec
            if find_spec(name):
                if show_exists:
                    print(f"安装包 {package_name} 已经存在! (conda)")
                return True

        proc = subprocess.Popen(
            [_find_conda_exe(), 'install', '-y', '-c', channel, package_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True
        )

        # 实时读取输出
        while True:
            line = proc.stdout.readline()
            if not line:
                break
            print(f"[conda:{package_name}]", line.strip())

        # 等待进程结束并检查返回码
        proc.wait()
        if proc.returncode != 0:
            print(f"安装失败({package_name}): 返回码 {proc.returncode}", file=sys.stderr)
            return False
        else:
            return True

    except Exception as err:
        print(f"安装失败({package_name}): {err}", file=sys.stderr)
        return False


def pip_install(package_name, name=None, show_exists=True):
    """使用pip安装指定的Python包。

    如果提供了name参数，会先检查该模块是否已存在，只有在模块不存在时才会安装package_name。

    Args:
        show_exists: 在包已经存在的时候，是否显示提示信息。
        package_name (str): 要安装的Python包名称。
        name (str, optional): 要检查的模块名称。如果为None，则直接安装package_name。

    Returns:
        bool: True 表示安装成功或已存在，False 表示安装失败。
    """
    try:  # 尝试安装
        if name is not None:  # 检查是否已经安装
            from importlib.util import find_spec
            if find_spec(name):
                if show_exists:
                    print(f"安装包 {package_name} 已经存在! (pip)")
                return True

        proc = subprocess.Popen(
            [sys.executable, "-m", "pip", "install", package_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True
        )

        # 实时读取输出
        while True:
            line = proc.stdout.readline()
            if not line:
                break
            print(f"[pip:{package_name}]", line.strip())

        # 等待进程结束并检查返回码
        proc.wait()
        if proc.returncode != 0:
            print(f"安装失败({package_name}): 返回码 {proc.returncode}", file=sys.stderr)
            return False
        else:
            return True

    except Exception as err:
        print(f"安装失败({package_name}): {err}", file=sys.stderr)
        return False


def install_dep(show_exists=True):
    """
    安装计算模块运行所需要的第三方的包.
    在 conda 环境中优先使用 conda install，失败则回退 pip.
    """
    from zmlx.data.dep import import_names, package_names
    use_conda = is_conda_env()
    for package_name in package_names:
        name = import_names.get(package_name, None)
        # 检查是否已安装
        if name is not None:
            from importlib.util import find_spec
            if find_spec(name):
                if show_exists:
                    src = 'conda' if use_conda else 'pip'
                    print(f"安装包 {package_name} 已经存在! ({src})")
                continue
        # 安装
        if use_conda:
            if conda_install(package_name, name=name, show_exists=show_exists):
                continue
            print(f"[conda:{package_name}] 失败，回退 pip")
        pip_install(package_name, name=name, show_exists=show_exists)


def add_pth_file(name, folder):
    """把一个目录写进 ``.pth`` 文件，从而加入 Python 的模块搜索路径。

    Args:
        name: ``.pth`` 文件名（写到 ``os.path.dirname(sys.executable)`` 下）。
        folder: 要加入搜索路径的目录。

    Returns:
        None

    Notes:
        - ``folder`` 不存在时直接返回，什么都不做；
        - 已有 ``.pth`` 指向同一目录（``os.path.samefile``）时也直接返回；
        - 成功时打印 ``Succeed Installed`` 提示。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（原文档只有一句英文）。
    """
    pth = os.path.join(os.path.dirname(sys.executable), name)
    if not os.path.isdir(folder):
        return
    if os.path.isfile(pth):
        with open(pth, 'r') as file:
            text = file.read()
            if os.path.isdir(text):
                if os.path.samefile(folder, text):
                    return
    with open(pth, 'w') as file:
        file.write(folder)
    print(f"Succeed Installed: '{folder}' \n       --> '{pth}'")


def import_module(name, package=None, field=None, pip=None, show=None):
    """尝试导入一个外部模块；失败时（**仅 Windows**）用 pip 安装后重试。

    Args:
        name: 模块名（传给 ``importlib.import_module``）。
        package: 包名，用于相对导入。
        field: 需要返回的属性名；为 None 时返回模块本身。
        pip: 需要 pip 安装的包名；为 None（或非 Windows）时**不**尝试安装。
        show: 显示安装输出的回调，接收 ``subprocess.getstatusoutput`` 的 stdout。

    Returns:
        module | Any | None: ``field`` 为 None 时返回模块，否则返回它的该属性；
        导入/安装全程失败时返回 None（不抛异常）。

    Notes:
        安装命令是 ``"<当前解释器>" -m pip install <pip>``。

    Modified by DeepSeek, 2026-11-20: 修正 Returns（原写「None」，实际返回模块或属性），
    并补 Args/Notes。
    """
    try:  # 首次尝试导入
        m = importlib.import_module(name=name, package=package)
        return m if field is None else getattr(m, field)
    except Exception:
        pass

    # Indicates whether the system is currently Windows (both Windows and Linux systems are currently supported)
    is_windows = os.name == 'nt'

    if pip is None or not is_windows:  # 仅Windows
        return None

    try:  # 尝试使用pip来安装
        cmd = f'"{os.path.abspath(sys.executable)}" -m pip install {pip}'
        rc, out = subprocess.getstatusoutput(cmd)
        if show is not None:
            show(out)
        # 安装之后再次尝试导入
        m = importlib.import_module(name=name, package=package)
        return m if field is None else getattr(m, field)
    except Exception:
        return None


def get_desktop_path(*args):
    """[已弃用] 返回本机 Desktop 文件夹下的路径。

    Args:
        *args: 相对于桌面的路径片段。

    Returns:
        str | None: 拼好的路径；实现见 :func:`zmlx.algs.os.get_desktop_path`
        （找不到桌面时可能返回 None 或抛 ``FileNotFoundError``）。

    Notes:
        调用即发 ``DeprecationWarning``（``stacklevel=2``），计划 2026-5-16 之后
        移除，请改用 :func:`zmlx.algs.os.get_desktop_path`。

    Modified by DeepSeek, 2026-11-20: 补弃用说明与 Args/Returns。
    """
    warn('The zmlx.algs.sys.get_desktop_path is deprecated '
         'and will be removed after 2026-5-16, please use '
         'zmlx.algs.os.get_desktop_path instead.',
         DeprecationWarning, stacklevel=2)
    from zmlx.algs.os import get_desktop_path as impl
    return impl(*args)


def get_pythonw_path():
    """获取 ``pythonw.exe`` 的路径（与当前解释器同目录）。

    Returns:
        str: 同目录下的 ``pythonw.exe``；不存在时退回到 ``sys.executable``
        （即 ``python.exe``）。

    Modified by DeepSeek, 2026-11-20: 去掉空的 Args 段，补 Returns 的退回分支。
    """
    # 获取当前Python解释器的路径（通常是python.exe的路径）
    python_exe = sys.executable
    # 构造pythonw.exe的路径（与python.exe同目录）
    directory = os.path.dirname(python_exe)
    pythonw_exe = os.path.join(directory, "pythonw.exe")

    # 检查pythonw.exe是否存在
    if os.path.exists(pythonw_exe):
        return pythonw_exe
    else:
        return python_exe


def get_latest_version():
    """
    返回程序的最新的版本.
    Returns:
        int: 版本号
    """
    warn('function get_latest_version deprecated',
                  DeprecationWarning, stacklevel=2)
    return 100101  # default


def create_shortcut(target: str, path: str,
                    arguments: str = "",
                    working_dir: str = None,
                    icon_path: str = None,
                    description: str = "Python Shortcut"):
    """
    在指定路径创建指向目标的Windows快捷方式

    参数:
        target (str): 目标文件/程序的完整路径
        path (str): 快捷方式保存路径（需包含.lnk扩展名）
        arguments (str): 启动参数（可选）
        working_dir (str): 工作目录（默认目标所在目录）
        icon_path (str): 图标文件路径（可选）
        description (str): 快捷方式描述（可选）
    """
    try:
        from zmlx.exts import in_windows
        if not in_windows():
            print('The function create_shortcut works only for Windows')
            return
        from pathlib import Path

        import win32com.client  # pip_install('pypiwin32')

        # 验证目标路径是否存在
        if not Path(target).exists():
            raise FileNotFoundError(f"目标文件不存在: {target}")

        # 确保保存路径包含.lnk扩展名
        path = str(Path(path).with_suffix('.lnk'))

        # 创建父目录（如果不存在）
        Path(path).parent.mkdir(parents=True, exist_ok=True)

        # 创建快捷方式对象
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(path)

        # 设置基本属性
        shortcut.TargetPath = str(Path(target).resolve())
        shortcut.Arguments = arguments
        shortcut.Description = description

        # 设置工作目录（优先使用参数，否则取目标所在目录）
        if working_dir:
            shortcut.WorkingDirectory = str(Path(working_dir).resolve())
        else:
            shortcut.WorkingDirectory = str(Path(target).parent.resolve())

        # 设置自定义图标
        if icon_path and Path(icon_path).exists():
            shortcut.IconLocation = str(Path(icon_path).resolve())

        # 保存快捷方式
        shortcut.save()
        print(f"快捷方式已创建于：{path}")

    except Exception as e:
        raise RuntimeError(f"创建快捷方式失败: {str(e)}") from e


def create_ui_lnk_on_desktop(name='IGG-Hydrate.lnk', icon=None):
    """在桌面创建一个启动本程序界面的快捷方式。

    Args:
        name: 快捷方式的名字（可以不带 ``.lnk``，缺省时由
            :func:`create_shortcut` 补上）。
        icon: 自定义图标的文件路径（``.ico`` / ``.exe`` / ``.dll`` 均可，
            Windows 支持从后两者里取图标）。为 ``None`` 时沿用目标解释器
            （``pythonw.exe``）的图标，与旧行为一致；给相对路径时按当前工作
            目录解析。

    Returns:
        None

    Raises:
        FileNotFoundError: 显式给了 ``icon`` 但该文件不存在。这里**不让它
            静默退回默认图标** —— 路径写错时用户会以为「图标没生效」，
            却看不出原因。

    Modified by DeepSeek, 2026-12-12: 新增 ``icon`` 参数，透传给
        :func:`create_shortcut` 的 ``icon_path``，以支持自定义图标；并在此处
        校验图标存在性（``icon=None`` 时行为与改动前完全一致）。
    Modified by DeepSeek, 2026-12-22: 快捷方式改用 ``pythonw.exe -m zmlx ui`` 启动，
        不再指向只在源码树存在的 ``zml_ui.pyw``（pip 安装后该文件不存在，旧快捷方式
        会报找不到文件）。工作目录设为 ``zmlx`` 包的上一级，兼容源码树运行。
    """
    from pathlib import Path

    from zmlx import get_path, in_windows
    from zmlx.algs.os import get_desktop_path
    if not in_windows():
        print('The function create_ui_lnk_on_desktop works only for Windows')
        return
    if icon is not None:
        icon_path = Path(icon)
        if not icon_path.exists():
            raise FileNotFoundError(f'图标文件不存在: {icon}')
        icon = str(icon_path.resolve())
    filename = get_desktop_path(name)
    if isinstance(filename, str):
        create_shortcut(get_pythonw_path(), filename,
                        arguments='-m zmlx ui',
                        working_dir=get_path('..'),
                        icon_path=icon,
                        )


def has_module(name):
    """
    测试是否存在给定名字的库(这个，可能并不是很安全的测试方法，因为在测试的时候，会导入，进而执行一些可能不是所预期的操作)
    """
    try:
        import importlib
        importlib.import_module(name)
        return True
    except Exception:
        return False


def get_ipinfo():
    """查询当前主机的 IP 信息（HTTPS 请求 ``ipinfo.io/json``）。

    Returns:
        dict: 服务返回的 JSON，常见键有 ``ip``、``city``、``region``、
        ``country``、``loc``。

    Notes:
        需要联网；网络或解析异常**不会被捕获**，会直接抛给调用方。

    Modified by DeepSeek, 2026-11-20: 补 Returns/Notes（网络异常不捕获）。
    """
    import http.client
    import json
    conn = http.client.HTTPSConnection("ipinfo.io")
    conn.request("GET", "/json")
    response = conn.getresponse()
    data = response.read().decode()
    conn.close()
    info = json.loads(data)
    return info


def get_city():
    """获得当前主机的位置（具体到城市）。

    Returns:
        str: 形如 ``'Beijing, CN'``；取不到时对应位置是 ``'error'``。

    Notes:
        数据来自 :func:`get_ipinfo`，因此同样需要联网、且网络异常会抛出。

    Modified by DeepSeek, 2026-11-20: 补 Returns/Notes。
    """
    info = get_ipinfo()
    return info.get('city', 'error') + ', ' + info.get('country', 'error')


def create_deprecated(pack_name, func, date=None):
    """创建一条「弃用记录」（一个 dict，供 :func:`get_deprecated` 使用）。

    Args:
        pack_name: 新模块/包的完整名字。
        func: 新函数的名字。
        date: 计划移除的日期字符串。

    Returns:
        dict: 含 ``pack_name`` / ``func`` / ``date`` 三个键。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return dict(pack_name=pack_name, func=func, date=date)


def get_deprecated(name, data, current_pack_name):
    """在模块 ``__getattr__`` 里按弃用记录转发属性访问。

    Args:
        name: 被访问的属性名。
        data: 弃用记录字典（``{属性名: 记录}``）。
        current_pack_name: 当前模块名，只用于警告文本。

    Returns:
        Any: 新模块里的同名函数/对象。

    Raises:
        AttributeError: ``data`` 中没有该名字时抛出。

    Notes:
        命中时先发 ``DeprecationWarning``（``stacklevel=2``，指向调用方），再按记录
        里的 ``pack_name`` / ``func`` 导入并返回；``date`` 只出现在警告文本里。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises/Notes。
    """
    import importlib
    value = data.get(name)
    if value is not None:
        pack_name = value.get('pack_name')
        func = value.get('func')
        date = value.get('date')
        warn(
            f'<{current_pack_name}.{name}> will be removed after {date}, '
            f'please use <{pack_name}.{func}> instead.',
            DeprecationWarning,
            stacklevel=2
        )
        mod = importlib.import_module(pack_name)
        return getattr(mod, func)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def srand(seed):
    """
    设置Python和zml内核的随机数种子.  2023-9-25
    """
    import random

    from zmlx.exts import set_srand

    random.seed(seed)
    set_srand(seed)


def listdir(path=None, with_file=True, with_dir=True):
    """
    返回给定路径下的所有的文件/文件夹的路径。和os.listdir的不同在于：
        1. 此函数会返回文件的路径
        2. 此函数会返回空列表，而不是抛出异常
        3. 此函数可以接受一个列表，然后返回所有列表中路径下的文件/文件夹的路径
    """
    if isinstance(path, str):
        try:
            if not os.path.isdir(path):
                return []
            else:
                result = []
                for name in os.listdir(path):
                    path2 = os.path.abspath(os.path.join(path, name))
                    if (with_file and os.path.isfile(path2)) or (
                            with_dir and os.path.isdir(path2)):
                        result.append(path2)
                return result
        except Exception as err:
            print(f'Error: \nerr = <{err}>. \npath = <{path}>\n', file=sys.stderr)
            return []

    elif isinstance(path, (list, tuple)):
        results = []
        for p in path:
            results.extend(listdir(p, with_file=with_file, with_dir=with_dir))
        return results

    else:
        return []


def unique(iterable):
    """
    保持顺序去除列表重复元素
    Args:
        iterable: 可迭代对象 (列表/元组等)

    Returns:
        list: 保持原顺序的去重后列表
    """
    seen = set()
    result = []
    for element in iterable:
        if element not in seen:
            seen.add(element)
            result.append(element)
    return result
