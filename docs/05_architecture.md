# Pha 3 — Đặc tả kiến trúc TRIAD-P (bản 1, 2026-11-22)

Tên module và tín hiệu bằng tiếng Anh để khớp RTL. Cấu hình mặc định ghi trong ngoặc.

## 1. Tổng quan

```
                         +------------------------- triad_bisr_top --------------------------+
  cfg_k, bist_start ---->|  bisr_ctrl  (3 lượt: phân tích -> cấp phát -> kiểm tra)           |
  bist_done/pass/status<-|     |            |                |                |              |
                         |  mbist_march   win_bitmap     alloc_enum       alloc_dp           |
                         |  (March C-,    (WIN x 32 bit) (duyệt cặp cột,  (quy hoạch động    |
                         |   6 nền dữ      lỗi của một    đếm từ 1 lỗi /   chia R từ dự      |
                         |   liệu)         cửa sổ)        nhiều lỗi)       phòng, kiểm K)    |
                         |     | raw 32 bit                    | ghi bảng lái cột, từ dự phòng|
  req_en/we/addr/wdata ->|  triad_datapath: ecc_enc -> steer -> [macro] -> unsteer ->        |
  rdata/rvalid/ce/ue  <--|                  spare-word mux -> ecc_dec -> thanh ghi ra        |
                         |        sky130_sram_1kbyte_1rw1r_32x256_8 (cổng 0; cổng 1 tắt)     |
                         +-------------------------------------------------------------------+
```

- Bộ nhớ logic: 256 từ x 24 bit. Vật lý: 32 bit = 30 bit mã Hsiao SEC-DED (24 dữ liệu + 6 kiểm tra) ở
  bit [29:0] + 2 cột dự phòng ở bit [31:30].
- Tài nguyên sửa: R từ dự phòng bằng flip-flop (R = 2); S = 2 cột dự phòng, **lái theo phân vùng địa
  chỉ**: P = 2^PBITS phân vùng theo các bit địa chỉ cao (PBITS = 4, P = 16, mỗi phân vùng WIN = 16 từ);
  ECC với ngân sách K lập trình được (`cfg_k`, 0..31).
- Sửa mềm: chạy lại sau mỗi lần cấp nguồn, hoặc nạp lại chữ ký sửa đã lưu (mục 7).

## 2. Thuật toán cấp phát trong phần cứng

Phần cứng **không** dùng CAM, must-repair hay tìm kiếm quay lui. Vì S = 2, nó dùng thuật toán duyệt tập
cột (Định lý 7, `docs/04_theory.md`) cho từng phân vùng và quy hoạch động giữa các phân vùng (Mệnh đề 8).
Bộ lưu lỗi là bitmap của **một** phân vùng (WIN x 32 = 512 flip-flop), không bao giờ tràn.

Với một phân vùng có bitmap `b[w][31:0]` và một phương án `(c0, c1)` (cột thay bằng cột dự phòng 0 và 1,
mỗi cái có thể là NONE):
- vector lỗi hiệu dụng của từ w: `v[j] = b[w][j]`, riêng `v[c0] = b[w][30]`, `v[c1] = b[w][31]`
  (lỗi của chính cột dự phòng được tính đúng theo cách này);
- từ có >= 2 bit lỗi trong `v` là từ xung đột (bắt buộc dùng từ dự phòng), có đúng 1 bit là từ đơn.
- Với q từ dự phòng cho phân vùng: khả thi khi `q >= n_multi`; `E = max(0, n_single - (q - n_multi))`.
- `e_p(q)` = E nhỏ nhất trên mọi phương án, q = 0..R. Chỉ duyệt các cột có lỗi trong phân vùng.

Quy hoạch động: `best[r]` = tổng E nhỏ nhất khi dùng tối đa r từ dự phòng; cập nhật
`best'[r] = min_q best[r-q] + e_p(q)` và lưu `choice[p][r]` (q đạt cực tiểu, ưu tiên q nhỏ).
Sửa được khi `best[R] <= K`.

Ba lượt và một lượt kiểm toán (chi tiết ở mục 8):
1. **Phân tích**: với mỗi phân vùng p = 0..P-1: March C- riêng trên phân vùng (truy cập thô 32 bit) ->
   bitmap -> duyệt phương án -> `e_p(q)` -> cập nhật quy hoạch động.
2. **Cấp phát** (nếu sửa được): p = P-1..0: `q = choice[p][r_rem]`; March lại phân vùng để dựng lại
   bitmap; duyệt lại, giữ phương án tốt nhất cho q; ghi bảng lái cột của phân vùng; cấp từ dự phòng cho
   các từ xung đột rồi tới các từ đơn cho đủ q.
3. **Kiểm tra**: March C- trên toàn bộ nhớ qua đường dữ liệu đã sửa, có ECC. Sai dữ liệu sau sửa hoặc
   có lỗi không sửa được (`ue`) => thất bại.

Hệ quả cần ghi trong paper:
- Lượt 1-2 kiểm tra từng phân vùng riêng, nên lỗi ghép cặp (coupling) giữa hai phân vùng và lỗi bộ giải
  mã địa chỉ chỉ lộ ra ở lượt 3; khi đó kết luận là "không sửa được" chứ không được phân tích lại.
- Phần cứng tối thiểu (E, số từ dự phòng); không tối thiểu số đoạn cột dự phòng (dùng thêm không tốn gì).
- Từ dự phòng bằng flip-flop coi là không lỗi (thuộc phạm vi kiểm tra logic).
- Ngân sách K được bảo đảm đối với các lỗi quan sát được ở lượt 1-2. Lỗi đơn chỉ xuất hiện ở lượt 3 sẽ
  được ECC sửa mà không bị tính vào E. Đếm chính xác số từ được sửa ở lượt 3 cần nhớ theo từng từ
  (một bộ đếm theo lần đọc là sai: lỗi dính-1 ở bit kiểm tra 28, 29 hiện ra ở cả hai mẫu dữ liệu);
  để lại làm việc sau, có thể tái dùng bitmap cửa sổ.

## 3. Giao diện `triad_bisr_top`

| Tín hiệu | Hướng | Ý nghĩa |
|---|---|---|
| `clk`, `rst_n` | vào | clock; reset bất đồng bộ mức thấp |
| `bist_start` | vào | xung 1 chu kỳ: chạy tự kiểm tra - tự sửa |
| `cfg_k[4:0]` | vào | ngân sách ECC K (số từ được phép dựa vào ECC cho lỗi cứng) |
| `bist_busy`, `bist_done` | ra | đang chạy / đã xong |
| `bist_pass` | ra | bộ nhớ dùng được (không lỗi hoặc đã sửa và kiểm tra đạt) |
| `stat_ecc_words[5:0]` | ra | E theo kế hoạch cấp phát |
| `stat_spare_words[2:0]` | ra | số từ dự phòng đã dùng |
| `stat_fail_code[1:0]` | ra | 0 đạt, 1 vượt ngân sách/không cấp phát được, 2 lượt kiểm tra thất bại |
| `req_en`, `req_we`, `req_addr[7:0]`, `req_wdata[23:0]` | vào | truy cập của người dùng (bị bỏ qua khi `bist_busy`) |
| `rdata[23:0]`, `rvalid` | ra | dữ liệu đọc, trễ 2 sườn clock sau yêu cầu |
| `rd_ce`, `rd_ue` | ra | ECC đã sửa 1 bit / phát hiện lỗi không sửa được (cùng lúc với `rvalid`) |

Định thời đọc: yêu cầu ở chu kỳ k được macro lấy mẫu tại sườn lên k+1; `dout0` của macro đổi sau sườn
xuống trong chu kỳ k+1 (theo `.lib`: `falling_edge`); đường lái ngược -> chọn từ dự phòng -> giải mã ECC
phải xong trong nửa chu kỳ còn lại; thanh ghi ra chốt tại sườn lên k+2.

## 4. Module

| Module | Chức năng | Trạng thái chính |
|---|---|---|
| `ecc30_24_enc/dec` | mã Hsiao (30,24), sinh từ `model/triad/ecc.py` | tổ hợp |
| `triad_datapath` | mã hoá, lái cột, từ dự phòng, giải mã, thanh ghi ra | bảng lái cột P x 2 x 6 bit; R x (1 + 8 + 30) bit |
| `mbist_march` | March C- trên dải địa chỉ [base, base+len), 6 nền dữ liệu; chế độ thô 32 bit hoặc logic 24 bit | bộ đếm địa chỉ, phần tử, nền |
| `win_bitmap` | bitmap lỗi một phân vùng, ghi kiểu OR | WIN x 32 bit |
| `alloc_enum` | duyệt (c0, c1), quét WIN từ, tính `e_p(q)`; ở lượt 2 trả phương án tốt nhất và danh sách từ cần thay | vài bộ đếm, R+1 thanh ghi |
| `alloc_dp` | `best[]`, `choice[][]`, quyết định sửa được | (R+1) x 6 bit; P x (R+1) x 2 bit |
| `bisr_ctrl` | máy trạng thái ba lượt và lượt kiểm toán, 20 trạng thái (5 bit) | |
| `ecc_audit` | kho địa chỉ từ nhờ ECC, tối đa 31 địa chỉ phân biệt, khử trùng lặp, tràn dính | xem mục 8 |
| `triad_bisr_top` | ghép macro, chọn BIST/người dùng | |

Tham số: `PBITS` (2..4), `R` (1..4). S = 2 và kích thước macro cố định trong bản này.

## 5. Ước lượng trước khi viết RTL (sẽ thay bằng số đo sau tổng hợp)

- Flip-flop: bitmap 512 + bảng lái cột 192 + từ dự phòng 78 + quy hoạch động khoảng 130 + MBIST và điều
  khiển khoảng 200 = khoảng 1 100.
- Thời gian tự sửa: mỗi lượt March một phân vùng 960 thao tác; duyệt phương án thường vài chục tới vài
  trăm chu kỳ mỗi phân vùng (tối đa 961 phương án x 16 từ); lượt kiểm tra 15 360 thao tác. Tổng cỡ
  50 000 - 100 000 chu kỳ khi ít lỗi.
- Macro chiếm 0.19 mm2; phần logic dự kiến chiếm tỉ lệ lớn so với macro vì bộ nhớ chỉ 8 kbit. Chi phí
  logic gần như không đổi khi bộ nhớ lớn lên (chỉ bảng lái cột tăng theo P), nên tỉ lệ này giảm nhanh
  với bộ nhớ lớn hơn; cần báo cáo cả hai.

## 6. Mô hình vàng sát phần cứng

`model/triad/hwmodel.py` mô phỏng đúng thuật toán mục 2 (kể cả lỗi của cột dự phòng). Kiểm chứng:
bằng `solve_partitioned` khi cột dự phòng không lỗi (cùng E và cùng kết luận), và bằng vét cạn khi cột
dự phòng có lỗi. RTL được so với mô hình này theo: sửa được/không, E, số từ dự phòng; lời giải của RTL
còn được kiểm bằng lượt 3 và bộ kiểm độc lập.

## 7. Chữ ký sửa (xuất/nhập trạng thái sửa)

Sky130 không có eFuse, nên trạng thái sửa được xuất ra ngoài sau BIST và nạp lại sau reset mà không
cần chạy lại BIST. `triad_datapath` giữ một chuỗi dịch serial `S` dài L = 12\*P + 9\*R bit trên chính
các thanh ghi trạng thái sửa:

| Vùng bit | Nội dung |
|---|---|
| `S[6*p +: 6]` | mục sel0 của phân vùng p (`{1, c}` = lái cột c; 0 = không lái) |
| `S[6*P + 6*p +: 6]` | mục sel1 của phân vùng p |
| `S[12*P + i]` | `sw_valid[i]` |
| `S[12*P + R + 8*i +: 8]` | địa chỉ từ dự phòng i |

tức `S = {sw_addr, sw_valid, sel1_flat, sel0_flat}`, LSB ra trước trong ý nghĩa vị trí. Khi
`sig_shift` = 1 (và không `cfg_clear`): `S <= {S[L-2:0], sig_in}`; `sig_out = S[L-1]` tổ hợp.
`triad_bisr_top` chặn dịch khi đang chạy BIST (`sig_shift & ~bist_busy`).

- **Xuất**: L lần dịch với `sig_in` nối từ `sig_out` — chuỗi quay đủ một vòng nên trạng thái không
  đổi; dãy bit quan sát được ở `sig_out` là chữ ký, MSB trước.
- **Nhập**: sau reset, L lần dịch nạp lại các bit đã lưu, MSB trước.
- Dữ liệu của từ dự phòng (`sw_data`) **không** nằm trong chữ ký: nội dung bộ nhớ mất khi reset nên
  không cần giữ — chỉ cấu hình sửa được khôi phục.

Mô hình vàng có `signature()`/`from_signature()` trong `hwmodel.py` theo đúng bố cục này.

## 8. Lượt kiểm toán và bộ lưu từ nhờ ECC (pha 10, 2026-12-02)

Thí nghiệm E4 cho thấy lỗi coupling giữa hai phân vùng không bị lượt 1–2 thấy (test từng phân vùng) và bị ECC che ở
lượt 3, nên từ đó nhờ ECC mà không được tính vào K. Từ pha 10 trình tự là:

```
lượt 1 (phân tích) -> DECIDE -> lượt 2 (cấp phát) -> KIỂM TOÁN -> lượt 3 (kiểm tra qua ECC) -> kết luận
```

- **Kiểm toán** (`AUD_GO`, `AUD_MARCH`, `AUD_END`): March C- **thô** trên **cả** bộ nhớ (`m_base = 0`, `m_len = 2^AW`), với
  **một** nền dữ liệu (nền 0), chạy cả khi lượt 1 không thấy lỗi. Mỗi lần đọc sai `(f_addr, f_diff)` được phân loại bằng
  mục lái cột của phân vùng chứa `f_addr` và cờ "địa chỉ này đang có từ dự phòng" (cả hai được datapath chốt cùng lúc
  với `rraw`): có từ dự phòng -> bỏ qua; vector lỗi hiệu dụng (như `word_class`) có đúng 1 bit -> địa chỉ được đưa vào
  bộ lưu; từ 2 bit trở lên -> cờ `multi`.
- **Bộ lưu** (`rtl/ecc_audit.v`): tối đa 31 địa chỉ phân biệt (K <= 31). Được **gieo** ở lượt 2 bằng các từ một-lỗi mà
  kế hoạch để lại cho ECC (`P2_SCAN_S`, pha 1, `c_single` và `need == 0`; địa chỉ `{part, idx}`), nhận thêm từ lượt kiểm
  toán và từ lượt 3 (mỗi lần đọc có `rd_ce`). Địa chỉ đã có thì không thêm. Từ phân biệt thứ 32 -> `count = 32` (tràn).
- **Kết luận.** Sau kiểm toán: `multi` -> hỏng, mã 2; `count > K` -> hỏng, **mã 3**; ngược lại sang lượt 3. Sau lượt 3:
  sai dữ liệu hoặc `rd_ue` -> mã 2; `count > K` -> mã 3; ngược lại đạt.
- `stat_ecc_words = max(best_total, count)`: số từ thật sự nhờ ECC. Với bản đồ chỉ có lỗi stuck-at, `count = best_total`
  và mọi kết quả (kết luận, mã, số từ ECC, số từ dự phòng, bảng lái cột, địa chỉ từ dự phòng) giống trước pha 10; chỉ số
  chu kỳ tăng. Vì vậy `hwmodel.allocate` không đổi.
- Mã hỏng: 0 đạt; 1 không sửa được trong ngân sách (lượt 1/2); 2 kiểm tra thất bại (kiểm toán thấy từ còn >= 2 bit lỗi,
  hoặc lượt 3 sai dữ liệu / lỗi không sửa được); 3 vượt ngân sách do lỗi chỉ lộ ra ở kiểm toán hoặc lượt 3.
- Giới hạn còn lại: mỗi lần đọc được phân loại riêng, nên hai bit hỏng trái cực trong cùng một từ chỉ lộ ở lượt kiểm
  toán có thể bị coi là "đơn"; lượt 3 (`rd_ue`) là lưới chặn. Không phân tích lại: lỗi mới chỉ được đếm hoặc từ chối.
- **Bản kho thứ hai** (`rtl/ecc_audit_p.v`, pha 11): cùng hợp đồng, thêm một tầng thanh ghi ở phép tra cứu của kho. Chỉ
  `triad_life_top` (và SoC) dùng bản này — vì cone của kho là giới hạn clock ở TRIAD-L (255/255 đường xấu nhất của bản
  21 ns `p10_l10` đều kết thúc trong kho); lõi và TRIAD-M giữ `ecc_audit` nguyên byte. Miter `ecc_audit` vs
  `ecc_audit_p` được chứng minh giống hệt ở các chân theo từng chu kỳ: không chặn trên kho thu nhỏ 4 mục (abc pdr),
  chặn tới độ sâu 45 ở kích thước thật, kèm kiểm thử đơn vị và hai lỗi gieo làm chứng minh thất bại. Chi phí
  +409 µm²/+42 cell/+10 FF (`results/ppa/synth_life.csv`).

Mô hình tham chiếu: `model/triad/faultsim.py` (`run_bist`: trường `planned`, `counted`, `audit_multi`, `store`).
