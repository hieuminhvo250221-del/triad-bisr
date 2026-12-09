# 10 — TRIAD-L: sửa khi vận hành (scrub, phân biệt cứng/mềm, chuyển sang từ dự phòng)

Trạng thái: đã hiện thực, kiểm chứng và place-and-route (2026-11-30); kết quả ở mục 7. Mức tuyên bố: **mức 3 – tích hợp, không nhận mới** (mục 2.4 và dòng
2026-11-29 ở mục 5 của `docs/08_prior_art_survey.md`). Mọi cơ chế dưới đây đều đã có công trình trước;
phần của đề tài là hiện thực mở trên macro thật, bằng chứng toàn vẹn dữ liệu, và so chính sách bằng cùng
bộ cấp phát chính xác và cùng ngân sách K với lúc sản xuất.

## 1. Mục tiêu và phạm vi

Sau khi BIST lúc khởi động đã sửa xong, bộ nhớ còn gặp hai loại sự kiện: lỗi mềm (upset, mất khi ghi lại)
và lỗi cứng mới (lão hoá). Một từ đang nhờ ECC che một lỗi cứng sẽ hỏng dữ liệu khi gặp thêm một lỗi
nữa. TRIAD-L thêm vào thiết kế một bộ nhớ (`triad_bisr_top`) một bộ scrub chạy nền:

1. đọc lần lượt mọi từ qua **cổng đọc thứ hai** của macro (cổng 1, trước nay bỏ không), nên không chiếm
   chu kỳ đọc của người dùng;
2. từ có lỗi sửa được: ghi lại giá trị đã sửa qua cổng 0 **khi người dùng rỗi**, rồi đọc lại; hết lỗi là
   lỗi mềm, còn lỗi là lỗi cứng (cách của Su 2005);
3. lỗi cứng: nếu còn từ dự phòng trống và `cfg_promote = 1` thì chuyển từ đó sang từ dự phòng (dữ liệu đã
   sửa đi theo); nếu không thì từ đó tiếp tục nhờ ECC và được đếm;
4. cuối mỗi lượt: số từ đang nhờ ECC cho lỗi cứng được so với ngân sách K; vượt thì bật `budget_alarm`.

Không làm (ghi rõ là giới hạn): lái lại cột dự phòng khi đang chạy (cần bản đồ lỗi cả phân vùng; việc này
do lần BIST kế tiếp lúc khởi động làm bằng bộ cấp phát chính xác), lỗi chập chờn, hỏng flip-flop của từ dự
phòng, scrub cho hệ nhiều bộ nhớ (TRIAD-M).

## 2. File và nguyên tắc

Các file lõi không đổi (GDS `p4_ll8` vẫn ứng với RTL lõi). File mới:

| File | Nội dung |
|---|---|
| `rtl/triad_ldp.v` | Datapath: bản sao của `triad_datapath` + đường đọc cổng 1 (lái cột ngược, tra từ dự phòng, bộ giải mã thứ hai) + cổng chuyển từ dự phòng kèm dữ liệu |
| `rtl/scrub_ctrl.v` | Máy trạng thái scrub, bộ đếm, sự kiện |
| `rtl/triad_mem2.v` | Vỏ bộ nhớ có cổng 1; macro thật cho 256×32 và 512×32, mô hình hai cổng cho cấu hình khác |
| `rtl/triad_life_top.v` | `triad_bisr_top` + scrub; khi không bật scrub thì giống từng chu kỳ |
| `rtl/ecc_audit_p.v` | Kho từ ECC có tầng thanh ghi (pha 11), thay `ecc_audit` chỉ trong top này; chứng minh giống hệt ở các chân theo từng chu kỳ |

## 3. Giao diện thêm vào so với `triad_bisr_top`

| Tín hiệu | Hướng | Ý nghĩa |
|---|---|---|
| `scrub_start` | vào | Mức. Khi rỗi và không BIST thì bắt đầu một lượt qua mọi địa chỉ; giữ ở 1 thì chạy liên tục |
| `cfg_promote` | vào | 1: lỗi cứng được chuyển sang từ dự phòng còn trống |
| `scrub_busy`, `scrub_done` | ra | Đang chạy; xung một chu kỳ khi xong một lượt |
| `ev_valid`, `ev_kind[1:0]`, `ev_addr[AW-1:0]` | ra | Nhật ký sự kiện: 0 = lỗi mềm đã sửa, 1 = lỗi cứng đã chuyển sang từ dự phòng, 2 = lỗi cứng để lại cho ECC, 3 = không sửa được |
| `stat_soft[7:0]` | ra | Số lỗi mềm đã sửa (bão hoà) từ lần BIST gần nhất |
| `stat_promoted[QW-1:0]` | ra | Số từ đã chuyển từ lần BIST gần nhất |
| `stat_ecc_field[AW:0]` | ra | Số từ có lỗi cứng để lại cho ECC trong lượt hoàn tất gần nhất |
| `budget_alarm` | ra | `stat_ecc_field > cfg_k` ở lượt hoàn tất gần nhất |
| `scrub_ue`, `scrub_ue_addr[AW-1:0]` | ra | Cờ dính và địa chỉ của lỗi không sửa được đầu tiên |

`bist_start` có ưu tiên: lượt scrub đang chạy bị huỷ, bộ đếm và cờ bị xoá. `sig_shift` bị bỏ qua khi
đang scrub. Người dùng không bao giờ bị chặn hay trễ: cổng người dùng giữ nguyên định thời (dữ liệu sau ba
sườn clock).

## 4. Máy trạng thái (cho một địa chỉ `a`)

```
RD    : yêu cầu đọc a ở cổng 1; xoá dirty
WAIT  : chờ kết quả (ba sườn clock)
EVAL  : dirty                         -> RD (đọc lại từ đầu)
        không lỗi, lần đọc 1          -> địa chỉ kế
        không lỗi, lần đọc 2          -> sự kiện 0 (mềm), địa chỉ kế
        không sửa được                -> sự kiện 3, cờ scrub_ue, địa chỉ kế
        sửa được, lần đọc 1           -> WB
        sửa được, lần đọc 2 (cứng)    -> còn từ dự phòng, cfg_promote, a chưa ở từ dự phòng -> MIG
                                         ngược lại -> sự kiện 2, đếm, địa chỉ kế
WB    : dirty -> RD.  Chu kỳ người dùng rỗi (req_en = 0): ghi giá trị đã sửa vào a qua đường ghi
        thường (mã hoá + lái cột), rồi RD cho lần đọc 2
MIG   : dirty -> RD.  Chu kỳ không có lệnh ghi của người dùng vào a: cấp từ dự phòng kế tiếp cho a
        cùng từ mã đã sửa trong một sườn clock; sự kiện 1; địa chỉ kế
```

`dirty` được đặt bởi mọi lệnh ghi của người dùng vào đúng địa chỉ `a` kể từ chu kỳ yêu cầu đọc (kể cả
chính chu kỳ đó) cho tới khi kết quả được dùng. Nó xử lý ba tình huống: (a) macro không bảo đảm dữ liệu
cổng 1 khi cổng 0 ghi cùng địa chỉ trong cùng chu kỳ; (b) giá trị bộ scrub đang giữ đã cũ vì người dùng
vừa ghi giá trị mới; (c) chuyển sang từ dự phòng bằng dữ liệu cũ. Trong cả ba, bộ scrub bỏ kết quả và
đọc lại.

Địa chỉ đã nằm ở từ dự phòng đi qua cùng máy trạng thái (đường đọc cổng 1 giải mã dữ liệu của từ dự
phòng), nên upset trong flip-flop của từ dự phòng cũng được ghi lại; chỉ khác là không có bước MIG.

## 5. Bất biến phải kiểm

- **I1 – trong suốt:** không bật scrub thì `triad_life_top` cho kết quả BIST và số chu kỳ giống
  `triad_bisr_top` trên cùng vector hồi quy.
- **I2 – toàn vẹn dữ liệu:** với mọi xen kẽ giữa lưu lượng người dùng và scrub, mỗi lần đọc trả đúng
  giá trị ghi gần nhất, miễn là không từ nào đang dùng có quá một bit lỗi cùng lúc.
- **I3 – hội tụ:** sau một lượt không có lưu lượng và không có sự kiện mới, lượt kế tiếp không còn sự
  kiện 0 hay 1, và số sự kiện 2 của nó bằng `stat_ecc_field`.
- **I4 – khớp mô hình:** ở chế độ không có lưu lượng, dãy sự kiện (địa chỉ, loại), bảng từ dự phòng và
  các bộ đếm khớp mô hình hành vi `model/triad/scrub.py`.

## 6. Mô hình vòng đời và các chính sách

`model/triad/lifecycle.py` (viết riêng, không dùng chung mã với RTL) so năm chính sách trên cùng dãy lỗi
cứng phát sinh theo thời gian: chỉ ECC; scrub; BIST lại định kỳ lúc khởi động với bộ cấp phát chính xác
và ngân sách K; scrub + chuyển sang từ dự phòng (TRIAD-L); cả hai. Giả định, công thức và kết quả ghi ở
mục riêng của `docs/07_reliability.md` khi có số.

## 7. Kết quả (RTL cuối, 2026-11-30)

Mọi con số dưới đây ứng với RTL sau lần sửa ở mục 7.3; toàn bộ kiểm chứng đã chạy lại trên RTL đó.

### 7.1 Kiểm chứng

| Nội dung | Kết quả | Nguồn |
|---|---|---|
| I1 – trong suốt: `triad_life_top` không bật scrub so với `triad_bisr_top`, cùng vector | 35 000 bản đồ ở 4 cấu hình, 0 sai khác, tổng số chu kỳ từng shard giống hệt | `results/verification/rtl_life_transparency.csv` |
| I4 – lượt scrub không lưu lượng so với `model/triad/scrub.py` (dãy sự kiện, bảng từ dự phòng, bộ đếm) | 75 006 lượt trên 30 000 chip ở 3 cấu hình (256×24 P16 R2: 20 000; P8 R4: 5 000; 256×32 P16 R2: 5 000), 0 sai khác | `results/verification/rtl_mass_life.csv` |
| I2, I3 – lưu lượng người dùng ngẫu nhiên chạy cùng bộ scrub (tới 1 lệnh mỗi chu kỳ, một nửa nhắm quanh địa chỉ đang scrub) | 60 000 đợt, 39 171 850 lần đọc đều trả đúng giá trị ghi gần nhất, 0 cờ lỗi không sửa được; sau mỗi đợt hai lượt yên tĩnh thoả I3 | cùng file |
| Test có hướng cocotb (gồm quét lệnh ghi của người dùng ở mọi độ lệch −3…+14 chu kỳ quanh lần đọc của bộ scrub) | 19/19 ở 256×24 và 19/19 ở 256×32 | `results/verification/life_directed.csv` |
| Lỗi cố ý chèn vào `scrub_ctrl`, `triad_ldp`, `triad_life_top` | 16/16 bị phát hiện (11 bởi scoreboard, 5 chỉ bởi test có hướng) | `results/verification/life_mutation.csv` |
| Coverage của scoreboard (256×24 P16 R2) | `scrub_ctrl` 57/58 dòng, 454/498 toggle; `triad_ldp` 49/50 dòng, 3064/3080 toggle; dòng chưa phủ của `scrub_ctrl` là nhánh `default` không tới được | `results/verification/rtl_mass_life_uncovered_*.txt` |
| Lint Verilator `-Wall`, ba bộ tham số | 0 cảnh báo | |
| File lõi và TRIAD-M | không đổi (`git diff` rỗng) | |

Hai test được thêm vì lỗi chèn chỉ ra chỗ hở của bộ test, không phải của thiết kế: upset lần hai vào flip-flop
của từ dự phòng giữa lần ghi lại và lần đọc lại (t14), và 24 lỗi mềm dưới lưu lượng đọc ngẫu nhiên phải đều
được báo là lỗi mềm (t16).

### 7.2 Chi phí

- Diện tích cell sau tổng hợp (256×24, 16 phân vùng, 2 từ dự phòng): 132 341 µm² so với 119 588 µm² của wrapper
  gốc (đã có kiểm toán), tức thêm 12 753 µm² (+10,7 %): `scrub_ctrl` 3 990 µm² (91 flip-flop), datapath thêm phần
  lớn còn lại (bộ giải mã thứ hai, đường đọc cổng 1, bộ mã hoá cho bước chuyển) và mux ở top. Nguồn: `results/ppa/synth_life.csv`.
- Một lượt scrub trên bộ nhớ sạch 256 từ: 1 281 chu kỳ (5 chu kỳ mỗi từ).

### 7.3 Layout (LibreLane, thiết lập của `p4_ll8`; layout hiện tại `p11_l1` ở 20 ns, die 1300×840)

| Lần | Thay đổi | Setup max_ss / nom_ss / min_ss (ns) | Hold xấu nhất (ns) | Routing / LVS / antenna / DRC (macro trừu tượng) |
|---|---|---|---|---|
| `p6_l1` | RTL đầu tiên | −2,12 / −1,70 / −1,18 | +0,06 | 0 / 0 / 0 / 0 |
| `p6_l2` | chọn người dùng/scrub ở cổng 0 bằng `req_en`; `wb_en` không còn qua bộ so địa chỉ (hai dòng RTL) | +1,65 / +1,97 / +2,28 | +0,10 | 0 / 0 / 0 / 0 |

- **Nguyên nhân lần 1 trượt:** tín hiệu cho phép ghi lại phụ thuộc phép so địa chỉ người dùng với địa chỉ đang
  scrub, và tín hiệu đó lại chọn địa chỉ đi vào bảng lái cột, nên đường `req_addr` → bộ so → mux địa chỉ → bảng
  lái cột → `din0` của macro dài thêm. Cả hai là thừa: khi người dùng không có lệnh thì phép so bằng 0, và việc
  chọn giữa người dùng với bộ scrub chỉ cần `req_en`. Sau khi sửa, đường ghi vào macro còn dư 3,47 ns ở góc chậm
  nhất, và đường tới hạn là thanh ghi–thanh ghi.
- **`p6_l2`** (của RTL trước kiểm toán, giữ lại làm mốc lịch sử): setup/hold đạt ở cả 9 góc ở 20 ns.
- **`p10_l10`** (lịch sử): ở 20 ns năm lần chạy thất bại — hai lần crash legalise diode antenna, ba lần sạch
  vật lý nhưng trượt setup 0,33–0,70 ns ở góc chậm nhất, đỉnh đầu cuối trong cone kho từ ECC — nên bản đó đóng ở
  21 ns trên die cao thêm 120 µm.
- **`p11_l1`** (được chọn, `results/asic/CURRENT_LIFE`): vì 255 đường xấu nhất của `p10_l10` đều là phép tra cứu
  của kho từ ECC chạy tiếp vào write-enable của 248 flip-flop, TRIAD-L dùng một bản kho thứ hai `rtl/ecc_audit_p.v`
  (thêm một tầng thanh ghi), được chứng minh giống hệt `ecc_audit` ở các chân theo từng chu kỳ — không chặn trên
  kho thu nhỏ, chặn tới độ sâu 45 ở kích thước thật. Layout đóng ở **20 ns — cùng clock của lõi** trên cùng die
  1300×840: setup xấu nhất +0,80 ns, hold +0,20 ns ở cả 9 góc; cone xấu nhất giờ là thanh ghi background của máy
  March, cone của kho còn 3,66 ns; KLayout DRC 0; Magic DRC 0 khi trừu tượng macro; mô phỏng mức cổng không SDF
  đạt 8/8 gồm cả ca coupling với cùng số chu kỳ như `p10_l10` (`results/asic/p11_l1/`). Die vẫn cao thêm 120 µm —
  phần giá của kiểm toán còn lại.
- **Còn mở, như `p4_ll8`:** max slew 605 chân ở góc điển hình / 10 995 ở góc chậm nhất, fanout 2 798, max cap
  22 / 37. Không được gọi là sạch sign-off.
- **Công suất ước lượng không vector, góc điển hình:** 19,5 mW so với 10,9 mW của `p4_ll8`. Phần của macro tăng
  từ 0,97 lên 1,93 mW vì cổng 1 nay được cấp clock; phần còn lại là logic tổ hợp dưới giả định hoạt động mặc
  định của công cụ. Chưa có ước lượng công suất dựa trên mô phỏng.
- 58 252 cell chuẩn, die 0,936 mm² (không đổi), mật độ 48,9 %.

### 7.4 Giới hạn

- Chỉ mô phỏng; lỗi được chèn là stuck-at và lật bit. Không có lỗi chập chờn, không có hỏng cứng của flip-flop
  từ dự phòng.
- Người dùng ghi liên tục vào đúng địa chỉ đang scrub sẽ làm bộ scrub đọc lại mãi từ đó (không có giới hạn số
  lần thử).
- `stat_ecc_field` đếm các từ có lỗi cứng **đang lộ ra** trong lượt đó; lỗi cứng bị dữ liệu che thì không thấy.
- Không lái lại cột dự phòng khi đang chạy; chỉ làm cho wrapper một bộ nhớ, chưa có cho TRIAD-M.
- GLS không có trễ; mô hình timing của macro là mô hình góc điển hình của OpenRAM dùng cho cả chín góc.
- So chính sách theo vòng đời là mô hình Python với tốc độ giả định (`docs/07_reliability.md`), không nối với RTL.
