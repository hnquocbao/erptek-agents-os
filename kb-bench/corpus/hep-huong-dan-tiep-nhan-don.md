---
id: hep-huong-dan-tiep-nhan-don
title: "Hướng dẫn sử dụng — Tiếp nhận đơn hàng Etsy"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3833973
lang: vi
bin: TRN-03
---

# Hướng dẫn sử dụng — Tiếp nhận đơn hàng Etsy

**Phiên bản:** 2.0 · **Ngày:** 2026-07-05 · **Đối tượng:** Chủ shop, BA Lead, BA User, Đội Kỹ thuật · **Hệ thống:** Odoo 19, module `etsy_integration`

> Hướng dẫn từng bước về cách đơn hàng Etsy được đưa vào hệ thống và cách BA xử lý ban đầu. Bao gồm hai đường: API (mới) và Email (cũ, dự phòng).

Menu chính "Etsy" được sắp xếp lại thành **"Vận hành"** với 6 phần: Công việc hằng ngày, Bán & Đăng bán, Giao hàng, Hậu mãi, Giám sát, Cấu hình.

## Vai trò và quyền

BA User xem và sửa đơn (giới hạn), không Authorize Etsy, không cấu hình shop. BA Lead và Admin có đủ quyền Authorize Etsy và cấu hình shop.

## Cấu hình shop Etsy lần đầu

Admin/BA Lead làm một lần cho mỗi shop. Mở **Vận hành → Cấu hình → Cửa hàng Etsy**, bấm **Tạo mới**, điền tên shop, Etsy API Shop ID, nguồn đơn đang hoạt động (`api` hoặc `email`), Default Taxonomy ID, Default Shipping Profile ID, Default Return Policy ID, rồi bấm Lưu.

## Đường API — Authorize Etsy

1. Mở form shop, bấm nút **"Authorize Etsy"**.
2. Trình duyệt mở trang đăng nhập Etsy, đăng nhập tài khoản Etsy của shop.
3. Etsy hỏi cấp quyền, bấm **"Allow Access"**.
4. Etsy chuyển hướng về Odoo, hệ thống lưu access token và refresh token.
5. Bấm **"Test Connection"** để kiểm tra: thông báo "Kết nối thành công" là OK. Lỗi scope/permission thì Authorize lại; timeout thì kiểm tra mạng và Etsy status page.

Cron tự đồng bộ đơn chạy **mỗi 5 phút**. Nhật ký API xem ở **Vận hành → Giám sát → Nhật ký API Etsy**.

## Đường Email — kết nối Gmail

Admin làm một lần: **Vận hành → Cấu hình → Gmail Settings → "Authorize Gmail"**, đăng nhập Gmail nhận email Etsy, cấp quyền đọc thư. Cron đọc email **mỗi 10 phút**, tìm email chủ đề "New order from your Etsy shop". Nhật ký email ở **Vận hành → Giám sát → Nhật ký Email** với trạng thái `success`, `skipped`, `failed`. Khi `failed`, BA xem email gốc, báo Đội Kỹ thuật cập nhật parser, rồi bấm **"Retry Parse"**.

## Xem đơn hàng vừa vào

**Operations Dashboard** là dashboard chính dùng hàng ngày; mỗi dòng là một dòng sản phẩm trong đơn. Các cột: DATE, SHOP, ORDER_ID (Receipt ID), SHIPPING_NAME, TRANSACTION_ID, PERSONALISATION, SKU, QUANTITY, Label Status, BA Pic, PD Pic. Lọc đơn mới trong 24 giờ: Filter → DATE = Trong 24 giờ qua, hoặc saved filter "Đơn mới hôm nay". Form đơn có các tab Order Lines, Other Info, Etsy, Design Files, Pipeline và Chatter.

## BA xử lý đơn ban đầu

1. Kiểm tra đơn: khách, địa chỉ, sản phẩm, cá nhân hoá, giá.
2. Quyết định tuyến: dòng có Mã SKU Gearment đi Dropship, không có đi MTO.
3. Gán BA phụ trách (BA Pic) và PD (PD Pic).
4. Đặt nhãn Label Status (16 giá trị: US-od, VN-Tattoo, Chờ duyệt…).
5. Yêu cầu đổi địa chỉ nếu cần.

**Đơn bị giữ vì "Etsy Unresolved Item":** nếu đơn có mã SKU mà hệ thống không tìm thấy sản phẩm, dòng đó hiển thị sản phẩm giữ chỗ và đơn tự chuyển sang **Chặn sản xuất** kèm lý do. Hệ thống không tự tạo sản phẩm mới nữa. BA đọc Lý do chặn, tìm hoặc tạo đúng sản phẩm-biến thể, điền SKU vào Internal Reference, sửa dòng đơn, rồi bỏ tick **Chặn sản xuất**.

## Khắc phục sự cố

**Đơn không xuất hiện trong 5-10 phút (API):** bấm Test Connection, xem Nhật ký API Etsy có lỗi `401 Unauthorized` thì Authorize lại, kiểm tra Etsy Status Page, báo Đội Kỹ thuật nếu mọi thứ OK. **(Email):** kiểm tra Email Log và hộp Gmail; nếu có thư trong Gmail mà không vào Odoo, báo Đội Kỹ thuật vì cron Gmail có thể đã dừng.

**Etsy báo lỗi "scope/permission":** token hết hạn hoặc Etsy đã cập nhật scope; BA Lead bấm "Authorize Etsy" để cấp lại quyền.

## Câu hỏi thường gặp

**Một shop dùng được cả hai đường API và Email cùng lúc không?** Không, mỗi shop chỉ chọn một (trường `active_source`) để tránh tạo đơn trùng.

**Chuyển shop từ Email sang API thế nào?** Admin/BA Lead vào cấu hình Cửa hàng Etsy, đổi `active_source` từ `email` sang `api`, bấm Authorize Etsy và Test Connection.

**Khách yêu cầu xoá đơn, BA xoá được không?** Không xoá. Chuyển trạng thái pipeline sang "Hủy" và ghi lý do trong chatter, vì cần audit.

**Đơn Etsy có "Gift Message" (lời nhắn quà), hệ thống có lưu không?** Có, hiển thị trong Operations Dashboard cột GIFT_MESSAGE.

## Báo lỗi cho ai

Đơn không xuất hiện: Đội Kỹ thuật (kèm Receipt ID). Token Etsy hết hạn: BA Lead bấm Authorize lại. Cấu hình shop thiếu: Admin. Cron không chạy: Đội Kỹ thuật.
