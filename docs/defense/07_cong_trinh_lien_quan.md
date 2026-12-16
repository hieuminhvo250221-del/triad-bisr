# 07 — Công trình liên quan: đã có gì, còn thiếu gì, đề tài chọn gì

Soạn ngày 2026-12-15, sau khi đọc được **toàn văn** bài Lv 2021. File này dùng cho phần "tổng quan tình hình
nghiên cứu" của buổi bảo vệ: kể lại các bài đã có theo một mạch, phân tích từng nhóm, rồi chỉ ra khoảng trống mà đề
tài chọn. Bảng đầy đủ hơn (khoảng 60 công trình, truy vấn tìm kiếm) ở `docs/08_prior_art_survey.md`.

## 1. Mức đã đọc của từng nguồn (nói thật khi bị hỏi)

| Nguồn | Mức đọc | Ghi chú |
|---|---|---|
| Lv, Sun, Xin, Zheng, IEEE Trans. Computers 70(5), 2021 | **Toàn văn, 13 trang** | Bản thảo được chấp nhận do tác giả thứ nhất đăng công khai trên ResearchGate (trang publication 341585557); tệp lưu ở `build/prior/lv2021.pdf`, không đưa vào git |
| Sun, Zhao, Wang, Zheng, Zhang, ISAS 2011 | Chỉ tóm tắt | Không tìm được bản mở; xem mục 5 |
| EBISR (Lu 2015, 2016), Han 2021, Wu 2012, Siemens 2024–2026, Rab 2009, Chang 2008, Schöber 2001… | Tóm tắt, một số có trích đoạn | Như ghi trong bản khảo sát |
| Bằng sáng chế IBM 1984, Siemens 2022 | Trang Google Patents | |
| autoMBIST, OpenRAM, PicoRV32 | Mã nguồn và tài liệu dự án | Đã chạy mô hình quyết định của autoMBIST |

## 2. Mạch kể trong 3 phút

1. **Sửa bằng dự phòng là bài toán cũ và khó.** Phân bổ hàng/cột dự phòng là NP-đầy đủ (Kuo–Fuchs 1987). Lời giải
   kinh điển: luật must-repair, rẽ nhánh–cận, và các bộ phân tích trên chip (BIRA) chấp nhận heuristic để rẻ
   (Huang 2003 và nhiều bài sau).
2. **ECC vốn để chống lỗi mềm, nhưng cũng che được một ô hỏng mỗi từ.** Từ khoảng 2005 nhiều nhóm tận dụng điều
   này để tăng yield: Su 2005 (kết hợp ECC và dự phòng khi vận hành), Sun 2011 (BIRA giá rẻ nhờ ECC có sẵn), Wu 2012
   (xếp thứ tự ECC và BIRA), EBISR của Lu 2015–2016 (ECC sửa lỗi đơn trước, dự phòng lo phần còn lại, trên chip,
   heuristic), Han 2021 (khớp mẫu để dùng ít ECC hơn), **Lv 2021** (phân tích tối ưu cho DRAM có ECC, chạy trên máy
   test), Yeon 2026 (HBM, phía máy test).
3. **Cái giá của việc đó là độ tin cậy,** vì từ đã dùng ECC cho lỗi cứng thì không còn sửa được lỗi mềm. Vì vậy
   xuất hiện ý tưởng **giới hạn** phần ECC dành cho lỗi cứng: bằng sáng chế IBM 1984, luồng Tessent của Siemens
   (2022–2026, người dùng chọn sau khi chế tạo), sơ đồ cho flash của Lu–Chao–Miyase 2026 (một số từ mã do người dùng
   đặt).
4. **Song song, có các kiến trúc dự phòng mịn hơn hàng/cột:** từ dự phòng (Schöber 2001; Chang 2008 có BIRA cho
   hàng, cột và từ, heuristic, không ECC) và cột dự phòng lái theo phân vùng địa chỉ (Rab–Bawa–Touba 2009, trong
   mảng nhớ, bằng cầu chì).
5. **Khoảng trống.** Ghép các mảnh trên lại thì thấy còn thiếu: khi có đồng thời từ dự phòng, cột dự phòng theo
   phân vùng và ECC bị giới hạn bởi ngân sách K, **phân bổ thế nào là tối ưu, chứng minh được, và làm được ngay
   trên chip?** Các bài tối ưu (Lv 2021) chạy bằng phần mềm trên máy test và không có ngân sách; các bài trên chip
   (EBISR, Chang 2008, autoMBIST) là heuristic; các bài có ngân sách (Siemens, Lu flash) không công bố thuật toán
   phân bổ chính xác. Đề tài chọn đúng chỗ giao này.

## 3. Bảng phân tích: ai đã làm phần nào

| Công trình | ECC che lỗi cứng | Giới hạn phần ECC dùng | Phân bổ tối ưu | Chạy trên chip | Chặn/độ phức tạp cho bài toán có ECC | Mã mở |
|---|---|---|---|---|---|---|
| Kuo–Fuchs 1987 và các BIRA kinh điển | không | – | có (rẽ nhánh–cận), không ECC | một phần | có, cho bài toán không ECC | không |
| EBISR (Lu 2015, 2016) | có, ECC trước | không | không (heuristic) | có | không | không |
| Sun 2011 (chỉ tóm tắt) | có | không rõ | không rõ | có (BIRA) | không rõ | không |
| Han 2021 | có | không (giảm dùng ECC bằng heuristic) | không | không (máy test) | không | không |
| **Lv 2021 (đã đọc toàn văn)** | có | **không** | **có, tìm kiếm vét cạn có cắt tỉa** | **không (phần mềm trên máy test)** | chỉ đếm số nút, tệ nhất là hàm mũ | không |
| Siemens 2022–2026 | có | có, người dùng chọn | không công bố | có | không | không |
| Lu–Chao–Miyase 2026 (flash) | có | có, theo số từ mã | không thấy | – | không | không |
| Chang 2008 | không | – | không (heuristic) | có, hàng + cột + từ | không | không |
| Rab 2009 | không | – | – | cơ chế lái theo phân vùng | không | không |
| autoMBIST | không | – | heuristic trên chip, chính xác ngoài chip | có | không | có |
| **Đề tài** | có | có, K từ (không mới) | **có, kèm tối thiểu số từ nhờ ECC** | **có** | **có: chặn R + S(R+K) + K, 3^(R+S), đa thức khi S cố định, NP-đầy đủ** | có |

## 4. Lv 2021 — nội dung và so sánh từng điểm

**Bài toán của họ.** Một mảng con DRAM 512 × 544, có 6 hàng dự phòng và 6 cột dự phòng, ECC trong bộ nhớ sửa một
bit cho mỗi từ mã (136,128), bốn từ mã mỗi hàng. Từ mã có từ hai ô hỏng trở lên gọi là EUCW; trong một EUCW có N ô
hỏng thì ít nhất N − 1 ô phải được dự phòng che. Mục tiêu: tìm **một** cách cấp hàng/cột dự phòng để không còn EUCW
nào, tức là tối đa **tỉ lệ sửa được**. Thuật toán là **phần mềm C++ chạy trên máy test**; bài viết nói rõ không xét
BIRA.

**Lời giải của họ.**
- Tiền xử lý: must-repair cho **hàng** (hàng có N_EUCD − N_EUCW lớn hơn số cột dự phòng thì phải lấy hàng dự phòng);
  **không** có must-repair cho cột, vì "việc sửa một cột là tuỳ chọn trong mỗi từ mã"; lọc EUCW cô lập; lọc EUCD cô
  lập (Định lý 1 của bài); dừng sớm khi số cột bắt buộc vượt số cột dự phòng.
- Cây tìm kiếm lai (HST): với mỗi EUCW, một nhóm nút chọn ô nào để lại cho ECC và một nhóm nút chọn sửa bằng hàng hay
  bằng cột; duyệt theo chiều sâu với thứ tự tham lam.
- Thêm một heuristic tham lam.
- Kết quả: cùng tỉ lệ sửa với vét cạn, nhanh hơn tới 10^5 lần; heuristic nhanh hơn 28 % và mất 5,8 % tỉ lệ sửa.

**So với đề tài.**

| Điểm | Lv 2021 | Đề tài | Kết luận |
|---|---|---|---|
| Điều kiện sửa được | mỗi từ mã còn tối đa một ô hỏng chưa che | giống hệt (điều kiện (i)) | **Trùng.** Nếu mỗi hàng chỉ có một từ mã thì "hàng dự phòng" của họ chính là "từ dự phòng", và bài toán của đề tài với K không giới hạn là một trường hợp riêng của bài toán của họ |
| Ngân sách cho ECC | không có: từ mã nào cũng được giữ một ô hỏng | K: tối đa K từ được dựa vào ECC | **Khác.** Đây là điều kiện (ii) của đề tài |
| Mục tiêu | có lời giải hay không (tỉ lệ sửa) | số từ dựa vào ECC **ít nhất** dưới ngân sách | **Khác** |
| Must-repair theo từ/hàng | hàng: N_EUCD − N_EUCW > số cột dự phòng | từ: số bit lỗi > S' + 1 (khi K ≥ 1) | **Trùng** khi mỗi hàng có một từ mã. Luật (M2) của đề tài **không mới** |
| Must-repair theo cột | nói rõ là không dùng được | cột có hơn R' + K từ lỗi thì phải lái (M1) | **Chỉ có ở đề tài**, và chỉ đúng nhờ có ngân sách K |
| Chặn trên số từ lỗi phải lưu | không có (chỉ có phân tích xác suất) | R + S(R+K) + K, đạt được | **Chỉ có ở đề tài** |
| Rẽ nhánh trên từ nhiều lỗi | có (nút của HST) | có (Bổ đề 2.4: từ, cột b1 hoặc cột b2) | **Cùng nguyên lý**, không nhận là mới |
| Chặn số nút | công thức đếm, tăng theo số EUCW; tệ nhất là hàm mũ theo số lỗi | sâu tối đa R + S, tối đa 3^(R+S) lá, không phụ thuộc số lỗi | **Khác** |
| Bước "mua lại" | không có (không có ngân sách) | Bổ đề 2.5 | **Chỉ có ở đề tài** |
| Đa thức khi S cố định, NP-đầy đủ với mọi K | không bàn; chỉ trích Kuo–Fuchs cho bài toán không ECC | Định lý 2.1, 2.7 | **Chỉ có ở đề tài** |
| Lái cột theo phân vùng, quy hoạch động | không | Mệnh đề 2.8 | **Chỉ có ở đề tài** |
| Nơi chạy | phần mềm trên máy test, DRAM | RTL trên chip quanh macro SRAM, có layout | **Khác** |
| Chứng minh | Định lý 1 chứng minh bằng lời | 19 định lý kiểm bằng Lean | **Khác** |

**Hệ quả cho cách phát biểu.** Sau khi đọc toàn văn, ba điểm mức 1 vẫn đứng, nhưng phải nói đúng hai chỗ:
luật must-repair theo **từ** và ý tưởng **rẽ nhánh trên từ nhiều lỗi** đã có ở Lv 2021 (cho hàng/cột, không ngân
sách). Phần của đề tài là: ngân sách K và mục tiêu tối thiểu, luật theo **cột** có K, chặn R + S(R+K) + K, chặn
3^(R+S), bước mua lại, kết quả đa thức và NP-đầy đủ, phân rã theo phân vùng, và việc làm tất cả trên chip có chứng
minh.

## 5. Sun 2011 — chỉ có tóm tắt

- **Tóm tắt nói gì:** hiện thực BIRA giá rẻ cho bộ nhớ nhúng; ý chính là tận dụng ECC có sẵn (vốn để chống lỗi mềm)
  để BIRA rẻ hơn mà vẫn giữ tỉ lệ sửa bằng hoặc cao hơn và "cùng khả năng chịu lỗi mềm"; đánh giá bằng mô phỏng máy
  tính. Tóm tắt không nêu thuật toán, không nói tới ngân sách, chặn hay tính tối ưu.
- **Bằng chứng gián tiếp (suy luận, không phải đã đọc):** Lv 2021 có cùng tác giả liên hệ (Hongbin Sun), trích Sun
  2011 ở nhóm "kiến trúc dùng ECC trong bộ nhớ để tăng yield", và viết rằng bài toán thuật toán phân tích sửa chữa
  cho bộ nhớ có cả dự phòng và ECC "chưa từng được khảo sát" và "theo hiểu biết của chúng tôi, chưa có nghiên cứu
  nào". Nếu Sun 2011 đã có một thuật toán phân bổ tối ưu thì chính nhóm tác giả đó khó viết như vậy năm 2020.
- **Cách nói trước hội đồng:** "Bài Sun 2011 em chỉ đọc được tóm tắt. Theo tóm tắt, đó là một thiết kế BIRA giá rẻ
  tận dụng ECC, đánh giá bằng mô phỏng; em không thấy dấu hiệu của ngân sách hay của lời giải tối ưu, và bài Lv 2021
  của cùng nhóm cũng xác nhận gián tiếp điều đó. Em không loại trừ được hoàn toàn khả năng trùng một phần."

## 6. Từ khoảng trống đến đề tài

| Quan sát từ các bài đã có | Lựa chọn của đề tài |
|---|---|
| Dùng ECC che lỗi cứng làm giảm độ tin cậy; đã có ý tưởng giới hạn nó | Lấy ngân sách K làm **ràng buộc của bài toán**, không nhận K là ý tưởng mới |
| Lời giải tối ưu có ECC (Lv 2021) chạy trên máy test, không ngân sách, tệ nhất là hàm mũ theo số lỗi | Tìm cấu trúc để giải **chính xác trên chip**: chặn số từ phải lưu, và với S cố định thì đa thức |
| Bộ nhớ nhúng nhỏ không có hàng/cột dự phòng trong macro (OpenRAM) | Dùng **từ dự phòng** và **cột dự phòng lái theo phân vùng** đặt trong wrapper, macro giữ nguyên |
| Lái theo phân vùng làm bài toán tách theo vùng, nhưng từ dự phòng và K dùng chung | **Quy hoạch động** trên các phân vùng, chứng minh vẫn tối ưu toàn cục |
| BIRA trên chip thường chỉ được kiểm bằng mô phỏng | Chứng minh bằng Lean, đối chiếu với ILP độc lập, RTL khớp mô hình trên 182 000 bản đồ lỗi |
| Không có hiện thực mở từ RTL tới GDS cho BISR có ECC | Làm trên sky130/OpenRAM, công bố mã và trạng thái sign-off thật |

## 7. Câu nói mẫu và điều không được nói

**Nói:** "Dùng ECC để che lỗi cứng, giới hạn nó bằng một ngân sách, từ dự phòng, lái cột theo phân vùng đều đã có.
Bài gần nhất là Lv 2021, em đã đọc toàn văn: họ giải tối ưu bài toán hàng/cột dự phòng với ECC bằng tìm kiếm trên
máy test, không có ngân sách. Đề tài thêm ngân sách K vào bài toán, chứng minh chặn trên cho bộ lưu lỗi, cho lời
giải chính xác có chặn độ phức tạp, phân rã theo phân vùng, và đặt nó trên chip."

**Không nói:** "đầu tiên kết hợp ECC với dự phòng"; "đầu tiên có thuật toán tối ưu cho bộ nhớ có ECC" (Lv 2021 đã
có, không ngân sách); "luật must-repair mới" mà không nói rõ là luật theo cột có K; "ngân sách K là mới"; "phân vùng
là mới".

## 8. Câu hỏi có thể gặp ở phần này

**Thuật toán của em khác gì thuật toán tối ưu của Lv 2021?**
Ba điểm: (1) bài toán của em có ngân sách K và tối thiểu số từ dựa vào ECC, của họ thì không; (2) em có chặn: tối
đa R + S(R+K) + K từ lỗi phải lưu và tối đa 3^(R+S) lá, còn cây của họ tệ nhất tăng theo hàm mũ của số lỗi; (3) của
em chạy trên chip, của họ là phần mềm trên máy test và họ nói rõ không xét BIRA.

**Vậy cái gì của em trùng với họ?**
Điều kiện "mỗi từ còn tối đa một lỗi", luật must-repair theo từ (là luật theo hàng của họ khi mỗi hàng một từ mã),
và nguyên lý rẽ nhánh trên từ nhiều lỗi. Em không nhận ba thứ này.

**Nếu bỏ ngân sách K đi thì đề tài còn gì mới về lý thuyết?**
Với K không giới hạn, bài toán của em là trường hợp riêng của Lv 2021 (hàng một từ mã). Khi đó còn lại: lời giải đa
thức khi số cột dự phòng cố định, phân rã theo phân vùng, và hiện thực trên chip. Chặn R + S(R+K) + K và luật theo
cột thì gắn với K.

**Em đọc bài đó ở đâu?**
Bản thảo được chấp nhận do tác giả thứ nhất (Minjie Lv) đăng công khai trên ResearchGate; số trang 775–788 của IEEE
Transactions on Computers 70(5), DOI 10.1109/TC.2020.2996747.

**Còn bài nào em chưa đọc được toàn văn mà có thể trùng?**
Sun 2011 (mục 5) và bài Siemens ITC 2026 (hai trang, mới có tóm tắt). Em ghi điều này trong phần Hạn chế.
