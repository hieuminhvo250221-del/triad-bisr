# 05 — Việc cần làm trước buổi bảo vệ

## Việc chỉ người làm được

- [ ] Đọc lại `01_tom_tat.md` và `03_hoi_dap.md`; tự trả lời thành tiếng từng câu, nhất là nhóm A (tính mới) và D (layout).
- [ ] Nhờ thầy hướng dẫn đọc bảng đối chiếu định lý ở mục 8 của `docs/04_theory.md` và Bảng II của paper: Lean loại lỗi
      suy luận, không loại việc phát biểu khác ý định.
- [x] Lv et al., IEEE TC 2021: đã đọc toàn văn ngày 15/12 (bản tác giả đăng trên ResearchGate, `build/prior/lv2021.pdf`); so sánh ở `07_cong_trinh_lien_quan.md`.
- [ ] Hỏi thầy về toàn văn Sun et al., ISAS 2011 và bài Siemens ITC 2026 (mới có tóm tắt).
      Nếu đọc được và thấy trùng, phải thu hẹp tuyên bố mức 1 tương ứng trong `docs/claims.yaml`, paper và slide.
- [ ] Xác nhận thời lượng trình bày (kịch bản đang soạn cho 15 phút) và ngôn ngữ nói.
- [ ] Xác nhận tên trường viết đầy đủ trên trang bìa theo mẫu của khoa.
- [ ] Tập nói một lần có bấm giờ theo `02_kich_ban_15_phut.md`.

## Kỹ thuật

- [ ] Push các commit để trang web trên mạng cập nhật (hiện các commit từ pha 4b trở đi chưa push).
- [ ] Mở WSL và chạy thử bốn lệnh ở `04_demo.md` một ngày trước; kiểm `bash fw/build.sh` đã chạy.
- [ ] Mở sẵn KLayout với ba GDS, trang web cục bộ và file PDF của paper.
- [ ] Chép `paper/triad.pdf` và `slides/triad_bisr.pptx` ra USB; mở thử slide trên máy trình chiếu (font, tỉ lệ 16:9).
- [ ] Máy không ngủ trong lúc bảo vệ (WSL tắt là mất phiên).

## Điểm yếu phải tự nêu, không chờ bị hỏi

1. Không có silicon; mọi kết quả là mô phỏng, phân tích tĩnh hoặc layout.
2. Layout chưa sạch sign-off: còn vi phạm slew, fanout, điện dung; Magic báo lỗi bên trong macro dùng nguyên; mô hình
   timing của macro chỉ có góc điển hình; mô phỏng mức cổng không có trễ.
3. Tính mới được khẳng định có điều kiện: phần lớn công trình liên quan mới đọc tóm tắt.
4. Lợi ích về tỉ lệ sửa phụ thuộc hỗn hợp lỗi: lớn với lỗi ô và cụm, gần như không có với lỗi đường.
5. Bộ nhớ nhỏ, nên logic sửa lỗi lớn so với macro; ở 4 096 từ với 256 phân vùng logic lên tới 0,62 mm².
6. Hệ ba bộ nhớ đạt 21 ns chứ không phải 20 ns. Phần RISC-V chỉ là mô phỏng với bộ nhớ hành vi.
7. Mô hình vòng đời dùng tốc độ lỗi giả định.
8. Chứng minh chưa có người thứ hai rà soát; Lean gắn với mã chỉ qua test.
9. Ngân sách K chỉ là trần với lỗi mà lượt 1–2 nhìn thấy: lỗi coupling giữa hai phân vùng được ECC sửa mà không bị đếm
   (thí nghiệm E4). Chưa sửa trong phiên bản này.
10. Với lỗi đường, thêm từ dự phòng hiệu quả hơn phân vùng; ở mật độ lỗi thấp, một bộ nhớ nhỏ sửa kiểu nào cũng đủ
    (`06_phan_bien.md` mục A2, B1).

## Trạng thái các tuyên bố (từ `python tools/check_claims.py --strict`)

4 tuyên bố mức 1 ở trạng thái `lean`; 11 ở `measured`; 5 ở `partial` (kiểm hình thức chưa tới 16 phân vùng, layout
chưa sạch sign-off, cỡ 4096 × 39 chỉ có mô hình và RTL không có layout, FIT dùng tốc độ lỗi mềm từ tài liệu, baseline
EBISR dựng theo tóm tắt); 0 ở `planned`.
