"""独立读取sandstone新结果绘图，不运行模型。"""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
from _plot_groundwater_reference import plot

RESULTS = Path(__file__).resolve().parent / "results_sandstone_groundwater_reference"


def main(argv=None):
    """读取新结果生成场图、曲线和评价表。

    Args:
        argv: 可选命令行参数。
    """
    plot("sandstone", RESULTS, argv)


if __name__ == "__main__":
    main()

