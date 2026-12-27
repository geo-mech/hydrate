"""通用 Markdown 打开命令 ``gui.open_md`` + ``.md`` 文件类型注册.

为什么在 ``setups/``
--------------------

这是**必加载**的通用能力：修改记录 / 路线图 / Demo ReadMe / 架构页文档链接现在都走
本命令；ReadMe 页也走本命令（``content_factory=_ReadMeContent`` +
``keep_link_callback=True`` 保留专用链接 / 右键）。``ReadMeBrowser`` 已弃用，
只为外部兼容保留。同时「文件 → 打开」「拖放 ``.md``」「外部脚本主动打开某个
``.md``」也需要一个稳定的公开命令名。做成插件的话，用户关掉插件后这些入口就会变成
「找不到命令」；它本身也不依赖可选库（``markdown`` 已是核心依赖）。

行为
----

- 读 UTF-8 文本，用 :class:`~zmlx.ui.widgets.md_view.MarkdownView` 渲染；
- ``base_url`` 设为文件所在目录，相对图片 / 链接可解析（打开链接指向的本地 md 时
  同样按该 md 文件所在目录解析图片）；
- 相对 ``.md`` 链接在应用内开新标签；指向 zmlx 发布仓
  （``gitee.com/geomech/zmlx``，兼容旧名 ``hydrate``）的 ``blob/tree/raw`` 在线
  Markdown 地址，若本地存在对应文件，则打开**本地** md 而不是网页；图片链接走
  ``gui.open_image``；其它已存在的本地文件交给 ``gui.open_file``；
  ``#锚点`` 与外部网址交给 ``MarkdownView`` 的默认动作；
- ``toc=True`` 时复用 :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser` 的
  左侧标题目录；``toc=False`` 时只开一个 ``MarkdownView``；
- 默认把 ``gui.open_md(...)`` 写进 ``gui_restore``，重启后恢复标签页；
  ``auto_restore=False``（链接打开的存档页等）不写；
- ``setup_ui`` 同时把 ``.md`` / ``.markdown`` 注册给文件处理器，
  ``gui.open_file`` 与拖放会自动分派到这里。

Created by DeepSeek, 2026-12-08
Modified by 小助手, 2026-12-27: 新增发布仓在线 Markdown 地址 → 本地文件的解析
    （``resolve_local_md`` / ``open_local_link``），链到本地 md 时开新标签并保持
    相对图片可显示；其它已存在本地文件交给 ``gui.open_file``。
Modified by Codex, 2026-12-27: 验证报告附标题目录，按文档标题和算例目录区分同名标签。
"""

import os
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from zmlx.system import execute_once

#: 视为 Markdown 的扩展名
_MD_EXTENSIONS = ('.md', '.markdown')
#: 可在图片查看器中打开的扩展名（与旧版链接回调保持一致）
_IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp')
#: Gitee 仓库页面中指向文件的地址类型
_REPO_MODES = ('blob', 'tree', 'raw')
#: 发布仓名（2026-12-22 由 hydrate 更名为 zmlx，旧链接继续识别）
_REPO_NAMES = ('zmlx', 'hydrate')


def _package_dir():
    """当前 ``zmlx`` 包所在目录（绝对路径）."""
    import zmlx
    return os.path.dirname(os.path.abspath(zmlx.__file__))


def _repo_root_dir():
    """Python 侧发布仓根目录（``zmlx`` 包的上一级）."""
    return os.path.dirname(_package_dir())


def _is_inside(root, path):
    """``path`` 是否位于 ``root`` 目录内（规范化后比较，防止 ``..`` 越界）."""
    root = os.path.normcase(os.path.abspath(root))
    path = os.path.normcase(os.path.abspath(path))
    try:
        return os.path.commonpath([root, path]) == root
    except ValueError:
        return False


def _local_md_of_repo_url(url):
    """把 zmlx 发布仓的在线 Markdown 地址解析为本地文件路径；解析不了返回 ``None``.

    只认 ``gitee.com`` 上 ``geomech/zmlx``（及旧名 ``hydrate``）的
    ``blob`` / ``tree`` / ``raw`` 地址，且目标文件必须以 ``.md`` / ``.markdown``
    结尾；分支名按单个路径段处理（``master`` / ``main`` 等）。仓库路径
    ``zmlx/...`` 映射到包目录，其余（如 ``CONTRIBUTING.md``）映射到发布仓根目录。
    本地文件不存在时返回 ``None``，由调用方退回默认的打开网页行为。
    """
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https'):
        return None
    if (parsed.hostname or '').lower() not in ('gitee.com', 'www.gitee.com'):
        return None
    parts = [
        p for p in unquote(parsed.path).replace('\\', '/').split('/') if len(p) > 0
    ]
    # /geomech/<repo>/<blob|tree|raw>/<branch>/<repo path...>
    if len(parts) < 5:
        return None
    if parts[0].lower() != 'geomech' or parts[1].lower() not in _REPO_NAMES:
        return None
    if parts[2].lower() not in _REPO_MODES:
        return None
    rel_parts = parts[4:]  # parts[3] 是分支名
    if not '/'.join(rel_parts).lower().endswith(_MD_EXTENSIONS):
        return None
    package = _package_dir()
    repo_root = _repo_root_dir()
    candidates = []
    if rel_parts[0].lower() == 'zmlx':
        candidate = os.path.normpath(os.path.join(package, *rel_parts[1:]))
        if _is_inside(package, candidate):
            candidates.append(candidate)
    candidate = os.path.normpath(os.path.join(repo_root, *rel_parts))
    if _is_inside(repo_root, candidate):
        candidates.append(candidate)
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def _base_dir_of(base_dir):
    """规范化链接基准：文件路径取所在目录，目录原样返回；``None`` 返回 ``None``."""
    if base_dir is None:
        return None
    try:
        base = os.path.abspath(os.fspath(base_dir))
    except TypeError:
        return None
    return os.path.dirname(base) if os.path.isfile(base) else base


def _local_file_of_url(url, base_dir=None):
    """把 Markdown 链接目标解析成本地已存在文件路径；认不出 / 不存在返回 ``None``.

    支持：发布仓在线 Markdown 地址（仅 md）、``file://`` 地址、绝对路径，以及
    相对 ``base_dir`` 的路径（``#锚点`` 与 ``?查询`` 不参与文件路径匹配）。
    """
    if not isinstance(url, str) or len(url) == 0 or url.startswith('#'):
        return None
    if os.path.isabs(url):
        target = url
    else:
        parsed = urlparse(url)
        if parsed.scheme in ('http', 'https'):
            return _local_md_of_repo_url(url)
        if parsed.scheme == 'file':
            target = url2pathname(unquote(parsed.path))
            if parsed.netloc and parsed.netloc.lower() not in ('', 'localhost'):
                target = '//' + parsed.netloc + target.replace('\\', '/')
        elif parsed.scheme == '':
            path = unquote(parsed.path)
            if len(path) == 0:
                return None
            folder = _base_dir_of(base_dir)
            if folder is None:
                return None
            target = os.path.join(folder, path)
        else:
            return None
    target = os.path.normpath(os.path.abspath(target))
    return target if os.path.isfile(target) else None


def resolve_local_md(url, base_dir=None):
    """把 Markdown 链接目标解析成本地 Markdown 文件路径；解析不到返回 ``None``.

    Args:
        url: 链接目标（相对路径、``file://``、绝对路径，或 zmlx 发布仓的在线
            Markdown 地址，如
            ``https://gitee.com/geomech/zmlx/blob/master/zmlx/verifications/REPORT.md``）。
        base_dir: 当前文档所在目录（或文档文件路径），用于解析相对链接。

    Returns:
        str: 本地 Markdown 文件的绝对路径；不是本地文件 / 不存在 / 非 Markdown 时返回 ``None``。
    """
    target = _local_file_of_url(url, base_dir)
    if target is not None and target.lower().endswith(_MD_EXTENSIONS):
        return target
    return None


def open_local_link(url, base_dir=None):
    """把 Markdown 链接目标按本地文件打开；不是本地文件时返回 ``False``.

    - 本地 Markdown：用 :func:`open_md` 在新标签页打开（基准目录取该文件所在目录，
      因此文档内的相对图片路径可以正常显示；``#锚点`` 会跳转到对应标题）；
    - 本地图片：交给 ``gui.open_image``；
    - 其它已存在的本地文件：交给 ``gui.open_file`` 按扩展名分派（例如 ``.py`` 用
      代码编辑器打开），使文档里的 ``main.py`` / ``result.json`` 等链接不再打开网页。

    Args:
        url: 链接目标原文。
        base_dir: 当前文档所在目录（或文档文件路径），用于解析相对链接。

    Returns:
        bool: 已按本地文件处理返回 ``True``；否则返回 ``False``（调用方走默认动作）。

    Modified by Codex, 2026-12-27: 验证总览和分组报告显示目录，同名结果图用算例名区分。
    """
    target = _local_file_of_url(url, base_dir)
    if target is None:
        return False
    ext = os.path.splitext(target)[1].lower()
    root = os.path.join(_package_dir(), 'verifications')
    verification = _is_inside(root, target)
    if ext in _MD_EXTENSIONS:
        try:
            # 总览、分组及外部对照较长。单个基础算例保留完整阅读宽度。
            toc = verification and os.path.relpath(target, root).count(os.sep) <= 1
            view = open_md(target, auto_restore=False, toc=toc)
        except Exception as err:
            print(f'Warning: 本地 Markdown <{target}> 打开失败: {err}')
            return False
        fragment = unquote(urlparse(url).fragment)
        if view is not None and len(fragment) > 0:
            content = getattr(view, 'content', view)
            scroll = getattr(content, '_scroll_to_anchor', None)
            if callable(scroll):
                try:
                    scroll(fragment)
                except Exception as err:
                    print(f'Warning: 跳转到锚点 <{fragment}> 失败: {err}')
        return True
    from zmlx.ui import gui

    if ext in _IMAGE_EXTENSIONS:
        caption = os.path.basename(target)
        if verification and caption.lower() == 'result.png':
            caption = os.path.basename(os.path.dirname(target)) + ' · ' + caption
        gui.open_image(target, caption=caption)
        return True
    func = gui.get_func('open_file') if gui.exists() else None
    if callable(func):
        try:
            func(target)
            return True
        except Exception as err:
            print(f'Warning: 打开本地文件 <{target}> 失败: {err}')
    return False


def open_md(path, caption=None, on_top=True, toc=False, restore=None,
            auto_restore=True, link_callback=None, content_factory=None,
            keep_link_callback=False, icon='info', tooltip=None):
    """用 :class:`MarkdownView` 打开一个本地 Markdown 文件.

    与「帮助 → ReadMe / 关于 → 日志」共用同一个渲染控件；区别是本命令接受
    **任意路径**，且默认会把文件路径写进 ``gui_restore``，重启后自动恢复。

    Args:
        path: 本地 ``.md`` / ``.markdown`` 文件路径（``str`` 或 ``PathLike``）。
        caption: 标签页标题。默认用文件名，随包验证 ReadMe 和带目录的验证报告用一级标题。
        on_top: 是否置顶；默认 ``True``。
        toc: 是否显示左侧标题目录；``True`` 时使用
            :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser`，``False``
            时只开一个 ``MarkdownView``。默认 ``False``。
        restore: 显式指定 ``gui_restore`` 字符串；``None`` 时按 ``auto_restore`` 决定。
        auto_restore: 未给 ``restore`` 时是否自动写 ``gui.open_md(...)``；
            由链接打开、不希望重启恢复的页面传 ``False``。
        link_callback: 自定义链接回调；``None`` 时用内置的本地链接处理（相对 md、
            发布仓在线 md 地址映射到本地文件、图片及其它本地文件）。
        content_factory: 仅 ``toc=True`` 时使用；一个返回 ``MarkdownView`` 子类
            实例的可调用对象（如 ReadMe 的 ``_ReadMeContent``），用于保留专用正文。
        keep_link_callback: 为 ``True`` 时不覆盖 ``content_factory`` 内部已设置的
            链接回调（ReadMe 的 ``_on_link`` 就靠自己设置）。
        icon: 标签页图标名；默认 ``'info'``。
        tooltip: 标签页工具提示；``None`` 表示不设。

    Returns:
        ``MarkdownView`` / ``MarkdownBrowser`` 控件；路径非法 / 文件不存在 /
        读取失败时返回 ``None``。

    Example:
        >>> gui.open_md(r'D:/docs/说明.md')
        >>> gui.open_md(r'D:/docs/说明.md', caption='说明', toc=True)

    Modified by Codex, 2026-12-27: 从验证文档首行取默认标签名，避免同名 ReadMe 相互覆盖。
    """
    from zmlx.system import read_text
    from zmlx.ui import gui
    from zmlx.ui.widgets.md_view import MarkdownView

    if not isinstance(path, (str, os.PathLike)):
        print(f'open_md: path 必须是字符串或 PathLike，收到 {type(path).__name__}')
        return None
    path = os.path.abspath(os.fspath(path))
    if not os.path.isfile(path):
        print(f'open_md: 文件不存在: {path}')
        return None
    text = read_text(path, encoding='utf-8')
    if text is None:
        print(f'open_md: 无法读取文件: {path}')
        return None
    base = os.path.dirname(path)
    if not caption:
        caption = os.path.basename(path)
        if ((toc or caption.lower() == 'readme.md')
                and _is_inside(os.path.join(_package_dir(), 'verifications'), path)):
            title = text.partition('\n')[0].strip()
            if title.startswith('# '):
                caption = title[2:].strip()
    if restore is None and auto_restore:
        restore = (
            f'gui.open_md({path!r}, caption={caption!r}, '
            f'on_top={on_top!r}, toc={toc!r})'
        )
    if link_callback is not None and not callable(link_callback):
        raise ValueError('link_callback 必须是可调用对象或 None')
    if content_factory is not None and not callable(content_factory):
        raise ValueError('content_factory 必须是可调用对象或 None')

    def on_link(url):
        """处理本地链接：本地 md 继续开标签，图片走图片查看器，其余本地文件本地打开.

        ``zmlx://gui/<命令名>`` 与 ReadMe 的专用链接协议保持一致：在 GUI 里调用那个
        gui 命令（例如 ``zmlx://gui/show_env_edit``），不把它丢给系统浏览器。
        指向发布仓的在线 Markdown 地址若在本地存在，也按本地文件打开（见
        :func:`open_local_link`）。
        """
        if not isinstance(url, str) or len(url) == 0 or url.startswith('#'):
            return False
        if url.startswith('zmlx://gui/'):
            name = url[len('zmlx://gui/'):].split('/')[-1]
            func = gui.get_func(name) if gui.exists() else None
            if func is None:
                print(f'Warning: Markdown 链接 <{url}> 找不到对应的 gui 函数，已忽略')
                return True
            try:
                func()
            except Exception as err:
                print(f'Warning: 执行 gui.{name}() 失败: {err}')
            return True
        # 链接打开的文档不写 gui_restore，否则点进去看过的存档页会在重启时自动弹回来。
        return open_local_link(url, base)

    handler = None if keep_link_callback else (
        on_link if link_callback is None else link_callback
    )

    def set_restore(w):
        if restore is not None:
            w.gui_restore = restore

    if toc:
        from zmlx.ui.widgets.markdown_browser import MarkdownBrowser

        type_kw = {}
        if content_factory is not None:
            type_kw['content_factory'] = content_factory

        def oper_browser(w: MarkdownBrowser):
            w.set_markdown(text, base_url=base, status=path, link_callback=handler)
            set_restore(w)

        return gui.get_widget(
            MarkdownBrowser, caption=caption, on_top=on_top, icon=icon,
            tooltip=tooltip, type_kw=type_kw or None, oper=oper_browser,
        )

    def oper(w: MarkdownView):
        w.set_markdown(text, base_url=base)
        if handler is not None:
            w.set_link_callback(handler)
        w.set_status(path)
        set_restore(w)

    return gui.get_widget(
        MarkdownView, caption=caption, on_top=on_top, icon=icon,
        tooltip=tooltip, oper=oper
    )


@execute_once(file=__file__)
def setup_ui():
    """注册 ``gui.open_md`` + ``.md`` / ``.markdown`` 文件类型."""
    from zmlx.ui import gui

    gui.add_func('open_md', open_md)
    gui.add_file_handler('Markdown 文档', ['.md', '.markdown'], open_md)
