# DynSys 动力系统验证

[验证图册](../ReadMe.md) · [动力系统全部图表](../report/dynsys.md) · [单自由度振动大图](dyn_oscillator/result.png)

这组算例直接构造 `zmlx.exts.DynSys`，只用质量、位置、速度和线性受力表达式。这样可以先检查有限元依赖的时间推进与动力平衡，再单独检查单元刚度、网格、载荷和约束的组装。

| 问题 | 参考依据 |
|---|---|
| [改变外力后，位置和速度是否连续？](dyn_free/ReadMe.md) | 分段恒加速度解析解 |
| [无物理阻尼时为什么振幅仍会减小？](dyn_oscillator/ReadMe.md) | 正弦解、逐步离散能量等式、时间步加密 |
| [重复叠加弹簧项会不会破坏内力平衡？](dyn_chain/ReadMe.md) | 独立稠密矩阵解、质心运动与动量守恒 |
| [大质量能否近似固定支座？](dyn_support/ReadMe.md) | 有限步长下的串并联消元与理想静力解 |

## 受力符号与时间步

令 $M$ 为对角质量阵，$K$ 为物理刚度矩阵，$c$ 为外力。写入 `get_p2f(i)` 的常数项为 $c_i$，线性系数为 $-K_{ij}$。例如，两个节点之间一根正刚度弹簧在本行的对角项为负，另一节点对应的项为正。两节点间的内力相互抵消。

在本组正质量、线性弹性问题中，令 $h$ 为步长，$D=2M/h^2$。一步的离散方程为

$$(D+K)x_{n+1}=D(x_n+h v_n)+c,$$

$$M(v_{n+1}-v_n)=h(c-Kx_{n+1}).$$

当自由度有充分约束且惯性影响可以忽略时，静力平衡为 $Kx=c$。大质量支座仍有有限柔量，增大步长会使支座更容易移动。

## 复算

```bash
python -m zmlx.verifications --case dyn_free dyn_oscillator dyn_chain dyn_support
```

前三例使用 `DynSys.iterate` 的默认求解器。本次参考环境默认为 `ConjugateGradientSolver(tolerance=1e-20)`。支座算例显式指定相同配置。所有算例直接读取位置、速度及受力进行核对，不依赖迭代函数的返回码。

通过表示各项在所列输入和容差内成立。振动的离散残差很小，仍可能有明显振幅误差。这组算例没有检验 `SpringSys` 的几何非线性、阻尼器、有限元单元或流固耦合。

[共用建模与读取代码](_common.py) · [验证总览](../ReadMe.md)

## 单自由度振动对照图

![单自由度振动](dyn_oscillator/result.png)

步长加密后每周期能量损失从 38.85% 降至 3.04%。查看[算例条件与判据](dyn_oscillator/ReadMe.md)或[本组完整报告](../report/dynsys.md)。
