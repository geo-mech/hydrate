# 孔隙储量与导流反馈

[验证图册](../ReadMe.md) · [孔隙储量全部图表](../report/storage.md) · [双室采气大图](gas_depletion/result.png)

这里检验渗流求解器已有的局部孔隙关系。给定参考压力 $p_r$、对应孔隙体积 $V_r$ 和孔隙模量 $K$，单元满足

$$V(p)=V_r[1+(p-p_r)/K]=V_0+C p,\qquad C=V_r/K.$$

`cell.v0` 对应零压体积 $V_0$，`cell.k` 对应柔量 $C$（m³/Pa）。`cell.k` 和渗透率的量纲不同。将孔隙模量提高一倍，同样压降下单位初始孔隙体积释放的储量减半。压力传播和累计产量还受流体压缩性及边界条件影响。

| 可以复核的问题 | 独立对照 |
|---|---|
| [封闭单元受到指定孔隙变化后，压力能否恢复？](pore_cycle/ReadMe.md) | 固定液体质量与密度，反解压力 |
| [更硬的孔隙是否一定产出更多水？](pore_diffusion/ReadMe.md) | 一维压力扩散解析解及其空间积分 |
| [甲烷降压后，气体膨胀和孔隙收缩各贡献多少？](gas_depletion/ReadMe.md) | 由双室总质量求终压，低压室增量核对理论采出量 |
| [固相占位如何影响导流能力？](conductance/ReadMe.md) | 开启与省略指定曲线，逐步比对松弛公式 |

四个算例共用[等温建模与推进程序](_common.py)。它们没有求解骨架位移、应力、有效应力或变形协调条件。给定孔隙体积变化与计算岩体变形是两项不同的工作，不能据此推断 Biot 固结、地层沉降或破坏过程的精度。

```bash
python -m zmlx.verifications --case pore_cycle pore_diffusion gas_depletion conductance
```

[验证总览](../ReadMe.md)

## 双室采气对照图

![双室采气](gas_depletion/result.png)

末段累计采气量误差 ≤ 8.38×10⁻⁶ kg。查看[算例条件与判据](gas_depletion/ReadMe.md)或[本组完整报告](../report/storage.md)。
