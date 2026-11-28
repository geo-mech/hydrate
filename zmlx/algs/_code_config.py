"""代码配置管理器（自动从脚本中提取注释配置）.

Modified by Claude, 2026-08-12
"""

from typing import Any, Dict, List, Optional

from zmlx.algs._extract_comments import extract_comments


def code_config(path: Optional[str] = None, encoding: Optional[str] = None, text: Optional[str] = None,
                line_by_line: bool = False) -> Dict[str, Any]:
    """提取脚本中以 ``# **`` 开头的注释，并按 Python 代码执行成配置字典。

    Args:
        path: 脚本路径；只有 ``text`` 为 None 时才读文件（按 UTF-8）。
        encoding: 读文件时的编码，默认 ``'utf-8'``。
        text: 直接给定脚本内容（优先于 ``path``）。
        line_by_line: 为 True 时**逐行** ``exec``；为 False（默认）时把所有配置行拼成
            一段代码再 ``exec``，因此可以写跨行的元组/字典。

    Returns:
        dict: 由 ``# **`` 后面的代码执行后产生的变量组成的字典；没有配置、或读不到
        文件时返回 ``{}``。

    Notes:
        ``exec`` 的异常只 ``print`` 出来、不抛出，所以配置写错时得到的是**部分
        结果**。

    Modified by DeepSeek, 2026-11-20: 修正 line_by_line 的默认值（原写默认 True，实际
    是 False），并补 Args/Returns/Notes。
    """
    if text is None and path is not None:
        from zmlx.io.text import read_text
        text = read_text(
            path=path,
            encoding='utf-8' if encoding is None else encoding,
            default=None)

    if text is None:
        return {}

    comments: List[str] = extract_comments(text)
    config = {}

    code_text = ""
    for line in comments:
        line = line.strip()
        if len(line) >= 4 and line[0: 4] == '# **':
            if line_by_line:
                try:
                    exec(line[4:].strip(), None, config)
                except Exception as e:
                    print(e)
            else:
                code_text += line[4:].strip() + '\n'

    if not line_by_line and len(code_text) > 0:
        try:
            exec(code_text, None, config)
        except Exception as e:
            print(e)

    return config


def test():
    text = """
    # ** desc = 'The description'
    # ** area = 1
    # ** text = ("x"
    # **        "y")
    """
    cfg = code_config(text=text)
    print(cfg)


if __name__ == '__main__':
    test()
