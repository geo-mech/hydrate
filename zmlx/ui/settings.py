"""
用于程序的配置存储。这里所有函数均不抛出异常.

Modified by Claude, 2026-08-12
Modified by DeepSeek, 2026-11-16: 图标载入支持图片的 base64 文本（见 ``load_pixmap`` /
    ``load_icon``）—— 以 ``base64:`` 开头的字符串按 base64 解码，其余仍按名字 / 路径查找.
"""

import base64
import os

from zmlx.algs.base import clamp
from zmlx.io.json_ex import read as read_json
from zmlx.system import app_data, read_text, write_text
from zmlx.ui.alg import get_current_screen_geometry
from zmlx.ui.gui_buffer import gui
from zmlx.ui.pyqt import QtCore, QtGui, QtWidgets, is_pyqt6


def __add_path():
    try:
        app_data.add_path(os.path.join(os.path.dirname(__file__), 'data'))
    except Exception as err:
        print(err)


__add_path()


#: 图片 base64 的**显式标记**：``icon='base64:iVBORw0KGgo...'``.
#:
#: ⚠️ 2026-11-16（合并前）按用户要求**废除了「长度 > 100 就优先试」的阈值**：长度
#: 是在猜「这串大概是什么」，而前缀是**作者自己声明**的 —— 不会误判，也能支持长度
#: 不到 100 的极小图标（例如精简 SVG）。没有这个前缀（也没有 ``data:`` 数据 URI）的
#: 字符串**一律**按名字 / 路径处理。
#: ⚠️ ``data:image/png;base64,`` 这种自描述形式仍然接受：从网页 / 编辑器复制来的
#: 多半长这样，它同样是显式标记，**不是猜测**。
_B64_MARK = 'base64:'


def _b64_payload(text):
    """取出 ``base64:`` 前缀之后（或 ``data:...;base64,`` 之后）的内容.

    Args:
        text: 原始字符串（首尾空白会去掉）。

    Returns:
        str | None: 去掉标记后的内容（可能含换行 / 空白，交给调用方清洗）；
        没有显式标记时返回 ``None`` —— **不猜**「它看起来像不像 base64」。

    Note:
        只做字符串处理，**不依赖 Qt**。

    Created by DeepSeek, 2026-11-16.
    """
    text = text.strip()
    lowered = text.lower()
    if lowered.startswith(_B64_MARK):
        return text[len(_B64_MARK):]
    index = lowered.find(';base64,')
    if lowered.startswith('data:') and index >= 0:
        return text[index + len(';base64,'):]
    return None


def _decode_icon_data(s):
    """把**带显式标记**的字符串按图片 base64 解码成字节.

    Args:
        s: 待判定的对象。必须是字符串，且以 ``base64:`` 开头（或 ``data:...;base64,``）；
            **没有标记时不会尝试解码**（直接算失败）。

    Returns:
        解码出的字节；不是合法 base64（含字母表外的字符 / 补位不对）时返回 ``None``.
        ⚠️ 返回非 ``None`` **不代表它是一张图** —— 能不能当图片用由
        :func:`load_pixmap` 里的 ``QPixmap.loadFromData`` 决定.

    Note:
        ``b64decode(validate=True)`` 把换行 / 空格当**非法字符**，所以解码前先删空白；
        而默认的宽松模式会**静默丢弃**字母表外的字符（``exts/_test_feedback_api.py``
        有现成的踩坑记录）。本函数**不依赖 Qt**；「base64 不是文件」，所以它**不放进**
        :func:`find_icon_file`（那个函数只该返回路径）。

    Created by DeepSeek, 2026-11-16.
    """
    if not isinstance(s, str):
        return None
    payload = _b64_payload(s)
    if payload is None:
        return None
    try:
        raw = base64.b64decode(''.join(payload.split()), validate=True)
    except Exception:  # noqa: BLE001 —— 非法字符 / 非 ASCII / 补位错误都只算"不是 base64"
        return None
    return raw if raw else None


#: ``load_icon`` 为 SVG 预渲染的尺寸（px）.
#:
#: 16 = 右侧「示例」列表行首，24 / 32 = 说明区 / 标签页，48～256 给高分屏与窗口图标；
#: ``QIcon`` 会挑最接近的一张，所以 16 / 32 都是**原生渲染**而不是缩放大图。
_SVG_ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _looks_like_svg(raw):
    """判断解码后的字节是不是 SVG（只看开头 1KB，够覆盖 ``<?xml ...?><svg``）."""
    head = raw[:1024].lstrip(b'\xef\xbb\xbf \t\r\n')
    if head.startswith(b'<svg'):
        return True
    return head.startswith(b'<?xml') and b'<svg' in head


def _svg_renderer(raw):
    """构造 ``QSvgRenderer``；QtSvg 缺失 / 内容不是有效 SVG 时返回 ``None``."""
    try:
        if is_pyqt6:
            from PyQt6.QtSvg import QSvgRenderer
        else:
            from PyQt5.QtSvg import QSvgRenderer
    except Exception:  # noqa: BLE001 —— QtSvg 是可选的，缺了就走普通图片路径
        return None
    renderer = QSvgRenderer(QtCore.QByteArray(raw))
    return renderer if renderer.isValid() else None


def _svg_icon(raw):
    """把 SVG 字节渲染成**多尺寸** ``QIcon``（见 :data:`_SVG_ICON_SIZES`）.

    Args:
        raw: SVG 文件的原始字节（已经 base64 解码过的）。

    Returns:
        QIcon: 成功时含 16/24/32/48/64/128/256 七张**原生渲染**的位图；
        QtSvg 不可用 / 渲染失败时返回空 ``QIcon``（调用方会退回普通图片路径）。

    Note:
        ⚠️ 只预渲染、不保留矢量引擎：好处是 ``QIcon.pixmap(size)`` 在常见尺寸上都直接
        命中一张原生位图，不会「先 32 再放大到 64」；代价是内存随尺寸增长（每张 SVG
        图标七张位图，最大一张 256×256 ≈ 256 KB），且仍未做到「任意尺寸现渲染」。
        后者需要自定义 ``QIconEngine``，等真有人要 512 / 打印时再说。
        ⚠️ ``QPixmap`` 必须先有 ``QGuiApplication``：没有应用对象时直接返回空图标，
        由调用方退回普通路径（否则会像 ``QPixmap()`` 一样直接 abort）。

    Created by DeepSeek, 2026-11-16.
    """
    if not isinstance(QtGui.QGuiApplication.instance(), QtGui.QGuiApplication):
        return QtGui.QIcon()
    renderer = _svg_renderer(raw)
    if renderer is None:
        return QtGui.QIcon()

    aspect = getattr(QtCore.Qt, 'AspectRatioMode', QtCore.Qt).KeepAspectRatio
    color = getattr(QtCore.Qt, 'GlobalColor', QtCore.Qt).transparent
    hint = getattr(QtGui.QPainter, 'RenderHint', QtGui.QPainter)
    default = renderer.defaultSize()

    icon = QtGui.QIcon()
    for size in _SVG_ICON_SIZES:
        if default.isValid() and default.width() > 0 and default.height() > 0:
            target = QtCore.QSize(default)
            target.scale(size, size, aspect)
        else:  # 没有 width/height，也没有 viewBox：按正方形处理
            target = QtCore.QSize(size, size)
        pixmap = QtGui.QPixmap(target)
        if pixmap.isNull():
            continue
        pixmap.fill(color)
        painter = QtGui.QPainter(pixmap)
        try:
            painter.setRenderHint(hint.Antialiasing, True)
            painter.setRenderHint(hint.SmoothPixmapTransform, True)
            renderer.render(painter, QtCore.QRectF(
                0, 0, target.width(), target.height()))
        finally:
            painter.end()
        icon.addPixmap(pixmap)
    return icon


def find_icon_file(name):
    try:
        if os.path.isfile(name):  # 本身已经是了
            return name
        image_exts = app_data.get('icon_exts', None)  # 默认搜索的图片扩展名
        if image_exts is None:
            image_exts = ['.jpg', '.png']
        for folder in reversed(app_data.find_all('zml_icons')):
            filepath = os.path.join(folder, name)
            if os.path.isfile(filepath):
                return filepath
            for ext in image_exts:
                filepath = os.path.join(folder, name + ext)
                if os.path.isfile(filepath):
                    return filepath
        return None
    except Exception as err:
        print(err)
        return None


def load_pixmap(name):
    """载入图标位图：``QPixmap`` / 名字 / 路径 / 图片的 base64 文本.

    Args:
        name: 以下四种之一 ——
            ① ``QPixmap``：原样返回；
            ② 图标名：在 ``zml_icons/`` 里按名查找（自动补 ``.jpg`` / ``.png``）；
            ③ 文件路径：``os.path.isfile`` 命中即用；
            ④ 以 ``base64:`` 开头的字符串（或 ``data:image/png;base64,`` 这种自描述
            形式）：按图片的 base64 解码，再让 Qt 嗅探图片格式（PNG / JPG / BMP / SVG，
            取决于 Qt 的图片插件）。

    Returns:
        位图；都找不到时返回 ``None``（不抛异常）.

    Note:
        ⚠️ 是否按 base64 解**只看显式标记**（``base64:`` / ``data:...;base64,``），
        不看长度：**没有标记的字符串一律按名字 / 路径处理** —— 所以一条 300 字符的
        真实路径不会被误判；标记了但解码失败（或不是 Qt 认得的图片）则**继续**走
        文件查找，不会因为标记写错就直接判死。
        ⚠️ SVG 走这里只会得到**一张**按 SVG 固有尺寸栅格化的位图；要「16/32/64 都是
        原生渲染」请用 :func:`load_icon`（它会把 SVG 预渲染成多尺寸，见 :func:`_svg_icon`）。
        ⚠️ base64 成功的前提是「去标记 + 删空白 + ``validate=True`` 解码 + 图片嗅探」
        全过；不满足就返回 ``None``，语义与「名字写错」一致（不打印、不报错）。
        ⚠️ ``QPixmap`` 必须要有 ``QGuiApplication`` 才能构造，所以没有应用对象时
        直接跳过 base64 分支（接下来照旧按文件查找），避免在没有 Qt 应用对象的
        进程里构造 ``QPixmap`` 而直接 abort。
        ⚠️ base64 比原图大 ~4/3，且源码里不可审查 —— 只建议用于「临时 / 一次性、
        要自包含」的图标（小图优先，建议 ≤32×32）；长期存放的图标仍应进
        ``zml_icons/``。

    Modified by DeepSeek, 2026-11-16: 新增 base64 分支 —— 以 ``base64:`` 开头（或
        ``data:...;base64,``）的字符串先按 base64 解码，``QPixmap.loadFromData``
        （不给 format，让 Qt 自己嗅探）成功即返回；失败继续原来的文件查找.
        Modified by DeepSeek, 2026-11-16（合并前）: 触发条件由「长度 > 100」改为
        **显式 ``base64:`` 前缀** —— 不再靠长度猜含义，没有前缀的字符串完全走原逻辑。
    """
    if isinstance(name, QtGui.QPixmap):
        return name
    raw = _decode_icon_data(name)
    if raw is not None and isinstance(
            QtGui.QGuiApplication.instance(), QtGui.QGuiApplication):
        pixmap = QtGui.QPixmap()
        if pixmap.loadFromData(raw) and not pixmap.isNull():
            return pixmap
    filepath = find_icon_file(name)
    if filepath is not None:
        return QtGui.QPixmap(filepath)
    return None


def load_icon(name):
    """载入图标：名字 / 路径 / 图片的 base64 文本（见 :func:`load_pixmap`）.

    Args:
        name: ``QIcon`` 原样返回；其余形态（图标名 / 文件路径 / 以 ``base64:`` 开头的
            base64 文本）交给 :func:`load_pixmap` 解析。显式指向 ``.svg`` 文件时也会
            走多尺寸预渲染。

    Returns:
        图标；取不到时返回**空** ``QIcon``（``isNull()`` 为真），不抛异常、不打印.

    Note:
        ``icon=`` 这个参数（``gui.add_action``、标签页、``# ** icon = ...``）都走这里，
        所以 base64 能力对所有调用方同时生效。⚠️ 若拿得到内存里的 ``QPixmap`` /
        ``QIcon``，直接传对象仍是最干净的写法：没有魔术阈值，类型即语义。
        ⚠️ **SVG 会被预渲染成多尺寸图标**（16/24/32/48/64/128/256，见
        :func:`_svg_icon`）：标签页 / 说明区 / 高分屏拿到的都是原生尺寸，而不是
        「32 放大到 64」。QtSvg 不可用或渲染失败时退回普通 ``QPixmap`` 路径。

    Modified by DeepSeek, 2026-11-16: 补充 docstring —— 说明 ``name`` 也接受 base64
        文本（实现走 :func:`load_pixmap`，本函数逻辑未改）.
        Modified by DeepSeek, 2026-11-16（合并前）: 新增 SVG 分支 —— base64 解出的字节
        （以及显式 ``.svg`` 文件）是 SVG 时先用 ``QSvgRenderer`` 预渲染 7 个尺寸再组成
        ``QIcon``；失败仍走原路径.
    """
    if isinstance(name, QtGui.QIcon):
        return name
    try:
        raw = _decode_icon_data(name)
        if raw is not None and _looks_like_svg(raw):
            icon = _svg_icon(raw)
            if not icon.isNull():
                return icon
        filepath = find_icon_file(name)
        if filepath is not None and filepath.lower().endswith('.svg'):
            try:
                with open(filepath, 'rb') as file:
                    svg = file.read()
            except OSError:
                svg = b''
            icon = _svg_icon(svg)
            if not icon.isNull():
                return icon
        pixmap = load_pixmap(name)
        if pixmap is not None:
            icon = QtGui.QIcon()
            icon.addPixmap(
                pixmap, QtGui.QIcon.Mode.Normal,
                QtGui.QIcon.State.Off)
            return icon
        else:
            return QtGui.QIcon()
    except Exception as err:
        print(err)
        return QtGui.QIcon()


def find_sound(name):
    try:
        if os.path.isfile(name):  # 本身已经是了
            return name
        sound_exts = app_data.get('sound_exts', None)
        if sound_exts is None:
            sound_exts = ['.wav']
        for folder in reversed(app_data.find_all('zml_sounds')):
            filepath = os.path.join(folder, name)
            if os.path.isfile(filepath):
                return filepath
            for ext in sound_exts:
                filepath = os.path.join(folder, name + ext)
                if os.path.isfile(filepath):
                    return filepath
        return None
    except Exception as err:
        print(err)
        return None


def play_sound(name):
    try:
        filepath = find_sound(name)
        if filepath is not None:
            gui.play_sound(filepath)
    except Exception as err:
        print(err)


def play_click():
    play_sound('click')


def play_gallop():
    play_sound('gallop')


def play_ding():
    play_sound('ding')


def play_error():
    play_sound('error')


def save(key, value, encoding=None):
    write_text(path=app_data.temp(key), text=f'{value}', encoding=encoding)


def load(key, default='', encoding=None, ignore_empty=False):
    for file in app_data.find_all(key):
        text = read_text(path=file, default=None, encoding=encoding)
        if isinstance(text, str):
            if len(text) > 0 or not ignore_empty:
                return text
    return default


def _intersection_area(rect1, rect2):
    # 计算x轴的交叠范围
    left = max(rect1.x(), rect2.x())
    right = min(rect1.x() + rect1.width(), rect2.x() + rect2.width())
    overlap_width = right - left

    # 计算y轴的交叠范围
    top = max(rect1.y(), rect2.y())
    bottom = min(rect1.y() + rect1.height(), rect2.y() + rect2.height())
    overlap_height = bottom - top

    # 判断是否有交叠并计算面积
    if overlap_width > 0 and overlap_height > 0:
        return overlap_width * overlap_height
    else:
        return 0


def _adjust_window(rect1, rect2):
    # 初始位置调整（保持原尺寸）
    new_x = clamp(rect2.x(), rect1.x(), rect1.right() - rect2.width() + 1)
    new_y = clamp(rect2.y(), rect1.y(), rect1.bottom() - rect2.height() + 1)
    adjusted_rect = QtCore.QRect(new_x, new_y, rect2.width(), rect2.height())

    # 若调整后完全在内部，直接返回
    if rect1.contains(adjusted_rect):
        return adjusted_rect

    # 需要缩小尺寸并调整位置
    new_width, new_height = rect2.width(), rect2.height()
    final_x, final_y = new_x, new_y

    # 调整宽度（若超过屏幕宽度）
    if rect2.width() > rect1.width():
        new_width = rect1.width()
        original_center_x = rect2.x() + rect2.width() // 2
        final_x = original_center_x - new_width // 2
        final_x = clamp(final_x, rect1.x(), rect1.right() - new_width + 1)

    # 调整高度（若超过屏幕高度）
    if rect2.height() > rect1.height():
        new_height = rect1.height()
        original_center_y = rect2.y() + rect2.height() // 2
        final_y = original_center_y - new_height // 2
        final_y = clamp(final_y, rect1.y(), rect1.bottom() - new_height + 1)

    # 最终位置修正（确保在边界内）
    final_x = clamp(final_x, rect1.x(), rect1.right() - new_width + 1)
    final_y = clamp(final_y, rect1.y(), rect1.bottom() - new_height + 1)

    return QtCore.QRect(final_x, final_y, new_width, new_height)


def _scale_rect_around_center(rect, scale: float):
    """返回一个中心与原矩形相同，大小缩放 scale 倍的新矩形。

    参数:
        rect: 原始矩形（PyQt6.QtCore.QRect）
        scale: 缩放比例（例如 0.5 表示缩小一半，2.0 表示放大一倍）

    返回:
        QRect: 缩放后的新矩形
    """
    # 获取原矩形的中心坐标
    center = rect.center()

    # 计算新尺寸（四舍五入到最近的整数）
    new_width = round(rect.width() * scale)
    new_height = round(rect.height() * scale)

    # 计算新矩形左上角坐标（保持中心不变）
    new_x = round(center.x() - new_width / 2)
    new_y = round(center.y() - new_height / 2)

    # 创建并返回新矩形
    return QtCore.QRect(new_x, new_y, new_width, new_height)


def _set_default_geometry(win: QtWidgets.QMainWindow, w=None, h=None):
    try:
        rect = get_current_screen_geometry(win)
        # 首先，确定宽度和高度
        if w is None:
            w = int(rect.width() * 0.75)
        else:
            w = clamp(int(w), int(rect.width() * 0.3), int(rect.width() * 0.9))
        if h is None:
            h = int(rect.height() * 0.75)
        else:
            h = clamp(int(h), int(rect.height() * 0.3),
                      int(rect.height() * 0.9))
        # 再根据此确定位置.
        x = rect.x() + int((rect.width() - w) / 2)
        y = rect.y() + int((rect.height() - h) / 2)
        win.setGeometry(QtCore.QRect(x, y, w, h))
    except Exception as err:
        print(f'Error: \nfunction _set_default_geometry in {__file__}. Message: {err}')


def _screen_geometries():
    if is_pyqt6:
        return [screen.availableGeometry() for screen in
                QtWidgets.QApplication.screens()]
    else:  # PyQt5
        desktop = QtWidgets.QDesktopWidget()
        return [desktop.availableGeometry(i) for i in
                range(desktop.screenCount())]


def _set_saved_geometry(win: QtWidgets.QMainWindow, words, scale=None):
    try:
        if len(words) < 4:
            _set_default_geometry(win)
        else:
            target_rect = QtCore.QRect(
                int(words[0]), int(words[1]),
                int(words[2]), int(words[3])
            )
            if scale is not None:
                target_rect = _scale_rect_around_center(target_rect, scale)
            target_sc = None
            for rect in _screen_geometries():
                if target_sc is None:
                    target_sc = rect
                    continue
                if _intersection_area(rect, target_rect) > _intersection_area(
                        target_sc, target_rect):
                    target_sc = rect
                    continue
            if target_sc is None:
                _set_default_geometry(
                    win, w=target_rect.width(), h=target_rect.height())
                return
            else:
                target_sc = _scale_rect_around_center(target_sc, 0.96)
                target_rect = _adjust_window(target_sc, target_rect)
                win.setGeometry(target_rect)
                return
    except Exception as err:
        print(f"Error: \nfunction _set_saved_geometry in {__file__}. Message: {err}")
        _set_default_geometry(win)


def load_window_size(win: QtWidgets.QMainWindow):
    try:
        restore = app_data.getenv(
            key='restore_window_geometry',
            default='Yes',
            encoding='utf-8',
            ignore_empty=True) != 'No'
        if not restore:
            _set_default_geometry(win)
            return
        name = 'main_window_size_PyQt6' if is_pyqt6 else 'main_window_size'
        words = app_data.getenv(name, encoding='utf-8', default='').split()
        if len(words) < 5:  # 文件错误
            _set_default_geometry(win)
            return
        if words[4] == 'True':  # 需要最大化显示
            _set_saved_geometry(win, words, scale=0.75)
            win.showMaximized()
            return
        else:  # 恢复窗口
            _set_saved_geometry(win, words)
            return
    except Exception as err:
        print(f"Error: \nfunction load_window_size in {__file__}. Message: {err}")
        _set_default_geometry(win)


def save_window_size(win):
    try:
        assert isinstance(win, QtWidgets.QMainWindow)
        name = 'main_window_size_PyQt6' if is_pyqt6 else 'main_window_size'
        rc = win.geometry()
        app_data.setenv(
            name,
            f'{rc.x()}  {rc.y()}  {rc.width()}  {rc.height()}  {win.isMaximized()}',
            encoding='utf-8')
    except Exception as err:
        print(err)


#: 右侧栏（控制台那一栏）的宽度——存盘键（2026-10-26 加）。
#: ⚠️ 键名带 ``_px`` 后缀：``app_data.getenv`` 会**先查 ``os.environ``**，用
#: ``console_width`` 这种通用词会被外部环境变量静默掩盖（见 ``widgets/AGENTS.md``）。
KEY_CONSOLE_WIDTH = 'main_window_console_width_px'

#: 「上次可见时」的右侧栏宽度——:func:`save_console_width` 的兜底键。
LAST_VISIBLE_WIDTH_KEY = 'main_window_console_width_last_visible_px'

#: 右侧栏宽度的**下限**（像素）。低于它，控制台里的命令行输入框就窄到没法输入了。
#: ⚠️ 上限由**窗口本身**决定（见 :func:`load_console_width`），不在这里写死 ——
#: 否则换个屏幕、换个窗口尺寸，恢复出来的宽度就可能把左边挤没。
#: ⚠️ 2026-10-26 由 160 降到 120：右侧栏默认宽度改成约 22% 之后，窗口一窄就会先撞上这个
#: 下限（表现是「比例调小了、右边却一点没变窄」）。120 px 仍放得下控制台底部那行输入框。
MIN_CONSOLE_WIDTH = 120

#: 右侧栏的**默认宽度占窗口宽度的比例**（2026-10-26 加）。用户没有存过宽度时用它。
#: ⚠️ 历史值是 ``0.30``；默认布局偏宽（控制台那一栏挤占了左边工作区），改成 ``0.22``。
#: 用户拖过之后就一直是用户的宽度（存盘），这个比例只在没有记录时生效。
DEFAULT_CONSOLE_RATIO = 0.22

#: 右侧栏宽度的上限比例（相对 ``splitter`` 宽度）。窗口很窄时把比例夹到它以内，
#: 免得把左边挤没。
MAX_CONSOLE_RATIO = 0.60


def save_console_width(win):
    """记下右侧栏（控制台那一栏）的宽度，供下次启动恢复.

    ⚠️ **隐藏时不覆盖已存的宽度**：右侧栏隐藏后 ``splitter.sizes()`` 里那一项是 **0**，
    直接存 0 就等于「用户把控制台拖没了」—— 下次恢复时只能退回默认值。
    所以只记 ``> 0`` 的那个，另外把「隐藏前最后一次可见时的宽度」也存一份兜底。

    Args:
        win: 主窗口（``MainWindow``）。需要有 ``splitter`` / ``right_tabs``；
            缺了（或还没建好）就什么都不做。
    """
    try:
        splitter = getattr(win, 'splitter', None)
        right_tabs = getattr(win, 'right_tabs', None)
        if splitter is None or right_tabs is None:
            return
        sizes = splitter.sizes()
        if len(sizes) < 2:
            return
        width = int(sizes[1])
        if width <= 0:
            return  # 隐藏中：保留上次的宽度，别用 0 覆盖
        app_data.setenv(KEY_CONSOLE_WIDTH, str(width), encoding='utf-8')
        last = getattr(win, '_last_console_width', None)
        if isinstance(last, int) and last > 0:
            app_data.setenv(
                LAST_VISIBLE_WIDTH_KEY, str(last), encoding='utf-8')
    except Exception as err:
        print(err)


def load_console_width(win, default_width):
    """恢复右侧栏宽度；没有记录 / 记录不可用时返回 ``None``.

    取 :data:`KEY_CONSOLE_WIDTH`（没有就退到 :data:`LAST_VISIBLE_WIDTH_KEY`），
    夹到「:data:`MIN_CONSOLE_WIDTH` ~ 窗口宽度的 :data:`MAX_CONSOLE_RATIO`」之间；
    窗口太窄、夹完也放不下时返回 ``None``，由调用方用 ``default_width`` 这个默认值。

    Args:
        win: 主窗口（取当前宽度作上限参考）。
        default_width: 默认宽度（窗口宽度的一个比例），拿不到记录时用它。

    Returns:
        int | None: 可用的宽度；没有记录时 ``None``。
    """
    try:
        text = app_data.getenv(
            KEY_CONSOLE_WIDTH, encoding='utf-8', default='', ignore_empty=True)
        if not text:
            text = app_data.getenv(
                LAST_VISIBLE_WIDTH_KEY, encoding='utf-8', default='',
                ignore_empty=True)
        if not text:
            return None
        width = int(float(text))
        upper = max(MIN_CONSOLE_WIDTH + 1, int(win.width() * MAX_CONSOLE_RATIO))
        return clamp(width, MIN_CONSOLE_WIDTH, upper)
    except Exception as err:
        print(err)
        return None


#: 「重置布局」涉及的全部存盘键（2026-10-26 加）。
#: ⚠️ 与 :func:`reset_layout` 一一对应：**以后新增任何「布局类」存盘键都要加进来**，
#: 否则「重置布局」会"重置不干净"，用户点了还以为没生效。
#:
#: ⚠️⚠️ **这里只放「右侧栏」那几项**（2026-10-26 按用户要求收窄）。**不**包含：
#:   - ``main_window_size*`` —— 用户拖出来的窗口大小/位置是"他知道自己在干什么"，
#:     「重置布局」不该把窗口拽回屏幕居中 75%；
#:   - 样式表（``zml_window_style.qss``）—— 外观不是布局。
LAYOUT_KEYS = (
    KEY_CONSOLE_WIDTH,            # 右侧栏宽度
    LAST_VISIBLE_WIDTH_KEY,       # 右侧栏上次可见宽度
    'console_visible',            # 右侧栏是否显示
)


def reset_layout(style_sheet=None):
    """「显示 → 重置布局」：清掉存盘的**布局类**设置，下次启动回到默认.

    清哪些（见 :data:`LAYOUT_KEYS`）：右侧栏宽度、上次可见宽度、是否显示。
    **窗口大小 / 位置不在其中**，样式表**默认也不清**（见下）。

    ⚠️ **只清「布局」这一类的键**：不碰插件名单、不碰历史标签页、不碰工作路径 ——
    那些不是布局，清掉会让用户丢东西。要清更多得自己往 :data:`LAYOUT_KEYS` 里加。

    Args:
        style_sheet: 要一并清掉的样式表键（tuple）。**默认 ``None`` = 不动样式表**
            （2026-10-26 按用户要求：外观不是布局）。传了才清 —— 样式表存的是**文件**
            （``settings.save`` 写到 ``app_data.temp(key)``），只写空串不算真清，
            所以要**删除文件**、再写一次空串兜底。

    Returns:
        list[str]: 真正清掉的键名（供界面提示用）。
    """
    keys = list(LAYOUT_KEYS)
    style_keys = [k for k in (style_sheet or ())
                  if isinstance(k, str) and len(k) > 0]
    keys.extend(style_keys)
    cleared = []
    for key in keys:
        try:
            app_data.setenv(key, '', encoding='utf-8')
            cleared.append(key)
        except Exception as err:
            print(err)
    for key in style_keys:
        try:
            path = app_data.temp(key)
            if isinstance(path, str) and os.path.isfile(path):
                os.remove(path)
        except Exception as err:
            print(err)
        try:
            save(key, '', encoding='utf-8')  # 兜底：删不掉时至少把内容清空
        except Exception as err:
            print(err)
    return cleared


def save_cwd():
    try:
        app_data.setenv('current_work_directory', os.getcwd(), encoding='utf-8')
    except Exception as err:
        print(err)


def load_cwd():
    try:
        os.chdir(app_data.getenv(
            'current_work_directory', default=os.getcwd(), encoding='utf-8'))
    except Exception as err:
        print(err)
        save_cwd()


def priority_value(text):
    """
    根据文本来获得优先级
    """
    priorities = {
        'HighestPriority': QtCore.QThread.Priority.HighestPriority,
        'HighPriority': QtCore.QThread.Priority.HighPriority,
        'IdlePriority': QtCore.QThread.Priority.IdlePriority,
        'InheritPriority': QtCore.QThread.Priority.InheritPriority,
        'LowestPriority': QtCore.QThread.Priority.LowestPriority,
        'LowPriority': QtCore.QThread.Priority.LowPriority,
        'NormalPriority': QtCore.QThread.Priority.NormalPriority,
    }
    return priorities.get(text, QtCore.QThread.Priority.LowPriority)


def load_priority():
    """
    应用内核的优先级。默认使用较低的优先级，以保证整个计算机运行的稳定
    """
    return app_data.getenv(
        'console_priority', default='LowPriority',
        encoding='utf-8', ignore_empty=True)


def save_priority(value):
    app_data.setenv('console_priority', value, encoding='utf-8')


def load_ui_text():
    ui_text1 = {}
    try:
        for path in reversed(app_data.find_all('zml_text.json')):
            try:
                ui_text1.update(read_json(path, default={}))
            except Exception as err_3:
                print(err_3)
    except Exception as err:
        print(err)
    return ui_text1


app_data.put(key='ui_text', value=load_ui_text())


def get_text(key):
    try:
        __ui_text = app_data.get('ui_text', None)
        if not isinstance(__ui_text, dict):
            return key
        if isinstance(key, str):
            return __ui_text.get(key, key)
        if isinstance(key, list):
            return [get_text(elem) for elem in key]
        if isinstance(key, tuple):
            return tuple(get_text(list(key)))
        if isinstance(key, dict):
            texts = {}
            for x, y in key.items():
                texts[x] = get_text(y)
            return texts
        else:
            return key
    except Exception as err:
        print(err)
        return None


def get_default_code():
    try:
        return read_text(
            app_data.find('zml_code_in_editor.py'),
            encoding='utf-8',
            default='')
    except Exception as err:
        print(err)
        return ''


def get_env_items():
    data = app_data.get('env_items', None)
    if isinstance(data, list):
        return data
    else:
        return []


def add_env_item(label=None, key=None, items=None, note=None, kind=None,
                 default=None, **extra):
    """登记一条环境变量配置项（供「设置 → 系统」表单使用）。

    Args:
        label: 显示用的名称。
        key: 环境变量键名（必须给出，否则忽略）。
        items: 枚举型的可选项列表。
        note: 说明文字。
        kind: 控件类型 —— ``'bool'`` / ``'enum'`` / ``'int'`` / ``'str'``。
            缺省时由界面按「有 items → enum，否则 str」推断。
        default: **代码里真正采用的默认值**。界面按它初始化控件，所以它必须与
            读取该键的那段代码逐字一致（见 ``zmlx/ui/data/zml_env_items.py``）。
        **extra: 其它字段（如 ``int`` 型的 ``min`` / ``max``），原样透传给界面。

    Note:
        ⚠️ 这里**必须**用 ``**extra`` 兜住未知字段：早先的实现只接受固定的四个
        关键字，于是在 JSON 里新加 ``kind`` / ``default`` 时会被静默丢弃
        （实测：15 项全部报 ``unexpected keyword argument 'kind'``，界面退化成
        全部显示「未设置」）—— 那正是本界面撒谎的根源。
    """
    if key is None:
        return
    item = dict(label=label, key=key, items=items, note=note)
    if kind is not None:
        item['kind'] = kind
    if default is not None:
        item['default'] = default
    item.update(extra)
    env_items = get_env_items()
    for elem in env_items:
        if elem['key'] == key:
            elem.update(item)
            app_data.put('env_items', env_items)
            return
    env_items.append(item)
    app_data.put('env_items', env_items)



def __env_items_init():
    for filename in app_data.find_all('zml_env_items.json'):
        try:
            from zmlx.io.json_ex import read
            data = read(filename, encoding='utf-8')
            for item in data:
                try:
                    add_env_item(**item)
                except Exception as err:
                    print(f'Error: {err}')
                    pass
        except Exception as err:
            print(f'Error: {err}')
            pass


# 环境变量配置的初始化
__env_items_init()
