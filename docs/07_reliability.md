# 07 — Chi phí độ tin cậy của việc sửa lỗi bằng ECC (FIT)

Mã: `model/triad/reliability.py`, `model/analysis/fit_report.py`. Số liệu: `results/reliability/`.
Chạy lại: `PYTHONPATH=model python model/analysis/fit_report.py build/proto build/export/reliability`.

## Mô hình

Chỉ xét upset đơn bit, độc lập, tốc độ λ mỗi bit-giờ. Không mô hình hoá upset nhiều bit (MBU).

- **Từ sạch** (n = 30 bit mã): hỏng khi hai upset tích luỹ trong thời gian sống T của dữ liệu:
  tốc độ `C(n,2)·λ²·T`, bị phát hiện (DUE).
- **Từ tiêu ECC** (một bit lỗi cứng): lỗi cứng chỉ là lỗi khi bit lưu khác giá trị kẹt (xác suất kích
  hoạt a = 1/2 với dữ liệu ngẫu nhiên). Khi đó một upset ở n−1 bit còn lại thành lỗi kép:
  tốc độ `a·(n−1)·λ` (DUE). Hai upset trong T thành lỗi ba: `a·C(n−1,2)·λ²·T`; bộ giải mã (30,24)
  sửa sai 93,1 % số mẫu lỗi ba (vét cạn 4060 mẫu), phần đó là lỗi im lặng (SDC).

## Giả định số

assumptions: 1000 FIT/Mbit, lifetime 8760 h, activation 0.5. Chưa có số đo soft-error cho macro này; FIT tỉ lệ thuận với giá trị giả định ở số hạng chính.
Thiết kế không có bộ scrub, nên T là thời gian giữa hai lần ghi lại. (Đúng với wrapper gốc; từ pha 6 có bộ scrub tuỳ chọn, xem mục vòng đời ở cuối file và `docs/10_infield.md`.)

## Kết quả

- 256x30 memory, no consumed word: DUE 9.755e-07 FIT, SDC 0.000e+00 FIT
- each consumed word adds: DUE 0.01450 FIT, SDC 1.656e-09 FIT
- 256x24 memory without ECC: SDC 6.144 FIT
- Số hạng chính tuyến tính theo số từ tiêu ECC E, nên ngân sách K chặn trên DUE ở K × 0,0145 FIT
  (K = 8: 0,116 FIT).

Hỗn hợp `mixed`, R = 2, S = 2, K = 8, 10 000 bản đồ mỗi điểm. E là trung bình trên các die sửa được
của từng thuật toán; cột "TRIAD cùng die" là E của TRIAD không phân vùng trên đúng các die mà baseline
sửa được.

| Khuyết tật | Thuật toán | Tỉ lệ sửa | E | TRIAD cùng die | FIT DUE |
|---|---|---|---|---|---|
| 4 | TRIAD | 0,986 | 0,44 | | 0,0064 |
| 4 | TRIAD-P16 | 0,986 | 0,03 | | 0,0004 |
| 4 | ECC-trước, không mua lại | 0,828 | 4,63 | 0,41 | 0,0672 |
| 8 | TRIAD | 0,914 | 4,47 | | 0,0648 |
| 8 | TRIAD-P4 | 0,930 | 1,51 | | 0,0219 |
| 8 | TRIAD-P16 | 0,930 | 0,53 | | 0,0076 |
| 8 | ECC-trước + mua lại | 0,687 | 4,33 | 4,27 | 0,0628 |
| 8 | ECC-trước, không mua lại | 0,245 | 6,69 | 3,88 | 0,0970 |
| 12 | TRIAD | 0,373 | 7,22 | | 0,1046 |
| 12 | TRIAD-P16 | 0,788 | 1,27 | | 0,0185 |

Nhận xét:
- Trên cùng die, TRIAD dùng ít từ ECC hơn ECC-trước rõ rệt khi ít khuyết tật (0,41 so với 4,63), và
  gần bằng "ECC-trước + mua lại" (4,27 so với 4,33); khác biệt với baseline sau nằm ở tỉ lệ sửa.
- Bộ tham lam cùng công thức cho E gần như bằng bộ chính xác (xem `fit_summary.csv`).
- Phân vùng giảm E mạnh nhất: P16 giảm khoảng 8 lần ở 8 khuyết tật.
- "ECC-trước" ở đây là `ef_exact` (ECC trước, rồi phân tích spare chính xác, không mua lại). Các baseline
  ECC-trước được cài theo mô tả tóm tắt của EBISR, chưa đối chiếu toàn văn bài gốc.

## Vòng đời: lỗi cứng phát sinh khi vận hành và năm chính sách (pha 6, 2026-11-29)

Mã: `model/triad/lifecycle.py`, `model/analysis/lifecycle_report.py`, test `model/tests/test_lifecycle.py`.
Số liệu: `results/lifecycle/` (`lifecycle.csv` có khoảng tin cậy Wilson 95 %, `lifecycle_summary.md` là bảng đầy đủ).
Chạy lại: `PYTHONPATH=model python model/analysis/lifecycle_report.py --trials 100000 --out build/export/lifecycle`
(khoảng 2,5 giờ trên 6 lõi).

### Mô hình

Một die rời nhà máy sau khi được `hwmodel.allocate` sửa với ngân sách K. Trong đời sống (10 năm = 87 600 giờ),
ô nhớ kẹt mới xuất hiện theo quá trình Poisson, rải đều trên mọi từ và mọi bit vật lý (30 bit mã + 2 cột dự
phòng); H là số ô kẹt mới kỳ vọng trong cả đời. Cùng một dãy sự kiện được đưa cho mọi chính sách.

| Chính sách | Việc làm khi vận hành |
|---|---|
| Chỉ ECC | không làm gì; lỗi cứng đơn ở lại với ECC |
| Scrub | ghi lại lỗi mềm định kỳ; lỗi cứng vẫn ở lại với ECC (không đổi sự kiện lỗi cứng nào) |
| BIST lại lúc khởi động | cứ mỗi chu kỳ khởi động, BIST chạy lại và cấp phát lại toàn bộ bằng bộ cấp phát chính xác với ngân sách K |
| Chuyển sang từ dự phòng (TRIAD-L) | scrub tìm từ có một lỗi cứng và chuyển nó sang từ dự phòng còn trống |
| Cả hai | TRIAD-L giữa hai lần khởi động, BIST lại lúc khởi động |

Cách đếm:
- Từ đang dùng có đúng một lỗi cứng hiệu dụng thì nhờ ECC; thời gian ở trạng thái đó cho ra tốc độ DUE do lỗi
  mềm như mô hình tĩnh ở trên.
- Lỗi cứng thứ hai rơi vào một từ đang nhờ ECC được tính là **lỗi không sửa được khi đang chạy** ngay lúc xuất
  hiện. Đây là giả định bảo thủ, áp như nhau cho mọi chính sách (thực tế cần cả hai ô cùng lệch với dữ liệu).
- Ở lần BIST lúc khởi động, nếu bản đồ lỗi tích luỹ không còn sửa được trong ngân sách K thì die bị **loại lúc
  khởi động**. Hai loại sự kiện được báo riêng.
- Ô kẹt chỉ lộ ra khi bit lưu khác giá trị kẹt (xác suất 1/2 lúc xuất hiện, sau đó ở mỗi lần ghi lại, trung
  bình 24 giờ một lần). Bộ scrub (chu kỳ 1 giờ) chuyển từ đó đi một chu kỳ scrub sau khi lỗi lộ ra, nếu còn từ
  dự phòng trống.

Không mô hình hoá: lỗi chập chờn, hỏng flip-flop của từ dự phòng, lỗi đường hay lỗi cụm phát sinh khi vận hành.
**H là tham số quét, không phải số đo**: không có dữ liệu lão hoá cho macro này.

### Kết quả (die không có lỗi lúc sản xuất, K = 8, 100 000 die mỗi điểm)

Số die trên 100 000 gặp lỗi không sửa được khi đang chạy trong 10 năm:

| H | Chỉ ECC (và scrub) | TRIAD-L | BIST lại mỗi 30 ngày | TRIAD-L + BIST 30 ngày | BIST lại mỗi năm | TRIAD-L + BIST mỗi năm |
|---|---|---|---|---|---|---|
| 1 | 167 | 7 | 3 | 0 | 16 | 0 |
| 2 | 637 | 82 | 2 | 0 | 53 | 1 |
| 4 | 2 623 | 881 | 13 | 0 | 249 | 1 |
| 8 | 9 691 | 5 596 | 94 | 10 | 1 025 | 58 |

- Cột "chỉ ECC" khớp công thức đóng (xác suất hai ô kẹt rơi vào cùng một từ): test
  `test_ecc_only_failure_probability_matches_the_closed_form`.
- **Scrub đơn thuần không giúp gì với lỗi cứng**; nó chỉ đổi số hạng hai upset trong một từ sạch, vốn không đáng kể.
- **TRIAD-L một mình** giảm 24 lần ở H = 1 và 8 lần ở H = 2, nhưng chỉ còn 1,7 lần ở H = 8: chỉ có hai từ dự
  phòng, hết là hết.
- **BIST lại lúc khởi động mạnh hơn nhiều** vì nó dùng được cả 32 mục lái cột, không chỉ hai từ dự phòng.
  Với hệ khởi động lại thường xuyên, đây là cơ chế chính và phần cứng của nó đã có sẵn từ pha 1.
- **TRIAD-L có ích nhất khi hệ ít khởi động lại**: với BIST mỗi năm, thêm TRIAD-L giảm từ 249 xuống 1 ở H = 4
  và từ 1 025 xuống 58 ở H = 8, vì nó che khoảng trống giữa hai lần khởi động.
- Tốc độ DUE do lỗi mềm (trung bình đời, 1000 FIT/Mbit giả định) ở H = 2: 0,0134 FIT với chỉ ECC, 0,0020 với
  TRIAD-L, 0,0001 với BIST 30 ngày.
- Chu kỳ scrub 1 giờ hay 24 giờ cho cùng kết quả; scrub mỗi 30 ngày làm TRIAD-L + BIST mỗi năm kém đi khoảng
  4 lần ở H = 8 (`results/lifecycle/scrub_720/`, 50 000 die).

### Die đã dùng ECC lúc sản xuất

Với die có 4 khuyết tật lúc sản xuất theo hỗn hợp Öhler d2 (K = 8), lợi ích khi vận hành nhỏ hơn hẳn: ở H = 2,
chỉ ECC 812, TRIAD-L 555, BIST 30 ngày 199, trên 100 000 die. Nguyên nhân là các từ đã nhờ ECC từ lúc sản xuất
và không còn tài nguyên nào để thay: một ô kẹt mới rơi vào đó là mất dữ liệu. Thêm vào đó, BIST lúc khởi động
loại 178 die trên 100 000 vì số từ nhờ ECC vượt K; với "chỉ ECC" các die này vẫn chạy mà không ai biết đã
vượt ngân sách. Với K = 0 cùng hỗn hợp đó, BIST lúc khởi động loại 7,8 % số die ở H = 2: ngân sách chặt đổi lỗi
không sửa được lấy việc loại die sớm. Hỗn hợp DATE'06 ma trận (không có lỗi đường) cho kết quả gần với die sạch.

### Giới hạn

- Mọi tốc độ (H, lỗi mềm, khoảng ghi lại) là giả định; bảng chỉ có ý nghĩa so sánh giữa các chính sách.
- Mô hình vòng đời là Python thuần, không nối với RTL; RTL của TRIAD-L được kiểm riêng bằng scoreboard
  (`docs/10_infield.md`).
- Chính sách "BIST lại" giả định dữ liệu được nạp lại sau khi khởi động (BIST phá nội dung bộ nhớ).
