# 04 — Trình diễn trực tiếp

Chạy trong WSL, từ bản sao `~/work/triad_bisr`, sau `source tools/env.sh`. Thời gian dưới đây đo ngày 2026-12-01 trên
máy của đề tài (12 luồng), khi không có việc nào khác chạy. Mở sẵn một cửa sổ WSL trước buổi bảo vệ: bản phân phối WSL
tự tắt khoảng 15 giây sau khi cửa sổ cuối cùng đóng.

## Nên chạy trực tiếp (dưới 3 phút mỗi mục)

| # | Lệnh | Thời gian | Điều hội đồng thấy |
|---|---|---|---|
| 1 | `python tools/check_claims.py --strict` | dưới 1 giây | Bảng 20 tuyên bố với mức, trạng thái và số file bằng chứng; không có lỗi |
| 2 | `bash lean/check.sh /tmp/lean_demo` | khoảng 36 giây | Build lại toàn bộ chứng minh; dòng cuối: `lean: 19 theorems audited, no sorry` |
| 3 | `python -m pytest -q model/tests/test_theory.py model/tests/test_hwmodel.py` | khoảng 35 giây | 76 test: các phép quy dẫn, chặn trên đạt được, duyệt cột là chính xác, mô hình phần cứng khớp vét cạn |
| 4 | `SOC_TESTS=s2_repaired SOC_TAG=demo SOC_EXPORT=$PWD/build/tmp/demo_soc bash tb/regress_soc.sh` rồi `cat build/tmp/demo_soc/s2_repaired.log` | khoảng 2 phút | PicoRV32 chạy BIST trên die có lỗi, in `BIST pass=1 ... ecc=1 spare=2`, nạp và chạy chương trình từ bộ nhớ đã sửa, `MATCH`, `CPU corrected=32` |

Mục 4 cần firmware đã build (`bash fw/build.sh`, vài giây). Đổi `s2_repaired` thành `s3_rejected` để cho thấy cùng die
bị từ chối khi K = 0 (nhanh hơn, khoảng 1 phút).

## Chỉ chạy nếu còn thời gian

| Lệnh | Thời gian | Nội dung |
|---|---|---|
| `TESTCASE=directed_cases bash tb/run.sh top_tb test_top <danh sách RTL> top_tb.v` (xem `tb/regress.sh`) | khoảng 7 phút | 10 ca có hướng của wrapper một bộ nhớ so với mô hình vàng |
| `bash tb/regress.sh 24` | khoảng 30 phút | Toàn bộ test hệ thống cho ba cấu hình |

Không chạy trực tiếp: hồi quy Verilator (hàng giờ), LibreLane (30–120 phút mỗi lần), Monte Carlo (hàng giờ). Với các
mục đó, mở file kết quả trong `results/`.

## Thứ mở sẵn để chỉ vào

- **Layout:** `klayout` với GDS ở `flow/librelane/triad_bisr_top/runs/p4_ll8/final/gds/triad_bisr_top.gds` (một bộ
  nhớ), `.../triad_multi_top/runs/p5_m3/final/gds/` (ba bộ nhớ), `.../triad_life_top/runs/p6_l2/final/gds/` (có scrub).
  GDS không nằm trong kho git; chỉ có trong bản sao WSL. Ảnh tĩnh: `results/asic/<lần chạy>/layout.png`.
- **Trang web:** <https://hieuminhvo250221-del.github.io/triad-bisr/> (tiếng Anh) và `/vi/` (tiếng Việt); bản cục bộ:
  `cd site && npm run dev`. Trang trên mạng chỉ cập nhật sau khi push.
- **Nhật ký UART của SoC:** `results/soc/s4_infield.log` (lỗi mềm, chuyển từ dự phòng, từ để lại cho ECC) và
  `results/soc/s5_uncorrectable.log`.
- **Bảng sign-off:** `results/asic/p4_ll8/` (`timing_corners.csv`, `sta_checks_summary.csv`, `drc_blackbox.rpt`).
- **Bảng so chính sách vòng đời:** `results/lifecycle/lifecycle_summary.md`.

## Nếu demo hỏng

Nói thẳng là lệnh không chạy được trên máy lúc đó, rồi mở file kết quả đã lưu tương ứng trong `results/` (mỗi lệnh ở
bảng trên đều có bản kết quả đã commit: `results/lean/axioms.txt`, `results/soc/s2_repaired.log`,
`results/verification/summary.yaml`).
