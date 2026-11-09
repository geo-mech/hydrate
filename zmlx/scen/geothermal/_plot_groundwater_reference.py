"""独立绘制参考水头边界计算结果及基准差分贡献，不加载求解器。

基准贡献按同一天的日采热功率计算，强化工况与开启流动基准比较。
碳酸盐岩对比只展示baseline及B1～B4。z0是初始高程标签。
"""

import argparse
import json
import os
from pathlib import Path

import numpy as np

from _groundwater_reference_cases import SCHEMA, configuration, read_daily, write_csv


def plot(group, root, argv=None):
    """绘制日采热、累计采热、1/5/10年场图、基准贡献表和增强增幅。

    Args:
        group: sandstone、multibranch或carbonate。
        root: 当前入口结果目录。
        argv: 可选命令行参数。

    Raises:
        ValueError: 新结果不完整或对比参数不一致。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=3650)
    parser.add_argument("--case", default="all")
    args = parser.parse_args(argv)
    base, cases = configuration(group, args.days)
    if group == "carbonate":
        cases = [c for c in cases if c["name"] in ("baseline", "B1", "B2", "B3", "B4")]
    cases = [c for c in cases if args.case in ("all", c["name"])]
    if not cases:
        raise ValueError("工况名不存在")
    root = Path(root)
    data = {}
    for case in cases:
        for mode in (("flow_on", "flow_off") if case["paired"] else ("flow_on",)):
            folder = root/case["name"]/mode
            info = json.loads((folder/"summary.json").read_text(encoding="utf-8"))
            if (info.get("schema") != SCHEMA or info.get("complete") is not True
                    or info.get("base") != base or info.get("case") != case
                    or info.get("flow_enabled") != (mode == "flow_on")):
                raise ValueError(f"结果参数或流动模式不匹配：{folder}")
            rows = read_daily(folder/"daily.csv")
            if len(rows) != args.days or any(r["day"] != i for i, r in enumerate(rows, 1)):
                raise ValueError(f"缺少连续日数据：{folder}")
            fields = {}
            for day in info["save_days"]:
                with np.load(folder/f"fields_day_{day:04d}.npz", allow_pickle=False) as archive:
                    fields[day] = dict(archive)
                if int(fields[day]["day"]) != day:
                    raise ValueError(f"场时间错误：{folder}")
            data[case["name"], mode] = dict(info=info, rows=rows, fields=fields)
    plots, tables = root/"plots", root/"tables"
    plots.mkdir(parents=True, exist_ok=True)
    tables.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(root/"runtime/matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import FuncFormatter, ScalarFormatter
    plt.rcParams.update({"font.family": "Microsoft YaHei", "font.size": 14,
                         "legend.fontsize": 10, "xtick.direction": "in", "ytick.direction": "in",
                         "axes.unicode_minus": False, "mathtext.default": "regular"})
    colors = ("black", "#377eb8", "#e41a1c", "#4daf4a", "#984ea3", "#ff7f00", "#a65628", "#f781bf", "#999999")

    def save(fig, name):
        """保存并关闭图。

        Args:
            fig: Figure。
            name: 图片文件名。
        """
        fig.savefig(plots/name, dpi=300, bbox_inches="tight")
        plt.close(fig)
        print(f"已保存：{plots/name}", flush=True)

    def format_axis(ax, ylabel):
        """设置普通数值、向内刻度和合并原点。

        Args:
            ax: 坐标轴。
            ylabel: 纵坐标标题。
        """
        ax.set(xlabel="时间 (年)", ylabel=ylabel, xlim=(0, args.days/365), ylim=(0, None))
        ax.tick_params(direction="in")
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: "" if abs(v) < 1e-12 else f"{v:g}"))
        ax.grid(ls="--", color="0.75")

    def panel(ax, item, day, key, title):
        """绘制方形六色带及清晰等值线，深度向下。

        Args:
            ax: 子图。
            item: 已校验的工况结果。
            day: 快照日。
            key: 温度或z0字段。
            title: 子图标题。
        """
        field = item["fields"][day]
        temp = key == "rock_temperature_c"
        high = np.ceil((273.15+base["temperature_c"]-base["well_temperature_k"])/10)*10
        if temp:
            low = np.floor((base["well_temperature_k"]-273.15)/10)*10
            high = np.ceil((base["temperature_c"]+base["gradient_k_m"]*50)/10)*10
            levels = np.linspace(low, high, 7)
        else:
            levels = np.linspace(-50, 50, 7)
        values = np.ma.masked_invalid(field[key].T)
        # 补齐网格中心至物理边缘的半个网格，屏蔽井内孔隙水数据。
        xx = np.r_[base["nodes"][0], field["x_m"], base["nodes"][-1]]
        dd = np.r_[base["depth_m"]-base["nodes"][0], field["depth_m"],
                   base["depth_m"]-base["nodes"][-1]]
        padded = np.ma.masked_invalid(np.pad(values.filled(np.nan), 1, mode="edge"))
        artist = ax.contourf(xx, dd, padded, levels=levels, cmap="coolwarm" if temp else "viridis")
        inner = levels[(levels > values.min()) & (levels < values.max())]
        if inner.size:
            ax.contour(xx, dd, padded, levels=inner, colors="black", linewidths=0.6, alpha=0.6)
        bar = ax.figure.colorbar(artist, ax=ax, ticks=levels, shrink=0.72,
                                 label="温度 (℃)" if temp else "流体标签 z0 (m)")
        bar.ax.tick_params(direction="in")
        for x, z in field["well_positions_xz_m"]:
            ax.plot(x, base["depth_m"]-z, "o", mfc="none", mec="black", ms=6)
        for path in item["info"]["fracture_paths_xz_m"]:
            path = np.asarray(path)
            ax.plot(path[:, 0], base["depth_m"]-path[:, 1], color="0.3", lw=0.5)
        ax.set(title=title, xlabel="X (m)", ylabel="深度 (m)", xlim=(-50, 50),
               ylim=(base["depth_m"]+50, base["depth_m"]-50))
        ax.set_box_aspect(1)
        ax.tick_params(direction="in")
        ax.yaxis.set_major_formatter(ScalarFormatter(useOffset=False))

    metrics = (("daily_power_w_per_m", "日采热功率 (W/m)"),
               ("cumulative_heat_kwh_per_m", "累计采热量 (kWh/m)"))
    for metric, ylabel in metrics:
        fig, ax = plt.subplots(figsize=(8.2, 5))
        for case, color in zip(cases, colors):
            item = data[case["name"], "flow_on"]
            rows = item["rows"]
            if case["name"] in ("baseline", "N1"):
                label = (case["label"]+"\n"+rf"$k_0={base['permeability_m2']/9.869233e-16:.2f}\,\mathrm{{mD}},\ "
                         +rf"\lambda_0={base['conductivity_w_mk']:.3f}\,\mathrm{{W}}/(\mathrm{{m}}\cdot\mathrm{{K}})$")
            elif case["name"] == "double_cond":
                label = r"$k_1=k_0,\ \lambda_1=2\lambda_0$"
            elif "fracture" in case:
                f = case["fracture"]
                label = (case["label"]+": "+rf"$R={f['radius_m']:g}\,\mathrm{{m}},\ "
                         +rf"k_f={f['zone_permeability_m2']/9.869233e-16:.2f}\,\mathrm{{mD}},\ "
                         +rf"\lambda_f={f['zone_conductivity_w_mk']:g}\,\mathrm{{W}}/(\mathrm{{m}}\cdot\mathrm{{K}})$")
            else:
                label = case["label"]
            x, y = [r["year"] for r in rows], [r[metric] for r in rows]
            if metric.startswith("cumulative"):
                x, y = [0, *x], [0, *y]
            ax.plot(x, y, color=color, label=label, lw=2)
        format_axis(ax, ylabel)
        ax.legend(frameon=False)
        save(fig, f"flow_on_comparison_{metric}.png")
    for day in data[cases[0]["name"], "flow_on"]["info"]["save_days"]:
        fig, axs = plt.subplots(len(cases), 2, figsize=(11.5, 5*len(cases)),
                                squeeze=False, constrained_layout=True)
        for row, case in enumerate(cases):
            item = data[case["name"], "flow_on"]
            panel(axs[row, 0], item, day, "rock_temperature_c", case["label"]+" · 温度场")
            panel(axs[row, 1], item, day, "fluid_z0_m", case["label"]+" · 流体z0")
        fig.suptitle(f"开启流动 · 第{day/365:g}年")
        save(fig, f"flow_on_temperature_z0_day_{day:04d}.png")
    contribution = []
    for case in cases:
        if not case["paired"]:
            continue
        on, off = data[case["name"], "flow_on"], data[case["name"], "flow_off"]
        for a, b in zip(on["rows"], off["rows"]):
            pa, pb = a["daily_power_w_per_m"], b["daily_power_w_per_m"]
            contribution.append(dict(day=a["day"], year=a["year"], power_on_w_m=pa,
                                     power_off_w_m=pb, flow_increment_w_m=pa-pb,
                                     flow_contribution_pct=100*(pa-pb)/pa if pa else None,
                                     conduction_reference_pct=100*pb/pa if pa else None))
        for metric, ylabel in metrics:
            fig, ax = plt.subplots(figsize=(7.2, 4.8))
            for item, label, ls in ((on, "开启流动", "-"), (off, "关闭流动", "--")):
                ax.plot([r["year"] for r in item["rows"]], [r[metric] for r in item["rows"]], label=label, ls=ls, lw=2)
            format_axis(ax, ylabel)
            ax.legend(frameon=False)
            save(fig, f"baseline_on_off_{metric}.png")
        for day in on["info"]["save_days"]:
            fig, axs = plt.subplots(2, 2, figsize=(11.5, 10), constrained_layout=True)
            for row, (item, label) in enumerate(((on, "开启流动"), (off, "关闭流动"))):
                panel(axs[row, 0], item, day, "rock_temperature_c", label+" · 温度场")
                panel(axs[row, 1], item, day, "fluid_z0_m", label+" · 流体z0")
            fig.suptitle(f"{case['label']} · 第{day/365:g}年")
            save(fig, f"baseline_on_off_temperature_z0_day_{day:04d}.png")
    write_csv(tables/"baseline_contribution_daily.csv", contribution)
    if contribution:
        fig, ax = plt.subplots(figsize=(7.2, 4.8))
        years = [r["year"] for r in contribution]
        series = (("flow_contribution_pct", "对流贡献"),
                  ("conduction_reference_pct", "导热贡献"))
        values = []
        for key, label in series:
            y = [np.nan if r[key] is None else r[key] for r in contribution]
            values.extend(v for v in y if np.isfinite(v))
            ax.plot(years, y, label=label, lw=2)

        # 四边显示完整坐标框；贡献率允许出现负值，保留相应显示范围。
        if values:
            lower = min(0.0, float(min(values)))
            upper = max(0.0, float(max(values)))
        else:
            lower, upper = 0.0, 1.0
        span = max(upper - lower, 1.0)
        ax.set(xlabel="时间 (年)", ylabel="日采热功率贡献率 (%)",
               xlim=(0, args.days/365),
               ylim=(lower - 0.05*span if lower < 0 else 0,
                     upper + 0.05*span))
        for side in ("left", "bottom", "right", "top"):
            ax.spines[side].set_visible(True)
            ax.spines[side].set_position(("outward", 0))
        ax.xaxis.set_ticks_position("both")
        ax.yaxis.set_ticks_position("both")
        # 保留合并原点的零刻度显示方式。
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda value, position: "" if abs(value) < 1e-12 else f"{value:g}"))
        ax.tick_params(axis="both", which="both", direction="in",
                       top=True, bottom=True, left=True, right=True,
                       labeltop=False, labelbottom=True, labelleft=True, labelright=False)
        ax.grid(ls="--", color="0.75")
        ax.legend(frameon=False)
        save(fig, "baseline_daily_power_contribution.png")
    selected = [r for r in contribution if r["day"] in (365, 1825, 3650, args.days)]
    write_csv(tables/"baseline_contribution_selected_years.csv", selected)
    if selected:
        fig, ax = plt.subplots(figsize=(7.2, 4.8))
        x = np.arange(len(selected))
        for shift, key, label in ((-0.18, "flow_contribution_pct", "对流差分贡献"),
                                   (0.18, "conduction_reference_pct", "导热参照贡献")):
            bars = ax.bar(x+shift, [np.nan if r[key] is None else r[key] for r in selected], 0.36, label=label)
            ax.bar_label(bars, fmt="%.2f", padding=3)
        ax.set_xticks(x, [f"{r['year']:g}年" for r in selected])
        ax.set_ylabel("日采热功率贡献率 (%)")
        ax.set_title("指定年份对应当天的日采热功率贡献")
        ax.tick_params(direction="in")
        ax.legend(frameon=False)
        save(fig, "baseline_contribution_bars.png")
    baseline_name = "N1" if group == "multibranch" else "baseline"
    evaluation = []
    if (baseline_name, "flow_on") in data:
        reference = data[baseline_name, "flow_on"]["rows"]
        for case in cases:
            for a, b in zip(data[case["name"], "flow_on"]["rows"], reference):
                if a["day"] in (365, 1825, 3650, args.days):
                    qa, qb = a["cumulative_heat_kwh_per_m"], b["cumulative_heat_kwh_per_m"]
                    evaluation.append(dict(case=case["name"], day=a["day"], heat_kwh_m=qa,
                                           heat_gain_pct=100*(qa/qb-1) if qb else None,
                                           power_w_m=a["daily_power_w_per_m"],
                                           effective_gradient=a["effective_head_gradient"]))
    write_csv(tables/"enhancement_evaluation.csv", evaluation)
    (tables/"definition.txt").write_text(
        "对流差分贡献率=(P开启-P关闭)/P开启×100%，导热参照贡献率=P关闭/P开启×100%。\n"
        "P为同一天的日采热功率(W/m)，不使用累计采热量；第1/5/10年柱图取第365/1825/3650天的日功率。\n"
        "基准贡献表包含开启/关闭日功率及其差值；增强累计采热评价仍使用累计采热量。零分母留空，允许负贡献。\n"
        "这是无流动对照的差分归因，包含流动改变温度梯度后的间接导热效应；并非同一场内热通量的严格拆分。\n"
        "关闭流动仅使用disable_flow，保留孔隙水和物性。z0为高程被动标签；纯水平流动可能不改变z0。\n"
        "是否保持持续径流需检查daily.csv的有效梯度和左右过水量，不能只看z0。\n", encoding="utf-8")
