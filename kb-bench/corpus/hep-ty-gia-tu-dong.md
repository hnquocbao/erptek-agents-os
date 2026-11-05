---
id: hep-ty-gia-tu-dong
title: "Hướng dẫn sử dụng — Tỷ giá tự động"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/11960321
lang: vi
bin: FIN-01
---

# Hướng dẫn — Cập nhật tỷ giá tiền tệ tự động

**Phiên bản:** 1.0 · **Ngày:** 2026-08-06 · **Đối tượng:** Chủ shop, BA Lead, Kế toán · **Hệ thống:** Odoo 19, module `etsy_integration`

> Hướng dẫn tìm hiểu cách hệ thống cập nhật tỷ giá tiền tệ hàng ngày để chuyển đổi đơn hàng từ tiền tệ shop Etsy sang đồng USD (tiền tệ công ty).

## Vấn đề và giải pháp

Mỗi shop Etsy bán bằng tiền tệ riêng: USD, euro hay đồng Việt. Odoo ghi chép các con số tài chính bằng tiền tệ công ty, hiện là **đồng USD**. Khi đơn hàng đến từ shop Etsy, hệ thống cần tỷ giá để chuyển đổi giá sang USD. Trước đây phải gõ tỷ giá bằng tay; bây giờ tỷ giá cập nhật **tự động mỗi ngày**.

## Lỗi khi đăng sản phẩm mà thiếu tỷ giá

Khi bấm **Publish to Etsy** để đăng sản phẩm lên shop có đơn vị tiền không phải VND mà hệ thống chưa có tỷ giá, hệ thống sẽ **từ chối đăng** và hiện thông báo lỗi. Cách xử lý: báo Kế toán hoặc Admin nhập tỷ giá vào **Cài đặt → Đơn vị tiền tệ → Tỷ giá**, rồi bấm Publish to Etsy lại.

## Cách chọn nguồn tỷ giá

Vào **Cấu hình > Kỹ thuật > Tham số > Tham số hệ thống**, tìm `etsy_integration.currency_rate_provider`. Bốn lựa chọn:

| Nguồn | Thích hợp cho | Ghi chú |
| --- | --- | --- |
| **erapi** (mặc định) | Hầu hết các tiền tệ | Open.er-api.com, miễn phí, không cần API key, hỗ trợ 166 tiền tệ gồm cả đồng Việt. |
| **ecb** | Euro và tiền tệ châu Âu | Ngân hàng Trung ương Châu Âu; không công bố tỷ giá đồng Việt. |
| **vcb** | Đồng Việt và tiền tệ Đông Nam Á | Vietcombank; VND, THB, SGD, MYR. |
| **manual** | Kiểm soát hoàn toàn hoặc hoạt động ngoài kết nối | Không cập nhật tự động; nhập tay vào Odoo. |

## Nhập tỷ giá của riêng bạn

Nếu nhập tỷ giá tay cho một ngày nhất định, cập nhật tự động sẽ **không ghi đè** lên đó. Hữu ích nếu muốn dùng tỷ giá nội bộ khác với tỷ giá thị trường.

## Đơn hàng bị giữ lại khi thiếu tỷ giá

Nếu hệ thống không tìm thấy tỷ giá cho cặp tiền tệ-ngày nào đó, đơn hàng vẫn được tạo nhưng bị đánh dấu **bị chặn**, kèm thông báo tiền tệ và ngày bị thiếu. Để xem đơn bị chặn, mở **Vận hành → Bảng điều hành** và dùng bộ lọc **"Sản xuất bị chặn"**. Trước kia hệ thống âm thầm chuyển đổi đơn ở tỷ giá giả mạo 1.0, điều này hoàn toàn sai.

## Các đơn cũ

Hệ thống thật chưa có bất kỳ tỷ giá nào được ghi nhận, nên hai đơn Etsy từ shop bán bằng đồng (S00002 và S00007) đã được lưu với số tiền đồng đặt thẳng vào ô đô-la; con số cao hơn thực tế khoảng hai mươi sáu nghìn lần. Cả hai đơn vẫn ở trạng thái nháp, chưa xuất hóa đơn nên sửa được an toàn. Việc sửa sẽ làm sau khi: (1) bản cập nhật được triển khai, (2) đồng Việt Nam được bật trong danh sách tiền tệ, (3) một tỷ giá thực được ghi nhận.

## Sau khi cập nhật được triển khai

Vào **Kế toán > Cấu hình > Tiền tệ**, tìm tiền tệ của shop Etsy, tìm một hàng tỷ giá mới có ngày hôm nay. Nếu thấy, đồng bộ tự động đang hoạt động; nếu không, liên hệ để kiểm tra nhật ký.
