# Khảo sát công trình liên quan trước khi nâng cấp đề tài (2026-11-23)

Mục đích: trước khi làm các hướng nâng cấp (A nhiều bộ nhớ, B sửa khi vận hành, C SoC RISC-V, F sign-off,
G lý thuyết), kiểm xem phần nào đã có người làm, để mỗi tuyên bố trong luận văn/paper/web được xếp đúng
mức. Tài liệu này thay cho phần đánh giá tính mới trong `docs/01_related_work.md` và
`docs/03_stronger_contribution.md`; hai file đó giữ lại làm lịch sử.

## 1. Cách làm và giới hạn

- Khoảng 40 lượt tìm kiếm web theo 8 luồng (ngân sách ECC; phân vùng; nhiều bộ nhớ; sửa khi vận hành;
  SoC mở; lý thuyết đồ thị; kiểm chứng hình thức; bằng sáng chế), làm trong một phiên, **không có agent
  con** chạy song song. Danh sách truy vấn ở mục 6.
- Thông tin thư mục (tác giả, năm, nơi đăng, trang) của các bài có DOI lấy từ Crossref
  (`build/tmp/crossref.json`, không đưa vào kho); bằng sáng chế lấy từ Google Patents.
- **Người dùng không có toàn văn các bài IEEE.** Phần lớn kết luận dựa trên tóm tắt. Mỗi mục dưới đây
  ghi mức đã đọc:
  - **G** – đọc phần liên quan trong bản gốc (PDF mở);
  - **E** – đọc trích đoạn toàn văn do công cụ tìm kiếm trả về;
  - **A** – chỉ tóm tắt;
  - **P** – trang Google Patents (tóm tắt, một phần mô tả);
  - **W** – trang web của hãng hoặc dự án.
- Kết luận "chưa thấy" nghĩa là không tìm thấy trong các lượt tìm này, **không phải** chứng minh rằng
  chưa ai làm.

## 2. Công trình theo chủ đề

### 2.1 Ngân sách ECC cho lỗi cứng (ý tưởng K của đề tài)

| Công trình | Mức đọc | Nội dung liên quan | Khác với đề tài |
|---|---|---|---|
| Lu, Chao, Miyase, "Re-Sequencing ECC and Built-In Self-Repair…", J. Electron. Test. 42(5), 2026 (bản preprint 2025 của Wu, Miyase, Lu) | G (preprint, hai đoạn), A | Flash: "a user-defined number of codewords allocate a portion of the ECC's error correction capacity to repair random manufacturing defects"; theo dõi "correction slack" | Bộ nhớ flash, mã sửa nhiều bit; không thấy nói về giải chính xác hay chặn trên bộ lưu lỗi |
| Romain, Nordmann, Nadeau-Dostie, Schramm, Keim, ETS 2024 | A | Đưa ECC vào luồng test–sửa chuẩn; "user-defined, post silicon trade-off of using all or parts of the corrective power of the ECC" | Công cụ thương mại; ngưỡng là số bit lỗi mỗi từ mà BIRA bỏ qua; thuật toán không công bố |
| Yun, Zou, Romain, Au, Nordmann, Keim, ITC 2026 (2 trang) | A | "maximizes yield while preserving the ECC correction budget for in-field reliability" | Bài tổng quan luồng sửa; không rõ có ngân sách theo số từ hay không |
| Tessent MemoryBIST ECC (bài của E. Racine, Semiconductor Engineering, 8/2025) | W | "the number of ECC bits for repair [can] be selected at runtime"; "customizable pass/fail criteria" | Sản phẩm; chọn số bit ECC dùng cho sửa, không phải số từ |
| Nadeau-Dostie, US 11,430,537 (Siemens, 2022) | P | Hàng lỗi = hàng có từ nhớ với số bit lỗi lớn hơn một số đặt trước; tắt ECC khi test; nêu kiểu lọt test khi SA0 và SA1 nằm trong cùng một từ | Ngưỡng theo từng từ, chỉ hàng dự phòng |
| Bond, Satya, US 4,450,559 (IBM, 1984) | P, G (một phần mô tả) | Chọn có chủ đích ô lỗi nào được thay, ô nào để ECC lo; bảng tra ("index") ghi được, đánh địa chỉ bằng một phần địa chỉ bộ nhớ chính | Hệ bộ nhớ nhiều chip, quyết định do CPU chủ tính; không có ngân sách tường minh |
| Sun, Zhao, Wang, Zheng, Zhang, ISAS 2011 | A | BIRA giá rẻ tận dụng ECC trên chip, "same soft error tolerance" | Chưa đọc được thuật toán |
| Wu, Chen, Lee, Lin, Wu, Tien, ITC 2012 (EEMR) | A | Sắp thứ tự ECC và BIRA để tăng yield; dùng bitmap lỗi thật của hơn 100 000 bộ nhớ | Luồng back-end, không phải bộ phân bổ chính xác |
| Lu, Tsai, Hashizume, ATS 2015 và TVLSI 2016 (EBISR) | A | ECC sửa lỗi đơn trước, spare cho phần còn lại (ESP); giai đoạn online để giữ độ tin cậy ban đầu | Heuristic, ECC trước; không ngân sách |
| Lv, Sun, Xin, Zheng, IEEE TC 2021 | **G (toàn văn, 15/12/2026)** | RA tối ưu cho mảng con DRAM có hàng/cột dự phòng và ECC sửa một bit trong bộ nhớ; điều kiện "mỗi từ mã còn tối đa một ô hỏng"; must-repair cho hàng (N_EUCD − N_EUCW > SC), nói rõ không có must-repair cho cột; lọc EUCW/EUCD cô lập; dừng sớm; cây tìm kiếm lai duyệt theo chiều sâu; thêm một heuristic | Phần mềm trên máy test (nói rõ không xét BIRA); không ngân sách, mục tiêu chỉ là sửa được; không chặn trên bộ lưu lỗi; số nút tệ nhất là hàm mũ theo số lỗi. Trùng với đề tài: điều kiện sửa được, luật must-repair theo từ (M2), nguyên lý rẽ nhánh trên từ nhiều lỗi. So sánh từng điểm: `docs/defense/07_cong_trinh_lien_quan.md` mục 4 |
| Han, Lee, Lee, Kang, IEEE Access 2021 | A, E | RA khớp mẫu có xét ECC; "8.6 times higher reliability" nhờ dùng ECC ít hơn | Máy test, heuristic khớp mẫu |
| Yeon et al., ITC 2026, "A Novel Approach Enables Synergy between Repair Algorithm and Multi-Bit On-Die ECC in HBM" | A | Phân tích lỗi phía máy test (EDS) kết hợp thuật toán sửa với ECC nhiều bit trên die của HBM, dùng dữ liệu ô lỗi | DRAM/HBM, phía máy test, ECC sửa cụm; không có ngân sách theo số từ, không phải bộ phân bổ chính xác trên chip |
| Cha, Gupta, ATS 2011; Kim et al., TVLSI 2012 | A | Mô hình thiết kế: chọn số spare và độ mạnh ECC theo yield/diện tích | Mô hình lúc thiết kế, không phải thuật toán phân bổ |

**Kết luận.** Việc dành một phần ECC cho lỗi cứng theo một giới hạn do người dùng đặt **đã có**, cả trong
công bố (2024–2026), sản phẩm và bằng sáng chế. Không được viết "ngân sách K lập trình được" như một ý
tưởng mới. Phần chưa thấy: **tối thiểu hoá chính xác** số từ dựa vào ECC dưới ngân sách theo số từ, làm
**trên chip**, kèm chứng minh.

### 2.2 Lái cột dự phòng theo phân vùng

| Công trình | Mức đọc | Nội dung liên quan | Khác với đề tài |
|---|---|---|---|
| Rab, Bawa, Touba, DFTS 2009 | A | Chia hàng thành phân vùng, mỗi cột dự phòng sửa cột khác nhau ở mỗi phân vùng | Trong mảng nhớ, cầu chì |
| Bond, Satya, US 4,450,559 (IBM) | P, G | Bảng tra đánh địa chỉ bằng một phần địa chỉ, cho biết vùng thay thế | Xem 2.1 |
| Lu, Yang, Lin, ICIS-COMSAR 2006; Ni et al., IEEE Access 2019 | A | Dự phòng theo khối hàng/khối cột | Kiến trúc dự phòng trong mảng |

**Kết luận.** Cơ chế không mới. Phần chưa thấy: bảng lái mềm ở wrapper của một macro nguyên bản, và phân
bổ chính xác chung với từ dự phòng và ngân sách ECC bằng quy hoạch động.

### 2.3 Hướng A – một bộ phân tích cho nhiều bộ nhớ

| Công trình | Mức đọc | Nội dung liên quan |
|---|---|---|
| Tseng, Li, Hsu et al., ITC 2006; Tseng, Li, Hsu, TVLSI 2010 (ReBISR) | A | BIRA cấu hình lại được, dùng chung cho các RAM khác kích thước và kiểu dự phòng; 2,7 % diện tích cho bốn RAM |
| Tseng, Li, ITC 2008 | A | BISR song song dùng chung, BIRA ghép kênh theo thời gian; giảm 20 % diện tích cho 5 RAM |
| Chen, Li, Tseng, TCAD 2012 | A | BIRA tỉ lệ sửa tối ưu, diện tích thấp, một lượt test, cấu hình lại được để dùng chung; có chip thử |
| Kang, Lee, Lim, Kang, TVLSI 2016 | A | Test đồng thời, rồi sửa nối tiếp bằng BIRA dùng chung, vét cạn; 49,6 % diện tích so với BISR song song cho bốn bộ nhớ |
| Jeong, Kang, J. IEEK-SD 2010 | A | Nhiều khối nhớ với **spare toàn cục**: bộ phân tích cục bộ liệt kê lời giải, rồi kiểm với giới hạn toàn cục |
| Bahl, DFT 2007 | A | BISR dùng chung, kể cả trường hợp dự phòng được chia sẻ giữa các bộ nhớ |
| Wang, Chang, AUTOTESTCON 2016 | A | BISR dùng chung bằng CAM trong vi xử lý công nghiệp |
| autoMBIST (2026) | W | `topology: shared-bus`: một bộ điều khiển March cho N bộ nhớ, kèm tự sửa; mỗi bộ nhớ một bộ phân tích riêng; hệ ba macro sky130 qua LibreLane, sạch route và LVS |
| Boynapalli, Zafar, US 9,230,691 B1 (Qualcomm, 2016) | P | **Một phần tử lưu dự phòng dùng chung cho một dãy bộ nhớ**: so địa chỉ ghi với địa chỉ lỗi rồi chuyển từ dữ liệu sang phần tử dùng chung qua bộ chuyển mạch chéo. Đây đúng là cơ chế "từ dự phòng gộp chung" |
| Amirkhanyan, Shoukourian, Vardanian, CSIT 2017 (DOI 10.1109/CSITechnol.2017.8312140) | A | "Redundancy sharing": lỗi ở một bộ nhớ được sửa bằng phần tử dự phòng còn rảnh của bộ nhớ khác trong cùng nhóm (hàng trăm bộ nhớ), giảm thanh ghi dự phòng và cầu chì |
| TVLSI 2017, "Hardware-Efficient BIRA for Memory With Various Spares" (DOI 10.1109/TVLSI.2016.2606499; chưa xác nhận tên tác giả) | A | BIRA vét cạn, tỉ lệ sửa tối ưu với dự phòng cục bộ và toàn cục cho nhiều khối nhớ, lưu lỗi bằng CAM |
| ITC India 2023 (DOI 10.1109/ITCIndia59034.2023.10235393) | A | Chia sẻ dự phòng giữa các bộ nhớ logic dùng chung một bộ nhớ vật lý trên kiến trúc shared-bus |
| Jiang và cộng sự, ICCAD 2010; bài 3DIC 2012 "Global Built-In Self-Repair for 3D Memories with Redundancy Sharing and Parallel Testing" (chưa xác nhận tên tác giả) | A | Chia sẻ dự phòng giữa các die/lớp của bộ nhớ 3D |
| Kim, US 2025/0166720 A1 (Samsung, đang chờ cấp) | P | Nhiều gói bộ nhớ: xác định thứ tự sửa theo thông tin lỗi và số địa chỉ dự phòng, có xét phần ECC che được |

**Bổ sung ngày 2026-11-27 (cổng tính mới trước pha 5).** Cơ chế gộp phần tử dự phòng giữa các bộ nhớ cũng
đã có (bằng sáng chế Qualcomm 2016, nhóm Synopsys Armenia 2017), nên TRIAD-M **không được nhận** "từ dự phòng
dùng chung giữa các bộ nhớ" là mới. Không tìm thấy công trình nào tối thiểu hoá chính xác số từ dựa vào ECC
dưới một ngân sách chung cho nhiều bộ nhớ.

**Kết luận.** Dùng chung bộ phân tích, spare toàn cục và sửa nhiều bộ nhớ có xét ECC **đều đã có**. Phần
chưa thấy: **gộp từ dự phòng và ngân sách ECC giữa các bộ nhớ không đồng nhất và giải chính xác** (mở rộng
trực tiếp của quy hoạch động theo phân vùng). Giá trị chính của hướng A với đề tài là kỹ thuật: chia chi
phí logic (hiện khoảng 50 % diện tích macro cho một bộ nhớ 1 kB) cho nhiều bộ nhớ.

### 2.4 Hướng B – sửa khi vận hành kết hợp ECC

| Công trình | Mức đọc | Nội dung liên quan |
|---|---|---|
| Su, Yeh, Wu, DFT 2005 | E | ECC phát hiện lỗi; phân biệt cứng/mềm bằng ghi lại rồi giải mã lại; sửa lỗi cứng bằng spare còn thừa lúc bộ nhớ rảnh; đánh giá MTTF |
| Mayuga et al., ETS 2015; IEICE Trans. 2016; ETS 2016; TCAD 2020 | A, E | Sửa tại hiện trường cả từ không sửa được lẫn **từ còn sửa được bằng ECC**, để luôn dùng từ "tươi" cho tới khi hết spare; bản sau thêm kiểm lão hoá |
| EBISR (Lu et al.) | A | Giai đoạn OLTR giữ độ tin cậy ban đầu |
| Shuma et al., US 7,386,771 (IBM, 2008) | P | Bộ nhận dạng lỗi cứng đếm số lần lỗi tại cùng một bit, so với ngưỡng, rồi sửa bằng bộ nhớ dự phòng khi đang chạy |
| Oberlaender, US 8,356,212 (Infineon, 2013) | P | Cấp phát động dòng dự phòng khi chạy cho SRAM; dùng lại phần cứng MBIST và khối từ dự phòng bằng flip-flop |
| Choi et al., DFT 2002 | A | Cân bằng việc dùng spare giữa sửa lúc sản xuất và sửa tại hiện trường |
| Tessent MemoryBIST | W | Sửa mềm tăng dần, test trong hệ thống |
| Becker et al. (qua bài tổng quan IJECE 2024, mục 4.2) | S | Bộ xử lý có bộ điều khiển MBIST đọc bộ nhớ khi đang chạy, dùng ECC để tìm lỗi mềm rồi ghi lại giá trị đã sửa; thay dòng lỗi bằng hàng/cột dự phòng; báo lỗi cho phần mềm |
| Querbach et al. (qua cùng bài tổng quan) | S | Kiến trúc sửa tại hiện trường, chạy tự động hoặc thủ công lúc khởi động |
| IBM, EP 0530554 (1992) | P | Scrubbing kèm bộ đếm lỗi cứng cho từng vị trí bit của từ mã; vượt ngưỡng thì gọi sparing thay vị trí bit đó |
| US 9,208,024 (2015) | P | Bộ nhớ phụ giữ các bit trạng thái cho từng từ để phát hiện và quản lý lỗi cứng/lỗi mềm do ECC tìm ra |
| US 2022/0350715 (Intel) | P | Sparing lúc chạy ở mức cacheline dựa trên lịch sử lỗi, có patrol scrub; dung lượng sparing cấu hình được tại hiện trường |
| US 12,340,861 (2025) | P | Ghi lại dữ liệu đã sửa, đọc lại nhiều lần để quyết định không sửa / sửa mềm / sửa cứng, rồi ánh xạ sang vị trí mới |
| Open Logic FT, `olo_ft_ram_sdp_scrub` | W | Mã nguồn mở: RAM hai cổng có SECDED và bộ scrub tận dụng chu kỳ rỗi, ghi lại từ mã đã sửa |
| DenseChip, "Partial writes and scrubbing" | W | Nêu đúng lỗi tranh chấp: bộ scrub ghi lại từ cũ có thể đè lên lần ghi mới hơn của người dùng |
| Phân tích Markov cho scrubbing + SEC-DED (arXiv 2311.12849); FaultSim (TACO 2015); IBM fault-tolerant memory simulator (1984) | A | Mô hình độ tin cậy theo thời gian cho các chính sách scrub/sparing; so chính sách bảo trì bằng mô phỏng |

(Mức đọc S = qua tài liệu thứ cấp, chưa đọc bản gốc.)

**Kết luận.** Hướng B **không còn tính mới**. Nó được làm như một phần tích hợp (mức 3): cùng hàm mục tiêu
và cùng ngân sách K với lúc sản xuất, có hiện thực mở và mô hình vòng đời để so các chính sách đã công bố.

### 2.5 Hướng C – SoC RISC-V với bộ nhớ tự sửa

- autoMBIST (W): PicoRV32 không sửa đổi, khởi động và chạy chương trình qua bộ nhớ đã tự sửa, cả với macro
  OpenRAM đã làm cứng. → Hướng C chỉ có giá trị trình diễn (mức 3).
- Caravel MPW-3 slot-012 (W): bộ điều khiển MBIST có sửa bằng hàng dự phòng, 4 địa chỉ.

### 2.6 Dùng spare còn thừa để tăng độ tin cậy

- Datta, Touba, VTS 2009 (E): cột dự phòng không dùng tới được dùng để lưu thêm bit kiểm tra, giảm xác
  suất sửa sai. Liên quan tới bước "mua lại" của đề tài (dùng spare thừa để trả lại khả năng sửa của ECC),
  nhưng cơ chế khác: họ đổi mã, ta thay phần tử lỗi. Phần của đề tài: bước mua lại **tối ưu có chứng minh**.

### 2.7 Lý thuyết

| Công trình | Mức đọc | Nội dung |
|---|---|---|
| Kuo, Fuchs 1987; Fernau, Niedermeier 2001; Chen, Kanj 2003 | A | Phân bổ spare = phủ đỉnh hai phía có ràng buộc (CBVC); NP-đầy đủ; thuật toán tham số hoá |
| Jansen, STACS 2016 | A | Nhân `2·kA·kB` cạnh của CBVC về cơ bản là tối ưu |
| Apollonio, Simeone 2014; Caskurlu, Mkrtchyan, Parekh, Subramani 2017; Mkrtchyan et al. 2020 | A | Phủ đỉnh **một phần** trên đồ thị hai phía là NP-khó; bản hai ngân sách (2-PVCB): chọn tối đa R_V và R_U đỉnh mỗi phía để phủ ít nhất L cạnh |
| Fellows, Guo, Moser, Niedermeier, JCSS 2011 | A | Xoá đỉnh để bậc lớn nhất không quá d (bounded-degree vertex deletion): nhân và độ khó |

Về **ba loại tài nguyên không có ECC**: Schöber, Paul, Picot (ITC 2001) sửa bằng từ dự phòng; Chang, Li, Huang
(J. Electron. Test. 24, 2008) có BIRA cho RAM "dự phòng hai mức" gồm hàng, cột **và từ** dự phòng, dùng bitmap cục
bộ nén và thuật toán heuristic (mức đọc A). Vì vậy "phân tích với từ dự phòng và cột dự phòng" tự nó không mới; phần
của đề tài là có thêm ECC với ngân sách và lời giải chính xác. Paper phải trích hai bài này.

**Vị trí của bài toán của đề tài (TRR).** Điều kiện (i) "mỗi từ ngoài X còn nhiều nhất một bit lỗi ngoài Y"
là ràng buộc bậc ≤ 1 ở **một phía** của đồ thị hai phía; điều kiện (ii) giới hạn **số đỉnh** còn bậc 1.
Nó khác 2-PVCB (giới hạn số cạnh chưa phủ, không giới hạn bậc) và khác bounded-degree deletion (ràng buộc
bậc ở mọi đỉnh, một ngân sách xoá). Tôi chưa thấy công trình nào phát biểu đúng dạng này hay chặn
`R + S(R+K) + K`. Paper phải trích cả ba họ bài toán trên và nói rõ TRR là dạng lai, không viết "biến thể
chưa ai phát biểu" như một khẳng định tuyệt đối.

### 2.8 Kiểm chứng hình thức cho thuật toán phân tích dự phòng

Hai lượt tìm ("formally verified redundancy analysis", "formal verification BIRA optimal") không trả về
công trình nào chứng minh bằng trợ lý chứng minh hay kiểm mô hình tính tối ưu của một bộ BIRA. Đây là
bằng chứng yếu (chỉ hai truy vấn), nên phần Lean của đề tài được xếp là **đóng góp kỹ thuật** (mức 2),
không nhận "đầu tiên".

## 3. Ba mức tuyên bố

Sổ tuyên bố đầy đủ, kèm file bằng chứng và lệnh tái lập: `docs/claims.yaml` (kiểm bằng
`python tools/check_claims.py`).

- **Mức 1 – nhận là mới, phạm vi hẹp, có chứng minh.** Luôn kèm "theo hiểu biết của chúng tôi, dựa trên
  tóm tắt các công trình đã khảo sát".
  1. Chặn trên bộ lưu lỗi `R + S(R+K) + K` sau must-repair có ngân sách, và tính chặt của nó.
  2. Bộ giải chính xác (rẽ ba nhánh + mua lại tham lam tối ưu), trường hợp đa thức khi S cố định, và các
     kết quả NP-đầy đủ cho mọi K cố định.
  3. Phân rã chính xác theo phân vùng (và theo bộ nhớ) với từ dự phòng gộp và ngân sách K toàn cục.
- **Mức 2 – đóng góp kỹ thuật, đo được.** Hiện thực mở RTL-to-GDS trên macro OpenRAM thật; hệ nhiều bộ
  nhớ chia chi phí; trạng thái sign-off; không gian thiết kế ở cùng diện tích; chứng minh kiểm bằng máy;
  so sánh trên cùng bản đồ lỗi với autoMBIST.
- **Mức 3 – tái hiện và tích hợp, không nhận mới.** Ngân sách ECC do người dùng đặt (ý tưởng); cơ chế
  phân vùng; dùng chung bộ phân tích; sửa khi vận hành; SoC RISC-V; baseline kiểu EBISR dựng theo tóm tắt.

## 4. Điều đã kiểm từ bản gốc về giao thức đánh giá

- **Tseng, Li, Chang, DATE 2006**, mục thực nghiệm: bộ nhớ 8192×64; trường hợp 2 gồm 40 % lỗi ô đơn, 20 %
  "row twin-bit" (hai bit kề nhau trong một hàng), 20 % "column twin-bit", 20 % cụm 2×2. Bài dùng ma trận
  hàng × cột trong đó một hàng chứa các bit của từ, nên cặp bit theo hàng nằm **trong cùng một từ**.
  Mô hình vật lý của đề tài (column mux 2, xen kẽ bit) lại đặt hai ô kề theo hàng vào **hai từ khác nhau**.
  Vì vậy có hai hỗn hợp: `date06` (cách hiểu vật lý, như kết quả cũ) và `date06_logic` (cách hiểu của bài).
- **Öhler, Hellebrand, Wunderlich, ETS 2007**, bảng 1: d1/d2/d3 = hàng 0,10/0,10/0,10; cột 0,10/0,10/0,10;
  "line fault" 0,10/0,20/0,40; cụm 0,05/0,10/0,20; ô đơn 0,65/0,50/0,20; bộ nhớ 1024×1024, 1000 lần lặp.
  Bài chỉ nói line fault là "several adjacent faulty cells in a row or column" và cụm "up to 3×3 cells".
  Độ dài line (đều trong 2…8, hướng 50/50) và hình dạng cụm (cao, rộng đều trong 1…3, bỏ ô đơn) là **giả
  định của đề tài**, ghi trong `model/triad/defects.py`.
- **Hai hỗn hợp `kang_dl`, `kang_dh`** (80,4/9,7/9,7 và 44,8/27,8/27,4): không tìm thấy nguồn. Chúng do
  một agent ở lượt khảo sát trước báo lại. Từ nay gắn nhãn "chưa xác minh" (`PROVENANCE` trong
  `defects.py`) và không dùng trong bảng chính.
- **autoMBIST** (tài liệu dự án): bộ phân tích 2D trên chip là heuristic một lượt hoặc hai lượt, được tác
  giả ghi rõ là xấp xỉ; bộ giải chính xác chạy ngoài chip.

## 5. Rủi ro còn lại và cổng tính mới

- **Lv 2021 đã đọc toàn văn (15/12/2026).** Hai thành phần của Chương 2 có ở đó và không được nhận là mới: luật
  must-repair theo từ (M2 với K ≥ 1 = luật theo hàng của họ khi mỗi hàng một từ mã) và nguyên lý rẽ nhánh trên
  từ nhiều lỗi. Ba điểm mức 1 vẫn đứng với phát biểu đã thu hẹp: ngân sách K và mục tiêu tối thiểu, luật theo
  cột (M1), chặn `R + S(R+K) + K`, chặn 3^(R+S) và bước mua lại, đa thức khi S cố định, NP-đầy đủ, phân rã theo
  phân vùng, làm trên chip. Với K không giới hạn và mỗi hàng một từ mã, TRR là trường hợp riêng của bài toán
  của Lv 2021.
- Sun 2011 (BIRA trên chip với ECC) vẫn chỉ có tóm tắt; Lv 2021 (cùng tác giả liên hệ) viết rằng bài toán
  phân tích sửa chữa cho bộ nhớ có cả dự phòng và ECC "chưa từng được khảo sát", đây là bằng chứng gián tiếp,
  không thay được việc đọc. Cách giảm rủi ro: diễn đạt có điều kiện và trích bài này cạnh mỗi tuyên bố.
- Bài Siemens ITC 2026 mới có tóm tắt; nếu nó định nghĩa ngân sách theo số từ thì tuyên bố về K phải thu
  hẹp thêm (chỉ còn "chính xác, trên chip, có chứng minh").
- **Cổng tính mới:** chạy lại tìm kiếm có mục tiêu trước pha 5 (nhiều bộ nhớ), trước pha 6 (vận hành) và
  trước bản cuối. Mỗi lần ghi ngày, truy vấn và kết quả vào bảng dưới.

| Ngày | Phạm vi | Kết quả |
|---|---|---|
| 2026-11-23 | Toàn bộ (tài liệu này) | A, B, C và ý tưởng K đều có công trình trước; ba điểm mức 1 chưa thấy trùng |
| 2026-11-27 | Pha 5, nhiều bộ nhớ (8 truy vấn, chỉ đọc tóm tắt và phần đầu bằng sáng chế) | Thêm 5 công trình về chia sẻ dự phòng giữa các bộ nhớ (mục 2.3), trong đó cơ chế gộp từ dự phòng đã có. Chưa thấy: phân bổ chính xác chung từ dự phòng gộp và ngân sách ECC toàn chip. TRIAD-M giữ mức 2 (kỹ thuật); phần mức 1 chỉ là Mệnh đề 8 áp cho nhiều bộ nhớ |
| 2026-11-29 | Pha 6, sửa khi vận hành (8 truy vấn, đọc tóm tắt, phần đầu bằng sáng chế và trích đoạn mục 3 của Su 2005) | Mọi thành phần của TRIAD-L đều có công trình trước: scrub có ghi lại, phân biệt cứng/mềm bằng ghi lại rồi đọc lại (Su 2005, US 12,340,861), ngưỡng đếm lỗi (IBM EP 0530554, Shuma), chuyển từ còn sửa được sang spare (Mayuga), scrub qua cổng thứ hai tận dụng chu kỳ rỗi (Open Logic FT), so chính sách bằng mô hình vòng đời (FaultSim, IBM 1984). Thêm 9 dòng vào mục 2.4. TRIAD-L giữ **mức 3** (tích hợp); không có tuyên bố mức 1 hay mức 2 mới nào về cơ chế. Phần đo được của đề tài: hiện thực mở trên macro thật, scoreboard toàn vẹn dữ liệu, và so chính sách với cùng bộ cấp phát chính xác và cùng ngân sách K |
| 2026-12-01 | Trước bản cuối, ba tuyên bố mức 1 (6 truy vấn, chỉ đọc tóm tắt) | Không thấy công trình nào phát biểu chặn `R + S(R+K) + K`, bài toán có ngân sách theo số từ nhờ ECC, hay quy hoạch động chung theo phân vùng. Thêm ba công trình: Yeon et al. ITC 2026 (ECC nhiều bit + thuật toán sửa cho HBM, phía máy test), Chang–Li–Huang 2008 (BIRA với hàng, cột và từ dự phòng, heuristic) và Schöber 2001 (từ dự phòng); hai bài sau phải được trích trong paper. Bài Siemens ITC 2026 vẫn chỉ có tóm tắt, không rõ định nghĩa ngân sách. Ba tuyên bố mức 1 giữ nguyên, vẫn kèm điều kiện "theo hiểu biết của chúng tôi, dựa trên tóm tắt" |
| 2026-12-15 | Lv 2021, toàn văn (bản thảo được chấp nhận trên ResearchGate, 13 trang); tìm lại Sun 2011 (2 truy vấn, chỉ có tóm tắt) | Ba điểm mức 1 đứng vững sau khi thu hẹp: luật must-repair theo từ và nguyên lý rẽ nhánh trên từ nhiều lỗi đã có ở Lv 2021 và không còn được nhận; không thấy ngân sách, chặn trên bộ lưu lỗi, luật theo cột, bước mua lại, kết quả độ phức tạp hay phân rã theo phân vùng ở đó. Luận văn (mục 1.5, 2.3.1, 2.4.1, Conclusion), `claims.yaml` và `docs/defense/07_cong_trinh_lien_quan.md` đã cập nhật |

## 6. Truy vấn đã dùng (rút gọn)

- shared BIRA multiple memories SoC built-in self-repair global spare allocation heterogeneous memories
- in-field memory repair ECC correctable error logging spare row promotion hard fault online self-repair SRAM
- ECC budget allocation across multiple embedded memories yield reliability co-optimization redundancy
- "Combined ECC and Repair Strategies for Yield Improvements" Siemens Tessent ITC
- Tessent MemoryBIST ECC-aware repair hard error budget correctable errors limit per memory
- patent memory repair error correction code limit number of words relying on ECC for hard defects
- built-in redundancy analysis ECC shared BIRA multiple memories SoC ECC-aware repair
- in-field hard fault detection ECC error counter threshold spare word remap online repair embedded SRAM
- open-source RISC-V SoC memory BIST BISR self-repair sky130 OpenRAM tapeout
- constrained bipartite vertex cover error correction redundancy analysis NP-complete parameterized
- lifetime memory repair ECC budget manufacturing power-on in-field unified redundancy allocation aging
- Romain "Combining Built-In Redundancy Analysis with ECC for Memory Testing" ETS 2024
- Lv Sun Xin Zheng "Efficient Repair Analysis Algorithm Exploration…" must-repair codeword hybrid search tree
- formally verified redundancy analysis algorithm memory repair proof assistant
- formal verification built-in self-repair BIRA RTL model checking optimal repair
- Mayuga Yamato Yoneda Sato Inoue in-field self-repair ECC correctable words spare words
- chip-level soft error rate budget allocation across embedded memories ECC used for hard defect repair
- multi-bit upset adjacent cells hard defect SEC-DED word interleaving repair allocation
- Tseng Li Chang DATE 2006 … defect distribution; Kang Jeong BIRA fault distribution 80.4% OR 44.8%
- spare words pool shared among multiple embedded memories CAM memory identifier global redundancy sharing
- redundancy analysis multi-bit ECC t-error correcting per-word hard fault budget spare rows columns exact
- ECC-aware built-in redundancy analysis 2025 OR 2026 SRAM BIRA on-chip exact optimal reliability
- partial vertex cover bipartite graphs NP-hard; bounded-degree vertex deletion bipartite
- Tseng Li "ReBISR"; Arm patent memory repair "error correction" "redundancy analysis"
- (2026-11-27) shared spare pool across multiple embedded memories ECC-aware redundancy analysis global ECC budget exact allocation
- (2026-11-29) in-field self-repair embedded SRAM ECC error logging hard soft fault discrimination scrubbing spare word migration
- (2026-11-29) memory scrubbing dual-port SRAM second read port background scrub ECC hard error detection spare remap online repair
- (2026-11-29) lifetime reliability model memory repair policy ECC hard faults aging spares in-field promotion Markov MTTF comparison
- (2026-11-29) ECC budget hard faults in-field repair unified manufacturing and field redundancy allocation same objective spare words
- (2026-11-29) patrol scrub correctable error counter threshold hard error classification write-back re-read embedded SRAM spare row runtime repair patent
- (2026-11-29) Mayuga in-field repair ECC memory correctable words spare words reconfiguration reliability evaluation policy comparison
- (2026-11-29) open-source SRAM ECC scrubber in-field self-repair spare word remap RTL sky130 OpenRAM
- (2026-11-29) memory ECC double error hard fault plus soft error same word failure rate in-field repair scrubbing interval analysis SRAM
- (2026-11-27) built-in self-repair multiple memories shared redundancy "spare words" OR "global spares" error correction code hard faults optimal allocation dynamic programming
- (2026-11-27) inter-memory redundancy sharing SoC BISR "content addressable" global spare ECC correctable defects budget per chip
- (2026-11-27) chip-level allocation of ECC correction capability among memories hard defect repair yield reliability constraint FIT budget redundancy
- (2026-11-27) "redundancy sharing" memory instances SoC shared redundant elements between memories ECC single-bit hard error tolerated repair analysis
- (2026-11-27) patent shared repair register pool multiple memory instances error correction hard error threshold total number of ECC-corrected words across memories
- (2026-11-27) Tessent MemoryBIST shared BISR controller multiple memories ECC-aware repair "hard error" budget across memory instances
- (2026-11-27) multiple-choice knapsack spare allocation among memory blocks global spares optimal dynamic programming redundancy analysis multi-block

Hai bằng sáng chế Arm (US 11,315,654; US 11,862,271) mà lượt khảo sát trước nhắc tới vẫn **chưa kiểm**.
- (2026-12-01) redundancy analysis ECC-reliant words budget spare rows spare columns NP-complete exact algorithm fault collection bound
- (2026-12-01) built-in redundancy analysis ECC-aware exact optimal on-chip must-repair bound number of stored faults spare words columns
- (2026-12-01) memory repair spare column per address partition dynamic programming exact allocation shared spare words ECC budget
- (2026-12-01) "Combined ECC and Repair Strategies for Yield Improvements" ITC 2026 budget definition
- (2026-12-01) ECC-aware built-in redundancy analysis embedded memory 2026 hard fault ECC allocation limit optimal repair rate
- (2026-12-01) constrained bipartite vertex cover with exceptions degree-one rows uncovered budget kernel NP-complete memory repair
