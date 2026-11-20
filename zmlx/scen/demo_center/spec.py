"""demo 的**界面配置**（spec）：从 demo 文件里拆出来的视图层代码与元数据.

一个 demo 的界面配置放在::

    zmlx/scen/demo_center/specs/<相对 zmlx/demos 的路径>.py

路径与 demo 一一对应（例如 ``demos/flow_1ph/two_cells.py`` 对应
``specs/flow_1ph/two_cells.py``）。**spec 存在 = 这个 demo 有参数界面**，因此 demo
里不再需要 ``# ** has_option = True``。

spec 里可以写（全部可选）：

- ``# ** caption = '...'``：标签页标题；
- ``# ** icon = ...``：图标（图标名 / 路径 / ``base64:`` 文本）；
- ``# ** tip = '...'``：标签页悬停提示；
- ``# ** entry = 'main'``：入口函数名（默认 ``main``）；
- ``OPTIONS = {参数名: dict(label=..., unit=..., group=..., range=..., style=...)}``：
  显示信息；
- ``def draw_sketch(options)`` / ``def hint(options)``：两个可选钩子。

⚠️ **spec 只描述「怎么显示」，不写默认值**：默认值仍然只有 demo 入口函数签名一个
来源（写了 ``default`` 会直接报错，避免出现第二份默认值）。

⚠️ **扫描阶段只读 ``# **`` 注释，不 import spec**（``read_meta``）；只有真正打开
参数界面时才 import（``load``）。所以 spec 的顶层代码也要保持 import 安全，重活
（matplotlib / numpy 的大块计算）放到钩子函数里面。

⚠️ spec 不得 import ``zmlx.scen.demo_center`` 的其它模块 —— 依赖方向永远是
``demo_center`` → ``demos``，反向会成环。

Created by DeepSeek, 2026-11-19.
"""

import importlib
import os

from zmlx.algs import code_config
from zmlx.demos import get_path

#: 界面配置根目录（与 ``zmlx/demos`` 的目录结构镜像）。
SPEC_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'specs')

#: spec 模块的导入前缀。
_PACKAGE = 'zmlx.scen.demo_center.specs'


def spec_path_of(demo_path):
    """demo 文件 → 它的界面配置路径；没有配置时返回 ``None``.

    Args:
        demo_path: demo 文件的绝对路径。

    Returns:
        str | None: 存在的 spec 文件绝对路径；demo 不在 ``zmlx/demos`` 下、
        或者没有对应的 spec 时返回 ``None``。

    Created by DeepSeek, 2026-11-19.
    """
    if not isinstance(demo_path, str) or not demo_path.lower().endswith('.py'):
        return None
    demo_root = os.path.abspath(get_path())
    path = os.path.abspath(demo_path)
    if not os.path.isfile(path):
        return None
    rel = os.path.relpath(path, demo_root)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return None
    spec_path = os.path.join(SPEC_ROOT, rel)
    return spec_path if os.path.isfile(spec_path) else None


def demo_rel_of(spec_path):
    """界面配置路径 → 对应 demo 的相对路径（``/`` 分隔，含 ``.py``）.

    Args:
        spec_path: spec 文件路径。

    Returns:
        str | None: 如 ``'flow_1ph/two_cells.py'``；不在 spec 根目录下时返回
        ``None``。

    Created by DeepSeek, 2026-11-19.
    """
    if not isinstance(spec_path, str):
        return None
    rel = os.path.relpath(os.path.abspath(spec_path), SPEC_ROOT)
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        return None
    if not rel.lower().endswith('.py'):
        return None
    return rel.replace(os.sep, '/')


def spec_paths():
    """列出全部界面配置文件的绝对路径（跳过 ``__init__.py`` / ``__pycache__``）.

    Returns:
        list[str]: 按路径排序的 spec 文件。

    Created by DeepSeek, 2026-11-19.
    """
    result = []
    for dirpath, dirnames, filenames in os.walk(SPEC_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d != '__pycache__')
        for filename in sorted(filenames):
            if filename == '__init__.py' or not filename.endswith('.py'):
                continue
            result.append(os.path.join(dirpath, filename))
    return sorted(result)


def read_meta(demo_path):
    """只读 spec 的 ``# **`` 注释（**不 import**），供扫描 / 列表面板使用.

    Args:
        demo_path: demo 文件路径（绝对路径；相对路径按当前工作目录解析）。

    Returns:
        dict | None: ``{'path', 'caption', 'icon', 'tip', 'entry'}``；没有 spec 时
        返回 ``None``。字段缺省为 ``''`` / ``None``。

    Created by DeepSeek, 2026-11-19.
    """
    spec_path = spec_path_of(demo_path)
    if spec_path is None:
        return None
    try:
        cfg = code_config(path=spec_path, encoding='utf-8')
    except Exception as err:  # noqa: BLE001 —— 扫描阶段不能因为一个坏 spec 整体失败
        print(f'读取界面配置失败：{spec_path}（{err}）')
        cfg = {}
    return {
        'path': spec_path,
        'caption': _text(cfg.get('caption')),
        'icon': _text(cfg.get('icon')),
        'tip': _text(cfg.get('tip')),
        'entry': _text(cfg.get('entry')) or None,
    }


def load(demo_path):
    """import 一个 demo 的界面配置模块（**打开参数界面时**才调用）.

    Args:
        demo_path: demo 文件路径。

    Returns:
        module | None: spec 模块；没有 spec 时返回 ``None``。

    Raises:
        ImportError: spec 存在但导入失败（语法错误 / 顶层代码抛异常）。

    Created by DeepSeek, 2026-11-19.
    """
    spec_path = spec_path_of(demo_path)
    if spec_path is None:
        return None
    rel = demo_rel_of(spec_path)
    name = _PACKAGE + '.' + rel[:-3].replace('/', '.')
    try:
        return importlib.import_module(name)
    except Exception as err:  # noqa: BLE001 —— 统一转成带路径的 ImportError
        raise ImportError(
            f'导入 demo 界面配置失败：{spec_path}（{err}）') from err


def check_all(verbose=True):
    """自检全部 spec：有没有对应 demo、参数名是否对得上、钩子能否用默认参数调用.

    Args:
        verbose: 为 ``True`` 时打印每个 spec 的结果。

    Returns:
        list[str]: 问题列表；空列表表示全部通过。

    ⚠️ 会 ``import`` 全部 spec + 对应 demo，只在手动自检时调用。

    Created by DeepSeek, 2026-11-19.
    """
    from zmlx.demos import list_demo_files
    from zmlx.scen.demo_center.demo_opts import load_demo

    demo_root = os.path.abspath(get_path())
    problems = []
    specs = spec_paths()
    for spec_path in specs:
        rel = demo_rel_of(spec_path)
        if rel is None:
            problems.append(f'{spec_path}: 不在 specs 根目录下，无法映射 demo')
            continue
        demo_path = os.path.join(demo_root, rel)
        if not os.path.isfile(demo_path):
            problems.append(f'{spec_path}: 对应的 demo 不存在（{rel}）')
            continue
        try:
            case = load_demo(rel)
            if case is None:
                problems.append(f'{spec_path}: load_demo 返回 None')
                continue
            defaults = {name: item['default']
                        for name, item in case.options.items()}
            if case.sketch is not None:
                # 真画一次：只调用 sketch(options) 拿到的是闭包，参数名写错要到
                # on_figure(fig) 里才暴露。
                from matplotlib.figure import Figure

                on_figure = case.sketch(defaults)
                on_figure(Figure(figsize=(2.4, 2.4), dpi=50))
            if case.hint is not None:
                text = case.hint(defaults)
                if not isinstance(text, str):
                    problems.append(f'{spec_path}: hint 返回的不是 str')
            if verbose:
                print(f'[ok] {rel:50s} options={len(case.options):2d} '
                      f'sketch={case.sketch is not None} '
                      f'hint={case.hint is not None}')
        except Exception as err:  # noqa: BLE001 —— 自检要把所有问题收集完
            problems.append(f'{spec_path}: {err}')

    # 旧路径（demo 里仍写 has_option）的迁移进度：仅提示，不算问题。
    legacy = 0
    for path, _desc in list_demo_files():
        if spec_path_of(path) is not None:
            continue
        cfg = code_config(path=path, encoding='utf-8')
        if bool(cfg.get('has_option', False)):
            legacy += 1
    if verbose:
        print(f'\nspec {len(specs)} 个；仍走旧路径（demo 内 has_option）的 {legacy} 个')
        if problems:
            print(f'问题 {len(problems)} 个：')
            for item in problems:
                print('  - ' + item)
        else:
            print('全部通过')
    return problems


def _text(value):
    """元数据值 → 去首尾空白的字符串；不是字符串时返回 ``''``."""
    return value.strip() if isinstance(value, str) else ''


if __name__ == '__main__':
    raise SystemExit(1 if check_all() else 0)
