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

- **Layout:** `klayout` với GDS ở `flow/librelane/triad_bisr_top/runs/p10_c1/final/gds/triad_bisr_top.gds` (một bộ
  nhớ), `.../triad_multi_top/runs/p10_m5c/final/gds/` (ba bộ nhớ), `.../triad_life_top/runs/p11_l1/final/gds/` (có scrub).
  GDS không nằm trong kho git; chỉ có trong bản sao WSL. Ảnh tĩnh: `results/asic/<lần chạy>/layout.png`.
- **Trang web:** <https://hieuminhvo250221-del.github.io/triad-bisr/> (tiếng Anh) và `/vi/` (tiếng Việt); bản cục bộ:
  `cd site && npm run dev`. Trang trên mạng chỉ cập nhật sau khi push.
- **Nhật ký UART của SoC:** `results/soc/s4_infield.log` (lỗi mềm, chuyển từ dự phòng, từ để lại cho ECC) và
  `results/soc/s5_uncorrectable.log`.
- **Bảng sign-off:** `results/asic/p10_c1/` (`timing_corners.csv`, `sta_checks_summary.csv`, `drc_blackbox.rpt`).
- **Bảng so chính sách vòng đời:** `results/lifecycle/lifecycle_summary.md`.

## Nếu demo hỏng

Nói thẳng là lệnh không chạy được trên máy lúc đó, rồi mở file kết quả đã lưu tương ứng trong `results/` (mỗi lệnh ở
bảng trên đều có bản kết quả đã commit: `results/lean/axioms.txt`, `results/soc/s2_repaired.log`,
`results/verification/summary.yaml`).

## Bộ demo của pha 9 (bổ sung 2026-12-02)

Chạy trong WSL từ `~/work/triad_bisr` sau `source tools/env.sh`. Thời gian đo khi máy rảnh.

| Demo | Lệnh | Thời gian | Hội đồng thấy gì | Chứng minh điều gì |
|---|---|---|---|---|
| Die do giám khảo chọn | `bash tools/demo/die.sh "37:5,90:17,91:3,200:22" 0` (cú pháp `từ:bit[:0\|1]`, rồi K) | khoảng 50 giây | bản đồ lỗi → quyết định của mô hình → kết quả đọc từ RTL → bảng MATCH/DIFF từng dòng → quét ghi/đọc mọi từ → `RESULT: MATCH` | chính bài toán phân bổ, trên cấu hình của layout (256 × 24). Một die, lỗi stuck-at |
| Như trên, có sóng | thêm `--waves` | khoảng 55 giây + mở GTKWave | các nhóm tín hiệu đặt sẵn: trạng thái `bisr_ctrl` (20 trạng thái), địa chỉ March, báo lỗi, phương án tốt nhất, `steer_we`/`spare_we`, nhóm kiểm toán | phần cứng đi qua ba lượt và lượt kiểm toán như sơ đồ trạng thái trên web; sáu hình dạng sóng của một die ở `results/demo/waves/` |
| Die cần cả ba tài nguyên | `bash tools/demo/die.sh "10:1,10:2,10:3,10:4,120:5,120:6,120:7,120:8,50:1,51:2,52:3" 1` | khoảng 45 giây | 2 từ dự phòng (10, 120), lái cột, 1 từ nhờ ECC (52) | ba tài nguyên được chọn cùng lúc |
| SoC | `bash tools/demo/soc.sh s3_rejected` (hoặc `s2_repaired`, `s4_infield`, …) | khoảng 2 phút | dòng UART hiện dần khi mô phỏng chạy | tích hợp với CPU thật; **không** phải bằng chứng cho thuật toán (bộ nhớ hành vi, cấu hình 256 × 32) |
| Layout | `bash tools/demo/layout.sh p10_c1 klayout` hoặc `... openroad` (`p10_m5c`, `p11_l1` cho hai layout kia — cả hai cũng của RTL đã kiểm toán) | KLayout khoảng 15 giây, OpenROAD dưới 1 phút | KLayout với các khung nhìn đặt tên; OpenROAD tô màu cell theo module, định tuyến ẩn sẵn | thiết kế đã qua place-and-route; chỉ thẳng vào chỗ chưa đạt |

**Đã kiểm bằng ảnh chụp cửa sổ (2026-12-11).** Mỗi cửa sổ được mở bằng đúng lệnh ở bảng trên rồi chụp từ phía
Windows: GTKWave của `die.sh ... --waves` (trạng thái hiện bằng tên, cả lần BIST vừa một khung, có nhóm kiểm toán),
GTKWave của `soc.sh s3_rejected --waves`, KLayout của `p10_c1` và `p11_l1` (die, macro, định tuyến, lưới nguồn), OpenROAD
của `p11_l1` và `p10_m5c` (cell tô màu theo module; bảng màu in ở ô Scripting: green = `u_enum`, yellow = `u_dpath`,
cyan = `u_dp`, magenta = `u_march`, red = `u_ctrl`, dark green = `u_pool`, dark magenta = `u_scrub`, blue = `u_audit`).
Lần kiểm này bắt được năm lỗi của bộ demo, đã sửa (xem `docs/STATUS.md`, 2026-12-11). **Chưa kiểm:** menu Bookmarks của
KLayout (phiên làm việc không bấm được menu), cửa sổ sóng của các kịch bản SoC khác `s3_rejected`, KLayout của
`p10_m5c`. `surfer` không chạy được trên máy này (thiếu GLIBC), dùng GTKWave. Cửa sổ KLayout không tự đóng khi đóng
terminal; OpenROAD và GTKWave thì đóng theo.

**Timing trong OpenROAD (bổ sung 2026-12-11).** `layout.sh <run> openroad` nay nạp thư viện, SDC và SPEF của góc chậm
nhất (`max_ss_100C_1v60`) và in slack xấu nhất ở ô Scripting; ô Timing Report tự liệt kê các đường xấu nhất
(tab Setup và Hold; đã kiểm bằng ảnh chụp, dòng đầu của Setup là 0,800 ns), bấm một dòng để vẽ đường đó lên layout (việc
bấm vào dòng chưa được kiểm từ phiên làm việc). Số in ra do OpenROAD 26Q2 tính lại: với
`p11_l1` (+0,800 / +0,617 ns) và `p10_c1` (+0,875 / +0,901 ns) nó trùng báo cáo sign-off; với `p10_m5c` nó cho setup
+0,082 ns trong khi báo cáo của luồng ghi +0,027 ns (chưa tìm nguyên nhân; hai phiên bản OpenROAD khác nhau). Số được
trích trong paper và web luôn là của `results/asic/<run>/timing_corners.csv` (9 góc) và `sta_checks_summary.csv`.

**Mười khung nhìn theo chu kỳ** của die ba tài nguyên (K = 1), vẽ từ file dump thật: `results/demo/timing/t01…t10_*.png`
(reset và start; March đọc–so–ghi và báo lỗi đầu tiên; chuyển giao March → bộ duyệt → DP; DECIDE; ghi bảng lái và từ dự
phòng; gieo kho đếm; lượt kiểm toán; lượt 3; kết thúc BIST; người dùng đọc từ 52). Trục ngang là số thứ tự sườn lên của
clock (sườn n ở 20 ns + n × 40 ns), nên mở đúng chỗ đó trong GTKWave được. Sinh lại bằng
`python tools/demo/timing_views.py build/sim/demo/top_tb.fst <thư mục>` sau khi chạy `die.sh ... --waves`.
Trong GTKWave, `tools/demo/die.gtkw` xếp 95 tín hiệu thành 12 nhóm theo khối của `rtl/triad_bisr_top.v` (đầu vào, đầu ra,
`u_ctrl`, lệnh March, `u_march`, chân macro, pipeline đọc của `u_dpath`, báo lỗi, `u_enum`, `u_dp`, ghi cấu hình sửa,
`u_audit`); trạng thái của `bisr_ctrl`, của March và tên phần tử March hiện bằng chữ. `bash tools/demo/wave_at.sh <µs>
[số chu kỳ]` mở lại file dump đó ở đúng thời điểm, mặc định 16 chu kỳ một khung (đã kiểm bằng ảnh chụp ở 2,62 µs).

**Hai tuỳ chọn tối ưu (bổ sung 2026-12-16).** `die.sh` nhận thêm `--opt` (đặt sau K, dùng chung được với `--waves`): dựng
testbench với `SKIP_CLEAN=1` và `CLK_GATE=1` trong thư mục riêng `build/sim/demo_opt`, dòng đầu in `@@ variant: options on`.
Chạy cùng một die hai lần để thấy kết quả sửa giống hệt còn số chu kỳ giảm (đã chạy ngày 16/12, cả hai khớp mô hình ở mọi dòng):

```bash
bash tools/demo/die.sh "10:1:0,10:2:0,10:3:1,10:4:0,120:5:1,120:6:1,120:7:1,120:8:1,50:1:0,51:2:0,52:3:1" 1          # 153 640 chu kỳ, khoảng 60 giây
bash tools/demo/die.sh "10:1:0,10:2:0,10:3:1,10:4:0,120:5:1,120:6:1,120:7:1,120:8:1,50:1:0,51:2:0,52:3:1" 1 --opt    # 96 466 chu kỳ, khoảng 20 giây
```

Layout có hai tuỳ chọn: `bash tools/demo/layout.sh p12_c6 klayout` (chưa mở thử cho run này; ảnh tĩnh ở
`results/asic/p12_c6/layout.png`, bản đồ module ở `results/demo/p12_c6/`). Dạng sóng mô phỏng mạch của macro:
`thesis/fig/c5_sram_spice.png`; ba tệp Liberty từ mô phỏng: `flow/common/lib/`.

**Bản quay sẵn** nếu demo hỏng: `results/demo/die_log_*.txt` (hai nhật ký của `die.sh`), `results/demo/bist_wave.png`
(sóng một lần BIST), `results/demo/<lần chạy>/` (bản đồ module và ảnh các bước của luồng); tất cả cũng nằm trên web ở mục
Layout và Verification. Trên web còn có **Sân chơi**: bấm chọn ô lỗi trên bộ nhớ 8 × 8, chọn R, S, K và xem lời giải
từng bước — dùng được ngay cả khi không có WSL.

**Thứ tự diễn đề xuất (5 phút):** (1) Sân chơi trên web với ca "greedy" để thấy bộ tham lam sai; (2) `die.sh` với bản đồ
giám khảo đọc cho; (3) mở KLayout chỉ macro và vùng logic; (4) nếu còn thời gian, `soc.sh s3_rejected`.
