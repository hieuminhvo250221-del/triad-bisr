# 03 — Câu hỏi có thể gặp và câu trả lời

Mỗi câu trả lời ngắn, kèm file để mở khi bị hỏi sâu. Nguyên tắc: trả lời đúng mức bằng chứng đang có; điều chưa làm
thì nói là chưa làm.

## A. Tính mới và công trình liên quan

**1. Đóng góp mới của đề tài là gì?**
Ba điểm, đều hẹp và có chứng minh: (a) sau must-repair có tính tới ngân sách, một bài toán sửa được chỉ còn tối đa
`R + S(R+K) + K` từ lỗi, và chặn này đạt được; (b) bộ giải chính xác tối thiểu hoá số từ nhờ ECC dưới ngân sách K,
đa thức khi số cột dự phòng cố định, và bài toán NP-đầy đủ với mọi K cố định; (c) với cột dự phòng lái theo phân vùng,
tối ưu toàn cục có được bằng quy hoạch động trên các phân vùng với từ dự phòng và K dùng chung. Luôn nói kèm: "theo
hiểu biết của chúng tôi, dựa trên toàn văn bài Lv 2021 và tóm tắt của các công trình khác đã khảo sát". Không nhận:
luật must-repair theo từ và nguyên lý rẽ nhánh trên từ nhiều lỗi (đã có ở Lv 2021).
Nguồn: `docs/claims.yaml` (L1-*), `docs/04_theory.md`, `lean/`.

**2. Dùng ECC để sửa lỗi cứng thì đã có rồi, vậy khác gì?**
Đúng, đã có và đề tài không nhận. EBISR (Lu, 2015–2016) dùng ECC trước rồi mới tới dự phòng, là heuristic. Lv et al.
(2021, đã đọc toàn văn) có phân tích tối ưu bằng tìm kiếm cho hàng/cột dự phòng với ECC, là phần mềm trên máy test
cho DRAM, không có ngân sách và không có chặn độ phức tạp. Siemens (2024–2026) cho người dùng chọn sau silicon phần
ECC dành cho yield. Đề tài khác ở chỗ: tối thiểu hoá **chính xác** số từ nhờ ECC dưới một ngân sách **tính theo số từ**,
làm **trên chip**, có chứng minh. Giới hạn: trừ Lv 2021, phần lớn các bài này tôi chỉ đọc được tóm tắt.
Nguồn: `docs/defense/07_cong_trinh_lien_quan.md`, `docs/08_prior_art_survey.md` mục 2.1, Bảng I của paper.

**3. Ngân sách K có phải ý tưởng của đề tài không?**
Không. Giới hạn do người dùng đặt cho phần ECC dùng để sửa đã có trong bài báo, sản phẩm và bằng sáng chế. K ở đây
là ý tưởng đó, đếm theo số từ. Nguồn: `docs/claims.yaml` (L3-budget-idea).

**4. Lái cột dự phòng theo phân vùng có mới không?**
Không. Rab, Bawa và Touba (2009) làm bên trong mảng nhớ bằng cầu chì; bằng sáng chế IBM 1984 có bảng thay thế đánh địa
chỉ bằng một phần địa chỉ. Ở đây cơ chế là một bảng mềm trong wrapper của macro không sửa đổi; phần nhận là phân bổ
chính xác chung với từ dự phòng và K. Nguồn: mục 2.2 của bản khảo sát.

**5. So với autoMBIST thì thế nào?**
autoMBIST là bộ sinh MBIST/BIRA/BISR mã mở cho OpenRAM, sửa 2D hàng–cột, bộ phân tích trên chip là heuristic một hoặc
hai lượt, không dùng ECC. Tôi chạy nguyên mô hình quyết định của họ trên bản đồ lỗi của mình: bộ giải chính xác của họ
và của tôi khớp trên cả 1 200 000 bản đồ. Khoảng cách về tỉ lệ sửa là khoảng cách giữa có và không có ECC cùng phân
vùng, và nó tốn sáu bit kiểm tra mỗi từ cùng bảng lái cột. **Không có so sánh phần cứng** trên cùng macro.
Nguồn: `results/automb/`, mục IV-B của paper.

**6. Vì sao tin là chưa ai làm ba điểm đó?**
Không dám khẳng định tuyệt đối. Có năm lượt tìm kiếm có ghi lại (23/11, 27/11, 29/11, 1/12, 15/12/2026). Bài gần
nhất, Lv 2021, đã đọc toàn văn và đã so từng điểm (file 07); Sun 2011 và bài Siemens ITC 2026 mới có tóm tắt. Vì vậy
mọi tuyên bố mức 1 vẫn viết có điều kiện. Nguồn: mục 5 và 6 của `docs/08_prior_art_survey.md`.

## B. Lý thuyết

**7. Bài toán NP-đầy đủ mà sao lại giải chính xác trên chip?**
Độ khó nằm ở số cột dự phòng. Với S cố định (ở đây S = 2), duyệt mọi tập tối đa S cột; với mỗi tập, từ còn hai bit
lỗi trở lên bắt buộc lấy từ dự phòng, từ dự phòng còn thừa cho các từ một lỗi. Với 30 bit và S = 2 có 466 tập cột.
Phần cứng chỉ thử các cột thực sự có lỗi trong phân vùng. Nguồn: Định lý 4, `rtl/alloc_enum.v`.

**8. Chặn `R + S(R+K) + K` được chứng minh thế nào?**
Trong bài toán đã rút gọn, một từ lỗi hoặc được thay (tối đa R), hoặc có lỗi ở một cột được thay (mỗi cột như vậy
không phải must-repair nên có tối đa R + K từ), hoặc còn đúng một lỗi và được tính vào ngân sách (tối đa K). Lean:
`Triad.kernel_bound`, `Triad.Tight.bound_attained`. Ý nghĩa thực tế: bộ lưu lỗi cỡ đó chỉ tràn khi bộ nhớ không sửa được.

**9. Lean chứng minh gì và không chứng minh gì?**
Có: quy tắc must-repair, tính đúng của các bước rút gọn, chặn trên và tính chặt, bổ đề rẽ nhánh và tính đầy đủ của tìm
kiếm, tính chính xác của duyệt tập cột, định lý phân rã theo phân vùng, ba phép quy dẫn giữ nguyên đáp án. 19 định lý,
không `sorry`, chỉ ba tiên đề chuẩn. Không: các lớp độ phức tạp, số lá 3^(R+S), bước "lấy lợi ích lớn nhất trước là tối
ưu". Lean chỉ gắn với mô hình Python và RTL qua test, không qua chứng minh. Chưa có người thứ hai rà soát.
Nguồn: `results/lean/axioms.txt`, Bảng II của paper, mục 8 của `docs/04_theory.md`.

**10. Vì sao đếm ngân sách theo số từ?**
Vì chi phí độ tin cậy tuyến tính theo số từ nhờ ECC: mỗi từ như vậy thêm 0,0145 FIT lỗi phát hiện được (1000
FIT/Mbit, hệ số kích hoạt 1/2). K = 8 nghĩa là trần 0,116 FIT. Nguồn: `results/reliability/`, `docs/07_reliability.md`.

## C. Kiểm chứng

**11. Làm sao biết RTL đúng?**
Ba tầng. Mô hình Python được so với vét cạn và với một oracle quy hoạch nguyên không dùng chung mã (348 832 bài toán,
0 sai khác). RTL được so với mô hình trên 182 000 bản đồ lỗi ngẫu nhiên ở 6 cấu hình, kể cả bảng lái cột và địa chỉ từ
dự phòng, 0 sai khác; coverage 160/164 dòng. 21/21 lỗi cố ý chèn vào RTL bị bộ test bắt. Nguồn: `results/verification/`.

**12. Kiểm hình thức tới đâu?**
Mã SEC-DED (30,24) và (39,32): chứng minh quy nạp. Ghi rồi đọc qua lái cột, ECC và từ dự phòng: chứng minh quy nạp
cho cấu hình nhỏ nhất. Quy hoạch động: mọi đầu vào ở 4 và 8 phân vùng; ở 16 phân vùng của layout bộ giải không xong
trong 50 phút. Đường lái cột với lưu lượng tự do: chỉ chặn độ sâu 11. Nguồn: `formal/`, `docs/claims.yaml` (L2-formal).

**13. Chỉ chèn lỗi stuck-at thì có đủ không?** *(cập nhật 2026-12-08: lỗ hổng coupling đã đóng ở pha 10)*
Đã thử thêm lỗi transition, coupling và lỗi giải mã địa chỉ trên 7 800 die; RTL khớp mô hình chức năng ở mọi die,
không die nào trả dữ liệu sai sau khi BIST báo đạt, và không die nào đạt mà vượt ngân sách ECC. Trước pha 10 lỗi
coupling giữa **hai phân vùng khác nhau** phần lớn không bị BIST thấy: lượt 3 chạy qua ECC nên lỗi bị che, và từ đó
không được tính vào K — ở K = 0 có 102–175 trên 300 die vượt ngân sách mà vẫn đạt. Pha 10 đã đóng lỗ hổng này bằng
**lượt kiểm toán ngân sách** (xem câu 13b): với kiểm toán, 231–296 trên 300 die đó bị loại ở K = 0 (mã lỗi 3) và
226–297 trên 300 đạt trong ngân sách ở K = 8; escape, leak, vượt ngân sách đều bằng 0 ở mọi hàng. Giới hạn còn lại:
kiểm toán dùng một nền March C−, không phân tích lại sau kiểm toán. Nguồn: `results/verification/rtl_fault_models.csv`,
`results/verification/rtl_fault_models_before_fix.csv`, `06_phan_bien.md` mục C1.

**13b. Lượt kiểm toán là gì và tốn bao nhiêu?**
Giữa lượt 2 và lượt 3, bộ điều khiển chạy March C− **thô** một lần trên cả bộ nhớ, một nền dữ liệu. Mỗi lần đọc lỗi
được phân loại bằng mục lái cột và cờ trúng từ dự phòng mà datapath chốt cùng lần đọc: trúng từ dự phòng thì bỏ qua;
còn đúng một bit lỗi thì địa chỉ vào kho từ-ECC (`ecc_audit`, tối đa 31 địa chỉ phân biệt, khử trùng lặp); từ hai bit
trở lên thì loại die. Kho được gieo ở lượt 2 bởi các từ một-lỗi mà phân bổ để cho ECC; lượt 3 thêm mọi từ được ECC
sửa. Đạt chỉ khi kho ≤ K từ. Chi phí: `ecc_audit` 11 559 µm² (778 cell, 265 flip-flop); tổng logic 104 645 →
119 588 µm² (+14,3 %); tự test thêm khoảng 6 400 chu kỳ (die sửa được 147 236 → 153 640 chu kỳ, tức 3,07 ms ở
20 ns). Kiểm toán **không** chạy lại phân bổ — đó là giới hạn đã ghi, không phải thiếu sót che giấu.
*Đoạn cũ:* Trong mô phỏng chỉ chèn stuck-at (và lật bit cho phần scrub). Thuật toán test là March C− với sáu nền dữ liệu. Giới hạn
đã ghi: các phân vùng được test lần lượt, nên lỗi coupling giữa hai phân vùng và lỗi bộ giải mã địa chỉ chỉ lộ ra ở
lượt kiểm cuối, và khi đó hệ báo hỏng chứ không phân tích lại.

## D. Layout và PPA

**14. Layout đã sạch sign-off chưa?**
Chưa. Đạt: 0 lỗi định tuyến, 0 lỗi LVS, 0 vi phạm antenna, setup và hold ở cả 9 góc tại 20 ns (xấu nhất +0,88 và
+0,12 ns), KLayout DRC 0, Magic DRC 0 khi coi macro là hộp đen; mô phỏng mức cổng khớp cả ca coupling giữa hai phân
vùng. Chưa đạt: vi phạm max-slew (680 chân ở góc điển hình, 9 753 ở góc chậm nhất, trong đó khoảng 95 % là chân diode
antenna hoặc chân có gắn diode), max-fanout 2 826, max-cap 11–36. Layout hiện tại là `p10_c1` của RTL đã có kiểm
toán; layout TRIAD-L và TRIAD-M cũng là của RTL đã kiểm toán (xem câu 14b). Nguồn: `results/asic/p10_c1/`, Bảng VII
của paper.

**14b. Còn layout của TRIAD-L và TRIAD-M thì sao?**
Cả hai nay đều là layout của RTL **đã** kiểm toán (pha 10b). TRIAD-M (`p10_m5c`, 21 ns): placement theo timing crash
xác định trong OpenROAD đã ghim trên die 1280 µm ban đầu và ba phương án perturb khác (lỗi upstream RSZ-2008, đã sửa ở
bản mới hơn nhưng đề tài không đổi công cụ); die rộng thêm 40 µm (1320×1600) thoát được crash. Layout đạt timing nhưng
margin mỏng: setup xấu nhất +0,03 ns ở góc chậm nhất — chính đường ghi của macro 512 từ — và hold +0,09 ns. TRIAD-L
(`p11_l1`, 20 ns — pha 11): vì cone kho từ ECC là phần duy nhất không vừa 20 ns (255 đường xấu nhất của bản 21 ns
đều là phép tra cứu của kho chạy tiếp vào write-enable của 248 flip-flop), phép tra cứu được đưa qua một tầng thanh
ghi trong bản kho riêng `ecc_audit_p` của TRIAD-L, được chứng minh giống hệt bản tổ hợp ở các chân theo từng chu kỳ.
Layout đóng ở 20 ns — cùng clock của lõi — trên cùng die 1300×840 (vẫn cao thêm 120 µm, phần giá còn lại của kiểm
toán): setup xấu nhất +0,80 ns, hold +0,20 ns ở cả 9 góc; cone xấu nhất giờ là thanh ghi background của máy March.
Nguồn: `results/asic/librelane_multi_run_table.csv`, `results/asic/librelane_life_run_table.csv`.

**14c. Vì sao TRIAD-L dùng một bản kho đếm khác với lõi?**
Vì chỉ trong TRIAD-L cone của kho mới là giới hạn clock: ở lõi một bộ nhớ cone đó dư 5,1 ns ở 20 ns, còn trong
TRIAD-L thiếu 0,33–0,70 ns — cổng scrub thứ hai và đường migration kéo dài logic sau kho. Sửa lõi chung sẽ phải
kiểm chứng lại cả lõi và TRIAD-M vốn không cần, nên bản có thanh ghi `ecc_audit_p` chỉ dùng trong `triad_life_top`
(và SoC); lõi và TRIAD-M giữ `ecc_audit` nguyên byte, giữ nguyên giá trị chứng cớ của `p10_c1`/`p10_m5c`. Sự tương
đương được chứng minh không chặn trên kho thu nhỏ 4 mục (abc pdr, đầu vào tự do), chặn tới độ sâu 45 ở kích thước
thật 31 mục (24 phút, không phản ví dụ; lần thử không chặn ở kích thước thật không xong trong 30 phút), kèm kiểm
thử đơn vị 210 000 chu kỳ ngẫu nhiên và hai lỗi gieo làm chứng minh thất bại (không rỗng). Chi phí +409 µm²/+10 FF.
Nguồn: `results/verification/formal_audit_p.txt`, `rtl/ecc_audit_p.v`.

**15. Magic báo 568 lỗi DRC thì sao?**
Đều là một luật n-well (`nwell.4`) bên trong macro OpenRAM dùng nguyên; khi trừu tượng hoá macro thì còn 0. Macro được
coi là IP đã kiểm trong LVS và DRC. Tôi không sửa macro. Nguồn: `results/asic/p10_c1/drc.magic.rpt`, `drc_blackbox.rpt`.

**16. Timing qua macro có tin được không?** *(cập nhật 2026-12-16)*
Đường đọc: có, ở mức mô phỏng mạch. Thư viện timing của PDK chỉ có góc điển hình và là mô hình giải tích, nên tôi mô
phỏng mạch thao tác đọc của macro bằng ngspice ở ba góc: đầu ra hợp lệ 1,69 / 2,81 / 5,28 ns sau sườn xuống (thư viện
ghi dưới 0,5 ns). Đưa số này vào ba tệp Liberty theo góc và chạy lại STA: đường đọc còn setup ít nhất 4,33 ns ở
`p10_c1`. Mô phỏng còn cho thấy macro **xoá đầu ra sau sườn lên kế tiếp**, điều thư viện không mô tả: hold thật của
đường đọc ở góc nhanh chỉ 0,09 ns (`p10_c1`) và 0,21–0,22 ns (`p12_c6`, `p13_c1`), trong khi STA cũ báo 8,75 ns.
Biên này dương nhưng mỏng. Giới hạn: netlist schematic, không ký sinh dây; **đường ghi** và setup/hold đầu vào macro
chưa mô phỏng, vẫn dựa vào mô hình giải tích. Nguồn: `results/spice/`, `flow/common/lib/`, mục 5.8.4–5.8.5 của báo cáo.

**16b. Có lên được 100 MHz không?**
Không với macro này. Mô phỏng mạch ở clock 10 ns, góc chậm: đầu ra cắt 50 % sau 9,31 ns và chưa ổn định khi hết chu
kỳ. Logic cũng chưa đạt: chu kỳ nhỏ nhất ở góc chậm là khoảng 19 ns. Nguồn: `results/spice/sram_char.csv`.

**17. Có mô phỏng mức cổng có trễ không?**
Không. Mô phỏng mức cổng trên netlist sau định tuyến là chức năng, không SDF (8/8 ca khớp mô hình). Thử gắn SDF trên
Icarus cho kết quả "đạt" nhưng kèm 31 414 cảnh báo đường không khớp, nên không tính là bằng chứng.

**18. Logic sửa lỗi bằng nửa macro, có hợp lý không?**
Với bộ nhớ 8 kbit thì đúng là lớn: 119 588 µm² logic so với macro 0,19 mm². Diện tích phụ thuộc số phân vùng và số
từ dự phòng: bitmap một phân vùng là phần lớn nhất (37 368 µm²); kho kiểm toán thêm 11 559 µm². Với 4 096 từ và 256
phân vùng, logic là 641 201 µm²,
chủ yếu ở bảng lái cột và bảng lựa chọn của quy hoạch động; cấu hình đó không có layout. Tức là kiến trúc này hợp với
bộ nhớ nhỏ tới vừa hoặc với ít phân vùng hơn. Nguồn: `results/ppa/`.

**19. Đề tài đánh đổi PPA thế nào?**
Từ RTL đầu tiên tới RTL hiện tại: clock 40 ns → 20 ns, diện tích +26,6 % (94 427 → 119 588 µm², trong đó lượt kiểm
toán của pha 10 là +14,3 %), độ trễ đọc 2 → 3 sườn clock, số chu kỳ tự sửa tăng nhưng thời gian thực giảm từ 4,94
xuống 3,07 ms ở 20 ns. TRIAD-L thêm diện tích phần scrub trên nền đó. Nguồn: Bảng VI của paper, `docs/10_infield.md`.

**19b. Hai tuỳ chọn tối ưu (bỏ qua phân vùng sạch, chặn clock) là gì và có mới không?** *(bổ sung 2026-12-16)*
Không mới; cả hai là kỹ thuật chuẩn, mặc định tắt nên ba layout cũ không đổi (có miter hình thức chứng minh bộ điều
khiển với tuỳ chọn tắt giống hệt bản cũ từng chu kỳ). Bỏ qua phân vùng sạch: bộ nhớ sạch 98 712 → 83 256 chu kỳ, die
demo 153 640 → 96 466, trường hợp dài nhất không đổi; kết quả sửa giống hệt trên 180 000 bản đồ lỗi. Chặn clock: 1 162
trên 1 654 flip-flop sau một cell chặn clock; công suất sau BIST giảm khoảng 60 % (8,76 → 3,28 mW khi rỗi), tính từ
hoạt động mô phỏng mức cổng, không phải đo trên chip. Giá: logic +0,7 %; layout có tuỳ chọn nhiều vi phạm slew hơn
(12 209 so với 9 753). Nguồn: mục 5.8 của báo cáo, `results/power/`, `results/asic/p12_c6/`.

**19c. Bỏ qua phân vùng sạch có làm lọt lỗi không?**
Không lọt, nhưng có một cái giá. Lỗi xuất hiện sau lượt 1 trong phân vùng đã bỏ qua vẫn bị lượt kiểm toán và lượt 3
thấy: nó bị đếm vào K hoặc die bị loại, nhưng không còn được cấp từ dự phòng. Đo trên 13 lớp lỗi (7 800 die): không
die nào trả dữ liệu sai hay vượt ngân sách; 12 lớp không đổi; riêng lỗi ghép cặp trạng thái giữa hai phân vùng, ở
K = 0 chỉ 55 thay vì 69 trên 300 die đạt. Lập luận "phân vùng sạch không đổi bảng quy hoạch động" được kiểm hình thức
cho 4 và 8 phân vùng; với 16 phân vùng bộ giải không xong sau 5 giờ. Nguồn: `results/verification/rtl_fault_models_opt.csv`,
`formal/skip_dp.sby`, `formal/skip_enum.sby`.

**19d. Công suất 3,28 mW có phải số đo không?**
Không. Đó là OpenSTA tính từ hoạt động của mọi chân (84 295 chân, không chân nào để mặc định) ghi lại khi mô phỏng
netlist sau định tuyến ở 50 MHz, với ký sinh đã trích. Mô phỏng không có trễ nên không tính glitch; công suất macro
lấy từ mô hình Liberty giải tích. So sánh giữa hai layout thì vững vì cả hai chịu cùng giới hạn; giá trị tuyệt đối
vẫn là ước lượng. Nguồn: `flow/power/vcd_power.sh`, `results/power/`.

**20. Vì sao hệ ba bộ nhớ chỉ đạt 21 ns?**
Đường tới hạn là đường ghi vào macro 512 từ qua bảng lái cột 32 mục, cộng với lệch cây clock khoảng 1,5 ns giữa
flip-flop và chân clock của macro ở góc chậm. Ở 20 ns chỉ thiếu 0,34–0,44 ns tại một trong chín góc; chu kỳ nhỏ nhất
đạt được là 20,37 ns. Tôi dừng ở ba lần chạy và báo đúng kết quả. Nguồn: `results/asic/librelane_multi_run_table.csv`.

## E. Các phần mở rộng

**21. Sửa khi vận hành (TRIAD-L) có gì mới?**
Không có cơ chế nào mới; đây là tích hợp. Thứ đo được: dữ liệu người dùng không hỏng khi bộ scrub chạy cùng (39 triệu
lần đọc dưới lưu lượng ngẫu nhiên), 16/16 lỗi chèn bị bắt, và layout đạt timing ở 20 ns sau khi sửa một đường tới hạn
do chính bộ scrub gây ra.

**22. Kết luận của mô hình vòng đời là gì, tin tới đâu?**
Là mô hình Python với tốc độ lỗi cứng **giả định** (không có dữ liệu lão hoá cho macro này), không nối với RTL. Kết
luận định tính: scrub đơn thuần không giúp lỗi cứng; chuyển sang hai từ dự phòng giúp nhiều khi ít lỗi; chạy lại BIST
lúc khởi động mạnh hơn nhiều vì dùng được 32 mục lái cột. Nguồn: `results/lifecycle/lifecycle_summary.md`.

**23. Vì sao phần PicoRV32 không có layout và không dùng macro?**
Cấu hình 32 bit dữ liệu cần 41 bit vật lý, PDK không có macro rộng như vậy, nên dùng mô hình bộ nhớ hành vi. Layout
SoC là mục đầu tiên trong thứ tự cắt của kế hoạch. Phần này chỉ là trình diễn; autoMBIST đã làm điều tương tự.

## F. Giả định và hướng tiếp

**24. Hỗn hợp lỗi lấy ở đâu?**
Bốn trong sáu hỗn hợp lấy phần trăm từ bài báo gốc (Öhler et al., ETS 2007, bảng 1; Tseng et al., DATE 2006, trường
hợp 2). Độ dài lỗi đường và hình dạng cụm là giả định của đề tài, vì hai bài không nêu. Vì vậy kết quả được báo theo
từng hỗn hợp. Hai hỗn hợp không tìm thấy nguồn đã bị loại khỏi bảng chính. Nguồn: `model/triad/defects.py`.

**25. Từ dự phòng và cột dự phòng có thể hỏng không?**
Cột dự phòng có thể hỏng và phần cứng xử lý được (lỗi của cột dự phòng hiện ra ở vị trí bit nó thay). Từ dự phòng là
flip-flop và được giả định không hỏng.

**26. Trong lúc làm có phát hiện lỗi thiết kế nào không?**
Có, và đều được ghi lại: bộ đếm 7 bit của bộ phân tích tràn với phân vùng 128 từ (7/201 bản đồ, bị lượt kiểm cuối
chặn; đã sửa); cầu nối bus của SoC ghi đè một từ không sửa được bằng dữ liệu sai kèm ECC mới (đã sửa); một script đếm
thiếu flip-flop có chân enable (đã sửa). Nguồn: `docs/STATUS.md`.

**27. Nếu có thêm thời gian thì làm gì?**
Theo thứ tự: sửa cây clock và buffer để hết vi phạm slew/fanout; mô phỏng mức cổng có SDF bằng một simulator hỗ trợ
đủ; mô phỏng mạch đường ghi của macro với ký sinh trích từ layout để có thư viện timing đầy đủ; nhờ người thứ hai rà
soát chứng minh và đọc toàn văn Sun 2011; đưa lên một shuttle MPW để đo trên silicon;
đo tốc độ lỗi mềm thật.

**28. Người khác tái lập kết quả thế nào?**
Mọi con số trong paper, slide và web sinh từ `results/` bằng script trong kho; `python tools/check_claims.py --strict`
kiểm mỗi tuyên bố có file bằng chứng. Lệnh chạy lại từng phần ở `AGENTS.md` và mục Reproduce của web; phiên bản công cụ
ở `docs/env/ENVIRONMENT.md`.
