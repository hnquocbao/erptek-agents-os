---
id: hep-quy-trinh-tao-san-pham
title: "Quy trình — Tạo sản phẩm mới"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3833933
lang: vi
bin: OPS-02
---

# Quy trình tạo sản phẩm mới (cho Chủ shop)

**Phiên bản:** 1.3 · **Ngày:** 2026-07-05 · **Ngôn ngữ:** Tiếng Việt

> Tài liệu này hướng dẫn cách thêm sản phẩm mới vào hệ thống. Dùng cho Chủ shop và nhân viên BA. Không có thuật ngữ kỹ thuật.

> **Cập nhật v1.2 (2026-05-28):** Đổi cách tạo sản phẩm — dùng **form Sản phẩm chuẩn** thay cho các Wizard riêng. Mã SKU **tự sinh** từ Danh mục + Biến thể (BA không phải gõ tay đúng format nữa). Bổ sung mô tả 7 nhóm thông tin mới khi đăng Etsy (Tags, Cá nhân hoá, Vật liệu, Ảnh phụ, Override Etsy theo sản phẩm, Cân nặng & Kích thước, Thuộc tính biến thể).

## Tổng quan

Sản phẩm trong hệ thống là "bản gốc duy nhất". Sau khi tạo, nó tự động sẵn sàng để đăng bán trên các kênh (Etsy, sau này là Amazon, Website…). Mỗi sản phẩm chỉ tồn tại **một** lần trong hệ thống; các kênh chỉ là "nơi xuất hiện" chứ không phải nơi lưu sản phẩm.

Mở menu **Sản phẩm** → bấm **Tạo mới**. Form hiển thị các trường: tên sản phẩm, danh mục, biến thể, giá bán và kênh áp dụng. Có **một** cách tạo sản phẩm bằng tay (đã hoạt động): form Sản phẩm chuẩn. Và một cách tự động (sắp ra mắt): đồng bộ từ file Excel — BA đặt file Excel danh mục vào Google Drive, hệ thống tự nhập hàng đêm.

Trước đây hệ thống có 2 Wizard riêng (Wizard cũ + SKU Builder 4 bước). Từ phiên bản này, form Sản phẩm chuẩn đã đủ, Wizard đã được ẩn khỏi menu.

## Cách 1: Form Sản phẩm chuẩn

### Các bước

1. Mở **Sản phẩm** → bấm **Tạo mới**.
2. Điền các ô: **Tên sản phẩm** (ví dụ "Custom Coffee Mug 11oz", tiếng Anh, hiển thị trên Etsy); **Danh mục sản phẩm** (Mug / Apron / Doormat …); **Biến thể** (Chất liệu, Kích thước, Màu sắc); **Giá bán (USD)** phải lớn hơn 0; **Các kênh áp dụng** chọn ít nhất một kênh (mặc định Etsy).
3. Ô **Mã SKU** tự điền sau khi BA chọn Danh mục + Biến thể. Ví dụ: Mug + Ceramic + Chrome + 11 oz cho `MUG-CR-F11`; Apron + Textile + Medium cho `APR-TX-AM`. BA xem lại, hoặc gõ tay sửa nếu muốn giữ mã legacy.
4. (Tùy chọn) Điền **Mã SKU Gearment** nếu sản phẩm sẽ giao qua Gearment, hệ thống tự bật chế độ Dropship.
5. (Tùy chọn) Điền các thông tin bổ sung.
6. Nhấn **Lưu**.

### Hệ thống làm gì sau khi bấm Lưu

- Tự kiểm tra Mã SKU theo quy chuẩn.
- Lưu sản phẩm vào kho dữ liệu chung.
- Tạo "trạng thái kênh" cho từng kênh đã chọn, bắt đầu ở trạng thái "Nháp".
- Hiển thị ngay form sản phẩm vừa tạo, sẵn sàng để đăng lên Etsy.

## Thông tin bổ sung khi đăng Etsy

Có **7 nhóm thông tin**: (1) Tags, tối đa 13 tag, mỗi tag tối đa 20 ký tự; (2) Cá nhân hoá, cho phép khách yêu cầu khắc/in tên, tối đa 256 ký tự mặc định; (3) Vật liệu, tự suy ra từ thuộc tính Chất liệu; (4) Ảnh phụ, tối đa 10 ảnh gửi lên Etsy; (5) Override Etsy theo sản phẩm; (6) Cân nặng & Kích thước; (7) Thuộc tính biến thể.

## Kiểm tra Mã SKU

Định dạng chuẩn `<Family>-<Material>-<Size>[-<Variant>]`. **Chế độ mềm** (mặc định): mã không đúng format vẫn được lưu, chỉ cảnh báo. **Chế độ chặt**: mã không đúng format bị từ chối ngay. Đổi chế độ trong Cấu hình hệ thống (Admin); mỗi BA không tự đổi được. Sản phẩm cũ (mã legacy) không bị validator chặn.

## SKU — câu chuyện hai mã

Hệ thống dùng hai bộ mã song song: **mã cũ (legacy)** vẫn giữ trong "Lưu trữ SKU cũ", và **mã chuẩn** tự sinh. Nếu BA muốn giữ mã cũ cho sản phẩm đã đăng trên Etsy, bấm **"Keep Legacy"** trên trang SKU Drift. Nếu BA chấp nhận mã chuẩn, hệ thống tự cập nhật lên Etsy; nếu Etsy báo lỗi thì rollback và ghi lỗi vào nhật ký.

## Câu hỏi thường gặp

**Trước đây có Wizard cũ và SKU Builder, sao bây giờ không thấy nữa?** Form Sản phẩm chuẩn đã đủ vì hệ thống tự sinh Mã SKU, nên Wizard cũ đã được ẩn khỏi menu để tránh nhầm lẫn.

**Tôi muốn xem sản phẩm nào chưa khớp mã chuẩn.** Mở **Sản phẩm → SKU Drift**, bấm vào mỗi dòng để chọn giữ-cũ hoặc chấp-nhận-mới.

**Tôi cần đăng cùng một sản phẩm trên Etsy lẫn Amazon.** Hôm nay chỉ Etsy hoạt động. Khi Amazon ra mắt, BA chỉ cần bật "Amazon" trong kênh áp dụng.

**Tôi đặt mã Gearment xong nhưng vẫn muốn tự sản xuất.** Xoá ô "Mã SKU Gearment" trong form sản phẩm, hệ thống tự tắt chế độ Dropship.

**Sản phẩm bị lỗi khi đăng, làm sao biết?** Mở form sản phẩm, trang "Channels", cột "Lỗi đồng bộ gần nhất". Nút "Publish to Etsy" sẽ đổi tên thành "Resume Publish" và tiếp tục từ bước bị lỗi.

**Tôi điền tags / personalization / weight nhưng Etsy listing không thấy.** Kiểm tra đã bấm Lưu chưa và đã chạy "Publish to Etsy" hoặc "Resume Publish" chưa. Etsy listing chỉ cập nhật khi BA bấm publish.

## Liên hệ

- Vấn đề chức năng: BA Lead. Mã SKU bị nghi sai: BA Manager. Lỗi kỹ thuật / Etsy báo lỗi: Đội Kỹ thuật. Đổi chế độ validator: Admin.
