# 02 — Kịch bản nói 15 phút (18 slide chính)

Slide và paper bằng tiếng Anh; phần nói có thể bằng tiếng Việt. Thời lượng ghi theo phút cộng dồn. Các slide sau
slide "Backup" chỉ mở khi bị hỏi.

| # | Slide | Đến phút | Ý phải nói (một đến ba câu) |
|---|---|---|---|
| 1 | Title | 0:30 | Tên đề tài, tác giả, thầy hướng dẫn. Một câu: bộ tự kiểm – tự sửa cho SRAM nhúng, phân bổ đồng thời ba loại tài nguyên, làm tới layout bằng công cụ mở. |
| 2 | The problem | 1:30 | Sửa bằng hàng/cột dự phòng là cũ; ECC vốn để chống lỗi mềm. Dùng ECC che lỗi cứng thì yield tăng nhưng từ đó hết bảo vệ. Câu hỏi của đề tài: dùng ECC cho lỗi cứng **bao nhiêu là vừa**, và làm sao phân bổ **chính xác** trên chip. |
| 3 | What is new and what is not | 2:45 | Nói trước cái **không** mới: ECC cho lỗi cứng, giới hạn do người dùng đặt, lái cột theo phân vùng, dùng chung bộ phân tích, sửa khi vận hành đều đã có. Cái nhận là mới thì hẹp và có chứng minh: chặn trên bộ lưu lỗi, lời giải chính xác dưới ngân sách theo số từ, phân rã chính xác theo phân vùng. "Mới" nghĩa là không tìm thấy trong khảo sát, phần lớn dựa trên tóm tắt. |
| 4 | Formulation | 3:30 | Bản đồ lỗi là đồ thị hai phía từ – cột bit. Một cách sửa: thay tối đa R từ, tối đa S cột; mỗi từ còn lại có nhiều nhất một bit lỗi (ECC sửa được), và số từ như vậy không quá K. K = 0 là bài toán 2D cổ điển. |
| 5 | What can be proved | 4:45 | Bốn kết quả: NP-đầy đủ với mọi K cố định; quy tắc must-repair có tính tới K; chặn `R + S(R+K) + K` và chặn này đạt được; với S cố định thì giải được trong thời gian đa thức bằng cách duyệt tập cột. 19 định lý đã kiểm bằng Lean 4. |
| 6 | Architecture | 5:30 | Macro OpenRAM 256 × 32 dùng nguyên: 30 bit từ mã (24 dữ liệu + 6 kiểm tra) và 2 cột dự phòng. Hai từ dự phòng là flip-flop trong wrapper. Mỗi phân vùng 16 từ có một mục trong bảng lái cột. |
| 7 | Three passes and an audit | 6:15 | Lượt 1: March C− từng phân vùng, duyệt các cặp cột, tính số từ nhờ ECC theo số từ dự phòng được cấp. Quy hoạch động chia từ dự phòng và kiểm K. Lượt 2: lập trình bảng lái cột và từ dự phòng. **Kiểm toán: một lượt March thô trên cả bộ nhớ đếm mọi từ nhờ ECC vào kho — vì test từng phân vùng không thấy lỗi coupling giữa hai phân vùng.** Lượt 3: March lại qua datapath đã sửa, mỗi lần đọc được ECC sửa cũng cộng vào kho; đạt chỉ khi kho ≤ K. |
| 8 | Why partitions | 7:00 | Một cột dự phòng sửa được một bit **khác nhau** ở mỗi phân vùng, nên hai cột dự phòng xử lý được nhiều lỗi rải rác hơn hẳn. Cơ chế này đã có (Rab, Bawa, Touba 2009); phần của đề tài là phân bổ chính xác cùng với từ dự phòng và K. |
| 9 | Repair rate | 8:15 | Cùng 10 000 bản đồ lỗi cho mọi thuật toán. Không có lỗi đường (DATE'06 trên ma trận): 2,8 → 18,7 khuyết tật ở tỉ lệ sửa 90 %. Có 20 % lỗi đường (Öhler d2): chỉ 2,4 → 4,1. **Lợi ích phụ thuộc hỗn hợp lỗi**, không phải lúc nào cũng lớn. |
| 10 | Reliability cost | 9:00 | Mỗi từ nhờ ECC thêm 0,0145 FIT lỗi phát hiện được (giả định 1000 FIT/Mbit). Chi phí tuyến tính theo số từ, nên K là trần: K = 8 thì tối đa 0,116 FIT. Tốc độ lỗi mềm lấy từ tài liệu, không đo trên macro này. |
| 11 | Verification | 10:00 | RTL so với mô hình Python trên 182 000 bản đồ lỗi, 0 sai khác; mô hình so với vét cạn và với oracle quy hoạch nguyên độc lập (348 832 bài toán). 30/30 lỗi cố ý chèn bị bắt. Mã SEC-DED được chứng minh hình thức. |
| 12 | Physical design | 11:00 | LibreLane, 20 ns, die 0,936 mm². Đạt: định tuyến, LVS, antenna, setup/hold ở 9 góc, DRC khi coi macro là hộp đen. **Chưa đạt**: slew, fanout, điện dung; nên không gọi là sạch sign-off. |
| 13 | Pooled against independent | 12:00 | Cùng lõi phục vụ ba bộ nhớ 512 + 256 + 256 với từ dự phòng gộp. Öhler d2, K = 0: wrapper riêng 2+2+2 chịu 2,0 khuyết tật, gộp 6 từ chịu 6,6. Logic 172 898 µm² so với 329 507 µm². Layout đạt timing ở 21 ns, không phải 20 ns. |
| 14 | In-field repair | 12:45 | Bộ scrub đọc qua cổng đọc thứ hai của macro, phân biệt lỗi mềm/cứng bằng ghi lại rồi đọc lại, chuyển từ có lỗi cứng sang từ dự phòng trống. Kỹ thuật đã công bố, ở đây là tích hợp. 39 triệu lần đọc dưới lưu lượng đều đúng. |
| 15 | Lifetime | 13:30 | Mô hình với tốc độ giả định. Scrub đơn thuần không giúp lỗi cứng. Chuyển sang từ dự phòng giúp 24 lần khi ít lỗi, 1,7 lần khi nhiều. Chạy lại BIST lúc khởi động mới là cơ chế mạnh; scrub có ích khi hệ ít khởi động lại. |
| 16 | RISC-V core | 14:00 | PicoRV32 không sửa đổi chạy BIST, nạp chương trình vào bộ nhớ đã sửa và chạy từ đó. Trình diễn trong mô phỏng; autoMBIST đã làm điều tương tự trước. |
| 17 | Limitations | 14:40 | Không có silicon; bộ nhớ nhỏ; hỗn hợp lỗi là giả định; layout chưa sạch sign-off; chứng minh chưa có người thứ hai rà soát. |
| 18 | Conclusion | 15:00 | Coi ECC là tài nguyên sửa có ngân sách và lái cột theo phân vùng thì bộ phân bổ nhỏ trên chip vẫn chính xác, và người thiết kế chặn được chi phí lỗi mềm. Toàn bộ mã, số liệu và trang web là mở. |

## Ba câu không được nói

1. "Lần đầu tiên kết hợp ECC với dự phòng" hoặc "ngân sách ECC lập trình được là mới".
2. "Layout sạch sign-off" hoặc "đã kiểm trên silicon".
3. "Phân vùng luôn tốt hơn" — với lỗi đường thì gần như không hơn.

## Nếu chỉ còn 10 phút

Bỏ slide 7, 13, 15, 16 (nói một câu ở slide 18 rằng cùng lõi đã được mở rộng cho ba bộ nhớ, sửa khi vận hành và một lõi
RISC-V). Giữ nguyên slide 3, 9, 12 và 17.
