# 组分分子扩散与对流-扩散验证

[验证图册](../ReadMe.md) · [组分输运全部图表](../report/transport.md) · [对流与弥散大图](advection_dispersion/result.png)

| 算例 | 核对内容 | 参考运行的关键结果 |
|---|---|---|
| [一维溶质分子扩散](solute_diffusion/ReadMe.md) | 浓度阶梯的 Fick 扩散、质量分数通量换算与守恒 | 3×10⁵ s 剖面最大偏差 3.50×10⁻⁴，溶质质量残差 8.9×10⁻¹⁶ kg |
| [一维对流-弥散](advection_dispersion/ReadMe.md) | Ogata–Banks 剖面、前缘位置与组分守恒 | 两时刻剖面最大偏差 5.3×10⁻⁴，前缘相对误差 5.8×10⁻⁴ |

## 复算

```bash
python -m zmlx.verifications --case solute_diffusion advection_dispersion
```

[验证总览](../ReadMe.md)

## 对流与弥散对照图

![对流与弥散](advection_dispersion/result.png)

剖面最大偏差 5.3×10⁻⁴。查看[算例条件与判据](advection_dispersion/ReadMe.md)或[本组完整报告](../report/transport.md)。
