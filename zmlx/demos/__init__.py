"""可运行的示例案例（``zmlx.demos``）.

⚠️ **本目录 2026-10-16 由 ``zmlx.demo`` 改名为 ``zmlx.demos``**
（与 ``algs`` / ``utils`` / ``fluids`` / ``reactions`` / ``geometries`` / ``meshes`` / ``seepage_meshes`` / ``scripts`` / ``krs`` 等一批包统一用**复数**目录名 ——
本目录装的是**一堆可运行的案例**，复数才是它实际的形态）。

⚠️ **旧名 ``zmlx.demo`` 只保留了「最小垫片」**（导入即发 :class:`DeprecationWarning`，
**2027-10-16 删除**）—— 那只是过渡，**将来一定会删**，所以来历记在这里（新家）。

⚠️ 为什么旧名是"**最小**"垫片：本目录下绝大多数是**顶层的可运行案例**，不是给人 import
的库代码 —— 实测 154 个模块里**只有 4 个**被 import 过。为一个没人 import 的包留 180 个
转发文件，只会让人误以为 demo 是被大量依赖的库；最终只给**确有外部引用**的模块留了转发。

Modified by DeepSeek, 2026-10-16: 包名由 ``zmlx.demo`` 改为 ``zmlx.demos``.

Modified by DeepSeek, 2026-11-15: ``list_demo_files`` 支持手动添加的 demo（``app_data``
环境变量 ``demo_extra_files``）；新增 ``add_demo_file`` / ``remove_demo_file``。

Modified by DeepSeek, 2026-12-15: 新增 ``find_demos`` —— 按关键词检索 demo（搜
``desc`` / 相对路径 / 模块文档 / 入口函数签名 / 写法标注），并返回结构化 dict 供
AI 代理与 ``python -m zmlx find_demo`` 使用；``list_demo_files`` 的返回不变。
"""

import ast
import os
import re

from zmlx.algs import code_config, list_files
from zmlx.exts import SelfPath, app_data

get_path = SelfPath(__file__)

#: 手动添加的 demo 列表所用的 ``app_data`` 环境变量键（一行一个绝对路径）.
_KEY = 'demo_extra_files'


def _read_extra_files():
    """读 ``app_data`` 里的手动 demo 列表（原样，一行一个）.

    Created by DeepSeek, 2026-11-15.
    """
    text = app_data.getenv(_KEY, encoding='utf-8', default='') or ''
    return text.splitlines()


def _write_extra_files(files):
    """把手动 demo 列表写回 ``app_data``（一行一个）.

    Created by DeepSeek, 2026-11-15.
    """
    app_data.setenv(_KEY, '\n'.join(files), encoding='utf-8')


def list_demo_files():
    """
    列出demo文件的路径和说明

    除自动扫描本目录外，还会追加 ``app_data`` 环境文件 ``demo_extra_files`` 里
    手动添加的 demo（一行一个绝对路径；相对路径与不存在的文件跳过）。
    写入用 :func:`add_demo_file` / :func:`remove_demo_file`，或直接 ``app_data.setenv``。

    修改记录:
        Modified by DeepSeek, 2026-11-15: 在自动扫描之后追加手动添加的 demo —— 读
        ``app_data`` 的 ``demo_extra_files``（一行一个绝对路径），只返回存在且为
        ``.py`` 的文件，并按路径去重；自动扫描逻辑与返回结构
        ``[[绝对路径, 说明], ...]`` 都不变。
    """
    files = list_files(get_path(), exts=['.py'])
    results = []
    for file in files:
        if '__Trash' in file or 'debugging' in file:
            continue
        cfg = code_config(path=file, encoding='utf-8')
        desc = cfg.get('desc', '')
        if isinstance(desc, str) and len(desc) > 0:
            results.append([file, desc])
    paths = {os.path.normcase(file) for file, _ in results}
    for file in _read_extra_files():
        file = file.strip()
        if not os.path.isabs(file) or not os.path.isfile(file):
            continue
        if not file.lower().endswith('.py'):
            continue
        if os.path.normcase(file) in paths:
            continue
        paths.add(os.path.normcase(file))
        desc = code_config(path=file, encoding='utf-8').get('desc', '')
        results.append([file, desc if isinstance(desc, str) else ''])
    return results


def _read_demo_details(path):
    """从 demo 源文件取模块文档首段与入口签名；解析失败时返回空字符串。

    只做 ``ast.parse``，不 import / exec 这个 demo（demo 可能有副作用）。

    Created by DeepSeek, 2026-12-15
    """
    doc = ''
    main_signature = ''
    create_signature = ''
    try:
        with open(path, 'r', encoding='utf-8-sig') as handle:
            tree = ast.parse(handle.read())
    except Exception:  # noqa: BLE001 - 读不了/解析不了不影响检索
        return doc, main_signature, create_signature
    try:
        text = ast.get_docstring(tree) or ''
        paragraph = text.strip().split('\n\n', 1)[0]
        doc = ' '.join(part.strip() for part in paragraph.splitlines() if part.strip())
    except Exception:  # noqa: BLE001
        doc = ''
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name not in ('main', 'create'):
            continue
        try:
            signature = f'{node.name}({ast.unparse(node.args)})'
        except Exception:  # noqa: BLE001
            continue
        if node.name == 'main':
            main_signature = signature
        else:
            create_signature = signature
    return doc, main_signature, create_signature


def _demo_info(path, desc):
    """把一个 demo 的路径与描述整理成可检索、可 JSON 序列化的 dict。

    Created by DeepSeek, 2026-12-15
    """
    root = get_path()
    try:
        relative = os.path.relpath(path, root)
    except Exception:  # noqa: BLE001
        relative = path
    relative = relative.replace(os.sep, '/')
    if relative.startswith('../') or relative == '..':
        category = os.path.basename(os.path.dirname(path))
    else:
        category = relative.split('/', 1)[0] if '/' in relative else ''
    doc, main_signature, create_signature = _read_demo_details(path)
    info = {
        'path': path,
        'relpath': relative,
        'category': category,
        'desc': desc,
        'doc': doc,
        'main_signature': main_signature,
        'create_signature': create_signature,
    }
    try:
        cfg = code_config(path=path, encoding='utf-8')
    except Exception:  # noqa: BLE001
        cfg = {}
    for key in ('api', 'legacy', 'style'):
        value = cfg.get(key)
        if isinstance(value, str) and len(value) > 0:
            info[key] = value
    return info


def find_demos(keyword=None, *, regex=False, case_sensitive=False):
    """按关键词检索 demo，返回结构化结果（不打开界面、不 import demo 源码）。

    每条结果是一个 dict：``path``（绝对路径）、``relpath``（相对 demo 根目录，正斜杠）、
    ``category``（子目录）、``desc``（``# ** desc`` 原文）、``doc``（模块 docstring
    首段）、``main_signature`` / ``create_signature``（顶层同名函数的签名，有则给），
    以及可选的 ``api`` / ``legacy`` / ``style`` 标注。

    Args:
        keyword: 检索词。默认按空白拆成多个词，**全部**都命中才算匹配（不区分大小写）；
            搜索范围是 ``relpath`` / ``desc`` / ``doc`` / 两个签名 / 写法标注。
            None 或空字符串表示不过滤（返回全部）。
        regex: 为 True 时把 ``keyword`` 当作正则表达式，任一字段命中即可（忽略大小写，
            除非 ``case_sensitive=True``）。
        case_sensitive: 为 True 时区分大小写。

    Returns:
        list[dict]: 按 ``relpath`` 排序的匹配结果；没有匹配时返回空列表。

    示例::

        from zmlx.demos import find_demos

        for item in find_demos('水合物 降压'):
            print(item['relpath'], '|', item['desc'])

        for item in find_demos(r'flow_1ph/.+darcy', regex=True):
            print(item['path'])

    Note:
        命令行的等价入口: ``python -m zmlx find_demo 关键词 [--json] [--regex]``。
        这里是**动态扫描**，不维护静态索引文件 —— 新增 demo 后无需额外生成步骤。

    Created by DeepSeek, 2026-12-15
    Modified by DeepSeek, 2026-12-22: ``case_sensitive=True`` 时关键词不再
        ``casefold``（否则大写的 ``NIST`` 会变成 ``nist``，在保留大小写的
        haystack 中永远匹配不到）。
    """
    if keyword is not None and not isinstance(keyword, str):
        raise TypeError(f'keyword must be str or None, got {type(keyword).__name__}')

    pattern = None
    terms = []
    if isinstance(keyword, str) and len(keyword.strip()) > 0:
        if regex:
            flags = 0 if case_sensitive else re.IGNORECASE
            pattern = re.compile(keyword, flags)
        else:
            if case_sensitive:
                terms = [term for term in keyword.split() if term]
            else:
                terms = [term.casefold() for term in keyword.split() if term]

    results = []
    for path, desc in list_demo_files():
        info = _demo_info(path, desc)
        fields = [
            info['relpath'], info['desc'], info['doc'],
            info['main_signature'], info['create_signature'],
            info.get('api', ''), info.get('legacy', ''), info.get('style', ''),
        ]
        haystack = '\n'.join(str(field) for field in fields if field)
        if pattern is not None:
            matched = pattern.search(haystack) is not None
        elif len(terms) > 0:
            folded = haystack if case_sensitive else haystack.casefold()
            matched = all(term in folded for term in terms)
        else:
            matched = True
        if matched:
            results.append(info)
    results.sort(key=lambda item: item['relpath'])
    return results


def add_demo_file(path):
    """把手动 demo 加进 ``app_data`` 环境变量（相对路径会转成绝对路径）.

    ⚠️ 只写配置，不检查文件是否存在 —— 不存在时 :func:`list_demo_files` 不会
    返回它。

    Created by DeepSeek, 2026-11-15.
    """
    path = os.path.abspath(path)
    files = _read_extra_files()
    if any(os.path.normcase(file.strip()) == os.path.normcase(path)
           for file in files):
        return
    files.append(path)
    _write_extra_files(files)


def remove_demo_file(path):
    """从 ``app_data`` 环境变量里移除一个手动 demo.

    只改这份手动列表：自动扫描到的 demo 不受影响（即使它也在列表里，删掉后
    仍然会出现）。

    Returns:
        bool: True 表示确实删掉了一行；False 表示列表里没有这一项。

    Created by DeepSeek, 2026-11-15.
    """
    path = os.path.normcase(os.path.abspath(path))
    files = _read_extra_files()
    kept = [file for file in files if os.path.normcase(file.strip()) != path]
    if len(kept) != len(files):
        _write_extra_files(kept)
        return True
    return False


def test():
    files = list_demo_files()
    folder = get_path()
    for idx in range(len(files)):
        file, desc = files[idx]
        print(idx, os.path.relpath(file, folder), desc)


if __name__ == '__main__':
    test()
