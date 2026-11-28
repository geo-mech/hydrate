"""JSON 扩展读写（增强的错误处理）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""
from json import dump, load

from zmlx.exts import make_parent
from zmlx.system import warn


def write(path, obj, encoding=None, indent=2):
    """把一个对象写成 JSON 文件（自动创建父目录）。

    Args:
        path: 目标文件路径。
        obj: 要序列化的对象。
        encoding: 编码，默认 ``'utf-8'``。
        indent: 缩进，默认 2。

    Returns:
        None

    Notes:
        失败时只发一条警告（``zmlx.system.warn``），不抛异常。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes。
    """
    try:
        make_parent(path)  # 确保父目录存在
        with open(path, 'w',
                  encoding='utf-8' if encoding is None else encoding) as file:
            dump(obj, file, indent=indent)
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
