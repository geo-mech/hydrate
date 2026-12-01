# zmlx.io — 输入输出模块

## 概述

`zmlx.io` 提供文件读写、路径管理、数据序列化等输入输出功能。支持文本文件、JSON、Python 格式、XYZ 坐标数据等多种格式。

---

## 快速开始

```python
from zmlx.io import load_txt, load_col, append_file

# 文本文件
data = load_txt('data.txt')           # 读取文本为 list
col = load_col('data.txt', index=0)   # 读取指定列
append_file('log.txt', '新数据\n')    # 追加文本

# JSON
from zmlx.io.json_ex import write, read
write('config.json', {'key': 'value'})
data = read('config.json')            # 失败时返回 None

# Python 格式
from zmlx.io.python import write_py, read_py
write_py('output.py', {'a': 1, 'b': 2})
data = read_py('output.py')
```

---

## 主要模块

### `base.py` — 核心 IO 函数

| 函数 | 描述 |
|------|------|
| `load_txt(*args, **kwargs)` | 读取文本文件为 Python list（numpy.loadtxt 包装后 .tolist()） |
| `load_col(fname, index, dtype, text)` | 从文件提取指定列数据 |
| `append_file(filename, text, encoding)` | 在文件末尾追加文本 |
| `get_text_back(filename, max_length)` | 从文件末尾读取文本（tail 风格） |
| `TaskFolder`（类） | 任务文件夹管理器，自动创建带时间戳的目录 |

### `path.py` — 路径管理

| 函数 | 描述 |
|------|------|
| `get_path(*args, tag, key)` | 返回输出文件路径（从环境变量读取工作目录） |
| `set_path(folder, tag, key)` | 设置输出目录（写入环境变量） |

### `json_ex.py` — JSON 读写（继承标准库 json）

| 函数 | 描述 |
|------|------|
| `write(path, obj, encoding=None, indent=2, ensure_ascii=True)` | 序列化 JSON 文件。默认 `ensure_ascii=True`（与标准库一致，中文写成 `\uXXXX` 转义）；要中文可读就传 `ensure_ascii=False`，读回来完全等价 |
| `read(path, encoding, default)` | 反序列化 JSON 文件（失败返回默认值） |

### `json_codec.py` — 对象 ↔ 纯数据编解码（带类型注册）

| 成员 | 描述 |
|------|------|
| `JsonCodec()` | 编解码器；`tuple` 默认已登记，其他自定义类型需先 `add_type` 登记 |
| `add_type(the_type, *, encode=None, decode=None, name=None)` | 登记类型；缺省取类上的 `to_dict` / `from_dict`，也可显式传函数；返回类本身（可当装饰器） |
| `encode(obj)` | 对象 → dict / list / 标量；未登记类型抛 `TypeError`；dict 的键必须是 `str`，任何层级出现 `"__type__"` 抛 `ValueError` |
| `decode(data)` | `json.load` 的结果 → 对象；payload 会先递归还原；无 `"__type__"` 的 dict / list 递归重建为等价结构 |

```python
from zmlx.io import JsonCodec, json_ex

codec = JsonCodec()
codec.add_type(MyType)            # MyType 上实现 to_dict / from_dict
json_ex.write('run.json', codec.encode(obj))
obj = codec.decode(json_ex.read('run.json'))
```

`to_dict` 返回的 dict 里可以直接嵌其他已登记对象（或含它们的 list / dict），
`encode` / `decode` 会递归处理；「自己把子节点拍平成纯 dict」的写法同样兼容。

`tuple` 由构造函数默认登记（JSON 没有 tuple）：编码为
`{"__type__": "tuple", "items": [...]}`，解码还原 `tuple`（嵌套同理）；
`namedtuple` 等子类按普通 `tuple` 处理。⚠️ 每条 tuple 都多一层包装，文件会更大，
不需要保真时请先在 `to_dict` 里转成 `list`。其他非 JSON 内建类型（`set` /
`frozenset` / `bytes` / `complex` / `range` 等）默认不支持，需要时自己 `add_type`
登记。

登记优先于原生类型判断：`int` / `dict` / `list` 的**子类**可以登记（如 `IntEnum`），
原生类型本身不能登记；未登记的子类会被归一化成原生标量（`int` / `float` / `str`），
所以 `encode` 的结果只含 JSON 原生类型。⚠️ `"__type__"` 在所有层级都是保留字
（`encode` 遇到即抛 `ValueError`）；dict 的键必须是 `str`，不做隐式 `str()` 转换。

⚠️ 只处理 JSON 原生标量（`int` / `float` / `str` / `bool` / `None`）；`numpy` 的
`int64` / `ndarray` 等需先转成原生类型。文件的读写仍用 `json_ex`，本模块不碰文件。

### `python.py` — Python 格式

| 函数 | 描述 |
|------|------|
| `write_py(path, data)` | 以 Python repr 格式写入 .py 文件 |
| `read_py(path, key)` | 读取并执行 .py 文件，返回指定命名空间变量 |

### `text.py` — 文本文件

| 函数 | 描述 |
|------|------|
| `read_text(path)` | 读取文本文件（委托给 zmlx.exts） |
| `write_text(path, text)` | 写入文本文件（委托给 zmlx.exts） |

### `xyz.py` — 坐标数据加载

| 函数 | 描述 |
|------|------|
| `load_xyz(ipath, ix, iy, iz)` | 从文本文件加载 XYZ 坐标（numpy.loadtxt），支持按列索引提取 |

### `env/plt_export_dpi.py` — matplotlib 导出 DPI 环境变量配置

---

## 与其他模块的关系

- `zmlx.exts`：依赖 `make_dirs`、`make_parent`、`read_text`、`write_text`
- `zmlx.algs.fsys`：IO 基础函数迁移目标
- `zmlx.meshes.io`：三角网格文件加载（`load_trimesh`）
- 注：`zmlx.io` 中的部分函数（如 `load_trimesh`）已迁移到 `zmlx.meshes.io`
