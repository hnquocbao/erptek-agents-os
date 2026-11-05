---
id: hep-quy-trinh-tiep-nhan-don
title: "Quy trình — Tiếp nhận đơn hàng Etsy"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3735803
lang: vi
bin: OPS-02
---

# Quy trình tiếp nhận đơn hàng Etsy (cho Chủ shop)

**Phiên bản:** 1.1 · **Ngày:** 2026-07-05 · **Ngôn ngữ:** Tiếng Việt

> Tài liệu này mô tả cách đơn hàng Etsy chạy từ lúc khách bấm mua đến lúc đơn vào hệ thống quản lý. Dùng cho Chủ shop và đội BA.

## Hai con đường vào hệ thống

1. **API (đường mới)**: hệ thống đọc đơn trực tiếp từ Etsy 5 phút một lần.
2. **Email (đường cũ, dự phòng)**: Etsy gửi email báo đơn vào hộp thư, hệ thống đọc email và tạo đơn.

Mỗi shop chỉ dùng **một** đường tại một thời điểm; cấu hình quyết định đường nào đang hoạt động. Hôm nay shop JaHandmadeArt đã chuyển sang API; các shop khác vẫn dùng email cho đến khi BA xác nhận chuyển.

## Đường API

- Mỗi 5 phút: hệ thống gọi Etsy để lấy các đơn mới và cập nhật đơn cũ.
- Lần đầu lấy hết các đơn chưa có; lần sau chỉ lấy các đơn có thay đổi.
- Mỗi đơn được lưu thành một đơn hàng với đầy đủ thông tin khách, sản phẩm, địa chỉ giao, ghi chú.
- Nếu khách sửa địa chỉ giao trên Etsy, đơn trong hệ thống tự động cập nhật.
- Khi Etsy báo lỗi "scope/permission", token có thể đã hết hạn: BA bấm "Authorize Etsy" trên form shop để cấp lại quyền.
- Khi đơn không xuất hiện: mở form shop, bấm "Test Connection" để kiểm tra kết nối.

## Đường Email

- Mỗi 10 phút đọc các email mới trong hộp thư Gmail đã cấu hình.
- Phát hiện email báo đơn (chủ đề có "New order from your Etsy shop"), bóc tách khách hàng, sản phẩm, địa chỉ, ghi chú cá nhân hoá, tạo một đơn hàng mỗi email.
- Hạn chế: email có thể đến trễ; một số định dạng đặc biệt không bóc tách được và rơi vào hộp "Etsy Email Log — chưa xử lý"; không bắt được thay đổi đơn sau khi tạo.

## Sau khi đơn vào hệ thống

Đơn xuất hiện trong **Dashboard Vận hành** với mã đơn nội bộ (S00001…), mã đơn Etsy ("Receipt ID"), tên shop nguồn, khách hàng, địa chỉ giao, danh sách sản phẩm, cá nhân hoá, tổng tiền, và trạng thái pipeline VN (`pending_file` → `in_production` → `packed` → `shipped` → `done`, cùng `reprint`).

### Quyết định đầu tiên: in nội bộ hay dropship?

- Sản phẩm có **mã Gearment** đi đường **Dropship**: BA xác nhận giá Gearment, hệ thống gửi đơn sang Gearment, Gearment in, đóng gói và giao tận khách.
- Sản phẩm **không có** mã Gearment đi đường **MTO (Make-to-Order)** in nội bộ: hệ thống tạo phiếu sản xuất và chuyển sang đội thiết kế và đội in.

## Câu hỏi thường gặp

**Tôi muốn xem đơn nào đến trong 24 giờ qua.** Mở Dashboard Vận hành, lọc "Ngày đặt" trong 24 giờ. Cũng có thể lọc theo shop, pipeline, nhân viên BA phụ trách.

**Đơn Etsy có ghi chú khách hàng đặc biệt (chữ khắc, ảnh đính kèm), chỗ nào xem?** Mở chi tiết đơn, cuộn xuống dòng sản phẩm, cột "Cá nhân hoá" có toàn bộ chữ và link ảnh thiết kế.

**Khách yêu cầu đổi địa chỉ giao sau khi đặt, sao xử lý?** Bấm nút **"Yêu cầu đổi địa chỉ"** trên form đơn, mô tả thay đổi, hệ thống tạo "Yêu cầu thay đổi địa chỉ", BA Lead duyệt thì địa chỉ mới được áp dụng. Trước khi duyệt, các trường địa chỉ bị khoá.

**Đơn báo "lỗi đồng bộ", làm gì?** Mở form đơn, tab "Etsy", xem "Lỗi đồng bộ gần nhất". Lỗi token / kết nối thì BA chạy lại Authorize. Lỗi dữ liệu thì mở "Etsy API Log", có thể cần kỹ thuật can thiệp.

## Liên hệ

- Đơn không xuất hiện trong hệ thống: Đội Kỹ thuật (kiểm tra Cron + Etsy API Log).
- Đơn có nhưng thiếu thông tin: BA Lead.
- Etsy báo "scope/permission": Chủ shop + Đội Kỹ thuật.
