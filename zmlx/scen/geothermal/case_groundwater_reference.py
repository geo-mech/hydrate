"""引用用户水力边界与现有模型，运行sandstone研究；默认十年，仅保存数据。"""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
from _groundwater_reference_cases import run

RESULTS = Path(__file__).resolve().parent / "results_sandstone_groundwater_reference"


def main(argv=None):
    """执行算例入口。

    Args:
        argv: 可选命令行参数；--plan仅显示计划。
    """
    run("sandstone", RESULTS, argv)


if __name__ == "__main__":
    main()

