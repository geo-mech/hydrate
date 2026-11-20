"""从 demo 文件的入口函数生成参数定义（``ParamEdit`` 用的 spec）.

**参数的默认值只有 demo 入口函数签名一个来源** —— 参数表直接从入口函数推导：

1. ``# ** entry = 'main'``（可省，默认 ``'main'``）指名入口函数；
2. ``inspect.signature`` 取「参数名 + 默认值」；
3. docstring 的 ``Args:`` 段取描述；
4. 默认值的类型决定 ``type``：bool / int / float / str / 二元组（int_range / float_range）。

**显示信息（推荐写在 spec 里）**：每个 demo 可以在
``zmlx/scen/demo_center/specs/<相对路径>.py`` 放一份界面配置，用 ``OPTIONS`` 字典补
中文标签 / 单位 / 分组 / 范围 / 样式，或把展示类参数藏掉::

    # specs/flow_1ph/foo.py
    OPTIONS = {
        'dt': dict(label='时间步长', unit='s', group='时间推进'),
        'color0': dict(hide=True),
    }

spec 只描述「怎么显示」，**不能写 default**；默认值仍来自签名。旧路径（入口函数
docstring 里的 ``Options:`` 段）继续支持，供外部 / 手动添加的 demo 使用；两者同时
存在时 spec 优先。

**显示信息（旧路径，仍支持）**：入口函数 docstring 里再写一个 ``Options:`` 段 —— 只描述「怎么显示」，
不重复默认值和类型::

    def main(dt=1e4, ..., color0='#e05555'):
        '''...
        Args:
            dt: 时间步长，s。
        Options:
            dt: label=时间步长 dt; unit=s; group=时间推进
            color0: hide
        '''

每行 ``参数名: key=value; key=value``；可用 key：``label`` / ``unit`` / ``group`` /
``desc`` / ``range`` / ``style`` / ``step`` / ``decimals`` / ``readonly`` /
``must_exist`` / ``mode`` / ``type``；单独写 ``hide``（或 ``hide=true``）把该参数从
表单里去掉。``range`` 写成 ``0~1e9``（任一端可留空 = 无界）；值里不要用英文分号。

⚠️ **``Options:`` 里不写 ``default``** —— 默认值一律来自函数签名（写了会被当成未知字段
直接报错，避免出现第二份默认值）。``type`` **可以写**，用来覆盖自动推测的类型：例如
``def main(n=0)`` 会被推成整数，若它其实要浮点，就写 ``type=float``（默认值会归一成 ``0.0``）。

⚠️ **只生成「有默认值的标量参数」**，其余一律跳过：

- ``*args`` / ``**kwargs``；
- **必填参数**（没有默认值）—— 推不出类型，需要作者补注解或显式定义；
- 默认值是 ``None``（如 ``folder=None``）、可调用对象（如 ``logger=print``）或其它
  非标量的 —— 跳过等价于「不传，用内核默认值」。

⚠️ **本函数会 import 那个 demo 模块**（顶层代码会执行）：只在真正要打开参数界面时调用，
**不要**在插件加载 / 扫描阶段调用。demo 必须「import 安全」（顶层只定义，入口在
``if __name__ == '__main__'`` 下）——这是现有 demo 的通用惯例。

⚠️ ``Options:`` / ``OPTIONS`` 里只能写**确实生成了的**参数；写错名字 / 不支持的字段会抛
``ValueError``（宁可报错，也别让界面静默少一项）。

Modified by DeepSeek, 2026-11-19: 界面配置改为「spec 优先」——
    有 ``specs/...py`` 时从 spec 读 ``OPTIONS`` / ``draw_sketch`` / ``hint`` / caption；
    没有 spec 时才走原来的 demo 内 ``# ** has_option`` + docstring ``Options:`` 路径。
    默认值仍然只来自入口函数签名。

Created by DeepSeek, 2026-11-09
"""

import hashlib
import importlib
import importlib.util
import inspect
import numbers
import os
import re
import sys

if __name__ == '__main__':  # 直接运行本文件时，把仓库根目录加入搜索路径
    sys.path.insert(0, os.path.abspath(os.path.join(
        os.path.dirname(__file__), '..', '..', '..')))

from zmlx.algs import code_config, list_files
from zmlx.demos import get_path
from zmlx.scen.demo_center import spec as demo_spec

#: ``Args:`` 段的标题（Google 风格的不同写法）。
_SECTION = re.compile(r'^(Args|Arguments|Keyword Args|Keyword Arguments|参数)\s*[:：]\s*$')

#: 段落结束（``Returns:`` / ``Raises:`` / ``Examples:`` …）—— 只认首字母大写的标题，
#: 免得把 ``dt:`` 这种「空描述的参数」误判成段落结束。
_SECTION_END = re.compile(r'^[A-Z][A-Za-z ]*\s*[:：]\s*$')

#: 参数行：``name: 说明`` / ``name (type): 说明`` / ``*args: 说明``。
_PARAM = re.compile(
    r'^\*{0,2}([A-Za-z_][A-Za-z0-9_]*)\s*(?:\([^)]*\))?\s*[:：]\s*(.*)$')

#: ``Options:`` 段标题（显示信息，可省略）。
_OPTIONS_SECTION = re.compile(r'^(Options|Option|选项)\s*[:：]\s*$')

#: ``Options:`` 段里允许的字段（``hide`` 单独处理）。
_OPTION_KEYS = (
    'label', 'unit', 'group', 'desc', 'range', 'style',
    'step', 'decimals', 'readonly', 'must_exist', 'mode', 'type',
)

#: spec 的 ``OPTIONS`` 子 dict 里允许的字段：比 docstring 多 ``choices`` / ``ext``
#: （与 ``ParamEdit`` 的 ``_Spec.KEYS`` 对齐），``hide`` 单独处理。
_SPEC_KEYS = set(_OPTION_KEYS) | {'choices', 'ext', 'hide'}

#: ``Options:`` 里 ``type=`` 允许的写法（与 ``ParamEdit`` 的类型名一致）。
_TYPE_ALIASES = {
    'bool': 'bool', 'boolean': 'bool',
    'int': 'int', 'integer': 'int',
    'float': 'float', 'double': 'float',
    'str': 'str', 'string': 'str',
    'path': 'path', 'file': 'path',
    'dir': 'dir', 'folder': 'dir',
    'int_range': 'int_range',
    'float_range': 'float_range',
}


class DemoCase:
    """一个 demo 的界面数据（:func:`load_demo` 的返回值）.

    Attributes:
        path: demo 文件的绝对路径。
        module: 已经 import 的 demo 模块。
        entry: 入口函数（默认 ``main``）。
        entry_name: 入口函数名。
        options: ``ParamEdit`` 的参数表（可能为空 dict）。
        sketch: ``draw_sketch(options) -> on_figure``；没有则为 ``None``。
        hint: ``hint(options) -> str``；没有则为 ``None``。
        caption: 标签页标题。
    """

    def __init__(self, path, module, entry, entry_name, options, sketch, hint,
                 caption):
        self.path = path
        self.module = module
        self.entry = entry
        self.entry_name = entry_name
        self.options = options
        self.sketch = sketch
        self.hint = hint
        self.caption = caption


def get_demo_opts(filename):
    """返回某个 demo 文件对应的参数定义（可直接传给 ``ParamEdit.setup``）.

    Args:
        filename: demo 文件。三种写法都接受：
            - 相对 ``zmlx/demos`` 的路径（``'flow_1ph/two_cells.py'``）；
            - 绝对路径；
            - 裸文件名（在 ``zmlx/demos`` 下**唯一**匹配时）。

    Returns:
        dict | None: ``{参数名: dict(type=..., default=..., label=..., desc=...)}``；
        **既没有 spec、也没有 ``# ** has_option = True`` 时返回 ``None``**（不 import、
        不解析）；有配置但没有可生成的参数时返回 ``{}``。

    Raises:
        ValueError: 文件不存在 / 文件名不唯一 / 入口函数不存在。
        ImportError: demo 模块导入失败（依赖缺失、顶层代码抛异常等）。

    ⚠️ **先筛配置再决定要不要 import**：既没有 spec、也没有 ``has_option`` 的 demo
    **一律不 import** —— 脚本型 demo（没有 ``main``、没有 ``if __name__ == '__main__'``
    保护）的顶层代码可能直接执行，import 既危险也没有意义。没有配置时返回 ``None``，
    调用方回退到「只打开脚本」。

    Modified by DeepSeek, 2026-11-19: 判据改为「有 spec 或 demo 旧元数据
        ``has_option``」；spec 优先，旧路径保留兼容。
    """
    case = load_demo(filename)
    return None if case is None else case.options


def load_demo(filename):
    """加载一个 demo 的界面数据（有 spec，或旧 ``# ** has_option = True``）.

    界面配置按「spec 优先、demo 旧元数据兜底」取：

    - spec（``zmlx/scen/demo_center/specs/<相对路径>.py``）：``caption`` / ``icon`` /
      ``tip`` / ``entry`` 元数据、``OPTIONS`` 显示信息、``draw_sketch`` / ``hint`` 钩子；
    - 旧路径：demo 文件顶部的 ``# ** has_option`` / ``caption`` / ``icon`` / ``tip``，
      入口函数 docstring 的 ``Options:`` 段，以及 demo 自己定义的 ``draw_sketch`` /
      ``hint``（可用 ``# ** sketch`` / ``# ** hint`` 改名或关闭）。

    Args:
        filename: 同 :func:`get_demo_opts`。

    Returns:
        DemoCase | None: 既没有 spec、也没有 ``# ** has_option = True`` 时返回 ``None``
        （**不 import**）；否则返回 :class:`DemoCase`。

    Raises:
        ValueError: 文件不存在 / 入口函数或指定的钩子不存在 / 元数据或 OPTIONS 非法。
        ImportError: demo 模块或 spec 模块导入失败。

    Modified by DeepSeek, 2026-11-19: 从 spec 读 ``OPTIONS`` / 钩子 / caption / entry；
        没有 spec 时才走原来的 demo 内路径。默认值仍只来自入口函数签名。
    """
    path = _resolve_path(filename)
    cfg = code_config(path=path, encoding='utf-8')
    spec_meta = demo_spec.read_meta(path)
    spec_module = demo_spec.load(path)
    if spec_module is None and not bool(cfg.get('has_option', False)):
        # ⚠️ 没有界面配置 ⇒ **不 import**：脚本型 demo 的顶层代码可能直接执行
        return None

    module = _import_module(path)
    entry_name = ((spec_meta or {}).get('entry')
                  or cfg.get('entry', 'main'))
    if not isinstance(entry_name, str) or entry_name.strip() == '':
        raise ValueError(
            f'demo {path!r} 的 entry 元数据必须是非空字符串，实际是 {entry_name!r}')
    entry_name = entry_name.strip()
    entry = getattr(module, entry_name, None)
    if not callable(entry):
        raise ValueError(
            f'demo {path!r} 里找不到入口函数 {entry_name!r}（见 ``# ** entry``）')

    return DemoCase(
        path=path,
        module=module,
        entry=entry,
        entry_name=entry_name,
        options=_spec_of(entry, overrides=getattr(spec_module, 'OPTIONS', None)),
        sketch=_spec_hook(spec_module, 'draw_sketch')
               or _resolve_hook(module, cfg, 'sketch', 'draw_sketch'),
        hint=_spec_hook(spec_module, 'hint')
             or _resolve_hook(module, cfg, 'hint', 'hint'),
        caption=_caption(cfg, path, spec_meta),
    )


def resolve_demo_path(filename):
    """把 ``filename`` 解析成 demo 文件的绝对路径（找不到时抛 ``ValueError``）."""
    return _resolve_path(filename)


def _resolve_path(filename):
    """把 ``filename`` 解析成一个存在的 demo 文件路径.

    Raises:
        ValueError: 不是非空字符串 / 找不到 / 裸文件名不唯一。
    """
    if isinstance(filename, os.PathLike):
        filename = os.fspath(filename)
    if not isinstance(filename, str) or filename.strip() == '':
        raise ValueError(f'filename 必须是非空字符串，实际是 {filename!r}')
    text = filename.strip().strip('"').strip("'")
    root = os.path.abspath(get_path())

    if os.path.isabs(text):
        path = os.path.abspath(text)
        if os.path.isfile(path):
            return path
        raise ValueError(f'找不到 demo 文件：{filename!r}')

    path = os.path.abspath(os.path.join(root, text))
    if os.path.isfile(path):
        return path

    # 裸文件名：在 demos 里找唯一匹配（重名时拒绝猜测）
    target = os.path.basename(text).lower()
    matches = [p for p in list_files(root, exts=['.py'])
               if os.path.basename(p).lower() == target]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ' / '.join(os.path.relpath(p, root) for p in matches)
        raise ValueError(
            f'文件名 {filename!r} 不唯一（{names}），请用相对 zmlx/demos 的路径')
    raise ValueError(
        f'找不到 demo 文件：{filename!r}（已按「相对 zmlx/demos」与「裸文件名」查找）')


def _resolve_hook(module, cfg, key, default):
    """按元数据找可选钩子函数（缺省找 ``default``；``None`` / 空串关闭）."""
    explicit = key in cfg
    name = cfg.get(key, default)
    if name is None or name is False or (isinstance(name, str) and name.strip() == ''):
        return None
    if not isinstance(name, str):
        raise ValueError(
            f'demo 的 {key} 元数据必须是函数名字符串，实际是 {name!r}')
    func = getattr(module, name.strip(), None)
    if callable(func):
        return func
    if explicit:  # 显式指定了名字却找不到：报错，别静默少一页
        raise ValueError(
            f'demo 的 {key} 指定了 {name!r}，但模块里没有这个可调用对象')
    return None


def _spec_hook(module, name):
    """从 spec 模块里取一个可选钩子（没有返回 ``None``；有但不可调用则报错）.

    Args:
        module: spec 模块（可能为 ``None``）。
        name: ``'draw_sketch'`` / ``'hint'``。

    Returns:
        callable | None: 钩子函数。

    Raises:
        ValueError: spec 里定义了同名对象但不可调用。

    Created by DeepSeek, 2026-11-19.
    """
    if module is None:
        return None
    value = getattr(module, name, None)
    if value is None:
        return None
    if not callable(value):
        raise ValueError(
            f'demo 的界面配置 {getattr(module, "__file__", "?")!r} 里的 '
            f'{name} 不是可调用对象')
    return value


def _caption(cfg, path, spec_meta=None):
    """标签页标题：spec 的 ``caption`` → demo 的 ``caption`` → ``desc`` 首行 → 文件名.

    Modified by DeepSeek, 2026-11-19: 优先用 spec 的 ``# ** caption``；没有 spec 时
        行为与原来完全一致。
    """
    if spec_meta:
        caption = spec_meta.get('caption')
        if isinstance(caption, str) and caption.strip() != '':
            return caption.strip()
    caption = cfg.get('caption')
    if isinstance(caption, str) and caption.strip() != '':
        return caption.strip()
    desc = cfg.get('desc')
    if isinstance(desc, str) and desc.strip() != '':
        line = desc.strip().splitlines()[0].strip()
        if line != '':
            return line if len(line) <= 40 else line[:39] + '…'
    return os.path.basename(path)


def _import_module(path):
    """按文件路径 import demo 模块（包内走模块名，包外走文件加载器）.

    Raises:
        ImportError: 模块导入失败。
    """
    root = os.path.abspath(get_path())
    if path.startswith(root + os.sep) and path.lower().endswith('.py'):
        rel = os.path.relpath(path, root)
        name = 'zmlx.demos.' + rel[:-3].replace(os.sep, '.')
        try:
            return importlib.import_module(name)
        except Exception as err:
            raise ImportError(f'导入 demo 模块失败：{name}（{err}）') from err

    # 包外文件：用文件加载器，模块名带哈希，避免和其它模块撞名
    digest = hashlib.md5(path.encode('utf-8')).hexdigest()[:12]
    name = f'_zmlx_demo_{digest}'
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'无法从文件加载 demo：{path}')
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as err:
        raise ImportError(f'导入 demo 文件失败：{path}（{err}）') from err
    return module


def _spec_of(func, overrides=None):
    """由入口函数的签名 + docstring + spec 的 ``OPTIONS`` 生成参数定义.

    Args:
        func: 入口函数。
        overrides: spec 的 ``OPTIONS`` 字典（可省）。只描述显示信息，**不能写
            ``default``**；同名键覆盖 docstring 的 ``Options:`` 段。

    Returns:
        dict: 参数名 → 参数定义（含 ``type`` / ``default`` / ``label`` …）。

    Raises:
        ValueError: ``Options:`` / ``OPTIONS`` 里的参数名或字段非法。

    Modified by DeepSeek, 2026-11-19: 新增 ``overrides`` 参数（spec 的 OPTIONS）；
        合并优先级为 demo docstring ``Options:`` < spec ``OPTIONS``；两处都不允许写
        ``default``。原「签名是默认值唯一来源」的规则不变。
    """
    sig = inspect.signature(func)
    doc = inspect.getdoc(func)
    descs = _parse_args(doc)
    doc_overrides = _parse_options(doc)
    spec_overrides = _normalize_spec_options(overrides)
    spec = {}
    generated = set()
    for name, param in sig.parameters.items():
        if param.kind not in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY):
            continue  # *args / **kwargs
        default = param.default
        if default is inspect.Parameter.empty:
            continue  # 必填：推不出类型
        kind = _kind_of(default)
        if kind is None:
            continue  # None / 可调用对象 / 其它非标量
        generated.add(name)
        item = dict(type=kind, default=default, label=name)
        desc = descs.get(name, '')
        if desc:
            item['desc'] = desc
        override = _merge_override(doc_overrides.get(name),
                                   spec_overrides.get(name))
        if override is not None:
            if override.get('hide'):
                continue  # 展示类参数：从表单里去掉
            for key, value in override.items():
                if key == 'hide':
                    continue
                if key == 'type':
                    # 覆盖自动推断的类型；默认值仍来自签名，只做数值上的归一
                    kind = _normalize_type(name, value)
                    item['type'] = kind
                    item['default'] = _adapt_default(kind, item['default'])
                else:
                    item[key] = value
        spec[name] = item

    for label, items in (('Options 段', doc_overrides),
                         ('spec 的 OPTIONS', spec_overrides)):
        unknown = set(items) - generated
        if unknown:
            names = ' / '.join(sorted(unknown))
            raise ValueError(
                f'{label}里的参数 {names} 不在自动生成的参数表里'
                '（必填 / None / 非标量参数不会生成；见 demo_opts 模块文档）')
    return spec


def _normalize_spec_options(overrides):
    """校验并复制 spec 的 ``OPTIONS``（``None`` → ``{}``）.

    Args:
        overrides: spec 模块里的 ``OPTIONS`` 对象。

    Returns:
        dict: ``{参数名: dict}``（浅拷贝，避免调用方改到模块全局）。

    Raises:
        ValueError: 不是 dict / 子项不是 dict / 写了 ``default`` / 有未知字段。

    Created by DeepSeek, 2026-11-19.
    """
    if overrides is None:
        return {}
    if not isinstance(overrides, dict):
        raise ValueError(
            f'spec 的 OPTIONS 必须是 dict，实际是 {type(overrides).__name__}')
    result = {}
    for name, raw in overrides.items():
        if not isinstance(name, str) or name.strip() == '':
            raise ValueError(f'spec 的 OPTIONS 里参数名必须是非空字符串，实际是 {name!r}')
        if not isinstance(raw, dict):
            raise ValueError(
                f'spec 的 OPTIONS 里参数 {name!r} 的定义必须是 dict，'
                f'实际是 {type(raw).__name__}')
        if 'default' in raw:
            raise ValueError(
                f'spec 的 OPTIONS 里参数 {name!r} 写了 default —— '
                '默认值只来自入口函数签名，spec 只描述「怎么显示」')
        unknown = set(raw) - _SPEC_KEYS
        if unknown:
            raise ValueError(
                f'spec 的 OPTIONS 里参数 {name!r} 有未知字段 '
                f'{", ".join(sorted(unknown))}（可用：{", ".join(sorted(_SPEC_KEYS))}）')
        result[name] = dict(raw)
    return result


def _merge_override(doc_override, spec_override):
    """合并 docstring ``Options:`` 与 spec ``OPTIONS``（spec 优先；都没有返回 None）."""
    if doc_override is None and spec_override is None:
        return None
    merged = {}
    if doc_override:
        merged.update(doc_override)
    if spec_override:
        merged.update(spec_override)
    return merged


def _kind_of(value):
    """默认值 → ``ParamEdit`` 的 type；不支持时返回 ``None``（跳过该项）."""
    if isinstance(value, bool):
        return 'bool'
    if isinstance(value, numbers.Integral):
        return 'int'
    if isinstance(value, numbers.Real):
        return 'float'
    if isinstance(value, str):
        return 'str'
    if isinstance(value, (tuple, list)) and len(value) == 2:
        if all(isinstance(v, numbers.Integral) and not isinstance(v, bool)
               for v in value):
            return 'int_range'
        if all(isinstance(v, numbers.Real) and not isinstance(v, bool)
               for v in value):
            return 'float_range'
    return None


def _parse_args(doc):
    """从 Google 风格 docstring 的 ``Args:`` 段解析 ``{参数名: 描述}``.

    Args:
        doc: docstring（``inspect.getdoc`` 的返回值，可能为 ``None``）。

    Returns:
        dict: 参数名 → 描述（续行用空格拼起来）；没有 ``Args:`` 段时返回 ``{}``。
    """
    if not isinstance(doc, str) or doc.strip() == '':
        return {}

    result = {}
    current = None
    in_args = False
    for raw in doc.splitlines():
        line = raw.strip()
        if not in_args:
            if _SECTION.match(line):
                in_args = True
            continue
        if line == '':
            continue
        if _SECTION_END.match(line):  # Returns / Raises / Examples …
            break
        matched = _PARAM.match(line)
        if matched:
            current = matched.group(1)
            result[current] = matched.group(2).strip()
        elif current is not None:
            result[current] = (result[current] + ' ' + line).strip()
    return result


def _normalize_type(name, text):
    """``Options: type=`` 的取值 → 规范类型名（与 ``ParamEdit`` 一致）."""
    value = str(text).strip().lower()
    kind = _TYPE_ALIASES.get(value)
    if kind is None:
        supported = ' / '.join(sorted(set(_TYPE_ALIASES.values())))
        raise ValueError(
            f'Options 段的 {name!r} 有未知类型 {text!r}（可用：{supported}）')
    return kind


def _adapt_default(kind, value):
    """把默认值调成新类型的「同值」表示（只处理数值；其余交给 ``ParamEdit`` 校验）."""
    if kind == 'float' and isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return float(value)
    if kind == 'int' and isinstance(value, numbers.Real) and not isinstance(value, bool):
        number = float(value)
        if number.is_integer():
            return int(number)
    return value


def _parse_options(doc):
    """解析 ``Options:`` 段：``{参数名: {字段: 值}}``（可省略，返回 ``{}``）.

    语法：每行 ``参数名: key=value; key=value``；续行（不以 ``参数名:`` 开头）追加到
    当前参数。``hide`` 可单独写（等价 ``hide=true``）。

    Raises:
        ValueError: 未知字段 / ``range`` 写不对 / 布尔或数值解析失败。
    """
    if not isinstance(doc, str) or doc.strip() == '':
        return {}

    result = {}
    current = None
    in_options = False
    for raw in doc.splitlines():
        line = raw.strip()
        if not in_options:
            if _OPTIONS_SECTION.match(line):
                in_options = True
            continue
        if line == '':
            continue
        if _SECTION_END.match(line):  # Returns / Raises / Examples …
            break
        matched = _PARAM.match(line)
        if matched:
            current = matched.group(1)
            result[current] = _parse_option_attrs(current, matched.group(2))
        elif current is not None:
            result[current].update(_parse_option_attrs(current, line))
        else:
            raise ValueError(f'Options 段里有一行无法解析：{line!r}')
    return result


def _parse_option_attrs(name, text):
    """把 ``key=value; key=value`` 解析成字段字典."""
    attrs = {}
    for token in text.split(';'):
        token = token.strip()
        if token == '':
            continue
        if '=' in token:
            key, value = token.split('=', 1)
            key, value = key.strip(), value.strip()
        else:
            key, value = token, 'true'
        if key == 'hide':
            attrs['hide'] = _parse_bool(value)
        elif key not in _OPTION_KEYS:
            raise ValueError(
                f'Options 段的 {name!r} 有未知字段 {key!r}'
                f'（可用：{", ".join(_OPTION_KEYS)} / hide）')
        elif key == 'range':
            attrs['range'] = _parse_range(value)
        elif key in ('step', 'decimals'):
            attrs[key] = _parse_number(value)
        elif key in ('readonly', 'must_exist'):
            attrs[key] = _parse_bool(value)
        else:
            attrs[key] = value
    return attrs


def _parse_bool(text):
    """``true`` / ``false`` / ``1`` / ``0`` / ``是`` / ``否`` → bool."""
    value = str(text).strip().lower()
    if value in ('1', 'true', 'yes', 'on', '是'):
        return True
    if value in ('0', 'false', 'no', 'off', '否'):
        return False
    raise ValueError(f'不是布尔值：{text!r}')


def _parse_number(text):
    """``'3'`` → int，``'0.01'`` → float；解析失败抛 ``ValueError``."""
    value = str(text).strip()
    if value == '':
        raise ValueError('数值不能为空')
    try:
        return int(value)
    except ValueError:
        return float(value)


def _parse_range(text):
    """``'0~1e9'`` / ``'0, 1e9'`` / ``'(0, 1.0)'`` → ``(下界, 上界)``；空端 = ``None``."""
    value = str(text).strip().strip('()[]')
    left = right = None
    for sep in ('~', '..'):
        if sep in value:
            left, right = value.split(sep, 1)
            break
    else:
        if ',' in value:
            left, right = value.split(',', 1)
        else:
            raise ValueError(f'range 必须写成「下界~上界」：{text!r}')

    def bound(part):
        part = part.strip()
        if part in ('', 'None', 'none', '∞', 'inf', '+inf', '-∞', '-inf'):
            return None
        return _parse_number(part)

    return (bound(left), bound(right))


def test_1():
    """直接运行本文件时的自测：用仓库里几个真实的 demo 验证解析结果."""
    cases = [
        'flow_1ph/two_cells.py',
        'aqueous/test_2.py',
        'flow_dy/dyn_2d.py',
        'thermal/geothermal.py',
    ]
    for rel in cases:
        spec = get_demo_opts(rel)
        if spec is None:
            print(f'{rel}：没有声明 has_option（不 import、不解析）')
            continue
        print(f'{rel}：{len(spec)} 个参数')
        for name, item in spec.items():
            print('   ', name, item['type'], repr(item['default']),
                  'label=', repr(item.get('label')),
                  'unit=', repr(item.get('unit', '')),
                  'group=', repr(item.get('group', '')))


if __name__ == '__main__':
    test_1()
