# Kế hoạch dự án TRIAD-BISR (đã duyệt ngày 2026-11-22)

**Đề tài:** Nghiên cứu và thiết kế kiến trúc bộ nhớ SRAM nhúng có tích hợp kỹ thuật kiểm tra – tự sửa
lỗi tự động (MBIST–BISR) dựa trên thuật toán phân bổ tài nguyên dự phòng. Công nghệ ASIC, sky130,
toàn bộ bằng công cụ mã nguồn mở. Sản phẩm cuối: thiết kế RTL-to-GDS, paper IEEE (tiếng Anh, LaTeX),
slide PowerPoint (tiếng Anh). Đích nộp: đồ án tốt nghiệp + bài hội nghị.

**Quy tắc của đề tài:** phải có tính mới hoặc đóng góp cụ thể; nếu tính mới thuật toán không đứng
vững thì đóng góp bằng đánh đổi PPA có số liệu.

## 1. Những gì KHÔNG được tuyên bố là mới

| Nội dung | Công trình đã có |
|---|---|
| MBIST + BIRA 2D chính xác + BISR mã nguồn mở trên sky130/OpenRAM | autoMBIST (2026, GitHub ranaumarnadeem/autoMBIST) |
| BIRA 2D tối ưu | CRESTA (ITC 2000), SPOT (TVLSI 2025) |
| Thu hồi CAM động khi thu lỗi | Dynamic BIRA (TVLSI 2019) |
| Kết hợp ECC + BISR | EBISR (Lu, TVLSI 2016: ECC trước, spare sau, heuristic ESP); Siemens (ETS 2024); ECC-aware RA phía ATE cho DRAM (Han, IEEE Access 2021) |
| Sửa gần đúng theo mức quan trọng bit | MIMS (DAC 2011), ISQED 2017 |

## 2. Đóng góp dự kiến (kiến trúc tên tạm TRIAD-BIRA)

- **C1 – Phân bổ đồng thời 3 tài nguyên trên chip:** hàng dự phòng (R), cột dự phòng (S) và ECC
  SEC-DED, với ngân sách ECC `K` lập trình được (số từ tối đa được phép "tiêu" ECC cho lỗi cứng).
  Mục tiêu theo thứ tự từ điển: sửa được -> ít từ tiêu ECC nhất -> ít spare nhất (chế độ
  RELIABILITY-FIRST), hoặc sửa được với E <= K -> ít spare nhất (chế độ SPARE-SAVING).
  *Rủi ro trùng:* IEEE Access 2021 cũng nhắm dùng ECC tiết kiệm, nhưng ở phía ATE, cho DRAM, không
  chính xác-có-chứng-minh và không có ngân sách lập trình được.
- **C2 – Chặn trên kích thước CAM:** sau must-repair có ECC, số từ lỗi cần lưu <= `R + S(R+K) + K`;
  vượt quá => chắc chắn không sửa được => dừng sớm.
- **C3 – Bộ giải chính xác nối tiếp:** tìm kiếm rẽ 3 nhánh (hàng / cột lỗi thứ nhất / cột lỗi thứ
  hai của một "từ xung đột"), sâu tối đa `R+S`, tại mỗi lá dùng spare thừa "mua lại" ECC theo kiểu
  tham lam (tối ưu vì các tập phủ của cột rời nhau). Có chứng minh tính tối ưu.
- **C4 – Hiện thực RTL-to-GDS trên sky130 với macro OpenRAM thật** + so sánh với BIRA 2D chính xác
  (`K=0`), ECC-trước kiểu EBISR, ESP.
- **Đánh đổi PPA:** diện tích, công suất, trễ đường đọc tăng (ECC, CAM, remap); đổi lại yield cao hơn
  với cùng số spare và mức suy giảm chống soft-error bị chặn bởi `K`.

Phần mạnh nhất: C2, C3. Phần yếu nhất: C1 (trùng ý tưởng một phần), C4 (autoMBIST đã có luồng mở).

## 3. Mô hình bài toán

Bộ nhớ N từ x W bit vật lý (W = k dữ liệu + c kiểm tra + S cột dự phòng). Lỗi là cặp (từ, bit).
Chọn tập hàng X (|X| <= R), tập cột Y (|Y| <= S) sao cho mỗi từ không thuộc X còn <= 1 bit lỗi
ngoài Y, và số từ còn đúng 1 bit lỗi ngoài Y (E) <= K.

- Must-repair cột: cột có số từ lỗi > R_còn + K  => bắt buộc thuộc Y.
- Must-repair hàng: từ có số bit lỗi ngoài cột bắt buộc > S_còn + [K>0] => bắt buộc thuộc X.
- Rẽ nhánh: với từ có >= 2 bit lỗi chưa phủ b1, b2: mọi lời giải phải chứa hàng đó, hoặc cột b1,
  hoặc cột b2.
- Độ tin cậy: từ tiêu ECC cho lỗi cứng sẽ thành lỗi không sửa được khi gặp 1 soft error;
  FIT_DUE ~ E x W x lambda_bit, nên E là đại lượng cần tối thiểu và K là chặn trên.

## 4. Kiến trúc

```
            +---------------- triad_bisr_top -----------------+
 CSR/ctrl ->| bist_fsm: test -> analyze -> apply -> verify    |
            |   mbist_ctrl (March C-/X/MATS+, data background)|
            |        | vector lỗi 32 bit                      |
            |   fault_collect (đếm cột, must-repair, CAM)     |
            |   triad_solver  (tìm kiếm chính xác + mua lại)  |
            |   repair_regs   (chữ ký sửa, xuất/nhập qua CSR) |
 user  <--->| bisr_datapath: CAM địa chỉ -> spare word (FF)   |
 port       |   lái cột <-> ecc_enc/dec SEC-DED(30,24)        |
            |        |                                        |
            |   sky130_sram_1kbyte_1rw1r_32x256_8 (macro 6T)  |
            +-------------------------------------------------+
```

- Cấu hình chính: 256 từ x 32 bit vật lý = 24 dữ liệu + 6 kiểm tra (Hsiao SEC-DED) + 2 cột dự phòng;
  R = 2 hàng dự phòng bằng thanh ghi; K tối đa 8. Chốt lại ở pha 3 sau khảo sát nhanh.
- Sửa mềm lúc power-on (PDK mở không có eFuse); chữ ký sửa xuất/nhập qua CSR.
- RTL: Verilog-2005.
- Lưu ý macro: dout đổi ở sườn xuống của clk (lib: falling_edge) => đường đọc -> ECC chỉ có nửa chu kỳ
  nếu không pipeline; `.lib` là mô hình giải tích, chỉ có góc TT.

## 5. Các pha và cổng

| Pha | Nội dung | Sản phẩm / tiêu chí |
|---|---|---|
| 0 | Môi trường | Xong, xem `docs/env/ENVIRONMENT.md` |
| 1 | Tổng quan tài liệu | Bảng ~30 công trình, ma trận tuyên bố C1–C4. **Cổng G1:** giữ / thu hẹp / chuyển PPA |
| 2 | Thuật toán + mô hình vàng Python | Mô hình lỗi, TRIAD, vét cạn, baseline ESP/LRM/2D-exact/EBISR; Monte Carlo. **Cổng G2 (go/no-go, TRƯỚC khi viết RTL):** TRIAD có hơn rõ ECC-trước/EBISR về yield hoặc số từ tiêu ECC không? Nếu không -> trọng tâm PPA |
| 3 | Đặc tả kiến trúc + sơ đồ | `docs/arch/` |
| 4 | RTL | ecc, mbist, fault_collect, triad_solver, bisr_datapath, top; RTL baseline ESP |
| 5 | Kiểm chứng | cocotb + Icarus (hướng); Verilator hồi quy >= 10^4 bản đồ lỗi so với mô hình vàng; lint; GLS |
| 6 | ASIC OpenLane 1 | GDS; DRC định tuyến = 0; Magic DRC/Netgen LVS (macro hộp đen); antenna; STA đa góc. ORFS làm luồng đối chứng |
| 7 | Thí nghiệm PPA | Biến thể: wrapper trần / MBIST / BISR 2D / chỉ ECC / TRIAD; pipeline; quét (R,S,K) |
| 8 | Paper IEEE + slide PowerPoint (tiếng Anh) | Hình sinh bằng script từ dữ liệu thật |

**Bốn bổ sung đã thống nhất (để đủ sức nặng NCKH):**
1. Monte Carlo Python chạy trước RTL (cổng G2).
2. Đánh giá thuật toán ở kích thước lớn hơn 256x32 (vd. 1024x1024 theo chuẩn so sánh trong tài liệu), chỉ bằng mô hình Python.
3. Cài lại trung thực ít nhất một baseline đã công bố (EBISR), không chỉ so với `K=0` của chính mình.
4. Định lượng độ tin cậy bằng FIT theo số từ tiêu ECC.

## 6. Thí nghiệm

- E1 Tỉ lệ sửa (và tỉ lệ sửa chuẩn hoá) theo số lỗi, theo hỗn hợp loại lỗi, các cấu hình (R,S,K).
- E2 Yield theo mật độ khuyết tật (Poisson, nhị thức âm); số spare tiết kiệm ở cùng yield.
- E3 Độ tin cậy: phân bố E; FIT_DUE; RELIABILITY-FIRST so với ECC-trước.
- E4 RTL so với mô hình vàng: >= 10^4 bản đồ lỗi; độ phủ March theo mô hình lỗi.
- E5 PPA sau route: phân rã diện tích, fmax, công suất, số chu kỳ phân tích.
- E6 Quy mô: diện tích khối BIRA theo (R,S,K,N,W) (tổng hợp).

## 7. Giới hạn sẽ ghi rõ trong paper

- `.lib` macro OpenRAM là mô hình giải tích, chỉ có góc TT -> fmax chủ yếu phản ánh logic wrapper.
- DRC/LVS coi macro là IP đã kiểm chứng (hộp đen).
- Từ 24 bit để vừa khít một macro; 32 bit dữ liệu cần hai macro (phần mở rộng).
- Không có silicon; sửa mềm thay cho eFuse.

## 8. Kết quả cổng G1 và G2 (2026-11-22) — phát biểu đóng góp đã chỉnh

Chi tiết: `docs/01_related_work.md`, `docs/02_g2_report.md`.

- **G1: thu hẹp.** Lv et al. (IEEE Trans. Computers 2021) đã có RA tối ưu cho spare + in-memory ECC
  (phía ATE, DRAM, không ngân sách); Han et al. (IEEE Access 2021) đã nhắm dùng ECC tiết kiệm. Vì vậy
  **không** viết "first joint/optimal ECC + redundancy analysis".
- **G2: giữ kiến trúc, đổi trọng tâm.** Tìm kiếm chính xác chỉ hơn heuristic tham lam cùng công thức
  tối đa 0.40 điểm % yield. Lợi ích đo được nằm ở công thức đồng thời (+1 đến +28 điểm % so với
  ECC-trước + mua lại khi có lỗi đường), ở bước mua lại (ít hơn 55–100 % từ tiêu ECC so với kiểu EBISR)
  và ở ngân sách K.

Phát biểu đóng góp dùng từ nay:

1. Bộ phân bổ **tích hợp trên chip** cho ba tài nguyên (từ dự phòng, cột dự phòng, ECC) **dưới ngân
   sách độ tin cậy K lập trình được**, có bước mua lại để tối thiểu số từ tiêu ECC.
2. Chặn trên **chặt** cho bộ lưu lỗi, `R + S(R+K) + K`, và must-repair có ECC cho cả từ lẫn cột.
3. Bộ giải chính xác nối tiếp có chặn 3^(R+S) nút, kèm **so sánh chi phí phần cứng với bộ tham lam**:
   trả lời câu hỏi "bảo đảm tối ưu tốn bao nhiêu diện tích và thời gian".
4. Hiện thực RTL-to-GDS nguồn mở trên sky130 với macro OpenRAM thật; đường cong đánh đổi
   yield – số từ tiêu ECC (FIT) – PPA theo K.

Thay đổi trong các pha sau:
- Pha 4: viết thêm RTL bộ tham lam (cùng giao diện) để so PPA với bộ chính xác.
- Pha 7: thêm thí nghiệm "chính xác so với tham lam" (diện tích, số chu kỳ phân tích, fmax).
- Pha 1 còn nợ: đọc toàn văn Lv 2021, Lu 2016, Han 2021 để so cấu trúc tìm kiếm và cài lại EBISR đúng bản gốc.

## 9. Phương án A được chọn (2026-11-22): đóng góp ba trụ

Căn cứ: `docs/03_stronger_contribution.md`. Phát biểu đóng góp thay cho mục 8:

1. **Lý thuyết.** Bài toán sửa "từ dự phòng + cột dự phòng + ECC có ngân sách K" như một biến thể mới của
   Constrained Bipartite Vertex Cover: NP-đầy đủ với mọi K cố định; ngay cả khi chỉ có cột dự phòng
   (R = 0) cũng NP-đầy đủ nếu ECC không giới hạn; nhân chặt `R + S(R+K) + K`; giải trong `O(3^(R+S))`
   và đa thức khi S cố định. Chứng minh: `docs/04_theory.md`.
2. **Kiến trúc.** Lái cột theo phân vùng địa chỉ (P phân vùng) làm tài nguyên thứ tư ở wrapper, phân bổ
   chính xác cùng từ dự phòng và ngân sách K (tách theo phân vùng + quy hoạch động). Kèm công cụ chọn
   (P, R, S, K) dưới ràng buộc diện tích theo hỗn hợp lỗi. Trích Touba DFTS 2009 là công trình gần nhất.
3. **Đánh giá.** Giao thức theo tài liệu (10 000 mẫu, nhiều hỗn hợp lỗi đã công bố, repair rate và
   normalized repair rate, yield Poisson và nhị thức âm), so trực tiếp với autoMBIST trên cùng macro,
   RTL-to-GDS trên sky130, đường cong yield – số từ tiêu ECC – diện tích.

Không tuyên bố: "first joint ECC + redundancy analysis", "wrapper-level repair là mới", "phân vùng luôn
tốt hơn", lợi ích công suất do hạ điện áp.

Thứ tự làm việc:
- A2 mô hình vàng có phân vùng + test vét cạn -> A3 lý thuyết -> A4 giao thức đánh giá.
- Pha 3 đặc tả kiến trúc: BIRA hai lượt theo từng phân vùng (bộ lưu lỗi chỉ cỡ một phân vùng), bảng lái
  cột P x S, cấu hình P = 1 là trường hợp cơ sở.
- Pha 4-8 như cũ, thêm: bảng phân vùng (tham số P), bộ tham lam để so PPA, baseline autoMBIST.

## 10. Kế hoạch nâng cấp (duyệt ngày 2026-11-23): bằng chứng trước, rồi mở rộng

Căn cứ: `docs/08_prior_art_survey.md` (khảo sát trước khi làm) và `docs/claims.yaml` (sổ tuyên bố).
Mục này thay cho phát biểu đóng góp ở mục 8 và 9.

**Kết quả khảo sát.** Các hướng mở rộng A (nhiều bộ nhớ), B (sửa khi vận hành), C (SoC RISC-V) và cả ý
tưởng "ngân sách ECC do người dùng đặt" đều đã có công trình, sản phẩm hoặc bằng sáng chế. Vì vậy tuyên bố
được chia ba mức:

- **Mức 1 – nhận là mới, hẹp, có chứng minh:** (a) chặn trên bộ lưu lỗi `R + S(R+K) + K` và tính chặt;
  (b) bộ giải chính xác (rẽ nhánh + mua lại), đa thức khi S cố định, các kết quả NP-đầy đủ; (c) quy hoạch
  động chính xác chung cho phân vùng và bộ nhớ với từ dự phòng gộp và ngân sách K toàn cục.
- **Mức 2 – đóng góp kỹ thuật có số đo:** hiện thực mở RTL-to-GDS trên macro thật, hệ nhiều bộ nhớ chia
  chi phí, sign-off, không gian thiết kế cùng diện tích, chứng minh kiểm bằng máy.
- **Mức 3 – tái hiện/tích hợp, không nhận mới:** ý tưởng ngân sách K, cơ chế phân vùng, sửa khi vận hành,
  SoC RISC-V, baseline kiểu EBISR.

**Quyết định của người dùng.** Làm gói A + B (bản đầy đủ) + C (trình diễn) + F + G; chứng minh viết tay,
kiểm bằng máy và hình thức hoá bằng Lean 4; không có toàn văn các bài IEEE nên mọi so sánh ghi rõ "dựa
trên tóm tắt"; hỗn hợp lỗi `kang_*` (không tìm thấy nguồn) bị loại khỏi bảng chính, thay bằng Öhler d1–d3.

**Các pha** (mỗi pha kết thúc bằng cập nhật `docs/STATUS.md`, `docs/claims.yaml`, dữ liệu web và commit):

| Pha | Nội dung | Tiêu chí xong |
|---|---|---|
| 0 | Khảo sát, sổ tuyên bố, sửa related work của paper và web | `python tools/check_claims.py` sạch |
| 1 | Bằng chứng trên thiết kế hiện tại: hỗn hợp lỗi đã xác minh, khoảng tin cậy, oracle ILP độc lập, 4096×39 với 10 000 mẫu, hồi quy Verilator ≥ 10⁵ bản đồ có coverage, test bổ sung, hình thức cho `alloc_dp` và đường lái cột, FIT có trích dẫn | Mọi tuyên bố mức 2 hiện có rời trạng thái `partial` hoặc ghi rõ lý do |
| 2 | Lý thuyết đầy đủ + Lean 4 (mốc L1–L5; cổng GL sau L2) | `lake build` không có `sorry` cho các mốc đã nhận |
| 3 | Tham số hoá RTL (độ rộng địa chỉ, độ rộng mã, ECC (39,32)), pipeline, mục tiêu ≥ 50 MHz cho logic wrapper | Cấu hình cũ khớp từng bit với kết quả pha 1 |
| 4 | Sign-off bằng LibreLane (cổng GF: số vòng lặp có giới hạn) | Bảng 0/≠0 cho từng hạng mục từ lần chạy có nhật ký |
| 5 | TRIAD-M: 3 bộ nhớ không đồng nhất, một bộ phân tích, từ dự phòng gộp, K toàn cục | Mô hình vàng + RTL + P&R; diện tích theo số bộ nhớ |
| 6 | TRIAD-L: ghi nhận lỗi ECC, phân biệt cứng/mềm, scrubbing qua cổng đọc thứ hai, chuyển sang spare, mô hình vòng đời | So bốn chính sách; scoreboard toàn vẹn dữ liệu |
| 7 | TRIAD-SoC: PicoRV32 + firmware, ba kịch bản mô phỏng | Nhật ký UART trong `results/soc/` |
| 8 | Paper, slide, web, tài liệu chuẩn bị bảo vệ | `check_claims.py --strict` sạch |

**Cổng tính mới:** chạy lại tìm kiếm có mục tiêu trước pha 5, trước pha 6 và trước bản cuối; ghi vào bảng
ở mục 5 của `docs/08_prior_art_survey.md`.

**Thứ tự cắt nếu thiếu thời gian:** GDS của SoC → chuyển sang cột dự phòng lúc vận hành → GLS có SDF →
Lean L5 → Lean L4 → mã (39,32).

**Ghi chú 2026-12-10 (pha 11).** TRIAD-L đóng timing ở 20 ns — cùng clock của lõi — nhờ bản kho từ ECC có tầng thanh ghi `rtl/ecc_audit_p.v` (chỉ TRIAD-L/SoC dùng; lõi và TRIAD-M giữ nguyên byte `ecc_audit`). Miter chứng minh giống hệt ở các chân theo từng chu kỳ: không chặn ở kích thước thu nhỏ, chặn độ sâu 45 ở kích thước thật. Layout `p11_l1` thay `p10_l10` làm CURRENT_LIFE. Chi tiết: `docs/STATUS.md`.

**Không được viết:** "đầu tiên kết hợp ECC với dự phòng", "ngân sách ECC lập trình được là mới", "phân
vùng là mới", "dùng chung bộ phân tích là mới", "sửa khi vận hành là mới", "phân vùng luôn tốt hơn".
