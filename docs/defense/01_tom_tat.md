# 01 — Tóm tắt một trang

## Bài toán

Bộ nhớ nhúng được sửa bằng hàng/cột dự phòng, và nhiều bộ nhớ còn có mã sửa lỗi (ECC) cho lỗi mềm. Cho ECC "gánh"
luôn lỗi cứng thì tăng yield, nhưng từ nào đã dùng ECC cho lỗi cứng thì mất bảo vệ trước lỗi mềm. Đề tài xét bài toán
phân bổ **đồng thời** ba tài nguyên: từ dự phòng (R), cột dự phòng (S) và ECC, trong đó số từ nhờ ECC bị chặn bởi
một **ngân sách K** lập trình được, rồi hiện thực bộ phân bổ đó trên chip quanh một macro OpenRAM sky130 không sửa đổi.

## Đóng góp theo ba mức (xem `docs/claims.yaml`)

**Mức 1 – nhận là mới, phạm vi hẹp, có chứng minh** (luôn nói kèm "theo hiểu biết của chúng tôi, dựa trên tóm tắt
các công trình đã khảo sát"):
1. Chặn trên `R + S(R+K) + K` số từ lỗi còn lại sau must-repair có ngân sách, và chặn này đạt được.
2. Bộ giải chính xác (rẽ ba nhánh + mua lại), đa thức khi S cố định; bài toán NP-đầy đủ với mọi K cố định.
3. Phân rã chính xác theo phân vùng địa chỉ với từ dự phòng gộp và ngân sách K chung (quy hoạch động).
Cả ba được hình thức hoá bằng Lean 4: 19 định lý, không `sorry`.

**Mức 2 – kỹ thuật, có số đo:** RTL-to-GDS mở quanh macro thật; RTL khớp mô hình vàng; so với autoMBIST trên cùng bản
đồ lỗi; chi phí độ tin cậy theo FIT; diện tích, thời gian test; hệ ba bộ nhớ dùng chung lõi (TRIAD-M).

**Mức 3 – tái hiện/tích hợp, không nhận mới:** ý tưởng ngân sách ECC, lái cột theo phân vùng, sửa khi vận hành
(TRIAD-L), SoC PicoRV32 (TRIAD-SoC), baseline kiểu EBISR.

## Con số chính

| Nội dung | Kết quả | Nguồn |
|---|---|---|
| Số khuyết tật chịu được ở tỉ lệ sửa 90 %, DATE'06 trên ma trận, R = 2, S = 2 | 2,8 (2D chính xác) → 6,6 (K = 8) → 18,7 (K = 8, 16 phân vùng) | `results/protocol/` |
| Cùng chỉ số, Öhler d2 (20 % lỗi đường) | 2,4 → 3,9 → 4,1 | `results/protocol/` |
| Giá độ tin cậy | mỗi từ nhờ ECC thêm 0,0145 FIT lỗi phát hiện được; K = 8 chặn ở 0,116 FIT (giả định 1000 FIT/Mbit) | `results/reliability/` |
| RTL so với mô hình vàng | 182 000 bản đồ lỗi, 6 cấu hình, 0 sai khác; 30/30 lỗi chèn bị bắt; 7 800 die lỗi ngoài stuck-at, 0 lọt/vượt ngân sách | `results/verification/` |
| Bộ giải so với oracle quy hoạch nguyên độc lập | 348 832 bài toán, 0 sai khác | `results/verification/oracle_sweep.csv` |
| Diện tích logic (16 phân vùng, 2 từ dự phòng) | 119 588 µm², 1 542 flip-flop (kho kiểm toán 11 559 µm²); macro 0,19 mm² | `results/ppa/` |
| Layout một bộ nhớ (`p10_c1`, RTL có kiểm toán) | 20 ns (50 MHz), die 0,936 mm²; setup +0,88 ns, hold +0,12 ns ở 9 góc; định tuyến, LVS, antenna 0 | `results/asic/p10_c1/` |
| Thời gian BIST (bộ nhớ lỗi, sửa được) | 153 640 chu kỳ = 3,07 ms | `results/verification/bist_time.csv` |
| TRIAD-M, ba bộ nhớ 512 + 256 + 256 | 50 000 chip khớp mô hình; logic gộp rẻ hơn nhiều ba wrapper riêng; layout `p10_m5c` của RTL đã kiểm toán đạt timing ở 21 ns, die rộng thêm 40 µm (1320×1600), margin setup chỉ 0,03 ns | `results/multimem/`, `results/asic/p10_m5c/` |
| TRIAD-L | 39 171 850 lần đọc dưới lưu lượng đều đúng; layout `p11_l1` đạt timing ở 20 ns — cùng clock của lõi — nhờ kho từ ECC có tầng thanh ghi (chứng minh giống hệt bản tổ hợp ở các chân), die cao thêm 120 µm (1300×840) | `results/verification/rtl_mass_life.csv`, `results/asic/p11_l1/` |
| TRIAD-SoC | 7 kịch bản + 20 die ngẫu nhiên khớp mô hình (mô phỏng RTL) | `results/soc/` |

## Điều phải nói thẳng

- Không có silicon. Layout **chưa sạch sign-off**: còn vi phạm slew, fanout, điện dung; Magic báo 568 lỗi bên trong
  macro dùng nguyên; mô hình timing của macro chỉ có góc điển hình; mô phỏng mức cổng không có trễ.
- Bộ nhớ nhỏ (8 kbit), nên logic sửa lỗi bằng khoảng một nửa diện tích macro.
- Hỗn hợp lỗi và tốc độ lỗi mềm là giả định hoặc lấy từ tài liệu; phần lớn công trình liên quan mới đọc được tóm tắt.
- Chứng minh chưa có người thứ hai rà soát; Lean chỉ gắn với mô hình và RTL qua test.
