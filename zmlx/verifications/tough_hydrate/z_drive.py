"""外部推进循环：毛管扩散更新器、EPM#2 导流(调和加权)与饱和导热系数。

- solve(...)：走 tfc.solve 的自适应步长策略，把更新器经 opt_iter 送进每一步 iterate。
- march(...)：固定步长。
"""
from zmlx import tfc


def make_opts(cap_kw=None, therm_kw=None, epm_kw=None, cap_module='z_cap4'):
    opts = {}
    if cap_kw is not None:
        from z_cap4 import capillary_diffusion_kernel as _capfun
        kw = dict(cap_kw)

        def _cap_upd(m, d, _kw=kw, _f=_capfun):
            return _f(m, d, **_kw)
        opts['diffusions'] = [_cap_upd]
    updaters = []
    if epm_kw is not None:
        from z_cond import update_cond_epm
        kw = dict(epm_kw)

        def _epm_upd(m, _kw=kw):
            return update_cond_epm(m, **_kw)
        updaters.append(_epm_upd)
    if therm_kw is not None:
        from z_therm import update_heat_cond
        kw = dict(therm_kw)

        def _therm_upd(m, _kw=kw):
            return update_heat_cond(m, **_kw)
        updaters.append(_therm_upd)
    if updaters:
        opts['cond_updaters'] = updaters
    return opts


def solve(model, time_max, dt_max=120.0, cap_kw=None, therm_kw=None,
          epm_kw=None, cap_module='z_cap4', **kw):
    opts = make_opts(cap_kw=cap_kw, therm_kw=therm_kw, epm_kw=epm_kw,
                     cap_module=cap_module)
    if opts:
        kw = dict(kw)
        kw['opt_iter'] = opts
    tfc.solve(model, time_max=time_max, dt_max=dt_max, show_state=False, **kw)


def march(model, time_max, dt_max=120.0, ramp=None, cap_kw=None, therm_kw=None,
          epm_kw=None, cap_module='z_cap4', verbose=0):
    opts = make_opts(cap_kw=cap_kw, therm_kw=therm_kw, epm_kw=epm_kw,
                     cap_module=cap_module)
    dt = float(dt_max)
    n = 0
    while tfc.get_time(model) < time_max - 1e-6:
        if ramp:
            dt = min(dt_max, max(dt, dt * ramp))
        d = min(float(dt), float(time_max - tfc.get_time(model)))
        tfc.iterate(model, dt=d, **opts)
        n += 1
        if verbose and n % verbose == 0:
            print('  n=%d t=%.3fd' % (n, tfc.get_time(model) / 86400), flush=True)
    return n
