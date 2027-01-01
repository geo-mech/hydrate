# 有限元常应变、应力与应变能

[验证图册](../../ReadMe.md) · [有限元分组报告](../../report/fem.md) · [模型示意](model.png) · [查看大图](result.png) · [判据数据](result.json) · [计算脚本](main.py)

<!-- model-sketch:start -->
## 模型示意

![有限元常应变、应力与应变能的模型概念示意图](model.png)

**主要参数**

| 参数 | 符号 | 取值 |
|---|---|---|
| 单元与几何 | — | 同刚体算例：10 种单元 × 2 种几何 |
| 位移场 | H | 10⁻³ × [[1, 0.6, −0.4], [−0.2, −0.3, 0.7], [0.1, 0.2, 0.5]] |
| 二维取值 | — | H 左上角 2×2 |
| 材料 | E / ν | 1 GPa / 0.25 |
<!-- model-sketch:end -->

## 非零常应变

对[刚体算例](../fem_rigid/ReadMe.md)中的 20 个单元施加仿射位移 $u=Hx$。二维使用以下矩阵的左上角 2×2 部分。

$$H=10^{-3}\begin{bmatrix}1&0.6&-0.4\\-0.2&-0.3&0.7\\0.1&0.2&0.5\end{bmatrix}.$$

直接由 $\varepsilon=(H+H^T)/2$ 计算张量应变，接口的工程剪应变为对应非对角分量的两倍。对照应力采用 $\sigma=2G\varepsilon+\lambda\,\mathrm{tr}(\varepsilon)I$，其中 $G=E/[2(1+\nu)]$。平面应力取 $\lambda=E\nu/(1-\nu^2)$，平面应变及三维取 $\lambda=E\nu/[(1+\nu)(1-2\nu)]$。

常应变三角形、四面体直接核对单元值。其余单元检查中心及另外两个内部位置，具体自然坐标见 [JSON](result.json) 的 `points`，空列表表示默认中心。体积由几何独立确定。检查 $u^T K u/2$ 与 $V(\sigma:\varepsilon)/2$，同时核对单元内力之和为零。

## 结果

全部采样点的最大应变和应力偏差分别为 6.51×10⁻¹⁹、3.49×10⁻¹⁰ Pa。应变能最大相对误差约 1.33×10⁻¹⁵。位移场可以由这些单元精确表示，容差主要给浮点舍入留出余量。图中给出斜单元的应变能密度与中心轴向应力。

![有限元常应变、应力与应变能](result.png)

## 复算

```bash
python -m zmlx.verifications --case fem_affine --output my_results
```

[计算脚本](main.py) · [参考数据及逐项容差](result.json) · [验证总览](../../ReadMe.md)
