# Kho tri thức An Tâm

| Tệp | Loại | Độ tin cậy |
|---|---|---|
| 01-bhyt-2025.md | Quy định thật (tóm tắt) | Đã đối chiếu báo chí; **cần đối chiếu văn bản gốc** |
| 02-quy-trinh-kham-benh.md | Quy trình theo QĐ 1313/QĐ-BYT | Tóm tắt; cần đối chiếu |
| 03-chinh-sach-an-tam.md | Chính sách của đồ án | Chính thức (nguồn sự thật) |
| 04-huong-dan-chon-chuyen-khoa.md | Hướng dẫn hành chính của đồ án | Chỉ để chọn khoa đăng ký, **chưa được người có chuyên môn y duyệt**; đi cùng `apps/api/app/ai/symptoms.py` |
| 05-lich-nghi-le.md | Chính sách của đồ án | Chính thức; đi cùng `seed/holidays.json` |
| articles/*.md | Bài cẩm nang | **Chờ bác sĩ/giảng viên rà soát**; chưa có nguồn trích dẫn cụ thể |

Mỗi tệp có front-matter (`id`, `status`, `updated`, `sources`). `app.ai.kb.load_all` nạp vào CSDL và cắt đoạn theo tiêu đề `##`, bảng thì mỗi dòng một đoạn. Mỗi đoạn mang mức dùng cho AI:

- `cite`: 03, 04, 05. AI trích được.
- `cite_with_notice`: 01, 02. AI trích kèm nhãn "Cần đối chiếu".
- `link_only`: các bài cẩm nang. AI chỉ dẫn link, không trích nội dung y khoa.
- `none`: mục nào có chữ "không đưa vào câu trả lời của AI" trong tiêu đề. Không bao giờ được tìm thấy.

Tài liệu admin đã sửa trên web không bị `seed load` ghi đè.
