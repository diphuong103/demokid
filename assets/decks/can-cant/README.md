# Thư mục ảnh cho bộ đề

Mỗi thư mục `cau-N` ứng với câu hỏi thứ N trong file JSON của bộ đề.
Thả file vào đúng tên là tool tự nhận, không cần sửa gì trong code hay JSON.

| Tên file (không quan trọng đuôi) | Vẽ vào đâu | Gợi ý |
|---|---|---|
| `hinh_nen`     | phủ kín khung hình minh hoạ | ảnh ngang/vuông, tool tự cắt cho vừa (kiểu "cover") |
| `hinh_chu_de`  | nhân vật / vật thể chính, giữa khung | nền trong suốt (PNG) để không đè lên hinh_nen |
| `phu_kien_1`   | góc trên-trái trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_2`   | góc trên-phải trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_3`   | góc dưới-trái trong khung | icon nhỏ, nền trong suốt |
| `phu_kien_4`   | góc dưới-phải trong khung | icon nhỏ, nền trong suốt |

Nhận đuôi: `.png`, `.webp`, `.jpg`, `.jpeg`.

Thiếu file nào thì khe đó tự vẽ lại bằng hình thuật toán / emoji có sẵn —
không bắt buộc phải làm đủ cả 6 ảnh. Câu hỏi, lựa chọn, đáp án vẫn luôn
lấy từ file JSON của bộ đề, không đổi qua thư mục ảnh này.
