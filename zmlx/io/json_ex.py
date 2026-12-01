"""JSON 扩展读写（增强的错误处理）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-28: write 暴露 ``ensure_ascii`` 参数（默认 ``True``，
保持原有输出不变）—— 需要中文可读时显式传 ``ensure_ascii=False``。
"""
from json import dump, load

from zmlx.exts import make_parent
from zmlx.system import warn


def write(path, obj, encoding=None, indent=2, ensure_ascii=True):
    """把一个对象写成 JSON 文件（自动创建父目录）。

    Args:
        path: 目标文件路径。
        obj: 要序列化的对象。
        encoding: 编码，默认 ``'utf-8'``。
        indent: 缩进，默认 2。
        ensure_ascii: 是否把非 ASCII 字符转义成 ``\\uXXXX``，默认 ``True``
            （与标准库 ``json.dump`` 的默认值一致，输出字节不变）。传
            ``False`` 时中文原样写入 UTF-8 文件，文件可直接阅读。
            ⚠️ 两种写法**读回来完全等价**，只影响文件是否可读。

    Returns:
        None

    Notes:
        失败时只发一条警告（``zmlx.system.warn``），不抛异常。
        ⚠️ ``ensure_ascii=False`` 时目标编码必须能表示这些字符：默认 utf-8 没问题；
        显式传 ``encoding='ascii'`` 之类表示不了的窄编码会在写入途中失败
        （``gbk`` 能表示常用汉字，但表示不了 emoji 等）—— 失败处之后的内容不会写入。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes。

    Modified by DeepSeek, 2026-11-28: 新增 ``ensure_ascii`` 参数并透传给
    ``json.dump``；默认 ``True`` 与改造前完全一致（输出字节不变），只是把
    「要中文可读」变成可选的 ``ensure_ascii=False``。
    """
    try:
        make_parent(path)  # 确保父目录存在
        with open(path, 'w',
                  encoding='utf-8' if encoding is None else encoding) as file:
            dump(obj, file, indent=indent, ensure_ascii=ensure_ascii)
    except Exception as err:
        warn(f'write json. err={err}. path={path}')


def read(path, encoding=None, default=None):
    """从 JSON 文件读取对象。

    Args:
        path: 源文件路径。
        encoding: 编码，默认 ``'utf-8'``。
        default: 读取或解析失败时的返回值。

    Returns:
        Any: 解析结果；失败时返回 ``default``，并先发一条警告。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    try:
        with open(path, 'r',
                  encoding='utf-8' if encoding is None else encoding) as file:
            return load(file)
    except Exception as err:
        warn(f'read json. err={err}. path={path}')
        return default
