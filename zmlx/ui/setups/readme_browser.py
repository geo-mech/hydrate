"""README.md 控件（左侧标题目录 + 右侧正文）+ 命令 ``gui.show_readme`` + 「帮助 → ReadMe」菜单项.

**本文件包含 ReadMe 专用正文**：:class:`_ReadMeContent`、入口 :func:`show_readme`、
菜单项与命令都在这里；左侧目录 / 滚动同步的通用逻辑在
``zmlx.ui.widgets.markdown_browser.MarkdownBrowser``。``ReadMeBrowser`` 自
2026-12-08 起已弃用（2027-12-08 删除），只为外部兼容保留。

⚠️ **2026-10-31 由 ``zmlx/ui/tabs/readme_browser.py`` 搬到 ``setups/``**（原模块删除、
**不留垫片**），同时把 `MainWindow.show_readme` 的方法体与「帮助 → ReadMe」那条
``add_action`` 原样搬到这里。控件本体一字未改。

为什么在 ``setups/`` 而不是 ``tabs/``
------------------------------------

判据是 ``setups/AGENTS.md`` §1 那条：**关掉它，软件还能不能正常用？**

- **不能** —— 它是**欢迎页**：``main.py`` 的 ``__on_show`` 在启动时按 ``app_data`` 的
  ``show_readme`` 设置（默认 ``Yes``）**自动打开**它。做成插件的话，「关掉插件」与
  「启动时显示欢迎页」就变成两个互相打架的开关，而且用户根本没有预期「欢迎页」是个插件。
- 它也**带着菜单项与快捷键**（``帮助 → ReadMe``、``F1``、**还在工具栏上**），
  不只是一个「被装配层打开成页面」的控件 —— ``tabs/`` 收的是后者。

⚠️ 由 ``setups/__init__.py`` 的 ``setup_ui()`` 统一调用（那里是**唯一**的登记点）。

菜单与命令（**与搬迁前完全一致**）
----------------------------------

=========================  ==================================================
项                          值
=========================  ==================================================
菜单                        帮助 → ReadMe（``name='readme'``、``icon='info'``、``F1``、**在工具栏上**）
命令                        ``gui.show_readme()``
标签页                      标题「ReadMe」，``gui_restore = 'gui.show_readme()'``
=========================  ==================================================

⚠️ **命令名 ``show_readme`` 不能改** —— 它被至少四处按**名字**引用：

1. 启动时的 `__on_show`（``main.py``）—— 决定要不要、什么时候显示欢迎页；
2. 历史标签页的 ``gui_restore``；
3. ``ReadMe`` 正文里的 ``zmlx://gui/show_readme`` 链接与 ``tabs/about.py`` 的按钮 / 菜单；
4. ``scen/ai_assistant``（按命令名调它）。

⚠️ **``app_data`` 里的 ``show_readme`` 键有两个含义**，别混：

| 位置 | 类型 | 含义 |
|---|---|---|
| ``app_data.getenv('show_readme')`` | ``'Yes'`` / ``'No'`` | **启动时要不要显示欢迎页**（「设置 → 系统」里的开关） |
| ``app_data.get('show_readme')`` | callable / 无 | ⚠️ **可替换的实现**（内存键，历史扩展点） |

本文件的 :func:`show_readme` 先查后者：**有人接管就调它，否则开自己的标签页**。
这个间接层原样保留了 —— 虽然现在全仓没人往里塞函数，但它是**签名之外的约定**，
删掉会让将来（或外部脚本）的接管静默失效。

下面是控件本身的说明
--------------------

README.md 控件（左侧标题目录 + 右侧正文）.

本文件提供两个类:

- :class:`_ReadMeContent`（私有）: ReadMe 的**正文**. 继承
  :class:`~zmlx.ui.widgets.md_view.MarkdownView` —— ReadMe 本质就是一个 Markdown 文档, 交给
  MarkdownView 渲染即可, 于是自动获得「``markdown``（核心依赖）转 HTML 渲染、源码环境
  未装时回退 Qt 自带 ``setMarkdown``」的行为、右键菜单里的渲染方式开关, 以及文档内
  ``#锚点`` 原地跳转.
- :class:`ReadMeBrowser`（对外）: ReadMe **专用**容器, 继承通用
  :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser`（``QSplitter`` + 左目录 +
  右正文）；只负责把正文换成 ``_ReadMeContent``，目录 / 滚动同步逻辑在父类里。
  ``gui.open_md(toc=True)`` 直接用父类，不再经过本类。

⚠️ 对外的类型名（``ReadMeBrowser``）与构造签名（``ReadMeBrowser(parent=None)``）**保持不变**,
因此 ``show_readme()`` 等处无需任何改动.

目录数据取自**已渲染的文档**（``MarkdownView.get_headings()``, 读 ``QTextDocument`` 里的
heading 块）, 而不是重新解析 markdown 源码 —— 这样目录与正文必然一致, 且两条渲染路径都通用.
点击跳转复用 MarkdownView 现成的 ``_scroll_to_anchor``.

正文里点击链接的处理见 :meth:`_ReadMeContent._on_link`: 除了交给
:func:`zmlx.ui.alg.open_url`, ReadMe 里那几个"能在本地做"的链接会被就地处理 ——
微信/联系作者 → 显示本地二维码图片; 帮助 → 用户 → 登录 → 打开登录控件; ``zmlx/demo`` → 打开 GUI
自带的 Demo 浏览器; ``zmlx/demos/ReadMe.md`` → 用 ``gui.open_md`` 打开本地文件;
新建Issue → 打开 GUI 自带的反馈工具。指向发布仓的在线 Markdown 地址（如
``.../zmlx/verifications/REPORT.md``）若本地存在，会打开本地 md 标签页而不是网页
（见 :func:`zmlx.ui.setups.open_md.open_local_link`）。

另有一类**gui 链接** ``zmlx://gui/<gui 函数名>``: 点它等于点了对应的那个菜单项（见
:meth:`_ReadMeContent._trigger_gui`）。正文里写「设置 → 系统」这类**说明文字**的地方
有好几处, 我们不去猜哪些该变成入口 —— 只有正文自己写成 ``zmlx://gui/...`` 的才挂上动作
（目前是「隐私声明」一节的 ``show_env_edit`` 与 ``show_feedbacks_view``）。加新链接时写
**gui 函数名**（即 ``gui.xxx()`` 里的 ``xxx``, 也是 ``gui.add_func`` 注册的那个名字）。

Modified by DeepSeek, 2026-09-14
Modified by DeepSeek, 2026-10-06: 改为继承 MarkdownView（原先直接继承 TextBrowser 并自行 setMarkdown）
Modified by DeepSeek, 2026-10-06: 给 ReadMe 里的几个链接加上本地处理（微信二维码 / 登录 / Demo 浏览器等）
Modified by DeepSeek, 2026-10-07: 拆为 _ReadMeContent(正文) + ReadMeBrowser(左目录容器)，逻辑仍只在本文件内
Modified by DeepSeek, 2026-10-10: 支持 ``zmlx://gui/<gui 函数名>``（正文里点一下就打开对应页面）
Modified by DeepSeek, 2026-12-08: 目录/滚动同步逻辑上移到
    ``zmlx.ui.widgets.markdown_browser.MarkdownBrowser``；本文件的
    ``ReadMeBrowser`` 改为它的 ReadMe 专用子类，默认行为不变。
"""

import os

from zmlx.system import app_data, execute_once, log, warn
from zmlx.ui.alg import create_action, open_url
from zmlx.ui.gui_buffer import gui
from zmlx.ui.pyqt import QtCore, QtWidgets
from zmlx.ui.widgets.markdown_browser import MarkdownBrowser
from zmlx.ui.widgets.md_view import MarkdownView

#: 菜单图标：base64 内联 SVG（规格同 ``zmlx/ui/data/zml_icons/icons_src/svg/``：
#: 128px 画布、24 单位坐标、圆角底 + 白色图形；``load_icon`` 会预渲染 7 个尺寸）。
_ICON_BOOK = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMEVBNUU5Ii8+PHBhdGggZD0iTTEyIDcuNGMtMS44LTEuNC00LTEuOS02LjQtMS43djExYzIuNC0uMiA0LjYuMyA2LjQgMS43IDEuOC0xLjQgNC0xLjkgNi40LTEuN3YtMTFjLTIuNC0uMi00LjYuMy02LjQgMS43eiIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS40Ii8+PHBhdGggZD0iTTEyIDcuNHYxMSIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS4xIi8+PC9nPjwvc3ZnPg=='


class _ReadMeContent(MarkdownView):
    """ReadMe 正文（原 ReadMeBrowser 的实现, 逻辑未变）.

    只负责把 markdown 渲染出来、并处理链接点击; 「左侧目录」由
    :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser` 容器提供.
    """

    # 每次载入完 ReadMe 之后发出, 供容器按新正文重建左侧目录
    markdown_loaded = QtCore.pyqtSignal()

    # 正文里「点一下等于点了某个菜单」的链接协议: ``zmlx://gui/<gui 函数名>``
    GUI_SCHEME = 'zmlx://gui/'

    def __init__(self, parent=None):
        self._base_dir = None  # md 文件所在目录, 用来解析文档里的相对链接
        self._anchors = {}     # {链接文字: href}, 用来认出下面那些"特殊链接"
        super(_ReadMeContent, self).__init__(parent)
        self._load()
        self.context_actions.append(create_action(self, "重新载入ReadMe", slot=self._load))
        self.context_actions.append(create_action(self, "关于", slot=gui.show_about))
        self.context_actions.append(create_action(self, "登录", slot=gui.show_reg_tool))

    # ------------------------------------------------------------------
    # 加载
    # ------------------------------------------------------------------
    def _load(self):
        # README 只存在于包内 zmlx/data/ 目录（仓库根目录的副本已删除），直接读它即可：
        # pip 安装环境与开发环境读到的是同一个文件，不再需要任何同步步骤。
        from zmlx.data import get_path as data_path
        from zmlx.data import read_doc

        path = data_path('README.md')
        text = read_doc('README.md')
        if text is not None:
            self._base_dir = os.path.dirname(path)
            # 基准目录 = md 文件所在目录, 让文档里的相对链接/图片能解析
            self.set_markdown(text, base_url=self._base_dir)
            self._anchors = self._collect_anchors()
            # 明确指定"点击链接之后做什么"(见 _on_link)
            self.set_link_callback(self._on_link)
            self.set_status(path)
            self.markdown_loaded.emit()
        else:
            self.setText("未找到ReadMe文件, 并已经尝试打开代码库的主页")
            open_url(
                url='https://gitee.com/geomech/zmlx',
                on_top=True,
                caption='IGG-Hydrate',
                icon='home'
            )

    def _collect_anchors(self):
        """把文档里的链接收集成 ``{链接文字: href}``.

        有了它, 那些要在本地特殊处理的链接就能**按文字**认出来: README 里换了网址（例如 issues
        的 ID 变了）也不会让这些处理失效.
        """
        result = {}
        block = self.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and len(frag.text().strip()) > 0:
                    fmt = frag.charFormat()
                    if fmt.isAnchor() and len(fmt.anchorHref()) > 0:
                        result.setdefault(frag.text().strip(), fmt.anchorHref())
                it += 1
            block = block.next()
        return result

    @staticmethod
    def _href_of(anchors, *texts):
        """按链接文字找 href: 先精确匹配, 再按传入顺序做包含匹配; 找不到返回 ``None``."""
        for text in texts:
            if text in anchors:
                return anchors[text]
        for text in texts:
            for key, href in anchors.items():
                if text in key:
                    return href
        return None

    # ------------------------------------------------------------------
    # 点击链接
    # ------------------------------------------------------------------
    def _on_link(self, url):
        """处理 ReadMe 里的超链接点击.

        Args:
            url: 链接目标地址（控件直接给出 ``href`` 原文）。

        Returns:
            bool: ``True`` 表示已自行处理（控件不再做别的）; ``False`` 表示交给控件的默认动作。

        通用的几条:

        - 空链接（如 ``[文字]()``）: 直接忽略（否则会被解析成基准目录并打开）;
        - 文档内 ``#锚点``: 返回 ``False``, 让控件原地滚动到对应标题;
        - 菜单协议 ``zmlx://gui/<gui 函数名>``: 见 :meth:`_trigger_gui`, 直接调用那个
          gui 函数 —— 它正是对应菜单项的 ``slot``（例如 ``zmlx://gui/show_env_edit``
          = 「设置 → 系统」）;
        - 相对路径（如 ``docs/xxx.md``）与发布仓在线 Markdown 地址
          （如 ``https://gitee.com/geomech/zmlx/blob/master/zmlx/verifications/REPORT.md``）:
          由 :func:`zmlx.ui.setups.open_md.open_local_link` 解析成本地文件，md 在应用内开新标签
          （相对图片按该 md 所在目录显示），图片 / 其它本地文件也本地打开；
        - 其余（``http(s)`` / ``mailto:`` / 自定义协议）: 交给 :func:`zmlx.ui.alg.open_url`
          —— 有 GUI 时开标签页, 否则交给系统浏览器。

        ReadMe 里这几个链接**能在本地做就不去开浏览器**（按链接文字识别, 网址变了也生效）:

        ========================  ==========================================================
        链接文字                   点击之后
        ========================  ==========================================================
        微信 / 联系作者             用 ``gui.open_image`` 显示 ``zml_icons/zzb_wechat.png``
        登录页面                    打开登录控件（``gui.show_reg_tool``）
        ``zmlx/demo``             打开 GUI 自带的 Demo 浏览器（``gui.show_demo``）
        ``zmlx/demos/ReadMe.md``   用 MarkdownView 打开本地的 ``zmlx/demos/ReadMe.md``
        新建Issue                  打开 GUI 自带的反馈工具（``gui.show_feedback``）
        ========================  ==========================================================

        ⚠️ **登录只认「登录页面」这一个链接文字**：README 的对应小节里, 正文多次提到
        「帮助 → 用户 → 登录」「未登录」等字样, 它们只是**说明文字**, 不该都变成
        入口 —— 否则把本机与邮箱关联那一段几乎每个词都能点开登录控件, 反而看不出该点哪一个。

        ⚠️ 而 ``zmlx://gui/...`` 恰恰相反: 它必须**由正文自己写出来**才会生效 —— 正文里那些
        「设置 → 系统」「帮助 → 查询 → 反馈记录」之类纯粹是**说明文字**（登录一节里
        就有好几处）, 我们不去猜哪一个该变成入口, 只有写成 ``zmlx://gui/...`` 的才挂上动作。

        本地处理失败时（例如没有 GUI、或本地文件不存在）会自动退回成"用 ``open_url`` 打开原网址"。
        """
        if len(url) == 0:
            return True
        if url.startswith('#'):
            return False
        if url.startswith(self.GUI_SCHEME):
            return self._trigger_gui(url)
        for texts, action in (
                (('微信', '联系作者'), self._show_wechat),
                (('登录页面', '注册页面'), self._show_reg_tool),
                (('zmlx/demos/ReadMe.md',), self._show_demo_readme),
                (('zmlx/demo', 'demo'), self._show_demo),
                (('新建Issue',), self._show_feedback),
        ):
            href = self._href_of(self._anchors, *texts)
            if href is not None and href == url:
                try:
                    action()
                    return True
                except Exception as err:
                    print(f'Warning: 本地处理 <{url}> 失败, 改为打开网页: {err}')
                    break
        from zmlx.data import get_path as data_path
        from zmlx.ui.setups.about import _DOC_CAPTIONS, _doc_name_of_link
        from zmlx.ui.setups.open_md import open_local_link

        name = _doc_name_of_link(url, os.path.dirname(data_path('CHANGELOG.md')))
        if name is not None:
            gui.open_md(
                data_path(name),
                caption=_DOC_CAPTIONS.get(name, os.path.splitext(name)[0]),
                auto_restore=False,
            )
            return True
        # 指向发布仓的在线 md、相对路径 md、图片及其它本地文件：都在本地打开，
        # 不再丢给网页/浏览器（链接指向的 md 里的相对图片按它自己的目录解析）。
        if open_local_link(url, self._base_dir):
            return True
        target = url
        if '://' not in url and not url.startswith('mailto:') and self._base_dir is not None:
            path = os.path.normpath(os.path.join(self._base_dir, url))
            if os.path.exists(path):
                target = path
        open_url(url=target)
        return True

    # ------------------------------------------------------------------
    # 正文里的「菜单链接」: zmlx://gui/<gui 函数名>
    # ------------------------------------------------------------------
    @classmethod
    def _gui_func(cls, url):
        """``zmlx://gui/show_env_edit`` -> 注册在 gui 里的那个函数（认不出返回 ``None``）.

        链接里写的是 :attr:`GuiApi.funcs` 里的**函数名**（也就是 ``gui.xxx()`` 里的
        ``xxx``）—— 「设置 → 系统」是 ``show_env_edit``、「帮助 → 用户 → 反馈记录」
        是 ``show_feedbacks_view``（见 ``plugins/user_admin.py`` 的
        ``gui.add_func``）。菜单项的 ``slot`` 就是它们, 所以点链接与点菜单**走同一个函数**。

        ⚠️ 为什么不写 ``zmlx://menu/<动作名>`` 再去 ``MainWindow.trigger``: 那样要多绕一层
        「按 ``objectName`` 反查 QAction」, 而 ``trigger`` 认不出时会打印一句 warning、
        再触发一个临时建出来的空 action（什么也不做）—— 名字对不对, 从它那里看不出来。
        直接取 gui 函数没有这个中间层: 名字不在表里就是 ``None``, 判得出来也说得清。

        ⚠️ 路径段按 ``/`` 切分时**不做 URL 解码**: Qt 给回调的就是 href 原文, 而 ``QUrl``
        会把非 ASCII 的 ``path()`` 编成百分号形式。
        """
        if not url.startswith(cls.GUI_SCHEME):
            return None
        parts = [p for p in url[len(cls.GUI_SCHEME):].split('/') if len(p) > 0]
        if len(parts) == 0:
            return None
        if not gui.exists():  # 无 GUI: 函数表是空的
            return None
        func = gui.get_func(parts[-1])
        return func if callable(func) else None

    def _trigger_gui(self, url):
        """调用 ``zmlx://gui/...`` 指向的 gui 函数（等价于点了对应的那个菜单项）.

        Returns:
            bool: 一定要返回 ``True`` —— 认不出的链接也**不能**退回 ``open_url``:
            否则会拿这个自定义协议去烦系统（要么弹"找不到应用", 要么真去开一个网页）。
        """
        func = self._gui_func(url)
        name = url[len(self.GUI_SCHEME):].split('/')[-1]
        if func is None:
            print(f'Warning: ReadMe 里的链接 <{url}> 找不到对应的 gui 函数, 已忽略')
            return True
        try:
            func()
        except Exception as err:
            print(f'Warning: 执行 gui.{name}() 失败: {err}')
            return True
        log(f'run <{name}>',  # 与在菜单里点它的日志一致
            tag=f'run <{name}>')
        self._restore_after_gui()
        return True

    def _restore_after_gui(self):
        """执行完 gui 函数后把焦点还给 ReadMe 正文.

        ⚠️ **千万不要在这里 ``gui.show_readme()``**: 这两个函数都是"打开某个标签页"
        （``show_env_edit`` / ``show_feedbacks_view``）, 再调一次会把 ReadMe 顶到前面,
        用户根本看不到刚打开的那一页。
        """
        try:
            self.setFocus()
        except Exception:
            pass  # 控件正被销毁时忽略即可

    # ------------------------------------------------------------------
    # 几个特殊链接的本地实现
    # ------------------------------------------------------------------
    @staticmethod
    def _show_wechat():
        """显示作者的微信二维码：本地图片, 用 ImageView 开一个新标签页（``gui.open_image``）."""
        from zmlx.ui.settings import find_icon_file
        path = find_icon_file('zzb_wechat')
        if path is None:
            raise FileNotFoundError('未找到 zzb_wechat 图片')
        gui.open_image(path, caption='微信')

    @staticmethod
    def _show_demo():
        """打开 GUI 自带的 Demo 浏览器（等价于菜单/工具栏里的 Demo 入口）.

        Modified by DeepSeek, 2026-12-08: 插件「示例中心」被禁用时，
            ``gui.show_demo`` 是占位函数（只打印提示、不建页面）；这里先识别出来并
            抛错，让 ``_on_link`` 退回打开 Gitee 的 demos 页面，而不是静默无反应。
        """
        if not gui.exists():
            raise RuntimeError('当前没有 GUI')
        func = gui.get_func('show_demo')
        if func is None:
            raise RuntimeError('找不到 gui.show_demo')
        doc = getattr(func, '__doc__', '') or ''
        if '占位' in doc:
            raise RuntimeError('插件「示例中心」未启用')
        gui.show_demo()

    @staticmethod
    def _show_feedback():
        """"新建 Issue" 在本地对应的入口: GUI 自带的反馈工具."""
        gui.show_feedback()

    @staticmethod
    def _show_reg_tool():
        """"菜单：帮助 → 用户 → 登录"在本地对应的入口: 直接打开登录控件."""
        gui.show_reg_tool()

    @staticmethod
    def _show_demo_readme():
        """用 ``gui.open_md`` 打开本地的 ``zmlx/demos/ReadMe.md``（而不是去开 gitee 网页）.

        ⚠️ 目录名用**新名** ``demos``：``demos/`` 由 ``demo/`` 改名为复数，
        ``get_path('demo', ...)`` 会拼出已不存在的 ``zmlx/demo/ReadMe.md``，
        于是本地处理失败、退回 ``open_url`` 去开网页。

        Modified by DeepSeek, 2026-12-08: 改用 ``gui.open_md``（``auto_restore=False``）。
        """
        from zmlx import get_path
        path = get_path('demos', 'ReadMe.md')
        if not os.path.isfile(path):
            raise FileNotFoundError(f'未找到本地的 {path}')
        gui.open_md(path, caption='Demo ReadMe', on_top=True, auto_restore=False)


class ReadMeBrowser(MarkdownBrowser):
    """ReadMe 专用容器：左侧目录 + ``_ReadMeContent`` 正文.

    ReadMe 页（``gui.show_readme``）用它；默认载入 ``zmlx/data/README.md``，并保留
    ``_ReadMeContent`` 的专用链接 / 右键增强。**通用** Markdown 目录页请直接用
    :class:`~zmlx.ui.widgets.markdown_browser.MarkdownBrowser`
    （``gui.open_md(toc=True)`` 就是这么用的），不需要再经过本类。

    ⚠️ **2026-12-08 起弃用**：``show_readme`` 已改走
    ``gui.open_md(..., content_factory=_ReadMeContent, keep_link_callback=True)``；
    本类只为外部兼容保留，**2027-12-08 删除**。新代码请用 ``gui.open_md`` /
    ``MarkdownBrowser``，不要再用本类。

    构造签名保持 ``ReadMeBrowser(parent=None)``；``content`` / ``plain`` 是关键字参数。
    ``plain=True`` 仍可新建空白 ``MarkdownView``（兼容旧调用；新代码用 MarkdownBrowser）。

    Modified by DeepSeek, 2026-12-08: 目录/滚动同步逻辑上移到 MarkdownBrowser，
        本类只负责「ReadMe 默认正文」；同日起弃用。
    """

    def __init__(self, parent=None, *, content=None, plain=False):
        warn(
            'ReadMeBrowser 已弃用（2026-12-08）：请改用 gui.open_md(..., toc=True) '
            '或 MarkdownBrowser；本类将在 2027-12-08 删除。',
            DeprecationWarning,
            stacklevel=2,
        )
        if content is None:
            content = MarkdownView() if plain else _ReadMeContent()
        super().__init__(parent, content=content)


# ============================================================
# 测试
# ============================================================

# ============================================================
# 入口：菜单「帮助 → ReadMe」与命令 gui.show_readme
# ============================================================

def show_readme():
    """打开「ReadMe」标签页；同时也是 GUI 命令 ``gui.show_readme()``.

    ⚠️ 由 ``MainWindow.show_readme`` **原样搬来**（2026-10-31）：那段代码靠「主窗口的
    公开方法被自动注册成 ``gui.xxx``」提供命令；方法搬走后那条链断了，所以本文件的
    :func:`setup_ui` 用 ``gui.add_func('show_readme', show_readme)`` **显式补上**。

    ⚠️ **先查 ``app_data.get('show_readme')``**：那是一个**可替换实现**的历史扩展点
    （与「启动时是否显示」用的 ``getenv('show_readme')`` 是两个不同的键，见模块文档）。
    有人接管就调它、不再自己开标签页 —— 这层间接**原样保留**，别当成冗余删掉。

    Modified by DeepSeek, 2026-12-08: 改走
        ``gui.open_md(..., content_factory=_ReadMeContent, keep_link_callback=True)``，
        不再直接创建 ``ReadMeBrowser``。
    """
    f = app_data.get("show_readme")
    if callable(f):
        f()
    else:
        from zmlx.data import get_path as data_path
        gui.open_md(
            data_path('README.md'),
            caption='ReadMe',
            toc=True,
            restore='gui.show_readme()',
            content_factory=_ReadMeContent,
            keep_link_callback=True,
            icon=_ICON_BOOK,
            tooltip='显示ReadMe信息，与IGG-Hydrate网站首页的ReadMe保持一致',
        )


@execute_once(file=__file__)
def setup_ui():
    """注册命令 ``gui.show_readme`` + 菜单项「帮助 → ReadMe」（``F1``、工具栏）.

    ⚠️ **``menu="帮助"`` 必须与 ``main.py`` 里那一处逐字相同**，否则 ``get_menu`` 会另建
    一个同名顶层菜单，界面上出现两个「帮助」。

    ⚠️ **``on_toolbar=True`` 不能丢**：这一项在工具栏上有一个图标按钮，去掉它按钮就消失。

    ⚠️ **``name='readme'`` / ``F1`` / ``icon='info'`` 保持原样**：ribbon 配置、已保存的
    界面布局与用户肌肉记忆都按它们定位。
    """
    gui.add_func('show_readme', show_readme)

    gui.add_action(
        menu="帮助",
        name="readme",
        icon=_ICON_BOOK,
        text="ReadMe",
        shortcut="F1",
        slot=show_readme,
        on_toolbar=True,
        overwrite=False,
    )


def test_1():
    import sys
    app = QtWidgets.QApplication(sys.argv)
    w = ReadMeBrowser()
    w.setWindowTitle('ReadMeBrowser 演示（左目录 + 右正文）')
    w.resize(900, 620)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    test_1()
