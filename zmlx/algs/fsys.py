"""处理文件系统相关的操作。

``fsys`` 是一个底层模块：**顶层只导入 Python 标准库**（``datetime`` / ``os`` /
``time``），需要 ``zmlx`` 里的东西时一律在函数体内惰性导入，因此可以被任何层安全引用。

本模块末尾的 ``dirname`` / ``basename`` / ``abspath`` / ``exists`` / ``isdir`` /
``isfile`` / ``getsize`` / ``getatime`` / ``getmtime`` / ``getctime`` / ``samefile`` /
``join_paths`` / ``join`` 都是 :func:`get_protected` 包装过的 ``os.path`` 版本：
**任何异常都不会抛出**，出错时返回固定默认值（路径类为 ``None``，判断类为
``False``，大小/时间为 ``0`` / ``0.0``）。想让「路径不合法也别炸」时，优先用这些
而不是直接用 ``os.path``。

Modified by DeepSeek, 2026-11-20: 补模块说明（底层定位 + 防护型 os.path 包装）与
list_files / list_code_files / get_lines / count_lines / get_protected /
show_fileinfo / getsize_str / make_fname / make_fpath / prepare_dir / change_fmt /
has_tag / print_tag / has_permission / in_directory 的文档。
"""

import datetime
import os
import time


def list_files(path=None, keywords=None, exts=None):
    """递归列出给定路径下符合条件的文件的完整路径。

    Args:
        path: 目录或文件路径。为 None 时用 ``os.getcwd()``。是文件时只判断它自己，
            是目录时递归遍历所有子目录，不存在时返回空列表。
        keywords: 关键字序列；要求**每一个**关键字都出现在文件的完整路径中
            （即逐个 ``key in path``），为 None 表示不过滤。
        exts: 允许的扩展名集合，需带点（如 ``{'.py', '.txt'}``）；为 None 表示
            不过滤。

    Returns:
        list[str]: 匹配到的文件完整路径列表（顺序由 ``os.listdir`` 决定）。对**文件**
        的检查异常会被吞掉并返回空列表；遍历**目录**时 ``os.listdir`` 的异常（如无权
        限）不会被捕获。

    Modified by DeepSeek, 2026-11-20: 按实现补 Args/Returns（关键字是「与」关系、
    扩展名需带点、可传文件路径、分支间异常处理的差别）。
    """
    if path is None:
        path = os.getcwd()

    if os.path.isfile(path):
        try:
            is_ok = True
            if keywords is not None:
                for key in keywords:
                    if key not in path:
                        is_ok = False
                        break
            if is_ok:
                if exts is not None:
                    try:
                        ext = os.path.splitext(path)[1]
                        if ext not in exts:
                            is_ok = False
                    except Exception:
                        is_ok = False
            if is_ok:
                return [path, ]
            else:
                return []
        except Exception:
            return []
    elif os.path.isdir(path):
        files = []
        for name in os.listdir(path):
            files = files + list_files(os.path.join(path, name),
                                       keywords=keywords, exts=exts)
        return files
    else:
        return []


def list_code_files(path=None, exts=None):
    """列出源码文件，等价于带默认扩展名的 :func:`list_files`。

    Args:
        path: 搜索起点，同 :func:`list_files`（None 表示当前工作目录）。
        exts: 扩展名集合；为 None 时用 ``{'.h', '.hpp', '.c', '.cpp', '.py',
            '.pyw', '.m'}``。

    Returns:
        list[str]: 文件完整路径列表。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    if exts is None:
        return list_files(path=path,
                          exts={'.h', '.hpp', '.c', '.cpp', '.py', '.pyw',
                                '.m'})
    else:
        return list_files(path=path, exts=exts)


def get_lines(path):
    """统计文本文件的行数（按 UTF-8 读取）。

    Args:
        path: 文件路径。

    Returns:
        int: 行数；读取失败（文件不存在、编码错误等）返回 0。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    try:
        with open(path, 'r', encoding='utf-8') as file:
            return len(file.readlines())
    except Exception:
        return 0


def count_lines(path=None, exts=None):
    """统计源码文件的总行数，并逐文件打印行数。

    逐个文件打印 ``<path>: <行数>``（注意 ``path`` 是循环变量，会覆盖入参），最后
    打印总行数；循环里调用 ``gui.break_point()``，因此在 GUI 中可以暂停/终止。

    Args:
        path: 搜索起点，为 None 时用当前工作目录。
        exts: 扩展名集合，为 None 时用 :func:`list_code_files` 的默认扩展名。

    Returns:
        None

    Notes:
        只打印、不返回数值；需要数值请自行累加 :func:`get_lines`。
        内部惰性导入 ``zmlx.ui.gui_buffer.gui``，因此要在 zmlx 的完整环境里调用。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    from zmlx.ui.gui_buffer import gui
    lines = 0
    for path in list_code_files(path=path, exts=exts):
        n = get_lines(path)
        lines += n
        print(f'{path}: {n}')
        gui.break_point()
    print(f'\n\nAll lines is: {lines}')


def first_only(path='please_delete_this_file_before_run'):
    """
    when it is executed for the second time, an exception is given to ensure that the result is not easily overwritten
    """
    from zmlx.ui import gui
    if os.path.exists(path):
        y = gui.question(
            'Warning: The existed data will be Over-Written. continue? ')
        if not y:
            assert False
    else:
        with open(path, 'w') as file:
            file.write('\n')


def get_last_file(folder):
    """
    返回给定文件夹中的最后一个文件（按照文件名，利用字符串默认的对比，从小到大排序）
    """
    if not os.path.isdir(folder):
        return None
    files = os.listdir(folder)
    if len(files) == 0:
        return None
    else:
        return os.path.join(folder, max(files))


def get_latest_file(folder):
    """
    获取指定文件夹内最新修改的文件的绝对路径

    参数：
        folder (str): 目标文件夹路径

    返回：
        str|None: 最新文件的绝对路径，异常时返回None
    """
    try:
        if not os.path.isdir(folder):
            return None

        latest_time = 0
        latest_path = None

        for entry in os.listdir(folder):
            full_path = os.path.join(folder, entry)
            if os.path.isfile(full_path):
                file_time = os.path.getmtime(full_path)
                if file_time > latest_time:
                    latest_time = file_time
                    latest_path = full_path

        return os.path.abspath(latest_path) if latest_path else None

    except Exception:
        return None


def get_size_mb(path):
    """
    计算指定路径（文件或文件夹）的总大小，返回以MB为单位的浮点数

    参数：
        path (str): 目标路径（支持文件和文件夹）

    返回：
        float: 路径总大小（MB），异常时返回0.0
    """
    try:
        # 路径有效性验证（综合网页4、网页7的处理逻辑）
        if not os.path.exists(path):
            return 0.0

        # 区分文件/文件夹处理（参考网页9的类型判断）
        if os.path.isfile(path):
            # 单个文件处理（优化网页2的方案）
            return os.path.getsize(path) / (1024 * 1024)
        elif os.path.isdir(path):
            # 文件夹处理（继承原逻辑并优化）
            total_size = 0
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    try:
                        total_size += os.path.getsize(fp)
                    except (OSError, PermissionError):
                        continue
            return total_size / (1024 * 1024)
        else:
            # 特殊文件类型（如符号链接）
            return 0.0

    except Exception:  # 统一异常处理（参考网页6的健壮性设计）
        return 0.0


def has_permission(folder):
    """判断是否有权限列出给定文件夹的内容。

    Args:
        folder: 文件夹路径。

    Returns:
        bool: ``os.listdir(folder)`` 成功返回 True；任何异常（无权限、不存在、
            不是目录）返回 False。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（原只有一句话）。
    """
    try:
        os.listdir(folder)
        return True
    except Exception:
        return False


def in_directory(file_name, directory):
    """判断给定的文件是否位于给定目录**或其子目录**下。

    Args:
        file_name: 文件（或目录）路径。
        directory: 目录路径。

    Returns:
        bool: 把两者都转成绝对路径后做**纯字符串前缀**比较的结果。

    Notes:
        实现是 ``os.path.abspath(file_name).startswith(os.path.abspath(directory))``，
        **不做**路径分隔符校验，因此 ``/a/bc`` 会被判为在 ``/a/b`` 之内；用它做
        安全判断（例如「不许写到脚本目录」）时要注意这一点。

        by GPT 3.5. @2024-7-22

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns，并写明前缀比较的局限。
    """
    # 获取文件的绝对路径
    file_path = os.path.abspath(file_name)

    # 获取目录的绝对路径
    directory_path = os.path.abspath(directory)

    return file_path.startswith(directory_path)


def make_fname(time, folder=None, ext=None, unit=None):
    """根据给定的时间生成一个文件名（或文件路径），用于存储数据。

    文件名由 ``'%020.5f' % time`` 生成，并把小数点替换为下划线；``folder`` 不为
    None 时会自动创建该目录。

    Args:
        time: 时间（秒），会被格式化成 20 位定宽字符串。
        folder: 存放目录；为 None 时**直接返回 None**（不生成名字）。传 ``''`` 时
            只返回文件名、不拼目录。
        ext: 扩展名；可以带 ``.`` 也可以不带（不带时自动补一个）。为 None 表示
            不加扩展名。
        unit: 附在名字后面、扩展名之前的单位字符串（如 ``'s'``）；None 表示不加。

    Returns:
        str | None: 文件名或文件路径；``folder`` 为 None 时返回 None。

    Modified by DeepSeek, 2026-11-20: 按实现补 Args/Returns（名字格式、ext 归一化、
    folder 为 None 返回 None）。
    """
    if folder is None:
        return None
    name = ('%020.5f' % time).replace('.', '_')
    if unit is not None:
        name = name + unit
    if ext is not None:
        assert len(ext) >= 1
        if ext[0] == '.':
            name = name + ext
        else:
            name = name + '.' + ext
    if len(folder) > 0:
        if not os.path.exists(folder):
            os.makedirs(folder, exist_ok=True)
        name = os.path.join(folder, name)
    return name


def make_fpath(folder, step=None, ext='.txt', name=None):
    """返回一个用于输出数据的文件路径，并确保所在目录存在。

    Args:
        folder: 输出目录（必须是字符串）；不存在时用 ``zmlx.exts.make_dirs`` 创建。
        step: 步数；给出时文件名是 ``f'{step:010d}{ext}'``（10 位补零 + 扩展名）。
        ext: 扩展名，默认 ``'.txt'``，只在用 ``step`` 生成名字时生效。
        name: 文件名；``step`` 为 None 时直接拼到 ``folder`` 下（不再加 ``ext``）。

    Returns:
        str: 拼好的路径。函数末尾的 ``return None`` 实际不可达（``step`` 与
        ``name`` 同时为 None 时先触发断言）。

    Raises:
        AssertionError: ``folder`` 不是字符串、``folder`` 存在但不是目录，或
            ``step`` 与 ``name`` 同时为 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises（说明 ext 只对 step 生效）。
    """
    from zmlx.exts import make_dirs
    assert isinstance(folder, str)
    if not os.path.exists(folder):
        make_dirs(folder)
    else:
        assert os.path.isdir(folder)
    assert step is not None or name is not None
    if step is not None:
        return os.path.join(folder, f'{step:010d}{ext}')
    if name is not None:
        return os.path.join(folder, name)
    return None


def prepare_dir(folder, direct_del=False):
    """准备一个空的输出目录（必要时先删除已存在的目录）。

    Args:
        folder: 目标目录；为 None 时直接返回。
        direct_del: 为 True 时不询问、直接删除已存在的目录；为 False（默认）时用
            ``zmlx.ui.gui_buffer.question`` 询问，只有回答 ``y`` / ``Y`` 才删除。
            GUI 不存在时该函数退化为终端 ``input()``，因此无界面运行时要小心它会
            卡在输入上（或抛 ``EOFError``）。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（说明 direct_del 与询问行为）。
    """
    from zmlx.exts import make_dirs
    from zmlx.ui.gui_buffer import question
    if folder is None:
        return
    if os.path.exists(folder):
        if direct_del:
            y = True
        else:
            y = question(
                f'Do you want to delete the existed folder <{folder}>?')
        if y:
            import shutil
            shutil.rmtree(folder)
    if not os.path.exists(folder):
        make_dirs(folder)


def get_protected(func, res=None):
    """把任意函数包装成「永不抛异常」的版本。

    Args:
        func: 被包装的函数。
        res: 出现异常时的返回值，默认 None。

    Returns:
        function: 包装后的函数，接受任意位置/关键字参数；``func`` 抛**任何**异常时
        返回 ``res``。

    Notes:
        本模块末尾的 ``dirname`` / ``basename`` / ``exists`` / ``join_paths`` 等就是
        用它（分别配 ``None`` / ``False`` / ``0`` / ``0.0``）包装 ``os.path`` 得到的。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    def fx(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception:
            return res

    return fx


# 以下都是 os.path 的「防护型」版本（见 get_protected）：出错不抛异常，而是返回
# 各自的默认值。模块内、tfc 与 demo 可以直接用 fsys.exists(path) 之类而不用担心
# 路径非法（例如含 NUL 字符、类型不对）时把调用方炸掉。
dirname = get_protected(os.path.dirname, None)
basename = get_protected(os.path.basename, None)
abspath = get_protected(os.path.abspath, None)

exists = get_protected(os.path.exists, False)
isdir = get_protected(os.path.isdir, False)
isfile = get_protected(os.path.isfile, False)

getsize = get_protected(os.path.getsize, 0)

getatime = get_protected(os.path.getatime, 0.0)
getmtime = get_protected(os.path.getmtime, 0.0)
getctime = get_protected(os.path.getctime, 0.0)

samefile = get_protected(os.path.samefile, False)
join_paths = get_protected(os.path.join, None)
join = get_protected(os.path.join, None)


def getsize_str(filename):
    """把文件大小格式化成带单位的字符串。

    Args:
        filename: 文件路径。

    Returns:
        str: 形如 ``'1.23 Mb'`` 的字符串；路径无效时按大小 0 显示（``getsize``
        出错返回 0）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    from zmlx.algs.base import fsize2str
    return fsize2str(getsize(filename))


def show_fileinfo(filepath):
    """把文件的基本信息打印到标准输出（路径、大小、访问时间、修改时间）。

    Args:
        filepath: 文件路径。

    Returns:
        None

    Notes:
        只在 ``isfile(filepath)`` 为真时打印；任何异常都静默忽略。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    try:
        if isfile(filepath):
            print(f'File   Path: {filepath}')
            print(f'File   Size: {getsize_str(filepath)}')
            print(f'Access Time: {time.ctime(getatime(filepath))}')
            print(f'Modify Time: {time.ctime(getmtime(filepath))}')
            print('\n\n')
    except Exception:
        pass


def now(*args, **kwargs):
    """
    Construct a datetime from time.time() and optional time zone info.
    """
    return datetime.datetime.now(*args, **kwargs)


def time_string():
    """
    生成一个时间字符串 (类似于 20201021T183800 这样的格式)
    """
    return now().strftime("%Y%m%dT%H%M%S")


def is_time_string(s):
    """
    check if the given string is a time string such as 20201021T183800.
    """
    if len(s) != 15:
        return False
    else:
        return s[0: 8].isdigit() and s[8] == 'T' and s[9: 15].isdigit()


def has_tag(folder=None):
    """检查给定目录里是否存在形如 ``20201021T183800`` 的时间标签文件。

    Args:
        folder: 目录；为 None 时检查当前工作目录，目录不存在时按空目录处理。

    Returns:
        bool: 存在任一以时间字符串命名的条目即返回 True。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    if folder is None:
        names = os.listdir(os.getcwd())
    else:
        if os.path.isdir(folder):
            names = os.listdir(folder)
        else:
            names = []
    for name in names:
        if is_time_string(name):
            return True
    return False


def print_tag(folder=None):
    """在给定目录创建时间标签文件（名称形如 ``20201021T183800``）。

    标签文件用于标记这份数据生成的时间，之后可以靠它**反查并定位**数据目录。标签
    内容为 ``data_tag`` 加一个换行；目录里已经有标签时直接返回，不重复创建。

    Args:
        folder: 目录；为 None 时用当前工作目录。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（已有标签不重复创建、文件内容）。
    """
    from zmlx.exts import make_parent
    if has_tag(folder=folder):
        return
    if folder is None:
        path = time_string()
    else:
        path = os.path.join(folder, time_string())
    with open(make_parent(path), 'w') as file:
        file.write("data_tag\n")
        file.flush()


def _do_convert(i_path, o_path, convert=None, keep_file=True, create_data=None,
                index=None, count=None, t_beg=None):
    """
    执行转化过程. 返回是否成功

    Modified by core-audit, 2026-12-22: 转换前记录旧输出的 stat，转换后要求输出
        文件存在且确已更新（或原先不存在），否则判失败并保留源文件；失败时打印
        异常类型与消息（不再静默吞掉原因）；``keep_file=False`` 时输入输出同路径
        不删源文件。
    """
    from zmlx.algs.base import time2str
    try:
        before = os.stat(o_path)
        before_key = (before.st_mtime_ns, before.st_size, before.st_ino)
    except OSError:
        before_key = None

    succeed = False
    error = None
    try:
        if convert is not None:
            convert(i_path, o_path)
        else:
            data = create_data()
            data.load(i_path)
            data.save(o_path)
        succeed = True
    except Exception as err:
        error = err

    if succeed:
        # 回调不抛异常不等于真的写出了新文件：可能是空转换，也可能只有上一次
        # 留下的旧输出。必须先验证输出确实存在且与转换前不同，才能宣称成功、
        # 才允许 keep_file=False 删除源文件。
        try:
            after = os.stat(o_path)
            if not os.path.isfile(o_path):
                raise OSError(f'输出路径不是普通文件: {o_path}')
            after_key = (after.st_mtime_ns, after.st_size, after.st_ino)
            if before_key is not None and after_key == before_key:
                raise RuntimeError(f'转换没有更新已存在的输出文件: {o_path}')
        except Exception as err:
            succeed = False
            error = err

    try:
        name = os.path.basename(o_path)
    except Exception:
        name = o_path

    info = 'convert: '
    if index is not None and count is not None and t_beg is not None:
        assert 0 <= index < count
        t_used = (now() - t_beg).total_seconds()
        pct = (index + 1) / count
        t_left = t_used * (1 - pct) / pct
        info = f'{index + 1}/{count} ({time2str(t_used)} used, {time2str(t_left)} left): '

    if succeed:
        if not keep_file:
            try:
                same_path = (
                    os.path.normcase(os.path.abspath(i_path))
                    == os.path.normcase(os.path.abspath(o_path)))
                if not same_path:
                    try:
                        same_path = os.path.samefile(i_path, o_path)
                    except OSError:
                        pass
                if not same_path and os.path.isfile(o_path):
                    os.remove(i_path)
            except Exception:
                pass
        print(f'{info}"{i_path}" -> "{name}" Succeed!')
        return True
    else:
        if error is not None:
            print(f'{info}"{i_path}" -> "{name}" Failed! '
                  f'({type(error).__name__}: {error})')
        else:
            print(f'{info}"{i_path}" -> "{name}" Failed!')
        return False


def change_fmt(convert=None, ext=None, path=None, keywords=None, keep_file=True,
               create_data=None, processes=None):
    """批量把数据文件转换成另一种格式（可多进程）。

    Args:
        convert: 转换函数，签名 ``convert(输入路径, 输出路径)``；为 None 时改用
            ``create_data()`` 创建对象，再用它的 ``load(输入路径)`` / ``save(输出
            路径)`` 完成转换。
        ext: 新的扩展名（如 ``'.zml'``）。必须给出，否则只打印一句提示就返回。
        path: 搜索起点，透传给 :func:`list_files`（None 表示当前工作目录）。
        keywords: 路径必须包含的关键字，透传给 :func:`list_files`。
        keep_file: 转换成功后是否保留原文件；False 时删除输入文件。
        create_data: ``convert`` 为 None 时用来创建数据对象的工厂函数。
        processes: 进程数，透传给 ``apply_async``；None 表示用 CPU 核数。

    Returns:
        None

    Notes:
        结果只打印（成功/失败/耗时），不返回；失败的文件会逐个列出。
        输入搜索**不做扩展名过滤**，所以同目录下的其他文件也会被当成输入。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes。
    """
    from zmlx.algs.base import time2str
    from zmlx.algs.multi_proc import apply_async, create_async
    if ext is None:
        print('You must set the new file extension')
        return
    files = list_files(path=path, keywords=keywords)
    tasks = []
    t_beg = now()
    for idx in range(len(files)):
        file = files[idx]
        portion = os.path.splitext(file)
        assert len(portion) == 2
        opath = portion[0] + ext
        tasks.append(create_async(
            func=_do_convert,
            kwds={'i_path': file, 'o_path': opath,
                  'convert': convert,
                  'create_data': create_data,
                  'keep_file': keep_file,
                  'index': idx,
                  'count': len(files), 't_beg': t_beg
                  }))
    is_succeed = apply_async(tasks=tasks, processes=processes)

    assert len(is_succeed) == len(files)
    fails = []
    for idx in range(len(is_succeed)):
        if not is_succeed[idx]:
            fails.append(files[idx])
    if len(fails) == 0:
        print(
            f'\nAll succeed! (time used = {time2str((now() - t_beg).total_seconds())})')
    else:
        print('\n')
        for file in fails:
            print(f'Convert failed: "{file}"')
        print(
            f'Count of fail = {len(fails)}. (time used = {time2str((now() - t_beg).total_seconds())})')
