# 径向非稳态流 Theis 解

[验证图册](../../ReadMe.md) · [单相流分组报告](../../report/flow.md) · [查看大图](result.png) · [判据数据](result.json) · [计算脚本](main.py)

用 120 个对数等距同心环空单元（内半径 0.1 m、外半径 60 m、厚 1 m）模拟径向单相流，孔隙度 0.2、渗透率 10⁻¹⁴ m²、黏度 10⁻³ Pa·s、综合压缩系数 10⁻⁹ Pa⁻¹；井眼定产量注入 `Q=10⁻³ m³/s`，初始压力 1 MPa，步长 10 s 共 50 步。

## 参考关系

径向扩散方程的解为 Theis 线源解：

```
p(r,t) = p_i + Q μ / (4 π k H) · E1( r² / (4 η t) ),   η = k / (φ μ c_t)
```

壳间传导系数按径向热阻 `2π k H / ln(r_i/r_{i−1})` 计算；井端用 `apply_injectors` 定产量注入。

## 参考运行结果

`t=250 s` 全域压力最大绝对偏差 1.39×10⁵ Pa、`t=500 s` 为 7.00×10⁴ Pa（容差为 4% 井底尺度 3.18×10⁵ Pa）；径向压力反向增量最大 8.1×10⁻⁸ Pa（容差 10⁻³ Pa）；500 s 远场压力偏差 4.1×10⁻⁶ Pa（容差 1 Pa）。五项检查全部通过（zmlx 1.9.104，内核 261211）。

![径向非稳态流 Theis 解](result.png)

## 复算

```bash
python -m zmlx.verifications --case theis_radial --output my_results
```

[计算脚本](main.py) · [参考数据及逐项容差](result.json) · [验证总览](../../ReadMe.md)
