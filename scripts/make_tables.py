"""Sinh các bảng LaTeX cho báo cáo từ file kết quả trong results/.

Chạy:  python scripts/make_tables.py
Bảng được ghi vào report/tables/, trong BTL2_JSSP_SAT.tex dùng \\input{tables/<tên>}.
"""
import csv
import functools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# console Windows không mặc định UTF-8
sys.stdout.reconfigure(encoding="utf-8")
from src.common.data import load  # noqa: E402

RESULTS = ROOT / "results"
OUT = ROOT / "report" / "tables"

STRATEGIES = ["incremental", "lb_up", "ub_down", "bisect"]
SOLVERS = ["cadical", "glucose", "cryptominisat"]
AMO_TYPES = ["pairwise", "seqcounter", "bitwise", "ladder", "commander", "product"]

# tên trong CSV -> tên in trong bảng, cho khớp với chính văn
SOLVER_NAMES = {"cadical": "CaDiCaL", "glucose": "Glucose", "cryptominisat": "CryptoMiniSat"}
AMO_NAMES = {"seqcounter": "sequential counter"}
CPMIP_NAMES = {("CP", "cpsat"): "CP-SAT", ("CP", "cplex"): "CPLEX CP",
               ("MIP", "gurobi"): "Gurobi", ("MIP", "cplex"): "CPLEX MIP"}


# ---------- đọc dữ liệu ----------

def read_rows(*names):
    rows = []
    for name in names:
        with open(RESULTS / f"{name}.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rows.append(r)
    return rows


def cmax_of(r):
    # NOSOL không có cmax
    if r["cmax"] in ("", "None"):
        return None
    return int(r["cmax"])


# ---------- định dạng số kiểu Việt Nam ----------

def num(x, digits=1):
    # 4.82 -> "4,82"
    return f"{x:.{digits}f}".replace(".", "{,}")


def big(x):
    # 1234567 -> "1\,234\,567"
    return f"{x:,.0f}".replace(",", "\\,")


def tex(name):
    return name.replace("_", "\\_")


def write_table(filename, caption, label, header, body, align, tabcolsep=None):
    lines = []
    # cas-sc chỉ nhận vị trí qua pos=, [htbp] bị bỏ qua
    lines.append("\\begin{table}[pos=!htbp]")
    lines.append("\\centering")
    if tabcolsep:
        # bảng nhiều cột: thu khoảng cách cột
        lines.append(f"\\setlength{{\\tabcolsep}}{{{tabcolsep}}}")
    lines.append(f"\\caption{{{caption}}}")
    lines.append(f"\\label{{{label}}}")
    lines.append(f"\\begin{{tabular}}{{{align}}}")
    lines.append("\\toprule")
    lines.append(" & ".join(header) + " \\\\")
    lines.append("\\midrule")
    for row in body:
        if row == "midrule":
            lines.append("\\midrule")
        else:
            lines.append(" & ".join(row) + " \\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\end{table}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("đã ghi", OUT / filename)


# ---------- chiến lược và solver (tập A) ----------

def table_strategies():
    rows = read_rows("sat_A")

    # số OPT theo chiến lược
    n_opt = {}
    n_run = {}
    for s in STRATEGIES:
        n_opt[s] = 0
        n_run[s] = 0
    for r in rows:
        n_run[r["strategy"]] += 1
        if r["status"] == "OPT":
            n_opt[r["strategy"]] += 1

    # thời gian: chỉ tính các bộ mà cả 4 chiến lược đều OPT
    status = {}
    seconds = {}
    keys = set()
    for r in rows:
        key = (r["instance"], r["encoding"], r["solver"])
        keys.add(key)
        status[key + (r["strategy"],)] = r["status"]
        seconds[key + (r["strategy"],)] = float(r["time_s"])
    common = []
    for key in sorted(keys):
        all_opt = True
        for s in STRATEGIES:
            if status.get(key + (s,)) != "OPT":
                all_opt = False
        if all_opt:
            common.append(key)
    total = {}
    for s in STRATEGIES:
        total[s] = 0.0
        for key in common:
            total[s] += seconds[key + (s,)]

    body = []
    for s in STRATEGIES:
        body.append([tex(s), f"{n_opt[s]}/{n_run[s]}", big(total[s]), num(total[s] / len(common))])
    write_table(
        "tab_strategies.tex",
        "Bốn chiến lược tối ưu trên tập A (23 bài, 2 encoding, 3 solver, 600 s). "
        f"Thời gian tính trên {len(common)} bộ (bài, encoding, solver) mà cả bốn chiến lược đều chứng minh tối ưu.",
        "tab:strategies",
        ["Chiến lược", "Số OPT", "Tổng thời gian (s)", "Trung bình (s)"],
        body,
        "lrrr",
    )

    # thời gian: chỉ tính các bộ mà cả 3 solver đều OPT
    status = {}
    seconds = {}
    keys = set()
    for r in rows:
        key = (r["instance"], r["encoding"], r["strategy"])
        keys.add(key)
        status[key + (r["solver"],)] = r["status"]
        seconds[key + (r["solver"],)] = float(r["time_s"])
    common = []
    for key in sorted(keys):
        if all(status.get(key + (v,)) == "OPT" for v in SOLVERS):
            common.append(key)
    fastest = {v: 0 for v in SOLVERS}
    for key in common:
        fastest[min(SOLVERS, key=lambda v: seconds[key + (v,)])] += 1

    body = []
    for v in SOLVERS:
        opt = 0
        run = 0
        for r in rows:
            if r["solver"] == v:
                run += 1
                if r["status"] == "OPT":
                    opt += 1
        total = sum(seconds[key + (v,)] for key in common)
        body.append([SOLVER_NAMES[v], f"{opt}/{run}", big(total), num(total / len(common)),
                     f"{fastest[v]}/{len(common)}"])
    write_table(
        "tab_solvers.tex",
        "Ba SAT solver trên tập A (gộp 2 encoding và 4 chiến lược, 600 s). "
        f"Thời gian tính trên {len(common)} bộ (bài, encoding, chiến lược) mà cả ba solver đều chứng minh tối ưu; "
        "cột cuối là số bộ mà solver đó nhanh nhất.",
        "tab:solvers",
        ["Solver", "Số OPT", "Tổng thời gian (s)", "Trung bình (s)", "Nhanh nhất"],
        body,
        "lrrrr",
    )


# ---------- sáu kiểu AMO (E3, tập A) ----------

def table_amo():
    rows = read_rows("sat_A_e3")
    by_amo = {}
    for a in AMO_TYPES:
        by_amo[a] = {}
    for r in rows:
        a = r["encoding"][3:]  # "E3-seqcounter" -> "seqcounter"
        by_amo[a][r["instance"]] = r

    # thời gian: chỉ tính các bài cả 6 kiểu đều OPT
    common = []
    for inst in sorted(by_amo[AMO_TYPES[0]]):
        all_opt = True
        for a in AMO_TYPES:
            if by_amo[a][inst]["status"] != "OPT":
                all_opt = False
        if all_opt:
            common.append(inst)

    body = []
    for a in AMO_TYPES:
        runs = by_amo[a]
        opt = 0
        sum_vars = 0
        sum_clauses = 0
        for inst in runs:
            if runs[inst]["status"] == "OPT":
                opt += 1
            sum_vars += int(runs[inst]["n_vars"])
            sum_clauses += int(runs[inst]["n_clauses"])
        seconds = 0.0
        for inst in common:
            seconds += float(runs[inst]["time_s"])
        n = len(runs)
        body.append([AMO_NAMES.get(a, a), f"{opt}/{n}", big(sum_vars / n), big(sum_clauses / n), num(seconds)])
    write_table(
        "tab_amo.tex",
        "Sáu kiểu AMO trong E3 (incremental, CaDiCaL, tập A, 600 s). Số biến và mệnh đề là trung bình trên 23 bài; "
        f"thời gian là tổng trên {len(common)} bài mà cả sáu kiểu đều chứng minh tối ưu.",
        "tab:amo",
        ["AMO", "Số OPT", "Số biến TB", "Số mệnh đề TB", "Tổng thời gian (s)"],
        body,
        "lrrrr",
    )


# ---------- E1, E2, E4 ----------

def family(inst):
    if inst.startswith("ta"):
        n = int(inst[2:])
        if n <= 10:
            return "ta01--10"
        if n <= 30:
            return "ta11--30"
        return "ta31--50"
    name = inst.rstrip("0123456789")
    return {"la": "la21--40", "orb": "orb01--10", "abz": "abz5--9",
            "swv": "swv01--10", "yn": "yn1--4"}[name]


FAMILIES = ["orb01--10", "abz5--9", "la21--40", "ta01--10", "yn1--4", "swv01--10", "ta11--30", "ta31--50"]


def table_e124():
    rows = read_rows("sat_B", "e4_B1", "e4_B2")
    encs = ["E1", "E2", "E4"]
    res = {}
    for r in rows:
        res[(r["instance"], r["encoding"])] = r
    instances = sorted({r["instance"] for r in rows})

    gap_sum = {}
    n_best = {}
    n_opt = {}
    sum_vars = {}
    sum_clauses = {}
    for e in encs:
        gap_sum[e] = 0.0
        n_best[e] = 0
        n_opt[e] = 0
        sum_vars[e] = 0
        sum_clauses[e] = 0
    for inst in instances:
        best = None
        for e in encs:
            c = cmax_of(res[(inst, e)])
            if best is None or c < best:
                best = c
        for e in encs:
            r = res[(inst, e)]
            c = cmax_of(r)
            gap_sum[e] += 100.0 * (c - best) / best
            if c == best:
                n_best[e] += 1
            if r["status"] == "OPT":
                n_opt[e] += 1
            sum_vars[e] += int(r["n_vars"])
            sum_clauses[e] += int(r["n_clauses"])

    # E4 so với E2 từng bài
    win = 0
    lose = 0
    for inst in instances:
        c2 = cmax_of(res[(inst, "E2")])
        c4 = cmax_of(res[(inst, "E4")])
        if c4 < c2:
            win += 1
        elif c4 > c2:
            lose += 1

    n = len(instances)
    body = []
    for e in encs:
        body.append([e, f"{n_opt[e]}/{n}", str(n_best[e]), num(gap_sum[e] / n, 2),
                     big(sum_vars[e] / n), num(sum_clauses[e] / n / 1e6, 2)])
    write_table(
        "tab_e124.tex",
        f"E1, E2 và E4 trên tập B ({n} bài, incremental, CaDiCaL, 600 s). "
        "Độ lệch là ($C_{\\max}$\\,−\\,$C^{*}$)/$C^{*}$ với $C^{*}$ là giá trị nhỏ nhất trong ba encoding. "
        f"E4 tốt hơn E2 ở {win} bài, kém hơn ở {lose} bài.",
        "tab:e124",
        ["Encoding", "Số OPT", "Số lần tốt nhất", "Độ lệch TB (\\%)", "Số biến TB", "Số mệnh đề TB (triệu)"],
        body,
        "lrrrrr",
    )

    # theo họ bài: xem make_figures.py

    # tập A: thêm E3-pairwise (kiểu AMO nhanh nhất)
    encs_a = ["E1", "E2", "E3-pairwise", "E4"]
    res_a = {}
    for r in read_rows("sat_A", "sat_A_e3", "e4_A"):
        if r["strategy"] == "incremental" and r["solver"] == "cadical" and r["encoding"] in encs_a:
            res_a[(r["instance"], r["encoding"])] = r
    instances_a = sorted({key[0] for key in res_a})

    # thời gian: chỉ tính các bài cả 4 encoding đều OPT
    common = []
    for inst in instances_a:
        all_opt = True
        for e in encs_a:
            if res_a[(inst, e)]["status"] != "OPT":
                all_opt = False
        if all_opt:
            common.append(inst)

    body = []
    for e in encs_a:
        opt = 0
        for inst in instances_a:
            if res_a[(inst, e)]["status"] == "OPT":
                opt += 1
        seconds = 0.0
        sum_vars = 0
        sum_clauses = 0
        for inst in common:
            r = res_a[(inst, e)]
            seconds += float(r["time_s"])
            sum_vars += int(r["n_vars"])
            sum_clauses += int(r["n_clauses"])
        n = len(common)
        body.append([e, f"{opt}/{len(instances_a)}", big(sum_vars / n), big(sum_clauses / n), num(seconds)])
    write_table(
        "tab_e124_A.tex",
        "Các encoding trên tập A (incremental, CaDiCaL, 600 s). Số biến, số mệnh đề và thời gian "
        f"tính trên {len(common)} bài mà cả bốn encoding đều chứng minh tối ưu.",
        "tab:e124A",
        ["Encoding", "Số OPT", "Số biến TB", "Số mệnh đề TB", "Tổng thời gian (s)"],
        body,
        "lrrrr",
    )
    return res


# ---------- mức giảm mỗi lần gọi solver ----------

def table_step():
    rows = read_rows("sat_B", "e4_B1", "e4_B2")
    body = []
    for e in ["E1", "E2", "E4"]:
        n = 0
        calls = 0
        step = 0.0
        frozen = 0
        for r in rows:
            if r["encoding"] != e or r["status"] != "FEAS":
                continue
            n += 1
            c = int(r["n_calls"])
            calls += c
            step += (int(r["ub0"]) - int(r["cmax"])) / max(c, 1)
            if r["bound"] == r["lb0"]:
                frozen += 1
        body.append([e, str(n), num(calls / n, 0), num(step / n, 2), f"{frozen}/{n}"])
    write_table(
        "tab_step.tex",
        "Các lần chạy FEAS trên tập B (incremental, 600 s): số lần gọi solver, "
        "mức giảm $C_{\\max}$ trung bình mỗi lần gọi = ($UB_0$\\,−\\,$C_{\\max}$)/(số lần gọi), "
        "và số bài mà cận dưới không tăng so với $LB_0$.",
        "tab:step",
        ["Encoding", "Số bài FEAS", "Số lần gọi TB", "Giảm TB mỗi lần gọi", "Cận dưới không tăng"],
        body,
        "lrrrr",
    )


# ---------- la07 ----------

def machine_bound(inst):
    # cận một máy: min head + tổng thời gian + min tail
    best = 0
    for m in range(inst.n_machines):
        ops = []
        for j, k in inst.machine_ops(m):
            job = inst.jobs[j]
            head = 0
            for i in range(k):
                head += job[i].duration
            tail = 0
            for i in range(k + 1, len(job)):
                tail += job[i].duration
            ops.append((head, job[k].duration, tail))
        for r0, _, _ in ops:
            for _, _, q0 in ops:
                total = 0
                count = 0
                for r, p, q in ops:
                    if r >= r0 and q >= q0:
                        total += p
                        count += 1
                # nhóm rỗng thì không suy ra được gì
                if count > 0:
                    best = max(best, r0 + total + q0)
    return best


def table_la07():
    body = []

    # SAT 600 s: gộp theo encoding và chiến lược
    sat = []
    for r in read_rows("sat_A", "sat_A_e3", "e4_A"):
        if r["instance"] == "la07":
            sat.append(r)
    for encs, group, label in [(["E1", "E2"], ["incremental", "ub_down"], "E1/E2, incremental, ub\\_down"),
                               (["E3", "E4"], ["incremental"], "E3/E4, incremental"),
                               (["E1", "E2"], ["lb_up", "bisect"], "E1/E2, lb\\_up, bisect")]:
        picked = []
        for r in sat:
            # E3 ghi kèm kiểu AMO, như E3-pairwise
            if r["encoding"].split("-")[0] in encs and r["strategy"] in group:
                picked.append(r)
        statuses = sorted({r["status"] for r in picked})
        cmaxes = sorted({r["cmax"] for r in picked if r["cmax"] not in ("", "None")})
        bounds = sorted({r["bound"] for r in picked})
        body.append([f"SAT {label} ({len(picked)} cấu hình)", "600", "/".join(statuses),
                     "/".join(cmaxes) if cmaxes else "--", "/".join(bounds)])

    def add(name, label, limit):
        for r in read_rows(name):
            if r["instance"] == "la07":
                if r["method"] == "SAT":
                    who = f"SAT {r['encoding']} incremental"
                else:
                    who = CPMIP_NAMES[(r["method"], r["solver"])]
                c = r["cmax"] if r["cmax"] not in ("", "None") else "--"
                body.append([who, limit, r["status"], c, r["bound"]])

    # các cấu hình 600 s trước, nhóm 3600 s sau
    add("cpmip", "", "600")
    body.append("midrule")
    add("sat_3600", "", "3600")
    add("mip_3600_gurobi", "", "3600")

    inst = load("la07")
    write_table(
        "tab_la07.tex",
        "Kết quả trên la07 (tối ưu 890). $LB_0 = 869$ (tải máy lớn nhất), "
        f"cận một máy có head và tail $= {machine_bound(inst)}$.",
        "tab:la07",
        ["Phương pháp", "Giới hạn (s)", "Trạng thái", "$C_{\\max}$", "Cận dưới"],
        body,
        "lrlrr",
    )


# ---------- cận một máy so với LB0 ----------

def table_lb():
    from src.common.bounds import lower_bound

    bks = read_bks()
    body = []
    for label, files in [("A", ["sat_A"]), ("B", ["sat_B"])]:
        names = sorted({r["instance"] for r in read_rows(*files)})
        n_up = 0
        gap_old = 0.0
        gap_new = 0.0
        for name in names:
            inst = load(name)
            lb0 = lower_bound(inst)
            lb1 = max(lb0, machine_bound(inst))
            if lb1 > lb0:
                n_up += 1
            gap_old += 100.0 * (bks[name] - lb0) / bks[name]
            gap_new += 100.0 * (bks[name] - lb1) / bks[name]
        n = len(names)
        body.append([label, str(n), str(n_up), num(gap_old / n, 2), num(gap_new / n, 2)])
    write_table(
        "tab_lb.tex",
        "Cận dưới $LB_0$ (job dài nhất, máy tải nặng nhất) so với cận một máy có head và tail. "
        "Khoảng cách là (BKS\\,−\\,cận)/BKS trung bình.",
        "tab:lb",
        ["Tập", "Số bài", "Cận một máy $> LB_0$", "Khoảng cách $LB_0$ (\\%)", "Khoảng cách cận một máy (\\%)"],
        body,
        "lrrrr",
    )


# ---------- SAT so với CP và MIP ----------

RESULT_FILES = ["sat_A", "sat_A_e3", "sat_B", "e4_A", "e4_B1", "e4_B2",
                "cpmip", "cp_3600", "sat_3600", "mip_3600_gurobi"]


@functools.cache
def read_bks():
    # mốc = min(BKS bản chụp JSPLIB, lịch tốt nhất của nhóm); không sửa data/bks.csv
    bks = {}
    with open(ROOT / "data" / "bks.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["bks"]:
                bks[r["instance"]] = int(r["bks"])
    best = {}
    for r in read_rows(*RESULT_FILES):
        c = cmax_of(r)
        if r["status"] in ("OPT", "FEAS") and c is not None:
            best[r["instance"]] = min(c, best.get(r["instance"], c))
    for inst, c in best.items():
        if inst in bks and c < bks[inst]:
            print(f"mốc tham chiếu {inst}: JSPLIB {bks[inst]} -> lịch của nhóm {c}")
            bks[inst] = c
    return bks


def bks_note(bks):
    # các bài có mốc khác bản chụp
    changed = []
    with open(ROOT / "data" / "bks.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["bks"] and bks.get(r["instance"], int(r["bks"])) < int(r["bks"]):
                changed.append(f"{r['instance']}: {bks[r['instance']]} thay cho {r['bks']}")
    if not changed:
        return ""
    return " Riêng " + ", ".join(changed) + " vì nhóm tìm được lịch tốt hơn."


def table_methods():
    bks = read_bks()
    group_a = sorted({r["instance"] for r in read_rows("sat_A")})
    group_b = sorted({r["instance"] for r in read_rows("sat_B")})

    # mỗi phương pháp: tên bài -> (status, cmax)
    methods = []

    # SAT tốt nhất: gộp mọi cấu hình SAT đã chạy 600 s
    sat_best = {}
    for r in read_rows("sat_A", "sat_A_e3", "sat_B", "e4_A", "e4_B1", "e4_B2"):
        inst = r["instance"]
        old = sat_best.get(inst, ("NOSOL", None))
        status = old[0]
        if r["status"] == "OPT":
            status = "OPT"
        elif r["status"] == "FEAS" and status == "NOSOL":
            status = "FEAS"
        c = cmax_of(r)
        best = old[1]
        if c is not None and (best is None or c < best):
            best = c
        sat_best[inst] = (status, best)
    methods.append(("SAT, tốt nhất mọi cấu hình", sat_best))

    # SAT một cấu hình: E1, incremental, CaDiCaL
    sat_one = {}
    for r in read_rows("sat_A", "sat_B"):
        if r["encoding"] == "E1" and r["strategy"] == "incremental" and r["solver"] == "cadical":
            sat_one[r["instance"]] = (r["status"], cmax_of(r))
    methods.append(("SAT, E1 incremental CaDiCaL", sat_one))

    cpmip = read_rows("cpmip")
    for method, solver, label in [("CP", "cpsat", "CP-SAT"), ("CP", "cplex", "CPLEX CP"),
                                  ("MIP", "gurobi", "Gurobi"), ("MIP", "cplex", "CPLEX MIP")]:
        d = {}
        for r in cpmip:
            if r["method"] == method and r["solver"] == solver:
                d[r["instance"]] = (r["status"], cmax_of(r))
        methods.append((label, d))

    body = []
    for label, d in methods:
        row = [label]
        for group in [group_a, group_b]:
            opt = 0
            nosol = 0
            gap = 0.0
            n_gap = 0
            for inst in group:
                status, c = d[inst]
                if status == "OPT":
                    opt += 1
                if c is None:
                    nosol += 1
                else:
                    gap += 100.0 * (c - bks[inst]) / bks[inst]
                    n_gap += 1
            row.append(f"{opt}/{len(group)}")
            row.append(num(gap / n_gap, 2))
            row.append(str(nosol))
        body.append(row)
    write_table(
        "tab_methods.tex",
        "SAT so với CP và MIP (600 s, một luồng). Độ lệch là ($C_{\\max}$\\,−\\,BKS)/BKS trung bình trên các bài có lời giải; "
        "BKS lấy từ bản chụp JSPLIB (\\texttt{data/bks.csv})." + bks_note(bks) + " NOSOL là số bài không có lời giải. "
        "Dòng đầu gộp mọi cấu hình SAT nên chỉ dùng để tham khảo.",
        "tab:methods",
        ["Phương pháp", "OPT A", "Độ lệch A (\\%)", "NOSOL A", "OPT B", "Độ lệch B (\\%)", "NOSOL B"],
        body,
        "lrrrrrr",
        tabcolsep="5pt",
    )


# ---------- mười bài khó, 600 s so với 3600 s ----------

HARD_METHODS = [("SAT E1", "SAT", "E1"), ("SAT E2", "SAT", "E2"), ("CP-SAT", "CP", "cpsat"),
                ("CPLEX CP", "CP", "cplex"), ("Gurobi", "MIP", "gurobi")]


def hard_runs():
    # (bài, {(bài, phương pháp): {600: dòng, 3600: dòng}}); SAT là incremental CaDiCaL
    long_rows = read_rows("sat_3600", "cp_3600", "mip_3600_gurobi")
    hard = list(dict.fromkeys(r["instance"] for r in long_rows))
    runs = {}
    for limit, rows in [(600, read_rows("sat_A", "sat_B", "cpmip")), (3600, long_rows)]:
        for r in rows:
            if r["instance"] not in hard:
                continue
            for label, method, key in HARD_METHODS:
                if r["method"] != method:
                    continue
                if method == "SAT":
                    if r["encoding"] != key or r["strategy"] != "incremental" or r["solver"] != "cadical":
                        continue
                elif r["solver"] != key:
                    continue
                runs.setdefault((r["instance"], label), {})[limit] = r
    return hard, runs


def table_3600():
    bks = read_bks()
    hard, runs = hard_runs()

    def cell(r):
        c = cmax_of(r)
        if c is None:
            return "--"
        return f"{c}$^*$" if r["status"] == "OPT" else str(c)

    body = []
    for inst in hard:
        row = [inst, str(bks[inst])]
        for label, _, _ in HARD_METHODS:
            pair = runs[(inst, label)]
            row.append(f"{cell(pair[600])} $\\to$ {cell(pair[3600])}")
        body.append(row)
    total = ["Số bài OPT", ""]
    for label, _, _ in HARD_METHODS:
        n = [sum(runs[(i, label)][limit]["status"] == "OPT" for i in hard) for limit in (600, 3600)]
        total.append(f"{n[0]} $\\to$ {n[1]}")
    body += ["midrule", total]
    write_table(
        "tab_3600.tex",
        "Mười bài khó với giới hạn 600 s và 3600 s (một luồng). Mỗi ô ghi $C_{\\max}$ ở 600 s $\\to$ 3600 s; "
        "dấu * là đã chứng minh tối ưu. SAT dùng incremental CaDiCaL. BKS theo bản chụp JSPLIB.",
        "tab:3600",
        ["Bài", "BKS", *[label for label, _, _ in HARD_METHODS]],
        body,
        "lrccccc",
        tabcolsep="4pt",
    )


if __name__ == "__main__":
    table_methods()
    table_strategies()
    table_amo()
    table_e124()
    table_step()
    table_la07()
    table_lb()
    table_3600()
