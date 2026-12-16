# Nhật ký tiến độ

Cập nhật file này sau mỗi mốc. Mục mới nhất ở trên cùng.

## 2026-12-16 — Pha 13: bằng chứng thêm cho hai tuỳ chọn, mô hình timing macro từ SPICE, layout p13_c1, toàn văn Lv 2021

Không sửa `rtl/`. Chưa push.

**1. Công trình liên quan.** Đọc được **toàn văn Lv 2021** (bản thảo tác giả đăng trên ResearchGate, 13 trang;
`build/prior/lv2021.pdf`, không vào git). Kết quả so từng điểm ở `docs/defense/07_cong_trinh_lien_quan.md`:
- Trùng, không còn nhận: điều kiện "mỗi từ mã còn tối đa một ô hỏng", luật must-repair theo từ (M2 khi K ≥ 1 = luật
  theo hàng của họ khi mỗi hàng một từ mã), nguyên lý rẽ nhánh trên từ nhiều lỗi. Với K không giới hạn và mỗi hàng một
  từ mã, TRR là trường hợp riêng của bài toán của họ.
- Không có ở đó: ngân sách K và mục tiêu tối thiểu, must-repair theo cột (họ nói rõ là không có), chặn
  `R + S(R+K) + K`, chặn 3^(R+S) và bước mua lại, đa thức khi S cố định, NP-đầy đủ, phân rã theo phân vùng, hiện thực
  trên chip (thuật toán của họ là phần mềm trên máy test, nói rõ không xét BIRA).
- Sun 2011 vẫn chỉ có tóm tắt. Đã sửa: luận văn (1.5, 2.3.1, 2.4.1, Introduction, Conclusion), `claims.yaml`
  (L1-bound, L1-exact, đầu file; sửa luôn dòng cũ "planned (phase 5)" của L1-partition), bản khảo sát (mục 2.1, 5),
  `docs/defense/03_hoi_dap.md`, `05_checklist.md`.

**2. `SKIP_CLEAN`, bằng chứng hình thức.** `formal/skip_dp.sby`: hai bản `alloc_dp` trên vector chi phí bất kỳ, một bản
bỏ qua các phân vùng chi phí 0; `best_total` và mọi `q` đọc lại giống nhau. PASS p4r2 (12 s), p4r4 (2,5 phút), p8r2
(26 phút); **p16r2 không xong sau 5 giờ** (dừng ở bước 19, ngoài danh sách mặc định); đối chứng âm thất bại ở bước 2.
`formal/skip_enum.sby`: phân vùng rỗng duyệt ra chi phí 0, không lái, không từ nào bị phân loại; PASS ở kích thước thật
(WBITS 4, CW 30, 984 chu kỳ, 17 phút) và kích thước nhỏ; đối chứng âm thất bại.

**3. Hồi quy lớn với hai tuỳ chọn bật.** `tb/mass.sh` (cùng seed, 10 shard): 180 000 bản đồ, năm cấu hình, **0 sai
khác**, số chu kỳ giảm 7–30 % (`results/verification/rtl_mass_opt.csv`). `tb/mass_fm.sh` (13 lớp lỗi × K ∈ {0, 8} ×
300; thêm `MASS_FM_VFLAGS`, và `tick()` của `mass_fm_main.cpp` nay `eval` pha clock thấp — chạy lại bản mặc định cho
CSV giống hệt bản đã lưu): escape/leak/over_budget = 0 ở mọi dòng; 12 lớp giống hệt; **lỗi ghép cặp trạng thái giữa
hai phân vùng** khác tham chiếu ở 30 die (K = 0: 55 đạt thay vì 69, thêm 14 bị loại mã 3) và 37 die (K = 8: vẫn đạt
cả 300). Đây là cái giá đo được của việc lượt 2 không ghé phân vùng sạch (`rtl_fault_models_opt.csv`).

**4. Mô hình timing macro từ SPICE.** `sram_char.py --loads` mô phỏng lại ba góc ở ba tải của bảng Liberty (1,72 /
6,89 / 27,56 fF; `results/spice/sram_char_loads.csv`). `flow/common/sram_lib_spice.py` ghi ba tệp
`flow/common/lib/*_spice.lib` (tt, ss, ff) từ tệp PDK, chỉ đổi `dout0`: trễ sau sườn xuống = thời điểm đạt 90 %; thêm
một arc **sườn lên** = thời gian giá trị cũ còn được giữ; transition 10–90 %. Ràng buộc đầu vào, độ rộng xung, công
suất, cổng 1 vẫn là số giải tích góc điển hình → **đường ghi chưa được kiểm**.
- STA lại hai layout cũ với các tệp này (`macro_paths.sh` với `MACRO_LIB_SPICE`, `OUT_NAME`): đường đọc p10_c1 setup
  ≥ 4,33 ns, hold ≥ **0,09 ns**; p12_c6 setup ≥ 3,50, hold ≥ 0,21 (tệp PDK báo hold ≥ 8,75 / 9,20). Số ước lượng tay
  hôm qua (0,03 / 0,22 ở 20 fF) được thay bằng số STA này.
- **Layout `p13_c1`** (`CONFIG=config_spice.json bash flow/librelane/run_opt.sh p13_c1`): đóng ngay lần đầu, setup
  +1,199 ns, hold +0,087 ns ở chín góc, đường đọc setup ≥ 3,40 / hold ≥ 0,22; routing/KLayout/LVS/antenna 0, Magic 570
  trong macro (chưa chạy blackbox), GLS 2/2. Slew 12 313 / fanout 2 878 / cap 57 ở góc chậm: không sạch sign-off.
  `CURRENT_OPT` vẫn là `p12_c6` (công suất đo trên đó).

**5. Báo cáo.** Mục 5.8.1 thêm bằng chứng hình thức, hồi quy 180 000 và "giá đo được"; 5.8.4 viết lại hai kết luận;
mục mới 5.8.5 (2 bảng) thay bảng biên tính tay; Conclusion cập nhật. `thesis/src_vi/` không cập nhật.

**6. Paper, website, slide, demo (13b).** `tools/optnums.py` đọc mọi số của pha 12–13 từ `results/` cho cả
`paper/gen_tables.py` (khoá `opt.*`, `opt2.*`, `sp.*`) và `tools/site_data.py` (`options.json`). Paper: sửa phần công
trình liên quan theo toàn văn Lv 2021 (không còn nhận luật must-repair theo từ), thêm mục "Two options and a
circuit-level check of the macro"; 11 trang, không overfull, không tham chiếu hỏng. Website: `summary.yaml` (161 ca
pytest, năm cổng `opt_*`), trang PPA có bảng "Two options, off by default" (EN + VI), trang Contribution và Limitations
cập nhật; `astro check` 0 lỗi, build đạt; **chưa deploy** (chỉ deploy khi push). Slide: slide 3, 4 sửa, thêm slide
"Two options and a macro check" (31 slide). Demo: `tools/demo/die.sh ... --opt` (153 640 → 96 466 chu kỳ, cả hai khớp
mô hình). `docs/defense/`: file mới 07, cập nhật 01, 03 (câu 16, 16b, 19b–19d, 27), 04, 05.

**Ghi chú vận hành.** Job nền trong WSL chết khi lệnh `wsl` khởi động nó kết thúc (hồi quy 20 000 bản đồ × 3 phải chạy
lại): giữ một lệnh `wsl` gắn tới khi xong. Ổ C: còn 19 GB (mỗi run LibreLane 3 GB; `p12_c1` có thể xoá nếu cần chỗ).

## 2026-12-15 — Pha 12: hai tuỳ chọn tối ưu của lõi, layout p12_c6, công suất có vector, SPICE macro

Tuần 1 của kế hoạch hai tuần trước ngày bảo vệ (100 % ASIC, không có bo FPGA). Mọi thay đổi RTL là **tham số mặc định
tắt**: ba layout cũ (`p10_c1`, `p11_l1`, `p10_m5c`) và bằng chứng của chúng không đổi. Không có gì ở đây được nhận là
mới: bỏ qua vùng không lỗi và chặn clock là kỹ thuật chuẩn (claims `L3-skip-clean`, `L3-clock-gate`), SPICE là kiểm
tra mô hình (`L2-macro-spice`). Chưa commit.

**1. `SKIP_CLEAN` (rtl/bisr_ctrl.v).** 16 cờ ghi phân vùng có lỗi ở lượt 1; phân vùng sạch không duyệt (−966 chu kỳ)
và lượt 2 không ghé (−3 432 chu kỳ). Kết quả sửa chữa giữ nguyên; khác biệt duy nhất: lỗi xuất hiện sau lượt 1 trong
phân vùng đã bỏ qua không còn được cấp từ dự phòng, kiểm toán và lượt 3 vẫn đếm hoặc loại.
- Mặc định tắt = bộ điều khiển cũ: miter hình thức không chặn (`formal/skip_eq.sby`, abc pdr) so với bản đóng băng
  `formal/ref/bisr_ctrl_p11.v`; miter với `SKIP_CLEAN = 1` thất bại ở bước 5; báo cáo tổng hợp 4 cấu hình giống hệt
  trước/sau; `tb/regress.sh 24` 70/70.
- Bật: 70/70 với `TB_OPT="-Ptop_tb.SKIP_CLEAN=1 -Ptop_tb.CLK_GATE=1"`; 4 cấu hình × 1 001 bản đồ × 4 bản dựng
  (base, gate, skip, cả hai): 0 sai khác với mô hình vàng; mô hình chu kỳ mới `model/triad/bisttime.py` (khớp 18 số đo
  đã lưu) dự đoán đúng từng bản đồ (0 ngoài mô hình, đuôi ≤ 2 chu kỳ) — `results/verification/bist_time_skip.csv`.
- Cấu hình layout (256 × 24, 16 phân vùng, sáu nền): bộ nhớ sạch 98 712 → 83 256 (−15,7 %); die demo 11 lỗi ở 3 phân
  vùng 153 640 → 96 466 (−37,2 %, đo trên RTL, `results/demo/die_log_11faults_opt.txt`); trung bình 952 bản đồ ngẫu
  nhiên có lỗi 107 649 → 88 679 (−17,6 %); trường hợp dài nhất không đổi.
- Mutant: 4/5 bị kiểm thử định hướng bắt; mutant thứ năm (enable của cổng clock thiếu `bist_start`) bị kiểm thử
  lockstep bắt (đối chứng âm của nó chính là mutant này).

**2. `CLK_GATE` (rtl/triad_bisr_top.v).** `u_march`, `u_enum`, `u_dp`, `u_audit` (1 162 / 1 654 flip-flop) chạy sau
một cell `sky130_fd_sc_hd__dlclkp_2`, enable = `bist_start | bist_busy | busy_q`.
- Lockstep (`tb/regress_lock.sh`): hai bản lõi (clock tự do / clock chặn) so mọi chân ra, chân macro và trạng thái ở
  mỗi sườn xuống, 40 bản đồ × (SKIP tắt, bật): 0 sai khác; đối chứng âm thất bại ở bản đồ đầu.
- **Bài học:** harness Verilator (`tb/verilator/mass_main.cpp`) không `eval()` pha clock thấp nên latch của cổng clock
  không thấy `bist_start`; đã thêm một `eval` ở pha thấp, số liệu của bản không chặn không đổi.
- Công suất có vector (`flow/power/vcd_power.sh`, `tools/power_vcd.py`, `tb/test_gls_power.py`): mô phỏng mức cổng
  netlist đã route ở clock 20 ns, VCD của mọi chân (84 295 chân, 0 chân không gán), OpenSTA `read_vcd` + SPEF. Góc
  điển hình, mW: BIST 9,06 → 9,24 (+2,0 %); đọc/ghi sau BIST 9,24 → 3,79 (−59,0 %); rỗi sau BIST 8,76 → 3,28
  (−62,6 %). Góc chậm: −56,7 % / −60,1 %. Giới hạn: mô phỏng không trễ (không glitch), macro theo Liberty giải tích.

**3. Layout `p12_c6` (`results/asic/CURRENT_OPT`).** Cùng die 1300 × 720, clock 20 ns, `config_opt.json` =
`config.json` + `SYNTH_PARAMETERS` + `VERILOG_DEFINES TRIAD_ICG_SKY130` (`flow/librelane/run_opt.sh`). Setup +1,006 ns
(max_ss), hold +0,109 ns, chín góc đều đạt; routing/KLayout/LVS/antenna 0; Magic 570 trong macro, 0 khi macro trừu
tượng; GLS 2/2. Logic +837 µm² (+0,7 %, `results/ppa/synth_options.csv`).
- **Sáu lần chạy.** `p12_c1` (margin như p10_c1) trượt setup 0,004 ns ở max_ss (một đường của bộ duyệt trên cây clock
  chặn). Resizer không sửa vì trước định tuyến nó ước lượng slack góc chậm +4,76 ns; c2 (0,35/0,25) và c3 (1,0) cho
  metrics.json giống hệt c1, c4 (2,0) và c5 (3,0) bị dừng sau bước resizer; c6 với margin 5,6/4,0 ns mới khiến
  resizer đổi cỡ 2 cổng. Chỉ `p12_c1` và `p12_c6` còn thư mục run.
- **Không sạch sign-off, và tệ hơn p10_c1:** slew 12 209 (chậm) / 845 (điển hình), fanout 2 879, cap 63 / 27 so với
  9 753 / 680, 2 826, 36 / 11.

**4. SPICE macro (`model/analysis/sram_char.py`, `tools/spice_margins.py`, `results/spice/`).** ngspice 41, netlist
schematic của PDK, mảng cắt còn 380/8 192 cell (hai word line, bit line của một bit), ngoại vi đầy đủ (18 918
transistor), ba góc của STA, tải 20 fF, clock 20 ns. ngspice không đọc nổi 19 000 bản sao model theo từng instance
(> 15 phút chưa xong): script cho mỗi lớp linh kiện (55 lớp) một instance PDK và trỏ mọi transistor cùng lớp vào model
của nó; dòng máng từng lớp bằng đúng bản PDK ở cả ba góc. Mỗi góc chạy 7–10 phút.
- Macro đọc ở pha clock thấp. Đầu ra đạt 90 % sau sườn xuống: 1,69 / 2,81 / 5,28 ns (ff / tt / ss); Liberty ghi
  0,36–0,45 ns. Đầu ra bị xoá sau sườn lên kế tiếp: giữ 0,87 / 1,81 / 4,76 ns.
- Setup đường đọc với số SPICE: còn ≥ 4,46 ns ở mọi góc của cả hai layout lõi → 50 MHz đứng vững cho đường đọc.
- Clock 10 ns ở góc chậm: đầu ra cắt 50 % sau 9,31 ns, chưa ổn định khi hết chu kỳ → 100 MHz không khả thi với macro
  này.
- **Phát hiện mới (rủi ro):** Liberty không mô tả việc đầu ra bị xoá sau sườn lên, nên STA báo hold 8,8–9,8 ns; với
  số SPICE, biên hold ở góc nhanh chỉ +0,03 ns (`p10_c1`) và +0,22 ns (`p12_c6`), đã gồm 0,25 ns bất định clock.
- Giới hạn: không có ký sinh dây (dây thật chậm hơn), một bit, một tải; chưa mô phỏng setup/hold của đầu vào macro và
  đường ghi (đường có slack nhỏ nhất của thiết kế).

**5. Báo cáo.** `thesis/src/60_chapter5.md` thêm mục 5.8 (bốn tiểu mục, 5 bảng, 4 hình), cập nhật bảng PPA (5.9), tóm
tắt chương, Conclusion; số ca pytest 152 → 161 (ảnh `s4_pytest.png` chụp lại). Bản tiếng Việt `thesis/src_vi/` không
được cập nhật nên `check_translation.py` nay báo lệch cấu trúc ở Chương 5 và Conclusion (có chủ ý).

**Lưu ý vận hành.** `tools/sync_results.sh` chép cả `build/export/` cũ của mirror vào `results/` (125 tệp thừa và 7
tệp theo dõi bị ghi đè trong lần chạy hôm nay, đã khôi phục bằng git): chỉ chép từng thư mục cần thiết cho tới khi
`build/export/` của mirror được dọn. Paper, website, slide **chưa** cập nhật (vẫn ghi 138 ca pytest, chưa có pha 12).

## 2026-12-13 — Báo cáo đồ án tốt nghiệp (mẫu VKU), bản tiếng Anh

Người dùng yêu cầu cuốn báo cáo 100 % tiếng Anh. Bản giao: `thesis/out/Thesis_VoMinhHieu_TRIAD-BISR.{docx,pdf}`,
133 trang (16 trang đầu đánh số La Mã, 103 trang từ Introduction đến Conclusion, References và ba Appendix),
5 chương, 71 hình, 34 bảng đánh số, 72 tài liệu. Nguồn: `thesis/src/*.md` (tiếng Anh), `thesis/meta.yaml`,
hình trong `thesis/fig/` (nguồn gốc từng hình: `thesis/fig/MANIFEST.md`). Bản tiếng Việt viết trước được giữ làm
bản gốc đối chiếu trong `thesis/src_vi/` (PDF/DOCX cũ: `thesis/out/vi/`, không còn được cập nhật).

- Dựng lại: `bash tools/thesis/figs/all.sh` (sơ đồ, đồ thị) rồi `bash tools/thesis/all.sh` (DOCX bằng python-docx,
  PDF bằng Word, ảnh từng trang trong `build/thesis/pages/`).
- `tools/thesis/check_translation.py` so cấu trúc bản tiếng Anh với bản gốc tiếng Việt (đề mục, hình, bảng, công
  thức, tham chiếu, trích dẫn, đoạn mã, mọi con số) và báo chữ tiếng Việt còn sót: 9/9 tệp đạt.
- Sơ đồ khối và máy trạng thái vẽ bằng `tools/thesis/figs/arch.py` (thư viện `blk.py`, có kiểm tra bố cục tự động),
  nội dung đọc từ RTL; đồ thị vẽ từ CSV trong `results/` (`charts.py`); nhãn trong hình đều bằng tiếng Anh.
- Ảnh terminal là đầu ra lệnh thật; ảnh GTKWave/KLayout/OpenROAD là ảnh chụp cửa sổ thật.
- Hai ảnh có giới hạn, ghi rõ trong chú thích: ảnh Lean dùng đầu ra đã lưu ngày 25/11 (bộ đệm Mathlib trong mirror
  không còn đủ để chạy lại `lean/check.sh`); ảnh `tb/regress.sh` chỉ gồm hai nhóm đầu.
- Báo cáo dựng: 0 hình thiếu, 0 tham chiếu hỏng, 0 tài liệu không được trích; PDF không còn chữ tiếng Việt.
  `tools/check_claims.py` đạt.
- Lệch số liệu phát hiện khi soát: `python -m pytest -q` hiện cho 152 ca đạt (ảnh chụp trong báo cáo), trong khi
  `results/verification/summary.yaml`, paper và site vẫn ghi 138. Báo cáo đã dùng 152; paper/site chưa sửa.
- Không đổi RTL, mô hình, luồng layout, `results/`, paper hay site. Chưa commit.
- Việc còn lại cho người viết: đọc lại toàn văn, chỉnh trang Acknowledgements, xin nhận xét và chữ ký của GVHD,
  kiểm tra đạo văn theo yêu cầu của khoa; rà danh mục tài liệu nếu khoa yêu cầu APA nghiêm ngặt.

## 2026-12-11 — Bộ demo: chạy thử, chụp cửa sổ, sửa năm lỗi

Chạy thử ba script demo sau khi các thư mục run được dựng lại, lần đầu có ảnh chụp cửa sổ thật (chụp từ phía Windows
bằng `PrintWindow`, vì GTKWave 4 chạy trên Wayland nên công cụ X trong WSL không thấy). Năm lỗi, đều đã sửa:

1. `tools/demo/layout.sh` chỉ nhận ba tag `p4_ll8`/`p5_m3`/`p6_l2` (đã bị xoá ngày 12-09); lệnh ghi trong
   `docs/defense/04_demo.md` với `p10_c1`/`p10_m5c`/`p11_l1` báo "unknown run". Nay script tìm thiết kế theo thư mục
   run có `final/`.
2. `tools/demo/die.sh` luôn thoát với mã 1 dù in `RESULT: MATCH`: thiếu `TESTCASE=demo_die`, nên cocotb chạy cả
   `soc_demo` và test đó hỏng vì thiếu biến môi trường.
3. GTKWave: thanh ghi trạng thái hiện số nhị phân chứ không hiện tên (cờ của trace thiếu bit filter và khoá của
   `bisr_state.filter` không khớp dạng hex hai chữ số); cửa sổ mở ở mức phóng 1 ps; `die.gtkw` không có nhóm kiểm toán
   dù tài liệu ghi là có. Nay: cờ `@2022`, khoá hex hai chữ số, thêm nhóm "Budget audit", `tools/demo/gtkw_zoom.py`
   đặt mức phóng theo thời gian mô phỏng cho cả `die.sh` và `soc.sh`.
4. KLayout: lớp `areaid.standardc` phủ kín die bằng một mảng hồng đặc; `layout_view.py` nay ẩn các lớp `areaid.*`.
5. OpenROAD: định tuyến che hết màu module và `u_audit` không có trong danh sách màu; `layout_or.tcl` nay ẩn nhóm
   Nets, đổi `u_mem` (4–14 cell) thành `u_audit`, in bảng màu bằng tên màu (đã đối chiếu vị trí với
   `results/demo/<run>/module_map.png`).

Đã chạy lại sau khi sửa: `die.sh` ba bản đồ lỗi (K = 0 và K = 1, mã thoát 0, 153 640 chu kỳ), `soc.sh s3_rejected`,
mọi tín hiệu của `die.gtkw` (34) và `soc.gtkw` (19) có trong file dump, `layout.sh` cho cả ba run. Chưa kiểm: menu
Bookmarks của KLayout, sóng của các kịch bản SoC khác `s3_rejected`. Không đổi RTL, testbench hay số liệu nào.

Bổ sung cùng ngày: `layout.sh <run> openroad` nạp timing của góc `max_ss_100C_1v60` (thư viện lấy từ nhật ký bước STA
sau định tuyến của chính run đó, SDC và SPEF từ `final/`), nên ô Timing Report không còn rỗng. OpenROAD 26Q2 tính lại
khớp báo cáo sign-off cho `p11_l1` (+0,800 / +0,617 ns) và `p10_c1` (+0,875 / +0,901 ns, lệch 0,3 ps ở hold), nhưng
**lệch ở `p10_m5c`: setup +0,082 ns so với +0,027 ns của báo cáo** (hold trùng, +0,410 ns); chưa tìm nguyên nhân. Số
của paper và web vẫn là số của báo cáo luồng (`timing_corners.csv`).

## 2026-12-10 — Pha 11: kho đếm ECC có tầng thanh ghi, TRIAD-L về 20 ns

**Cái gì và vì sao.** Ở layout 21 ns của TRIAD-L (`p10_l10`), 255 đường setup xấu nhất đều là phép tra cứu của kho
từ ECC chạy tiếp vào các write-enable của 248 flip-flop (+0,35 ns ở 21 ns, mọi thứ khác >= 2,88 ns); ở lõi cone
này có 5,1 ns ở 20 ns. Vì vậy chỉ TRIAD-L (và SoC) dùng một bản kho thứ hai `rtl/ecc_audit_p.v`: thêm một tầng
thanh ghi, phần chèn đang trên đường được so sánh tường minh. Các chân `busy/count/over/multi` giống hệt
`ecc_audit` theo từng chu kỳ, nên kết quả và số chu kỳ BIST không đổi; wrapper một bộ nhớ và TRIAD-M giữ
`ecc_audit` và các file RTL của chúng nguyên byte (chứng cớ `p10_c1`/`p10_m5c` còn nguyên giá trị). Mức kỹ thuật
(level 2/3), không phải đóng góp mới.

**Bằng chứng.**
- Miter tương đương hai bản kho, đầu vào tự do, không giả thiết về sự kiện: chứng minh **không chặn** (`abc pdr`)
  trên kho thu nhỏ (3 bit địa chỉ, 6 bit mã, 4 mục); kiểm tra chặn ở kích thước thật (8/30/31) tới độ sâu 45,
  không phản ví dụ (24 phút); **lần thử PDR không chặn ở kích thước thật KHÔNG xong trong 30 phút**. Không rỗng:
  hai lỗi gieo làm chứng minh thất bại sau 13 và 11 bước (`results/verification/formal_audit_p.txt`).
- Tính chất trong module của `ecc_audit_p` (không trùng, count đơn điệu chặn, over == count > K): quy nạp k trên
  kho 4 mục, chỉ còn giả thiết loại trừ lẫn nhau của các nguồn.
- Kiểm thử đơn vị cặp ở kích thước thật: 210 000 chu kỳ ngẫu nhiên, sự kiện ở các chu kỳ liên tiếp, đầu ra bằng
  nhau từng chu kỳ.
- Mutation TRIAD-L 24/24 (18 + 6 mới cho kho; 2 trong 6 chỉ bị kiểm thử đơn vị bắt); scoreboard 30 000 chip 0
  mismatch, mọi con số khớp kết quả trước; transparency 35 000 map cùng kết quả cùng số chu kỳ (CSV không đổi);
  SoC 7 kịch bản + 20 die ngẫu nhiên đạt, mutation 11/11; GLS của `p11_l1` 8/8 cùng số chu kỳ với `p10_l10`.

**Layout `p11_l1` (nay là `results/asic/CURRENT_LIFE`).** Clock **20 ns** trên cùng die 1300×840 như `p10_l10`
(cao hơn 120 µm — phần giá của kiểm toán vẫn còn): setup xấu nhất +0,800 ns (max_ss), hold +0,204 ns (max_ff),
removal +0,617; routing/KLayout/LVS/antenna 0; Magic 683 trong macro, 0 khi macro trừu tượng; cone xấu nhất giờ
là thanh ghi background của máy March (`u_march.bg`), cone của kho có 3,66 ns. Vẫn không sạch sign-off:
slew 9 666 chân ở góc chậm (738 typical), fanout 3 061, cap 60/37. `p10_l10` giữ trong bảng run làm lịch sử.

**Chi phí.** `ecc_audit_p` 11 968 µm²/820 cell/275 FF so với 11 559/778/265 (+409 µm², +10 FF); TRIAD-L 132 750
µm² (16P/2S) và 196 133 µm² (8P/4S); logic SoC 249 297 µm².

**Giới hạn.** Chứng minh không chặn chỉ ở kích thước thu nhỏ; die vẫn cao thêm 120 µm; TRIAD-M vẫn 21 ns (đường
ghi của macro 512 từ, không đổi); không sạch sign-off.

**Sự cố thư mục run (9/12).** Các thư mục run LibreLane của mọi layout đã duyệt bị xoá khỏi mirror WSL bởi một
lệnh `rsync --delete` thủ công thiếu exclusion `runs/` trong pha 11a (không truy lại được đúng lệnh). Không mất
gì trong repository (báo cáo, hình, bảng đều ở `results/`). `p10_c1` và `p10_m5c` chạy lại từ file không đổi:
`metrics.json` giống hệt từng khoá, mô phỏng mức cổng 2/2 và 5/5; hash GDS khác vì bản ghi ngày trong header GDS
mang mốc chạy, nên hash không thể giống — và hình học không so sánh được vì file GDS gốc không còn — **hash trong
`results/asic/<tag>/gds.sha256` đã thay bằng hash của file chạy lại ngày 10/12, metrics giống hệt**. Quy tắc mới: chỉ đồng bộ bằng `tools/sync_to_wsl.sh`.

## 2026-12-09 — Pha 10b: TRIAD-L và TRIAD-M đều có layout của RTL đã kiểm toán

Người dùng quyết định hai layout còn lại **phải** là của RTL kiểm toán; trần số lần chạy được nới và được phép cân
nhắc OpenROAD mới hơn nếu cần. Kết quả: cả hai đóng được trên chính LibreLane 3.0.17 đã ghim, không cần đổi công cụ.
`git diff rtl/` nay rỗng (pha 10 đã commit ở 4f2aa46).

**TRIAD-L — `p10_l10` (được chọn, `results/asic/CURRENT_LIFE`).** Ở 20 ns năm lần chạy thất bại: hai lần crash ở
bước legalise diode antenna (`p10_l6`, `p10_l8`), ba lần hoàn tất sạch routing/LVS/antenna nhưng trượt setup 0,33
đến 0,70 ns ở góc chậm nhất (`p10_l4/l7/l9`; `p10_l5` là chẩn đoán lặp lại của `l4`), đỉnh đầu cuối luôn trong cone
logic của kho từ ECC. Fallback 21 ns đã duyệt trước: **die 1300×840** (cao thêm 120 µm vì legalization diode),
mật độ 0,3, margin post-resize 0,25/0,2 setup 0,35/0,25. Kết quả: setup xấu nhất +0,354 ns (max_ss), hold xấu nhất
+0,244 ns (max_ff), removal +0,711; routing/KLayout/LVS/antenna 0; Magic blackbox 0; mô phỏng mức cổng đạt gồm cả
ca coupling mới. **Nói thẳng: TRIAD-L chậm hơn lõi một nhịp clock (21 ns so với 20 ns)** — kho từ ECC pipelined có
thể lấy lại 20 ns nhưng cần một vòng kiểm chứng mới, để làm việc tương lai. Mười lần chạy tất cả
(`results/asic/librelane_life_run_table.csv`).

**TRIAD-M — `p10_m5c` (được chọn, `results/asic/CURRENT_MULTI`).** Placement theo timing crash xác định (RSZ-2008,
lỗi upstream của OpenROAD đã ghim) trên die 1280 µm ban đầu và hai phương án perturb mật độ (`p10_m5a/b`); **die
rộng thêm 40 µm (1320×1600)** thì thoát crash và hoàn tất toàn flow trong 85 phút: setup xấu nhất **+0,027 ns** ở
max_ss — mỏng, chính đường ghi của macro 512 từ `g_mem[0]` — hold +0,088 ns, removal +6,02; routing/KLayout/LVS/
antenna 0; Magic blackbox 0 với cả hai loại macro được trừu tượng (lần đầu chỉ trừu tượng macro 1kbyte nên đếm
phình to — chạy lại đúng thì 0); mô phỏng mức cổng đạt gồm ca coupling. Đồng hồ vẫn 21 ns như trước.
Config đã commit của cả hai design khớp với lần chạy được chọn (multi chỉ khác một token 1280→1320).

**Dọn dẹp:** venv và image docker của LibreLane 3.1.0.dev8 (cài dự phòng cho phương án B2 nhưng không bao giờ cần,
vì probe B1 thành công) đã gỡ, giải phóng khoảng 7,5 GB. Các thư mục run thất bại của pha 10 đã xoá sau khi ghi
vào bảng; giữ lại `p10_c1`, `p4_ll8`, `p6_l2`, `p5_m3` và hai layout được chọn.

## 2026-12-08 — Pha 10: lượt kiểm toán ngân sách ECC đóng lỗ hổng K; lõi có layout mới, TRIAD-L/M không

**Thay đổi RTL** (đóng băng, `git diff rtl/` = 8 files, +141/−38; thêm `rtl/ecc_audit.v`): sau lượt 2 và trước
lượt 3, bộ điều khiển chạy thêm **một lượt kiểm toán** — March C− thô trên toàn bộ nhớ, một nền dữ liệu — và phân
loại mọi lần đọc lỗi qua mục lái cột và bit trúng từ dự phòng đã ghi cùng lần đọc đó: trúng từ dự phòng thì
bỏ qua; còn một bit lỗi thì đưa địa chỉ vào kho từ-ECC (`ecc_audit`, tối đa 31 địa chỉ phân biệt, khử trùng lặp,
tràn dính); từ hai bit trở lên thì loại die (mã 2). Kho được gieo trong lượt 2 bởi các từ một-lỗi mà phân bổ để
lại cho ECC; lượt 3 thêm mọi từ mà bộ giải mã đã sửa (`rd_ce`). Đạt chỉ khi kho chứa ≤ K từ (mã 3 nếu vượt).
Kiểm toán **không** chạy lại phân bổ. `bisr_ctrl` nay 20 trạng thái, thanh ghi trạng thái 5 bit (thêm AUD_GO,
AUD_MARCH, AUD_END, P3_END). Mã lỗi 0–3 như docs/05. Mức tuyên bố: kỹ thuật (level 2), **không** phải mới.

**Bảng kiểm chứng** (tất cả trên RTL đóng băng, số liệu trong `results/`):

| Kiểm chứng | Kết quả |
|---|---|
| Hồi quy Verilator lõi, 6 cấu hình | 182 000 bản đồ lỗi, 0 lệch; đếm sửa được/không sửa được y hệt commit trước |
| Mô hình lỗi ngoài stuck-at (13 lớp × K ∈ {0,8} × 300) | 7 800 die, 0 lệch, escape 0, leak 0, vượt ngân sách 0 |
| — coupling giữa phân vùng, K = 0 | bị loại mã 3: 294 (inversion), 296 (idempotent), 231 (state) trên 300 |
| — cùng lớp đó, K = 8 | đạt với từ ECC ngoài dự kiến: 289, 297, 226 trên 300; trước khi sửa: 175/102/136 trên 300 die vượt ngân sách mà vẫn đạt |
| Lỗi chèn | lõi **30/30** (21 cũ + 9 mutant kiểm toán); TRIAD-L 18/18, TRIAD-M 15/15, SoC 11/11 |
| — chế độ MASS=1200 (chỉ bản đồ stuck-at ngẫu nhiên) | 22/30; 8 mutant sống sót là ngoài tầm với của bản đồ stuck-at theo thiết kế (5 mutant kiểm toán cần lỗi coupling hoặc lỗi muộn — đúng thứ test định hướng cung cấp; 1 trong 22 "bị phát hiện" chỉ vì Verilator không build được nguồn đột biến, không phải do test bắt) |
| Test hệ thống | 20/20 mỗi cấu hình (×3) + test gieo 6 nền; datapath 6/6 |
| TRIAD-L | 20/20 mỗi cấu hình (×2); 30 000 chip scoreboard 0 lệch; trong suốt khi tắt scrub: 4 cấu hình, 35 000 bản đồ, **kết quả và số chu kỳ giống hệt** lõi |
| TRIAD-M | 50 000 chip, 0 lệch; `rand_b` đạt với seed từng hỏng ngày 2/12 (hỏng hôm đó là do đĩa máy chủ đầy, không phải thiết kế) |
| SoC | 7 kịch bản (s6 coupling, s7 từ-ECC muộn là mới) + 20 die ngẫu nhiên khớp mô hình |
| Formal | thêm unit `audit` (kho: không trùng, đếm đơn điệu, chặn trên, over == count > K) chứng minh quy nạp trên kho 4 entry; `steer`/`roundtrip` chạy lại đạt |
| Lean | 19 định lý, không sorry, chỉ tiên đề chuẩn |

**Làm lại test lỗi chèn:** 3 trong 9 mutant kiểm toán mới phải viết lại — hai mutant chỉ phân biệt được bằng
vị trí xảy ra việc từ chối (AUD_END hay P3_END), một mutant gán sai test — và 1 mutant cũ không còn áp dụng
được sau khi RTL đổi; viết lại mutant và test (thêm `audit_rejects_at_aud_end`, mở rộng `audit_pass3_records`),
nay 30/30. Artefact trong-suốt TRIAD-L đã bị cũ (so sánh với nhị phân build từ RTL trước khi đóng băng) — chạy
lại cả hai phía trên RTL đóng băng, giống hệt từng chu kỳ.

**Chi phí:** diện tích 104 645 → 119 588 µm² (+14 943, +14,3 %), flip-flop 1 246 → 1 542 (+296); riêng
`ecc_audit` 11 559 µm², 778 cell, 265 FF. Thời gian BIST (cấu hình layout): die sạch 92 308 → 98 712 chu kỳ;
die lỗi-sửa-được 147 236 → 153 640 chu kỳ (3,07 ms ở 20 ns, trước 2,94 ms); 4096×32: 1 146 884 → 1 249 288.

**Layout (pha E):**
- Lõi **`p10_c1` đạt và là `results/asic/CURRENT`**: 20 ns, die 1300×720 không đổi; setup worst +0,875 ns
  (max_ss), hold worst +0,124 ns (min_ff), cả 9 góc sạch; routing/KLayout DRC/LVS/antenna 0; Magic DRC 568 trong
  macro như cũ / 0 khi trừu tượng macro; GLS đạt cả ca coupling giữa hai phân vùng mới (2/2, so với faultsim).
  Vẫn **không** phải sign-off sạch: vi phạm slew/fanout như trước.
- **TRIAD-M không có layout của RTL kiểm toán**: placement theo timing crash xác định trong OpenROAD ghim
  (RSZ-2008, lỗi upstream #8229; 2 lần thử + 4 probe với tham số resizer khác); tắt timing-driven thì flow chạy
  xong sạch DRC/LVS/antenna nhưng setup thiếu 4,38 ns ở 21 ns. `CURRENT_MULTI` vẫn `p5_m3` — **RTL trước kiểm
  toán**. Không đổi phiên bản công cụ (chủ đích).
- **TRIAD-L**: `p10_l1` (cùng die) và `p10_l2` (density 0,4) hỏng legalisation diode antenna — logic kiểm toán
  đẩy utilization từ 29,8 % lên 34,2 % cùng một free area; `p10_l3` (die 1300×780) hoàn tất sạch vật lý nhưng
  thiếu timing (−2,93 ns setup max_ss; −0,61 ns hold trên removal của rst_n). Lần chạy cuối `p10_l4` (die
  1300×780, density 0,3 như p6_l2) hoàn tất **sạch vật lý** (routing/KLayout DRC/LVS/antenna 0) nhưng vẫn thiếu
  timing: setup −0,331 ns chỉ ở max_ss (nom_ss −0,007, các góc khác ≥ +0,57), hold −0,219 ns ở max_ff — tốt hơn
  nhiều so với l3 nhưng không đạt. **Không còn lần chạy nào: TRIAD-L không có layout của RTL kiểm toán.**
  `CURRENT_LIFE` vẫn `p6_l2` (RTL trước kiểm toán) và mọi tài liệu ghi nhãn như vậy.

**Sự cố máy chủ:** sáu lần WSL crash trong phiên là do ổ C: Windows đầy (một bản sao scratch 47 GB chứa `flow/`),
không phải do thiết kế hay test. Quy tắc rút ra: không copy `flow/` hay `build/` vào snapshot scratch; giữ ổ C:
trống ≥ 15 GB.

**Còn mở:** các giới hạn còn lại của kiểm toán (một nền, March C−, không phân tích lại, kho 31
entry, giải mã địa chỉ chéo phân vùng vẫn là loại; bằng chứng mô phỏng, mô hình lỗi chức năng chứ không phải
silicon).

## 2026-12-02 — Pha 9: bài toán – ví dụ – chứng minh trên web, sân chơi, bộ demo, và bốn thí nghiệm "nghi ngờ"

**Bốn thí nghiệm** (commit `a6756e6`; số liệu ở `results/explore/`, `results/ppa/synth_scaling.csv`, `synth_r_sweep.csv`,
`results/verification/rtl_fault_models.csv`; tóm tắt và nhãn mức trả lời ở `docs/defense/06_phan_bien.md`)
- **E1, quét R/S/K** (bộ giải chính xác, 400 bản đồ mỗi điểm; S ≠ 2 chỉ là mô hình): có lỗi đường thì cột và K bão hoà,
  chỉ từ dự phòng còn giúp (Öhler d2, 16 phân vùng, K = 8: R = 2 → 4 → 8 cho n90 = 4,4 → 6,9 → 9,1); không lỗi đường thì
  cột theo phân vùng đáng giá nhất nhưng S = 3 không vừa macro 32 bit. **8 từ dự phòng không phân vùng thắng 2 từ + 16
  phân vùng khi có lỗi đường** (8,5 so với 4,4), thua khi không có (12,9 so với 18,3).
- **E2, yield ở mật độ thấp:** một bộ nhớ 256 từ ở λ = 0,1 khuyết tật: 0,9998 (sửa 2D) so với 0,9999 (đề tài) và 0,905
  (không sửa). Khác biệt chỉ rõ ở λ ≈ 1 hoặc chip nhiều bộ nhớ (64 bộ nhớ, λ = 1: 0,129 so với 0,605).
- **E3, diện tích theo kích thước:** logic / bộ nhớ = 0,55 ở 256 từ (macro thật), 0,27 ở 1 024 từ, 0,12–0,15 ở 4 096 từ
  (hai số sau dùng diện tích bộ nhớ ngoại suy).
- **E4, lỗi ngoài stuck-at** (transition, coupling, giải mã địa chỉ): RTL khớp mô hình chức năng `model/triad/faultsim.py`
  ở cả 7 800 die; không die nào trả dữ liệu sai sau khi BIST đạt. **Lỗ hổng:** coupling giữa hai phân vùng phần lớn
  không bị thấy, ECC sửa khi dùng, và từ đó không được tính vào K (K = 0: 102–175/300 die vượt ngân sách mà vẫn đạt).
  Mô hình bộ nhớ mô phỏng được mở rộng, mặc định tắt; hồi quy stuck-at 20 000 bản đồ cho lại đúng số chu kỳ.

**Quyết định của người dùng:** (1) lỗ hổng K được ghi là giới hạn trong pha này và **sẽ sửa RTL ở pha kế tiếp** (lượt 3
đếm số từ được ECC sửa và so với K; phải chạy lại hồi quy, lỗi chèn, tổng hợp, layout); (2) sửa ngay câu sai trong paper.

**Paper:** đoạn "Limits of the scheme" viết lại theo E4 (trước đó ghi sai rằng lỗi coupling giữa các phân vùng lộ ra ở
lượt 3). Vẫn 10 trang, 0 overfull.

**Web** (trang chính nay 23 mục)
- *Bài toán*; *Các ca ví dụ* (22 ca trên bộ nhớ 8 × 8, từng bước, sinh bởi `tools/site_cases.py` và kiểm với bộ giải chính
  xác + vét cạn); *Cách giải từng bước, có chứng minh* (7 bước, chứng minh đầy đủ, tên định lý Lean, test, vị trí trong
  phần cứng); *Sân chơi* (bộ giải TypeScript, so với mô hình Python trên 3 000 bài toán ở mỗi lần build; đã thử chèn 2
  lỗi và bị bắt); *Nghi ngờ và số liệu trả lời*.
- Sơ đồ mới: máy trạng thái `bisr_ctrl` (tên trạng thái đọc từ RTL khi build), giản đồ định thời, luồng bộ phân tích, sơ
  đồ khối TRIAD-M / TRIAD-L / TRIAD-SoC, bản đồ "module nào chiếm cell nào", ảnh các bước của luồng.
- Bản đồ module cho thấy **diode antenna chiếm 37 % diện tích cell đã đặt** của layout một bộ nhớ (30 693 cell).

**Bộ demo:** `tools/demo/die.sh` (die do giám khảo chọn: mô hình ↔ RTL, khoảng 50 giây, có `--waves`), `soc.sh`,
`layout.sh`; bản quay sẵn ở `results/demo/`. Hướng dẫn ở `docs/defense/04_demo.md`.

**Chưa làm được / phải nói rõ**
- Cửa sổ GTKWave, KLayout, OpenROAD chỉ được xác nhận là tiến trình còn sống, **chưa ai nhìn thấy trên màn hình**.
- Ảnh các bước của luồng (KLayout headless) tối và khó đọc.
- Bản đồ module suy quyền sở hữu cell từ tên net (netlist phẳng, cell tên `_NNNN_`); hơn một nửa là lan truyền.
- PicoRV32 không phải bằng chứng cho bài toán phân bổ (bộ nhớ hành vi, cấu hình 256 × 32).

### Việc tiếp theo
Pha 10: sửa RTL cho lỗ hổng ngân sách K, rồi chạy lại hồi quy 182 000 bản đồ, lỗi chèn, E4, tổng hợp và layout.

## 2026-12-01 — Pha 8: bản cuối của paper, slide, web; giấy phép; tài liệu chuẩn bị bảo vệ

**Cổng tính mới lần cuối** (6 truy vấn, chỉ đọc tóm tắt; dòng 2026-12-01 ở mục 5 của `docs/08_prior_art_survey.md`):
không thấy công trình nào phát biểu chặn `R + S(R+K) + K`, bài toán có ngân sách theo số từ nhờ ECC, hay quy hoạch
động chung theo phân vùng. Thêm ba công trình và trích trong paper: Chang–Li–Huang 2008 (BIRA cho hàng, cột **và từ**
dự phòng, không ECC), Schöber 2001 (từ dự phòng), Yeon et al. ITC 2026 (thuật toán sửa + ECC nhiều bit cho HBM, phía
máy test). Ba tuyên bố mức 1 giữ nguyên, vẫn có điều kiện. Bài Siemens ITC 2026 vẫn chỉ có tóm tắt.

**Đã làm**
- **Paper:** đọc lại cả 9 trang trên bản dàn trang; thêm ba trích dẫn và mục "Spare words" trong phần công trình liên
  quan; không còn câu nào bắt đầu bằng chữ số. Nay 10 trang (trang cuối chỉ có 5 tài liệu tham khảo), 0 overfull, không
  tham chiếu thiếu.
- **Slide:** 28 slide = 18 slide chính cho 15 phút + slide ngăn "Backup" + 9 slide dự phòng; thêm dòng Lean, trạng thái
  layout ba bộ nhớ, hai giới hạn mới, dòng mở rộng và giấy phép.
- **Web:** bảng công trình trước cập nhật ngày khảo sát và bài Chang 2008; mục Reproduce thêm 8 lệnh; chân trang ghi
  giấy phép. Chụp đủ 18 mục × 2 ngôn ngữ × desktop/điện thoại: 0 tràn ngang, 0 lỗi console, 0 ảnh thiếu alt.
- **Giấy phép** (người dùng chọn): mã theo MIT (`LICENSE`), văn bản, hình và dữ liệu theo CC BY 4.0 (`LICENSE-docs`);
  PicoRV32 giữ ISC. Macro OpenRAM và PDK không được phân phối lại trong kho.
- **Kiểm clean checkout:** chép đúng các file git sẽ commit (1 168 file) sang thư mục trống trong WSL; cả sáu bước đều
  đạt mà không cần file ngoài kho: `check_claims --strict`, dữ liệu + build web, `gen_tables` (file số giống hệt) + PDF,
  slide, 138 test Python, Lean (19 định lý, dùng lại `.lake` của bản sao).
- **Tài liệu bảo vệ** (`docs/defense/`, tiếng Việt): tóm tắt một trang, kịch bản nói 15 phút theo 18 slide, 28 câu hỏi –
  trả lời có file dẫn chứng, bốn lệnh demo đã đo thời gian, checklist và tám điểm yếu phải tự nêu.

**Trạng thái sổ tuyên bố:** lean 4, measured 11, partial 5, planned 0; `check_claims.py --strict` không lỗi.

**Còn lại, không làm được bằng sửa file**
- Người thứ hai rà soát chứng minh và bảng đối chiếu Lean.
- Toàn văn Lv 2021, Sun 2011 và bài Siemens ITC 2026.
- Layout vẫn chưa sạch sign-off (slew, fanout, điện dung); không có silicon; GLS không SDF.
- Các commit từ pha 4b trở đi chưa push, nên trang web trên mạng chưa cập nhật.

## 2026-12-01 — Pha 7 (TRIAD-SoC): PicoRV32 điều khiển test/sửa/scrub và chạy chương trình từ bộ nhớ đã tự sửa (mô phỏng RTL)

Mức tuyên bố: **mức 3 (trình diễn, không nhận mới)**; autoMBIST đã trình diễn PicoRV32 chạy qua bộ nhớ tự sửa.
Đặc tả và kết quả: `docs/11_soc.md`. Không place-and-route (mục đầu tiên trong thứ tự cắt của kế hoạch).

**Thiết kế.** PicoRV32 không sửa đổi (`third_party/picorv32`, commit `ef203c2`, có sha256) + `rtl/soc_bridge.v`
(bus CPU → cổng người dùng; ghi byte/nửa từ thành đọc–trộn–ghi) + `rtl/soc_csr.v` (điều khiển BIST/scrub, K, trạng
thái, hàng đợi sự kiện, cổng chữ ký) + UART + bộ nhớ khởi động, quanh `triad_life_top` 256 × 32 bit (mô hình bộ nhớ
hành vi: PDK không có macro 41 bit). Firmware C (`fw/`, `riscv64-unknown-elf-gcc` 10.2.0 có sẵn, `-march=rv32i`):
chạy BIST với ngân sách K, in kết quả và chữ ký, chép chương trình 292 byte vào bộ nhớ TRIAD, **chạy từ đó** và so
với cùng hàm chạy từ bộ nhớ khởi động; ở pha vận hành bật scrub và in sự kiện.

**Kết quả** (`results/soc/`, giá trị kỳ vọng lấy từ `hwmodel` và `scrub`)
| Kịch bản | Kết quả theo nhật ký UART |
|---|---|
| S1 die sạch | BIST đạt; chương trình trả đúng kết quả; 0 lần ECC sửa |
| S2 die cần lái cột, 2 từ dự phòng, 1 từ nhờ ECC (K = 8) | số liệu và chữ ký khớp mô hình; kết quả đúng; 32 lần CPU đọc được ECC sửa |
| S3 cùng die, K = 0 | BIST từ chối; firmware dừng, không nạp chương trình |
| S4 vận hành | 2 lỗi mềm đã sửa, 1 từ đã chuyển, 1 từ để lại cho ECC; 24/24 vòng đúng; 128 lần đọc được sửa |
| S5 hai bit lật trong một từ | bộ scrub báo địa chỉ, firmware dừng; ghi một byte vào từ đó không được thực hiện |
| 20 die ngẫu nhiên | 18 đạt, 2 bị từ chối, cả 20 khớp mô hình |

9/9 lỗi chèn vào phần mới bị phát hiện; lint 0 cảnh báo ở file của đề tài; diện tích cell (không tính bộ nhớ)
233 678 µm², trong đó PicoRV32 73 009, cầu nối + CSR + UART 15 371.

**Điều đã tìm ra khi rà soát**
- Cầu nối bản đầu, khi ghi một phần từ vào từ đọc ra không sửa được, ghi lại dữ liệu sai kèm ECC mới (biến lỗi đã
  phát hiện thành dữ liệu sai im lặng). Đã sửa: không ghi; có kịch bản và lỗi chèn kiểm.
- `flow/yosys/area_csv.py` không đếm flip-flop có enable (`edfxtp`): PicoRV32 hiện 190 thay vì 1 458 flip-flop. Đã
  sửa; các CSV diện tích cũ (thiết kế chỉ dùng flip-flop reset bất đồng bộ) không đổi từng byte.

**Giới hạn:** chỉ mô phỏng RTL, bộ nhớ hành vi, không layout; bộ nhớ khởi động không được bảo vệ; là trình diễn,
không phải kiểm chứng CPU; CPU không được truy cập bộ nhớ TRIAD trong lúc xuất chữ ký (firmware tuân theo, phần
cứng không cưỡng chế).

**Tài liệu:** paper 9 trang (đoạn "System demonstration" trong mục VII), web mục 15 ở hai ngôn ngữ (có nhật ký UART),
slide 27 trang (thêm slide 16), `docs/claims.yaml` (`L3-soc` = measured; không còn tuyên bố nào ở trạng thái
planned), `AGENTS.md`, `README.md`, `docs/env/ENVIRONMENT.md`.

## 2026-11-30 — Pha 6 (TRIAD-L): scrub qua cổng đọc thứ hai, phân biệt cứng/mềm, chuyển sang từ dự phòng; mô hình vòng đời

Mức tuyên bố: **mức 3 (tích hợp, không nhận mới)**. Cổng tính mới chạy ngày 2026-11-29 (8 truy vấn, 9 công trình
thêm vào mục 2.4 của `docs/08_prior_art_survey.md`): mọi cơ chế đều đã có công trình trước. Đặc tả và kết quả:
`docs/10_infield.md`; mô hình vòng đời: mục cuối của `docs/07_reliability.md`.

**Thiết kế.** File mới cạnh lõi không đổi: `rtl/triad_ldp.v` (bản sao `triad_datapath` + đường đọc cổng 1 + cổng
chuyển từ dự phòng), `rtl/scrub_ctrl.v`, `rtl/triad_mem2.v`, `rtl/triad_life_top.v`. Bộ scrub đọc qua cổng 1 của
macro, ghi lại qua cổng 0 khi người dùng rỗi, đọc lại để phân biệt cứng/mềm, chuyển từ có lỗi cứng sang từ dự phòng
trống, đếm số từ còn nhờ ECC mỗi lượt và so với K. Một quy tắc `dirty` (người dùng ghi vào địa chỉ đang scrub thì bỏ
kết quả, đọc lại) xử lý cả ba tranh chấp. Người dùng không bao giờ bị chặn.

**Kết quả (RTL cuối)**
| Nội dung | Kết quả | Nguồn |
|---|---|---|
| Không bật scrub so với wrapper gốc | 35 000 bản đồ, 4 cấu hình, 0 sai khác, cùng số chu kỳ | `results/verification/rtl_life_transparency.csv` |
| Lượt scrub yên tĩnh so với `model/triad/scrub.py` | 75 006 lượt, 30 000 chip, 3 cấu hình, 0 sai khác | `results/verification/rtl_mass_life.csv` |
| Lưu lượng ngẫu nhiên chạy cùng scrub | 60 000 đợt, 39 171 850 lần đọc đúng, 0 lỗi không sửa được | cùng file |
| Test có hướng / lỗi chèn / lint | 19/19 ở hai bề rộng từ; 16/16; 0 cảnh báo | `life_directed.csv`, `life_mutation.csv` |
| Diện tích cell | 117 389 so với 104 645 µm² (+12 744, +12,2 %) | `results/ppa/synth_life.csv` |
| Layout `p6_l2`, 20 ns | setup/hold đạt 9 góc (+1,65 / +0,10 ns); cổng 1 dư ≥ 9,28 ns; routing, LVS, antenna, DRC (macro trừu tượng) 0; GLS không SDF 7/7 | `results/asic/p6_l2/` |
| Vòng đời, die sạch, K = 8, H = 2, trên 100 000 die | chỉ ECC 637; TRIAD-L 82; BIST lại 30 ngày 2; BIST mỗi năm 53; TRIAD-L + BIST mỗi năm 1 | `results/lifecycle/` |

**Điều đã tìm ra**
- `p6_l1` trượt setup 2,12 ns ở góc chậm nhất: tín hiệu cho phép ghi lại đi qua bộ so địa chỉ rồi lại chọn địa chỉ
  vào bảng lái cột. Sửa hai dòng RTL (chọn bằng `req_en`), chạy lại toàn bộ kiểm chứng, `p6_l2` đạt. Dùng 2 lần chạy.
- Hai lỗi chèn ban đầu không bị bắt chỉ ra chỗ hở của bộ test (không phải của thiết kế); đã thêm test t14, t16.
- Scrub đơn thuần không đổi sự kiện lỗi cứng nào. TRIAD-L giúp 24 lần ở H = 1 nhưng chỉ 1,7 lần ở H = 8 (hết hai từ
  dự phòng). BIST lại lúc khởi động (phần cứng có từ pha 1) mạnh hơn nhiều vì dùng được 32 mục lái cột; TRIAD-L có
  ích nhất khi hệ ít khởi động lại.
- Die đã có từ nhờ ECC từ lúc sản xuất (Öhler d2, 4 khuyết tật) được lợi ít: 812 / 555 / 199 ở H = 2, và BIST lúc
  khởi động loại 178 die trên 100 000 vì vượt K.

**Giới hạn:** layout còn vi phạm slew (605 / 10 995), fanout (2 798), max cap (22 / 37) và 568 lỗi Magic bên trong
macro, không phải sạch sign-off; công suất ước lượng không vector tăng từ 10,9 lên 19,5 mW; GLS không có trễ; chỉ lỗi
stuck-at và lật bit; `stat_ecc_field` chỉ đếm lỗi cứng đang lộ ra; không lái lại cột dự phòng khi chạy; chưa có scrub
cho TRIAD-M; mọi tốc độ trong mô hình vòng đời là giả định và mô hình không nối với RTL.

**Tài liệu:** paper 9 trang (mục VII, Bảng XII), web mục 14 ở hai ngôn ngữ, slide 26 trang (thêm slide 14, 15),
`docs/claims.yaml` (`L3-infield` = measured), `AGENTS.md`, `README.md`. Tổng 138 test Python đạt.

## 2026-11-28 — Pha 5b: P&R hệ ba bộ nhớ bằng LibreLane (3 lần chạy; đạt timing ở 21 ns, chưa sạch sign-off)

Người dùng duyệt tối đa 3 lần chạy. Cấu hình: `flow/librelane/triad_multi_top/` (thiết lập của `p4_ll8`), die
1280 × 1600 µm, macro 512 từ ở trên (N), hai macro 256 từ ở dưới (FS) để chân dữ liệu của cả ba hướng vào vùng
logic ở giữa. Mỗi lần chạy mất 42–57 phút. Bảng từng lần: `results/asic/librelane_multi_run_table.csv`; lần được
dùng trên paper/web: `results/asic/CURRENT_MULTI` = `p5_m3`.

| Lần | Thay đổi | Clock | Setup max_ss / nom_ss / min_ss (ns) | Hold xấu nhất (ns) | Routing / LVS / antenna / DRC (macro trừu tượng) |
|---|---|---|---|---|---|
| `p5_m1` | thiết lập `p4_ll8`, floorplan mới | 20 ns | −0,344 / +0,275 / +0,942 | −0,728 (removal của `rst_n`) | 0 / 0 / 0 / 0 |
| `p5_m2` | margin setup của resizer 0,6/0,9; `constraints.sdc`: nhả reset ở nửa chu kỳ | 20 ns | −0,435 / +0,197 / +0,865 | +0,105 | 0 / 0 / 0 / 0 |
| `p5_m3` | chỉ đổi clock | 21 ns | +0,630 / +1,323 / +1,976 | +0,098 | 0 / 0 / 0 / 0 |

**Điều đã tìm ra (tự đọc báo cáo STA và log resizer)**
- Đường tới hạn ở 20 ns: flip-flop `bist_busy` → bộ chọn địa chỉ → mux bảng lái cột 32 mục của bộ nhớ 512 từ →
  `din` của macro 512 từ. Cây clock lệch 1,45–1,66 ns giữa flip-flop (4,6 ns) và chân clock của macro (3,2 ns) ở
  góc chậm, ăn vào đúng đường này. Lõi cũ không phải chỗ nghẽn (đường thanh ghi–thanh ghi xấu nhất +0,66 ns).
- Margin của resizer không có tác dụng: cả hai lần `repair_timing -setup` đều báo "No setup violations found" dù
  nạp đủ 9 góc, tức ước lượng trước định tuyến lạc quan hơn 1,3 ns so với trích xuất ở góc max_ss.
- Vi phạm hold ở `p5_m1` toàn bộ là phép kiểm removal từ cổng `rst_n` (clock vào flip-flop trễ 4,5 ns ở góc chậm,
  trong khi SDC mặc định giả định reset tới sau 4 ns). `p4_ll8` qua cùng phép kiểm với +0,35 ns vì cây clock
  ngắn hơn 0,9 ns. Từ `p5_m2`, SDC ghi rõ giả định: reset được nhả ở nửa chu kỳ sau sườn lên (bộ đồng bộ reset
  chạy sườn xuống); mọi dòng khác giống `base.sdc` của LibreLane 3.0.17. **Đây là khác biệt ràng buộc so với
  layout một bộ nhớ và được ghi trong paper, web, sổ tuyên bố.**

**Kết quả `p5_m3` (21 ns, 47,6 MHz)**: setup/hold đạt ở cả 9 góc (xấu nhất +0,63 / +0,10 ns; chu kỳ nhỏ nhất
20,37 ns); đường ghi/đọc qua macro xấu nhất +0,63 / +9,46 ns; removal/recovery của `rst_n` ≥ +5,33 / +4,92 ns;
routing 0, LVS 0, antenna 0/0, KLayout DRC 0, Magic DRC 0 khi trừu tượng macro (1 138 lỗi `nwell.4` bên trong ba
macro); GLS chức năng không SDF trên netlist sau định tuyến: 4/4 (`results/asic/p5_m3/gls_functional.txt`).
**Còn mở:** max slew 578 (điển hình) / 14 916 (góc chậm, 98 % là chân diode hoặc chân có gắn diode), fanout 4 678,
max cap 86 / 106. Công suất không vector 25,3 mW ở góc điển hình. Die 2,05 mm², 94 131 cell chuẩn.

**Giới hạn:** không đạt 20 ns ở góc chậm nhất (thiếu 0,34–0,44 ns); mô hình timing macro chỉ có góc điển hình;
GLS không có trễ; chưa thử sửa cây clock hay pipeline đường ghi (cần đổi RTL và chạy lại toàn bộ hồi quy).
Script xuất báo cáo (`export.sh`, `drc_blackbox.sh`, `macro_paths.sh`, `tools/sta_summaries.py`) nay nhận tham số
thiết kế; với mặc định chúng cho lại đúng từng byte các CSV của `p4_ll8`.


## 2026-11-28 — Pha 5 (TRIAD-M): ba bộ nhớ dùng chung lõi tự sửa, từ dự phòng gộp, K toàn chip (chưa P&R)

Đặc tả: `docs/09_multi_memory.md`. Mức tuyên bố: kỹ thuật (mức 2); dùng chung bộ phân tích và dùng chung phần tử
dự phòng đều đã có công trình trước. Commit pha 4b: `eb07dfc`.

**Thiết kế.** Các bộ nhớ (512 + 256 + 256 từ, 24 bit dữ liệu, macro 32×512 và 32×256 có sẵn) được xếp vào một
không gian địa chỉ ảo 1024 từ. Lõi (`bisr_ctrl`, `mbist_march`, `alloc_enum`, `alloc_dp`) dùng lại **nguyên văn**
trên không gian đó (64 cửa sổ 16 từ). Phần mới: `rtl/triad_multi_top.v` (giải mã địa chỉ, cổng người dùng riêng
từng bộ nhớ), `rtl/triad_mdp.v` (datapath từng bộ nhớ, không chứa từ dự phòng), `rtl/spare_pool.v` (R từ dự phòng
gộp, gắn địa chỉ ảo). Mô hình vàng = `hwmodel.allocate` trên bộ nhớ ảo (`model/triad/multimem.py`).

**Kết quả**
| Nội dung | Kết quả | Nguồn |
|---|---|---|
| Mô hình gộp so với ILP, bộ giải phân vùng, vét cạn (có cột dự phòng lỗi) | 6 test mới đạt; tổng 117 test | `model/tests/test_multimem.py`, `test_hwmodel.py` |
| RTL so với mô hình, Verilator | 50 000 chip, 0 sai khác (512+256+256: R=2 20 000, R=4 5 000; 256+256 NBG=6: 5 000; một bộ nhớ: 20 000) | `results/verification/rtl_mass_multi.csv` |
| Một bộ nhớ: `triad_multi_top` so với `triad_bisr_top` trên cùng vector | cùng quyết định, cùng 665 057 554 chu kỳ | như trên |
| cocotb | 10/10 test có hướng; 24 chip ngẫu nhiên ở 3 cấu hình | `tb/regress_multi.sh` |
| Lỗi cố ý chèn vào 3 file mới | 13/13 bị phát hiện | `tb/mutation_multi.sh` |
| Lõi không đổi | `area.rpt` của 4 cấu hình giống từng byte trước/sau; `tb/mass.sh 100000 20000` cho lại đúng `rtl_mass.csv` (trừ cột coverage); regress 6/6 + 10/10 ×3; 21/21 lỗi chèn | `build/tmp/p5_netlist/` (mirror) |
| Bộ đếm 7 bit của `alloc_enum` | nới theo cửa sổ (không đổi với cửa sổ ≤ 64 từ); 201 bản đồ cửa sổ 128 từ: 7 → 0 sai khác | `results/verification/window128_fixed.csv` |
| Gộp so với chia, n90 (số khuyết tật cả chip ở tỉ lệ sửa 90 %), 10 000 bản đồ mỗi điểm, K = 0 | Öhler d2: độc lập 2+2+2 → 2,0; độc lập 4+2+2 → 5,4; gộp 6 → 6,6; gộp 8 → 8,7. DATE'06 ma trận: 18,1 / 22,4 / 28,6 / 34,2 | `results/multimem/yield.csv` |
| Như trên, K = 8 (chia 4+2+2) | Öhler d2: độc lập 4+2+2 → 6,9; gộp 6 → 8,4; gộp 8 → 11,2 | như trên |
| Diện tích cell sau tổng hợp (không tính bộ nhớ), 512+256+256 | gộp R=2: 172 898 µm²; R=4: 197 856; R=6: 227 824. Ba wrapper độc lập R=2 mỗi cái: 329 507 | `results/ppa/synth_multi.csv` |
| Diện tích theo số bộ nhớ, R=2 | 256: 104 744; 256+256: 131 597; 4×256: 183 393 (mỗi bộ nhớ 256 từ thêm khoảng 26 000 µm², so với 104 645 cho một wrapper riêng) | như trên |

**Diễn giải trung thực.** Gộp không bao giờ kém hơn chia (hiển nhiên về toán; đã kiểm trên từng bản đồ). Mức lợi
phụ thuộc hỗn hợp lỗi: lớn khi có lỗi đường, vì một lỗi word-line làm hỏng 4 từ của macro 512 từ (mux cột 4) và 2
từ của macro 256 từ, nên phương án độc lập 2+2+2 gần như không chịu được lỗi hàng ở bộ nhớ 512 từ. So sánh công bằng
hơn là với 4+2+2: gộp 6 từ vẫn hơn độc lập 8 từ ở mọi hỗn hợp (gen_tables kiểm điều này trước khi cho paper viết).
Cột dự phòng coi là không lỗi trong thí nghiệm này, như ở giao thức một bộ nhớ.

**Sửa mô hình.** `hwmodel.signature` trước đây xếp địa chỉ từ dự phòng tăng dần, còn phần cứng giữ theo thứ tự cấp
phát (phân vùng từ cuối về đầu; trong một cửa sổ: từ xung đột trước, rồi từ một lỗi). Test cũ chỉ có một từ dự
phòng nên không lộ. Nay `HwResult.spare_order` ghi thứ tự cấp phát và `signature` dùng nó; có test mô hình và test
cocotb so từng bit.

**Giới hạn.** Mọi bộ nhớ cùng bề rộng từ; kích thước phải lấp đầy không gian địa chỉ luỹ thừa của 2; BIST tuần tự
và khoá mọi cổng người dùng; **chưa P&R** hệ ba macro (mới mô phỏng và tổng hợp); chưa có kiểm hình thức riêng cho
`spare_pool` (lõi dùng lại nên các kết quả hình thức cũ vẫn áp dụng cho lõi). GDS `p4_ll8` được dựng từ RTL trước
khi nới bộ đếm; báo cáo tổng hợp của cấu hình layout không đổi từng byte, nhưng chưa chạy lại P&R.

### Việc tiếp theo
Quyết định có P&R hệ ba macro (LibreLane, giới hạn số lần chạy) hay sang pha 6 (TRIAD-L, cần cổng tính mới trước).

## 2026-11-27 — Pha 4b: rà soát trực tiếp paper/web/slide, sửa lỗi và bổ sung bằng chứng

Lý do: trước khi sang pha 5, dựng lại paper và web rồi xem bản dàn trang; phát hiện lỗi hiển thị, số liệu cũ và
ba chỗ thiếu bằng chứng. Mọi con số mới đều đi qua script và file trong `results/`.

**Số liệu đã sửa (sai ở bản pha 4)**
- `sta_checks_summary.csv` của `p4_ll8`: script xuất cũ tìm tiêu đề `max cap` trong khi báo cáo ghi `max capacitance`,
  nên đếm max cap = 0 và cộng nhầm 30 dòng đó vào fanout (2 580). Đúng là **fanout 2 550, max cap 30** ở góc điển
  hình (57 ở góc chậm). `tools/sta_summaries.py` thay đoạn awk, sinh thêm `sta_checks_corners.csv` (cả 9 góc) và
  `macro_paths.csv`, và dừng nếu số đếm khác `metrics.json` của LibreLane.
- Câu "khoảng 95 % chân vi phạm slew nằm trên cell do luồng chèn" không có số liệu đỡ; thay bằng số đếm được: 4 696
  chân diode + 4 075 chân có gắn diode trong 9 032 (97 %), không nêu nguyên nhân.
- "Critical path 20,00 ns" trên web thực ra là chu kỳ clock; nay là "chu kỳ nhỏ nhất đạt setup ở mọi góc" = 19,37 ns.
- Bảng diện tích theo module: `word_class` bị ghi −1 và tên thô của Yosys do regex vướng dấu nháy trong tên; nay
  `flow/yosys/area_csv.py` đọc đúng (1 724 µm² × 17), thêm cột `instances`, và kiểm tổng diện tích × số lần = TOTAL.
  Các dòng khác của `results/ppa/synth_sweep.csv` không đổi.

**Phát hiện mới: RTL sai ở PBITS = 1 (2 phân vùng × 128 từ)**
- `rtl/alloc_enum.v` đếm số từ xung đột và số từ một lỗi của một phân vùng bằng bộ đếm 7 bit. Khi cả 128 từ của
  phân vùng đều là từ xung đột, bộ đếm quay về 0 và bộ phân tích coi bộ nhớ là sửa được.
- Đo: 7 trong 201 bản đồ (`results/verification/window128_check.csv`) bị bộ phân tích nhận dù không sửa được; cả 7
  đều bị lượt verify cuối loại (`bist_pass` = 0, mã lỗi 2 thay vì 1). Tức là kết luận cuối vẫn an toàn nhưng
  bộ phân bổ không còn chính xác ở cấu hình này.
- Phạm vi hỗ trợ: **mỗi phân vùng tối đa 64 từ** (PBITS ≥ 2 với 256 từ; `docs/05_architecture.md` vốn ghi PBITS
  2..4). Layout, mọi hồi quy và cấu hình 4096 từ (phân vùng 16 từ) không bị ảnh hưởng. Điểm 2 phân vùng đã bỏ khỏi
  bảng quét diện tích trên paper/web/slide. **Chưa sửa RTL** (RTL của layout giữ nguyên); việc sửa bề rộng bộ đếm
  để vào lượt sửa RTL của pha 5, khi đằng nào cũng phải chạy lại toàn bộ hồi quy.

**Bằng chứng bổ sung**
| Nội dung | Kết quả | Nguồn |
|---|---|---|
| Thời gian BIST (chu kỳ, từ `bist_start` tới `bist_done`), 256×24, 6 nền dữ liệu, R = 2 | bộ nhớ sạch / có lỗi sửa được / không sửa được: 4 phân vùng 80 680 / 123 980 / 42 278; 8 phân vùng 84 556 / 131 732 / 46 154; 16 phân vùng 92 308 / 147 236 / 53 906 | `results/verification/bist_time.csv`, `tb/bist_time.sh` |
| Thời gian không phụ thuộc bản đồ lỗi | trong mỗi lớp min = max trên 1 000 bản đồ (20 bản đồ với 4096×32) | như trên |
| 4096×32, 1 nền dữ liệu | 616 452 / 1 146 884 / 514 050 chu kỳ | như trên |
| Cái giá của pipeline (RTL pha 1 `bfc05d1` so với hiện tại, 16 phân vùng) | sửa một bộ nhớ có lỗi: 123 588 → 147 236 chu kỳ (+19,1 %); ở clock của layout 4,94 ms (40 ns) → 2,94 ms (20 ns); diện tích 94 427 → 104 645 µm² (+10,8 %); FF 1 070 → 1 246; độ trễ đọc 2 → 3 sườn clock | `bist_time.csv`, `results/ppa/synth_sweep_phase1.csv`, `results/ppa/synth_sweep.csv` |
| Timing từng góc và đường qua macro | bảng 9 góc; ghi setup xấu nhất 3,45 ns, đọc setup xấu nhất 9,43 ns, ghi hold xấu nhất 0,65 ns | `results/asic/p4_ll8/macro_paths.csv`; tái lập bằng `flow/librelane/macro_paths.sh` (cho ra file giống hệt) |
| Diện tích 4096×32 theo module | tổng 620 837 µm²; lớn nhất là `triad_datapath` 270 775 và `alloc_dp` 249 613 | `results/ppa/synth_large.csv` |

**Paper, web, slide**
- Paper (7 trang): sửa ba chỗ "imes"; tên tác giả, đơn vị, lời cảm ơn; mục II nêu Lean kèm bảng định lý ↔ tên định lý
  Lean; bảng so với công trình trước; bảng thời gian test, bảng cái giá của pipeline, bảng timing theo góc; mọi số
  ở mục Area và Physical design nay lấy qua `\num` (136 khoá mới trong `paper/gen_tables.py`).
- Web: tên luồng lấy từ dữ liệu (LibreLane 3.0.17); bảng sign-off có max cap mở; thêm bảng vi phạm theo góc, bảng
  đường qua macro, bảng thời gian BIST, bảng pipeline, bảng 4096×32, bảng Lean, mục tài liệu tham khảo sinh từ
  `refs.bib`, chú giải cho biểu đồ, liên kết tới kho mã và PDF, tên tác giả ở chân trang; sửa bảng 4096×39 và hai
  lỗi trên điện thoại. Kiểm bằng ảnh chụp từng mục ở hai ngôn ngữ, desktop và 390 px (`site/scripts/screens_sections.mjs`).
- Slide: viết lại 21 slide, mọi số đọc từ `paper/gen/numbers.tex`; đã xem bản dựng qua LibreOffice.
- `README.md` viết lại làm trang đầu của kho.
- Sổ tuyên bố: thêm `L2-testtime`; sửa caveat của `L2-gds`, `L2-large`, `L2-area`, `L2-rtl-model`.

**Cổng tính mới trước pha 5** (ghi ở mục 2.3 và 5 của `docs/08_prior_art_survey.md`): cơ chế gộp phần tử dự phòng
giữa các bộ nhớ đã có (bằng sáng chế Qualcomm US 9,230,691; nhóm Synopsys Armenia 2017). Chưa thấy công trình nào
phân bổ chính xác chung từ dự phòng gộp và ngân sách ECC toàn chip. TRIAD-M vì vậy là đóng góp kỹ thuật (mức 2);
phần mức 1 chỉ là Mệnh đề 8 áp cho nhiều bộ nhớ.

**Giới hạn còn lại:** tên có dấu của tác giả và giảng viên hướng dẫn trên bản tiếng Việt của web là do tôi suy ra
từ bản không dấu, cần người dùng xác nhận; RTL chưa có chốt chặn tham số cho giới hạn 64 từ; các giới hạn của pha 4
(chưa sạch sign-off, macro chỉ có mô hình góc điển hình, GLS không SDF) giữ nguyên.

### Việc tiếp theo
Pha 5 (TRIAD-M): đặc tả ba bộ nhớ khác cỡ dùng chung một bộ phân tích, từ dự phòng gộp và K toàn chip; mô hình
vàng + oracle; RTL (kèm sửa bề rộng bộ đếm của `alloc_enum`); hồi quy đầy đủ; tổng hợp và P&R.

## 2026-11-27 — Pha 4 (LibreLane, clock 20 ns): timing đạt ở cả 9 góc, DRC/LVS/antenna bằng 0; slew và fanout còn khác 0

**Công cụ.** LibreLane 3.0.17 (PyPI 2026-10-26), venv riêng `~/work/eda-tools/venv-librelane`, chạy qua Docker
(image ghim digest), PDK riêng `~/work/eda-tools/pdk-librelane` (không đụng `~/.ciel`). Cài lại bằng
`tools/setup/08_librelane.sh`; cấu hình ở `flow/librelane/triad_bisr_top/`; chạy `bash flow/librelane/run.sh <tag>`.

**Cổng GF.** 8 lần chạy đầy đủ (ngân sách ban đầu 8, nới lên 10 sau khi sửa RTL; bảng từng lần ở
`results/asic/librelane_run_table.csv`). Bảy lần đầu chỉ chỉnh luồng và dừng ở setup −1,33 ns (góc chậm). Lần thứ
tám (`p4_ll8`) sửa hai đường dài trong RTL: chốt kết quả phân loại từ khi quét cấp từ dự phòng (mỗi từ hai chu kỳ)
và chốt địa chỉ của bộ March. Kết quả sửa lỗi không đổi, chỉ số chu kỳ đổi.

| Hạng mục | `p4_ll8` | Nguồn trong `results/asic/p4_ll8/` |
|---|---|---|
| Vi phạm định tuyến | 0 | `metrics.json` |
| DRC KLayout | 0 | `drc.klayout.lyrdb` |
| DRC Magic | 568, đều là `nwell.4` bên trong macro; 0 khi trừu tượng hoá macro | `drc.magic.rpt`, `drc_blackbox.rpt` |
| LVS | 0 | `triad_bisr_top.lvs.rpt` |
| Antenna | 0 | `antenna_summary.rpt` |
| Setup, 9 góc | đạt; xấu nhất +0,63 ns (ss 100 °C 1,60 V, RC max) | `timing_corners.csv` |
| Hold, 9 góc | đạt; xấu nhất +0,05 ns (ff, RC max) | `timing_corners.csv` |
| Đường ghi vào macro | setup xấu nhất +3,45 ns, hold xấu nhất +0,65 ns | `macro_path_groups.rpt` |
| Đường đọc từ macro (nửa chu kỳ) | setup xấu nhất +9,43 ns, hold xấu nhất +8,75 ns | `macro_path_groups.rpt` |
| Max slew | **9 032** ở góc chậm RC max, 753 ở góc điển hình | `sta_*/checks.rpt`, `sta_checks_summary.csv` |
| Max fanout (giới hạn 10) | **2 550** ở mọi góc | `sta_checks_corners.csv` |
| Max cap | **57** ở góc chậm, **30** ở góc điển hình (bản đầu ghi 0 do lỗi parser, sửa ở pha 4b) | `sta_checks_corners.csv` |
| Sụt áp IR | trung bình 20 µV, xấu nhất 0,48 mV | `irdrop.rpt` |
| Công suất (ước lượng không vector) | 10,9 mW góc điển hình; 12,7 mW cao nhất trong 9 góc; có tính macro | `sta_*/power.rpt` |
| Die / mật độ | 0,936 mm², 45,5 % | `metrics.json` |

Kiểm chứng trên RTL cuối: 182 000 bản đồ, 0 sai khác (bốn cấu hình cũ giống pha 1 ở mọi cột trừ chu kỳ và
coverage); cocotb 6/6 và 10/10 × 3; 21/21 lỗi chèn bị bắt; lint 0 cảnh báo; formal roundtrip và dp 4 phân vùng đạt
và dp 8 phân vùng, steer (chặn độ sâu 11) cũng đạt;
GLS không trễ trên netlist `p4_ll8`: 8/8. Diện tích cell (Yosys): 104 645 µm², 1 246 FF; 4096×32: 620 837 µm²,
10 598 FF. Thời gian BIST (đo lại ở pha 4b, chỉ tính từ `bist_start` tới `bist_done`): bộ nhớ sạch 92 308 chu kỳ, bộ nhớ có
lỗi sửa được 147 236; hai con số ghi ở bản đầu (93 337 và 148 265) gồm cả phần ghi/đọc 256 từ của testbench.

**Giới hạn phải nói rõ**
- **Chưa sạch sign-off:** max slew, max fanout và max cap còn khác 0. Ở góc chậm, 4 696 trong 9 032 chân vi phạm
  slew là chân của diode antenna và 4 075 chân nữa là chân có gắn diode (cộng lại 97 %); không khẳng định nguyên
  nhân. (Bản đầu ghi "khoảng 95 % nằm trên cell do luồng chèn sau cùng", câu đó không có số liệu đỡ, đã sửa ở pha
  4b.) Chưa thử thêm cách khắc phục (còn 2 lần chạy trong ngân sách).
- **Thư viện định thời của macro chỉ có góc TT và là mô hình giải tích của OpenRAM** (clk → dout 0,34–0,48 ns);
  nó được dùng cho cả chín góc. Vì vậy slack của các đường qua macro ở góc chậm là lạc quan. Con số dùng được: đường
  đọc còn dư khoảng 9,4 ns trong nửa chu kỳ 10 ns, tức chịu được thời gian truy cập thật của macro tới cỡ đó.
- **GLS có trễ SDF chưa làm được.** Icarus không chú giải được netlist này (flip-flop UDP của sky130 kẹt ở X khi bật
  `specify`; mục SDF của macro có tên escape bị từ chối). Một lần chạy trước đó trên `p4_ll6` báo đạt nhưng có
  31 414 cảnh báo đường không khớp, nên tôi không tính là bằng chứng. Lệnh thử lại: `bash tb/gls.sh p4_ll8 librelane sdf`.
- Hai lần thử chiến lược tổng hợp ưu tiên trễ (ll4, ll7) không định tuyến được trên die này.
- `results/asic/CURRENT` = `p4_ll8`; web và paper đã chuyển sang layout này. **Slide chưa cập nhật** (để pha 8).

### Việc tiếp theo
Pha 5 (TRIAD-M, nhiều bộ nhớ): chạy cổng tính mới trước, rồi mô hình vàng, RTL, P&R.

## 2026-11-26 — Pha 3 (tham số hoá RTL + pipeline): xong, 50 MHz đạt ở góc chậm cho logic wrapper

**Tham số hoá (3a).** RTL nhận `AW`, `DW` (24 → mã (30,24); 32 → mã (39,32)), `PBITS`, `R`, `NBG`. Bộ nhớ nằm sau
`rtl/triad_mem.v` (macro sky130 cho 256×24, còn lại là `triad_mem_generic`). `model/triad/ecc.py` sinh cả hai mã;
`rtl/ecc30_24.v` sinh lại giống từng byte. Trước khi thêm pipeline, bốn cấu hình cũ cho **đúng số chu kỳ** của
`results/verification/rtl_mass.csv` pha 1 trên 160 000 bản đồ (tức không đổi hành vi).

**Pipeline (3b–3d).** Bộ liệt kê `alloc_enum` thành bốn tầng (tuỳ chọn → phân loại từng từ → đếm → cập nhật);
phép "có ≥ 2 bit lỗi" đổi từ `v & (v-1)` sang cây cân bằng; đầu ra bộ nhớ được chốt trước khi lái ngược + giải mã.
Dữ liệu đọc hợp lệ sau **ba** sườn clock (trước là hai). Kết quả sửa lỗi không đổi; chỉ số chu kỳ đổi.

| Hạng mục | Kết quả | Nguồn |
|---|---|---|
| Hồi quy Verilator, 6 cấu hình | 182 000 bản đồ, 0 sai khác (256×24: 160 000; 256×32: 20 000; 4096×32: 2 000) | `results/verification/rtl_mass.csv` |
| Bốn cấu hình cũ | mọi cột trừ số chu kỳ và coverage giống pha 1 | như trên |
| cocotb / mutation / lint | 6/6 datapath, 10/10 × 3 cấu hình; 19/19 lỗi chèn bị bắt; 0 cảnh báo `-Wall` ở 3 cấu hình | `results/verification/summary.yaml` |
| Hình thức | ecc, ecc39 (mới), roundtrip, dp 4 phân vùng và 8 phân vùng (R = 2), steer (vẫn chặn độ sâu): đạt trên RTL mới | `formal/run.sh` |
| Layout 20 ns (OpenLane 1, tag `p3d1_20ns`) | setup góc chậm ss 100 °C 1,60 V: +1,24 ns (RC max); hold xấu nhất +0,11 ns | `results/asic/p3d1_20ns/` |
| Cùng lần chạy | định tuyến 0, LVS 0, DRC 0 khi trừu tượng hoá macro; antenna 2 chân + 2 net; slew 347; fanout 1766 | như trên |
| GLS trên netlist đó (không SDF) | 8/8 | `tb/gls.sh p3d1_20ns` |
| Diện tích cell 256×24 (Yosys) | 103 562 µm², 1 235 FF (pha 1: 94 427 µm², 1 070 FF; +9,7 %) | `results/synth/area_a8d24p4r2.rpt` |
| Diện tích cell 4096×32, 256 phân vùng, R = 8 | 619 301 µm², 10 583 FF, không tính bộ nhớ | `results/synth/area_a12d32p8r8.rpt` |
| Thời gian BIST (16 phân vùng, 6 nền) | bộ nhớ sạch 77 673 → 93 337 chu kỳ (+20 %); một bản đồ sửa được 124 361 → 147 753 (+19 %) | đo bằng bộ mô phỏng hồi quy, vector ở `build/dur/` (mirror) |

**Giới hạn phải nói rõ**
- **Macro SRAM không có cung định thời trong STA** (hộp đen, cả ở try15 lẫn lần chạy này). Con số 50 MHz chỉ đúng cho
  đường logic–logic của wrapper; đường đọc (dout → thanh ghi) và ghi (thanh ghi → chân macro) chưa được kiểm định
  thời. Việc nạp thư viện `.lib` của macro vào STA là việc của pha 4.
- Lần chạy 20 ns chưa sạch sign-off (antenna, slew, fanout như bảng); `results/asic/CURRENT` **vẫn là try15**, nên
  web, paper và slide vẫn hiện layout 40 ns và diện tích của RTL trước pipeline (commit 16c3e83). Sẽ thay đồng loạt
  ở pha 4 cùng layout mới; bảng quét diện tích `results/ppa/synth_sweep.csv` cũng chưa chạy lại.
- 4096×32 chỉ có RTL, mô phỏng và tổng hợp; không có layout. Trong 619 301 µm²: đường dữ liệu 2,7·10⁵ (bảng lái
  cột 256 × 14 bit), bảng lựa chọn của quy hoạch động 2,5·10⁵ (9 216 FF) — hai bảng này là ứng viên chuyển sang SRAM.
- Vector của `tb/mass.sh` phụ thuộc số mảnh (đối số thứ 4); kết quả pha 1 dùng 10, nay là mặc định.
- Coverage của ba lượt hồi quy cuối được chạy trên bản sao RTL, đường dẫn trong file coverage được đổi tên lại về `rtl/`.
- Chưa đo lại "bản đồ ngẫu nhiên bắt được bao nhiêu lỗi chèn" cho 19 lỗi hiện tại (pha 1: 13/16).

### Việc tiếp theo
Pha 4: LibreLane, nạp `.lib` của macro vào STA, đưa antenna/slew/fanout về 0 hoặc ghi số còn lại; sau đó cập nhật
web, paper, slide sang layout mới.

## 2026-11-25 — Pha 2 (lý thuyết + Lean 4): các mốc L1–L5 xong, không có `sorry`

- `lean/` (Lean 4.36.0, Mathlib v4.36.0), 1 421 dòng. `bash lean/check.sh` build, từ chối `sorry` và in tiên đề
  của 19 định lý chính: chỉ `propext`, `Classical.choice`, `Quot.sound` (`results/lean/axioms.txt`).
- L1 `Triad/Basic.lean`, `Bound.lean`: định nghĩa bài toán, Bổ đề 2 (must-repair, cả hai dạng K ≥ 1 và K = 0).
- L2 `Bound.lean`, `Tight.lean`: Định lý 3 — chặn trên R + S(R+K) + K, tính đúng của các bước rút gọn (hai
  chiều, cho cột và cho từ), và một bộ nhớ đạt đúng chặn trên khi S ≥ 1 hoặc K ≥ 1. Cổng GL: đạt.
- L3 `Exact.lean`, `Search.lean`: Bổ đề 4, Định lý 7 (dạng quyết định và dạng tối ưu), Định lý 6 (mọi cách
  sửa đều chứa một lá không xung đột của cây tìm kiếm, với mọi quy tắc chọn xung đột), đẳng thức tập hợp
  đứng sau Bổ đề 5. **Chưa hình thức hoá:** số lá ≤ 3^(R+S) và bước "lấy lợi ích lớn nhất trước là tối ưu".
- L4 `Partition.lean`: Mệnh đề 8 với giới hạn cột riêng cho từng phần, nên cũng là phát biểu cần cho nhiều
  bộ nhớ không đồng nhất (pha 5). Bản thân quy hoạch động vẫn chỉ được kiểm trên RTL (4 và 8 phân vùng).
- L5 `Hardness.lean`: ba phép quy dẫn của Định lý 1 đúng theo cả hai chiều. **Không hình thức hoá** các lớp
  độ phức tạp; tính NP-khó của CBVC và Vertex Cover lấy từ tài liệu.
- Không có gì nối định nghĩa trong Lean với mô hình Python hay RTL ngoài các test.
- `docs/04_theory.md` mục 8: bảng đối chiếu phát biểu ↔ định lý Lean và các chỗ khác nhau. Sổ tuyên bố:
  bốn tuyên bố mức 1 chuyển sang `lean`; `L2-lean` sang `measured`. Paper (Limitations) và web (mục Theory)
  đã sửa câu "chưa ai rà soát".
- Còn mở của pha 2: người thứ hai rà soát chứng minh viết tay và các phát biểu Lean.

### Việc tiếp theo
Pha 3: tham số hoá RTL (độ rộng địa chỉ, độ rộng mã, ECC (39,32)), gồm cả cấu hình 4096×39 ở mức RTL;
pipeline, mục tiêu ≥ 50 MHz.

## 2026-11-24 — Pha 1 (bằng chứng): hỗn hợp lỗi đã xác minh, khoảng tin cậy, oracle ILP, test có hướng, hình thức

- **Giao thức 10 000 mẫu** chạy lại cho `oehler_d1..d3`, `date06_logic` (cùng `date06`, `mixed`); kết quả ở
  `results/protocol/`. `protocol_report.py` thêm khoảng Wilson 95 % cho tỉ lệ sửa và khoảng bootstrap 95 %
  cho n90 (nửa độ rộng: trung vị 0,04, lớn nhất 0,21 khuyết tật). `kang_*` còn trong `results/` nhưng
  gắn nhãn `unverified` và không còn lên web/paper.
- **Kết quả đổi so với trước** (R = 2, S = 2): với hỗn hợp Öhler (20 % lỗi cả hàng/cột) lợi ích nhỏ hơn
  nhiều so với hỗn hợp tự đặt: d2, n90 = 2,4 (2D chính xác) → 3,9 (K = 8) → 4,1 (16 phân vùng, K = 8).
  Với DATE'06 trên ma trận: 2,8 → 6,6 → 18,7. Bộ tham lam cùng công thức chỉ sửa được 70 % số bộ nhớ mà
  bộ chính xác sửa được ở `date06_logic`, R = 4, K = 2 (các hỗn hợp khác: từ 94 % trở lên). Con số đầu
  trang web đổi từ 9,3 (hỗn hợp tự đặt) sang 4,1 (Öhler d2).
- **Oracle độc lập**: `model/triad/oracle_ilp.py` (quy hoạch nguyên, HiGHS qua scipy, không dùng chung mã
  với các bộ giải). `model/analysis/oracle_sweep.py`: vét cạn mọi bản đồ lỗi 3×3 và 4×3 với 27 cấu hình
  tài nguyên, hai chính sách, cộng 100 000 bản đồ ngẫu nhiên (64×12, 256×30; có và không phân vùng):
  348 832 trường hợp, 0 sai khác (`results/verification/oracle_sweep.csv`).
- **FIT**: mức 1000 FIT/Mbit nay có nguồn (Mitra et al., Computer 2005, đọc bản gốc); dải 2079–4658
  FIT/Mbit cho SRAM bulk 130 nm lấy từ bảng 1 của Autran et al. 2015 **qua đoạn trích của công cụ tìm
  kiếm, chưa mở được PDF**. Thêm tham số upset kép trong cùng từ và bảng độ nhạy
  (`results/reliability/fit_sensitivity.csv`). Nếu 1 % upset lật hai bit cùng từ thì các từ sạch đã góp
  0,077 FIT, lớn hơn 5 từ phụ thuộc ECC: K chặn phần cộng thêm, không chặn tốc độ lỗi của cả bộ nhớ.
- **Test có hướng mới** (cocotb, 10/10 ở cả ba cấu hình): SA0 và SA1 trong cùng một từ, biên ngân sách K,
  lỗi mềm sau khi sửa (từ sạch, từ phụ thuộc ECC khi lỗi cứng đang kích hoạt và khi bị che). Thêm 3 đột
  biến: 16/16 bị phát hiện.
- **Hình thức**: `formal/roundtrip.sby` chứng minh bằng k-quy nạp (không chặn độ sâu, từ trạng thái bất
  kỳ) rằng một từ ghi qua lái cột + ECC, hoặc qua từ dự phòng, đọc lại đúng; phạm vi: một từ, PBITS = 1,
  R = 1. `formal/dp.sby` kiểm `alloc_dp` với mọi đầu vào: tối ưu và các lựa chọn ghi lại đạt đúng tối ưu;
  đạt ở 4 phân vùng (R = 2, R = 4) và 8 phân vùng (R = 2); 16 phân vùng (cấu hình của layout) không ra kết luận sau 50 phút (bộ giải bị dừng), nên cỡ này chỉ được phủ bằng mô phỏng so với mô hình vàng. `steer.sby` cũ (lưu lượng tự do) vẫn
  chỉ tới độ sâu 11.
- Mô hình: 108 test đạt. Sổ tuyên bố: 4 `proof`, 5 `measured`, 6 `partial`, 4 `planned`.
- Paper: phần Evaluation lấy mọi con số từ `results/` qua `paper/gen_tables.py` (711 số), biên dịch được; chưa xem bản PDF đã dàn trang.
- autoMBIST chạy lại xong 14:13 trên sáu hỗn hợp (Öhler d1–d3, DATE06 hai cách hiểu, mixed): 1 200 000 bản đồ, hai bộ giải chính xác khớp trên từng bản đồ.
- 4096×39 với 10 000 mẫu (dải khuyết tật 2–32): `oehler_d2` (khoảng 6 giờ 46 phút) và `mixed` (khoảng
  1 giờ 39 phút) đã xong, nằm trong `results/protocol_large/`, web và paper đọc từ đó. n90 ở R = 8, S = 2:
  `oehler_d2` 2,5 (2D chính xác) → 4,2 (64 phân vùng, K = 0) → 4,9 (16 phân vùng, K = 8); `mixed` 3,1 → 7,6 → 9,8.
- Sự cố 2026-11-24: phiên WSL tự tắt lúc 11:37, lần chạy `date06_logic` cho 4096×39 bị ngắt. Lần chạy
  autoMBIST trước đó cho ra bốn hỗn hợp cũ (có `kang_*`) dù script đã ghi sáu hỗn hợp mới; chưa rõ nguyên nhân,
  nhiều khả năng tiến trình khởi động trước khi script được sửa. Cả hai đã được chạy lại lúc 11:45, gắn vào một lệnh `wsl` giữ phiên mở.
- 4096×39, `date06_logic`: chạy lại xong 20:58 (9 giờ 11 phút), đã vào `results/protocol_large/`. n90 ở R = 8, S = 2:
  7,0 (2D chính xác) → 18,4 (16 phân vùng, K = 0) → 12,5 (không phân vùng, K = 8) → 28,4 (16 phân vùng, K = 8);
  64 phân vùng vượt 90 % trên cả dải tới 32 khuyết tật. Mục 1.4 của kế hoạch xong.
- Mục 1.5 xong: `tb/mass.sh` (Verilator, C++ `tb/verilator/mass_main.cpp`, vector từ
  `model/analysis/rtl_mass_vectors.py`) so RTL với mô hình vàng trên 160 000 bản đồ lỗi stuck-at ngẫu nhiên
  (100 000 ở PBITS=4 R=2 NBG=1; 20 000 mỗi cấu hình PBITS=2 R=1, PBITS=3 R=4, PBITS=4 R=2 NBG=6), 8 hỗn hợp,
  0–24 khuyết tật trên cả 32 bit vật lý, K trong {0,1,2,4,8,16,31}, một nửa số lượt không reset: 0 sai khác
  (kết luận, số từ ECC, số từ dự phòng, bảng lái, địa chỉ từ dự phòng, ghi/đọc lại 256 từ). 64 phút, 10 luồng.
  Coverage RTL ở cấu hình layout: dòng 146/150, toggle 5096/5506; bốn điểm dòng chưa phủ là nạp chữ ký,
  verify thất bại, bản đồ đổi giữa hai lượt (đều có test có hướng) và một nhánh bão hoà không thể tới với
  cửa sổ 16 từ. `MASS=1200 bash tb/mutation_check.sh`: bản đồ ngẫu nhiên bắt 13/16 đột biến; 3 cái còn lại
  (bỏ qua verify, chiều dịch chữ ký, cờ lỗi kép) chỉ test có hướng bắt được. Kết quả: `results/verification/rtl_mass.csv`.
- Lean 4 đã cài (`tools/setup/07_lean.sh`): elan 4.2.4, Lean 4.36.0, Mathlib v4.36.0; `lean/` build được
  (hai bổ đề khởi động, chưa có kết quả nào của đề tài được hình thức hoá). Pha 1 xong.

## 2026-11-23 — Khảo sát trước khi nâng cấp, sổ tuyên bố, hỗn hợp lỗi đã xác minh (pha 0, đầu pha 1)

- Người dùng duyệt kế hoạch nâng cấp: A (nhiều bộ nhớ) + B (sửa khi vận hành, bản đầy đủ) + C (SoC, trình
  diễn) + F (sign-off) + G (lý thuyết, có Lean 4), bằng chứng làm trước. Kế hoạch: mục 10 của `docs/00_plan.md`.
- Khảo sát (`docs/08_prior_art_survey.md`, khoảng 40 lượt tìm, phần lớn chỉ đọc tóm tắt): A, B, C và ý
  tưởng "ngân sách ECC do người dùng đặt" **đều đã có** công trình, sản phẩm hoặc bằng sáng chế (Siemens
  ETS 2024 / ITC 2026 / US 11,430,537; Lu–Chao–Miyase 2026 cho flash; IBM US 4,450,559; ReBISR; Chen 2012;
  Kang 2016; Jeong 2010; Su 2005; Mayuga 2015–2020; autoMBIST). Ba điểm chưa thấy trùng: chặn trên bộ lưu
  lỗi, bộ giải chính xác có chứng minh, phân bổ chính xác chung giữa phân vùng/bộ nhớ.
- Sổ tuyên bố `docs/claims.yaml` (19 mục, ba mức) + `tools/check_claims.py` (kiểm file bằng chứng và khoá
  trích dẫn). Hiện: 4 `proof`, 4 `measured`, 7 `partial`, 4 `planned`.
- Paper: viết lại phần công trình liên quan và ba đóng góp theo mức; thêm 38 mục vào `refs.bib` (thông tin
  thư mục lấy từ Crossref và Google Patents). Web: bảng "prior-art" và mục đóng góp viết lại (Anh/Việt).
- Hỗn hợp lỗi: thêm `oehler_d1..d3` (bảng 1 của Öhler et al., ETS 2007, đọc từ bản gốc; độ dài line và hình
  dạng cụm là giả định của ta) và `date06_logic` (DATE 2006 theo ma trận logic như trong bài). `kang_*`
  không tìm thấy nguồn: gắn nhãn `unverified` trong `PROVENANCE`, loại khỏi bảng chính. Có test bảo đảm
  dòng ngẫu nhiên của các hỗn hợp cũ không đổi (CSV cũ vẫn tái lập được).
- Tăng tốc bộ giải phân vùng (bỏ các mức cấp phát bị trội, dùng chung kết quả giữa các K): CSV trùng
  từng byte với bản cũ trên một lần chạy thử; nhanh hơn khoảng 1,5 lần (256×30) tới 1,6 lần (4096×39).
- Môi trường: biến `GIT_CONFIG_COUNT` do một ứng dụng khác chèn vào shell làm `git` lỗi
  ("missing config value GIT_CONFIG_VALUE_0"); chạy git với `GIT_CONFIG_VALUE_0= GIT_CONFIG_VALUE_5=`.

### Đang chạy / việc tiếp theo
Giao thức 10 000 mẫu cho bốn hỗn hợp mới (nền); rồi khoảng tin cậy, oracle ILP, 4096×39, hồi quy
Verilator, test bổ sung, hình thức, FIT (pha 1).

## Baseline, độ tin cậy, paper, website

- Kho mã công khai: github.com/hieuminhvo250221-del/triad-bisr. Website (Astro, Anh/Việt, GitHub Pages):
  hieuminhvo250221-del.github.io/triad-bisr. Mọi con số trên web sinh từ `results/` qua `tools/site_data.py`;
  cách cập nhật: `site/README.md`.
- FIT: `docs/07_reliability.md`. Mỗi từ phụ thuộc ECC thêm 0,0145 FIT DUE (giả định 1000 FIT/Mbit).
- autoMBIST (commit 032deb05): bộ phân tích trên chip của nó là heuristic; chạy mô hình Python của họ
  trên cùng bản đồ lỗi (`model/analysis/automb_compare.py`, `results/automb/`). Bộ giải chính xác của họ
  và của ta trùng nhau trên 800 000 bản đồ. Chưa so phần cứng trên cùng macro.
- EBISR: người dùng chấp nhận baseline dựng theo mô tả tóm tắt; paper và web ghi rõ điều này.
- Quét tổng hợp PBITS x R: `results/ppa/synth_sweep.csv`. Nhiều phân vùng hơn thì logic nhỏ hơn.
- Bộ nhớ 4096x39: 10 000 mẫu mỗi điểm cần khoảng 17 giờ mỗi hỗn hợp, nên chạy 1 000 mẫu (`results/protocol_large/`).
- Paper IEEE: `paper/triad.tex` (tên tác giả còn để trống). Slide: `slides/`.

### Việc còn lại
Điền tên tác giả; rà soát chứng minh; đối chiếu các hỗn hợp lỗi với bài gốc; so phần cứng với autoMBIST;
đóng slew/antenna nếu đổi luồng (OpenLane 2 / LibreLane).

## Signoff vật lý, cổng chữ ký sửa, kiểm chứng mở rộng (try15)

- RTL: thêm cổng nối tiếp xuất/nhập chữ ký sửa (`sig_shift/sig_in/sig_out`), `spare_count` thành tổ hợp.
  Tổng hợp PBITS=4, R=2: 94.427 µm², 1.070 FF (trước: 92.031 µm², 1.073 FF).
- Kiểm chứng: pytest 92 đạt; datapath 5/5; hệ thống 7/7 ở ba cấu hình; đột biến 13/13 bị phát hiện;
  Verilator `-Wall` sạch; SBY: ECC chứng minh bằng quy nạp, lái cột BMC độ sâu 11 (độ sâu 40 không khả thi).
- GLS sau route (try15, chức năng, không SDF): 8/8 ca khớp mô hình vàng.
- OpenLane try15 (40 ns, 0,936 mm²): route 0, LVS 0, setup/hold đạt ở ba góc RC, DRC trên GDS
  (macro dạng abstract) 0. **Chưa sạch:** 1 lỗi antenna (met1, tỉ lệ 1,49), 200 chân vi phạm max slew
  (xấu nhất 1,33 ns / 0,75 ns), 1705 vi phạm max fanout.
- Nguyên nhân slew: diode được chèn sau lần resizer cuối nên điện dung thêm không được đệm lại; biên
  slew của resizer từ 40 % trở lên làm `repair_design` treo (try8, try13, try14).
- 163 lỗi `nwell.4` của DRC mặc định: thử trên `spm` cho thấy lỗi chỉ xuất hiện khi
  `MAGIC_DRC_USE_GDS=0` (cell dạng abstract không có hình học tap), cùng luật và cùng vị trí cột tap.

### Việc tiếp theo
Baseline EBISR/autoMBIST, mô hình FIT, đánh giá 4096×39 + PPA biến thể, paper + slide, rồi website
(Astro, song ngữ, GitHub Pages).

## 2026-11-22 — Phương án A: lý thuyết, mô hình phân vùng, đặc tả, RTL bản 1

- Người dùng chọn phương án A (ba trụ): `docs/00_plan.md` mục 9, căn cứ `docs/03_stronger_contribution.md`.
- Lý thuyết: `docs/04_theory.md` (NP-đầy đủ, nhân chặt, đa thức khi S cố định, phân vùng); mọi phát biểu
  có test máy trong `model/tests/test_theory.py`.
- Mô hình: `partitioned.py` (chính xác, có test vét cạn), `colenum.py`, `hwmodel.py` (đúng thuật toán
  phần cứng, kể cả cột dự phòng bị lỗi), `ecc.py` (sinh RTL mã Hsiao 30,24). 91 test đạt.
- Đặc tả: `docs/05_architecture.md`. Phần cứng không dùng CAM/tìm kiếm: bitmap một cửa sổ + duyệt phương
  án lái cột + quy hoạch động.
- RTL bản 1 (`rtl/`): `triad_datapath`, `mbist_march`, `alloc_enum`, `alloc_dp`, `bisr_ctrl`,
  `triad_bisr_top`. Lint Verilator sạch. cocotb: 5 test đường dữ liệu; test hệ thống cho 3 cấu hình
  (PBITS/R = 4/2, 2/1, 3/4), mỗi cấu hình 10 ca có hướng + 24 bản đồ lỗi ngẫu nhiên, RTL khớp mô hình
  vàng cả về bảng lái cột và từ dự phòng. 10/10 đột biến RTL bị test phát hiện.
- Đã thử rồi bỏ: đếm số lần ECC sửa ở lượt kiểm tra để ép ngân sách K (đếm theo lần đọc là sai).
- Đang chạy: Monte Carlo theo giao thức chuẩn (10 000 mẫu, 4 hỗn hợp lỗi, có phân vùng).

### Việc tiếp theo
1. Tổng hợp Yosys lấy số cổng; chạy OpenLane 1 (macro + logic) ra GDS.
2. Phân tích Monte Carlo giao thức; hồi quy RTL quy mô lớn bằng Verilator.
3. Baseline: bộ cấp phát không phân vùng (PBITS=0) và autoMBIST.

## 2026-11-22 — Pha 1 (G1) và pha 2a (G2) xong lượt đầu

- Mô hình vàng Python (`model/triad/`) khớp vét cạn 100 % trên 9 000 bản đồ lỗi; 9 test đạt; kiểm tra
  đột biến xác nhận test đủ nhạy.
- G1: **thu hẹp** phát biểu đóng góp (đã có RA tối ưu spare + ECC phía ATE: Lv et al., TC 2021).
- G2: giữ kiến trúc, đổi trọng tâm. Chính xác so với tham lam: tối đa +0.40 điểm % yield. Công thức
  đồng thời so với ECC-trước + mua lại: +1 đến +28 điểm % khi có lỗi đường. Xem `docs/02_g2_report.md`.
- Phát biểu đóng góp mới và thay đổi các pha sau: mục 8 của `docs/00_plan.md`.
- Còn nợ: toàn văn Lv 2021 / Lu 2016 / Han 2021; chạy bộ nhớ lớn (4096x39) với nhiều mẫu hơn;
  mô hình spare có lỗi; số đo SER thực cho sky130.

### Việc tiếp theo
1. Pha 3: đặc tả kiến trúc + sơ đồ (giao diện macro, định thời đọc nửa chu kỳ, CSR, FSM).
2. Pha 4: RTL (ecc, mbist, fault_collect, bộ giải chính xác và bộ tham lam, bisr_datapath, top).

## 2026-11-22 — Pha 0 hoàn tất (môi trường)

- Kế hoạch được duyệt (`docs/00_plan.md`): BIRA 3 tài nguyên + ECC, macro OpenRAM sky130 thật, làm mới
  hoàn toàn (không dùng dữ liệu q22013/D1b cũ), paper IEEE tiếng Anh, slide PowerPoint tiếng Anh,
  đích nộp: đồ án tốt nghiệp + hội nghị. Bốn bổ sung cho hướng NCKH đã ghi ở mục 5 của kế hoạch.
- Đã cài ở mức người dùng và chạy thử đạt: OpenLane 1.0.2 (Docker), OSS CAD Suite (Yosys 0.71,
  Icarus 14, Verilator 5.055, SBY), Magic/Netgen/ngspice native, ORFS 26Q2 + OpenROAD 26Q2,
  Tectonic (LaTeX), venv Python. Chi tiết và kết quả chạy thử: `docs/env/ENVIRONMENT.md`.
- OpenLane cũ của người dùng mở lại được bằng `openlane-mount`; `~/OpenLane` không bị sửa.
- Sự cố trong pha này (đã xử lý):
  1. Một heredoc ghi `AGENTS.md` kết thúc sớm, phần còn lại của tài liệu bị chạy như lệnh shell trên
     Windows. Hậu quả: chạy lại smoke test OpenLane trong WSL (vô hại) và bắt đầu tải một file 751 MB
     vào `C:\Users\Admin\work` (thư mục do chính lần chạy nhầm tạo ra; đã xoá). Không thấy thay đổi nào khác.
  2. Image OpenLane biến mất một lần sau khi WSL khởi động lại, chưa rõ nguyên nhân; đã pull lại và
     từ đó ổn định.
- Chưa làm: thử các giao diện đồ hoạ.

### Việc tiếp theo
1. Pha 2a (cổng G2, làm trước RTL): mô hình vàng Python + Monte Carlo so TRIAD với ECC-trước/EBISR,
   2D chính xác, ESP; cả kích thước lớn; quy đổi FIT.
2. Pha 1 (cổng G1): tổng quan tài liệu ~30 công trình, đọc toàn văn IEEE Access 2021 và EBISR 2016.
