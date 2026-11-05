---
id: hep-huong-dan-hau-mai
title: "Hướng dẫn sử dụng — Hậu mãi"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3866659
lang: vi
bin: TRN-03
---

# Hướng dẫn sử dụng — Hậu mãi (In lại, Tin nhắn khách, Hoàn trả/Hoàn tiền)

**Phiên bản:** 2.0 · **Ngày:** 2026-07-05 · **Đối tượng:** BA Lead, BA Marketing, BA Shipping, Kế toán, Chủ shop

> Hướng dẫn từng bước cho: in lại đơn lỗi, xử lý tin nhắn khách, và hoàn trả/hoàn tiền. Phần "Hoàn trả & Hoàn tiền" đã hoạt động từ 2026-07-05. Phần chuyển tiền thực tế vẫn thực hiện thủ công trong Etsy Shop Manager.

## Vai trò và quyền

BA Marketing trả lời tin nhắn, refund Etsy và tạo ticket hậu mãi. BA Lead tạo phiếu in lại, duyệt đổi địa chỉ, refund Etsy và tạo ticket. BA Shipping chỉ áp tracking in lại. Kế toán chỉ xem ticket. BA User chỉ tạo ticket.

## Quy trình In lại đơn

1. Mở đơn gốc: **Vận hành → Công việc hằng ngày → Bảng điều hành**, tìm theo Receipt ID hoặc tên khách.
2. Trên form đơn, tab Pipeline, bấm **"Chuyển sang In lại"** (trạng thái 16). Wizard hỏi lý do, ví dụ "Khách báo in mờ — yêu cầu in lại".
3. BA Lead bổ sung ghi chú trong chatter: ai duyệt, yêu cầu đặc biệt.
4. Đội sản xuất tạo phiếu sản xuất MRP mới, chọn đơn gốc làm tham chiếu, tái sử dụng file thiết kế cũ; QC + Đóng gói kiểm tra lại.
5. Áp tracking in lại. **Đơn MTO:** BA Shipping in nhãn mới, nhập tracking mới qua wizard "Nhập tracking GKE". **Đơn Dropship:** BA Shipping tạo đơn in lại với Gearment thủ công, chạy lại luồng Báo giá Gearment rồi Xác nhận sản xuất Gearment, tham chiếu đơn gốc.
6. Hệ thống tự push tracking mới lên Etsy; Etsy hiển thị 2 tracking trên cùng 1 receipt.

Lưu ý: không tạo đơn Etsy mới, chỉ tạo phiếu in lại nội bộ.

## Quy trình Tin nhắn khách

**Đường email (đang chạy):** cron mỗi 10 phút; nếu nội dung chứa Receipt ID thì liên kết vào chatter đơn; nếu không khớp thì giữ trong **Buffer** 7 ngày rồi thành `orphaned`. BA trả lời: mở đơn, chatter, bấm **"Send message"**, chọn template hoặc gõ tự do, bấm Send.

**Đường API:** chờ Etsy duyệt scope `conversations_r`; hôm nay (2026-05-26) chưa được duyệt, chỉ đường email hoạt động.

| Loại tin | Cách xử lý |
| --- | --- |
| Hỏi tình trạng đơn | Mở đơn, xem Pipeline và tracking, trả lời chatter |
| Yêu cầu đổi địa chỉ | Wizard "Yêu cầu đổi địa chỉ" |
| Báo lỗi sản phẩm | Tạo phiếu in lại hoặc ticket hậu mãi |
| Hỏi cá nhân hoá mới | Trả lời qua chatter; nếu đồng ý, BA Lead sửa dòng đơn (chưa in nhãn) |

## Yêu cầu đổi địa chỉ giao

Điều kiện: đơn **chưa in nhãn vận chuyển** (Pipeline State < 10). Đã có tracking thì không đổi được, BA giải thích cho khách.

1. BA Marketing bấm **"Yêu cầu đổi địa chỉ"**, điền địa chỉ mới và lý do. Các trường địa chỉ bị khoá.
2. BA Lead vào **Vận hành → Hậu mãi → Address Change Requests**, kiểm tra, bấm **"Duyệt"** hoặc **"Từ chối"** kèm lý do.
3. Sau khi duyệt, địa chỉ mới được áp dụng và trường mở khoá; chatter ghi log. Sau khi từ chối, địa chỉ giữ nguyên.

## Hoàn trả & Hoàn tiền

Workflow ticket hậu mãi LIVE từ 2026-07-05: `draft` (BA Marketing tạo) → `approved` / `rejected` (BA Lead) → `refunded` (hoàn tất). Loại ticket: `return` (hoàn trả), `refund` (hoàn tiền), `reship` (gửi lại).

**Hoàn tiền qua Etsy thủ công:** BA Lead xác nhận quyết định và số tiền; BA Marketing mở Etsy Shop Manager, tìm receipt, bấm **"Refund buyer"**, điền số tiền và lý do; sau đó ghi note vào chatter Odoo: "Refunded $X.XX qua Etsy ngày YYYY-MM-DD", lý do, Etsy refund ID. **Hoàn trả vật lý:** khách gửi hàng về kho VN, đội kho ghi nhận thủ công trong sổ kho, báo BA Lead. **Báo cáo hàng tháng:** BA Marketing xuất Excel từ Etsy Shop Manager, tab Reports, Refunds, gửi Chủ shop và Kế toán.

## Câu hỏi thường gặp

**Khách yêu cầu đổi địa chỉ nhưng đơn đã có tracking.** Không đổi được. BA Marketing trả lời khách rằng đơn đã giao đối tác bưu vận; bưu kiện sẽ trả về kho nếu không nhận được và sẽ giao lại địa chỉ mới.

**Đơn in lại có ghi nhận chi phí riêng không?** Hôm nay chưa tự động; BA Lead ghi tay trong chatter. Dashboard Pricing Audit sẽ tính tự động.

**Một đơn in lại nhiều lần, tracking lưu thế nào?** Mỗi lần in lại, tracking mới push lên Etsy trên cùng receipt của đơn gốc.

## Báo lỗi cho ai

Tin nhắn khách: BA Marketing Manager. In lại do lỗi sản xuất: BA Lead + Sản xuất Manager. Wizard đổi địa chỉ không hoạt động: Đội Kỹ thuật.
