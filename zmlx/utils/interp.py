"""多维散点数据插值。

2D：依序尝试 CloughTocher → 线性 → 最近点，均失败时返回常数或 NaN。
3D：依序尝试线性 → 最近点，均失败时返回常数或 NaN。

Modified by Claude, 2026-08-12
"""

try:
    import numpy as np
except ImportError:
    np = None

try:
    from scipy.interpolate import CloughTocher2DInterpolator, LinearNDInterpolator, NearestNDInterpolator
except ImportError:
    NearestNDInterpolator = None
    LinearNDInterpolator = None
    CloughTocher2DInterpolator = None

from zmlx.algs.base import join_cols


def _interp_fallback(interpolators, coords, value=None):
    """逐点按优先级回退地求值（共用实现）。

    逐个插值器计算整批坐标，但只把其中**非 NaN** 的点填入结果，剩余点继续交给
    下一个插值器；最后剩下的点用常值（若给出）或 NaN 填充。

    Created by core-audit, 2026-12-22
    """
    xyz = np.broadcast_arrays(*[np.asarray(a, dtype=float) for a in coords])
    result = np.full(xyz[0].shape, np.nan, dtype=float)
    pending = np.ones(xyz[0].shape, dtype=bool)
    for f in interpolators:
        if f is None or not np.any(pending):
            continue
        v = np.asarray(f(*xyz), dtype=float)
        if v.shape != result.shape:
            v = np.broadcast_to(v, result.shape)
        ok = pending & ~np.isnan(v)
        result = np.where(ok, v, result)
        pending = pending & ~ok
    if value is not None:
        result = np.where(pending, value, result)
    return result


class Interp2:
    """二维插值。

    依序尝试 CloughTocher2DInterpolator → LinearNDInterpolator →
    NearestNDInterpolator。当三种方法都失败时，若有常量值则返回常量，
    否则返回 NaN。
    """

    def __init__(self, x, y, v, rescale=True, smooth=True):
        """根据散点数据构造二维插值。

        ``len(v) == 1`` 时直接作为常量，不创建插值器。

        Args:
            x: x 坐标数组。
            y: y 坐标数组。
            v: 数值数组。
            rescale: 是否按各维度范围缩放（维度范围差异大时建议 True）。
            smooth: 是否优先使用 CloughTocher2DInterpolator。默认 True 保持
                原有行为；存在物性跃变（如相变线）的散点数据可传 False，
                只用线性 / 最近点插值，避免三次插值在间断附近过冲（例如
                出现负密度）。
        """
        assert len(v) >= 1
        if len(v) == 1:
            # 此时是一个常数，无论如何插值，都是这个数字本身，因此不用插值
            self.value = v[0]
            self.f0 = None
            self.f1 = None
            self.f2 = None
            return

        # 创建插值
        points = join_cols(x, y)
        values = v

        # 这是一个比线性插值更加平滑的方法（smooth=False 时跳过，供不连续数据使用）
        self.f0 = None
        if smooth:
            try:
                self.f0 = CloughTocher2DInterpolator(
                    points, values, rescale=rescale,
                    fill_value=np.nan)
            except Exception:
                self.f0 = None

        # 首选的线性插值
        try:
            self.f1 = LinearNDInterpolator(
                points, values, rescale=rescale,
                fill_value=np.nan)
        except Exception:
            self.f1 = None

        # 备选，当线性插值失败的时候，使用这个
        try:
            self.f2 = NearestNDInterpolator(
                points, values, rescale=rescale)
        except Exception:
            self.f2 = None

        # 默认值 (此时不具备默认值)
        self.value = None

    def __call__(self, x, y):
        """返回给定点处的插值结果。

        逐点依序尝试 f0 → f1 → f2：某个点在某个方法上得到非 NaN 就采用该值，
        其余点继续尝试后面的方法；均失败时若有常量值则返回常量数组，否则
        返回 NaN 数组。因此批查询与逐点标量查询的结果一致。

        Args:
            x: x 坐标（标量或数组）。
            y: y 坐标（标量或数组）。

        Returns:
            ndarray: 插值结果。
        """
        # Modified by core-audit, 2026-12-22: 原实现只要批输入中有一个 NaN 就丢弃
        # 整个插值器的结果并整体降级（比如同一批中域内点也变成最近点值），
        # 与逐点查询不一致；改为逐点回退，且常值也按广播后的形状返回。
        return _interp_fallback((self.f0, self.f1, self.f2), (x, y),
                                value=self.value)


class Interp3:
    """三维插值。

    依序尝试 LinearNDInterpolator → NearestNDInterpolator。
    当两种方法都失败时，若有常量值则返回常量，否则返回 NaN。
    """

    def __init__(self, x, y, z, v, rescale=True):
        """根据散点数据构造三维插值。

        输入为标量或长度为 1 的数组时直接作为常量，不创建插值器。

        Args:
            x: x 坐标数组。
            y: y 坐标数组。
            z: z 坐标数组。
            v: 数值数组（形状与 x, y, z 相同）。
            rescale: 是否按各维度范围缩放（维度范围差异大时建议 True）。
        """
        x = np.asarray(x)
        y = np.asarray(y)
        z = np.asarray(z)
        v = np.asarray(v)

        assert x.shape == y.shape == z.shape == v.shape, "x, y, z, v must have the same shape"
        ndim = x.ndim
        assert 0 <= ndim <= 1, "x, y, z must be scalar or 1D arrays"

        if v.size == 1 or ndim == 0:
            if ndim == 0:
                self.value = float(v)
            else:  # 1d
                self.value = float(v[0])
            self.f1 = None
            self.f2 = None
            return

        # 创建插值
        points = join_cols(x, y, z)
        values = v

        # 首选的线性插值
        try:
            self.f1 = LinearNDInterpolator(
                points, values, rescale=rescale,
                fill_value=np.nan)
        except Exception:
            self.f1 = None

        # 备选，当线性插值失败的时候，使用这个
        # ⚠️ 必须与 Interp2 同样套 try/except：否则构造失败时异常会直接
        #    抛出构造函数，而 __call__ 里那段「f2 也拿不到就退回常量 / NaN」
        #    的分支（以及 `assert self.f2 is None`）永远到不了 —— 文档承诺的
        #    降级行为形同虚设。（Interp2 的 f0/f1/f2 三处都套了，这里原先漏了。）
        try:
            self.f2 = NearestNDInterpolator(
                points, values, rescale=rescale)
        except Exception:
            self.f2 = None

        # 默认值 (此时不具备默认值)
        self.value = None

    def __call__(self, x, y, z):
        """返回给定点处的插值结果。

        逐点依序尝试 f1 → f2：某个点在某个方法上得到非 NaN 就采用该值，
        其余点继续尝试后面的方法；均失败时若有常量值则返回常量数组，否则
        返回 NaN 数组。因此批查询与逐点标量查询的结果一致。

        Args:
            x: x 坐标（标量或数组）。
            y: y 坐标（标量或数组）。
            z: z 坐标（标量或数组）。

        Returns:
            ndarray: 插值结果。
        """
        # Modified by core-audit, 2026-12-22: 与 Interp2 相同，改为逐点回退。
        return _interp_fallback((self.f1, self.f2), (x, y, z),
                                value=self.value)


def load_field3(filename):
    """
    从文件中加载数据.
    Args:
        filename: 文件名，文件中每一行包含4个数字，分别表示x, y, z, v

    Returns:
        Interp3: 插值对象
    """
    data = np.loadtxt(filename)
    if len(data.shape) == 1:
        # 对于一维数组，直接取前4个元素
        x, y, z, v = data[:4]  # 简洁的解包方式
        return Interp3(x, y, z, v)
    else:
        # 对于二维数组，取前4列
        assert data.shape[1] >= 4, "数据列数不足4列"
        x = data[:, 0]
        y = data[:, 1]
        z = data[:, 2]
        v = data[:, 3]
        return Interp3(x, y, z, v)


def test():
    """运行 ``Interp3`` 的简单自测。

    以 z 轴上的两点构造插值，然后在 ``[-2, 2]`` 立方体内随机取点，
    打印每个点的插值结果。

    Modified by DeepSeek, 2026-11-20: 补缺失的 docstring。
    """
    import random
    x = [0, 0]
    y = [0, 0]
    z = [-1, 1]
    v = [-1, 1]
    f = Interp3(x, y, z, v)
    for idx in range(20):
        x = random.uniform(-2, 2)
        y = random.uniform(-2, 2)
        z = random.uniform(-2, 2)
        v = f(x, y, z)
        print(f'pos: {x}  {y}  {z}, v: {v}')


if __name__ == '__main__':
    test()
