"""通用参数编辑控件（``ParamEdit``）：一份「参数定义 dict」→ 一张表单 → 一份「参数值 dict」.

控件本身**不绑定任何算例** —— 谁要用，就把自己的参数表交给它::

    from zmlx.scen.demo_center.param_edit import ParamEdit

    spec = {
        'dt': dict(default=1.0e4, type='float', label='时间步长', unit='s',
                   desc='越大越容易振荡', range=(0.0, None)),
        'n_step': dict(default=20, type='int', range=(1, 100000), label='步数'),
    }
    edit = ParamEdit()                  # 初始为空：什么都不显示
    edit.setup(spec)                    # 定义参数表（值回到默认）
    edit.set_data({'dt': 1.0e5})        # 可选：设置初值（**不发** sig_changed）
    values = edit.get_data()            # {'dt': 100000.0, 'n_step': 20}
    edit.sig_changed.connect(refresh)   # 用户改了任一参数

**它是「自持值」型编辑器**（``editors/AGENTS.md`` §1.1）：值存在控件里，
只有调 :meth:`ParamEdit.get_data` 才拿得到用户的新输入；``sig_changed`` 只表示
「用户改了值」，:meth:`ParamEdit.set_data` / :meth:`ParamEdit.setup` **不发**。

定义格式
--------

``spec`` 是「参数名 → 子 dict」：每个 key 是一个参数，子 dict 描述它.
除 ``default`` 外全部可省：

================  ================================================================
键                 含义
================  ================================================================
``default``       **必需**。默认值；没写 ``type`` 时也靠它推断类型
``type``          类型（见下表）。可省：由 ``default`` / ``choices`` 推断
``desc``          描述，作为悬停提示。别名：``description`` / ``tip`` / ``tooltip``
``label``         显示名，省略则用参数名（参数名是机器名，常常不适合当界面标签）
``unit``          单位，显示成 ``初始压力 [Pa]``，也写进提示
``range``         允许范围 ``(下界, 上界)``，任一端可写 ``None``；
                  ``int_range`` / ``float_range`` 时约束**每个分量**
``ext``           扩展名（只对 ``path``）：``'txt'`` / ``'.txt'`` / ``'*.txt'`` /
                  ``['txt', 'dat']`` 都认。别名：``exts`` / ``extension``
``style``         偏好的界面样式（见「样式」）；写错在 ``setup`` 时就报错
``group``         分组标题；同一个 ``group`` 的参数收进一个 ``QGroupBox``
``choices``       枚举：列表，或 ``{显示文字: 值}``；配 ``combo`` 样式
``step``          数字框的步长（int / float）
``decimals``      数字框的小数位（float），默认按默认值与范围自动推
``readonly``      只读展示（``True`` 时用户不能改，但能选中 / 复制）
``must_exist``    路径必须存在（只对 ``path`` / ``dir``），默认 ``False``
``mode``          ``'open'``（默认）或 ``'save'``，决定路径对话框（只对 ``path``）
================  ================================================================

未知字段只发一条警告（见 :func:`zmlx.system.warn`）而不报错 —— 方便先写新字段、
后补实现；但**类型 / 样式写错一定报错**，绝不静默降级。

类型
----

===============  ==================  ==========================================
``type``         值                  说明
===============  ==================  ==========================================
``bool``         ``True`` / ``False``
``int``          ``int``             可用 ``'1e6'`` 写法
``float``        ``float``           不允许 NaN / inf
``str``          ``str``             空串是合法值
``path``         ``str``             文件路径
``dir``          ``str``             文件夹路径
``int_range``    ``(int, int)``      两个分量都校验
``float_range``  ``(float, float)``  且要求下界 <= 上界
===============  ==================  ==========================================

类型也可以写 Python 类型对象（``bool`` / ``int`` / ``float`` / ``str``）。

样式
----

``style`` 决定「同一个类型用哪种界面实现」。**不写**时按值域自动挑：
无界 float → ``line``；float 有 range、跨度 <= 1e6 且上界 < 1e9 → ``spin``；
int 在 32 位内 → ``spin``（否则 ``line``）；有 ``choices`` → ``combo``；
其余按类型：bool → ``check``、str → ``line``、path/dir → ``line``、
``int_range`` → ``two_spins``、``float_range`` → ``two_lines``。

===============  =============  ==============================  ===========================
类型              样式            控件                            什么时候用
===============  =============  ==============================  ===========================
``bool``         ``check``      ``QCheckBox``                   默认
``bool``         ``toggle``     ``QPushButton``（可勾选）        紧凑：只要「开 / 关」
``bool``         ``combo``      ``QComboBox``（是 / 否）         与别的下拉对齐
``int``          ``spin``       ``QSpinBox``                    默认（值在 32 位整数内）
``int``          ``line``       ``QLineEdit``                   大整数 / 允许写 ``1e6``
``int``          ``slider``     ``QSlider`` + ``QSpinBox``      在有限范围里拖着调（须给 range）
``int``          ``combo``      ``QComboBox``                   配 ``choices``
``float``        ``line``       ``QLineEdit``                   无界时的默认；能写 ``1e-15``
``float``        ``spin``       ``QDoubleSpinBox``              范围有限、跨度 <= 1e6 时的默认
``float``        ``slider``     ``QSlider`` + 数字框              边拖边看（须给完整 range）
``float``        ``log``        ``QSlider``（对数）+ 文本框        跨数量级（range 下界 > 0）
``str``          ``line``       ``QLineEdit``                   默认
``str``          ``text``       ``QPlainTextEdit``              多行文本
``str``          ``combo``      ``QComboBox``                   配 ``choices``
``path``         ``line``       ``QLineEdit`` + 浏览 + 拖放       默认
``path``         ``button``     ``QPushButton``                 紧凑：按钮上显示当前路径
``dir``          ``line``       ``QLineEdit`` + 浏览 + 拖放       默认
``dir``          ``button``     ``QPushButton``                 紧凑
``int_range``    ``two_spins``  两个 ``QSpinBox``                 默认（分量在 32 位整数内）
``int_range``    ``two_lines``  两个 ``QLineEdit``                大整数
``float_range``  ``two_lines``  两个 ``QLineEdit``                默认
``float_range``  ``two_spins``  两个 ``QDoubleSpinBox``           范围有限、跨度小时
===============  =============  ==============================  ===========================

取值与校验
----------

- :meth:`ParamEdit.get_data` 默认**严格**：任一字段非法就抛 ``ValueError``，
  消息里带标签与原因；``get_data(tolerant=True)`` 则返回「最后一个合法值」，
  配合 :meth:`ParamEdit.problems` 使用（适合「边输边预览」）。
- 数值框为空 / 文本留空 = **用默认值**；``str`` 例外：空串就是空串。
- :meth:`ParamEdit.set_data` 里的 ``None`` 表示「恢复该参数的默认值」
  （各类型本身都不接受 ``None``）。
- 一次 ``set_data`` 会**先整体校验再落地**：中途某个值不合法就一个都不改。

已知边界（刻意不做）
--------------------

- **没有 ``allow_none``**：每个参数都必有一个值。需要「不传这个参数」时，
  在调用方按值过滤，或等后续加三态支持。
- **没有参数间联动**（例如「勾了显式才启用步长」）：需要时在调用方
  ``connect(sig_changed_key)`` 自己开关 ``field.setEnabled``。
- 控件在 **GUI 线程**使用；本模块 import 会拉起 Qt（调用方要延迟 import）。

Created by DeepSeek, 2026-11-09
"""

import math
import numbers
import os

from zmlx.system import warn
from zmlx.ui.pyqt import QtCore, QtGui, QtWidgets


class _Spec:
    """参数定义的规范化：把用户写的 dict 变成内部统一的 item（**纯数据，不建控件**）.

    归一化在 :meth:`ParamEdit.setup` 的最开头一次做完：类型、范围、样式、默认值
    全部校验通过之后才动界面 —— 于是「定义写错了」不会留下半张表单。
    """

    #: 类型别名 → 规范名.
    TYPES = {
        'bool': 'bool', 'boolean': 'bool',
        'int': 'int', 'integer': 'int',
        'float': 'float', 'double': 'float', 'real': 'float',
        'str': 'str', 'string': 'str',
        'path': 'path', 'file': 'path',
        'dir': 'dir', 'folder': 'dir', 'directory': 'dir',
        'int_range': 'int_range',
        'float_range': 'float_range',
    }

    #: 每种类型可用的样式.
    STYLES = {
        'bool': ('check', 'toggle', 'combo'),
        'int': ('spin', 'line', 'slider', 'combo'),
        'float': ('line', 'spin', 'slider', 'log'),
        'str': ('line', 'text', 'combo'),
        'path': ('line', 'button'),
        'dir': ('line', 'button'),
        'int_range': ('two_spins', 'two_lines'),
        'float_range': ('two_lines', 'two_spins'),
    }

    #: 样式别名 → 规范名（容忍几种常见的叫法）.
    STYLE_ALIASES = {
        'line_edit': 'line', 'edit': 'line', 'input': 'line',
        'text_edit': 'text', 'multiline': 'text',
        'spinbox': 'spin', 'spin_box': 'spin', 'double_spin': 'spin',
        'checkbox': 'check', 'check_box': 'check',
        'toggle_button': 'toggle', 'switch': 'toggle',
        'combo_box': 'combo', 'choice': 'combo', 'select': 'combo',
        'log_slider': 'log',
        'two_edit': 'two_lines', 'two_line': 'two_lines', 'pair': 'two_lines',
        'two_spin': 'two_spins',
    }

    #: 子 dict 里允许出现的键.
    KEYS = (
        'default', 'type', 'desc', 'label', 'unit', 'range', 'ext', 'style',
        'group', 'step', 'decimals', 'choices', 'readonly', 'must_exist', 'mode',
    )

    #: 键别名 → 规范名.
    KEY_ALIASES = {
        'description': 'desc', 'tip': 'desc', 'tooltip': 'desc',
        'exts': 'ext', 'extension': 'ext', 'extensions': 'ext',
    }

    #: 32 位有符号整数的边界（QSpinBox 的上限）.
    INT32_MIN = -2147483647
    INT32_MAX = 2147483647

    # ── 入口 ────────────────────────────────────────────────────────

    @classmethod
    def normalize(cls, spec):
        """把整个 ``spec`` 规范化成 ``{参数名: item}``（顺序保留）.

        Args:
            spec: 用户写的定义 dict（见模块文档）。

        Returns:
            dict: 参数名 → 规范化后的 item；``item`` 是内部结构（含 ``key``）。

        Raises:
            ValueError: 结构不对、类型未知、默认值越界、样式与类型不匹配等。
        """
        if not isinstance(spec, dict):
            raise ValueError(f'参数定义必须是 dict，实际是 {type(spec).__name__}')
        items = {}
        for key, raw in spec.items():
            if not isinstance(key, str) or key.strip() == '':
                raise ValueError(f'参数名必须是非空字符串，实际是 {key!r}')
            if not isinstance(raw, dict):
                raise ValueError(
                    f'参数 {key!r} 的定义必须是 dict（在其中写 default / type / ...），'
                    f'实际是 {type(raw).__name__}')
            items[key] = cls.item(key, raw)
        return items

    @classmethod
    def item(cls, key, raw):
        """规范化**一个**参数的定义.

        Args:
            key: 参数名。
            raw: 该参数的定义子 dict。

        Returns:
            dict: 内部 item（含 ``key`` / ``type`` / ``default`` / ``style`` …）。

        Raises:
            ValueError: 定义本身不合法（缺 default、类型未知、默认值越界 …）。
        """
        data = cls.clean_keys(key, raw)
        if 'default' not in data:
            raise ValueError(f'参数 {key!r} 缺少 default（默认值）；每个参数都必须有默认值')

        choices = cls.choices_of(key, data.get('choices'))
        kind = data.get('type')
        if kind is None:
            first = choices[0][0] if choices is not None else data['default']
            kind = cls.infer_type(first, key)
        else:
            kind = cls.normalize_type(kind, key)
        if choices is not None and kind not in ('bool', 'int', 'float', 'str'):
            raise ValueError(
                f'参数 {key!r}：choices 只适用于 bool / int / float / str，'
                f'而这里的类型是 {kind}')

        default = cls.coerce(kind, data['default'], key, '默认值')
        value_range = cls.range_of(key, data.get('range'), kind)
        cls.check_range(key, default, value_range, '默认值')
        style = cls.style_of(key, kind, data.get('style'), choices, value_range, default)
        if choices is not None:
            values = [value for value, _text in choices]
            if default not in values:
                raise ValueError(f'参数 {key!r}：默认值 {default!r} 不在 choices 的取值里')

        ext = None
        if 'ext' in data:
            if kind == 'path':
                ext = cls.exts_of(key, data['ext'])
            else:
                warn(f'参数 {key!r}：ext 只对 path 类型有效，已忽略')

        must_exist = False
        if 'must_exist' in data:
            if kind in ('path', 'dir'):
                must_exist = bool(data['must_exist'])
            else:
                warn(f'参数 {key!r}：must_exist 只对 path / dir 类型有效，已忽略')

        mode = 'open'
        if 'mode' in data:
            if kind == 'path':
                mode = cls.mode_of(key, data['mode'])
            else:
                warn(f'参数 {key!r}：mode 只对 path 类型有效，已忽略')

        group = data.get('group')
        if group is not None:
            group = str(group).strip() or None
        label = str(data.get('label') or '').strip() or key

        return dict(
            key=key,
            type=kind,
            default=default,
            desc=str(data.get('desc') or '').strip(),
            label=label,
            unit=str(data.get('unit') or '').strip(),
            range=value_range,
            ext=ext,
            style=style,
            group=group,
            step=cls.step_of(key, data.get('step'), kind, style),
            decimals=cls.decimals_of(key, data.get('decimals')),
            choices=choices,
            readonly=bool(data.get('readonly', False)),
            must_exist=must_exist,
            mode=mode,
        )

    # ── 各部分的小校验 ───────────────────────────────────────────────

    @classmethod
    def clean_keys(cls, key, raw):
        """去掉未知字段、把别名换成规范名.

        Args:
            key: 参数名（只用于错误 / 警告消息）。
            raw: 原始定义子 dict。

        Returns:
            dict: 只含 :attr:`KEYS` 中字段的 dict。

        Raises:
            ValueError: 字段名不是字符串。
        """
        data = {}
        for name, value in raw.items():
            if not isinstance(name, str):
                raise ValueError(f'参数 {key!r}：定义里的字段名必须是字符串，实际是 {name!r}')
            target = cls.KEY_ALIASES.get(name, name)
            if target not in cls.KEYS:
                warn(f'参数 {key!r}：未知的定义字段 {name!r}，已忽略')
                continue
            if target in data:
                if name != target:
                    warn(f'参数 {key!r}：字段 {name!r} 与 {target!r} 重复，保留 {target!r}')
                continue
            data[target] = value
        return data

    @classmethod
    def normalize_type(cls, kind, key):
        """把用户写的类型（字符串或 Python 类型对象）换成规范名."""
        if isinstance(kind, type):
            for name, tp in (('bool', bool), ('int', int), ('float', float), ('str', str)):
                if kind is tp:
                    return name
            raise ValueError(
                f'参数 {key!r}：不支持的类型对象 {kind!r}（可用：bool / int / float / str）')
        if not isinstance(kind, str):
            raise ValueError(f'参数 {key!r}：type 必须是字符串或类型对象，实际是 {kind!r}')
        name = cls.TYPES.get(kind.strip().lower())
        if name is None:
            supported = ' / '.join(sorted(set(cls.TYPES.values())))
            raise ValueError(f'参数 {key!r}：未知的类型 {kind!r}（支持：{supported}）')
        return name

    @classmethod
    def infer_type(cls, value, key):
        """由默认值（或第一个 choice）推断类型."""
        if isinstance(value, bool):
            return 'bool'
        if isinstance(value, numbers.Integral):
            return 'int'
        if isinstance(value, numbers.Real):
            return 'float'
        if isinstance(value, str):
            return 'str'
        if isinstance(value, (tuple, list)):
            if len(value) != 2:
                raise ValueError(
                    f'参数 {key!r}：元组值只支持二元组（int_range / float_range），'
                    f'实际长度是 {len(value)}')
            if all(isinstance(v, numbers.Integral) and not isinstance(v, bool) for v in value):
                return 'int_range'
            return 'float_range'
        raise ValueError(
            f'参数 {key!r}：无法由默认值 {value!r} 推断类型，请显式写 type')

    @classmethod
    def choices_of(cls, key, raw):
        """规范化 choices（列表 / dict → ``((值, 显示文字), ...)``）."""
        if raw is None:
            return None
        pairs = []
        if isinstance(raw, dict):
            # {显示文字: 值} —— 反过来写容易和「值本身是二元组」混淆，故固定这个方向
            pairs = [(value, str(text)) for text, value in raw.items()]
        elif isinstance(raw, (list, tuple)):
            for entry in raw:
                if (isinstance(entry, (list, tuple)) and len(entry) == 2
                        and isinstance(entry[1], str)):
                    pairs.append((entry[0], entry[1]))
                else:
                    pairs.append((entry, str(entry)))
        else:
            raise ValueError(
                f'参数 {key!r}：choices 必须是列表或 dict，实际是 {type(raw).__name__}')
        if not pairs:
            raise ValueError(f'参数 {key!r}：choices 不能为空')
        for value, _text in pairs:
            if value is None:
                raise ValueError(
                    f'参数 {key!r}：choices 的取值不能是 None'
                    '（None 在 set_data 里表示「用默认值」）')
        return tuple(pairs)

    @classmethod
    def range_of(cls, key, raw, kind):
        """规范化 ``range``：``(下界, 上界)``，任一端可 None."""
        if raw is None:
            return None
        if kind not in ('int', 'float', 'int_range', 'float_range'):
            raise ValueError(f'参数 {key!r}：类型 {kind} 不支持 range')
        if isinstance(raw, str) or not isinstance(raw, (tuple, list)) or len(raw) != 2:
            raise ValueError(
                f'参数 {key!r}：range 必须是 (下界, 上界) 二元组，实际是 {raw!r}')
        convert = cls.to_int if kind in ('int', 'int_range') else cls.to_float
        try:
            lo = None if raw[0] is None else convert(raw[0])
            hi = None if raw[1] is None else convert(raw[1])
        except (TypeError, ValueError) as err:
            raise ValueError(f'参数 {key!r}：range 的取值不合法（{err}）') from None
        if lo is not None and hi is not None and lo > hi:
            raise ValueError(f'参数 {key!r}：range 的下界 {lo} 大于上界 {hi}')
        return (lo, hi)

    @classmethod
    def style_of(cls, key, kind, style, choices, value_range, default):
        """确定最终样式：显式给的做校验，没给的按类型 / 值域自动挑."""
        allowed = cls.STYLES[kind]
        if style is None:
            name = cls.auto_style(kind, choices, default, value_range)
        else:
            if not isinstance(style, str):
                raise ValueError(
                    f'参数 {key!r}：style 必须是字符串，实际是 {type(style).__name__}')
            name = cls.STYLE_ALIASES.get(style.strip().lower(), style.strip().lower())
            if name not in allowed:
                raise ValueError(
                    f'参数 {key!r}：类型 {kind} 不支持 style={style!r}'
                    f'（可用：{" / ".join(allowed)}）')

        if name == 'combo':
            # bool 的「是 / 否」是固定的两项，不要求 choices；其余类型必须有
            if choices is None and kind != 'bool':
                raise ValueError(f'参数 {key!r}：combo 样式必须给 choices')
        elif choices is not None:
            raise ValueError(
                f'参数 {key!r}：给了 choices 时 style 只能是 combo（或者不写 style）')

        if name in ('slider', 'log'):
            if value_range is None or value_range[0] is None or value_range[1] is None:
                raise ValueError(
                    f'参数 {key!r}：{name} 样式必须给完整的 range（下界和上界）')
            lo, hi = value_range
            if not lo < hi:
                raise ValueError(f'参数 {key!r}：{name} 样式要求 range 的下界 < 上界')
            if name == 'log' and lo <= 0:
                raise ValueError(f'参数 {key!r}：log 样式要求下界 > 0（现在是 {lo}）')

        if name == 'spin' and kind == 'int':
            values = [default] + list(value_range or ())
            for value in values:
                if value is not None and not (cls.INT32_MIN <= value <= cls.INT32_MAX):
                    raise ValueError(
                        f'参数 {key!r}：整数 spin 样式要求数值在 32 位整数范围内，'
                        f'请改用 line 样式（越界值：{value}）')
        return name

    @classmethod
    def auto_style(cls, kind, choices, default, value_range):
        """没写 ``style`` 时的默认样式（判据：值域形态，不是个人偏好）."""
        if choices is not None:
            return 'combo'
        if kind == 'bool':
            return 'check'
        if kind == 'int':
            if value_range is not None:
                if all(v is None or cls.INT32_MIN <= v <= cls.INT32_MAX for v in value_range):
                    return 'spin'
                return 'line'
            return 'spin' if cls.INT32_MIN <= default <= cls.INT32_MAX else 'line'
        if kind == 'float':
            # 只有当范围有限、跨度不夸张时才用数字框；1e-20 ~ 1e-12 这种跨度用文本框
            if value_range is not None and None not in value_range:
                lo, hi = value_range
                if 0 <= lo < hi < 1.0e9:
                    ratio = hi / lo if lo > 0 else 1.0
                    if ratio <= 1.0e6:
                        return 'spin'
            return 'line'
        if kind == 'str':
            return 'line'
        if kind in ('path', 'dir'):
            return 'line'
        if kind == 'int_range':
            if value_range is not None:
                if all(v is None or cls.INT32_MIN <= v <= cls.INT32_MAX for v in value_range):
                    return 'two_spins'
                return 'two_lines'
            if all(cls.INT32_MIN <= v <= cls.INT32_MAX for v in default):
                return 'two_spins'
            return 'two_lines'
        if kind == 'float_range':
            return 'two_lines'
        return 'line'

    @classmethod
    def step_of(cls, key, raw, kind, style):
        """规范化 ``step``（数字框步长）."""
        if raw is None:
            return None
        try:
            value = cls.to_int(raw) if kind in ('int', 'int_range') else cls.to_float(raw)
        except (TypeError, ValueError) as err:
            raise ValueError(f'参数 {key!r}：step 不合法（{err}）') from None
        if value <= 0:
            raise ValueError(f'参数 {key!r}：step 必须大于 0，实际是 {value}')
        return value

    @classmethod
    def decimals_of(cls, key, raw):
        """规范化 ``decimals``（小数位）."""
        if raw is None:
            return None
        try:
            value = cls.to_int(raw)
        except (TypeError, ValueError):
            raise ValueError(f'参数 {key!r}：decimals 必须是整数，实际是 {raw!r}') from None
        if not 0 <= value <= 15:
            raise ValueError(f'参数 {key!r}：decimals 必须在 0 ~ 15 之间，实际是 {value}')
        return value

    @classmethod
    def exts_of(cls, key, raw):
        """规范化 ``ext``：``'txt'`` / ``['txt', 'dat']`` → ``('txt', 'dat')``."""
        if isinstance(raw, str):
            parts = raw.replace(',', ' ').replace(';', ' ').split()
        elif isinstance(raw, (list, tuple)):
            parts = []
            for entry in raw:
                parts.extend(str(entry).replace(',', ' ').replace(';', ' ').split())
        else:
            raise ValueError(
                f'参数 {key!r}：ext 必须是字符串或字符串列表，实际是 {raw!r}')
        exts = []
        for part in parts:
            name = part.strip().lstrip('*').lstrip('.').strip().lower()
            if name:
                exts.append(name)
        if not exts:
            raise ValueError(f'参数 {key!r}：ext 里没有有效的扩展名（{raw!r}）')
        return tuple(dict.fromkeys(exts))

    @classmethod
    def mode_of(cls, key, raw):
        """规范化路径对话框的 ``mode``."""
        mode = str(raw).strip().lower()
        if mode not in ('open', 'save'):
            raise ValueError(f'参数 {key!r}：mode 只能是 "open" 或 "save"，实际是 {raw!r}')
        return mode

    # ── 取值转换与校验 ───────────────────────────────────────────────

    @classmethod
    def coerce(cls, kind, value, key, what='值'):
        """把值转换成 ``kind`` 类型；失败时抛出**带参数名**的 ``ValueError``."""
        if value is None:
            raise ValueError(f'参数 {key!r} 的{what}不能是 None（None 只在 set_data 里表示「用默认值」）')
        try:
            return cls._coerce(kind, value)
        except (TypeError, ValueError) as err:
            raise ValueError(
                f'参数 {key!r} 的{what}不能当作 {kind} 使用：{value!r}（{err}）') from None

    @classmethod
    def _coerce(cls, kind, value):
        if kind == 'bool':
            if isinstance(value, bool):
                return value
            if isinstance(value, numbers.Integral) and int(value) in (0, 1):
                return bool(value)
            raise TypeError(f'需要 True / False，实际是 {type(value).__name__}')
        if kind == 'int':
            return cls.to_int(value)
        if kind == 'float':
            return cls.to_float(value)
        if kind == 'str':
            if isinstance(value, str):
                return value
            raise TypeError(f'需要字符串，实际是 {type(value).__name__}')
        if kind in ('path', 'dir'):
            if isinstance(value, os.PathLike):
                value = os.fspath(value)
            if isinstance(value, str):
                return value
            raise TypeError(f'需要路径字符串，实际是 {type(value).__name__}')
        if kind in ('int_range', 'float_range'):
            if not isinstance(value, (tuple, list)) or len(value) != 2:
                raise TypeError(f'需要 (下界, 上界) 二元组，实际是 {value!r}')
            convert = cls.to_int if kind == 'int_range' else cls.to_float
            return (convert(value[0]), convert(value[1]))
        raise ValueError(f'未知类型 {kind!r}')

    @staticmethod
    def to_int(value):
        """把值当作整数取出（``bool`` 不算整数；接受 ``'1e6'`` 这类写法）."""
        if isinstance(value, bool):
            raise TypeError('bool 不能当作整数')
        if isinstance(value, numbers.Integral):
            return int(value)
        if isinstance(value, numbers.Real):
            number = float(value)
            if not math.isfinite(number):
                raise ValueError('不是有限数')
            if not number.is_integer():
                raise ValueError('有小数部分')
            return int(number)
        if isinstance(value, str):
            text = value.strip()
            if text == '':
                raise ValueError('空字符串')
            try:
                return int(text)
            except ValueError:
                try:
                    number = float(text)
                except ValueError:
                    raise ValueError(f'不是合法数字：{text!r}') from None
                if not number.is_integer():
                    raise ValueError(f'有小数部分：{text!r}') from None
                return int(number)
        raise TypeError(f'不支持的类型 {type(value).__name__}')

    @staticmethod
    def to_float(value):
        """把值当作浮点数取出（不接受 NaN / inf）."""
        if isinstance(value, bool):
            raise TypeError('bool 不能当作浮点数')
        if isinstance(value, numbers.Real):
            number = float(value)
        elif isinstance(value, str):
            text = value.strip()
            if text == '':
                raise ValueError('空字符串')
            try:
                number = float(text)
            except ValueError:
                raise ValueError(f'不是合法数字：{text!r}') from None
        else:
            raise TypeError(f'不支持的类型 {type(value).__name__}')
        if not math.isfinite(number):
            raise ValueError('不是有限数（不允许 NaN / inf）')
        return number

    @classmethod
    def check_range(cls, key, value, value_range, what='值'):
        """检查值（或二元组的每个分量）是否落在 ``value_range`` 里.

        Returns:
            原值（方便链式调用）。

        Raises:
            ValueError: 越界，消息里带参数名、越界值与边界。
        """
        if value_range is None:
            return value
        lo, hi = value_range
        values = value if isinstance(value, (tuple, list)) else (value,)
        for item in values:
            if lo is not None and item < lo:
                raise ValueError(f'参数 {key!r}：{what} {item} 小于下界 {lo}')
            if hi is not None and item > hi:
                raise ValueError(f'参数 {key!r}：{what} {item} 大于上界 {hi}')
        return value

    # ── 显示用的格式化 ───────────────────────────────────────────────

    @staticmethod
    def format_number(value):
        """把数值排成「短、且能原样解析回来」的文本.

        取舍：整数原样；浮点用 ``repr``（Python 保证最短往返表示），整数值的浮点
        去掉 ``.0``；元组按 ``a ~ b`` 排。

        Args:
            value: int / float / bool。

        Returns:
            str: 例如 ``'20'``、``'1e-15'``、``'2000000'``、``'0.001'``。
        """
        if isinstance(value, bool):
            return '是' if value else '否'
        if isinstance(value, str):
            return value if value != '' else '（空）'
        if isinstance(value, (tuple, list)):
            return ' ~ '.join(_Spec.format_number(item) for item in value)
        if isinstance(value, numbers.Integral):
            return str(int(value))
        number = float(value)
        if not math.isfinite(number):
            return repr(number)
        if number == 0:
            return '0'
        if abs(number) < 1.0e16 and number == int(number):
            return str(int(number))
        return repr(number)

    @staticmethod
    def decimals_for(values, minimum=2, maximum=15):
        """按一组数值推出「至少能表示它们」的小数位（给 ``QDoubleSpinBox`` 用）."""
        decimals = minimum
        for value in values:
            if value is None:
                continue
            text = repr(float(value))
            if 'e' in text or 'E' in text:
                decimals = max(decimals, maximum)
            elif '.' in text:
                decimals = max(decimals, len(text.split('.')[1]))
        return min(decimals, maximum)


class _PathLineEdit(QtWidgets.QLineEdit):
    """接受**拖放本地文件**的单行输入框：拖进来的第一个本地路径直接填上.

    普通 ``QLineEdit`` 也会接收拖放，但它把 URI 当纯文本插进来（常常是一串
    ``file:///`` ）。这里只接管「有本地文件 URL」的拖放，其余照旧交还父类。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    @staticmethod
    def _local_path(event):
        """取出拖放事件里的第一个本地路径；没有就返回 ``None``."""
        data = event.mimeData()
        if data is None or not data.hasUrls():
            return None
        for url in data.urls():
            if url.isLocalFile():
                return url.toLocalFile()
        return None

    def dragEnterEvent(self, event):
        if self._local_path(event):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if self._local_path(event):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        path = self._local_path(event)
        if path:
            self.setText(path)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class _Field(QtWidgets.QWidget):
    """一个参数的编辑控件（内部基类）.

    协议与 ``zmlx/ui/widgets/editors/`` 一致：``value()`` 取当前值、
    ``set_value()`` 推入值（**不发** ``sig_changed``）、``problems()`` 报错。
    子类负责建自己的控件，并把「用户改」接到 :attr:`sig_changed`。
    """

    sig_changed = QtCore.pyqtSignal()

    def __init__(self, item, parent=None):
        super().__init__(parent)
        self.item = item
        self.key = item['key']
        self.default = item['default']
        #: 程序性更新时置真：用来屏蔽「用户改」信号（含拖滑块时的互相赋值）。
        self._updating = False
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self._layout = layout

    def value(self):
        """返回当前值（类型与 ``item['type']`` 一致）."""
        raise NotImplementedError(f'{type(self).__name__} 必须实现 value()')

    def set_value(self, value):
        """推入一个值（**不发** ``sig_changed``，也不回写任何外部模型）."""
        raise NotImplementedError(f'{type(self).__name__} 必须实现 set_value()')

    def problems(self):
        """返回这个字段当前的问题（空列表 = 没问题）."""
        return []


class _NumberField(_Field):
    """``int`` / ``float`` 字段：``line`` / ``spin`` / ``slider`` / ``log`` 四种样式."""

    #: 滑块的分段数。浮点值按比例映射到 0 ~ 1000；调参够用，也不至于卡手。
    SLIDER_STEPS = 1000

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        self._is_int = item['type'] == 'int'
        self._style = item['style']
        self._value = item['default']
        self._error = None
        self._edit = None
        self._spin = None
        self._slider = None

        if self._style == 'line':
            self._build_line()
        elif self._style == 'spin':
            self._build_spin()
        else:
            self._build_slider()

        if item['readonly']:
            self._make_readonly()

    # ── 建控件 ──────────────────────────────────────────────────────

    def _build_line(self):
        edit = QtWidgets.QLineEdit()
        edit.setClearButtonEnabled(True)
        edit.setText(_Spec.format_number(self.default))
        edit.setPlaceholderText(self._placeholder())
        validator = self._make_validator()
        if validator is not None:
            edit.setValidator(validator)
        edit.textChanged.connect(self._on_text)
        self._edit = edit
        self._layout.addWidget(edit)
        self.setFocusProxy(edit)

    def _build_spin(self):
        spin = self._make_spin()
        spin.setValue(self.default)
        spin.valueChanged.connect(self._on_spin)
        self._spin = spin
        self._layout.addWidget(spin)
        self.setFocusProxy(spin)

    def _build_slider(self):
        slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        slider.setRange(0, self.SLIDER_STEPS)
        slider.setSingleStep(1)
        slider.setPageStep(max(1, self.SLIDER_STEPS // 20))
        slider.setValue(self._pos_of(self.default))
        self._slider = slider
        self._layout.addWidget(slider, stretch=1)

        if self._style == 'log':
            # 对数刻度上的值常常是 1e-16 这种量级：数字框的小数位再多也难看清，
            # 「科学计数文本框 + 滑块」更直接（文本框里可以写 4e-16）
            edit = QtWidgets.QLineEdit()
            edit.setClearButtonEnabled(True)
            edit.setText(_Spec.format_number(self.default))
            edit.setPlaceholderText(self._placeholder())
            edit.setMinimumWidth(96)
            validator = self._make_validator()
            if validator is not None:
                edit.setValidator(validator)
            edit.textChanged.connect(self._on_text)
            self._edit = edit
            self._layout.addWidget(edit)
            self.setFocusProxy(edit)
        else:
            spin = self._make_spin()
            spin.setValue(self.default)
            spin.setMinimumWidth(96)
            spin.valueChanged.connect(self._on_spin)
            self._spin = spin
            self._layout.addWidget(spin)
            self.setFocusProxy(spin)

        slider.valueChanged.connect(self._on_slider)

    def _make_spin(self):
        """按类型造一个数字框（范围来自 ``range``，没给就用类型的实用上下限）."""
        if self._is_int:
            spin = QtWidgets.QSpinBox()
            lo, hi = self._int_bounds()
            spin.setRange(lo, hi)
            step = self.item['step']
            spin.setSingleStep(int(step) if step else 1)
            return spin

        spin = QtWidgets.QDoubleSpinBox()
        lo, hi = self._float_bounds()
        spin.setRange(lo, hi)
        decimals = self._decimals()
        spin.setDecimals(decimals)
        step = self.item['step']
        if step is not None:
            spin.setSingleStep(float(step))
        elif hi - lo < 1.0e299:
            # 有明确范围时：步长按范围的 1% 取，免得「1e9 的范围配 0.01 的步长」
            spin.setSingleStep(max((hi - lo) / 100.0, 10.0 ** (-decimals)))
        else:
            spin.setSingleStep(10.0 ** (-decimals))
        return spin

    def _make_validator(self):
        """文本框的输入校验器（只拦「明显不是数字」的字符；范围仍会在解析时复核）."""
        value_range = self.item['range']
        if self._is_int:
            if value_range is None:
                return None
            lo, hi = value_range
            lo = _Spec.INT32_MIN if lo is None else int(lo)
            hi = _Spec.INT32_MAX if hi is None else int(hi)
            if not (_Spec.INT32_MIN <= lo <= _Spec.INT32_MAX
                    and _Spec.INT32_MIN <= hi <= _Spec.INT32_MAX):
                # QIntValidator 的参数是 C++ int：超出 32 位会 OverflowError，
                # 而这种「大整数」正是 line 样式存在的理由 —— 不装校验器即可
                return None
            return QtGui.QIntValidator(lo, hi, self)

        if value_range is None or value_range[0] is None:
            lo = -1.0e308
        else:
            lo = float(value_range[0])
        if value_range is None or value_range[1] is None:
            hi = 1.0e308
        else:
            hi = float(value_range[1])
        validator = QtGui.QDoubleValidator(lo, hi, 15, self)
        validator.setNotation(QtGui.QDoubleValidator.Notation.ScientificNotation)
        return validator

    def _int_bounds(self):
        lo, hi = self.item['range'] or (None, None)
        return (_Spec.INT32_MIN if lo is None else int(lo),
                _Spec.INT32_MAX if hi is None else int(hi))

    def _float_bounds(self):
        lo, hi = self.item['range'] or (None, None)
        return (-1.0e300 if lo is None else float(lo),
                1.0e300 if hi is None else float(hi))

    def _decimals(self):
        if self.item['decimals'] is not None:
            return int(self.item['decimals'])
        values = [self.default]
        if self.item['range'] is not None:
            values.extend(v for v in self.item['range'] if v is not None)
        if self.item['step'] is not None:
            values.append(float(self.item['step']))
        return _Spec.decimals_for(values)

    def _placeholder(self):
        text = f'默认 {_Spec.format_number(self.default)}'
        if self.item['unit']:
            text += f' {self.item["unit"]}'
        return text

    def _make_readonly(self):
        if self._edit is not None:
            self._edit.setReadOnly(True)
        if self._spin is not None:
            self._spin.setEnabled(False)
        if self._slider is not None:
            self._slider.setEnabled(False)

    # ── 用户交互 ────────────────────────────────────────────────────

    def _on_text(self, text):
        if self._updating:
            return
        self._error = None
        try:
            self._value = self._parse(text)
        except ValueError as err:
            # 解析失败：保留「最后一个合法值」，把原因记下来（get_data 严格模式会抛）
            self._error = str(err)
        if self._slider is not None and self._error is None:
            self._updating = True
            try:
                self._slider.setValue(self._pos_of(self._value))
            finally:
                self._updating = False
        self._refresh_tooltip()
        self.sig_changed.emit()

    def _on_spin(self, value):
        if self._updating:
            return
        self._value = value
        if self._slider is not None:
            self._updating = True
            try:
                self._slider.setValue(self._pos_of(value))
            finally:
                self._updating = False
        self.sig_changed.emit()

    def _on_slider(self, pos):
        if self._updating:
            return
        value = self._value_of(pos)
        self._updating = True
        try:
            if self._spin is not None:
                self._spin.setValue(value)
            elif self._edit is not None:
                self._edit.setText(_Spec.format_number(value))
        finally:
            self._updating = False
        # 以数字框的值为准：小数位有限时它会把滑块算出来的值再收敛一次
        self._value = self._spin.value() if self._spin is not None else value
        self.sig_changed.emit()

    # ── 值 ──────────────────────────────────────────────────────────

    def value(self):
        if self._spin is not None:
            return self._spin.value()
        return self._value

    def set_value(self, value):
        value = _Spec.coerce(self.item['type'], value, self.key)
        value = _Spec.check_range(self.key, value, self.item['range'], '值')
        self._updating = True
        try:
            self._value = value
            self._error = None
            if self._edit is not None:
                self._edit.setText(_Spec.format_number(value))
            elif self._spin is not None:
                self._spin.setValue(value)
            if self._slider is not None:
                self._slider.setValue(self._pos_of(value))
        finally:
            self._updating = False
        if self._spin is not None:
            self._value = self._spin.value()
        self._refresh_tooltip()

    def problems(self):
        return [] if self._error is None else [self._error]

    def _refresh_tooltip(self):
        if self._edit is None:
            return
        desc = self.item['desc']
        if self._error is None:
            self._edit.setToolTip(desc)
        else:
            self._edit.setToolTip(f'输入有误：{self._error}' + (f'\n{desc}' if desc else ''))

    # ── 解析 / 滑块映射 ─────────────────────────────────────────────

    def _parse(self, text):
        """文本 → 值；空文本 = 默认值。"""
        text = text.strip()
        if text == '':
            return self.default
        try:
            value = _Spec.to_int(text) if self._is_int else _Spec.to_float(text)
        except (TypeError, ValueError):
            kind = '整数' if self._is_int else '浮点数'
            raise ValueError(f'不是合法的{kind}：{text!r}') from None
        return _Spec.check_range(self.key, value, self.item['range'], '值')

    def _slider_range(self):
        lo, hi = self.item['range']
        return float(lo), float(hi)

    def _pos_of(self, value):
        lo, hi = self._slider_range()
        value = min(max(float(value), lo), hi)
        if self._style == 'log':
            ratio = (math.log(value) - math.log(lo)) / (math.log(hi) - math.log(lo))
        else:
            ratio = (value - lo) / (hi - lo)
        ratio = min(max(ratio, 0.0), 1.0)
        return int(round(ratio * self.SLIDER_STEPS))

    def _value_of(self, pos):
        lo, hi = self._slider_range()
        ratio = pos / self.SLIDER_STEPS
        if self._style == 'log':
            value = math.exp(math.log(lo) + ratio * (math.log(hi) - math.log(lo)))
        else:
            value = lo + ratio * (hi - lo)
        value = min(max(value, lo), hi)
        return int(round(value)) if self._is_int else value


class _TextField(_Field):
    """``str`` 字段：``line``（单行）或 ``text``（多行）."""

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        self._multiline = item['style'] == 'text'
        if self._multiline:
            edit = QtWidgets.QPlainTextEdit()
            edit.setTabChangesFocus(True)
            edit.setMinimumHeight(64)
            edit.setMaximumHeight(160)
            edit.setPlainText(item['default'])
            edit.textChanged.connect(self._on_text)
        else:
            edit = QtWidgets.QLineEdit()
            edit.setClearButtonEnabled(True)
            edit.setText(item['default'])
            if item['desc']:
                edit.setPlaceholderText(item['desc'].splitlines()[0])
            edit.textChanged.connect(self._on_text)
        self._edit = edit
        self._layout.addWidget(edit)
        self.setFocusProxy(edit)
        if item['readonly']:
            edit.setReadOnly(True)

    def value(self):
        if self._multiline:
            return self._edit.toPlainText()
        return self._edit.text()

    def set_value(self, value):
        value = _Spec.coerce('str', value, self.key)
        self._updating = True
        try:
            if self._multiline:
                self._edit.setPlainText(value)
            else:
                self._edit.setText(value)
        finally:
            self._updating = False

    def _on_text(self):
        if self._updating:
            return
        self.sig_changed.emit()


class _BoolField(_Field):
    """``bool`` 字段：``check``（复选框）/ ``toggle``（开 / 关按钮）/ ``combo``."""

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        style = item['style']
        self._combo = None
        self._button = None
        self._check = None
        if style == 'toggle':
            button = QtWidgets.QPushButton()
            button.setCheckable(True)
            button.setChecked(bool(item['default']))
            button.toggled.connect(self._on_toggled)
            self._button = button
            self._sync_text()
            self._layout.addWidget(button)
            self._layout.addStretch(1)
            self.setFocusProxy(button)
        elif style == 'combo':
            combo = QtWidgets.QComboBox()
            combo.addItem('是', True)
            combo.addItem('否', False)
            combo.setCurrentIndex(0 if item['default'] else 1)
            combo.currentIndexChanged.connect(self._on_combo)
            self._combo = combo
            self._layout.addWidget(combo)
            self._layout.addStretch(1)
            self.setFocusProxy(combo)
        else:
            check = QtWidgets.QCheckBox()
            check.setChecked(bool(item['default']))
            check.toggled.connect(self._on_toggled)
            self._check = check
            self._layout.addWidget(check)
            self._layout.addStretch(1)
            self.setFocusProxy(check)
        if item['readonly']:
            if self._combo is not None:
                self._combo.setEnabled(False)
            elif self._button is not None:
                self._button.setEnabled(False)
            else:
                self._check.setEnabled(False)

    def value(self):
        if self._combo is not None:
            return bool(self._combo.currentData())
        if self._button is not None:
            return bool(self._button.isChecked())
        return bool(self._check.isChecked())

    def set_value(self, value):
        value = _Spec.coerce('bool', value, self.key)
        self._updating = True
        try:
            if self._combo is not None:
                self._combo.setCurrentIndex(0 if value else 1)
            elif self._button is not None:
                self._button.setChecked(value)
            else:
                self._check.setChecked(value)
        finally:
            self._updating = False
        self._sync_text()

    def _on_toggled(self, _checked):
        if self._updating:
            return
        self._sync_text()
        self.sig_changed.emit()

    def _on_combo(self, _index):
        if self._updating:
            return
        self.sig_changed.emit()

    def _sync_text(self):
        if self._button is not None:
            self._button.setText('开' if self._button.isChecked() else '关')


class _ChoiceField(_Field):
    """下拉选择（``choices``）：值取自 ``item['choices']``，类型由参数类型决定."""

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        combo = QtWidgets.QComboBox()
        for value, text in item['choices']:
            combo.addItem(text, value)
        self._combo = combo
        index = self._index_of(item['default'])
        if index < 0:
            raise ValueError(f'参数 {self.key!r}：默认值 {item["default"]!r} 不在 choices 里')
        combo.setCurrentIndex(index)
        combo.currentIndexChanged.connect(self._on_changed)
        self._layout.addWidget(combo)
        self.setFocusProxy(combo)
        if item['readonly']:
            combo.setEnabled(False)

    def _index_of(self, value):
        for index in range(self._combo.count()):
            if self._combo.itemData(index) == value:
                return index
        return -1

    def value(self):
        return _Spec.coerce(self.item['type'], self._combo.currentData(), self.key)

    def set_value(self, value):
        value = _Spec.coerce(self.item['type'], value, self.key)
        index = self._index_of(value)
        if index < 0:
            texts = ' / '.join(f'{v!r}' for v, _t in self.item['choices'])
            raise ValueError(f'参数 {self.key!r}：{value!r} 不在可选项里（{texts}）')
        self._updating = True
        try:
            self._combo.setCurrentIndex(index)
        finally:
            self._updating = False

    def _on_changed(self, _index):
        if self._updating:
            return
        self.sig_changed.emit()


class _PathField(_Field):
    """``path`` / ``dir`` 字段：``line``（输入框 + 浏览按钮 + 拖放）或 ``button``."""

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        self._is_dir = item['type'] == 'dir'
        self._mode = item['mode']
        self._path = self._clean(item['default'])
        self._edit = None
        self._button = None
        if item['style'] == 'button':
            button = QtWidgets.QPushButton()
            button.clicked.connect(self._browse)
            self._button = button
            self._sync_button()
            self._layout.addWidget(button)
            self.setFocusProxy(button)
            if item['readonly']:
                button.setEnabled(False)
            return

        edit = _PathLineEdit()
        edit.setClearButtonEnabled(True)
        edit.setText(self._path)
        edit.setPlaceholderText('（未选择）')
        edit.textChanged.connect(self._on_text)
        browse = QtWidgets.QToolButton()
        browse.setText('…')
        browse.setToolTip('浏览…（也可以把文件直接拖进输入框）')
        browse.clicked.connect(self._browse)
        self._edit = edit
        self._button = browse
        self._layout.addWidget(edit, stretch=1)
        self._layout.addWidget(browse)
        self.setFocusProxy(edit)
        if item['readonly']:
            edit.setReadOnly(True)
            browse.setEnabled(False)

    @staticmethod
    def _clean(text):
        """去掉首尾空白与成对引号，展开 ``~``（用户常从资源管理器复制带引号的路径）."""
        text = text.strip()
        if len(text) >= 2 and text[0] == text[-1] and text[0] in ('"', "'"):
            text = text[1:-1].strip()
        return os.path.expanduser(text)

    def value(self):
        return self._path

    def set_value(self, value):
        value = _Spec.coerce('dir' if self._is_dir else 'path', value, self.key)
        self._path = self._clean(value)
        self._updating = True
        try:
            if self._edit is not None:
                self._edit.setText(self._path)
        finally:
            self._updating = False
        self._sync_button()

    def problems(self):
        path = self._path
        if path == '':
            return []
        if self._is_dir:
            if os.path.exists(path) and not os.path.isdir(path):
                return [f'不是文件夹：{path}']
            if self.item['must_exist'] and not os.path.isdir(path):
                return [f'文件夹不存在：{path}']
            return []

        if os.path.isdir(path):
            return [f'这是文件夹，不是文件：{path}']
        if self.item['must_exist'] and not os.path.exists(path):
            return [f'文件不存在：{path}']
        exts = self.item['ext']
        if exts is not None and not path.lower().endswith(tuple('.' + e for e in exts)):
            allowed = ' / '.join('.' + e for e in exts)
            return [f'扩展名应为 {allowed}：{path}']
        return []

    def _on_text(self, text):
        if self._updating:
            return
        self._path = self._clean(text)
        self._sync_button()
        self.sig_changed.emit()

    def _sync_button(self):
        if self._button is None or self._edit is not None:
            return
        self._button.setText(self._path or '选择…')
        self._button.setToolTip(self._path or '打开对话框选择一个路径')

    def _filter(self):
        exts = self.item['ext']
        if exts is None:
            return '所有文件 (*)'
        patterns = ' '.join('*.' + e for e in exts)
        return f'指定类型 ({patterns});;所有文件 (*)'

    def _browse(self):
        """文件 / 文件夹对话框；选完**先 set_value（不发信号）再补发一次用户信号**."""
        start = self._path or os.getcwd()
        if self._is_dir:
            path = QtWidgets.QFileDialog.getExistingDirectory(self, '选择文件夹', start)
        elif self._mode == 'save':
            path, _selected = QtWidgets.QFileDialog.getSaveFileName(
                self, '选择文件', start, self._filter())
        else:
            path, _selected = QtWidgets.QFileDialog.getOpenFileName(
                self, '选择文件', start, self._filter())
        if not path:
            return
        self.set_value(path)
        self.sig_changed.emit()


class _RangeField(_Field):
    """``int_range`` / ``float_range`` 字段：``two_spins`` 或 ``two_lines``."""

    def __init__(self, item, parent=None):
        super().__init__(item, parent)
        self._is_int = item['type'] == 'int_range'
        self._style = item['style']
        self._values = list(item['default'])
        self._errors = [None, None]
        self._editors = []
        if self._style == 'two_spins':
            self._build_spins()
        else:
            self._build_lines()
        if item['readonly']:
            for editor in self._editors:
                if self._style == 'two_spins':
                    editor.setEnabled(False)
                else:
                    editor.setReadOnly(True)

    # ── 建控件 ──────────────────────────────────────────────────────

    def _build_spins(self):
        for index in range(2):
            if index == 1:
                self._layout.addWidget(QtWidgets.QLabel('~'))
            editor = self._make_spin(index)
            editor.setValue(self._values[index])
            editor.valueChanged.connect(lambda _value, i=index: self._on_spin(i))
            self._editors.append(editor)
            self._layout.addWidget(editor, stretch=1)
        self.setFocusProxy(self._editors[0])

    def _build_lines(self):
        for index in range(2):
            if index == 1:
                self._layout.addWidget(QtWidgets.QLabel('~'))
            edit = QtWidgets.QLineEdit()
            edit.setClearButtonEnabled(True)
            edit.setText(_Spec.format_number(self._values[index]))
            edit.setPlaceholderText(f'默认 {_Spec.format_number(self.default[index])}')
            validator = self._make_validator(index)
            if validator is not None:
                edit.setValidator(validator)
            edit.textChanged.connect(lambda text, i=index: self._on_text(i, text))
            self._editors.append(edit)
            self._layout.addWidget(edit, stretch=1)
        self.setFocusProxy(self._editors[0])

    def _make_spin(self, index):
        if self._is_int:
            spin = QtWidgets.QSpinBox()
            lo, hi = self._int_bounds()
            spin.setRange(lo, hi)
            step = self.item['step']
            spin.setSingleStep(int(step) if step else 1)
            return spin
        spin = QtWidgets.QDoubleSpinBox()
        lo, hi = self._float_bounds()
        spin.setRange(lo, hi)
        decimals = self._decimals()
        spin.setDecimals(decimals)
        step = self.item['step']
        if step is not None:
            spin.setSingleStep(float(step))
        elif hi - lo < 1.0e299:
            # 有明确范围时：步长按范围的 1% 取，免得「1e9 的范围配 0.01 的步长」
            spin.setSingleStep(max((hi - lo) / 100.0, 10.0 ** (-decimals)))
        else:
            spin.setSingleStep(10.0 ** (-decimals))
        return spin

    def _make_validator(self, index):
        value_range = self.item['range']
        if self._is_int:
            if value_range is None:
                return None
            lo, hi = value_range
            lo = _Spec.INT32_MIN if lo is None else int(lo)
            hi = _Spec.INT32_MAX if hi is None else int(hi)
            if not (_Spec.INT32_MIN <= lo <= _Spec.INT32_MAX
                    and _Spec.INT32_MIN <= hi <= _Spec.INT32_MAX):
                return None  # 理由同 _NumberField._make_validator
            return QtGui.QIntValidator(lo, hi, self)
        lo = -1.0e308 if value_range is None or value_range[0] is None else float(value_range[0])
        hi = 1.0e308 if value_range is None or value_range[1] is None else float(value_range[1])
        validator = QtGui.QDoubleValidator(lo, hi, 15, self)
        validator.setNotation(QtGui.QDoubleValidator.Notation.ScientificNotation)
        return validator

    def _int_bounds(self):
        lo, hi = self.item['range'] or (None, None)
        return (_Spec.INT32_MIN if lo is None else int(lo),
                _Spec.INT32_MAX if hi is None else int(hi))

    def _float_bounds(self):
        lo, hi = self.item['range'] or (None, None)
        return (-1.0e300 if lo is None else float(lo),
                1.0e300 if hi is None else float(hi))

    def _decimals(self):
        if self.item['decimals'] is not None:
            return int(self.item['decimals'])
        values = list(self.default)
        if self.item['range'] is not None:
            values.extend(v for v in self.item['range'] if v is not None)
        if self.item['step'] is not None:
            values.append(float(self.item['step']))
        return _Spec.decimals_for(values)

    # ── 值 ──────────────────────────────────────────────────────────

    def value(self):
        if self._style == 'two_spins':
            return tuple(editor.value() for editor in self._editors)
        return tuple(self._values)

    def set_value(self, value):
        kind = 'int_range' if self._is_int else 'float_range'
        value = _Spec.coerce(kind, value, self.key)
        _Spec.check_range(self.key, value, self.item['range'], '值')
        self._updating = True
        try:
            self._values = list(value)
            self._errors = [None, None]
            for editor, item_value in zip(self._editors, value):
                if self._style == 'two_spins':
                    editor.setValue(item_value)
                else:
                    editor.setText(_Spec.format_number(item_value))
        finally:
            self._updating = False
        for index in range(2):
            self._refresh_tooltip(index)

    def problems(self):
        out = [error for error in self._errors if error]
        lo, hi = self.value()
        if hi < lo:
            out.append(f'上界 {hi} 小于下界 {lo}')
        return out

    # ── 用户交互 ────────────────────────────────────────────────────

    def _on_spin(self, _index):
        if self._updating:
            return
        self.sig_changed.emit()

    def _on_text(self, index, text):
        if self._updating:
            return
        self._errors[index] = None
        try:
            self._values[index] = self._parse(index, text)
        except ValueError as err:
            self._errors[index] = str(err)
        self._refresh_tooltip(index)
        self.sig_changed.emit()

    def _parse(self, index, text):
        text = text.strip()
        if text == '':
            return self.default[index]
        try:
            value = _Spec.to_int(text) if self._is_int else _Spec.to_float(text)
        except (TypeError, ValueError):
            kind = '整数' if self._is_int else '浮点数'
            raise ValueError(f'不是合法的{kind}：{text!r}') from None
        return _Spec.check_range(
            self.key, value, self.item['range'], f'第 {index + 1} 个值')

    def _refresh_tooltip(self, index):
        if self._style != 'two_lines':
            return
        edit = self._editors[index]
        desc = self.item['desc']
        error = self._errors[index]
        if error is None:
            edit.setToolTip(desc)
        else:
            edit.setToolTip(f'输入有误：{error}' + (f'\n{desc}' if desc else ''))


class ParamEdit(QtWidgets.QWidget):
    """通用参数编辑控件：``setup(spec)`` 定义参数，``get_data()`` 取回值.

    用法与语义见模块文档。简述：

    - 构造时**什么都不显示**；:meth:`setup` 才建表单；
    - :meth:`set_data` 推入值（**不发**信号），:meth:`get_data` 取回（默认严格校验）；
    - :attr:`sig_changed` 只在**用户改**时发（逐次，不防抖：预览重绘请自己攒 100ms）；
    - 每个参数一个字段控件，字段只认识自己的类型，互不影响。

    Args:
        parent: Qt 父控件。
        spec: 可选的初始定义；给了就等价于 ``ParamEdit(); edit.setup(spec)``。
        columns: 表单列数（默认 1）。>1 时同一行并排放多个参数。
        label_position: ``'left'``（标签在左，默认）或 ``'top'``（标签在字段上方）。
        hints: 是否把 ``desc`` 常显在字段下方（默认只做悬停提示）。
        scrollable: 是否自带滚动区（默认 ``True``；嵌在别的滚动区里时传 ``False``）。
        label_width: 标签列的统一宽度（像素）；``None`` 表示按最宽的标签自动算。
    """

    #: 用户改了任一参数（**只在用户经界面改时发**；``set_data`` / ``setup`` 不发）。
    sig_changed = QtCore.pyqtSignal()

    #: 用户改了某个参数：``(参数名, 新值)``。与 :attr:`sig_changed` 同时发。
    sig_changed_key = QtCore.pyqtSignal(str, object)

    def __init__(self, parent=None, *, spec=None, columns=1, label_position='left',
                 hints=False, scrollable=True, label_width=None):
        super().__init__(parent)
        self._items = {}
        self._fields = {}
        self._columns = self._check_columns(columns)
        self._label_position = self._check_label_position(label_position)
        self._hints = bool(hints)
        self._label_width = label_width

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self._content = QtWidgets.QWidget()
        self._vbox = QtWidgets.QVBoxLayout(self._content)
        self._vbox.setContentsMargins(0, 0, 0, 0)

        if scrollable:
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            scroll.setWidget(self._content)
            root.addWidget(scroll)
            self._scroll = scroll
        else:
            root.addWidget(self._content)
            self._scroll = None

        if spec is not None:
            self.setup(spec)

    # ── 公开接口 ────────────────────────────────────────────────────

    def setup(self, spec, *, columns=None, label_position=None, hints=None):
        """用一份参数定义重建表单（**值回到默认值**）.

        Args:
            spec: 参数定义 dict（格式见模块文档）。
            columns: 覆盖构造时的列数。
            label_position: 覆盖 ``'left'`` / ``'top'``。
            hints: 覆盖「是否常显描述」。

        Raises:
            ValueError: 定义不合法。**校验全部通过之后才动界面** —— 定义写错时
                原来的表单保持原样，不会留下一张半成品。
        """
        items = _Spec.normalize(spec)
        if columns is not None:
            self._columns = self._check_columns(columns)
        if label_position is not None:
            self._label_position = self._check_label_position(label_position)
        if hints is not None:
            self._hints = bool(hints)
        self._items = items
        self._build()
        if self._scroll is not None:
            self._scroll.verticalScrollBar().setValue(0)

    def set_data(self, data):
        """把一组值推上界面（**不发** :attr:`sig_changed`，也不触发校验错误弹窗）.

        Args:
            data: ``{参数名: 值}``。可以只给一部分参数；``None`` 表示「恢复默认值」。

        Raises:
            ValueError: 某个值的类型 / 范围不对。**先整体校验再落地** —— 有一个
                不合法就一个都不改。未定义的参数名只发警告、跳过。
        """
        if data is None:
            self.reset()
            return
        if not isinstance(data, dict):
            raise ValueError(f'set_data 需要 dict，实际是 {type(data).__name__}')

        prepared = {}
        for key, value in data.items():
            item = self._items.get(key)
            if item is None:
                warn(f'ParamEdit：未定义的参数 {key!r}，已忽略')
                continue
            if value is None:
                prepared[key] = item['default']
                continue
            converted = _Spec.coerce(item['type'], value, key)
            prepared[key] = _Spec.check_range(key, converted, item['range'], '值')

        for key, value in prepared.items():
            self._fields[key].set_value(value)

    def get_data(self, *, tolerant=False):
        """取回全部参数的值.

        Args:
            tolerant: ``False``（默认）时，任一字段有错就抛 ``ValueError``；
                ``True`` 时返回「最后一个合法值」，错误由 :meth:`problems` 报告。

        Returns:
            dict: ``{参数名: 值}``，键顺序与定义顺序一致。

        Raises:
            ValueError: 严格模式下有字段不合法（消息里逐条列出）。
        """
        problems = self.problems()
        if problems and not tolerant:
            raise ValueError('参数不合法：\n  - ' + '\n  - '.join(problems))
        return {key: field.value() for key, field in self._fields.items()}

    def reset(self):
        """把所有参数恢复成默认值（**不发** :attr:`sig_changed`）."""
        for key, item in self._items.items():
            field = self._fields.get(key)
            if field is not None:
                field.set_value(item['default'])

    def clear(self):
        """清空表单（回到「刚构造完」的样子）."""
        self._items = {}
        self._build()

    def problems(self):
        """返回当前所有问题（空列表 = 全部合法）.

        Returns:
            list[str]: 每条形如 ``'初始压力（p0）：不是合法的浮点数：'abc''``。
        """
        problems = []
        for key, field in self._fields.items():
            item = self._items[key]
            for message in field.problems():
                problems.append(f'{item["label"]}（{key}）：{message}')
        return problems

    def is_valid(self):
        """当前是否全部合法（等价于 ``not edit.problems()``）."""
        return not self.problems()

    def keys(self):
        """参数名列表（定义顺序）."""
        return list(self._fields)

    def defaults(self):
        """默认值 dict（定义顺序）."""
        return {key: item['default'] for key, item in self._items.items()}

    def definitions(self):
        """规范化之后的参数定义（只读副本，便于调试 / 生成表单）. """
        return {key: dict(item) for key, item in self._items.items()}

    def value(self, key):
        """取单个参数的当前值.

        Args:
            key: 参数名。

        Raises:
            KeyError: 没有这个参数。
        """
        field = self._fields.get(key)
        if field is None:
            raise KeyError(f'没有参数 {key!r}')
        return field.value()

    def __len__(self):
        return len(self._fields)

    # ── 建表单 ──────────────────────────────────────────────────────

    def _build(self):
        """按当前 ``self._items`` 重建整张表单（旧控件全部删除）."""
        self._clear_layout(self._vbox)
        self._fields = {}
        self._uniform_label_width = self._label_min_width()
        if not self._items:
            return

        groups = {}
        for key, item in self._items.items():
            groups.setdefault(item['group'], []).append(key)
        if None in groups:
            self._add_group(None, groups.pop(None))
        for name, keys in groups.items():
            self._add_group(name, keys)
        self._vbox.addStretch(1)

    def _add_group(self, name, keys):
        """建一个分组（``name`` 为空就建无边框的普通容器）."""
        holder = QtWidgets.QGroupBox(name) if name else QtWidgets.QWidget()
        # 纵向 Maximum：分组只占它需要的高度，多出来的空间留给内容底部（否则
        # 表单里最高的那个控件 —— 通常是多行文本 —— 会被拉得很高）
        holder.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred,
                             QtWidgets.QSizePolicy.Policy.Maximum)
        grid = QtWidgets.QGridLayout(holder)
        if name:
            grid.setContentsMargins(8, 8, 8, 8)
        else:
            grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        for index, key in enumerate(keys):
            field = self._make_field(key)
            self._fields[key] = field
            field.sig_changed.connect(lambda k=key: self._on_field_changed(k))
            self._add_row(grid, index, key, field)
        for column in range(self._columns):
            if self._label_position == 'left':
                # 统一标签列宽：不同分组里的字段才会从同一条竖线开始
                grid.setColumnMinimumWidth(column * 2, self._uniform_label_width)
                grid.setColumnStretch(column * 2 + 1, 1)
            else:
                grid.setColumnStretch(column, 1)
        self._vbox.addWidget(holder)

    def _make_field(self, key):
        """按类型 / 样式造字段控件."""
        item = self._items[key]
        # 有 choices ⇒ 一定是 combo 样式（_Spec 已保证）；没有 choices 的 bool 也能用 combo
        if item['choices'] is not None:
            return _ChoiceField(item)
        kind = item['type']
        if kind in ('int', 'float'):
            return _NumberField(item)
        if kind == 'bool':
            return _BoolField(item)
        if kind == 'str':
            return _TextField(item)
        if kind in ('path', 'dir'):
            return _PathField(item)
        if kind in ('int_range', 'float_range'):
            return _RangeField(item)
        raise ValueError(f'参数 {key!r}：不支持的类型 {kind!r}')

    def _add_row(self, grid, index, key, field):
        """把「标签 + 字段」摆进网格（支持多列与「标签在上」）."""
        item = self._items[key]
        label = QtWidgets.QLabel(self._label_text(item))
        label.setToolTip(self._tooltip(item))
        if self._label_position == 'left' and self._uniform_label_width:
            label.setMinimumWidth(self._uniform_label_width)
        label.setBuddy(field)
        field.setToolTip(self._tooltip(item))

        cell = field
        if self._hints and item['desc']:
            cell = QtWidgets.QWidget()
            box = QtWidgets.QVBoxLayout(cell)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(2)
            box.addWidget(field)
            hint = QtWidgets.QLabel(item['desc'])
            hint.setWordWrap(True)
            role = self._placeholder_role()
            if role is not None:
                hint.setForegroundRole(role)
            box.addWidget(hint)

        row, column = divmod(index, self._columns)
        if self._label_position == 'top':
            holder = QtWidgets.QWidget()
            box = QtWidgets.QVBoxLayout(holder)
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(2)
            box.addWidget(label)
            box.addWidget(cell)
            grid.addWidget(holder, row, column)
            return

        align = QtCore.Qt.AlignmentFlag.AlignRight
        align |= (QtCore.Qt.AlignmentFlag.AlignTop if self._hints
                  else QtCore.Qt.AlignmentFlag.AlignVCenter)
        label.setAlignment(align)
        grid.addWidget(label, row, column * 2)
        grid.addWidget(cell, row, column * 2 + 1)

    # ── 显示辅助 ────────────────────────────────────────────────────

    def _label_min_width(self):
        """左置标签的统一宽度（像素）：让各分组里的字段从同一条竖线开始.

        分组各有自己的 ``QGridLayout``，若标签列宽按本组内容自适应，
        「网格」组和「物性」组的字段就会错开几十像素 —— 所以按**全部标签**里最宽的
        一个统一。用户给了 ``label_width`` 时以用户的为准。
        """
        if self._label_position != 'left':
            return 0
        if self._label_width is not None:
            return int(self._label_width)
        metrics = self.fontMetrics()
        widths = [metrics.horizontalAdvance(self._label_text(item))
                  for item in self._items.values()]
        return (max(widths) + 8) if widths else 0

    @staticmethod
    def _label_text(item):
        """标签文字：``名字 [单位]``."""
        if item['unit']:
            return f'{item["label"]} [{item["unit"]}]'
        return item['label']

    @staticmethod
    def _tooltip(item):
        """悬停提示：描述 + 默认值 + 范围 + 可选项."""
        lines = []
        if item['desc']:
            lines.append(item['desc'])
        text = f'默认值：{_Spec.format_number(item["default"])}'
        if item['unit']:
            text += f' {item["unit"]}'
        lines.append(text)
        if item['range'] is not None:
            lo, hi = item['range']
            lo = '−∞' if lo is None else _Spec.format_number(lo)
            hi = '∞' if hi is None else _Spec.format_number(hi)
            lines.append(f'允许范围：{lo} ~ {hi}')
        if item['choices'] is not None:
            lines.append('可选项：' + ' / '.join(text for _value, text in item['choices']))
        return '\n'.join(lines)

    @staticmethod
    def _placeholder_role():
        """「次要文字」的调色板角色（暗色 / 用户主题都能自适应）."""
        role = getattr(QtGui.QPalette, 'PlaceholderText', None)
        if role is None:
            role = getattr(QtGui.QPalette.ColorRole, 'PlaceholderText', None)
        return role

    # ── 内部事件 ────────────────────────────────────────────────────

    def _on_field_changed(self, key):
        field = self._fields.get(key)
        if field is None:
            return
        self.sig_changed_key.emit(key, field.value())
        self.sig_changed.emit()

    @classmethod
    def _clear_layout(cls, layout):
        """清空布局：控件 ``deleteLater``，子布局递归清（间距项直接丢掉）."""
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
                continue
            child = item.layout()
            if child is not None:
                cls._clear_layout(child)
                child.deleteLater()

    @staticmethod
    def _check_columns(columns):
        value = int(columns)
        if value < 1:
            raise ValueError(f'columns 必须 >= 1，实际是 {columns!r}')
        return value

    @staticmethod
    def _check_label_position(position):
        text = str(position).strip().lower()
        if text not in ('left', 'top'):
            raise ValueError(f'label_position 只能是 "left" 或 "top"，实际是 {position!r}')
        return text


def test_1():
    """直接运行本文件时的自测：一张覆盖全部类型 / 样式的表单（不落盘）."""
    import json
    import sys

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    spec = {
        'nx': dict(type='int', default=20, range=(1, 500), label='网格 nx',
                   desc='水平方向网格数（整数数字框）'),
        'ny': dict(type='int', default=10, range=(1, 500), label='网格 ny',
                   style='line', desc='整数文本框：允许 1e3 这种写法'),
        'perm': dict(type='float', default=1.0e-15, range=(1.0e-20, 1.0e-10),
                     label='渗透率', unit='m²', style='log',
                     desc='对数滑块：跨数量级调节'),
        'porosity': dict(type='float', default=0.3, range=(0.0, 0.6),
                         label='孔隙度', style='slider', desc='滑块 + 数字框'),
        'p0': dict(type='float', default=2.0e6, label='初始压力', unit='Pa',
                   desc='文本框：任意量级，1e6 / 2e6 都行'),
        'mu': dict(type='float', default=1.0e-3, label='流体粘性', unit='Pa·s'),
        't_end': dict(type='float', default=1.0e6, range=(0.0, 1.0e9),
                      label='结束时间', unit='s', style='spin',
                      desc='数字框：范围明确时更好用'),
        'explicit': dict(type='bool', default=True, label='显式格式',
                         desc='复选框样式'),
        'thermal': dict(type='bool', default=False, label='热传导（开关）',
                        style='toggle'),
        'restart': dict(type='bool', default=False, label='断点续算（下拉）',
                        style='combo'),
        'solver': dict(type='str', default='implicit',
                       choices={'隐式': 'implicit', '显式': 'explicit'},
                       label='求解格式'),
        'note': dict(type='str', default='', label='备注', style='text',
                     desc='多行文本'),
        'out': dict(type='path', default='', label='输出文件', ext='txt;dat',
                    mode='save', desc='可拖放文件进来'),
        'work': dict(type='dir', default='', label='工作目录',
                     desc='文件夹选择框'),
        'layers': dict(type='int_range', default=(1, 10), range=(1, 100),
                       label='层号范围'),
        'window': dict(type='float_range', default=(0.0, 1.0e6), unit='s',
                       label='时间窗'),
    }
    edit = ParamEdit(spec=spec, hints=True)
    edit.set_data({'nx': 30, 'perm': 3.0e-16})

    output = QtWidgets.QPlainTextEdit()
    output.setReadOnly(True)
    output.setMinimumHeight(180)

    def show():
        try:
            data = edit.get_data()
        except ValueError as err:
            output.setPlainText(str(err))
            return
        output.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

    edit.sig_changed.connect(show)
    show()

    box = QtWidgets.QWidget()
    layout = QtWidgets.QVBoxLayout(box)
    layout.addWidget(edit, stretch=1)
    layout.addWidget(QtWidgets.QLabel('get_data() 的返回值（随编辑实时刷新）：'))
    layout.addWidget(output)
    box.resize(860, 760)
    box.setWindowTitle('ParamEdit 自测：全部类型与样式')
    box.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    test_1()
