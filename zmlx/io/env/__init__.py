"""IO 环境变量配置（``zmlx.io`` 里可持久化、可在运行时调整的设置项）。

目前只有 :mod:`zmlx.io.env.plt_export_dpi`（Matplotlib 导出 DPI）。每个子模块负责一个
配置键：用 ``app_data.getenv`` / ``app_data.setenv`` 读写，因此设置**跨进程有效**。

Modified by DeepSeek, 2026-11-20: 补模块说明（原只有一句）。
"""
