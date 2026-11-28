# Báo cáo

Mẫu LaTeX Elsevier `cas-sc`. Biên dịch bằng XeLaTeX, file chính là `BTL2_JSSP_SAT.tex`.

Sau khi clone repo, chạy các lệnh sau từ thư mục gốc để tạo bảng và hình từ dữ liệu thực nghiệm rồi biên dịch PDF. Script vẽ hình cần `cnsplots==0.8.0`.

```powershell
python scripts/make_tables.py
python scripts/make_figures.py
cd report
latexmk -xelatex BTL2_JSSP_SAT.tex
```
