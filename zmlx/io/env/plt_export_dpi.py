"""Matplotlib 导出 DPI 配置.

配置项存放在环境变量 ``plt_export_dpi``（字符串）里，:func:`get_value` /
:func:`set_value` 是对它的读写封装。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明与 get_value / set_value 的文档。
"""
from zmlx.exts import app_data

key = 'plt_export_dpi'


def get_value():
    """读取导出的 DPI 设置。

    从环境变量 ``plt_export_dpi`` 解析成 float 并取整，要求落在 ``[50, 3000]``。

    Returns:
        int: 取整后的 DPI。未设置（或空字符串）时用默认值 300；解析失败、越界时也
        返回 300，并先打印一行错误。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    try:
        plt_export_dpi = float(
            app_data.getenv(
                key=key, encoding='utf-8', default='300', ignore_empty=True))
        assert 50 <= plt_export_dpi <= 3000
        return round(plt_export_dpi)
    except Exception as err:
        print(f'Meet error when load plt_export_dpi: {err}')
        return 300


def set_value(value):
    """保存导出的 DPI 设置（持久化，新进程仍然有效）。

    Args:
        value: 新的 DPI；会先 ``str()`` 再写入（环境变量只能存字符串）。

    Returns:
        None

    Notes:
        这里**不做**取值范围校验，读取时才检查（越界会在 :func:`get_value` 里退回 300）。

    Modified by DeepSeek, 2026-11-20: 新增文档（原无 docstring）。
    """
    app_data.setenv(key=key, value=str(value), encoding='utf-8')


def test():
    print(get_value())


if __name__ == '__main__':
    test()
