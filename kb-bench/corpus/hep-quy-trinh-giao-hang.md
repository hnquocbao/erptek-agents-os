---
id: hep-quy-trinh-giao-hang
title: "Quy trình — Giao hàng (MTO + Dropship)"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3735823
lang: vi
bin: OPS-02
---

# Quy trình giao hàng — In nội bộ (MTO) & Dropship Gearment

**Phiên bản:** 1.1 · **Ngày:** 2026-07-05 · **Ngôn ngữ:** Tiếng Việt

> Tài liệu mô tả cách một đơn Etsy đi từ khi vào hệ thống đến khi khách nhận hàng. Hai đường: **MTO** (in nội bộ, đội xưởng thực hiện) và **Dropship** (Gearment thực hiện).

## Hệ quyết định MTO hay Dropship

Từng dòng sản phẩm được tự động phân tuyến: có **mã SKU Gearment** thì đi **Dropship Gearment**; không có thì đi **MTO in nội bộ**. Một đơn có thể chứa cả hai loại, hệ thống xử lý từng dòng riêng.

## Đường MTO (in nội bộ)

Các bước nghiệp vụ: 1 Mới nhận, 2 BA kiểm tra, 3 Thiết kế, 4 Chờ duyệt thiết kế, 5 Đã duyệt, 6 Sản xuất, 7 QC, 8 Đóng gói, 9 Chờ nhãn vận chuyển (USPS / UniUni / YunExpress), 10 Đã in nhãn, 11 Giao bưu vận, 12 Đang vận chuyển, 13 Đã giao, 14 Có vấn đề, 15 Hoàn trả, 16 In lại, 17 Hoàn tất.

Trạng thái pipeline hệ thống (VN) thực tế được seed gọn hơn: `pending_file` (chờ file thiết kế) → `in_production` → `packed` → `shipped` → `done`, cùng `reprint`.

### Các đội tham gia

BA Lead / BA User kiểm tra đơn và chốt thiết kế; Marketing upload file thiết kế; PD chuyển file thiết kế thành file in chuẩn; Sản xuất in / khắc; QC + Đóng gói; Shipping in nhãn và gửi bưu vận.

### File thiết kế

- Upload qua **Design Files** trên form đơn, mỗi dòng sản phẩm có thể có nhiều file (mặt trước, mặt sau, ảnh tham chiếu).
- File chính lưu trên **Google Drive**; hệ thống lưu link + preview.
- Giới hạn upload trực tiếp: **10 MB**; file lớn hơn thì để trên GDrive và dán link.
- File bị từ chối thì BA và Marketing được thông báo qua chatter.

### Phiếu Design và "Design Ready"

Khi xác nhận đơn bán, hệ thống tự tạo một **Phiếu Design** riêng. Đội sản xuất bấm **Duyệt** khi file đạt. Sau khi duyệt, đơn sản xuất hiện huy hiệu xanh **"Design Ready"**; trước khi duyệt báo vàng "chờ duyệt thiết kế". Đây chỉ là chỉ báo, không chặn xưởng bắt đầu sản xuất.

### Tự động chuyển trạng thái

- Đơn sản xuất được xác nhận thì đơn bán tự sang bước "CHỜ FILE".
- Xác nhận Phiếu xuất kho (giao hàng) thì đơn bán tự sang **"ĐÃ GỬI"** (từ 2026-07-06).
- Tất cả đơn sản xuất hoàn thành thì đơn bán tự sang "HOÀN THÀNH".
- Các bước giữa (ĐÃ SẢN XUẤT, ĐÃ ĐÓNG GÓI) vẫn do đội thao tác đổi tay.

## Đường Dropship Gearment

1. Đơn vào hệ thống với sản phẩm có mã SKU Gearment.
2. Hệ thống tự đặt tuyến **Dropship** và đặt **Gearment** làm nhà cung cấp.
3. BA Shipping mở wizard **"Báo giá Gearment"**, hệ thống gửi yêu cầu báo giá.
4. Gearment trả giá, BA Shipping duyệt giá, trạng thái chuyển **"Đã duyệt giá"**.
5. Hệ thống tự động gửi đơn sang Gearment (qua API v3).
6. Gearment xác nhận đơn, tạo Tracking, hệ thống nhận webhook và cập nhật tracking.
7. Hệ thống gửi tracking lên Etsy, trạng thái Etsy: Shipped.
8. Khi khách nhận, Gearment báo Delivered và đơn đóng.

### Bulk action (khi cron bị tạm dừng)

Mở Operations Dashboard, lọc các đơn "Đã duyệt giá Gearment", chọn nhiều dòng, bấm server action **"Đồng bộ Gearment hàng loạt"**. Mỗi đơn có savepoint riêng nên một đơn lỗi không làm hỏng đơn khác. Chỉ **BA Shipping** mới được bấm "Báo giá Gearment" và "Đồng bộ Gearment hàng loạt".

### Cá nhân hoá và lời chúc quà tặng

Chữ cá nhân hoá khách nhập trên Etsy **không gửi dạng chữ sang Gearment**; Gearment chỉ in theo file thiết kế, nên đội thiết kế đưa nội dung vào file thiết kế trước khi duyệt. **Lời chúc quà tặng** (gift message) thì được gửi kèm sang Gearment để in thiệp.

### Dịch vụ vận chuyển nhanh

Gearment chỉ nhận giao tiêu chuẩn (Standard). Nếu khách đã trả tiền cho dịch vụ nhanh (Express / Priority / Rush), hệ thống vẫn gửi Standard nhưng ghi cảnh báo vào log để đội vận hành xử lý với khách (hoàn phí ship nhanh hoặc báo trước thời gian giao).

## Trạng thái Etsy được cập nhật từ hệ thống

Khi hệ thống nhận tracking (từ Gearment hoặc từ Excel GKE cho MTO): gọi Etsy API đặt receipt sang **"Shipped"** kèm tracking và tên carrier; Etsy gửi email cho khách. Nếu Etsy báo lỗi, đơn ghi "Tracking push failed" và cron thử lại sau 5 phút. Tab "Etsy" trên form đơn hiển thị trạng thái push (none / pending / pushed / failed).

## Câu hỏi thường gặp

**Đơn có cả sản phẩm Gearment và sản phẩm in nội bộ, xử lý sao?** Hệ thống tự xử lý, khách nhận hai bưu kiện riêng, tracking từng bưu kiện push riêng lên Etsy.

**Khách yêu cầu in lại vì lỗi sản xuất.** Chuyển trạng thái sang **"In lại"**, ghi lý do trong chatter, đội sản xuất tạo phiếu in mới và báo BA Shipping in nhãn lại.

**Gearment báo lỗi khi gửi đơn, hệ thống làm gì?** Log lỗi vào nhật ký Gearment API; cron thử lại sau 5 phút, tối đa 3 lần; sau đó đơn ở trạng thái "Lỗi đồng bộ" để BA can thiệp.

**Nhập tracking từ Excel GKE.** Mở wizard **"Nhập tracking GKE"** trong menu Logistics, upload file Excel theo schema đã duyệt. Nếu schema cột thay đổi, hệ thống nhận diện qua hash và cảnh báo BA Manager duyệt schema mới.

## Liên hệ

- Đơn kẹt ở trạng thái không tự chuyển: BA Lead. Lỗi Gearment báo giá / gửi đơn: BA Shipping Manager. Tracking lên Etsy bị từ chối: Đội Kỹ thuật.
