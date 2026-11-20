### 关于子域模型(subdomain)

之所以考虑添加这个模块，主要考虑如下两个方面的用途：

#### 处理大模型

如果需要处理的模型的网格数量比较大，那么直接难以求解，此时，可以将模型拆分为不同的子域，这有望
在较大的幅度上提升计算的效率（原因有2：第一，每个子域的网格数量比较小，第二，可以并行计算）。

#### 多个模型

可以调用多线程，去并行地求解多个模型。

### 模型的表现形式

目前，所谓一个模型，就是符合特定条件的dict。在设计阶段，主要考虑两种实现方式，第一是直接使用
dict存储一些关键的变量，然后设计一些针对性的函数去操作这个dict；另外一种方法，就是采用
class的形式，将子域模型定义为一个class。

考虑到这个子域模型，本质上只是原本Seepage类的简单的、松散的组织，其实并未提供多少新的功能。
因此，选择了直接使用dict的形式，更加轻量化，同时，也方便和其他功能耦合（多个功能，可以同时
采用dict的形式并集中到一起）。

### 接口速查

模块导入：`from zmlx.tfc.subdomain import create, iterate, split, create_virtual_groups`。

- `create(groups, *, pool=None, time=0.0, dt=None, **opts) -> dict`
  组装一个「子域模型」（就是一个 dict）。`dt` 必给且必须 > 0；`groups` 的每一项也是 dict：
  `models`（该组里的 `Seepage` 列表）、`cell_copy`（可选，`CellCopyTask`）、`n_loop`（可选，
  组内循环次数）。返回的 dict 带 `groups` / `time` / `dt` / `pool` 等键，供 `iterate` 使用。
- `iterate(space) -> None`
  把整个子域模型推进一步：组与组之间按顺序、组内并行，把每个子模型的 `time` 推到 `time + dt`。
- `split(virtual_models) -> list[list[int]]`
  按「同时执行会不会共用 Cell」给虚拟模型分组，返回每一组里的模型 ID。
- `create_virtual_groups(real_models, configs, model_template=None) -> list[dict]`
  创建只持有 Cell 引用（不复制数据）的虚拟模型；`configs` 每项描述 `cells` / `faces` / `injectors`
  （字段含义见 `_virtual_groups.py` 的函数 docstring）。

⚠️ 本目录**没有 demo**，只在需要拆大模型或多模型并行时使用；`groups` 的完整结构与
`n_loop` 的语义见 `_model.py` 的模块 docstring。

（本文档的接口速查一节由 DeepSeek 于 2026-11-20 补充。）
