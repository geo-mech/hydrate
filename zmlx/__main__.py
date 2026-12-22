import sys


def _prefer_utf8_when_piped():
    """被管道 / 工具捕获时用 UTF-8 输出，避免中文在 agent / 重定向那里变成乱码."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure') and not stream.isatty():
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass


if __name__ == "__main__":
    _prefer_utf8_when_piped()
    from zmlx import main

    # 把子命令的返回值当退出码（gui_api 的参数错误会返回 2）
    sys.exit(main(sys.argv))
