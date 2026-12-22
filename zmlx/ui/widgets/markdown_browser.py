"""通用 Markdown 阅读控件: 左侧标题目录 + 右侧正文.

与 :class:`~zmlx.ui.widgets.md_view.MarkdownView` 的区别只有一个：它多了一个
左侧的标题目录，并随正文滚动同步高亮。ReadMe 页的 ``ReadMeBrowser`` 是它的
ReadMe 专用子类（正文换成 ``_ReadMeContent``）；``gui.open_md(toc=True)`` 直接
用它做通用目录页。

标题层级做**归一化**（减去文档里的最小层级）：正文若只有 ``###`` / ``####``，
按绝对层级缩进会整列缩到第三级；归一化后 ``###`` 顶格、``####`` 缩进一级 ——
GitHub 的侧边目录也是这么处理的。

Created by DeepSeek, 2026-12-08
"""

from zmlx.ui.pyqt import QtCore, QtWidgets
from zmlx.ui.widgets.md_view import MarkdownView


class MarkdownBrowser(QtWidgets.QWidget):
    """Markdown 控件: 左侧标题目录 + 右侧正文.

    Attributes:
        content: 右侧正文（``MarkdownView``；子类可换成它的子类）。
        toc: 左侧目录树（``QTreeWidget``）; 每项用 ``UserRole`` 存对应标题的锚点。

    ``content_factory`` 是可选的可调用对象：给了就由它创建正文控件（例如 ReadMe
    的 ``_ReadMeContent``），用于在通用目录容器里保留专用正文行为。
    """

    def __init__(self, parent=None, *, content=None, content_factory=None):
        super().__init__(parent)
        if content is not None:
            if not isinstance(content, MarkdownView):
                raise ValueError('content 必须是 MarkdownView 或 None')
        elif content_factory is not None:
            if not callable(content_factory):
                raise ValueError('content_factory 必须是可调用对象或 None')
            content = content_factory()
            if not isinstance(content, MarkdownView):
                raise ValueError('content_factory 必须返回 MarkdownView')
        else:
            content = MarkdownView()
        self.content = content
        self.toc = self._create_toc()
        self._syncing = False  # 防止「点击目录 -> 滚动正文 -> 回写高亮」来回打环

        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.toc)
        splitter.addWidget(self.content)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([220, 780])

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

        # README 正文「重新载入ReadMe」之后目录要跟着重建；通用 MarkdownView
        # 没有这个信号，由 set_markdown() 主动重建。
        if hasattr(self.content, 'markdown_loaded'):
            self.content.markdown_loaded.connect(self.reload_toc)
        self.toc.itemClicked.connect(self._on_toc_clicked)
        self.content.verticalScrollBar().valueChanged.connect(self._sync_toc)
        self.reload_toc()  # 构造时那次载入发生在 connect 之前, 这里补建一次

    def set_markdown(self, text, base_url=None, status=None, link_callback=None):
        """装载任意 Markdown 文本并重建左侧目录.

        Args:
            text: Markdown 源码。
            base_url: 相对链接/图片的基准目录。
            status: 鼠标进入正文时显示在状态栏的文本（通常是文件路径）。
            link_callback: 链接点击回调；``None`` 表示保持控件当前回调。
        """
        if link_callback is not None:
            self.content.set_link_callback(link_callback)
        self.content.set_markdown(text, base_url=base_url)
        if status is not None:
            self.content.set_status(status)
        self.reload_toc()

    # ------------------------------------------------------------------
    # 目录
    # ------------------------------------------------------------------
    def reload_toc(self):
        """按当前正文重建左侧目录."""
        tree = self.toc
        tree.clear()
        headings = self.content.get_headings()
        if len(headings) == 0:
            return
        base = min(level for level, _, _ in headings)
        stack = []  # [(深度, item)], 用来把标题挂成层级树
        for level, text, anchor in headings:
            item = QtWidgets.QTreeWidgetItem([text])
            item.setData(0, QtCore.Qt.ItemDataRole.UserRole, anchor)
            item.setToolTip(0, text)
            depth = level - base
            while len(stack) > 0 and stack[-1][0] >= depth:
                stack.pop()
            if len(stack) == 0:
                tree.addTopLevelItem(item)
            else:
                stack[-1][1].addChild(item)
            stack.append((depth, item))
        tree.expandAll()
        self._sync_toc()

    @staticmethod
    def _create_toc():
        """创建左侧目录树（单列、无表头）."""
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderHidden(True)
        tree.setColumnCount(1)
        tree.setIndentation(14)
        tree.setUniformRowHeights(True)
        tree.setMinimumWidth(120)
        return tree

    def _on_toc_clicked(self, item, column):
        """点击目录项: 滚动正文到对应标题.

        复用 MarkdownView 现成的 ``_scroll_to_anchor`` —— 它在两种渲染路径下都能定位
        （先走 Qt 的 ``scrollToAnchor``, 找不到再按标题文本匹配）, 不必另写一套.
        """
        anchor = item.data(0, QtCore.Qt.ItemDataRole.UserRole)
        if not anchor:
            return
        self._syncing = True
        try:
            self.content._scroll_to_anchor(anchor)
            self._align_to_top(anchor)
        finally:
            self._syncing = False
        self._sync_toc()         # 点击后立刻把高亮修正到这一小节
        self.content.setFocus()  # 焦点还给正文, 方便紧接着用滚轮

    def _align_to_top(self, anchor):
        """把锚点所在标题精确对齐到视口顶部.

        ``_scroll_to_anchor`` 走的是 Qt 的 ``scrollToAnchor``, 只保证标题"可见"（可能
        停在视口**底部**）; 目录跳转期望它停在**顶部** —— GitHub 的侧边目录就是这个行为,
        顺带也让高亮落回正确的小节.
        """
        block = self._find_heading_block(anchor)
        if block is None or not block.isValid():
            return
        rect = self.content.document().documentLayout().blockBoundingRect(block)
        self.content.verticalScrollBar().setValue(int(rect.top()))

    def _find_heading_block(self, anchor):
        """按锚点找到对应的标题块（找不到返回 ``None``）."""
        for block, _level, _text, heading_anchor in self.content._heading_entries():
            if heading_anchor == anchor:
                return block
        return None

    def _sync_toc(self):
        """正文滚动时, 把目录高亮同步到当前所在的小节."""
        if self._syncing:
            return
        anchor = self._current_anchor()
        if anchor is None:
            return
        item = self._find_toc_item(anchor)
        if item is None or item is self.toc.currentItem():
            return
        self._syncing = True
        try:
            self.toc.setCurrentItem(item)
            self.toc.scrollToItem(item)
        finally:
            self._syncing = False

    def _current_anchor(self):
        """视口顶部所在小节对应的锚点（还没到第一个标题时返回 ``None``）."""
        cursor = self.content.cursorForPosition(QtCore.QPoint(0, 0))
        block = cursor.block()
        while block.isValid():
            if block.blockFormat().headingLevel() > 0:
                position = block.position()
                for heading, _level, _text, anchor in self.content._heading_entries():
                    if heading.position() == position:
                        return anchor
                return None
            block = block.previous()
        return None

    def _find_toc_item(self, anchor):
        """按锚点在目录树里查对应项（深度优先; 找不到返回 ``None``）."""
        stack = [self.toc.topLevelItem(i) for i in range(self.toc.topLevelItemCount())]
        while len(stack) > 0:
            item = stack.pop()
            if item.data(0, QtCore.Qt.ItemDataRole.UserRole) == anchor:
                return item
            stack.extend(item.child(i) for i in range(item.childCount()))
        return None
