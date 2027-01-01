# 拓扑替换、分步流动算子与打包审阅

## 基本信息

- 2027-01-01 10:05–10:19（Asia/Shanghai），Codex。用户要求审阅其他 Agent 的改动，先建分支，并明确「先做针对性验证，记录全量回归缺口」。
- 审阅区间 `47208854a..5e2c0be6b`，32 次提交。基线 `5e2c0be6b`，候选为 `fix/review-topology-20270101` 的未提交工作树。未合入主工作树同期的登录和许可改动。
- zmlx 1.11.4，C++ 0.2.22。令 R 为 `D:\AI_Workspace\zml-review-topology-20270101`，P 为 `R\projects\zml`。实测 `zmlx.__file__` 为 `P\zmlx\__init__.py`，加载 `P\zmlx\exts\zml.dll`，build 270101，SHA-256 `6b8e25661d34d7684a5e91f0d0a0d86534550b09269f283bbac23c3a92e64d7f`。从开发目录复制 7 个现有 DLL，不修改内核，不覆盖开发库。
- Windows 11 Pro，Python 3.13.13，NumPy 2.2.6。CPU 24 物理核 / 32 逻辑核，内存 66731748 KiB，可用约 29930224 KiB。小模型，无并行需求，与其他工作隔离，Idle，亲和掩码 15，N=1，OMP / OpenBLAS / MKL 各 1 线程。导入与基准检查特意移除 OMP_NUM_THREADS 和 MPLBACKEND，防止掩盖副作用。
- 临时目录 W 为 `%TEMP%\zml_review_0101_5e2c0`，存放复现脚本和原始日志，可能随系统清理消失。下表默认从 W 运行，PYTHONPATH=P，python 指 `python -B -X utf8`。

## 改动与测试

| 命令或脚本 | 范围和结果 | 墙钟或测试耗时 |
|---|---|---|
| `python repro.py`，`python -m unittest -v zmlx.demos.operators.test_seepage_topology` | 三单元重接、负数和空图。先加用例，旧实现 25 项中 2 失败、1 错误，见 before.log。修复后复现脚本通过，见 repro.log | 旧测试 0.795 s，最终脚本 1.62 s |
| `python inertia.py`，`python -m unittest zmlx.demos.operators.test_flow_step_operators.TestFlowStepOperator.test_disabled_ids_and_inertia_defaults` | 两条流动路径共 14 个子场景。旧实现 3 失败、11 错误，见 op-before.log。修复后通过，见 op-after.log 和 unit.log | 旧测试 0.530 s |
| `python -m unittest -v zmlx.demos.operators.test_seepage_topology zmlx.demos.operators.test_flow_step_operators zmlx.demos.operators.test_flow_steps` | 最终 49/49，0 失败、错误或跳过，见 unit.log | 2.19 s |
| `python P/zmlx/tests/test_implicit_upwind.py` | OK，见 upwind.log | 1.43 s |
| `python P/tools/smoke_exts.py` | 主库、拓扑和 4 个扩展通过，见 smoke.log | 1.37 s |
| `python R/cpp/tools/exports.py check --dir P/zmlx/exts` | 7/7 匹配各自当前基准，主库 3888 个符号，见 exports.log。未验证历史 C++ 修饰名兼容 | 0.08 s |
| `python wheel_probe.py R` | 复制 pyproject、README 和 LICENSE 到隔离的最小包，用空文件和 setuptools.build_meta.build_wheel 测试。原规则收入 operators/th.so，见 wheel_probe.log。修复后根层和子目录的 .dll / .so / .dylib（含混合大小写）均排除，保留 exts/zml.dll，见 wheel.log | 0.65 s |
| `python -c "import zmlx,os; before=dict(os.environ); import zmlx.demos.operators.bench_flow_steps; assert os.environ==before"` | 原先新增 OMP_NUM_THREADS=1 和 MPLBACKEND=Agg，限制到脚本入口后通过 | 未单计 |
| `python P/zmlx/demos/operators/bench_flow_steps.py --sizes 10 --steps 2` | 默认与隐式两条路径均完成，仅验证脚本可运行 | 未单计 |
| `python P/zmlx/demos/test_import_all_demos.py --jobs 1` | 分批导入 197/197 成功，含 135 个示例，0 超时。mech/test_04.py 对 fem/alg_xy.py 有一条弃用警告，见 imports.log | 7.76 s |
| P 下 `ruff check --no-cache` 检查改动的 6 个 .py，R 下 `git diff --check` | 清理导入顺序及未使用的变量后通过 | 未单计 |

### 结果与容差

- 缓存预热后将唯一连接从 0–1 改为 1–2，重新填入物性。0 号高温高压单元应隔离。旧体积约 [1.1, 0.966667, 1.033333] m³，旧温度约 [366.667, 333.333, 300] K。成功换图后重置模型持有的两个求解器，新值分别为 [1.1, 1, 1] 和 [400, 300, 300]，与预期最大差为 0。rtol=0，绝对容差分别为 1e-12 m³ 和 1e-10 K。物性被清空是既有语义。单独创建的求解器仍需调用者 reset()。
- 原先 link(-1, 1) 令 2 点 1 边变成 0 点 1 边。现在拒绝越界索引，保持 2 点 1 边，空边表可建孤立节点。未修改直接调用 C 接口时的输入检查。
- ca_p=-1 原先把 X 坐标从 0 写为 1.6000404595175906。修复后跳过禁用的属性 ID，面属性缺省值及截断规则对齐 flow_state.h。使用相同线性求解器（tolerance=1e-12）与原生 iterate 对照，14 个场景的坐标、导流系数、分相体积、面流量和步长报告均按相等断言通过。另用各自默认求解器试算时面体积差最大约 9.31e-15 m³，未将不同设置承诺为逐位一致。
- 一维达西算例 5.015416 m³，理论 5 m³，相对误差 0.308%，限值 1%。

## 复核既有回归与缺口

- 在原开发仓运行 `python W/compare.py`，比较 `projects/zml/tools/verification/results/{20261230-220416-154442,20270101-075528-582451}/report.json`。后者的 DLL 哈希与实测吻合。两份报告均通过 52/52 算例、506 项检查。只删除各算例的 seconds，按键排序比较 cases 的 JSON，完全相同，含 2754 个浮点数、127 个整数，数值最大差 0。这是修复前已有报告，未覆盖本轮新增边界测试。
- [12 月 31 日回归记录](2026-12-31-regression-0219.md) 与 `D:\pythonProject\test_output_2026-12-31-22-48-46\test_report.log` 对应。135 项中 117 完成，18 超时（600 s），0 失败、0 错误。该批运行期间库有变化，后续未找到 18 项均成功补跑的证据。退出码为 0 无法证明全部完成。
- **部分通过**。本轮针对性检查通过。按用户限定未启动候选版本的全量 verifications、demos 或图件对比，未验证 Linux、实际发行 wheel 或外部全部脚本。上述错误路径的结果有意纠正，其余路径的全面等价性仍未验证。
- 后续固定候选 DLL 和 Python 快照，获确认后在隔离输出目录执行 `python P/tools/verification/run.py` 和 `python P/zmlx/demos/test_all_demos.py --jobs 1 --timeout 600`，单列超时项并延长时间补跑。对照历史数值与图件，另做正式发行包检查。提交时按约定升补丁版本并在 CHANGELOG 标注行为变更。
