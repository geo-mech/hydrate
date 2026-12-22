# ** desc = '【旧版本】水平井注入，浮力作用下气体运移、水合物成藏过程模拟(co2)'
# ** highlight = '#999999'
# ** legacy = "仅转发到 hydrate/co2.py；保留旧入口供直接打开"

# 本案例模拟CO2气体通过水平井注入到含水层后，在浮力作用下向上运移，
# 并在合适的温压条件下形成CO2水合物的过程。
# 物理问题：CO2在深部含水层中注入后，由于密度差会产生浮力驱动的向上运移，
# 当遇到低温高压环境时，CO2与水反应形成固态水合物，影响流体的运移路径和储层物性。
# 建模方法：使用tfc（热-流-化学）耦合框架，结合水合物生成/分解动力学，
# 模拟注入-运移-水合物成藏的完整过程。模型为二维纵向剖面，包含水平注入井。

# 主逻辑委托给zmlx.demos.hydrate.co2模块中的main函数（参数表也来自那里）
from zmlx import gui
from zmlx.demos.hydrate.co2 import main

if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
