"""无界面枚举 ``gui`` 命令表（静态扫描源码，不需要 Qt，也不需要打开界面）.

问题：命令表是**运行时**拼出来的（``MainWindow`` 公开方法自动注册 + ``add_func`` +
插件 / 脚本），所以无头模式下 ``gui.list_all()`` 返回 ``None`` —— AI 代理和纯脚本环境
拿不到「一共有哪些 ``gui.xxx``」。本模块用 :mod:`ast` 直接扫源码，产出同样的名字清单
（带签名、摘要、来源文件），供 ``python -m zmlx gui_api`` 使用。

扫描来源（按运行时注册顺序，后者覆盖前者）::

    gui_api    GuiApi 自带（add_func / get_func / list_all / channel_n / call）
    standard   标准对话框（information / question / get_* …）
    method     MainWindow 的公开方法（__init_gui_api 自动注册）
    bridge     main.py 里显式转接 / 别名（close / status / start / title / resize …）
    plugin     setups / plugins / scen 里的 gui.add_func('名字', ...)

⚠️ **它是「静态近似」，不是命令表的第二真相**：

- 只有 ``add_func('字面量', ...)`` 扫得到；``add_func(变量, ...)`` 扫不出（计入
  ``dynamic`` 并在输出里提示）；
- 说明文字取自 docstring，与运行时 ``inspect.getdoc`` 读取的是同一份；解析不到时留空；
- 同名命令按上面的顺序后者覆盖前者（与 ``add_func`` 的实际行为一致），但多个插件注册
  同名命令时谁最后跑取决于插件优先级，静态扫描无法得知 —— ``sources`` 会列出全部位置。

Created by DeepSeek, 2026-12-12: 新增（``python -m zmlx gui_api``）。
"""

import ast
import json
import pathlib
import re
import sys
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

_UI_DIR = pathlib.Path(__file__).resolve().parent
_SCEN_DIR = _UI_DIR.parent / 'scen'
_PKG_ROOT = _UI_DIR.parent

#: 同名命令的覆盖顺序（越小越先注册，大者覆盖小者）.
_KIND_ORDER = {'gui_api': 1, 'standard': 2, 'method': 3, 'bridge': 4, 'plugin': 5}

#: 文本输出里显示的来源标签.
_KIND_LABEL = {
    'gui_api': 'gui_api',
    'standard': 'dialog',
    'method': 'method',
    'bridge': 'bridge',
    'plugin': 'plugin',
}

_USAGE = """用法:
    python -m zmlx gui_api                 # 列出全部 gui 命令（一行一条）
    python -m zmlx gui_api --json          # JSON（名字 / 签名 / 摘要 / 来源）
    python -m zmlx gui_api --grep 关键字    # 对名字、签名、摘要做正则过滤

    ⚠️ 静态扫描：不打开界面、不 import Qt；只认 add_func('字面量', ...) 与
    常见的 for + add_func 注册写法。
    完整说明以源码 docstring 为准（GUI 里的「GUI 接口」页只是它的渲染器）。
"""


def _parse(path: pathlib.Path) -> Optional[ast.AST]:
    """读并解析一个 Python 文件；读不出 / 语法错时返回 ``None``（不中断整体扫描）。"""
    try:
        text = path.read_text(encoding='utf-8-sig')
        return ast.parse(text, filename=str(path))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None


def _summary(node: Optional[ast.AST], limit: int = 160) -> str:
    """取 docstring 的第一段，压成一行（解析不到返回空串）."""
    if node is None:
        return ''
    doc = ast.get_docstring(node) or ''
    doc = doc.strip()
    if not doc:
        return ''
    first = doc.split('\n\n', 1)[0]
    text = ' '.join(part.strip() for part in first.splitlines() if part.strip())
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:limit]


def _signature(node: Optional[ast.AST]) -> str:
    """取函数签名（去掉 ``self`` / ``cls``，带括号）；失败返回空串."""
    if node is None:
        return ''
    try:
        text = ast.unparse(node.args)  # type: ignore[attr-defined]
    except Exception:
        return ''
    for prefix in ('self, ', 'cls, '):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    else:
        if text in ('self', 'cls'):
            text = ''
    return f'({text})'


def _parents(tree: ast.AST) -> Dict[int, ast.AST]:
    """建立 子节点 id → 父节点 的映射（用来找「这条调用在哪个函数里」）."""
    result: Dict[int, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            result[id(child)] = parent
    return result


def _nearest_function(node: ast.AST, parents: Dict[int, ast.AST]) -> Optional[ast.AST]:
    """从 ``node`` 往上找最近的函数定义（找不到返回 ``None``）."""
    current = parents.get(id(node))
    while current is not None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return current
        current = parents.get(id(current))
    return None


def _find_class(tree: ast.AST, name: str) -> Optional[ast.ClassDef]:
    for node in getattr(tree, 'body', []):
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    return None


def _find_method(cls: Optional[ast.ClassDef], name: str) -> Optional[ast.FunctionDef]:
    if cls is None:
        return None
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    return None


def _direct_functions(node: ast.AST) -> Dict[str, ast.FunctionDef]:
    """一个函数 / 类**直接**定义的子函数（不含更深层），用于解析局部名字."""
    result: Dict[str, ast.FunctionDef] = {}
    for child in getattr(node, 'body', []):
        if isinstance(child, ast.FunctionDef):
            result.setdefault(child.name, child)
    return result


def _is_property(node: ast.FunctionDef) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name) and target.id in ('property', 'cached_property'):
            return True
        if isinstance(target, ast.Attribute) and target.attr in ('property', 'cached_property'):
            return True
    return False


def _lookup_assign(index: '_Index', name: str, call: ast.AST,
                   path: pathlib.Path) -> Optional[ast.AST]:
    """按「当前函数 → 外层函数 → 模块」的顺序找 ``name`` 被赋的值（静态近似）."""
    current = _nearest_function(call, index.parents[path])
    while current is not None:
        found = index.local_assigns.get(id(current), {}).get(name)
        if found is not None:
            return found
        current = _nearest_function(current, index.parents[path])
    return index.module_assigns.get(path, {}).get(name)


def _iter_pairs(index: '_Index', node: ast.AST, call: ast.AST,
                path: pathlib.Path, depth: int = 0) -> List[Tuple[ast.AST, ast.AST]]:
    """把 ``for`` 的迭代对象解析成 ``[(键, 值)]``.

    支持四种写法：二元组列表 / 字典字面量 / 模块或局部变量（列表 / 字典）/ ``dict.items()``。
    解析不了返回空列表（由调用方计入 ``dynamic``）。
    """
    if depth > 4:
        return []
    if isinstance(node, (ast.List, ast.Tuple)):
        return [(elt.elts[0], elt.elts[1]) for elt in node.elts
                if isinstance(elt, ast.Tuple) and len(elt.elts) == 2]
    if isinstance(node, ast.Dict):
        return list(zip(node.keys, node.values))
    if isinstance(node, ast.Name):
        value = _lookup_assign(index, node.id, call, path)
        if value is not None and value is not node:
            return _iter_pairs(index, value, call, path, depth + 1)
        return []
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr == 'items' and isinstance(node.func.value, ast.Name):
        value = _lookup_assign(index, node.func.value.id, call, path)
        if isinstance(value, ast.Dict):
            return list(zip(value.keys, value.values))
    return []


def _const_str(index: '_Index', node: ast.AST, call: ast.AST,
               path: pathlib.Path, depth: int = 0) -> Optional[str]:
    """把 ``'名字'`` / 模块常量 / 局部常量解析成字符串（解析不了返回 ``None``）."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and depth < 4:
        value = _lookup_assign(index, node.id, call, path)
        if value is not None and value is not node:
            return _const_str(index, value, call, path, depth + 1)
    return None


def _loop_registrations(index: '_Index', tree: ast.AST,
                        path: pathlib.Path) -> List[Tuple[str, ast.AST, ast.AST]]:
    """识别 ``for key, func in ...: add_func(key, func)`` 这种注册写法.

    ``main.py`` 的 ``reg_file_type`` / ``edit_in_tab``、``realtime_plot`` 的 ``rtp_*``、
    ``plugin_placeholders`` 的占位表都是这么注册的 —— 名字不是字面量，普通的
    ``add_func`` 扫描会漏掉。

    Returns:
        list[tuple]: ``(命令名, 值节点, 调用节点)``。
    """
    found: List[Tuple[str, ast.AST, ast.AST]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.For):
            continue
        if not isinstance(node.target, ast.Tuple) or len(node.target.elts) != 2:
            continue
        names = [elt.id for elt in node.target.elts if isinstance(elt, ast.Name)]
        if len(names) != 2:
            continue
        key_name, func_name = names
        pairs = _iter_pairs(index, node.iter, node, path)
        if not pairs:
            continue
        matching = None
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            if not (isinstance(sub.func, ast.Attribute) and sub.func.attr == 'add_func'):
                continue
            if len(sub.args) < 2:
                continue
            first, second = sub.args[0], sub.args[1]
            if not (isinstance(first, ast.Name) and first.id == key_name):
                continue
            if not (isinstance(second, ast.Name) and second.id == func_name):
                continue
            matching = sub
            break
        if matching is None:
            continue
        for key, value in pairs:
            name = _const_str(index, key, matching, path)
            if name:
                found.append((name, value, matching))
    return found


class _Index:
    """一次扫描得到的源码索引：模块级函数、局部函数、类方法、全局名字、赋值."""

    def __init__(self):
        self.files: List[Tuple[pathlib.Path, ast.AST]] = []
        self.module_defs: Dict[pathlib.Path, Dict[str, ast.AST]] = {}
        self.local_defs: Dict[int, Dict[str, ast.FunctionDef]] = {}
        self.module_assigns: Dict[pathlib.Path, Dict[str, ast.AST]] = {}
        self.local_assigns: Dict[int, Dict[str, ast.AST]] = {}
        self.class_methods: Dict[str, Dict[str, ast.FunctionDef]] = {}
        self.global_hits: Dict[str, List[Tuple[pathlib.Path, ast.AST]]] = {}
        self.parents: Dict[pathlib.Path, Dict[int, ast.AST]] = {}

    def rel(self, path: pathlib.Path) -> str:
        try:
            return str(path.relative_to(_PKG_ROOT.parent)).replace('\\', '/')
        except ValueError:
            return str(path).replace('\\', '/')

    def method(self, name: str) -> Optional[ast.FunctionDef]:
        for cls_name in ('MainWindow', 'GuiApi'):
            found = self.class_methods.get(cls_name, {}).get(name)
            if found is not None:
                return found
        for methods in self.class_methods.values():
            found = methods.get(name)
            if found is not None:
                return found
        return None

    def global_function(self, name: str):
        hits = self.global_hits.get(name) or []
        if not hits:
            return None
        # 优先 zmlx/ui（插件最常引用它），再按路径排序，保证结果确定
        hits = sorted(hits, key=lambda item: (0 if _UI_DIR in item[0].parents else 1, str(item[0])))
        return hits[0]


@lru_cache(maxsize=1)
def _index() -> _Index:
    index = _Index()
    roots = [_UI_DIR]
    if _SCEN_DIR.is_dir():
        roots.append(_SCEN_DIR)
    for root in roots:
        for path in sorted(root.rglob('*.py')):
            if '__pycache__' in path.parts:
                continue
            tree = _parse(path)
            if tree is None:
                continue
            index.files.append((path, tree))
            index.parents[path] = _parents(tree)
            module_defs: Dict[str, ast.AST] = {}
            module_assigns: Dict[str, ast.AST] = {}
            for node in getattr(tree, 'body', []):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    module_defs.setdefault(node.name, node)
                    index.global_hits.setdefault(node.name, []).append((path, node))
                elif isinstance(node, ast.ClassDef):
                    methods: Dict[str, ast.FunctionDef] = {}
                    for sub in node.body:
                        if isinstance(sub, ast.FunctionDef):
                            methods.setdefault(sub.name, sub)
                    index.class_methods.setdefault(node.name, {}).update(methods)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            module_assigns.setdefault(target.id, node.value)
        # 局部函数 / 局部赋值：所有函数体里直接定义的子函数与直接赋值
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    index.local_defs.setdefault(id(node), _direct_functions(node))
                    assigns: Dict[str, ast.AST] = {}
                    for stmt in node.body:
                        if isinstance(stmt, ast.Assign):
                            for target in stmt.targets:
                                if isinstance(target, ast.Name):
                                    assigns.setdefault(target.id, stmt.value)
                    index.local_assigns.setdefault(id(node), assigns)
            index.module_defs[path] = module_defs
            index.module_assigns[path] = module_assigns
    return index


@lru_cache(maxsize=1)
def _scan() -> Tuple[List[Dict[str, object]], int]:
    """扫描源码，返回 ``(命令列表, 动态注册条数)``；结果按名字排序."""
    index = _index()
    store: Dict[str, Dict[str, object]] = {}
    dynamic = 0

    def put(name: str, kind: str, path: pathlib.Path, node: Optional[ast.AST],
            lineno: Optional[int] = None) -> None:
        line = lineno if lineno is not None else getattr(node, 'lineno', 0)
        source = f'{index.rel(path)}:{line}'
        entry: Dict[str, object] = {
            'name': name,
            'kind': kind,
            'signature': _signature(node),
            'summary': _summary(node),
            'source': source,
            'sources': [source],
        }
        old = store.get(name)
        if old is None:
            store[name] = entry
            return
        sources = list(old['sources']) + [source]  # type: ignore[arg-type]
        # 去重且保序
        seen = set()
        merged = []
        for item in sources:
            if item not in seen:
                seen.add(item)
                merged.append(item)
        # 有说明的条目优先于没说明的（说明来自 docstring，是「哪条才是正主」的最好证据），
        # 其次看是否解析到了真实函数，最后才按注册顺序。例子：demo_param_view 里的
        # `add_func('plot', _redirected_plot)` 只是运行期的临时替换，不该把
        # MainWindow.plot 的说明顶掉。
        new_rank = (1 if entry['summary'] else 0,
                    1 if node is not None else 0,
                    _KIND_ORDER[kind])
        old_rank = (1 if old['summary'] else 0,
                    1 if (old['signature'] or old['summary']) else 0,
                    _KIND_ORDER[str(old['kind'])])
        if new_rank >= old_rank:
            entry['sources'] = merged
            store[name] = entry
        else:
            old['sources'] = merged

    def resolve(value: Optional[ast.AST], call: ast.AST,
                path: pathlib.Path) -> Tuple[Optional[pathlib.Path], Optional[ast.AST]]:
        """把 ``add_func`` 的第二个参数解析成源码里的函数定义."""
        if value is None:
            return None, None
        if isinstance(value, ast.Name):
            current = _nearest_function(call, index.parents[path])
            while current is not None:
                found = index.local_defs.get(id(current), {}).get(value.id)
                if found is not None:
                    return path, found
                current = _nearest_function(current, index.parents[path])
            found = index.module_defs.get(path, {}).get(value.id)
            if found is not None:
                return path, found
            hit = index.global_function(value.id)
            return hit if hit is not None else (None, None)
        if isinstance(value, ast.Attribute):
            if isinstance(value.value, ast.Name) and value.value.id == 'self':
                found = index.method(value.attr)
                return (path, found) if found is not None else (None, None)
            hit = index.global_function(value.attr)
            return hit if hit is not None else (None, None)
        return None, None

    # 1) GuiApi 自带 + 2) 标准对话框：都在 utils/gui_api.py
    gui_api_path = _UI_DIR / 'utils' / 'gui_api.py'
    gui_api_tree = next((tree for path, tree in index.files if path == gui_api_path), None)
    gui_api_cls = _find_class(gui_api_tree, 'GuiApi') if gui_api_tree is not None else None
    init = _find_method(gui_api_cls, '__init__')
    if init is not None:
        for node in ast.walk(init):
            if not isinstance(node, ast.Assign):
                continue
            if not any(isinstance(target, ast.Attribute) and target.attr == 'funcs'
                       for target in node.targets):
                continue
            value = node.value
            if isinstance(value, ast.Call) and value.args:
                value = value.args[0]
            if not isinstance(value, ast.Dict):
                continue
            for raw_key, raw_value in zip(value.keys, value.values):
                if not (isinstance(raw_key, ast.Constant) and isinstance(raw_key.value, str)):
                    continue
                _, func = resolve(raw_value, node, gui_api_path)
                put(raw_key.value, 'gui_api', gui_api_path, func, lineno=raw_value.lineno)

    get_standard = _find_method(gui_api_cls, 'get_standard')
    if get_standard is not None:
        for node in ast.walk(get_standard):
            if not isinstance(node, ast.Return) or not isinstance(node.value, ast.Dict):
                continue
            for raw_key, raw_value in zip(node.value.keys, node.value.values):
                if not (isinstance(raw_key, ast.Constant) and isinstance(raw_key.value, str)):
                    continue
                _, func = resolve(raw_value, node, gui_api_path)
                put(raw_key.value, 'standard', gui_api_path, func, lineno=raw_value.lineno)

    # 3) MainWindow 公开方法（__init_gui_api 自动注册）
    main_path = _UI_DIR / 'main.py'
    main_tree = next((tree for path, tree in index.files if path == main_path), None)
    main_cls = _find_class(main_tree, 'MainWindow') if main_tree is not None else None
    if main_cls is not None:
        for node in main_cls.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name.startswith('_') or _is_property(node):
                continue
            put(node.name, 'method', main_path, node)

    # 4) + 5) 显式 add_func('名字', ...)：main.py 算 bridge，其余算 plugin
    handled = set()
    for path, tree in index.files:
        for name, value, call in _loop_registrations(index, tree, path):
            handled.add(id(call))
            kind = 'bridge' if path == main_path else 'plugin'
            func_path, func = resolve(value, call, path)
            put(name, kind, func_path or path, func, lineno=call.lineno)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not (isinstance(node.func, ast.Attribute) and node.func.attr == 'add_func'):
                continue
            if not node.args:
                continue
            first = node.args[0]
            name = _const_str(index, first, node, path)
            if name is None:
                if id(node) not in handled:
                    dynamic += 1
                continue
            kind = 'bridge' if path == main_path else 'plugin'
            value = node.args[1] if len(node.args) > 1 else None
            func_path, func = resolve(value, node, path)
            put(name, kind, func_path or path, func, lineno=node.lineno)

    items = sorted(store.values(), key=lambda item: str(item['name']))
    return items, dynamic


def commands() -> List[Dict[str, object]]:
    """返回全部 ``gui`` 命令（静态扫描；不需要 Qt，也不需要打开界面）.

    Returns:
        list[dict]: 每项含 ``name`` / ``kind`` / ``signature`` / ``summary`` /
        ``source`` / ``sources``。``kind`` 是 ``gui_api`` / ``standard`` /
        ``method`` / ``bridge`` / ``plugin`` 之一。

    ⚠️ 这是**静态近似**：``add_func(变量, ...)`` 之类的动态注册不在其中；
    说明文字取自 docstring，解析不到时为空串。

    Example:
        >>> from zmlx.ui.api_index import commands
        >>> [item['name'] for item in commands() if item['name'].startswith('show_')][:5]
    """
    return [dict(item, sources=list(item['sources'])) for item in _scan()[0]]


def dynamic_count() -> int:
    """返回扫不出来名字的 ``add_func`` 调用条数（第一个参数不是字符串字面量）."""
    return _scan()[1]


def _match(items: List[Dict[str, object]], pattern: Optional[str]) -> List[Dict[str, object]]:
    if not pattern:
        return items
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error as err:
        raise ValueError(f'--grep 不是合法的正则表达式：{err}') from err
    result = []
    for item in items:
        text = ' '.join(str(item[key]) for key in ('name', 'signature', 'summary'))
        if regex.search(text):
            result.append(item)
    return result


def main(argv: Optional[List[str]] = None) -> int:
    """``python -m zmlx gui_api`` 的入口（返回进程退出码）.

    Args:
        argv: 参数列表（不含命令名 ``gui_api``）；``None`` 表示读 :data:`sys.argv`。

    Returns:
        int: 0 成功；2 参数错误。
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if any(arg in ('-h', '--help') for arg in argv):
        print(_USAGE)
        return 0

    as_json = False
    pattern = None
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == '--json':
            as_json = True
        elif arg in ('--grep', '-g'):
            if index + 1 >= len(argv):
                print('错误：--grep 后面要跟一个正则表达式', file=sys.stderr)
                return 2
            pattern = argv[index + 1]
            index += 1
        else:
            print(f'未知参数：{arg}\n', file=sys.stderr)
            print(_USAGE, file=sys.stderr)
            return 2
        index += 1

    items = commands()
    dynamic = dynamic_count()
    try:
        items = _match(items, pattern)
    except ValueError as err:
        print(f'错误：{err}', file=sys.stderr)
        return 2

    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, 'reconfigure'):
            continue
        try:
            # 被管道 / 工具捕获时统一输出 UTF-8（AI 与重定向最常走这条路）；
            # 直接跑在控制台时保留本机编码，避免旧 cmd.exe 下的中文变成乱码。
            if stream.isatty():
                stream.reconfigure(errors='replace')
            else:
                stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

    if as_json:
        payload = {'count': len(items), 'dynamic': dynamic, 'commands': items}
        print(json.dumps(payload, ensure_ascii=True, indent=2))
        return 0

    print(f'共 {len(items)} 条命令（静态扫描，未打开界面；另有 {dynamic} 处动态注册无法静态解析）')
    if pattern:
        print(f'过滤条件：{pattern!r}')
    print()
    for item in items:
        name = str(item['name'])
        signature = str(item['signature'])
        if len(signature) > 48:
            signature = signature[:45] + '...)'
        summary = str(item['summary']).replace('\n', ' ')
        if len(summary) > 62:
            summary = summary[:59] + '...'
        head = f'{name}{signature}'
        print(f'{_KIND_LABEL[str(item["kind"])]:<7} {head:<52} {summary}')
    print()
    print('说明：完整签名 / 参数 / 返回值以源码 docstring 为准；'
          '结构化结果用 --json，按关键字筛选用 --grep。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
