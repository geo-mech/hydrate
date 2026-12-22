"""公开 API 的**运行时索引**（``python -m zmlx api``）。

为什么需要它：``zmlx`` 顶层导出 300 多个名字，文档分散在 ``ReadMe.md`` 与各模块的
docstring 里；AI 代理或新用户想找「有没有一个能算 X 的函数」，靠读全量源码太慢，
靠猜名字又容易猜错。本模块按名字列出某个包（默认 ``zmlx`` 顶层）的公开函数 / 类 /
子模块，每条带签名、摘要、所属模块与源码位置，并可按正则过滤。

与 ``zmlx.ui.api_index`` 的区别：那个是 **AST 静态扫描** ``gui.*`` 命令表（无头也能
枚举，不 import Qt）；本模块是**运行时反射**，直接 ``import`` 目标模块后用
``inspect`` 取真实签名和 docstring，因此看到的就是当前进程实际能调用的 API。

用法::

    python -m zmlx api                       # 列出 zmlx 顶层公开 API
    python -m zmlx api --module tfc          # 列出 zmlx.tfc 的公开 API
    python -m zmlx api --grep 渗透率          # 按 名字/签名/摘要 的正则过滤（忽略大小写）
    python -m zmlx api --module tfc --grep check --json
    python -m zmlx api tfc.create            # 查看一个函数的完整 docstring
    python -m zmlx api --json tfc.check_seepage

Created by DeepSeek, 2026-12-15
"""

import importlib
import inspect
import json
import os
import pathlib
import re
import sys

_PKG_ROOT = pathlib.Path(__file__).resolve().parent

_USAGE = """用法:
    python -m zmlx api                        列出 zmlx 顶层公开 API
    python -m zmlx api --module tfc           列出子包的公开 API（tfc / fluids / krs ...）
    python -m zmlx api --grep 正则            按名字 / 签名 / 摘要过滤（忽略大小写）
    python -m zmlx api NAME                   查看一个点分路径的完整 docstring（如 tfc.create）
    python -m zmlx api [--module tfc] --json  输出结构化结果

说明: 运行时反射（import 目标模块后 inspect），看到的就是实际能调用的 API；
      列出函数 / 类 / zmlx 子模块 / zmlx 定义的对象（gui 等），不列常量与第三方依赖。
"""


def _normalize_module(module):
    """接受 ``'tfc'`` / ``'zmlx.tfc'`` / ``'zmlx'``，返回完整模块名。"""
    if module is None or str(module).strip() == '':
        return 'zmlx'
    name = str(module).strip()
    if name == 'zmlx' or name.startswith('zmlx.'):
        return name
    return 'zmlx.' + name


def _summary(doc, limit=220):
    """取 docstring 首段并压成一行（超长截断）。"""
    if not doc:
        return ''
    text = inspect.cleandoc(doc).strip()
    if not text:
        return ''
    first = text.split('\n\n', 1)[0]
    text = ' '.join(part.strip() for part in first.splitlines() if part.strip())
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > limit:
        text = text[:limit - 1] + '…'
    return text


def _source_of(value):
    """目标对象的源文件（相对 zmlx 包根，正斜杠）；拿不到时返回空字符串。"""
    try:
        if inspect.ismodule(value):
            file = getattr(value, '__file__', None)
        else:
            file = inspect.getsourcefile(value) or inspect.getfile(value)
    except Exception:  # noqa: BLE001 - 内建 / C 扩展对象没有源文件
        return ''
    if not file:
        return ''
    try:
        path = pathlib.Path(file).resolve()
        try:
            return path.relative_to(_PKG_ROOT).as_posix()
        except ValueError:
            return str(path)
    except Exception:  # noqa: BLE001
        return str(file)


def _entry(name, value):
    """把模块的一个属性整理成一条索引（不认识的类型返回 None）。"""
    if inspect.ismodule(value):
        kind = 'module'
        module_name = getattr(value, '__name__', '')
    elif inspect.isclass(value):
        kind = 'class'
        module_name = getattr(value, '__module__', '') or ''
    elif callable(value):
        kind = 'function'
        module_name = getattr(value, '__module__', '') or ''
    else:
        # zmlx 顶层还有若干重要的对象/单例（gui、app_data …）：类型定义在 zmlx 里才收。
        kind = 'object'
        module_name = getattr(type(value), '__module__', '') or ''
    if not module_name.startswith('zmlx'):
        return None
    try:
        signature = '' if kind in ('module', 'object') else str(inspect.signature(value))
    except Exception:  # noqa: BLE001 - 部分 C 对象没有可读签名
        signature = ''
    return {
        'name': name,
        'kind': kind,
        'signature': signature,
        'summary': _summary(inspect.getdoc(value) or ''),
        'module': module_name,
        'source': _source_of(value),
    }


def list_api(module='zmlx'):
    """列出 ``module`` 的公开 API（函数 / 类 / zmlx 子模块），按名字排序。

    Args:
        module: 模块名；``'tfc'`` 会补成 ``'zmlx.tfc'``，默认 ``'zmlx'``（顶层）。
            模块不存在或 import 失败时抛 ``ImportError``。

    Returns:
        list[dict]: 每条含 ``name`` / ``kind``（function / class / module / object）/
        ``signature``（如 ``'(mesh, **kwargs)'``）/ ``summary``（docstring 首段）/
        ``module``（实际所属模块）/ ``source``（相对 ``zmlx`` 包根的路径）。

    Created by DeepSeek, 2026-12-15
    """
    full_name = _normalize_module(module)
    mod = importlib.import_module(full_name)
    items = []
    for name in dir(mod):
        if name.startswith('_'):
            continue
        try:
            value = getattr(mod, name)
        except Exception:  # noqa: BLE001 - 某个属性的 getter 坏了不影响其它
            continue
        item = _entry(name, value)
        if item is not None:
            items.append(item)
    items.sort(key=lambda item: item['name'])
    return items


def match_api(items, pattern=None):
    """按正则筛选索引条目：在 ``name`` / ``signature`` / ``summary`` / ``module`` 里搜。

    Args:
        items: :func:`list_api` 的结果。
        pattern: 正则字符串或 None（不过滤），忽略大小写。

    Returns:
        list[dict]: 命中的条目；非法正则抛 ``ValueError``。

    Created by DeepSeek, 2026-12-15
    """
    if pattern is None or pattern == '':
        return list(items)
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error as err:
        raise ValueError(f'--grep 不是合法的正则表达式：{err}') from err
    result = []
    for item in items:
        text = ' '.join(str(item.get(key, '')) for key in (
            'name', 'signature', 'summary', 'module'))
        if regex.search(text):
            result.append(item)
    return result


def resolve_api(name, module='zmlx'):
    """按点分路径解析一个公开对象（如 ``'tfc.create'`` / ``'zmlx.tfc.summary'``）。

    Args:
        name: 点分路径。若不以 ``'zmlx'`` 开头，会先按 ``module`` 补全：
            ``resolve_api('create', module='tfc')`` → ``zmlx.tfc.create``；
            ``resolve_api('zmlx.tfc.create')`` 直接使用。
        module: 补全时使用的基础模块（默认 ``'zmlx'``）。

    Returns:
        object: 解析到的对象。

    Raises:
        AttributeError: 路径中某一段不存在。
        ImportError: 基础模块 import 失败。

    Created by DeepSeek, 2026-12-15
    Modified by DeepSeek, 2026-12-22: 中间段允许是尚未导入的子模块（按完整
        前缀 import），修复新进程中 ``--module fluids.co2_lyx create`` 解析失败。
    """
    if not isinstance(name, str) or len(name.strip()) == 0:
        raise ValueError('name must be a non-empty dotted path')
    text = name.strip()
    if not (text == 'zmlx' or text.startswith('zmlx.')):
        base = _normalize_module(module)
        text = base + '.' + text
    parts = text.split('.')
    obj = importlib.import_module(parts[0])
    for index, part in enumerate(parts[1:], start=1):
        if hasattr(obj, part):
            obj = getattr(obj, part)
            continue
        # 父包不一定预先导入全部子模块（新进程里的 fluids.co2_lyx 就是这样）；
        # 点分路径的中间段允许是未导入的子模块，按完整前缀 import 后继续。
        module_name = '.'.join(parts[:index + 1])
        try:
            obj = importlib.import_module(module_name)
        except ModuleNotFoundError as err:
            if err.name == module_name:
                raise AttributeError(
                    f'{text!r} 不存在：找不到属性 {part!r}') from err
            raise
    return obj


def describe_api(name, module='zmlx'):
    """返回一个公开对象的详细信息：在 :func:`list_api` 的字段上再加完整 ``doc``。

    Args:
        name: 点分路径（同 :func:`resolve_api`）。
        module: 补全路径时的基础模块（默认 ``'zmlx'``）。

    Returns:
        dict: ``name`` / ``kind`` / ``signature`` / ``summary`` / ``module`` /
        ``source`` / ``doc``（完整 docstring，没有则为空字符串）。

    Raises:
        AttributeError: 路径不存在。

    Created by DeepSeek, 2026-12-15
    """
    obj = resolve_api(name, module=module)
    if inspect.ismodule(obj):
        kind = 'module'
        module_name = getattr(obj, '__name__', '')
    elif inspect.isclass(obj):
        kind = 'class'
        module_name = getattr(obj, '__module__', '') or ''
    else:
        kind = 'function' if callable(obj) else 'object'
        module_name = (getattr(obj, '__module__', '') or
                       getattr(type(obj), '__module__', '') or '')
    try:
        signature = '' if kind == 'module' else str(inspect.signature(obj))
    except Exception:  # noqa: BLE001
        signature = ''
    doc = inspect.getdoc(obj) or ''
    return {
        'name': name,
        'kind': kind,
        'signature': signature,
        'summary': _summary(doc),
        'module': module_name,
        'source': _source_of(obj),
        'doc': doc,
    }


def main(argv=None):
    """``python -m zmlx api`` 的入口，返回进程退出码。

    Args:
        argv: 参数列表（不含命令名 ``api``）；None 表示用 ``sys.argv[1:]``。

    Returns:
        int: 0 成功；1 名字不存在；2 参数 / 正则 / 模块错误。

    Created by DeepSeek, 2026-12-15
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, 'reconfigure'):
            continue
        try:
            if stream.isatty():
                stream.reconfigure(errors='replace')
            else:
                stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:  # noqa: BLE001
            pass

    as_json = False
    pattern = None
    module = 'zmlx'
    names = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ('-h', '--help'):
            print(_USAGE)
            return 0
        if arg == '--json':
            as_json = True
        elif arg in ('--grep', '-g'):
            if index + 1 >= len(argv):
                print('错误：--grep 后面要跟一个正则表达式', file=sys.stderr)
                return 2
            pattern = argv[index + 1]
            index += 1
        elif arg in ('--module', '-m'):
            if index + 1 >= len(argv):
                print('错误：--module 后面要跟一个模块名（如 tfc）', file=sys.stderr)
                return 2
            module = argv[index + 1]
            index += 1
        elif arg.startswith('-'):
            print(f'未知参数：{arg}\n', file=sys.stderr)
            print(_USAGE, file=sys.stderr)
            return 2
        else:
            names.append(arg)
        index += 1

    if len(names) > 0:
        try:
            info = describe_api(names[0], module=module)
        except (AttributeError, ImportError, ValueError) as err:
            print(f'错误：{err}', file=sys.stderr)
            return 1
        if as_json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0
        header = info['name']
        if info['kind'] != 'module':
            header += info['signature']
        print(f"{info['kind']}: {header}")
        if info['module']:
            print(f"module: {info['module']}")
        if info['source']:
            print(f"source: zmlx/{info['source']}")
        print()
        print(info['doc'] or '（没有 docstring）')
        return 0

    try:
        items = list_api(module)
        items = match_api(items, pattern)
    except (ImportError, ValueError) as err:
        print(f'错误：{err}', file=sys.stderr)
        return 2

    if as_json:
        payload = {'count': len(items), 'module': _normalize_module(module),
                   'items': items}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f'共 {len(items)} 条（模块 {_normalize_module(module)}'
          + (f'，过滤条件 {pattern!r}' if pattern else '') + '）')
    for item in items:
        sig = item['signature']
        if len(sig) > 56:
            sig = sig[:53] + '...)'
        summary = item['summary']
        if len(summary) > 70:
            summary = summary[:69] + '…'
        print(f"{item['kind']:<8} {item['name']}{sig:<58} {summary}")
    print()
    print('说明：完整参数与返回值以源码 docstring 为准 —— 用 `python -m zmlx api NAME` 查看全文。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
