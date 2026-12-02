"""Sinh các hình vector trong report/figures/ bằng cnsplots 0.8.0.

Chạy từ thư mục gốc: python scripts/make_figures.py
Đồ thị tuyển và lịch Gantt vẽ bằng Matplotlib trên panel cnsplots (cnsplots không có).
"""
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import cnsplots as cns  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Patch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from make_tables import HARD_METHODS, cmax_of, family, hard_runs, read_bks, read_rows  # noqa: E402
from src.common.data import load  # noqa: E402

OUT = ROOT / "report" / "figures"
RESULTS = ROOT / "results"
LIMIT = 600
WIDTH = 160  # mm, bề rộng tối đa của một hình

# mỗi phương pháp một màu cố định, từ bảng màu cnsplots
METHODS = [("SAT (E1)", "SAT", "cadical"), ("CP-SAT", "CP", "cpsat"), ("CPLEX CP", "CP", "cplex"),
           ("Gurobi", "MIP", "gurobi"), ("CPLEX MIP", "MIP", "cplex")]
METHOD_COLORS = {"SAT (E1)": cns.BLUE, "CP-SAT": cns.PURPLE, "CPLEX CP": cns.GREEN,
                 "Gurobi": cns.ORANGE, "CPLEX MIP": cns.BROWN}
METHOD_MARKERS = {"SAT (E1)": "o", "CP-SAT": "s", "CPLEX CP": "^", "Gurobi": "D", "CPLEX MIP": "v"}
STATUS_COLORS = ["#3c5488", "#8491b4", "#dcdcdc"]  # OPT, FEAS, NOSOL
E2_COLOR, E4_COLOR = cns.RED, "#00a087"
JOB_COLORS = [cns.BLUE, cns.ORANGE, cns.GREEN]
MACHINE_EDGE = ["#985ea8", "#9c5732", "#707070"]
LIGHT = "#dcdcdc"


def vn(x, digits=2):
    # 3.13 -> "3,13"
    return f"{x:.{digits}f}".replace(".", ",")


def save(name):
    cns.savefig(OUT / name, fig=plt.gcf(), bbox_inches="tight", pad_inches=0.03)
    plt.close("all")


def instances_of(name):
    return {r["instance"] for r in read_rows(name)}


def method_runs(instances):
    # (phương pháp, dòng CSV) của 5 phương pháp chính, 600 s
    sat = [r for r in read_rows("sat_A", "sat_B") if r["encoding"] == "E1"
           and r["strategy"] == "incremental" and r["solver"] == "cadical"]
    cpmip = read_rows("cpmip")
    runs = []
    for label, method, solver in METHODS:
        rows = sat if method == "SAT" else [r for r in cpmip if r["method"] == method and r["solver"] == solver]
        runs += [(label, r) for r in rows if r["instance"] in instances]
    return runs


# ---------- ví dụ JSSP 3 job x 3 máy ----------

# job j là dãy (máy, thời gian xử lý)
TOY = [[(0, 3), (1, 2), (2, 2)], [(0, 2), (2, 1), (1, 4)], [(1, 4), (2, 3), (0, 1)]]


def toy_schedule(orders):
    # lịch bán tích cực: bắt đầu ngay khi bước trước trong job và trên máy xong
    preds = {(j, k): [(j, k - 1)] if k else [] for j, job in enumerate(TOY) for k in range(len(job))}
    for seq in orders.values():
        for a, b in zip(seq, seq[1:]):
            preds[b].append(a)
    start = {}
    while len(start) < len(preds):
        ready = [o for o in preds if o not in start and all(p in start for p in preds[o])]
        if not ready:
            return None  # thứ tự trên các máy tạo chu trình
        for o in ready:
            start[o] = max((start[p] + TOY[p[0]][p[1]][1] for p in preds[o]), default=0)
    cmax = max(start[(j, len(job) - 1)] + job[-1][1] for j, job in enumerate(TOY))
    return start, cmax


def toy_solutions():
    machine_ops = {}
    for j, job in enumerate(TOY):
        for k, (m, _) in enumerate(job):
            machine_ops.setdefault(m, []).append((j, k))
    machines = sorted(machine_ops)
    # lịch khả thi: trên mọi máy xếp các job theo thứ tự J0, J1, J2
    fifo = toy_schedule(machine_ops)
    best = None
    for perms in itertools.product(*(itertools.permutations(machine_ops[m]) for m in machines)):
        result = toy_schedule({m: list(p) for m, p in zip(machines, perms)})
        if result and (best is None or result[1] < best[1]):
            best = result
    return machine_ops, fifo, best


def draw_graph(ax, machine_ops):
    pos = {(j, k): (k + 1, j) for j, job in enumerate(TOY) for k in range(len(job))}
    pos["s"], pos["t"] = (0, 1), (len(TOY[0]) + 1, 1)
    shrink = dict(shrinkA=7.5, shrinkB=7.5)
    for j, job in enumerate(TOY):
        chain = ["s", *[(j, k) for k in range(len(job))], "t"]
        for a, b in zip(chain, chain[1:]):
            ax.add_patch(FancyArrowPatch(pos[a], pos[b], arrowstyle="-|>", mutation_scale=7,
                                         lw=0.7, color="black", **shrink))
    for m, ops in machine_ops.items():
        for a, b in itertools.combinations(ops, 2):
            # cạnh lệch 1x2 ô đi thẳng thì cách mọi nút; uốn cong sẽ cắt vào nút ở giữa
            dx, dy = abs(pos[a][0] - pos[b][0]), abs(pos[a][1] - pos[b][1])
            rad = 0.0 if sorted((dx, dy)) == [1, 2] else 0.3
            ax.add_patch(FancyArrowPatch(pos[a], pos[b], arrowstyle="-", connectionstyle=f"arc3,rad={rad}",
                                         lw=0.8, ls=(0, (3, 1.6)), color=MACHINE_EDGE[m], **shrink))
    for (j, k), (x, y) in ((o, p) for o, p in pos.items() if isinstance(o, tuple)):
        m, p = TOY[j][k]
        # nền: job, viền: máy, số: thời gian xử lý
        ax.scatter(x, y, s=180, color=JOB_COLORS[j], edgecolor=MACHINE_EDGE[m], linewidths=1.8, zorder=3)
        ax.text(x, y, str(p), ha="center", va="center", color="white", fontsize=7, weight="bold", zorder=4)
    for node in ["s", "t"]:
        ax.scatter(*pos[node], s=150, facecolor="white", edgecolor="black", linewidths=0.7, zorder=3)
        ax.text(*pos[node], node, ha="center", va="center", fontsize=7, style="italic", zorder=4)
    ax.set(xlim=(-0.4, len(TOY[0]) + 1.4), ylim=(len(TOY) - 0.5, -0.5))
    ax.axis("off")
    jobs = [Line2D([], [], marker="o", ls="", color=c, label=f"J{j}") for j, c in enumerate(JOB_COLORS)]
    machines = [Line2D([], [], color=c, lw=1.0, ls=(0, (3, 1.6)), label=f"cùng M{m}")
                for m, c in enumerate(MACHINE_EDGE)]
    # legend điền theo cột: xen kẽ để hàng trên là J0 J1 J2, hàng dưới là cùng M0 M1 M2
    handles = [h for pair in zip(jobs, machines) for h in pair]
    handles.append(Line2D([], [], color="black", lw=0.7, label="trong job"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.04), ncol=4,
              columnspacing=0.6, handlelength=1.3, handletextpad=0.4)


def draw_gantt(ax, start, cmax, horizon, title):
    for (j, k), s in start.items():
        m, p = TOY[j][k]
        ax.barh(m, p, left=s, height=0.6, color=JOB_COLORS[j], edgecolor="white", linewidth=0.6)
        ax.text(s + p / 2, m, str(p), ha="center", va="center", color="white", fontsize=6, weight="bold")
    ax.axvline(cmax, color="black", ls="--", lw=0.7, zorder=0.5)
    ax.set_title(title)
    ax.set(yticks=range(3), yticklabels=["M0", "M1", "M2"], ylim=(2.55, -0.55), xlim=(0, horizon),
           xticks=range(0, horizon + 1, 5), xlabel="Thời gian")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)


def fig_example():
    machine_ops, (fifo_start, fifo_cmax), (best_start, best_cmax) = toy_solutions()
    mp = cns.multipanel(max_width=WIDTH, unit="mm")
    draw_graph(mp.panel("A", width=50, height=30), machine_ops)
    horizon = fifo_cmax + 1
    draw_gantt(mp.panel("B", width=36, height=24), fifo_start, fifo_cmax, horizon,
               f"Lịch khả thi, $C_{{\\max}}$ = {fifo_cmax}")
    draw_gantt(mp.panel("C", width=36, height=24), best_start, best_cmax, horizon,
               f"Lịch tối ưu, $C_{{\\max}}$ = {best_cmax}")
    save("fig_example.pdf")


# ---------- E2 so với E4 trên hai bước cùng máy ----------

def fig_encoding():
    duration_a, duration_b = 3, 2
    rows = [
        ("E2: A bắt đầu đúng lúc 3", 3, [t + duration_b <= 3 or t >= 3 + duration_a for t in range(11)]),
        ("E4: A trước B, A bắt đầu từ 3", 3, [t >= 3 + duration_a for t in range(11)]),
        ("E4: A trước B, A bắt đầu từ 5", 5, [t >= 5 + duration_a for t in range(11)]),
    ]
    data = pd.DataFrame([{"t": t, "y": y, "B": "B có thể bắt đầu" if ok else "B bị loại"}
                         for y, (_, _, allowed) in enumerate(rows) for t, ok in enumerate(allowed)])
    cns.figure(WIDTH, 42, unit="mm")
    ax = cns.scatterplot(data=data, x="t", y="y", s=22, hue="B", hue_order=["B có thể bắt đầu", "B bị loại"],
                         style="B", markers={"B có thể bắt đầu": "o", "B bị loại": "X"},
                         palette=[cns.BLUE, "#a3a3a3"])
    for y, (_, a_start, _) in enumerate(rows):
        exact = y == 0
        ax.barh(y - 0.32, duration_a, left=a_start, height=0.16, color=cns.ORANGE if exact else "white",
                edgecolor=cns.ORANGE, hatch=None if exact else "/////", linewidth=0.8)
        if not exact:
            ax.annotate("", (a_start + duration_a + 1.3, y - 0.32), (a_start + duration_a + 0.1, y - 0.32),
                        arrowprops=dict(arrowstyle="-|>", color=cns.ORANGE, lw=0.8, mutation_scale=6))
    ax.set(yticks=range(3), yticklabels=[label for label, _, _ in rows], xticks=range(11),
           xlim=(-0.5, 10.5), ylim=(2.45, -0.75), xlabel="Thời điểm bắt đầu của B", ylabel="")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=6)
    handles = [Patch(facecolor=cns.ORANGE, label="A chạy (E2)"),
               Patch(facecolor="white", edgecolor=cns.ORANGE, hatch="/////", label="A chạy sớm nhất (E4)"),
               Line2D([], [], marker="o", ls="", color=cns.BLUE, label="B có thể bắt đầu"),
               Line2D([], [], marker="X", ls="", color="#a3a3a3", label="B bị loại")]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, columnspacing=1.2)
    save("fig_encoding.pdf")


# ---------- số bài chứng minh tối ưu theo thời gian ----------

def fig_cactus():
    mp = cns.multipanel(max_width=WIDTH, unit="mm")
    for panel, (label, csv_name) in zip("AB", [("Tập A", "sat_A"), ("Tập B", "sat_B")]):
        instances = instances_of(csv_name)
        records = []
        for method, r in method_runs(instances):
            if r["status"] == "OPT":
                records.append({"method": method, "time": float(r["time_s"])})
        data = pd.DataFrame(records).sort_values(["method", "time"])
        data["k"] = data.groupby("method").cumcount() + 1
        ax = mp.panel(panel, width=62, height=42)
        cns.lineplot(data=data, x="k", y="time", hue="method", hue_order=list(METHOD_COLORS),
                     style="method", markers=METHOD_MARKERS, dashes=False, palette=METHOD_COLORS,
                     estimator=None, markersize=3, linewidth=0.9, markeredgewidth=0,
                     legend=panel == "B", ax=ax)
        ax.axhline(LIMIT, color="black", ls="--", lw=0.6)
        # góc phải phía trên đường giới hạn còn trống ở cả hai panel
        ax.text(0.98, LIMIT * 1.25, f"giới hạn {LIMIT} s", fontsize=6, ha="right",
                transform=ax.get_yaxis_transform())
        ax.set_yscale("log")
        ax.set(ylim=(0.03, 2000), xlim=(0, len(instances) * (1.04 if panel == "A" else 0.46)),
               xlabel="Số bài đã chứng minh tối ưu", ylabel="Thời gian (s)")
        ax.set_title(f"{label} ({len(instances)} bài)")
        if panel == "B":
            ax.legend(loc="lower right", title=None, markerscale=1.8)
    save("fig_cactus.pdf")


# ---------- SAT, CP và MIP trên từng bài tập B ----------

def fig_methods():
    bks = read_bks()
    runs = method_runs(instances_of("sat_B"))
    status = pd.DataFrame([{"method": m, "status": r["status"]} for m, r in runs])
    gaps = pd.DataFrame([{"method": m, "gap": 100.0 * (cmax_of(r) - bks[r["instance"]]) / bks[r["instance"]]}
                         for m, r in runs if cmax_of(r) is not None])
    order = list(METHOD_COLORS)
    mp = cns.multipanel(max_width=WIDTH, unit="mm")

    ax = mp.panel("A", width=50, height=42, color_cycle=STATUS_COLORS, margin_right=60)
    cns.stackplot(data=status, x="method", stack="status", order=order, stack_order=["OPT", "FEAS", "NOSOL"],
                  normalize=False, ax=ax)
    ax.set(xlabel="", ylabel="Số bài (trên 99)")
    ax.set_title("Trạng thái sau 600 s")
    ax.tick_params(axis="x", labelrotation=35)
    opt = status[status["status"] == "OPT"].groupby("method").size()
    for x, method in enumerate(order):
        ax.text(x, opt[method] / 2, str(opt[method]), ha="center", va="center", color="white",
                fontsize=6.5, weight="bold")
    cns.take_legend_out(title="Trạng thái", ax=ax)

    ax = mp.panel("B", width=58, height=42)
    cns.boxplot(data=gaps, x="method", y="gap", order=order, hue="method", hue_order=order,
                palette=METHOD_COLORS, legend=False, ax=ax)
    cns.stripplot(data=gaps, x="method", y="gap", order=order, size=1.6, showmedian=False,
                  color="black", alpha=0.45, ax=ax)
    ax.set(xlabel="", ylabel="Độ lệch so với BKS (%)")
    ax.set_title("Chất lượng lịch tốt nhất")
    ax.tick_params(axis="x", labelrotation=35)
    save("fig_methods.pdf")


# ---------- mười bài khó, 600 s so với 3600 s ----------

def fig_3600():
    bks = read_bks()
    hard, runs = hard_runs()
    records = []
    for inst in hard:
        for label, _, _ in HARD_METHODS:
            for limit, r in runs[(inst, label)].items():
                records.append({"method": label, "limit": f"{limit} s", "pair": f"{label}/{inst}",
                                "gap": 100.0 * (cmax_of(r) - bks[inst]) / bks[inst],
                                "opt": r["status"] == "OPT"})
    order = [label for label, _, _ in HARD_METHODS]
    data = pd.DataFrame(records)
    # Categorical để giữ thứ tự phương pháp
    data["method"] = pd.Categorical(data["method"], categories=order, ordered=True)
    cns.figure(WIDTH, 55, unit="mm")
    ax = plt.gca()
    cns.slopeplot(data=data, x="method", y="gap", hue="limit", pair="pair",
                  hue_order=["600 s", "3600 s"], ax=ax)
    # slopeplot tô điểm 3600 s và đoạn không cải thiện cùng màu đỏ, kể cả bài đã ở 0 %.
    # Tô lại: màu điểm chỉ giới hạn thời gian, màu đỏ chỉ cho bài kẹt trên BKS.
    colors = {"600 s": "#a3a3a3", "3600 s": cns.BLUE}
    for line in ax.lines:
        before, after = line.get_ydata()
        stuck = after >= before > 0
        line.set(color=cns.RED if stuck else LIGHT, alpha=1, lw=1.0 if stuck else 0.8, zorder=2 if stuck else 1)
    for points in ax.collections:
        points.set(facecolor=colors[points.get_label()], linewidth=0, zorder=3)
    handles = [Line2D([], [], marker="o", ls="", markersize=3.5, markeredgewidth=0, color=c, label=k)
               for k, c in colors.items()]
    handles.append(Line2D([], [], color=cns.RED, lw=1.0, label="không cải thiện, còn trên BKS"))
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, columnspacing=1.5)
    ax.set(xlabel="", ylabel="Độ lệch so với BKS (%)")
    # số bài OPT ở mỗi giới hạn, ghi dưới tên phương pháp
    labels = []
    for label in order:
        n = [int(data[(data.method == label) & (data.limit == f"{L} s")].opt.sum()) for L in (600, 3600)]
        labels.append(f"{label}\nOPT: {n[0]} → {n[1]}")
    ax.set_xticks(range(1, len(order) + 1), labels)
    save("fig_3600.pdf")


# ---------- E2 và E4 theo họ bài ----------

def fig_e2_e4():
    rows = read_rows("sat_B", "e4_B1", "e4_B2")
    by_instance = {}
    for r in rows:
        by_instance.setdefault(r["instance"], {})[r["encoding"]] = cmax_of(r)
    groups = {}
    for inst, values in by_instance.items():
        groups.setdefault(family(inst), []).append(values)

    records, reductions = [], {}
    for name, values in groups.items():
        label = f"{name.replace('--', '–')} (n={len(values)})"
        gap = {enc: mean(100 * (v[enc] - v["E1"]) / v["E1"] for v in values) for enc in ("E2", "E4")}
        reductions[label] = gap["E2"] - gap["E4"]
        records += [{"family": label, "gap": gap[enc], "encoding": enc} for enc in ("E2", "E4")]
    order = sorted(reductions, key=reductions.get, reverse=True)

    cns.figure(130, 58, unit="mm", color_cycle=[E2_COLOR, E4_COLOR])
    ax = plt.gca()
    cns.dumbbellplot(data=pd.DataFrame(records), x="gap", y="family", hue="encoding", order=order,
                     hue_order=["E2", "E4"], markersize=16, linewidth=1.2, ax=ax)
    # vạch mốc E1 dừng ngay dưới nhãn để không đè lên chữ
    ax.vlines(0, -0.75, len(order) - 0.5, color="black", lw=0.6)
    ax.text(0, -0.8, "E1", ha="center", va="bottom", fontsize=6.5, weight="bold")
    for y, label in enumerate(order):
        ax.text(1.03, y, vn(reductions[label]), transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=6.5)
    ax.text(1.03, -0.9, "mức giảm\n(điểm %)", transform=ax.get_yaxis_transform(),
            ha="left", va="bottom", fontsize=6)
    ax.set(xlabel="Độ lệch makespan trung bình so với E1 (%)", ylabel="", ylim=(len(order) - 0.5, -1.0))
    save("fig_e2_e4.pdf")


# ---------- số lần gọi solver ----------

def fig_calls():
    rows = read_rows("sat_B", "e4_B1", "e4_B2")
    feasible = [r for r in rows if r["status"] == "FEAS"]
    buckets = ["0–2", "3–9", "≥10"]
    counts = Counter()
    for r in feasible:
        diff = abs(int(r["n_calls"]) - (int(r["ub0"]) - cmax_of(r)))
        counts[buckets[0] if diff <= 2 else buckets[1] if diff <= 9 else buckets[2]] += 1

    mp = cns.multipanel(max_width=WIDTH, unit="mm")
    ax = mp.panel("A", width=38, height=40)
    cns.barplot(data=pd.DataFrame({"bucket": buckets, "count": [counts[b] for b in buckets]}),
                x="bucket", y="count", order=buckets, color=cns.BLUE, ax=ax)
    for x, b in enumerate(buckets):
        ax.text(x, counts[b] + 4, str(counts[b]), ha="center", va="bottom", fontsize=6.5)
    ax.set(xlabel="|số lần gọi − số đơn vị đã giảm|", ylabel="Số lần chạy FEAS",
           ylim=(0, len(feasible) * 1.08))
    ax.set_title(f"Tập B, {len(feasible)} lần chạy FEAS")

    runs = []
    for budget, batch in [(600, rows), (3600, read_rows("sat_3600"))]:
        runs.append((budget, next(r for r in batch if r["instance"] == "ta31" and r["encoding"] == "E1"
                                  and r["strategy"] == "incremental" and r["solver"] == "cadical")))
    initial = int(runs[0][1]["ub0"])
    optimum = int(runs[0][1]["lb0"])  # ở ta31, LB0 bằng đúng tối ưu
    units = []
    labels = []
    for budget, r in runs:
        label = f"{budget} s\n{r['n_calls']} lần gọi"
        labels.append(label)
        drop = initial - cmax_of(r)
        units += [{"run": label, "part": "đã giảm"}] * drop
        units += [{"run": label, "part": "còn cách tối ưu"}] * (initial - optimum - drop)
    ax = mp.panel("B", width=34, height=40, color_cycle=[cns.BLUE, LIGHT], margin_left=40, margin_right=60)
    cns.stackplot(data=pd.DataFrame(units), x="run", stack="part", order=labels,
                  stack_order=["đã giảm", "còn cách tối ưu"], normalize=False, width=0.6, ax=ax)
    for x, (budget, r) in enumerate(runs):
        drop = initial - cmax_of(r)
        ax.text(x, drop / 2, str(drop), ha="center", va="center", color="white", fontsize=6.5, weight="bold")
        ax.text(x, drop + (initial - optimum - drop) / 2, str(initial - optimum - drop),
                ha="center", va="center", fontsize=6.5)
    ax.set(xlabel="", ylabel="Đơn vị makespan")
    ax.set_title(f"ta31, E1 ({initial} → {optimum})")
    cns.take_legend_out(title="Makespan", ax=ax)
    save("fig_calls.pdf")


# ---------- lịch la07 ----------

def find_schedule(log_dir, instance, encoding):
    # lấy lịch của SAT incremental CaDiCaL trong log
    for path in sorted((RESULTS / log_dir).glob("*.json")):
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        if (r.get("instance") == instance and r.get("encoding") == encoding
                and r.get("strategy") == "incremental" and r.get("solver") == "cadical"
                and r.get("schedule")):
            return r["schedule"], r["cmax"]
    raise SystemExit(f"không thấy lịch {instance} {encoding} trong {log_dir}")


def fig_la07():
    inst = load("la07")
    schedule, cmax = find_schedule("sat_A_logs", "la07", "E1")
    ops = inst.machine_ops(0)
    last_j, last_k = max(ops, key=lambda jk: schedule[jk[0]][jk[1]])
    last_start = schedule[last_j][last_k]
    handoff = last_start + inst.jobs[last_j][last_k].duration
    next_machine = inst.jobs[last_j][last_k + 1].machine

    def color(j, k, op):
        if op.machine == 0:
            return cns.BLUE
        return cns.ORANGE if j == last_j and k > last_k else LIGHT

    mp = cns.multipanel(max_width=WIDTH, unit="mm")
    full = mp.panel("A", width=96, height=34)
    for j, k, op in inst.ops():
        full.barh(op.machine, op.duration, left=schedule[j][k], height=0.66, color=color(j, k, op),
                  edgecolor="white", linewidth=0.3)
    full.axvline(cmax, color="black", ls="--", lw=0.7, zorder=0.5)
    full.set(yticks=range(inst.n_machines), yticklabels=[f"M{m}" for m in range(inst.n_machines)],
             ylim=(inst.n_machines - 0.5, -0.5), xlim=(0, cmax + 20), xticks=range(0, cmax, 200),
             xlabel="Thời gian")
    full.set_title(f"Lịch E1 incremental, $C_{{\\max}}$ = {cmax}")

    zoom = mp.panel("B", width=42, height=34)
    for j, k, op in inst.ops():
        if j == last_j and k >= last_k:
            zoom.barh(op.machine, op.duration, left=schedule[j][k], height=0.5, color=color(j, k, op))
            zoom.text(schedule[j][k] + op.duration / 2, op.machine, str(op.duration), color="white",
                      ha="center", va="center", weight="bold", fontsize=7)
    zoom.plot([handoff, handoff], [0.25, next_machine - 0.25], color="black", ls=":", lw=0.8)
    zoom.set(yticks=[0, next_machine], yticklabels=["M0", f"M{next_machine}"],
             xlim=(last_start - 4, cmax + 2), ylim=(next_machine + 0.6, -0.6),
             xticks=[last_start, handoff, cmax], xlabel="Thời gian (phóng to)")
    zoom.set_title(f"Hai bước cuối của job {last_j}")
    for ax in [full, zoom]:
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    # cả ba màu đều có ở panel A nên legend đặt dưới panel A
    handles = [Patch(color=cns.BLUE, label="bước trên M0"),
               Patch(color=cns.ORANGE, label=f"bước cuối của job {last_j}"),
               Patch(color=LIGHT, label="các bước khác")]
    full.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.27), ncol=3, columnspacing=1.5)
    save("fig_la07.pdf")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_example()
    fig_encoding()
    fig_cactus()
    fig_methods()
    fig_3600()
    fig_e2_e4()
    fig_calls()
    fig_la07()
