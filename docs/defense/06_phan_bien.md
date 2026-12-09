# 06 — Sổ nghi ngờ: những câu hỏi phản biện và mức trả lời hiện có

Soạn ngày 2026-12-02 từ bốn thí nghiệm của pha 9. Mỗi dòng có một nhãn:
**[SỐ]** đã trả lời bằng số đo trong `results/`; **[LẬP LUẬN]** chỉ trả lời bằng lập luận; **[CHƯA]** chưa trả lời được.
Chỉ số "n90" = số khuyết tật mỗi bộ nhớ chịu được ở tỉ lệ sửa 90 %. Bảng quét dùng 400 bản đồ lỗi mỗi điểm, bộ nhớ
256 × 30 bit mã, bộ giải chính xác; các dòng S ≠ 2 là kết quả **mô hình**, phần cứng của đề tài chỉ có S = 2.

## A. Về chính bài toán

**A1. Sao không tăng thật nhiều từ dự phòng, cột dự phòng hay ECC cho dễ? [SỐ]**
Vì mỗi loại chữa một kiểu lỗi, lợi ích bão hoà, và mỗi loại có giá riêng. Nguồn: `results/explore/resource_n90.csv`,
`resource_cost.csv`, `results/ppa/synth_r_sweep.csv`.

| Tăng cái gì (16 phân vùng, K = 8) | Öhler d2 (có lỗi đường) | DATE'06 (không lỗi đường) | Giá |
|---|---|---|---|
| Cột S = 0 → 1 → 2 → 3 → 4 (R = 2) | 0,73 → 2,79 → 4,37 → 5,00 → 5,27 | 2,1 → 9,4 → 18,3 → 27,7 → >30 | số phương án phải duyệt 1 → 31 → 466 → 4 526 → 31 931; số bit vật lý 30 → 34, **macro chỉ có 32** |
| Từ R = 0 → 1 → 2 → 4 → 8 (S = 2) | 0,79 → 0,94 → 4,37 → 6,90 → 9,11 | 10,4 → 15,5 → 18,3 → 23,0 → 29,7 | diện tích logic 99 895 (R = 1) → 104 645 → 115 971 → 145 023 µm² (R = 8); thêm một bộ so địa chỉ trên đường đọc cho mỗi từ |
| Ngân sách K = 0 → 2 → 8 → 32 → 256 (R = 2, S = 2) | 2,84 → 4,09 → 4,37 → 4,47 → 4,54 | 7,3 → 11,5 → 18,3 → 25,3 → 25,3 | trần lỗi mềm 0 → 0,029 → 0,116 → 0,464 → 3,71 FIT |

Ba điều đọc được từ bảng:
- Có lỗi đường thì **cột bão hoà** (S = 3, 4 gần như không thêm gì) và **K bão hoà ở khoảng 2–8**; chỉ từ dự phòng còn giúp.
  Dưới 2 từ dự phòng thì gần như vô dụng, vì một lỗi word-line làm hỏng 2 từ.
- Không có lỗi đường thì cột lái theo phân vùng là thứ đáng giá nhất, nhưng S = 3 đã không vừa macro 32 bit.
- Cho ECC "thoải mái" (K = 256) không tốt hơn K = 32 về tỉ lệ sửa mà trần lỗi mềm tăng 8 lần.

**A2. Bỏ phân vùng, dồn hết vào từ dự phòng thì sao? [SỐ]**
Phụ thuộc hỗn hợp lỗi. Ở K = 8: 8 từ dự phòng không phân vùng so với 2 từ dự phòng + 16 phân vùng cho n90 =
8,5 so với 4,4 (Öhler d2), 12,9 so với 18,3 (DATE'06), 13,2 so với 9,0 (hỗn hợp riêng). Tức **phân vùng chỉ thắng khi
không có lỗi đường**; với lỗi đường thì thêm từ dự phòng hiệu quả hơn. Đây là điểm yếu thật của lựa chọn R = 2.

**A3. Vì sao chọn đúng R = 2, S = 2? [LẬP LUẬN]**
S = 2 vì macro có 32 bit vật lý và mã (30,24) dùng 30. R = 2 là mức nhỏ nhất chịu được một lỗi word-line. Đây là lựa
chọn vừa với macro có sẵn, không phải điểm tối ưu đã chứng minh; bảng A1 cho thấy R = 4 tốt hơn rõ khi có lỗi đường
với giá +10,8 % diện tích logic.

**A4. ECC mạnh hơn (sửa 2 bit) thì có cần bài toán này không? [CHƯA]**
Không đánh giá. Bài toán và các chứng minh viết cho mã sửa một bit.

**A5. Chặn R + S(R+K) + K để làm gì khi phần cứng không dùng bộ lưu lỗi kiểu đó? [LẬP LUẬN]**
Đúng là RTL dùng bitmap một phân vùng nên không cần chặn này. Chặn có giá trị cho kiến trúc dùng CAM (như autoMBIST)
và là kết quả lý thuyết; không nên trình bày nó như thứ làm nên phần cứng của đề tài.

**A6. Logic sửa lỗi tự nó hỏng thì sao? [CHƯA]**
Không mô hình hoá. Từ dự phòng, bảng lái cột và bộ phân tích là flip-flop/logic thường, được coi là không lỗi.

## B. Về tính thực tế

**B1. 256 từ × 24 bit đã đủ thực tế chưa? [SỐ] — chưa.**
Nguồn: `results/explore/yield_density.csv` (tính lại từ tỉ lệ sửa đã lưu; λ = số khuyết tật trung bình mỗi bộ nhớ,
là tham số quét, không phải số liệu nhà máy). Hỗn hợp Öhler d2, phân bố Poisson:

| | λ = 0,1 | λ = 1 |
|---|---|---|
| Một bộ nhớ, không sửa | 0,905 | 0,368 |
| Một bộ nhớ, sửa 2D chính xác (không ECC) | 0,9998 | 0,968 |
| Một bộ nhớ, đề tài (16 phân vùng, K = 8) | 0,9999 | 0,992 |
| Chip 64 bộ nhớ, không sửa | 0,002 | ≈ 0 |
| Chip 64 bộ nhớ, sửa 2D chính xác | 0,987 | 0,129 |
| Chip 64 bộ nhớ, đề tài (K = 8) | 0,995 | 0,605 |

Với một bộ nhớ nhỏ ở mật độ lỗi thấp, **cách sửa nào cũng đủ**; phần hơn của đề tài chỉ lộ ra khi mỗi bộ nhớ có cỡ một
khuyết tật trở lên, hoặc khi chip có rất nhiều bộ nhớ. Vì vậy 256 × 24 là cỡ để **chứng minh cách làm**, không phải cỡ
mà đề tài tạo ra lợi ích kinh tế.

**B2. Logic sửa lỗi bằng nửa macro thì ai dùng? Lên cỡ lớn thì sao? [SỐ, một phần ngoại suy]**
Nguồn: `results/ppa/synth_scaling.csv`. Tỉ lệ diện tích logic / bộ nhớ (R = 2, 24 bit dữ liệu):
256 từ: **0,55** (macro thật); 1 024 từ: 0,27; 4 096 từ: 0,12–0,15. Chỉ con số 0,55 dùng diện tích macro thật; hai con
số sau dùng diện tích bộ nhớ **ngoại suy** theo µm²/bit của macro 512 × 32, nên chỉ là ước lượng. Ở 4 096 từ, cửa sổ
32 từ cho logic nhỏ nhất (271 808 µm²); cửa sổ 16 từ thì bảng lái cột phình ra, cửa sổ 64 từ thì bộ duyệt phình ra.

**B3. Macro không có cột dự phòng thật, vậy "cột dự phòng" là gì? [LẬP LUẬN]**
Là hai bit vật lý thừa của macro 32 bit (mã chỉ dùng 30). Wrapper chép bit cần thay sang đó khi ghi và đưa về khi đọc.
Macro không bị sửa; cái giá là hai tầng mux trên đường dữ liệu và bảng lái cột.

**B4. Sửa mềm thì mỗi lần bật nguồn mất gì? [SỐ]** Chạy lại BIST: 3,07 ms cho bộ nhớ lỗi sửa được ở 50 MHz
(`results/verification/bist_time.csv`), hoặc nạp lại chữ ký 210 bit từ bộ nhớ không bay hơi bên ngoài.

## C. Về mô hình lỗi

**C1. Chỉ lỗi stuck-at thì có đủ không? [SỐ] — lỗ hổng coupling đã đóng ở pha 10.**
Nguồn: `results/verification/rtl_fault_models.csv` (RTL, 7 800 die, khớp mô hình chức năng ở cả 7 800),
`results/verification/rtl_fault_models_before_fix.csv` (giữ lại làm bằng chứng "trước") và `fault_models_model.csv`.
Mỗi lớp 300 die, mỗi die 1–3 lỗi:

| Lớp lỗi | Kết quả |
|---|---|
| Stuck-at, transition, coupling trong cùng một từ hoặc cùng một phân vùng | luôn được phát hiện và sửa đúng; không lọt |
| Lỗi giải mã địa chỉ (hai địa chỉ trỏ cùng một hàng) | luôn bị phát hiện: sửa được hoặc bị từ chối; không lọt |
| **Coupling giữa hai phân vùng khác nhau** | **Trước pha 10:** BIST không thấy, ECC che khi dùng, từ không được tính vào K — 102–175 trên 300 die vượt ngân sách mà vẫn đạt ở K = 0. **Từ pha 10:** lượt kiểm toán loại 231–296 trên 300 die đó ở K = 0 (mã 3: inversion 294, idempotent 296, state 231); ở K = 8 có 226–297 trên 300 đạt với các từ ECC ngoài dự kiến của phân bổ (inversion 289, idempotent 297, state 226) |

Không die nào trong 7 800 trả dữ liệu sai hay lỗi không sửa được sau khi BIST báo đạt; escape, leak và vượt ngân sách
đều bằng 0 ở mọi hàng. Lời hứa "K là trần số từ nhờ ECC" nay được **kiểm toán bằng phần cứng**: một lượt March C− thô
giữa lượt 2 và lượt 3 đếm mọi từ nhờ ECC vào kho `ecc_audit` (tối đa 31 địa chỉ), gieo bởi phân bổ và cộng thêm các
lần đọc được ECC sửa ở lượt 3. Chi phí: +14,3 % diện tích logic (11 559 µm² riêng kho), +6 404 chu kỳ tự test. Giới
hạn còn lại phải nêu: kiểm toán chạy một nền March C− — lỗi mà cả kiểm toán lẫn lượt 3 không kích được thì không được
đếm; không phân tích lại sau kiểm toán (die có lỗi thêm mà cách lái cột khác hấp thụ được vẫn bị loại); kho chặn 31
mục; lỗi giải mã địa chỉ chéo phân vùng vẫn báo hỏng chứ không sửa; và toàn bộ bằng chứng là mô phỏng với mô hình lỗi
chức năng, không phải silicon.

**C2. Hỗn hợp lỗi lấy ở đâu, có đúng với nhà máy thật không? [LẬP LUẬN]** Phần trăm lấy từ hai bài báo; độ dài lỗi đường
và hình dạng cụm là giả định. Không có dữ liệu nhà máy.

## D. Về thuật toán và kiểm chứng

**D1. Sao không dùng tham lam cho rẻ? [SỐ]** Trên DATE'06 (ma trận) bộ tham lam chỉ sửa được 70 % số bộ nhớ mà bộ chính
xác sửa được (R = 4, K = 2); trên các hỗn hợp khác ≥ 94 %. Lợi ích của "chính xác" vì vậy cũng phụ thuộc hỗn hợp lỗi.
**D2. NP-đầy đủ mà chạy trên chip? [LẬP LUẬN + chứng minh]** Khó theo số cột dự phòng; với S = 2 chỉ cần duyệt cặp cột.
**D3. RTL khớp mô hình, nhưng mô hình có đúng không? [SỐ]** Mô hình khớp vét cạn và một oracle quy hoạch nguyên độc lập
trên 348 832 bài toán. **D4. Lean có nối với mã không? [CHƯA]** Không; chỉ qua test.
**D5. 16 phân vùng đã kiểm hình thức chưa? [CHƯA]** Bộ giải không xong trong 50 phút; mới có 4 và 8 phân vùng.

## E. Về layout, phần mở rộng và ứng dụng

**E1. Sạch sign-off chưa? [SỐ] — chưa** (slew, fanout, điện dung; xem `03_hoi_dap.md` câu 14–17).
**E2. Mô phỏng PicoRV32 có chứng minh được đề tài không? [LẬP LUẬN] — không.** Nó là trình diễn tích hợp trên cấu hình
256 × 32 với bộ nhớ hành vi. Bằng chứng cho bài toán phân bổ là hồi quy 182 000 bản đồ lỗi và oracle.
**E3. Thay được công cụ thương mại không? [LẬP LUẬN] — không** (xem trả lời trong `03_hoi_dap.md`).
**E4. Có silicon không, có đo công suất thật không? [CHƯA]**

## Quyết định đã chốt (pha 10)

Lỗ hổng ở C1 đã được sửa theo hướng kết hợp (b)+(c): một lượt March thô (kiểm toán) trên cả bộ nhớ giữa lượt 2 và
lượt 3, cộng với việc lượt 3 đếm các từ được ECC sửa vào cùng kho — không chỉ từ chối mà còn **chấp nhận trong ngân
sách** các từ kiểm toán tìm thấy. Hồi quy, lỗi chèn, tổng hợp đã chạy lại; layout lõi (`p10_c1`) và, sau pha 10b, cả layout TRIAD-L (`p11_l1`, 20 ns sau pha 11 nhờ kho từ ECC có tầng thanh ghi, die cao thêm 120 µm) lẫn TRIAD-M
(`p10_m5c`, 21 ns, die rộng thêm 40 µm, margin setup 0,03 ns) đều là của RTL đã kiểm toán (xem `03_hoi_dap.md` câu 14b).
