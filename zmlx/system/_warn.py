"""警告与弃用通知（zmlx 内部统一的 ``warn``）。

为什么不用标准库的 ``warnings.warn``：本模块在弹警告之外**还会把这条警告记进
日志**（``log(tag=f'{tag}.warn')``，同一标签当天只记一次），于是能回答一个光靠警告
看不出答案的问题 ——「某个被标为弃用的东西**到底还有没有人在用**」。

⚠️ ``zmlx/system/`` 之外一律写 ``from zmlx.system import warn``；``zmlx/system/``
**内部**不能这么写（那等于自己导入自己，会循环导入），请直接从这里导入。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明与 :func:`warn` 的 stacklevel / 日志标签
语义（``stacklevel + 1``、标签是 ``{tag}.warn``、当天只记一次）。
"""
import warnings

from zmlx.system._log import log


def warn(message, category=None, stacklevel=1, tag=None):
    """弹出一条警告，并在给定 ``tag`` 时把这条警告记进日志（同一标签当天只记一次）。

    Args:
        message: 警告文本。
        category: 警告类别。``None`` 等价于 ``UserWarning``（与 ``warnings.warn``
            的默认值一致），弃用请显式传 ``DeprecationWarning``。
        stacklevel: 栈深度。内部按
            ``warnings.warn(..., stacklevel=stacklevel + 1)`` 调用，**多出来的 1 是
            为本函数自己这层加的** —— 所以「让警告位置指向调用 ``warn`` 的那一行」
            仍然写 ``stacklevel=2``，与直接写
            ``warnings.warn(..., stacklevel=2)`` 的位置完全一致。
        tag: 日志标签。为 None 时用 ``message`` 本身；只有标签是字符串时才会记日志，
            最终写入的标签是 ``f'{tag}.warn'``。

    Returns:
        None

    Notes:
        - 记录走 :func:`zmlx.system._log.log`，它按「标签 + 自然日」去重：同一标签
          **当天只写一条**。这是刻意的语义 —— 只需要知道「是否用过」，不需要次数；
        - 日志写入的异常在 ``log`` / ``app_data`` 内部被吞掉，不影响警告本身。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes，写明 stacklevel 的 +1
    语义、日志标签形如 ``{tag}.warn`` 且当天只记一次。
    """
    warnings.warn(message=message, category=category, stacklevel=stacklevel + 1)
    if tag is None:
        tag = message
    if isinstance(tag, str):
        log(text=message, tag=f'{tag}.warn')
