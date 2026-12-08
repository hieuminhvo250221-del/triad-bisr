# 11 — TRIAD-SoC: PicoRV32 chạy chương trình qua bộ nhớ đã tự sửa

Trạng thái: đã hiện thực và mô phỏng (2026-12-01); kết quả ở mục 5. Mức tuyên bố: **mức 3 – trình diễn, không nhận mới**. autoMBIST đã cho một lõi
PicoRV32 không sửa đổi nạp lệnh và đọc/ghi qua bộ nhớ đã tự sửa (mục 2.5 của `docs/08_prior_art_survey.md`). Phần
này chỉ cho thấy wrapper của đề tài (kể cả bộ scrub của pha 6) chịu được lưu lượng của một CPU thật, và rằng phần
mềm điều khiển được toàn bộ chu trình test, sửa, scrub.

## 1. Phạm vi

- Lõi: PicoRV32 (YosysHQ, giấy phép ISC), **không sửa đổi**, chép vào `third_party/picorv32/` ở một commit cố định.
- Bộ nhớ được bảo vệ: `triad_life_top` với 256 từ × 32 bit dữ liệu (mã (39,32), 16 phân vùng, 2 từ dự phòng).
  Cấu hình này đã qua hồi quy ở pha 3 và pha 6 nhưng **dùng mô hình bộ nhớ tổng quát, không phải macro cứng**: PDK
  không có macro rộng 41 bit.
- Chỉ mô phỏng RTL. **Không place-and-route SoC** (mục đầu tiên trong thứ tự cắt của kế hoạch).
- Firmware viết bằng C, biên dịch bằng `riscv64-unknown-elf-gcc` 10.2.0 có sẵn trong WSL (`-march=rv32i`).

## 2. Kiến trúc

| Vùng | Địa chỉ | Nội dung |
|---|---|---|
| Bộ nhớ khởi động | `0x0000_0000`, 16 kB | mã, dữ liệu và stack của firmware; bộ nhớ thường, không ECC |
| Bộ nhớ TRIAD | `0x1000_0000`, 1 kB | 256 từ qua `triad_life_top`; chương trình tải (payload) được chép vào và **chạy từ đây** |
| UART | `0x2000_0000` | phát một byte; nhật ký của mỗi kịch bản là chuỗi đọc được trên chân `uart_tx` |
| CSR | `0x3000_0000` | điều khiển BIST/scrub, ngân sách K, trạng thái, bộ đếm, hàng đợi sự kiện, cổng chữ ký |
| GPIO | `0x4000_0000` | vào: cấu hình kịch bản; ra: mốc để testbench chèn lỗi đúng thời điểm |

Cầu nối giữa bus của PicoRV32 và cổng người dùng của wrapper: đọc chờ `rvalid` (ba sườn clock); ghi cả từ đi
thẳng; ghi một phần từ (`sb`, `sh`) được làm thành đọc–trộn–ghi vì ECC tính trên cả từ. Mọi lần CPU đọc mà ECC
phải sửa hoặc không sửa được đều được đếm và chốt cờ.

## 3. Firmware

1. Đặt K, khởi động BIST, chờ xong, in kết quả (đạt/không, mã lỗi, số từ nhờ ECC, số từ dự phòng).
2. BIST không đạt: in lý do và dừng, **không** chạy chương trình tải.
3. Xuất chữ ký sửa lỗi qua UART.
4. Chép chương trình tải vào bộ nhớ TRIAD, đọc lại so sánh, thử `sb`/`sh`/`lbu`/`lhu`.
5. Chạy chương trình tải **từ bộ nhớ TRIAD** (sắp xếp một mảng, đảo một chuỗi byte, tính tổng kiểm) và so với
   cùng hàm đó chạy từ bộ nhớ khởi động.
6. Chế độ vận hành: bật scrub liên tục, lặp chương trình tải nhiều lần trong lúc testbench chèn lỗi, rồi in hàng
   đợi sự kiện, các bộ đếm và chữ ký mới.

## 4. Kịch bản

| Kịch bản | Lỗi chèn | Kỳ vọng |
|---|---|---|
| S1 – die sạch | không | BIST đạt, 0 từ ECC, 0 từ dự phòng; kết quả khớp; 0 lần ECC phải sửa |
| S2 – die sửa được | bản đồ lỗi nằm trong vùng chương trình tải, dùng lái cột, cả hai từ dự phòng và ít nhất một từ nhờ ECC (K = 8) | số liệu và chữ ký khớp `hwmodel.allocate`; kết quả khớp; có lần đọc được ECC sửa |
| S3 – cùng die, K = 0 | như S2 | BIST từ chối die; firmware dừng, không chạy chương trình tải |
| S4 – vận hành | die dùng lái cột và một từ dự phòng, còn một từ trống; khi đang chạy: lỗi mềm, lỗi cứng mới, lỗi cứng nữa khi đã hết từ dự phòng, lỗi mềm nữa | sự kiện: hai lỗi mềm đã sửa, một từ đã chuyển, một từ để lại cho ECC; cả 24 vòng lặp cho kết quả đúng; không có lỗi không sửa được |
| S5 – lỗi không sửa được | die sạch; khi đang chạy: hai bit lật trong một từ ngoài chương trình tải | bộ scrub báo địa chỉ; firmware in cảnh báo và dừng |
| Die ngẫu nhiên (20) | bản đồ và K ngẫu nhiên | nhật ký khớp mô hình (đạt/không, số liệu, chữ ký); nếu đạt thì kết quả khớp |

Bộ cấp phát chính xác không bao giờ để trống từ dự phòng khi còn từ nhờ ECC, nên S2 và S4 dùng hai bản đồ khác nhau.

Giá trị kỳ vọng lấy từ mô hình Python (`hwmodel`, cấu hình 256 × 39), không gõ tay. Nhật ký UART và bảng tổng hợp
vào `results/soc/`.

## 5. Kết quả (2026-12-01)

Lõi: PicoRV32 commit `ef203c2b0a3fb793280f5114941416c425c5b461`, không sửa đổi (`third_party/picorv32/VERSION` ghi
sha256). Firmware: ảnh khởi động 3 864 byte; chương trình tải 292 byte mã (73 từ, từ 0–72) cộng 144 byte dữ liệu
tĩnh (từ 73–108) trong 1 008 byte dành cho nó.

| Kịch bản | K | Số từ có lỗi lúc sản xuất | Chu kỳ | Kết quả theo nhật ký UART |
|---|---|---|---|---|
| S1 – die sạch | 8 | 0 | 194 318 | BIST đạt, 0 từ ECC, 0 từ dự phòng; nạp và chạy khớp; 0 lần ECC phải sửa |
| S2 – die sửa được | 8 | 5 | 259 592 | BIST đạt, 1 từ nhờ ECC, 2 từ dự phòng, có lái cột; chạy khớp; 32 lần CPU đọc được ECC sửa |
| S3 – cùng die, K = 0 | 0 | 5 | 77 386 | BIST từ chối; firmware in lý do và dừng, không nạp chương trình |
| S4 – vận hành | 8 | 3 | 1 415 732 | 2 lỗi mềm đã sửa (từ 0x28, 0x3c), 1 từ đã chuyển (0x2d), 1 từ để lại cho ECC (0x32); 24/24 vòng khớp; 128 lần đọc được sửa; không có lỗi không sửa được; chữ ký mới chứa 0x2d |
| S5 – lỗi không sửa được | 8 | 0 | 253 168 | bộ scrub báo từ 0xff; CPU đọc thấy không sửa được; ghi một byte vào từ đó **không** được thực hiện (từ vẫn bị phát hiện); ghi cả từ thì khôi phục; firmware dừng |
| S6 – ghép cặp giữa hai phân vùng | 8 | die sạch lúc sản xuất; một ghép cặp đảo (aggressor từ ở phân vùng cuối, victim ở phân vùng đầu) | 194 319 | pass-1 march không thấy victim ở nền sai; kiểm toán phát hiện, một từ ECC thêm; BIST đạt; chạy khớp |
| S7 – lỗi đến muộn dựa vào ECC | 8 | die sạch; lỗi chèn sau khi kiểm toán đã qua vùng đó | 194 319 | audit không ghi nhận (vết sau audit); pass-3 bắt được qua đường sửa sai như thiết kế; BIST đạt; chạy khớp |
| 20 die ngẫu nhiên | 0, 2, 8 | 0–10 khuyết tật | | 18 đạt, 2 bị từ chối; cả 20 khớp mô hình (đạt/không, số từ ECC, số từ dự phòng, chữ ký) |

- Giá trị kỳ vọng trong `tb/test_soc.py` lấy từ `hwmodel.allocate`, `hwmodel.from_signature` và `scrub.scrub_pass`.
- 11/11 lỗi cố ý chèn vào cầu nối và khối CSR bị các kịch bản phát hiện (`results/soc/soc_mutation.csv`).
- Lint Verilator `-Wall`: 0 cảnh báo ở các file của đề tài (lõi PicoRV32 được miễn trong `tb/soc_lint.vlt`).
- Diện tích cell sau tổng hợp, không tính hai bộ nhớ: tổng 248 826 µm², trong đó PicoRV32 73 149, cầu nối 4 028,
  CSR 10 018, UART 1 325 (`results/ppa/synth_soc.csv`).
- Nhật ký UART đầy đủ: `results/soc/*.log`; bảng tổng hợp: `results/soc/soc_summary.csv`, `soc_random.csv`.

**Một điểm thiết kế phát hiện khi rà soát:** bản đầu của cầu nối, khi ghi một phần từ vào một từ đọc ra không sửa
được, sẽ trộn dữ liệu sai với byte mới rồi ghi lại kèm ECC mới, tức biến một lỗi đã phát hiện thành dữ liệu sai
không ai biết. Bản cuối bỏ lần ghi đó; S5 và một lỗi chèn riêng kiểm điều này.

## 6. Giới hạn

- Chỉ mô phỏng RTL; bộ nhớ 256 × 41 bit là mô hình hành vi vì PDK không có macro 41 bit; không place-and-route.
- Bộ nhớ khởi động (mã và stack của firmware) không được bảo vệ.
- Các kịch bản là trình diễn, không phải kiểm chứng lõi CPU; lưu lượng CPU chỉ là một chương trình nhỏ.
- Trong lúc xuất chữ ký, trạng thái sửa lỗi quay vòng trong thanh ghi dịch, nên CPU không được truy cập bộ nhớ
  TRIAD cho tới khi quay đủ vòng; firmware tuân theo điều này nhưng phần cứng không cưỡng chế.
- Ghi vào UART khi nó đang bận sẽ mất byte; firmware luôn chờ cờ bận.
