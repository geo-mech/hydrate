# 物性与封闭气体状态更新

[验证图册](../ReadMe.md) · [物性全部图表](../report/properties.md) · [甲烷密度大图](methane/result.png)

**通过判据说明代码实现符合指定公式、插值规则或数值容差。模型对照另报偏差。** 例如默认甲烷密度的插值与公式一致，但在约 39.068 MPa 后出现负的等温密度斜率。查表范围不能直接当作物理适用范围。

| 算例 | 实现检查 | 模型对照 |
|---|---|---|
| [甲烷](methane/ReadMe.md) | 密度、黏度、比热、边界与高压端趋势 | NIST 表、HEOS 比热 |
| [水和甲烷水合物](water_hydrate/ReadMe.md) | 液态水公式和固相常数 | NIST 表、HEOS 比热、Waite 等的固相拟合 |
| [封闭气体](closed_gas/ReadMe.md) | 压力、密度、体积及质量自洽性 | 按经验式独立重建物性表，联立孔隙关系求平衡压力 |

## 参考数据与误差定义

1. **物性对照**　使用项目已收录的 [NIST Chemistry WebBook](https://webbook.nist.gov/chemistry/fluid/) 原始导出表（2024 年 1 月），路径为 `zmlx/fluids/nist/{ch4,h2o}/data.txt`。逐行取前四列温度、压力、密度、动力黏度，单位为 K、Pa、kg/m³、Pa·s。每种物质取 274–290 K、1–40 MPa 的整数网格，17×40 共 680 点。忽略相态列，仅合并前四列一致的行。缺点、同坐标物性冲突或非正值会使复算失败。完整网格的带符号相对偏差为 默认查表值/参考值−1，存入 `samples.nist_bias`，维度依次为物性、温度、压力。图仅画三个温度截面。
2. **公式与插值**　独立计算默认经验公式，逐个核对实际表节点、全部小区间中心的双线性插值和越界夹取。期望步长为 0.1 MPa 和 1 K，实际分段数为 int(范围/期望步长)+1。压力方向 391 段，甲烷与水沿温度方向分别为 21 和 29 段。实现相对误差容差为 10⁻¹⁰。另算查表相对直接公式的偏差和直接公式相对 NIST 表的偏差，避免把经验近似归因于插值。
3. **比热参考**　默认验证直接使用[随包记录](_reference.py)的十个 CoolProp 8.0.0 HEOS 定压比热点。复算不需要安装 CoolProp，也不联网。可按 [CoolProp 接口](https://coolprop.org/coolprop/HighLevelAPI.html)用以下代码独立核对，压力以 Pa 计。

```python
from CoolProp.CoolProp import PropsSI

for fluid in ("HEOS::Methane", "HEOS::Water"):
    for p in (4, 8, 14, 20, 40):
        print(fluid, p, PropsSI("Cpmass", "P", p * 1e6, "T", 280., fluid))
```

用同一 HEOS 后端交叉核对上述 680 点，以随包 NIST 值为分母。甲烷密度、黏度的最大绝对相对差分别为 0.00441%、1.68538%，水的两项分别为 0.00498%、0.00453%。不同来源之间也存在差异，特别是甲烷黏度。参考表精度和所用状态方程、输运关联式都会影响对照结果。

## 复算

```bash
python -m zmlx.verifications --case methane water_hydrate closed_gas
```

[验证总览](../ReadMe.md)

## 甲烷密度对照图

![甲烷密度](methane/result.png)

默认经验式在约 39 MPa 后出现密度下降。查看[算例条件与判据](methane/ReadMe.md)或[本组完整报告](../report/properties.md)。
