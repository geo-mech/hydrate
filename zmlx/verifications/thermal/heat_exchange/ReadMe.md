# 封闭单元流固换热

[验证图册](../../ReadMe.md) · [传热分组报告](../../report/thermal.md) · [查看大图](result.png) · [判据数据](result.json) · [计算脚本](main.py)

[全部算例](../../ReadMe.md) · [计算脚本](main.py) · [参考数据](result.json)

## 模型和判据

单元与外界绝热，流体质量 2 kg，比热容 4000 J/(kg·K)。流体与固体初温分别为 340、280 K，热容分别为 8000、4000 J/K，平衡温度 320 K。先用零换热系数检查温度变化不超过 10⁻¹⁰ K，再以 20 W/K 换热，每步 20 s，共 10 步。

两侧温度偏离平衡值的部分均按 `exp[−g(1/C流 + 1/C固)t]` 衰减。温差误差限 10⁻⁴ K，能量残差 `|C流 ΔT流 + C固 ΔT固|` 限 10⁻⁶ J。

## 参考结果

![封闭单元流固换热的理论对照与数值结果](result.png)

零换热对照中两侧温度都未改变。开启换热后，固体和流体相对解析解的最大绝对偏差分别为 7.38×10⁻⁵ K 和 3.69×10⁻⁵ K，最大能量残差为 4.51×10⁻¹⁰ J。

左图展示两侧温度向 320 K 靠拢的过程，右图将温度偏差放大到微开尔文。固体热容为流体的一半，因此在热量收支平衡时，两侧温度偏差方向相反，固体的偏差幅度约为流体的两倍。

## 复算

```bash
python -m zmlx.verifications.thermal.heat_exchange.main
python -m zmlx.verifications --case heat_exchange --output my_results
```

第一条打印 4 项检查的结果。第二条另将本次数据和图写入新目录 `my_results/heat_exchange/`。参考环境和适用范围见[验证总览](../../ReadMe.md)。
