"""在当前 zmlx 环境复算，默认只打印结果，显式指定目录才写文件。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 命令行帮助涵盖两相流。
Modified by Codex, 2026-12-21: 命令行帮助包含水合物相变。
Modified by Codex, 2026-12-21: 输出物性对照结果和适用范围。
Modified by Codex, 2026-12-21: 补充孔隙储量验证。
Modified by Codex, 2026-12-21: 补充动力系统验证。
Modified by Codex, 2026-12-21: 补充有限元验证。
"""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from zmlx.__main__ import _prefer_utf8_when_piped
from zmlx.verifications._catalog import CASES, evaluate
from zmlx.verifications._checks import Case


def _export(case, root):
    """导出复算数据和图，不写本地路径、不覆盖已有算例目录。

    Created by Codex, 2026-12-21
    """
    import numpy
    import scipy

    import zmlx
    from zmlx.exts import core
    from zmlx.verifications._figures import draw

    kernel = Path(core.dll._name)
    environment = dict(zmlx=zmlx.__version__, kernel_build=core.version,
                       kernel_sha256=hashlib.sha256(kernel.read_bytes()).hexdigest() if kernel.is_absolute() else None,
                       platform=platform.system(), machine=platform.machine(), python=platform.python_version(),
                       numpy=numpy.__version__, scipy=scipy.__version__, parallel_enabled=core.parallel_enabled)
    data = dict(schema=1, name=case.name, title=case.title, environment=environment,
                inputs=case.inputs, checks=case.checks, passed=case.passed, samples=case.samples)
    content = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    folder = root / case.name
    folder.mkdir(parents=True, exist_ok=False)
    draw(case, folder / "result.png")
    (folder / "result.json").write_text(content + "\n", encoding="utf-8")


def main(single=None, solve=None):
    """执行全部或指定验证，失败返回非零退出码。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 管道输出使用 UTF-8，单独启动脚本时直接调用本文件的计算函数。
    Modified by Codex, 2026-12-21: 更新帮助中的算例范围。
    Modified by Codex, 2026-12-21: 在帮助中列出相变验证。
    Modified by Codex, 2026-12-21: 单列物性偏差，区分实现判据和模型适用性。
    Modified by Codex, 2026-12-21: 列出孔隙储量验证。
    Modified by Codex, 2026-12-21: 列出动力系统验证。
    Modified by Codex, 2026-12-21: 列出有限元验证。
    """
    _prefer_utf8_when_piped()
    parser = argparse.ArgumentParser(description="流动、传热、组分输运、水合物相变、反应动力学、物性、孔隙储量、动力系统与有限元数值验证")
    if not single:
        parser.add_argument("--case", choices=CASES, nargs="+", help="选择一个或多个算例")
        parser.add_argument("--list", action="store_true", help="列出算例")
    parser.add_argument("--output", type=Path, help="在此目录下为各通过的算例创建新目录，保存 JSON 和 PNG")
    args = parser.parse_args()
    if not single and args.list:
        for name, (_, title) in CASES.items():
            print(f"{name:16} {title}")
        return 0
    names = [single] if single else list(dict.fromkeys(args.case or CASES))
    if args.output:
        for name in names:
            if (args.output / name).exists():
                parser.error(f"输出目录已存在，请更换目录 {args.output / name}")

    from zmlx.exts import core

    if not core.has_dll():
        parser.error("无法加载 zmlx 计算内核")
    core.parallel_enabled = False
    if core.parallel_enabled:
        parser.error("无法关闭内核并行")
    failed = 0
    for name in names:
        case = Case(name, CASES[name][1]).run(solve) if solve is not None else evaluate(name)
        print(f"[{'PASS' if case.passed else 'FAIL'}] {case.title} ({len(case.checks)})")
        for note in case.samples.get("observations", []):
            print(f"  [模型对照] {note}")
        if case.error:
            print(case.error, file=sys.stderr)
        for r in case.checks:
            if len(names) == 1 or not r["passed"]:
                print(f"  {r['label']}  {r['value']:.9g} {r['unit']}  "
                      f"参考 {r['expected']:.9g} ± {r['tolerance']:.5g}")
        if not case.passed:
            failed += 1
        elif args.output:
            _export(case, args.output)
    return int(failed > 0)
