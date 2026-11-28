# jssp-sat

BTL2 môn Các vấn đề hiện đại KHMT: giải bài toán xếp lịch Job Shop (JSSP) bằng SAT với bốn encoding E1–E4, so sánh với CP-SAT, CPLEX CP Optimizer, Gurobi và CPLEX MIP trên 122 bài benchmark.

Báo cáo: [report/BTL2_JSSP_SAT.pdf](report/BTL2_JSSP_SAT.pdf).

## Nhóm 6

Trường Đại học Công nghệ, Đại học Quốc gia Hà Nội.

| Thành viên | Công việc |
|---|---|
| Phạm Minh Nghĩa | Khung chạy chung và giao diện cho các SAT encoding; E2, E3, E4; AMO commander và product; bốn chiến lược tối ưu; tích hợp SAT solver, ngắt khi hết giờ; viết báo cáo |
| Nguyễn Tiến Quang | E1 theo tám luật Crawford; mô hình CP-SAT và CPLEX CP Optimizer; `plot_result.py` trên nhánh `quang`; slide thuyết trình |
| Lại Tùng Lâm | Benchmark, bộ đọc dữ liệu, cận và bộ kiểm tra lịch; khung báo cáo LaTeX ban đầu; mô hình big-M và công cụ chạy theo lô; môi trường EC2, chạy thực nghiệm (nhánh `ketqua`); thuyết trình |

Chi tiết và link commit nằm ở phụ lục của báo cáo.

## Encoding SAT

| Tên | Tệp | Nội dung |
|---|---|---|
| E1 | `src/sat/e1_crawford.py` | Encoding của Crawford và Baker, phát biểu theo tám luật của Koshimura và cộng sự |
| E2 | `src/sat/e2_order.py` | Order encoding: biến "bắt đầu từ $t$ trở đi" và biến "bắt đầu đúng tại $t$" |
| E3 | `src/sat/e3_amo.py` | Bỏ biến bắt đầu của E2, viết ràng buộc máy theo từng thời điểm bằng at-most-one; sáu kiểu AMO: `pairwise`, `seqcounter`, `ladder`, `bitwise`, `commander`, `product` (`src/sat/amo.py`) |
| E4 | `src/sat/e4_order_pr.py` | E2 thêm biến thứ tự trên từng cặp bước cùng máy |

Bốn chiến lược tìm makespan nằm trong `src/sat/strategies.py`: `incremental`, `ub_down`, `lb_up`, `bisect`. SAT solver gọi qua PySAT: `cadical` (CaDiCaL 1.9.5), `glucose` (Glucose 4.2), `cryptominisat` (CryptoMiniSat).

## Cài đặt

Python 3.12:

```powershell
pip install -r requirements.txt
```

Gurobi và CPLEX cần license riêng. Máy chưa có hai bộ giải này vẫn chạy được phần SAT và CP-SAT. Trên Windows, `setup.ps1` tạo `.venv`, cài thư viện và kiểm tra các bộ giải (`-CheckSolvers`).

## Chạy

Chạy từ thư mục gốc:

```powershell
python -m pytest
python -m src.common.run ft06 --method SAT --encoding E2 --strategy incremental --solver cadical
python -m src.common.run la01 --method SAT --encoding E3-ladder --strategy incremental --solver cadical
python -m src.common.run la01 --method CP --solver cpsat
python -m src.common.run la01 --method MIP --solver gurobi
```

Thêm `--csv results/ten_tep.csv` để ghi kết quả, `--time-limit` để đổi giới hạn thời gian (mặc định 600 giây). Mỗi lịch tìm được đều qua bộ kiểm tra trong `src/common/verify.py` trước khi ghi.

Chạy nhiều bài và nhiều cấu hình, mỗi lần chạy là một tiến trình riêng có giám sát thời gian, chạy lại thì tiếp tục từ chỗ dừng:

```powershell
python -m src.common.batch --instances la01 la02 --methods SAT --encodings E1 E2 --strategies incremental --sat-solvers cadical --csv results/thu.csv
```

Log từng lần chạy nằm trong `results/thu_logs/`, thông tin máy và phiên bản thư viện nằm trong `results/thu.csv.meta.json`.

## Cận dùng chung

Mọi phương pháp đọc cùng cận $LB_0$, $UB_0$ trong `data/bounds.json`. Tệp này đã có sẵn; muốn tính lại thì chạy `python -m src.common.prepare_bounds --overwrite` (thuật toán tham lam 5 giây mỗi bài, seed 0).

## Kết quả thực nghiệm

Tập A gồm 23 bài nhỏ (ft06, ft10, ft20, la01–20), tập B gồm 99 bài lớn (la21–40, orb, abz, swv01–10, yn, ta01–50). Giới hạn 600 giây mỗi lần chạy, trừ các tệp `*_3600`.

| Tệp trong `results/` | Nội dung |
|---|---|
| `sat_A.csv` | Tập A: E1, E2 × bốn chiến lược × ba SAT solver |
| `sat_A_e3.csv` | Tập A: E3 với sáu kiểu AMO, incremental, CaDiCaL |
| `e4_A.csv` | Tập A: E4, incremental, CaDiCaL |
| `sat_B.csv` | Tập B: E1, E2, incremental, CaDiCaL |
| `e4_B1.csv`, `e4_B2.csv` | Tập B: E4, incremental, CaDiCaL (chạy thành hai đợt) |
| `cpmip.csv` | CP-SAT, CPLEX CP, Gurobi, CPLEX MIP trên 162 bài (tập A, tập B và 40 bài lớn hơn) |
| `sat_3600.csv`, `cp_3600.csv`, `mip_3600_gurobi.csv` | Mười bài khó với giới hạn 3600 giây |

Mỗi tệp CSV có thư mục `*_logs/` chứa log và lịch của từng lần chạy, và tệp `*.meta.json` ghi mã SHA-256 của mã nguồn và tệp cận.

## Bảng, hình và báo cáo

```powershell
python scripts/make_tables.py
python scripts/make_figures.py
cd report
latexmk -xelatex BTL2_JSSP_SAT.tex
```

Bảng ghi vào `report/tables/`, hình ghi vào `report/figures/`; hình vẽ bằng cnsplots. Xem thêm `report/README.md`.

## Thư mục

```text
data/         162 bài benchmark, bks.csv, bounds.json, checksums.csv (xem data/README.md)
src/common/   đọc dữ liệu, tính cận, kiểm tra lịch, ghi CSV, run.py, batch.py
src/sat/      encoding E1–E4, AMO, chiến lược tìm makespan
src/cp/       cpsat.py, cplex_cp.py
src/mip/      mô hình big-M, gurobi_mip.py, cplex_mip.py
scripts/      tạo bảng, vẽ hình, tách dữ liệu OR-Library, kiểm tra bộ giải
results/      kết quả thực nghiệm
report/       báo cáo LaTeX (mẫu cas-sc của Elsevier)
tests/        kiểm thử pytest
```
