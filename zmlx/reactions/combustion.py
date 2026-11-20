"""燃烧反应（物质在燃点以上与氧气反应放热）.

提供 :func:`create`：把「燃烧」写成一次**放热**的转化 —— 燃点以下速率置 0，
超过燃点后以 ``rate`` 反应，并用等效平衡温度 2e3 K 限制燃烧能达到的最高温度。
返回的 dict 交给 :func:`zmlx.reactions.alg.add_reaction`。

反应类型与符号：**燃烧（放热）**，**不可逆**（``l2r=False, r2l=True``，即只允许
"右 → 左"这一个方向）。注意符号是**双重否定**：本函数把左右两侧**交换**后交给
:func:`zmlx.reactions.endothermic.create`，于是 dict 里的 ``heat = -heat`` 是负值、
表示"左 → 右（产物 → 反应物）方向吸热"；而真正的燃烧走的是反方向，``dm < 0``，
``dm × dheat > 0``，净效果是**升温**（C++ ``react`` 里 ``mct += dm * dheat``）。

**C++ 对应**：产出的 dict 只是一条通用 ``reaction_ty``（``zml/seepage/reaction.h``）：
``components``（左右交换过）、常数 ``p2t = 2e3 K``、``t2q``（分段线性：低于燃点 0、
燃点到 2e3 K 之间约 ``-rate``）、``dheat``（< 0）、``t0 = 2e3``。**燃烧化学/燃点判断
C++ 里没有对应实现** —— 燃点只是 ``t2q`` 上的一个折点，"温度上限"只是 ``p2t`` 的
常数 2e3 K。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（燃点、等效平衡温度与调用方式），并补齐
    create / test 的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 燃点只是 ``t2q`` 的折点、温度上限只是
    常数 ``p2t``；放热要连同"左右交换 + 反向进行"一起看符号（``dm*dheat > 0``）；
    并补模块级参数单位约定。
"""
from zmlx.exts import f64_ptr
from zmlx.reactions import endothermic
from zmlx.reactions.alg import add_reaction


def create(left, right, temp, heat, rate, fa_t=None, fa_c=None):
    """
    创建一个物质燃烧的反应（**放热**，只在燃点以上发生）。

    Args:
        left: 燃烧的物质 ``[(组分ID, 权重), ...]``，权重须 > 0。
        right: 燃烧产物，格式同 ``left``。
        temp (float): 燃点，单位 **K**；温度低于它时反应速率为 0。
        heat (float): 燃烧释放的热量，单位 **J/kg**（1 kg 左侧物质），须 > 0。
        rate (float): 燃烧速率，单位 **1/s**；温度在燃点~1999 K 之间时速率约为
            该值。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 实现上把左右两侧**交换**后交给 :func:`zmlx.reactions.endothermic.create`，
          并用 ``t2q`` 曲线把「温度低于燃点」的速率置 0；
        * 等效平衡温度取 ``teq=2e3`` K：既作为反应热的参考温度，也让燃烧在
          接近 2000 K 时自动停止（近似温度上限）；
        * 目前尚未测试（原注释如此）；
        * 落到内核是 ``reaction_ty``：``p2t`` = 常数 2e3 K（所以 dT = T − 2000）、
          ``t2q`` 在 ``dT = temp − teq`` 处折起（燃点）、在 ``dT = 0`` 处回零
          （温度上限）、``dheat = −heat``（< 0）。C++ 不算燃烧热，也不判断燃点。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位、t2q 构造与 teq 的作用）。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（t2q 的两个折点、dheat<0 与实际放热
        的双重否定关系）。
    """
    teq = 2e3  # 定义燃烧能达到的最高的温度(类似于这个反应的平衡温度)

    # 创建一个映射
    #    其中的t为实际温度偏离平衡温度的数值，q为在该温度下反应的速率.
    #    这里要做的，是在实际温度低于燃点的时候，让反应的速率等于0，从而确保只有温度大于燃点，反应才可以启动.
    t = [-1e4, temp - teq, temp - teq + 1, -1, 0, 1e4]
    q = [0, 0, -rate, -rate, 0, 0]
    return endothermic.create(
        left=right, right=left,  # 交换左右两侧
        temp=teq,  # 用于定义能量的参考温度
        heat=heat,  # 在参考温度下，1kg物质产生的热量
        rate=1,  # 无用的参数
        fa_t=fa_t, fa_c=fa_c,
        l2r=False, r2l=True,  # 仅仅允许从右侧向左侧反应
        p2t=([0.01e6, 100e6], [teq, teq]),
        # 定义燃烧能达到的最高的温度
        t2q=(t, q)
    )


def test(t_ini=510):
    """
    自检：在单 Cell 模型上演示燃烧反应。

    Args:
        t_ini (float, optional): 三个流体的初始温度，单位 **K**，默认 510。
            分别用 510（高于燃点 500）与 490（低于燃点）各跑一次，观察反应
            是否启动。

    Returns:
        None: 打印每步各流体的质量与温度。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（此前只有「测试」两个字）。
    """
    try:
        import numpy as np
    except ImportError:
        np = None
    print(f'\n\nTest when initial temperature is {t_ini}')
    from zmlx.exts import Seepage

    model = Seepage()
    cell = model.add_cell()
    cell.fluid_number = 3
    fa_t = 0
    fa_c = 1
    for i in range(3):
        f = cell.get_fluid(i)
        f.mass = 1
        f.set_attr(fa_t, t_ini)
        f.set_attr(fa_c, 1000)
    r = create(left=[(0, 0.5), (1, 0.5)], right=[(2, 1.0)], temp=500,
               heat=1.0e6, rate=1.0e-2, fa_t=fa_t, fa_c=fa_c)
    add_reaction(model, r)

    buf = np.zeros(shape=model.cell_number)
    for step in range(20):
        model.get_reaction(0).react(model, 1.0, buf=f64_ptr(buf))
        print(
            f'{buf}:  {cell.get_fluid(0).mass}  {cell.get_fluid(1).mass}  {cell.get_fluid(2).mass}  {cell.get_fluid(0).get_attr(fa_t)}  {cell.get_fluid(1).get_attr(fa_t)}  {cell.get_fluid(2).get_attr(fa_t)}')


if __name__ == '__main__':
    test(510)
    test(490)
