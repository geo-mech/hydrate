"""TOUGH+HYDRATE 基准复刻外部验证：公共路径与参考数据读取。

参考数据保存在同目录 `refs.json`：由 TOUGH+HYDRATE v1.5 的随包算例在本机运行
后的输出提取（终态标量、活动单元剖面、终止秒数及 3T 网格几何）。
history.csv 单独保存各算例参考时刻和累计甲烷量。两者均不含可执行文件或原始输出文件。

Modified by Codex, 2026-12-26: 补充参考时序与终点说明。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZMLX_SRC = ROOT.parents[2]  # projects/zml
if str(ZMLX_SRC) not in sys.path:
    sys.path.insert(0, str(ZMLX_SRC))

_REFS = None


def refs():
    global _REFS
    if _REFS is None:
        _REFS = json.loads((ROOT / 'refs.json').read_text(encoding='utf-8'))
    return _REFS


def th_status(case):
    """返回该算例 T+H 终态标量（以单元素数组形式保持旧接口）。"""
    f = refs()['cases'][case]['status_final']
    return {k: [v] for k, v in f.items()}


def parse_th_final_1d(case):
    """返回该算例 T+H 终态剖面行（dict，字段同原 stdout 解析）。"""
    return refs()['cases'][case]['profile']


def get_geometry(case):
    """返回从 TOUGH+ ELEME/CONNE 提取的网格几何（目前仅 Test_3T）。"""
    return refs()['geometry_' + case]
