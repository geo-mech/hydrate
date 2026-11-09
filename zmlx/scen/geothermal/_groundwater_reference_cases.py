"""引用现有截面建模及用户水头边界，组织基准开关流动和强化十年计算。

边界大容量在create时设置，不在每步重置压力或改写水量。
井每步恢复冷井温，按移走的热量积分；不求井内循环或出口温度。
"""

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from types import FunctionType

ROOT = Path(__file__).resolve().parent
GEO = ROOT.parent
DAY = 86400.0
#: 与用户提供的_sensitivity.py相同，无量纲、从左向右。
HEAD_GRADIENT = 0.01
#: 水力梯度研究中的砂岩渗透率，按用户设定为6×10⁻¹³ m²。
SANDSTONE_PERMEABILITY_M2 = 6e-13
#: 仅边界缓冲列使用的数值容量，沿用用户代码，不是地层孔隙度。
BOUNDARY_POROSITY = 1e10
SCHEMA = "reference-head-boundary-v1"


def load_file(path, name):
    """独立加载已有文件，避免不同目录的同名settings混用。

    Args:
        path: 文件路径。
        name: 独立模块标识。

    Returns:
        module: 已加载模块。
    """
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def isolate(fn, **updates):
    """引用函数代码并隔离依赖配置，不修改原模块全局变量。

    Args:
        fn: 现有函数。
        updates: 当前目录的显式依赖。

    Returns:
        function: 使用隔离配置的函数。
    """
    result = FunctionType(fn.__code__, dict(fn.__globals__, **updates), fn.__name__,
                          fn.__defaults__, fn.__closure__)
    result.__kwdefaults__ = fn.__kwdefaults__
    return result


def configuration(group, days):
    """读取现有砂岩或new碳酸盐岩配置，形成运行工况。

    Args:
        group: sandstone、multibranch或carbonate。
        days: 采热天数。

    Returns:
        tuple: 参数字典及待运行工况列表。
    """
    if group == "carbonate":
        cfg = load_file(ROOT/"carbonate_enhancement/new/settings.py", "_head_carbonate_settings")
        nodes = cfg.grid_nodes()
        base = dict(depth_m=cfg.DEPTH_M, temperature_c=cfg.TEMPERATURE_C,
                    gradient_k_m=cfg.GRADIENT_K_M, gravity=cfg.GRAVITY,
                    permeability_m2=cfg.K0, conductivity_w_mk=cfg.LAMBDA0,
                    porosity=cfg.POROSITY, rock_density=cfg.ROCK_DENSITY,
                    rock_cp=cfg.ROCK_CP, well_temperature_k=cfg.WELL_TEMPERATURE_K,
                    well_diameter_m=cfg.WELL_DIAMETER_M, nodes=nodes,
                    study_settings=cfg.study_settings())
        cases = [dict(name=c.name, label="碳酸盐岩基准" if c.name == "baseline" else c.name,
                      positions=[[0.0, 0.0]], conductivity=cfg.LAMBDA0,
                      paired=c.name == "baseline", fracture=c.metadata()) for c in cfg.CASES]
    else:
        old = load_file(ROOT/"case_sandstone_10years.py", "_head_sandstone_settings")
        # 渗透率采用本研究的独立设定，热导率仍引用现有砂岩基准。
        base = dict(depth_m=2960.0, temperature_c=85.8, gradient_k_m=0.0235,
                    gravity=9.81, permeability_m2=SANDSTONE_PERMEABILITY_M2, conductivity_w_mk=old.COND,
                    porosity=0.22, rock_density=2600.0, rock_cp=825.0,
                    well_temperature_k=280.0, well_diameter_m=0.2,
                    nodes=[-50.0+100.0*i/101 for i in range(102)])
        if group == "sandstone":
            cases = [dict(name="baseline", label="砂岩基准", positions=[[0.0, 0.0]],
                          conductivity=old.COND, paired=True),
                     dict(name="double_cond", label="砂岩高热导率", positions=[[0.0, 0.0]],
                          conductivity=2*old.COND, paired=False)]
        else:
            cases = [dict(name=f"N{n}", label=f"{n}分支", paired=False, conductivity=old.COND,
                          positions=[[(j-(n-1)/2)*20.0, 0.0] for j in range(n)])
                     for n in (1, 2, 3, 4)]
    base.update(group=group, days=days, head_gradient=HEAD_GRADIENT,
                boundary_porosity=BOUNDARY_POROSITY, dt_max_s=DAY, schema=SCHEMA)
    return base, cases


def write_csv(path, rows):
    """写入非空字典记录。

    Args:
        path: CSV路径。
        rows: 非空记录列表。
    """
    if not rows:
        return
    with Path(path).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_daily(path):
    """读取每日数值表。

    Args:
        path: daily.csv路径。

    Returns:
        list: 浮点数字典。
    """
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return [{key: float(value) for key, value in row.items()} for row in csv.DictReader(stream)]


def build(base, case):
    """引用原create，按参考代码在创建时设置边界容量和侧压差。

    Args:
        base: 公共配置。
        case: 物性及井位配置。

    Returns:
        tuple: 模型、网格数、背景温压函数及元数据。
    """
    import numpy as np
    from zmlx.scen.geothermal._well_cross_section import create, get_well_cells
    from zmlx.scen.geothermal.cases.groundwater_reference import source_sensitivity as ref
    nodes = base["nodes"]
    edge = (nodes[-1]+nodes[-2])/2
    if base["group"] == "carbonate":
        from zmlx.fluids.cp import create_fludef, h2o_density
        from zmlx.scen.geothermal.cases.carbonate_enhancement import case_carbonate as original
        cfg = load_file(ROOT/"carbonate_enhancement/new/settings.py", "_head_carbonate_build")
        geometry = load_file(ROOT/"carbonate_enhancement/new/fractures.py", "_head_carbonate_fractures")
        depths, pressures = isolate(original.hydrostatic_profile, cfg=cfg)(h2o_density)
        def hydro(z):
            """插值碳酸盐岩静水压力。

            Args:
                z: 向上的相对高程m。

            Returns:
                float: 绝对压力Pa。
            """
            return float(np.interp(base["depth_m"]-z, depths, pressures))
        rho_ref = h2o_density(hydro(0.0), 273.15+base["temperature_c"])
        water = create_fludef("water", t_min=cfg.WATER_T_MIN, t_max=cfg.WATER_T_MAX,
                              p_min=cfg.WATER_P_MIN, p_max=cfg.WATER_P_MAX, name="h2o")
    else:
        water = ref._water()
        rho_ref = ref._density(ref.REF_PRESSURE, ref.CENTER_TEMP_K)

        def hydro(z):
            """按用户参考代码积分得到近静水初压Pa。

            Args:
                z: 向上的相对高程m。

            Returns:
                float: 压力Pa。
            """
            rho = sum(w*ref._density(0, ref.CENTER_TEMP_K-ref.GRADIENT*z*f)
                      for f, w in ((0, 1), (0.5, 4), (1, 1)))/6
            return ref.REF_PRESSURE+(ref.REF_PRESSURE+2e9)*math.expm1(-ref.GRAVITY*z*rho/2e9)

    def temperature(x, y, z):
        """返回背景地温K。

        Args:
            x, y, z: 坐标m，z向上。

        Returns:
            float: 初始地温K。
        """
        return 273.15+base["temperature_c"]-base["gradient_k_m"]*z

    def pressure(x, y, z):
        """返回近静水初压与参考密度侧压差之和Pa。

        Args:
            x, y, z: 坐标m。

        Returns:
            float: 绝对压力Pa。
        """
        return hydro(z)-rho_ref*base["gravity"]*base["head_gradient"]*x

    def porosity(x, y, z):
        """返回内部孔隙度或边界数值储水容量。

        Args:
            x, y, z: 坐标m。

        Returns:
            float: 内部物理孔隙度或边界容量参数。
        """
        return BOUNDARY_POROSITY if abs(x) >= edge-1e-8 else base["porosity"]

    def density(x, y, z):
        """返回骨架密度，边界大热容与参考实现一致。

        Args:
            x, y, z: 坐标m。

        Returns:
            float: 等效密度kg/m³。
        """
        return base["rock_density"]*(1e6 if abs(x) >= edge-1e-8 else 1.0)

    count = len(nodes)-1
    model = create(jx=count, jz=count, xr=nodes, zr=nodes,
                   well_positions=case["positions"], well_d=base["well_diameter_m"],
                   rock_density=density, rock_heat_capacity=base["rock_cp"],
                   rock_heat_cond=case["conductivity"], perm=base["permeability_m2"],
                   porosity=porosity, reservoir_temp=temperature,
                   well_temp=base["well_temperature_k"], pressure=pressure,
                   fluid_definitions=[water], sealed_well=True, dt_max=base["dt_max_s"],
                   record_step_power=False)
    model.gravity = [0, 0, -base["gravity"]]
    extra = dict(reference_density_kg_m3=rho_ref, pressure_center_pa=hydro(0.0),
                 water_cp_j_kgk=water.specific_heat, fracture_paths_xz_m=[])
    if base["group"] == "carbonate":
        from zmlx import tfc
        bands = isolate(original.configure_zone, cfg=cfg, FractureBands=geometry.FractureBands,
                        make_fractures=geometry.make_fractures)(model, cfg.BY_NAME[case["name"]], tfc)
        extra["fracture_paths_xz_m"] = bands.paths
    for well in get_well_cells(model):
        well.set_attr(model.get_cell_key("g_heat"), 0.0)
    return model, count, temperature, pressure, extra


def run_member(base, case, enabled, folder, fingerprint):
    """每日积分冷井移热量，保存日表和1/5/10年场，调用原tfc迭代。

    Args:
        base: 公共参数。
        case: 工况参数。
        enabled: 内部地下水流动开关。
        folder: 新结果目录。
        fingerprint: 参数指纹。

    Raises:
        RuntimeError: 无时间推进、非有限温压或密封井漏水。
    """
    import numpy as np
    from zmlx import tfc
    from zmlx.scen.geothermal._well_cross_section import get_well_cells
    from zmlx.scen.geothermal._show import save_fields
    model, count, temperature, pressure, extra = build(base, case)
    if not enabled:
        model.add_tag("disable_flow")
    wells = get_well_cells(model)
    tk, mc_key = model.get_cell_key("temperature"), model.get_cell_key("mc")
    capacities = [w.get_attr(mc_key) for w in wells]
    boundaries = [model.get_cell(i*count+j) for i in (0, count-1) for j in range(count)]
    ids = {c.index for c in boundaries}
    interfaces = []
    for face in model.faces:
        a, b = face.get_cell(0), face.get_cell(1)
        if (a.index in ids) != (b.index in ids):
            boundary = a if a.index in ids else b
            interfaces.append((face, boundary.pos[0] < 0, 1 if a.index in ids else -1))
    save_days = sorted({d for d in (365, 1825, 3650, base["days"]) if d <= base["days"]})
    info = dict(schema=SCHEMA, base=base, case=case, flow_enabled=enabled,
                head_gradient=base["head_gradient"] if enabled else 0.0,
                initial_reference_gradient=base["head_gradient"], fingerprint=fingerprint,
                depth_m=base["depth_m"], grid_shape=[count, count], save_days=save_days,
                boundary_method="original large-capacity lateral columns; no per-step resetting",
                well_method="original sealed thermal cells; step heat removal at fixed temperature",
                **extra)
    folder.mkdir(parents=True, exist_ok=True)
    (folder/"parameters.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    totals = np.zeros(len(wells))
    rows = []
    cumulative_left = cumulative_right = leak = max_drift = 0.0
    step_dt = 600.0
    for day in range(1, base["days"]+1):
        day_heat = np.zeros(len(wells))
        left = right = 0.0
        target = day*DAY
        while target-tfc.get_time(model) > 1e-6:
            before = tfc.get_time(model)
            dt = min(tfc.get_dt(model), target-before)
            if dt <= 0 or not tfc.iterate(model, dt=float(dt)) or tfc.get_time(model) <= before:
                raise RuntimeError(f"{case['name']}时间未推进：{before/DAY:g}天")
            step_dt = tfc.get_time(model)-before
            for j, (well, capacity) in enumerate(zip(wells, capacities)):
                energy = capacity*(well.get_attr(tk)-base["well_temperature_k"])
                if not math.isfinite(energy):
                    raise RuntimeError("井采热出现非有限值")
                day_heat[j] += energy
                well.set_attr(tk, base["well_temperature_k"])
            if enabled:
                for face, is_left, sign in interfaces:
                    volume = sign*face.get_dv(0)
                    if is_left:
                        left += volume
                    else:
                        right -= volume
                leak += sum(abs(f.get_dv(0)) for w in wells for f in w.faces)
            drifts = [abs(c.pre-pressure(*c.pos)) for c in boundaries]
            if not all(math.isfinite(v) for v in drifts):
                raise RuntimeError("边界出现非有限压力")
            max_drift = max(max_drift, max(drifts))
            if leak > 1e-12:
                raise RuntimeError("密封井发生地下水渗漏")
        totals += day_heat
        cumulative_left += left
        cumulative_right += right
        delta = model.get_cell(count//2).pre-model.get_cell((count-1)*count+count//2).pre
        center_distance = boundaries[-count].pos[0]-boundaries[0].pos[0]
        row = dict(day=day, year=day/365, daily_power_w_per_m=float(day_heat.sum()/DAY),
                   cumulative_heat_kwh_per_m=float(totals.sum()/3.6e6),
                   mean_branch_power_w_per_m=float(day_heat.mean()/DAY),
                   mean_branch_heat_kwh_per_m=float(totals.mean()/3.6e6),
                   left_net_in_m3_per_m=left, right_net_out_m3_per_m=right,
                   side_delta_pa=delta,
                   effective_head_gradient=delta/(extra["reference_density_kg_m3"]*base["gravity"]*center_distance),
                   max_boundary_pressure_drift_pa=max_drift,
                   cumulative_well_leak_m3_per_m=leak)
        for j in range(len(wells)):
            row.update({f"well_{j+1}_power_w_per_m": float(day_heat[j]/DAY),
                        f"well_{j+1}_heat_kwh_per_m": float(totals[j]/3.6e6)})
        rows.append(row)
        if day in save_days:
            save_fields(folder/f"fields_day_{day:04d}.npz", model, wells[0], step_dt, day,
                        jx=count, jz=count, depth_reference=base["depth_m"], wells=wells)
        # 每天落盘，保留失败前的诊断；仅数千行，不保存每个时间步。
        if day == 1 or day % 10 == 0 or day in save_days:
            write_csv(folder/"daily.csv", rows)
            print(f"{case['name']} {'on' if enabled else 'off'}: {day}/{base['days']}天 | "
                  f"{row['daily_power_w_per_m']:.3f} W/m | i实际={row['effective_head_gradient']:.6g}", flush=True)
    info.update(complete=True, days=base["days"], cumulative_heat_kwh_per_m=float(totals.sum()/3.6e6),
                last_day_power_w_per_m=rows[-1]["daily_power_w_per_m"],
                max_boundary_pressure_drift_pa=max_drift, well_wall_water_m3_per_m=leak,
                cumulative_left_in_m3_per_m=cumulative_left, cumulative_right_out_m3_per_m=cumulative_right,
                final_effective_head_gradient=rows[-1]["effective_head_gradient"])
    (folder/"summary.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def run(group, root, argv=None):
    """运行指定研究，--plan只读列出参数，不加载内核。

    Args:
        group: sandstone、multibranch或carbonate。
        root: 对应的新结果根目录。
        argv: 可选命令行参数。

    Raises:
        ValueError: 非法天数或工况。
        FileExistsError: 已有不完整或参数不匹配结果。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=3650)
    parser.add_argument("--case", default="all")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args(argv)
    if args.days < 1:
        raise ValueError("天数必须为正整数")
    base, cases = configuration(group, args.days)
    if args.case != "all" and args.case not in [c["name"] for c in cases]:
        raise ValueError("工况名不存在")
    plans = []
    for case in cases:
        if args.case not in (case["name"], "all"):
            continue
        for enabled in ((True, False) if case["paired"] else (True,)):
            folder = Path(root)/case["name"]/("flow_on" if enabled else "flow_off")
            fingerprint = hashlib.sha256(json.dumps(dict(base=base, case=case, enabled=enabled),
                                                    sort_keys=True).encode()).hexdigest()
            complete = False
            if (folder/"summary.json").exists():
                saved = json.loads((folder/"summary.json").read_text(encoding="utf-8"))
                complete = (saved.get("fingerprint") == fingerprint and saved.get("complete") is True
                            and (folder/"daily.csv").is_file()
                            and len(read_daily(folder/"daily.csv")) == args.days
                            and all((folder/f"fields_day_{d:04d}.npz").is_file() for d in saved["save_days"]))
            print(f"{case['label']} | {'开启' if enabled else '关闭'}流动 | i={HEAD_GRADIENT if enabled else 0:g} | "
                  f"{args.days}天 | {'跳过完整结果' if complete else '新算'} | {folder}", flush=True)
            if not args.plan and folder.exists() and any(folder.iterdir()) and not complete:
                raise FileExistsError(f"已有不匹配/不完整结果，请先另存：{folder}")
            plans.append((case, enabled, folder, fingerprint, complete))
    if args.plan:
        return
    for key in ("APPDATA", "LOCALAPPDATA", "MPLCONFIGDIR", "TEMP", "TMP"):
        folder = Path(root)/"runtime"/key.lower()
        folder.mkdir(parents=True, exist_ok=True)
        os.environ[key] = str(folder.resolve())
    os.environ["disable_feedback"] = "Yes"
    sys.path.insert(0, str(GEO.parents[2]))
    for case, enabled, folder, fingerprint, complete in plans:
        if not complete:
            run_member(base, case, enabled, folder, fingerprint)
