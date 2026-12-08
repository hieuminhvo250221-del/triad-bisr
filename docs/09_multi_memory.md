# TRIAD-M: nhiều bộ nhớ dùng chung một bộ phân tích (đặc tả pha 5)

Mức tuyên bố: **kỹ thuật (mức 2)**. Dùng chung bộ phân tích, dùng chung phần tử dự phòng giữa các bộ nhớ đều đã
có công trình trước (`docs/08_prior_art_survey.md`, mục 2.3). Phần mức 1 duy nhất liên quan là Mệnh đề 8 (phân rã
theo phân vùng, đã có trong Lean), ở đây áp cho các cửa sổ của nhiều bộ nhớ.

## 1. Ý tưởng

Bộ lõi tự kiểm tra/tự sửa của TRIAD-P vốn làm việc theo **cửa sổ 16 từ**: March thô một cửa sổ, liệt kê phương án
lái cột của cửa sổ đó, rồi quy hoạch động chia R từ dự phòng giữa các cửa sổ sao cho tổng số từ dựa vào ECC nhỏ
nhất và không vượt K. Lõi này không cần biết các cửa sổ thuộc cùng một macro hay không.

TRIAD-M xếp các bộ nhớ vào một **không gian địa chỉ ảo** có kích thước là luỹ thừa của 2: bộ nhớ m chiếm
`[base_m, base_m + N_m)`, `base_m` chia hết cho `N_m`. Lõi (`bisr_ctrl`, `mbist_march`, `alloc_enum`, `alloc_dp`)
được dùng lại **nguyên văn** trên không gian ảo đó. Phần mới chỉ gồm:

| Khối | Việc |
|---|---|
| `triad_multi_top` | Giải mã địa chỉ ảo → bộ nhớ; ghép cổng người dùng riêng của từng bộ nhớ; mux dữ liệu đọc về cho March |
| `triad_mdp` (mỗi bộ nhớ một bản) | Mã hoá/giải mã ECC, bảng lái cột của riêng bộ nhớ đó, đường đọc 3 tầng; không chứa từ dự phòng |
| `spare_pool` (một bản) | R từ dự phòng dùng chung, mỗi từ gắn địa chỉ ảo (tức là gồm cả mã bộ nhớ); tra cứu và ghi cho từng cổng |

Hệ quả:

- **Mô hình vàng** của TRIAD-M là `hwmodel.allocate` trên bộ nhớ ảo (`model/triad/multimem.py` chỉ đổi qua lại
  giữa hai cách nhìn). Chữ ký sửa lỗi cũng là `hwmodel.signature` của cấu hình ảo.
- **Tính chính xác**: từ dự phòng gộp và ngân sách K toàn chip chính là "từ dự phòng và K dùng chung giữa các
  phân vùng" của Mệnh đề 8. `model/tests/test_multimem.py` đối chiếu với ILP, với bộ giải phân vùng và với vét cạn
  (có cả cột dự phòng lỗi).
- **Gộp không bao giờ kém hơn chia**: mọi cách sửa của các khối độc lập (R_m, K_m) là một cách sửa của hệ gộp
  (ΣR_m, ΣK_m). Test kiểm tra điều này trên từng bản đồ.

## 2. Cấu hình

| Tham số | Giá trị mặc định | Ghi chú |
|---|---|---|
| Bộ nhớ | 512 + 256 + 256 từ | macro sky130 32×512 và 32×256 có sẵn, dùng nguyên |
| Dữ liệu / mã | 24 bit, Hsiao (30,24), 2 cột dự phòng → 32 bit vật lý | chung cho mọi bộ nhớ |
| Cửa sổ | 16 từ | 32 + 16 + 16 = 64 cửa sổ |
| R (gộp) | 2 (quét 2, 4, 6) | |
| K (toàn chip) | lập trình được, 0..31 | |

Các cấu hình để đo diện tích theo số bộ nhớ: 256; 256+256; 512+256+256; 4×256.

## 3. Giới hạn của bản hiện thực (ghi rõ trong paper)

- Mọi bộ nhớ cùng bề rộng từ. Bề rộng khác nhau cần mặt nạ trong bộ March và bộ phân tích; mô hình thì không cần.
- Tổng số từ phải là luỹ thừa của 2 và mỗi bộ nhớ nằm ở địa chỉ chia hết cho kích thước của nó (ví dụ 512+256
  không được). Lõi dùng lại nguyên văn nên không bỏ qua được "lỗ" trong không gian địa chỉ.
- BIST chạy tuần tự qua mọi cửa sổ của mọi bộ nhớ; trong lúc đó mọi cổng người dùng đều bị khoá. Thời gian test
  xấp xỉ tổng thời gian của từng bộ nhớ.
- Sau BIST các cổng người dùng độc lập và chạy đồng thời; một từ dự phòng thuộc về đúng một bộ nhớ nên không có
  tranh chấp ghi.

## 4. Thí nghiệm

1. **RTL so với mô hình vàng**: hồi quy Verilator trên bản đồ lỗi ngẫu nhiên (mọi 32 bit vật lý, kể cả cột dự
   phòng), test có hướng bằng cocotb, lỗi cố ý chèn vào phần mới. Với một bộ nhớ, `triad_multi_top` phải cho đúng
   kết quả và số chu kỳ của `triad_bisr_top`.
2. **Gộp so với chia** (`model/analysis/multimem_yield.py`): tỉ lệ sửa theo số khuyết tật của cả chip, cùng bản đồ
   cho mọi phương án; khuyết tật rơi vào bộ nhớ theo xác suất tỉ lệ với kích thước.
3. **Diện tích**: tổng hợp TRIAD-M với 1..4 bộ nhớ so với tổng các wrapper TRIAD-P độc lập.
4. **P&R** với ba macro: ở 20 ns setup thiếu 0,34–0,44 ns tại một góc, ở 21 ns đạt cả 9 góc. Layout hiện tại
   `p10_m5c` là của RTL đã kiểm toán: placement theo timing crash xác định trên die 1280 µm ban đầu (lỗi RSZ-2008
   của OpenROAD đã ghim), die rộng thêm 40 µm (1320×1600) thì thoát; margin mỏng — setup xấu nhất +0,03 ns ở góc
   chậm nhất là đường ghi của macro 512 từ (`results/asic/p10_m5c/`, bảng `results/asic/librelane_multi_run_table.csv`).
   Chưa sạch sign-off (slew, fanout, cap).
