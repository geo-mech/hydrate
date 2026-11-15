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
"""

import os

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
        if isinstance(desc, str):
            if len(desc) > 0:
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
