"""示例参数界面的**登记**：哪些示例有界面 —— 只看 spec / demo 文件自己的元数据.

⚠️ 本模块**不 import Qt**：它在界面启动的关键路径上被 import（``plugins/AGENTS.md``
§0.5「加载期只接线，不干活」），所以这里只有文件读取与延迟 import。

2026-11-09 起界面是**通用**的（``demo_param_view.DemoParamView``）。2026-11-19 起
界面配置优先放在 spec 里：``zmlx/scen/demo_center/specs/<相对 zmlx/demos 的路径>.py``，
**spec 存在 = 有参数界面**；标题取 spec 的 ``# ** caption``（缺省 ``# ** desc`` 首行 /
文件名），图标取 ``# ** icon``（缺省 ``'matplotlib'``），悬停提示取 ``# ** tip``::

    # specs/flow_1ph/two_cells.py
    # ** caption = '两控制体渗流：显式 vs 隐式'
    # ** icon = 'matplotlib'

没有 spec 的 demo 仍走旧路径：demo 文件顶部声明 ``# ** has_option = True``，元数据写在
demo 里（外部 / 手动添加的 demo 用这条，保持兼容）。

⚠️ 所以**加界面不需要改本文件**：加一个 spec（或给旧 demo 加一行），示例面板上就出现
「打开界面」。

⚠️ **不再按示例注册 ``gui.show_demo_xxx()`` 命令**：界面统一由
``gui.show_demo_view(file)`` 打开（面板按钮内部走的也是它）。给每个示例发一条命令，
等于把「有哪些界面」又抄了一遍到代码里，还会让 ``gui.list_all()`` 长出一堆名字相近、
用法一样的命令。

⚠️ 参数界面只负责「参数 / 示意图 / 脚本」：从界面点「开始计算」后，界面会把全局
``plot`` 临时重定向到本页，所以 demo 原有的 ``plot(...)`` 会自动画进参数界面自己的标签页；
直接跑脚本 / 界面没打开时仍画到中间标签页。

Modified by DeepSeek, 2026-11-19: 界面元数据优先从 demo 的 spec
    （``zmlx/scen/demo_center/specs/<相对路径>.py``）读取；spec 存在即「有界面」。
    demo 里的 ``# ** has_option`` / ``caption`` / ``icon`` / ``tip`` 保留为旧路径兼容
    （外部 / 手动添加的 demo 仍可这么写）。
"""

import os

from zmlx.algs import code_config
from zmlx.demos import get_path
from zmlx.scen.demo_center import spec as demo_spec

#: demo 文件里没写 ``# ** icon`` 时，标签页用的图标（``zmlx/ui/data/zml_icons`` 里的名字）.
DEFAULT_ICON = 'matplotlib'


def get_case(rel):
    """读某个示例的**界面元数据**（先看 spec 的 ``# **`` 注释，再看 demo 旧元数据）.

    Args:
        rel: 相对 ``zmlx/demos`` 的路径，用 ``/`` 分隔（如 ``'flow_1ph/two_cells.py'``）。

    Returns:
        dict | None: ``{'caption', 'icon', 'tip'}``；这个 demo 没有界面配置时返回
        ``None``。文件读不到（旧记录里可能残留已删除的示例）也返回 ``None``。

    ⚠️ 示例面板上「打开界面」显不显示就是问它 —— 每次选中问一次，所以这里**只读
    ``# **`` 注释**：``load_demo`` 会 import demo 模块（顶层代码会执行），那是
    「点开界面」时才付的代价，不能放到扫描阶段。

    Modified by DeepSeek, 2026-11-19: 先查 ``spec.read_meta``（spec 存在即算有界面）；
        没有 spec 时退回原来的 demo 文件 ``# ** has_option`` 路径。
    """
    path = _path_of(rel)
    if path is None:
        return None
    return _case_of_path(path)


def get_case_of_file(file):
    """读某个 demo 文件的**界面元数据**（写法同 :func:`show_demo_view`）.

    与 :func:`get_case` 的区别只在**入参写法**：这里接受绝对路径 / 相对 ``zmlx/demos``
    的路径 / 唯一裸文件名（都交给 ``demo_opts.resolve_demo_path`` 解析），因此可以直接
    用在「我手上只有一个文件路径」的场景（例如按编辑器里打开的文件判断有没有界面）。

    Args:
        file: demo 文件（见上）。

    Returns:
        dict | None: 同 :func:`get_case`；**找不到文件 / 名字不唯一时返回 ``None``**
        （不抛异常 —— 这是个「问一句」的接口，不是「打开」）。
    """
    from zmlx.scen.demo_center.demo_opts import resolve_demo_path

    try:
        path = resolve_demo_path(file)
    except ValueError:
        return None
    return _case_of_path(path)


def has_view(rel):
    """这个示例有没有参数界面（= 有 spec，或 demo 仍声明了 ``# ** has_option``）.

    Args:
        rel: 相对 ``zmlx/demos`` 的路径，用 ``/`` 分隔（如 ``'flow_1ph/two_cells.py'``）。

    Returns:
        bool: 有界面时为 ``True``。

    Modified by DeepSeek, 2026-11-19: 判据改为「spec 存在，或 demo 旧元数据
        ``has_option`` 为真」；spec 是新的推荐路径。
    """
    return get_case(rel) is not None


def has_view_of_file(file):
    """任意写法的 demo 文件 → 有没有参数界面（= 支不支持自定义界面）.

    这是命令 ``gui.has_demo_view(file)`` 背后的实现，也是给「要不要显示一个『参数界面』
    按钮」这类判断用的：**只读文件里的 ``# **`` 注释，不 import demo**，所以可以放心
    在扫描 / 列表构建阶段逐个调用。

    Args:
        file: demo 文件（绝对路径 / 相对 ``zmlx/demos`` 的路径 / 唯一裸文件名）。

    Returns:
        bool: 文件存在**且**有界面配置（spec，或旧的 ``# ** has_option = True``）时为
        ``True``；文件不存在、名字不唯一、或者不是字符串时一律 ``False``（**不抛异常**）。

    ⚠️ **性能**：绝对路径 / 相对路径约 1 ms；**裸文件名**要先扫一遍 ``zmlx/demos``
    才能判断唯一性（约 10 ms），所以批量判断时请传路径。

    Modified by DeepSeek, 2026-11-19: 判据改为「spec 存在，或 demo 旧元数据
        ``has_option`` 为真」。
    """
    return get_case_of_file(file) is not None


def open_view(rel):
    """打开（或切到）某个示例的通用参数界面.

    Args:
        rel: 相对 ``zmlx/demos`` 的路径。

    Returns:
        ``DemoParamView`` | None: 打开的控件；没有界面配置（或文件已不存在）时
        **什么都不做**、返回 ``None``（不报错 —— 调用方可能拿到旧记录）。

    ⚠️ 必须在 **GUI 线程**调用：它建控件、调 ``gui.get_widget``。
    """
    entry = get_case(rel)
    if entry is None:
        return None
    from zmlx.scen.demo_center.demo_param_view import show_demo_view

    return show_demo_view(rel, icon=entry['icon'], tooltip=entry['tip'])


def _path_of(rel):
    """``rel`` → 绝对路径；文件不存在时返回 ``None``（不抛：调用方拿到旧记录是常事）."""
    if not isinstance(rel, str) or rel.strip() == '':
        return None
    path = os.path.join(os.path.abspath(get_path()), rel.strip())
    return path if os.path.isfile(path) else None


def _case_of_path(path):
    """绝对路径 → 界面元数据；没有 spec / 没有 ``has_option`` 时返回 ``None``.

    ⚠️ 非 ``.py`` 文件直接返回 ``None``：``code_config`` 是按「Python 注释」解析的，
    拿 Markdown / 文本去解析会把正文里的 ``# **`` 当成代码 ``exec``（失败只打印、不抛），
    既没意义又刷屏。参数界面只对 demo 脚本有意义。

    Modified by DeepSeek, 2026-11-19: 先读 spec 的 ``# **`` 注释；spec 存在就直接返回
        它的 caption / icon / tip（icon 缺省 ``DEFAULT_ICON``）。没有 spec 时才走原来的
        demo 文件 ``has_option`` 路径，保证外部 demo 不受影响。
    """
    if not str(path).lower().endswith('.py'):
        return None
    meta = demo_spec.read_meta(path)
    if meta is not None:
        return {
            'caption': meta['caption'],
            'icon': meta['icon'] or DEFAULT_ICON,
            'tip': meta['tip'] or None,
        }
    cfg = code_config(path=path, encoding='utf-8')
    if not bool(cfg.get('has_option', False)):
        return None
    return {
        'caption': _text(cfg.get('caption')),
        'icon': _text(cfg.get('icon')) or DEFAULT_ICON,
        'tip': _text(cfg.get('tip')) or None,
    }


def _text(value):
    """元数据值 → 去掉首尾空白的字符串；不是字符串时返回 ``''``."""
    return value.strip() if isinstance(value, str) else ''
