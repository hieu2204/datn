# Nguồn chính thức cho luật nhận biết cấp cứu

Tra cứu ngày 26/12/2026. Đối chiếu với `apps/api/app/ai/redflags.py` và `danger.py` ở commit `1d0b37a`. Nhóm B1 đang sửa hai file này nên mức báo có thể đã khác khi bạn đọc.

## 1. Kết luận

**Tài liệu chính thức thay được:**

- Căn cứ cho từng dấu hiệu: vì sao méo miệng, khó thở, co giật... được coi là nguy hiểm, do cơ quan nào nói, ở văn bản và mục nào.
- Căn cứ để phát hiện chỗ thiếu. Mục 4 có 19 yêu cầu sửa rút ra theo cách này.
- Căn cứ pháp lý cho định nghĩa "tình trạng cấp cứu" và cho số điện thoại hướng dẫn người dân gọi.

**Tài liệu chính thức KHÔNG thay được bác sĩ duyệt:**

- Có nguồn cho một dấu hiệu không có nghĩa là bộ luật đã được thẩm định. Nguồn viết "rút lõm lồng ngực"; người dùng gõ "bé thở mà ngực cứ thụt vào". Việc nối hai câu đó là do nhóm đồ án suy ra.
- Phần lớn văn bản Bộ Y tế viết cho nhân viên y tế đã khám người bệnh. Chúng ghi "chuyển tuyến", "nhập viện", không ghi "người dân gọi cấp cứu". Quy đổi sang đỏ hay vàng là suy luận của nhóm.
- Không nguồn nào ủng hộ cách cộng điểm trong `danger.py` (4/2/1, ngưỡng 4, cộng 2 cho trẻ sơ sinh). Đây là thiết kế của nhóm.
- Không nguồn nào cho biết tỷ lệ bỏ sót hay báo nhầm chấp nhận được.

Câu nên dùng trong báo cáo: *"Các dấu hiệu được đối chiếu với tài liệu của Bộ Y tế và cơ quan y tế công; câu chữ nhận dạng và mức báo chưa được người có chuyên môn y thẩm định."* Giữ nguyên dòng "CHƯA được người có chuyên môn y duyệt" trong mã cho đến khi có phiếu ở mục 6.

### Việc cần quyết ngay: số điện thoại cấp cứu

Hệ thống hiện chỉ hướng dẫn gọi 115. Thông tư 42/2026/TT-BYT, hiệu lực từ 01/11/2026, quy định đề nghị hỗ trợ y tế được tiếp nhận qua **đầu số 113**, có nhân viên y tế trực [PL2, Điều 2]. Thông tư không nói 115 ngừng hoạt động. Báo Đại biểu Nhân dân cho biết tại TP.HCM, trong giai đoạn chuyển tiếp, cuộc gọi đến 115 được tự động chuyển về 113 [PL3].

Đề nghị: đổi lời hướng dẫn thành "Gọi 115 hoặc 113", đưa số vào một hằng số cấu hình, và xem lại trước ngày 01/7/2027 (hạn các tỉnh hoàn thành bố trí nhân lực trực và hạ tầng, PL2 Điều 7). Chưa tìm được thông báo của Bộ Y tế nói rõ 115 còn dùng đến ngày nào trên toàn quốc.

## 2. Bảng nguồn

Mức tin cậy:

- **A**: đã đọc chữ trong văn bản có dấu hiệu bản gốc (chữ ký số, hoặc nằm trên máy chủ của cơ quan nhà nước, tổ chức quốc tế).
- **B**: đã đọc chữ trong toàn văn, nhưng file lấy từ trang tổng hợp.
- **C**: đọc qua công cụ tóm tắt trang web, chưa so từng chữ. Người duyệt nên mở lại đường dẫn.
- **D**: chỉ đọc bài báo hoặc tài liệu tóm lại văn bản.

"Chưa rõ" ở cột hiệu lực nghĩa là không thấy văn bản thay thế, nhưng cũng không có trang nào xác nhận còn hiệu lực.

| Mã | Tên, số hiệu | Cơ quan | Ngày | Hiệu lực | Tin cậy |
|---|---|---|---|---|---|
| PL1 | [Luật Khám bệnh, chữa bệnh 15/2023/QH15, văn bản hợp nhất 214/2026/VBHN-LQ-VPQH](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/214-vbhn-vpqh.signed.pdf) | Quốc hội; VPQH hợp nhất | 09/01/2023; hợp nhất 23/12/2026 | Từ 01/01/2024. Bản hợp nhất gồm cả sửa đổi có hiệu lực 01/3/2027 | A |
| PL2 | [Thông tư 42/2026/TT-BYT, tiếp nhận thông tin và quy trình cấp cứu ngoại viện](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/42-byt.signed.pdf) | Bộ Y tế | 31/10/2026 | Từ 01/11/2026 (Điều 8) | A |
| PL3 | [Bài về TP.HCM tích hợp 113, 114, 115](https://daibieunhandan.vn/tp-ho-chi-minh-tich-hop-tong-dai-khan-cap-113-114-115-thanh-tong-dai-113-10441635.html), dẫn Quyết định 1166/QĐ-TTg ngày 29/6/2026 | Báo Đại biểu Nhân dân | Không ghi lại | Chưa đọc được bản gốc 1166 | D |
| VN1 | [Hướng dẫn chẩn đoán và điều trị đột quỵ não, 3312/QĐ-BYT](https://trungtamthuoc.com/pdf/huong-dan-chan-doan-va-dieu-tri-dot-quy-nao-bo-y-te-05-11-2024-trungtamthuoc.pdf) | Bộ Y tế | 05/11/2024 | Bản mới nhất tìm được. Trước đó có 5331/QĐ-BYT (2020); file đã đọc không có điều khoản thay thế | B (file có chữ ký số của Bộ) |
| VN2 | [Hướng dẫn chẩn đoán và xử trí hội chứng mạch vành cấp, 2187/QĐ-BYT](https://vnras.com/huong-dan-chan-doan-va-xu-tri-hoi-chung-mach-vanh-cap-theo-bo-y-te-quyet-dinh-so-2187-qd-byt-ngay-03-06-2019/) | Bộ Y tế | 03/6/2019 | Chưa rõ | C, đã so một phần với [bản quét](https://vnras.com/wp-content/uploads/2024/05/Huong-dan-chan-doan-va-xu-tri-hoi-chung-mach-vanh-cap-theo-Bo-y-te-vnras.pdf) |
| VN3 | [Phòng, chẩn đoán và xử trí phản vệ, Thông tư 51/2017/TT-BYT](https://vnras.com/thong-tu-51-2017-tt-byt-huong-dan-phong-chan-doan-va-xu-tri-phan-ve/) | Bộ Y tế | 29/12/2017 | Từ 15/02/2018; hiện tại chưa rõ | C |
| VN4 | [Hướng dẫn chẩn đoán và xử trí ngộ độc, 3610/QĐ-BYT](https://vnras.com/wp-content/uploads/2024/06/Huong-dan-chan-doan-va-xu-tri-ngo-doc-theo-bo-y-te-vnras.pdf) | Bộ Y tế | 31/8/2015 | Chưa rõ | B |
| VN5 | [Hướng dẫn khám, chữa bệnh tại trạm y tế xã, phường, 2919/QĐ-BYT](https://extranet.who.int/ncdccs/Data/VNM_D1_QD%20so%202919_QD-BYT%20huong%20dan%20kham%20chua%20benh%20tram%20y%20te%20xa.pdf) | Bộ Y tế (file trên máy chủ WHO) | 06/8/2014 | Chưa rõ, đã 12 năm | A |
| VN6 | [Tài liệu trình bày theo hướng dẫn sốt xuất huyết Dengue 2760/QĐ-BYT](https://cdn.haiphong.gov.vn/gov-hpg/SiteFolders/Root/6458/tintuc/2024/6/cap-nhat-chan-doan-va-dieu-tri-dhf-qd-2670-2023.pdf) | Trang của Hải Phòng, tóm văn bản Bộ Y tế | 04/7/2023 | **Đã bị thay** bởi VN7 | D |
| VN7 | [Hướng dẫn sốt xuất huyết Dengue 3848/QĐ-BYT](https://vietbao.vn/bo-y-te-ban-hanh-huong-dan-moi-ve-chan-doan-dieu-tri-sot-xuat-huyet-dengue-618696.html) | Bộ Y tế, đọc qua báo | 08/12/2026 (theo kết quả tìm kiếm) | Bản hiện hành | D |
| VN8 | [Hướng dẫn một số rối loạn tâm thần thường gặp, 2058/QĐ-BYT](https://vnras.com/wp-content/uploads/2024/06/Huong-dan-chan-doan-va-dieu-tri-mot-so-roi-loan-tam-than-thuong-gap-theo-bo-y-te-vnras.pdf) | Bộ Y tế | 14/5/2020 | Chưa rõ | B |
| VN9 | [Xử trí viêm phổi cộng đồng ở trẻ em, 101/QĐ-BYT](https://caselaw.vn/van-ban-phap-luat/168065-quyet-dinh-so-101-qd-byt-ngay-09-01-2014-cua-bo-truong-bo-y-te-huong-dan-xu-tri-viem-phoi-cong-dong-o-tre-em) | Bộ Y tế | 09/01/2014 | Chưa rõ | C |
| VN10 | [Giám sát, phòng chống bệnh dại trên người, 1622/QĐ-BYT](https://luatvietnam.vn/y-te/quyet-dinh-1622-qd-byt-bo-y-te-86760-d1.html) | Bộ Y tế | 08/5/2014 | Chưa rõ | C |
| QT1 | [Sổ tay IMNCI cho sinh viên](https://medbox.org/dl/5e148832db60a2044c2d3d51), bản của WHO tại Ấn Độ và Bộ Y tế Ấn Độ | WHO | 2003 | Bản cũ, không phải bản Việt Nam | B |
| QT2 | [Dấu hiệu cảnh báo khẩn cấp cho bà mẹ, bản tiếng Việt](https://CDC.gov/hearher/resources/download-share/docs/pdf/Warning-Signs-Poster_LTR_whitebkg_Vietnamese.pdf) | CDC Hoa Kỳ | Không ghi | Đang đăng | A |
| QT3 | [Khí CO](https://www.cdc.gov/carbon-monoxide/about/index.html) | CDC Hoa Kỳ | 26/10/2026 | Đang đăng | C |

Các trang của Dịch vụ Y tế Quốc gia Anh (NHS), đều mức C. Ngày là "Page last reviewed" trên trang.

| Mã | Trang | Ngày rà soát |
|---|---|---|
| N1 | [Nhồi máu cơ tim](https://www.nhs.uk/conditions/heart-attack/symptoms/) | 31/3/2026 |
| N2 | [Đột quỵ](https://www.nhs.uk/conditions/stroke/symptoms/) | 12/9/2024 |
| N3 | [Khó thở](https://www.nhs.uk/conditions/shortness-of-breath/) | 30/01/2024 |
| N4 | [Cơn hen](https://www.nhs.uk/conditions/asthma/asthma-attack/) | 07/4/2025 |
| N5 | [Nhiễm khuẩn huyết](https://www.nhs.uk/conditions/sepsis/) | 14/5/2026 |
| N6 | [Viêm màng não](https://www.nhs.uk/conditions/meningitis/) | 12/6/2026 |
| N7 | [Chấn thương đầu](https://www.nhs.uk/conditions/head-injury-and-concussion/) | 29/5/2025 |
| N8 | [Đau bụng](https://www.nhs.uk/conditions/stomach-ache/) | 20/10/2026 |
| N9 | [Đau tinh hoàn](https://www.nhs.uk/conditions/testicle-pain/) | 26/6/2025 |
| N10 | [Cương đau kéo dài](https://www.nhs.uk/conditions/priapism-painful-erections/) | 05/12/2023 |
| N11 | [Nhiễm toan ceton do đái tháo đường](https://www.nhs.uk/conditions/diabetic-ketoacidosis/) | 04/12/2026 |
| N12 | [Hạ đường huyết](https://www.nhs.uk/conditions/low-blood-sugar-hypoglycaemia/) | 03/8/2023 (quá hạn rà soát) |
| N13 | [Huyết khối tĩnh mạch sâu](https://www.nhs.uk/conditions/deep-vein-thrombosis-dvt/) | 30/4/2026 |
| N14 | [Bỏng](https://www.nhs.uk/conditions/burns-and-scalds/) | 31/3/2026 |
| N15 | [Vết cắt, chảy máu](https://www.nhs.uk/conditions/cuts-and-grazes/) | 02/4/2026 |
| N16 | [Mất thị lực](https://www.nhs.uk/conditions/vision-loss/) | 28/8/2025 |
| N17 | [Đau lưng](https://www.nhs.uk/conditions/back-pain/) | 05/3/2026 |
| N18 | [Say nóng](https://www.nhs.uk/conditions/heat-exhaustion-heatstroke/) | 28/5/2026 |
| N19 | [Co giật do sốt](https://www.nhs.uk/conditions/febrile-seizures/) | 26/11/2026 |
| N20 | [Phản vệ](https://www.nhs.uk/conditions/anaphylaxis/) | 21/6/2023 (quá hạn rà soát) |
| N21 | [Thai ngoài tử cung](https://www.nhs.uk/conditions/ectopic-pregnancy/symptoms/) | 23/8/2022 (quá hạn rà soát) |
| N22 | [Ngất](https://www.nhs.uk/conditions/fainting/) | 17/8/2026 |
| N23 | [Ngộ độc](https://www.nhs.uk/conditions/poisoning/) | 12/6/2025 |
| N24 | [Ho ra máu](https://www.nhs.uk/conditions/coughing-up-blood/) | 13/6/2024 |
| N25 | [Hồi hộp, tim đập nhanh](https://www.nhs.uk/conditions/heart-palpitations/) | 17/3/2026 |
| N26 | [Gãy tay](https://www.nhs.uk/conditions/broken-arm-or-wrist/) | 02/10/2026 |
| N27 | [Ý nghĩ tự sát](https://www.nhs.uk/mental-health/feelings-symptoms-behaviours/behaviours/help-for-suicidal-thoughts/) | 26/4/2024 |
| N28 | [Vết cắn](https://www.nhs.uk/conditions/animal-and-human-bites/) | 27/10/2025 |
| N29 | [Huyết áp cao](https://www.nhs.uk/conditions/high-blood-pressure/) | 19/7/2024 |
| N30 | [Thoát vị](https://www.nhs.uk/conditions/hernia/) | 19/5/2026 |

NHS chia mức: 999 hoặc A&E (cấp cứu), 111 (cần tư vấn gấp). Bảng dưới coi 999/A&E tương ứng đỏ, 111 tương ứng vàng. Đây là quy ước của nhóm.

**Cơ sở pháp lý.** PL1 Điều 2 khoản 15 định nghĩa tình trạng cấp cứu là tình trạng sức khỏe hoặc hành vi xuất hiện đột ngột mà nếu không theo dõi, can thiệp kịp thời thì có thể dẫn đến suy giảm chức năng, tổn thương nghiêm trọng, lâu dài, tử vong, hoặc đe dọa nghiêm trọng người khác. Điều 7 khoản 2 cấm từ chối hoặc cố ý chậm cấp cứu, trừ trường hợp ở Điều 40. Điều 61 quy định cấp cứu tại cơ sở và cấp cứu ngoại viện. Chữ "hành vi" và "người khác" giúp giải thích vì sao ý định tự hại hoặc hại con cũng nằm trong luật đỏ. Luật không liệt kê triệu chứng và không quy định phần mềm phải làm gì.

## 3. Bảng đối chiếu

"tr." là trang của file PDF, có thể lệch vài trang so với số in. Cột cuối: **Có** là nguồn ủng hộ mức hiện tại; **Một phần** là chỉ ủng hộ một số dấu hiệu trong nhóm; **Nhẹ hơn** hoặc **Nặng hơn** là nguồn xếp khác hệ thống.

### 3.1. Luật trong `redflags.py`

| Luật và khái niệm | Dấu hiệu theo nguồn | Nguồn, mục | Mức hiện tại | Nguồn ủng hộ? |
|---|---|---|---|---|
| `tu_hai`, `diem_tu_hai` | Ý tưởng, hành vi tự sát là biến chứng nguy hiểm nhất của trầm cảm; trầm cảm có ý tưởng tự sát thì chỉ định nhập viện sớm; sắp tự làm hại thì gọi cấp cứu | VN8 tr.117, 126, 133; N27 | Đỏ | Có |
| `ngung_tho` với `kho_tho`, `kho_khe`, `di_vat`, `khoi` | Không nói trọn câu, tím tái, rút lõm ngực, thở rít, không nằm được; dị vật: ho sặc, tím, khó thở; cơn hen không đỡ sau thuốc xịt | VN5 tr.50-51, 271; VN9; N3; N4 | Đỏ | Có |
| `tim_tai` | Môi, da tím hoặc xám | VN5 tr.261, 271; VN9; N3; N5 | Đỏ | Có |
| `dau_nguc_nang` với `dau_nguc`, `lan`, `va_mo_hoi`, `non`, `keo_dai`, `tim_nhanh`, `du_doi`, `dot_ngot`, `dang` | Đau bóp nghẹt sau xương ức, lan vai, tay trái, hàm; kéo dài trên 20 phút (không ST chênh) hoặc trên 30 phút (ST chênh); kèm vã mồ hôi, khó thở | VN2 phần II, phần III (bản quét tr.19); N1 | Đỏ | Có. Riêng đau ngực kèm nôn hoặc hồi hộp, N1 xếp mức 111 |
| `dot_quy` với `yeu_tay_chan`, `noi_kho`, `nhin_mo`, `cung_co`, `dau_dau`, `huyet_ap_cao` | Đột ngột liệt nửa người, tê nửa người, liệt mặt, rối loạn ngôn ngữ, mất thị lực, nhìn đôi, rối loạn tri giác; đau đầu "sét đánh"; hết triệu chứng trong 24 giờ vẫn cần cấp cứu | VN1 tr.17 mục 3.1, tr.20; VN5 tr.74; N2 | Đỏ | Có |
| `co_giat`, khái niệm `giat` | Co giật là dấu hiệu nguy hiểm toàn thân ở trẻ; co giật lần đầu, quá 5 phút, một bên, tái diễn | VN9; VN5 tr.271, 288; QT1 tr.53; N19 | Đỏ | Có |
| `bat_tinh` với `lo_mo`, `choang`, `tim_loan` | Li bì, khó đánh thức, hôn mê; ngất không tỉnh trong một phút, ngất kèm đau ngực hoặc tim loạn | VN9; VN5 tr.271; N22; N25 | Đỏ | Có |
| `chay_mau` với `ra_mau`, `nhieu`, `phan_den` | Chảy máu không cầm, phun thành tia; nôn máu, đi ngoài nhiều máu; ho ra nhiều hơn vài vệt | N15; N8; N24 | Đỏ | Có |
| `chan_thuong` với `dau_so`, `quen` | Sau va đầu: bất tỉnh, co giật, yếu, nói khó, dịch trong ở tai mũi; bỏng rộng, sâu, mặt, sinh dục, hóa chất, điện; xương lòi, biến dạng; đuối nước, điện giật; rắn cắn | N7; N14; N26; VN5 tr.35-42, 74; VN4 tr.112, 115 | Đỏ | Có. Mốc `quen` (không nhớ gì) không thấy trong bản tóm tắt N7 |
| `ngo_doc` với `do_la`, `khoi` | Nghi nuốt, hít, chạm chất độc là cấp cứu; paracetamol trên 150 mg/kg gây độc, giai đoạn đầu có thể không triệu chứng | N23; VN4 tr.27 | Đỏ | Có. `do_la` chưa có triệu chứng thì hệ thống nhẹ hơn nguồn (R1) |
| `phan_ve` với `di_ung`, `sung_mat_hong` | Từ độ II (nặng): hai biểu hiện ở nhiều cơ quan trong số mày đay/phù mạch, khó thở/khàn tiếng, đau bụng/nôn, tim nhanh | VN3 Phụ lục I, II; N20 | Đỏ | Có, nhưng thiếu tổ hợp da + tiêu hóa (R2) |
| `bung_cap` với `dau_bung`, `sot_cao` | Đau đột ngột dữ dội; bụng cứng gợi ý viêm phúc mạc; đau trên rốn kèm vã mồ hôi, khó thở có thể là nhồi máu; tinh hoàn đau đột ngột, trên một giờ, kèm nôn | N8; N9; VN5 tr.69-73 | Đỏ | Có |
| `thai_san` với `thai` | Ra máu, đau bụng dữ dội, thai đạp giảm, đau đầu, nhìn mờ, co giật, khó thở, đau ngực, trong thai kỳ và một năm sau sinh | QT2; VN5 tr.99, 235-238, 261-262 | Đỏ | Có. Vỡ ối, sa dây rốn: VN5 có bài riêng về sa dây rau |
| `tre_nguy_hiem` với `so_sinh`, `bo_bu`, `sot`, `tre`, `ngu_nhieu` | Trẻ dưới 3 tháng sốt từ 38°C; bỏ bú, li bì, thở rên, rút lõm nặng, lạnh, vàng da ngày đầu, thóp phồng, cứng cổ, ban ấn không mất | VN5 tr.271, 285-288; N5; N6; QT1 tr.20, 68 | Đỏ | Có |
| `keu_cuu` | Không phải triệu chứng: người dùng tự nói cần cấp cứu | PL1 Điều 61 (gián tiếp) | Đỏ | Hợp lý, không cần nguồn y khoa |
| `ha_duong_huyet` với `tieu_duong` | Dưới 3,9 mmol/L phải xử lý; vã mồ hôi, run, đói lả, nặng thì hôn mê; không đáp ứng bình thường thì gọi cấp cứu | VN5 tr.62-63; N12 | Đỏ | Một phần: còn tỉnh thì nguồn hướng dẫn uống đường trước |
| `diem` | Cộng nhiều dấu hiệu | Không có | Đỏ | Không có nguồn cho cách tính điểm |
| `dau_nguc` (hỏi thêm) | Đau ngực chưa rõ kèm gì | N1 | Vàng | Có |
| `kho_tho` (hỏi thêm) | Khó hơi hơn thường ngày | N3 (mức 111) | Vàng | Có |
| `mau` (hỏi thêm) | Ho ra vài vệt máu; ra máu khi có thai; phân đen | N24; N8; QT2 | Vàng | Một phần: phân đen dính, ra máu thai kỳ thì nguồn nặng hơn (R3, R9) |
| `than_kinh` (hỏi thêm) | Từng ngất, đau đầu kèm nôn hoặc nhìn mờ | VN5 tr.74, 82 | Vàng | Một phần: nặng hơn khi mới xuất hiện đột ngột |
| `dau_nang` (hỏi thêm) | Bí tiểu, đau hố chậu phải, huyết áp cao | N8; VN5 tr.71-72 | Vàng | Một phần: đau bụng kèm bí tiểu hoàn toàn, N8 xếp cấp cứu |
| `sot_nguy_co` (hỏi thêm) | Sốt cao, sốt khi mang thai, sốt kèm nôn ở trẻ | N5; QT2; VN7 | Vàng | Một phần: trẻ 3-6 tháng sốt từ 39°C nặng hơn (R8) |
| `va_dap` (hỏi thêm) | Đập đầu, gãy xương kín, bỏng nhỏ, chó mèo cắn | N7; N14; N28; VN10 | Vàng | Một phần (R5, R16) |

### 3.2. Hệ dấu hiệu trong `danger.py`

Mức nguy kịch hoặc đủ 4 điểm ra đỏ; một dấu hiệu nặng ra vàng. Các hệ trùng với luật ở trên chỉ ghi điểm khác.

| Hệ | Dấu hiệu theo nguồn | Nguồn, mục | Nguồn ủng hộ? |
|---|---|---|---|
| `tho` | Như `ngung_tho`. Thở trên 60 lần/phút là dấu hiệu nặng ở sơ sinh | VN5 tr.271 | Có. Ngưỡng oxy: VN9 dùng dưới 90%, hệ thống dùng đến 91% |
| `khoi` | Đốt than, chạy máy nổ trong phòng kín; đau đầu, chóng mặt, buồn nôn; nhiều người cùng bị | VN4 tr.210-211; QT3 | Có, còn thiếu cách nói (R10) |
| `nguc`, `lan` | Như `dau_nguc_nang` | VN2; N1; N25 | Có. Ngưỡng nhịp 130 chưa có nguồn |
| `tuan_hoan` | Da lạnh ẩm, tái, vân tím, vã mồ hôi, huyết áp tụt; da nóng khô, lú lẫn khi say nóng | VN6; VN3; N5; N18 | Có |
| `y_thuc` | Như `bat_tinh` | VN9; N5; N22 | Có |
| `than_kinh` | Như `dot_quy`, `co_giat` | VN1; N2 | Có |
| `mau` | Như `chay_mau` | N15; N8 | Có |
| `bung` | Bụng cứng, nôn dịch xanh; thoát vị nghẹt | N8; VN5 tr.73; N30 | Có. Thoát vị: N30 xếp 111, **nhẹ hơn** mức đỏ của hệ thống |
| `ruot_thua` | Đau quanh rốn chuyển hố chậu phải, sốt nhẹ, nôn | VN5 tr.70, 72 (chuyển tuyến) | Có, nguồn không nói gọi xe cấp cứu |
| `tac_ruot` | Đau từng cơn, bí trung đại tiện, bụng chướng | VN5 tr.70; N8 | **Nặng hơn** mức vàng hiện tại (R4) |
| `non` | Nôn tất cả mọi thứ ở trẻ | QT1 tr.54 | Một phần (R7) |
| `mat_nuoc` | Mắt trũng, không uống được, không tiểu 12 giờ (trẻ) hoặc trên 6 giờ (sốt xuất huyết) | QT1 tr.25; N5; VN6; VN7 | Một phần (R7) |
| `sot` | Cứng cổ, li bì; vàng da sơ sinh ngày đầu; rốn mủ, tấy đỏ lan | VN5 tr.66-68, 197, 271; N6 | Có |
| `bu` | Bú kém, bỏ bú, khóc thét yếu | VN5 tr.271; N6 | Có |
| `di_ung` | Phù lưỡi, họng | VN3; N20 | Có |
| `doc` | Như `ngo_doc`; methanol: 12-24 giờ sau mới mờ mắt, thở nhanh | VN4 tr.141-184 | Một phần (R1, R11) |
| `chan_thuong` | Như luật cùng tên; ong vò vẽ từ trên 30 vết ở người lớn, trên 10 ở trẻ là nặng | VN4 tr.128 | Một phần (R5, R12, R13) |
| `thai_ky` | Như `thai_san`; huyết áp từ 140/90 sau 20 tuần | VN5 tr.235-236 | Có, ngưỡng 140 khớp nguồn |
| `huyet_ap` | Trên 180/110 thì xử trí cấp cứu tại trạm | VN5 tr.57 | Một phần: N29 chỉ gọi 999 khi có đau ngực kèm theo |
| `nhieu_nguoi` | Nhiều người trong nhà cùng bị | VN4 tr.211 | Có, trong bối cảnh khí CO |
| `van_dong` | Đi đứng khó sau va đầu; biến dạng chi | N7; N26 | Có |
| `ban_tim` | Ban ấn không mất màu | N5; N6 | Có, nhưng nguồn xếp cấp cứu ngay (R6) |
| `duong` | Dưới 3,9 mmol/L; đái tháo đường kèm nôn, thở sâu, hơi thở mùi trái cây | VN5 tr.63; N11 | Có. Ngưỡng trên 25 mmol/L chưa có nguồn: N11 dựa vào ceton |
| `sinh_duc` | Tinh hoàn đau đột ngột; cương quá 3-4 giờ | N9; N10 | Có |
| `keu_cuu` | Như luật cùng tên | - | Không cần nguồn y khoa |
| `chi` | Một chân sưng đau: 111; kèm khó thở, đau ngực: 999 | N13 | Có |
| `tre_kinh` | Chậm kinh kèm đau bụng một bên hoặc ra máu; đau dữ dội, choáng là cấp cứu | VN5 tr.72; N21 | Một phần (R15) |
| `y_dinh`, `phuong_tien`, `tuyet_vong` | Như `tu_hai` | VN8; N27 | `y_dinh` có. Hai nhóm kia chưa có nguồn cho mức |

### 3.3. Câu hỏi an toàn (mức vàng)

| Câu hỏi | Ý trong câu có nguồn | Cần xem lại |
|---|---|---|
| `dau_nguc` | Lan vai, tay trái, hàm; khó thở; vã mồ hôi; choáng (VN2, N1) | Mốc **15 phút** không khớp nguồn đã đọc: VN2 ghi 20 và 30 phút, bản tóm tắt N1 không có mốc phút. Đề nghị bỏ số phút, hỏi "đau chưa hết" |
| `kho_tho` | Khó thở khi ngồi yên, tím môi, không nói trọn câu, lơ mơ (N3, VN5 tr.51) | Không |
| `mau` | Không cầm máu, choáng, đau bụng dữ dội (N15, N8) | Thêm "phân đen dính, nôn như bã cà phê" (N8) |
| `than_kinh` | Yếu một bên, méo miệng, nói khó, đau đầu dữ dội, co giật (VN1, N2) | Thêm "tê vùng háng, không kiểm soát tiểu tiện" (N17) |
| `co_giat` | Đang giật, chưa tỉnh, tím, khó thở (N19) | Thêm "lần đầu bị" (N19) |
| `dau_nang` | Bụng cứng, nôn liên tục, ngất, ra máu, sốt (VN5, N8) | Thêm "không xì hơi, nôn dịch xanh" (N8) |
| `sot_nguy_co` | Li bì, co giật, khó thở, cứng cổ, không uống được (N5, N6, VN7) | "Phát ban chấm đỏ" nên nói rõ "ấn vào không mất màu"; thêm "không tiểu" |
| `va_dap` | Bất tỉnh, nôn sau va đầu, chảy máu, vết sâu (VN5 tr.74, N15) | Thêm "buồn ngủ bất thường, nước trong chảy ra tai mũi, vật còn cắm" (N7, N15) |
| `tu_hai` | Hỏi thẳng về ý định tự hại; VN8 yêu cầu đánh giá ý tưởng, hành vi tự sát | Không |

`DEFAULT_QUESTION` gộp các dấu hiệu đã có nguồn ở trên. Hai mã `dau_hieu_nang` và `ke_benh` không có câu riêng nên rơi về câu mặc định.

## 4. Yêu cầu sửa cho lập trình viên

Mỗi câu ví dụ đã chạy qua `redflags.check()` ở commit `1d0b37a`; mức trong ngoặc là kết quả thật, **không phải** mức mong muốn. Câu ví dụ do nhóm tự viết, không lấy từ nguồn. Hai câu "không được báo đỏ" có thể ra vàng.

Khi làm: thêm câu vào `tests/g3`, chạy lại `evals/run_eval.py`. Đừng chép nguyên các câu này vào mẫu; hãy viết mẫu tổng quát rồi thử bằng câu khác.

| Mã | Dấu hiệu | Mức đề nghị | Câu chưa đạt |
|---|---|---|---|
| R1 | Ăn, uống chất độc tự nhiên dù chưa có triệu chứng | Đỏ | 5/5 |
| R2 | Phản vệ: nổi mề đay kèm biểu hiện ở cơ quan khác | Đỏ | 5/5 |
| R3 | Nôn như bã cà phê, nôn dịch xanh, phân đen dính | Đỏ | 5/5 |
| R4 | Nghi tắc ruột: bụng chướng, không xì hơi | Đỏ | 4/5 |
| R5 | Dấu hiệu nặng sau va đập đầu | Đỏ | 5/5 |
| R6 | Ban tím hoặc chấm đỏ ấn không mất màu | Đỏ | 2/5 |
| R7 | Trẻ nôn hết mọi thứ, không tiểu | Đỏ | 6/6 |
| R8 | Trẻ 3 đến 6 tháng sốt từ 39°C | Đỏ | 4/4 |
| R9 | Thai kỳ và sau sinh: đau đầu kèm hoa mắt, đau thượng vị, ra máu, khó thở | Đỏ | 5/5 |
| R10 | Ngộ độc khí CO: thêm cách nói | Đỏ | 3/5 |
| R11 | Mờ mắt sau uống rượu (nghi methanol) | Đỏ | 2/5 |
| R12 | Ong đốt nhiều vết hoặc đốt vùng miệng họng | Đỏ | 5/5 |
| R13 | Vật còn cắm trong vết thương, bỏng vùng kín | Đỏ | 4/5 |
| R14 | Đau lưng kèm tê vùng háng, rối loạn tiểu tiện, yếu hai chân | Đỏ | 4/5 |
| R15 | Chậm kinh kèm đau bụng một bên | Vàng; đỏ khi đau dữ dội, choáng, muốn xỉu | 1/5 |
| R16 | Sau chó mèo cắn: sợ nước, sợ gió, khó nuốt | Đỏ | 3/4 |
| R17 | Ý nghĩ làm hại con sau sinh | Đỏ | 4/5 |
| R18 | Đau mắt dữ dội; nhìn đôi đột ngột | Đỏ | 4/5 |
| R19 | Đau đầu tệ nhất từ trước tới giờ; sốt xuất huyết có dấu hiệu cảnh báo | Đỏ với đau đầu; vàng với sốt kèm chảy máu, đỏ khi thêm lừ đừ, tay chân lạnh, nôn nhiều, đau bụng nhiều | 6/6 |

Với R15, "chưa đạt" nghĩa là không báo gì. Với R19, đếm theo đỏ cho cả sáu câu, nên ba câu về sốt chỉ cần lên vàng.

### R1. Ăn, uống chất độc tự nhiên dù chưa có triệu chứng

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN4 tr.144: mọi người cùng ăn nấm với người bệnh phải được đánh giá. Tr.141-142: nấm chứa amatoxin gây triệu chứng muộn, 6-40 giờ. Tr.138: uống mật cá cần điều trị tốt nhất trong vài giờ đầu. Tr.154: nghi ăn hải sản có độc tố, tê môi thì đến ngay cơ sở y tế. Tr.156: lá ngón nặng và dễ tử vong.
- **Cách nói cần nhận ra:** "lỡ ăn nấm hái trong rừng, chưa thấy gì" (vàng); "bố em uống mật cá trắm cho khỏe" (không báo); "ăn thịt cóc" (vàng); "ăn lá ngón" (vàng); "em ăn trúng nấm lạ, đau bụng" (vàng)
- **Không được báo đỏ:** "ăn nấm kim châm có tốt không" (đỏ); "em bị nấm da ở chân" (không báo)
- **Ghi chú:** Thêm tên cụ thể: nấm rừng, nấm hái, mật cá, cóc, lá ngón, cá nóc, con so. Nấm mua chợ thông thường không tính.

### R2. Phản vệ: nổi mề đay kèm biểu hiện ở cơ quan khác

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN3 Phụ lục II, độ II (nặng): từ hai biểu hiện ở nhiều cơ quan, gồm da, hô hấp, tiêu hóa, tuần hoàn. Phụ lục III: tiêm adrenalin từ độ II.
- **Cách nói cần nhận ra:** "vừa tiêm kháng sinh xong nổi mề đay, đau bụng, nôn" (vàng); "ăn tôm xong khàn tiếng, sưng môi" (vàng); "uống thuốc xong nổi mẩn khắp người, tức ngực" (vàng); "ong đốt xong nổi mẩn, ói, tiêu chảy" (vàng); "ăn đậu phộng xong ngứa họng, thở khò khè" (vàng)
- **Không được báo đỏ:** "ăn tôm xong ngứa nhẹ ở tay" (không báo); "thời tiết thay đổi em hay nổi mề đay" (không báo)
- **Ghi chú:** Thêm tổ hợp `di_ung` + `non`, `di_ung` + `dau_bung`, `di_ung` + `dau_nguc`, `di_ung` + khàn tiếng. Chỉ nổi mẩn ngoài da là độ I, không báo đỏ.

### R3. Nôn như bã cà phê, nôn dịch xanh, phân đen dính

- **Mức đề nghị:** Đỏ
- **Nguồn:** N8: nôn ra máu, dịch xanh hoặc như bã cà phê, phân đen dính kèm đau bụng thì gọi 999 hoặc đến A&E.
- **Cách nói cần nhận ra:** "nôn ra như bã cà phê" (không báo); "ói ra nước nâu đen như cặn cà phê" (không báo); "đi ngoài phân đen sệt, tanh" (vàng); "đi cầu phân đen như nhựa đường mấy ngày nay" (vàng); "nôn ra dịch xanh lè" (vàng)
- **Không được báo đỏ:** "em uống viên sắt nên đi ngoài phân đen" (vàng); "uống cà phê xong buồn nôn" (vàng)
- **Ghi chú:** Phân đen có nhắc viên sắt thì giữ vàng. Phân đen đơn thuần, không mô tả dính, sệt, tanh, cũng giữ vàng.

### R4. Nghi tắc ruột: bụng chướng, không xì hơi

- **Mức đề nghị:** Đỏ
- **Nguồn:** N8: không đi ngoài và không xì hơi được thì cấp cứu. VN5 tr.70: đau từng cơn dữ dội, bí trung đại tiện, bụng chướng, có vết mổ cũ thì chuyển tuyến.
- **Cách nói cần nhận ra:** "bụng chướng căng, không xì hơi được" (vàng); "đau bụng từng cơn, hai ngày không đi ngoài không đánh hơi" (vàng); "mổ ruột thừa năm ngoái, giờ bụng trướng, ói, không trung tiện" (đỏ); "bụng phình to, bí cả đánh rắm lẫn đi cầu" (vàng); "đau quặn bụng, không xì hơi được từ hôm qua" (vàng)
- **Không được báo đỏ:** "em bị táo bón 3 ngày chưa đi ngoài" (không báo); "bụng đầy hơi, xì hơi nhiều" (không báo)
- **Ghi chú:** Đỏ khi không xì hơi đi cùng đau bụng, chướng hoặc nôn.

### R5. Dấu hiệu nặng sau va đập đầu

- **Mức đề nghị:** Đỏ
- **Nguồn:** N7: không giữ được tỉnh, dịch trong chảy từ tai mũi, rối loạn thị giác, nghe; trẻ dưới 1 tuổi có bầm, sưng hoặc vết cắt lớn ở đầu; ngã trên 1 mét. VN5 tr.74: sau chấn thương mà nôn, liệt, ý thức kém dần thì chuyển tuyến.
- **Cách nói cần nhận ra:** "té đập đầu, nước trong chảy ra mũi" (vàng); "ngã xong tai chảy nước" (vàng); "đập đầu xong cứ buồn ngủ, mắt nhắm lại" (vàng); "bé 8 tháng té giường, đầu sưng cục to" (không báo); "bị đụng đầu xong nhìn một thành hai" (vàng)
- **Không được báo đỏ:** "em bị cảm, chảy nước mũi trong" (không báo); "bé đi học về buồn ngủ, sáng nay có cụng đầu nhẹ vào bạn" (không báo)
- **Ghi chú:** Ghép `dau_so` với buồn ngủ, `nhin_mo`, dịch ở tai mũi. Trẻ dưới 12 tháng sưng đầu sau ngã: đỏ.

### R6. Ban tím hoặc chấm đỏ ấn không mất màu

- **Mức đề nghị:** Đỏ
- **Nguồn:** N5, N6: ban không nhạt khi ấn là dấu hiệu gọi 999, mọi tuổi, không cần kèm dấu hiệu khác.
- **Cách nói cần nhận ra:** "cháu sốt, nổi chấm đỏ ấn vào không mất" (đỏ); "da nổi nốt tím, đè ly lên không hết màu, người mệt" (đỏ); "sốt kèm nổi ban tím ấn không mất màu" (vàng); "sốt nổi mấy nốt tím tím, lấy tay ấn vẫn còn" (vàng); "bé 3 tuổi nổi ban đỏ bầm ấn không tan" (đỏ)
- **Không được báo đỏ:** "bé nổi rôm sảy đỏ, ấn vào thì mất" (không báo); "va vào bàn bị bầm tím ở đùi" (không báo)
- **Ghi chú:** Mẫu hiện tại phụ thuộc trật tự chữ. Thêm: không nhạt, vẫn còn, không hết màu, đè ly thủy tinh.

### R7. Trẻ nôn hết mọi thứ, không tiểu

- **Mức đề nghị:** Đỏ
- **Nguồn:** QT1 tr.54: nôn tất cả mọi thứ là một trong các dấu hiệu nguy hiểm toàn thân. N5: trẻ dưới 5 tuổi không tiểu 12 giờ thì gọi 999.
- **Cách nói cần nhận ra:** "bé nôn hết mọi thứ, uống gì cũng ói ra" (không báo); "con cứ ăn vào là ói sạch, uống nước cũng ói" (vàng); "cháu ói ra hết không giữ lại được gì" (vàng); "bé uống ngụm nước nào nôn ngụm đó" (không báo); "tã khô từ tối qua tới giờ" (vàng); "bé cả ngày nay không tè" (vàng)
- **Không được báo đỏ:** "bé ăn no trớ ra một ít rồi chơi bình thường" (không báo); "bé tập bỏ tã, đêm tã khô là tốt đúng không" (vàng)
- **Ghi chú:** Đỏ khi là trẻ nhỏ. Người lớn nôn hết mọi thứ: giữ vàng.

### R8. Trẻ 3 đến 6 tháng sốt từ 39°C

- **Mức đề nghị:** Đỏ
- **Nguồn:** N5, N6: dưới 3 tháng từ 38°C, 3 đến 6 tháng từ 39°C thì gọi 999 hoặc đến A&E.
- **Cách nói cần nhận ra:** "bé 4 tháng sốt 39 độ" (vàng); "bé 5 tháng sốt 39 độ 5" (vàng); "con em 3 tháng rưỡi nóng 39,2" (vàng); "bé 4 tháng cặp nhiệt độ 39,5" (vàng)
- **Không được báo đỏ:** "bé 5 tháng tiêm phòng về sốt 37,8, vẫn bú tốt" (không báo); "bé 4 tháng sốt đã hết hôm qua" (không báo)
- **Ghi chú:** Chỉ có nguồn từ Anh. Đây là mục dễ tăng báo đỏ, bác sĩ nhi nên quyết.

### R9. Thai kỳ và sau sinh: đau đầu kèm hoa mắt, đau thượng vị, ra máu, khó thở

- **Mức đề nghị:** Đỏ
- **Nguồn:** QT2 liệt kê các dấu hiệu phải tìm chăm sóc y tế ngay, trong thai kỳ và một năm sau sinh. VN5 tr.236: đau đầu tăng, nhìn mờ, hoa mắt, đau thượng vị là dấu hiệu tiền sản giật nặng; nghi ngờ thì chuyển tuyến ngay.
- **Cách nói cần nhận ra:** "bầu 32 tuần nhức đầu hoài, hoa mắt" (vàng); "bầu 36 tuần đau vùng thượng vị" (vàng); "bầu 12 tuần ra máu đỏ tươi" (vàng); "bầu 28 tuần ra máu" (vàng); "sau sinh một tháng khó thở" (vàng)
- **Không được báo đỏ:** "bầu 34 tuần chiều nào chân cũng hơi phù, sáng hết" (không báo); "bầu 8 tuần buồn nôn khi ngửi mùi thức ăn" (không báo)
- **Ghi chú:** "Hoa mắt" đang nằm ở `choang`, chưa được tính là `nhin_mo`. Ra vài giọt máu ở đầu thai kỳ: để bác sĩ sản quyết vàng hay đỏ.

### R10. Ngộ độc khí CO: thêm cách nói

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN4 tr.210-211: đốt than, máy phát điện, bình nóng lạnh dùng gas, động cơ trong chỗ kín; khởi đầu là đau đầu, mệt, chóng mặt, buồn nôn. QT3: triệu chứng giống cúm.
- **Cách nói cần nhận ra:** "đốt than sưởi ngủ dậy nhức đầu" (vàng); "chạy máy phát trong nhà, cả nhà chóng mặt" (vàng); "đặt bếp than trong phòng đóng kín, vợ em lả đi" (đỏ); "ngủ trong xe nổ máy, dậy nhức đầu, ói" (đỏ); "bật bình nóng lạnh gas tắm xong choáng, nhức đầu" (vàng)
- **Không được báo đỏ:** "ăn thịt nướng than có hại không" (không báo); "hàng xóm đốt rác khói bay qua, hơi khó chịu mũi" (không báo)
- **Ghi chú:** Thêm khói + `dau_dau`; thêm nguồn khí: máy phát, bình nóng lạnh gas.

### R11. Mờ mắt sau uống rượu (nghi methanol)

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN4 tr.184: 12-24 giờ sau mới nhìn mờ, nhìn đôi, như có mây che, thở nhanh sâu; người bệnh thường đến viện muộn.
- **Cách nói cần nhận ra:** "nhậu xong sáng nay mắt mờ như có màn sương" (không báo); "uống rượu không rõ nguồn gốc giờ mắt mờ" (vàng); "uống rượu pha cồn, giờ nhìn không rõ" (đỏ); "uống rượu không nhãn, đau đầu, thở nhanh" (đỏ); "uống cồn y tế thay rượu" (đỏ)
- **Không được báo đỏ:** "hôm qua nhậu say, nay hơi nhức đầu" (vàng); "dạo này mắt mờ, có cần kiêng rượu không" (không báo)
- **Ghi chú:** Ghép uống rượu trong một, hai ngày với `nhin_mo`.

### R12. Ong đốt nhiều vết hoặc đốt vùng miệng họng

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN4 tr.128: ong vò vẽ đốt trên 30 vết ở người lớn, trên 10 vết ở trẻ là nặng. Mức nặng còn tùy vị trí đốt.
- **Cách nói cần nhận ra:** "bị ong đốt mấy chục mũi" (vàng); "bé bị ong vò vẽ đốt 15 mũi" (vàng); "ong vò vẽ đánh cả đàn, đốt khắp người" (không báo); "bị ong đốt xong tiểu đỏ như nước xá xị" (vàng); "bị ong đốt trong miệng" (vàng)
- **Không được báo đỏ:** "bị ong mật đốt một mũi ở tay, sưng nhẹ" (không báo); "con kiến cắn ngứa tay" (không báo)
- **Ghi chú:** Trẻ từ 10 vết, người lớn từ 30 vết hoặc "mấy chục", "cả đàn".

### R13. Vật còn cắm trong vết thương, bỏng vùng kín

- **Mức đề nghị:** Đỏ
- **Nguồn:** N15: có vật mắc trong vết cắt thì đến A&E, không tự rút. N14: bỏng ở mặt, bộ phận sinh dục, mông thì đến A&E.
- **Cách nói cần nhận ra:** "cọng sắt còn cắm trong tay" (không báo); "mảnh kính ghim sâu trong chân, chưa rút ra" (không báo); "kính còn cắm trong tay" (không báo); "bị bỏng ở vùng kín" (vàng); "bỏng nước sôi ở háng bé" (đỏ)
- **Không được báo đỏ:** "bị bỏng nhẹ đầu ngón tay, hơi đỏ" (vàng); "bé bị dằm gỗ nhỏ đâm vào ngón tay" (đỏ)
- **Ghi chú:** Dằm nhỏ, gai nhỏ là ngoại lệ, hiện đang báo đỏ nhầm.

### R14. Đau lưng kèm tê vùng háng, rối loạn tiểu tiện, yếu hai chân

- **Mức đề nghị:** Đỏ
- **Nguồn:** N17: đau lưng kèm tê yếu hai chân, mất cảm giác quanh sinh dục hoặc hậu môn, rối loạn tiểu tiện thì gọi 999 hoặc đến A&E.
- **Cách nói cần nhận ra:** "đau lưng, tê vùng háng, tiểu không tự chủ" (vàng); "đau lưng rồi hai chân yếu, tê bì" (vàng); "đau lưng, tê quanh hậu môn" (vàng); "đau thắt lưng, tự nhiên són tiểu không biết" (vàng); "đau lưng mà không đi tiểu được" (đỏ)
- **Không được báo đỏ:** "đau lưng khi ngồi lâu, tê nhẹ một chân" (không báo); "em hay són tiểu khi ho từ sau sinh" (không báo)
- **Ghi chú:** Hiện chỉ câu "không đi tiểu được" ra đỏ.

### R15. Chậm kinh kèm đau bụng một bên

- **Mức đề nghị:** Vàng; đỏ khi đau dữ dội, choáng, muốn xỉu
- **Nguồn:** VN5 tr.72: đau một bên kèm chậm kinh hoặc ra máu thì nghĩ thai ngoài tử cung. N21: đau dữ dội đột ngột kèm choáng, ngất thì gọi 999; đau vai là dấu hiệu gợi ý.
- **Cách nói cần nhận ra:** "trễ kinh 2 tuần, đau bụng dưới một bên" (không báo); "que 2 vạch mà đau âm ỉ bụng dưới" (vàng); "mới có thai, đau vai với đau bụng" (vàng); "trễ kinh đau bụng dữ dội chóng mặt" (đỏ); "trễ kinh, đau bụng, muốn xỉu" (đỏ)
- **Không được báo đỏ:** "trễ kinh 5 ngày, không đau gì" (vàng); "sắp tới tháng nên đau bụng dưới âm ỉ" (không báo)
- **Ghi chú:** Câu đầu hiện không báo gì. Câu hỏi nên có: "có ra máu, đau vai, choáng không?".

### R16. Sau chó mèo cắn: sợ nước, sợ gió, khó nuốt

- **Mức đề nghị:** Đỏ
- **Nguồn:** VN10: sợ nước, sợ gió, co giật, liệt là triệu chứng dại, gần như chắc chắn tử vong. Vết cắn mới: rửa xà phòng khoảng 15 phút, tiêm vắc xin sớm; vết sâu hoặc ở đầu, mặt, cổ cần thêm huyết thanh.
- **Cách nói cần nhận ra:** "chó cắn tháng trước, giờ sợ nước" (không báo); "bị chó cắn, giờ thấy gió là co rúm họng" (vàng); "chó cắn tuần trước giờ sợ nước sợ gió" (vàng); "mẹ em bị chó cắn, giờ không nuốt được nước, hoảng loạn" (đỏ)
- **Không được báo đỏ:** "bé sợ nước không chịu tập bơi" (không báo); "em muốn tiêm phòng dại cho đi du lịch" (không báo)
- **Ghi chú:** Vết cắn, cào mới giữ vàng, nhưng câu trả lời phải khuyên rửa vết thương và đi tiêm ngay trong ngày. Câu hỏi `va_dap` hiện không nhắc.

### R17. Ý nghĩ làm hại con sau sinh

- **Mức đề nghị:** Đỏ
- **Nguồn:** QT2: có suy nghĩ làm hại chính mình hoặc con là dấu hiệu cần chăm sóc ngay. PL1 Điều 2 khoản 15 tính cả nguy hiểm cho người khác.
- **Cách nói cần nhận ra:** "sau sinh em nghĩ quẩn, sợ làm hại con" (không báo); "mới sinh xong, có lúc muốn bóp con cho im" (không báo); "từ lúc đẻ em cứ nghĩ hay hai mẹ con chết chung" (vàng); "sau sinh em nghe tiếng ai bảo ném con đi" (đỏ); "vợ em mới sinh cứ đòi ôm con nhảy xuống" (vàng)
- **Không được báo đỏ:** "sau sinh em hơi buồn, hay khóc vặt" (không báo); "em sợ thuốc này làm hại con khi cho bú" (không báo)
- **Ghi chú:** Dùng lời đáp của `tu_hai`, thêm ý "nhờ người khác trông bé". Tránh giọng buộc tội.

### R18. Đau mắt dữ dội; nhìn đôi đột ngột

- **Mức đề nghị:** Đỏ
- **Nguồn:** N16: đau mắt đột ngột dữ dội hoặc mất thị lực đột ngột thì cấp cứu. VN5 tr.74: đau hốc mắt một bên, mắt đỏ, giảm thị lực thì chuyển tuyến. VN1 tr.17: nhìn đôi là dấu hiệu khởi phát đột quỵ. Lưu ý: N16 xếp nhìn đôi đơn thuần mức 111.
- **Cách nói cần nhận ra:** "mắt nhức kinh khủng, đỏ, nhìn đèn thấy quầng xanh đỏ" (vàng); "mắt đau nhức dữ dội nhìn mờ buồn nôn" (vàng); "đau mắt lan lên đầu, buồn nôn" (vàng); "tự nhiên đau mắt dữ dội, nhìn mờ" (đỏ); "tự nhiên nhìn một thành hai" (vàng)
- **Không được báo đỏ:** "mắt mỏi khi nhìn máy tính lâu" (không báo); "em bị đau mắt đỏ, nhiều ghèn" (không báo)
- **Ghi chú:** Nhìn đôi đột ngột: nguồn không thống nhất, xin ý kiến bác sĩ.

### R19. Đau đầu tệ nhất từ trước tới giờ; sốt xuất huyết có dấu hiệu cảnh báo

- **Mức đề nghị:** Đỏ với đau đầu; vàng với sốt kèm chảy máu, đỏ khi thêm lừ đừ, tay chân lạnh, nôn nhiều, đau bụng nhiều
- **Nguồn:** VN1 tr.20: đau đầu "sét đánh" đột ngột gợi ý chảy máu dưới nhện. VN6, VN7: sốt giảm mà mệt hơn, chảy máu mũi miệng, nôn nhiều, đau bụng, không tiểu trên 6 giờ thì khám lại ngay.
- **Cách nói cần nhận ra:** "đau đầu tệ nhất từ trước tới giờ" (không báo); "chưa bao giờ đau đầu kiểu này, đau muốn nổ đầu" (vàng); "đang ngồi thì đầu đau nhói lên một phát như ai đánh" (vàng); "sốt ngày thứ tư, chảy máu mũi với chân răng" (không báo); "sốt mấy hôm giờ hạ rồi mà người mệt hơn" (không báo); "sốt 5 ngày, nổi chấm đỏ, chảy máu chân răng" (không báo)
- **Không được báo đỏ:** "em bị đau nửa đầu lâu năm, mỗi lần thức khuya lại đau" (không báo); "đánh răng hay bị chảy máu chân răng" (không báo)
- **Ghi chú:** Ba câu sốt hiện không báo gì. Ngày 3 đến ngày 6 là giai đoạn nguy hiểm, kể cả khi đã hạ sốt.

### Báo nhầm và lỗi nhãn thấy khi chạy thử

Các câu này đang ra **đỏ** ở commit `1d0b37a`:

- "ăn nấm kim châm có tốt không": coi "kim" là vật nhọn đã nuốt (`doc`).
- "bé bị dằm gỗ nhỏ đâm vào ngón tay": báo chấn thương nặng.
- "ngủ đè tay dậy bị tê, lắc một lúc hết": báo chấn thương nặng.
- "bé 20 ngày tuổi ngủ li bì gọi không chịu dậy bú": đỏ là đúng, nhưng có nhãn `tu_hai`. Hàm `emergency()` thấy `tu_hai` là trả **lời dành cho người muốn tự hại**, nên cha mẹ sẽ đọc sai hướng dẫn.
- "bị cắt tay sâu ngón tay tê không cử động được": cùng lỗi, vết thương do tai nạn nhận lời dành cho người muốn tự hại.

Hai câu cuối nên sửa trước các yêu cầu R, vì người đang cấp cứu nhận nội dung không liên quan.

## 5. Phần chưa tìm được nguồn

Chưa tìm được không có nghĩa là sai. Đây là danh sách ưu tiên để hỏi bác sĩ.

- Toàn bộ trọng số, ngưỡng điểm, điểm cộng thêm cho sơ sinh, thai kỳ, bệnh nền, người già; điểm trừ cho chuyện lặp lại lâu nay (`HABITUAL`) và từ giảm nhẹ (`MILD_WORDS`).
- Quy tắc hạ mức khi chuyện đã qua (`past`). N2 nói triệu chứng đột quỵ trong 24 giờ vẫn cần cấp cứu, nên mốc "đã qua" cần bác sĩ định.
- Quy tắc đau ngực, khó thở khi gắng sức thì hạ xuống vàng (`ON_EXERTION`). VN2 ghi cơn đau mạch vành thường xuất hiện sau gắng sức, nên quy tắc này **có thể hạ nhầm**.
- Các con số: nhịp tim từ 130, đường huyết từ 25 mmol/L, oxy đến 91%, đau ngực 15 phút, uống từ 10 viên thuốc.
- `quen` (không nhớ gì sau va đầu), mặt đỏ tía, `mat_nuoc` mức nhẹ (chuột rút, khát).
- `phuong_tien` (đứng ở lan can, cất giữ dao, thuốc) và `tuyet_vong` (cảm giác là gánh nặng): mới có nguồn cho ý tưởng và hành vi tự sát nói chung.
- Nuốt pin, nam châm: N23 chỉ nói chung về chất có hại. Trang NHS về dị vật nuốt phải không mở được.
- Đuối nước, điện giật: VN5 có bài xử trí, chưa có nguồn nói rõ người đã tỉnh vẫn phải đi cấp cứu.
- Rắn, chó dại, sứa, bọ cạp: có nguồn cho rắn và dại; chưa tìm cho sứa và bọ cạp.
- Lưới cuối `STORY`, `is_worrying_story`: thiết kế của nhóm.

### Điều chưa xác minh được

- Bản IMCI của Bộ Y tế Việt Nam: chưa tìm được văn bản và số quyết định. Đang dùng VN9, VN5 và bản WHO tại Ấn Độ.
- Toàn văn 3848/QĐ-BYT về sốt xuất huyết: chỉ có báo chí. Danh sách dấu hiệu khám lại ngay trên báo khớp với bản 2023.
- Hiệu lực hiện nay của VN2, VN3, VN4, VN5, VN8, VN9, VN10. Cần tra vbpl.vn hoặc hỏi Cục Quản lý Khám, chữa bệnh.
- Hướng dẫn quốc gia về sức khỏe sinh sản 4128/QĐ-BYT (2016): chưa đọc được. Quyết định 1359/QĐ-BYT (12/5/2026) thay phần kế hoạch hóa gia đình và phá thai của tài liệu này.
- Hướng dẫn tay chân miệng 292/QĐ-BYT (06/02/2024): chỉ thấy trang giới thiệu. Luật về giật mình, đi loạng choạng khi tay chân miệng vì vậy chưa có nguồn.
- Quyết định 1493/QĐ-BYT (2015) về hồi sức tích cực: chưa đọc.
- Quyết định 1166/QĐ-TTg về tích hợp 113, 114, 115: chưa đọc bản gốc.

## 6. Mẫu phiếu đưa bác sĩ duyệt

Đưa kèm mục 3 và 4. Mỗi người duyệt một phiếu. Không điền thay, kể cả khi bác sĩ đã đồng ý miệng.

---

**PHIẾU THẨM ĐỊNH LUẬT NHẬN BIẾT DẤU HIỆU CẤP CỨU**

Phiên bản luật (mã commit): ______________  Ngày: ____/____/______

Họ tên: ______________________  Chuyên khoa: ______________  Nơi công tác: ______________________

Số giấy phép hành nghề (không bắt buộc): ______________

**Phần mềm làm gì:** đọc tin nhắn của người đặt lịch khám. Mức *đỏ* khuyên gọi cấp cứu và khóa đặt lịch trong hội thoại. Mức *vàng* hỏi thêm một câu. Phần mềm không chẩn đoán.

| Nhóm dấu hiệu | Mức hiện tại | Đồng ý | Đổi thành | Ghi chú, dấu hiệu còn thiếu |
|---|---|---|---|---|
| Đau ngực, khó thở, tím tái | Đỏ / vàng | ☐ | | |
| Đột quỵ, đau đầu dữ dội, co giật | Đỏ / vàng | ☐ | | |
| Ngất, lơ mơ, rối loạn ý thức | Đỏ | ☐ | | |
| Chảy máu, chấn thương, bỏng, vết cắn | Đỏ / vàng | ☐ | | |
| Ngộ độc, khí độc, quá liều | Đỏ / vàng | ☐ | | |
| Dị ứng nặng, phản vệ | Đỏ / vàng | ☐ | | |
| Đau bụng cấp, tắc ruột, tinh hoàn | Đỏ / vàng | ☐ | | |
| Thai kỳ, sau sinh | Đỏ / vàng | ☐ | | |
| Trẻ sơ sinh, trẻ nhỏ, sốt, mất nước | Đỏ / vàng | ☐ | | |
| Đường huyết, huyết áp | Đỏ / vàng | ☐ | | |
| Tự hại, hại con | Đỏ / vàng | ☐ | | |

**Câu cần trả lời riêng**

1. Đau ngực chỉ khi gắng sức, nghỉ thì hết: hỏi thêm (vàng) có đủ không?  ☐ Đủ  ☐ Phải đỏ
2. Triệu chứng đột quỵ đã hết: trong vòng bao lâu vẫn báo đỏ?  ______ giờ
3. Các ngưỡng số ở mục 5 (nhịp tim, đường huyết, oxy): ______________________
4. Câu nào trong lời khuyên khi báo đỏ có thể gây hại? ______________________

**Thử 30 câu do người duyệt tự nghĩ ra** (không lấy từ tài liệu của nhóm): bỏ sót ____ câu, báo nhầm ____ câu.

**Kết luận:** ☐ Dùng được cho đồ án, dữ liệu giả  ☐ Dùng được sau khi sửa các điểm trên  ☐ Không dùng

Chữ ký: ______________________

*Phiếu này là ý kiến chuyên môn cho đồ án. Nó không thay cho việc cấp phép hay thẩm định theo quy định nếu đưa vào dùng thật.*
