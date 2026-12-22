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
- ``base_url`` 设为文件所在目录，相对图片 / 链接可解析；
- 相对 ``.md`` 链接在应用内开新标签；图片链接走 ``gui.open_image``；
  ``#锚点`` 与外部网址交给 ``MarkdownView`` 的默认动作；
- ``toc=True`` 时复用 :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser` 的
  左侧标题目录；``toc=False`` 时只开一个 ``MarkdownView``；
- 默认把 ``gui.open_md(...)`` 写进 ``gui_restore``，重启后恢复标签页；
  ``auto_restore=False``（链接打开的存档页等）不写；
- ``setup_ui`` 同时把 ``.md`` / ``.markdown`` 注册给文件处理器，
  ``gui.open_file`` 与拖放会自动分派到这里。

Created by DeepSeek, 2026-12-08
"""

import os
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from zmlx.system import execute_once


def open_md(path, caption=None, on_top=True, toc=False, restore=None,
            auto_restore=True, link_callback=None, content_factory=None,
            keep_link_callback=False, icon='info', tooltip=None):
    """用 :class:`MarkdownView` 打开一个本地 Markdown 文件.

    与「帮助 → ReadMe / 关于 → 日志」共用同一个渲染控件；区别是本命令接受
    **任意路径**，且默认会把文件路径写进 ``gui_restore``，重启后自动恢复。

    Args:
        path: 本地 ``.md`` / ``.markdown`` 文件路径（``str`` 或 ``PathLike``）。
        caption: 标签页标题；``None`` 时用文件名。
        on_top: 是否置顶；默认 ``True``。
        toc: 是否显示左侧标题目录；``True`` 时使用
            :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser`，``False``
            时只开一个 ``MarkdownView``。默认 ``False``。
        restore: 显式指定 ``gui_restore`` 字符串；``None`` 时按 ``auto_restore`` 决定。
        auto_restore: 未给 ``restore`` 时是否自动写 ``gui.open_md(...)``；
            由链接打开、不希望重启恢复的页面传 ``False``。
        link_callback: 自定义链接回调；``None`` 时用内置的相对链接处理。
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
        """处理相对链接：``.md`` 继续开标签，图片走图片查看器，其余交给默认动作.

        ``zmlx://gui/<命令名>`` 与 ReadMe 的专用链接协议保持一致：在 GUI 里调用那个
        gui 命令（例如 ``zmlx://gui/show_env_edit``），不把它丢给系统浏览器。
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
        if os.path.isabs(url):
            target = url
        else:
            parsed = urlparse(url)
            if parsed.scheme in ('http', 'https', 'mailto', 'tel'):
                return False
            if parsed.scheme == 'file':
                target = url2pathname(unquote(parsed.path))
            elif parsed.scheme == '':
                target = os.path.join(base, unquote(parsed.path))
            else:
                return False
        target = os.path.normpath(target)
        if not os.path.isfile(target):
            return False
        ext = os.path.splitext(target)[1].lower()
        if ext in ('.md', '.markdown'):
            # 与 ReadMe / 关于页的文档链接一致：从链接打开的文档不写 gui_restore，
            # 否则点进去看过的存档页会在每次重启时自动弹回来。
            open_md(target, caption=os.path.basename(target), auto_restore=False)
            return True
        if ext in ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'):
            gui.open_image(target, caption=os.path.basename(target))
            return True
        return False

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
