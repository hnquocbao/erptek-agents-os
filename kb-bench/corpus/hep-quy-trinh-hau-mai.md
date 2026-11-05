---
id: hep-quy-trinh-hau-mai
title: "Quy trình — Hậu mãi"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3702815
lang: vi
bin: OPS-02
---

# Quy trình hậu mãi — In lại, Tin nhắn, Hoàn trả & Hoàn tiền

**Phiên bản:** 1.1 · **Ngày:** 2026-07-05 · **Ngôn ngữ:** Tiếng Việt

> Tài liệu mô tả các quy trình hậu mãi (sau khi đơn đã giao đến khách). Dùng cho Chủ shop, BA và Marketing. Phần "Hoàn trả & Hoàn tiền" đã hoạt động — quy trình ticket đã được E2E xác thực (2026-07-05).

Menu **Vận hành → Hậu mãi → Ticket hậu mãi** hiển thị danh sách yêu cầu với loại (Hoàn trả / Hoàn tiền / Gửi lại), trạng thái và ghi chú.

## 1. In lại đơn (đang hoạt động)

### Khi nào dùng

- Khách báo sản phẩm bị lỗi (rách bao bì, in mờ, sai cá nhân hoá…).
- Đội QC phát hiện lỗi nội bộ trước khi giao.
- Đơn bị thất lạc trong vận chuyển và đã quá thời gian truy vết.

### Quy trình

1. Mở **đơn hàng gốc** trong Dashboard Vận hành.
2. Chuyển trạng thái pipeline VN sang **"In lại"** (trạng thái 16/17).
3. Ghi lý do in lại vào chatter (BA Lead duyệt qua chatter).
4. Đội sản xuất tạo phiếu sản xuất MRP mới cho đơn và tái sử dụng file thiết kế cũ (Design Files đã có trên đơn).
5. Đội QC + Đóng gói kiểm tra lại trước khi giao.
6. BA Shipping: đơn Dropship thì gọi Gearment cho lô in lại (không tự động, phải tạo phiếu mới); đơn MTO thì in nhãn vận chuyển mới và giao lại đối tác bưu vận.
7. Khi tracking mới có, hệ thống tự cập nhật lên Etsy (cùng cơ chế push tracking như đơn gốc).

### Lưu ý

- **Không tạo đơn Etsy mới** — chỉ tạo phiếu in lại nội bộ. Etsy vẫn nhìn đơn gốc.
- Phiếu in lại được ghi nhận chi phí riêng để dashboard Pricing Audit (đang xây) tính margin cuối tháng.
- Tracking của lần in lại được push lên Etsy trên cùng receipt đơn gốc (Etsy hiển thị cả hai).

## 2. Tin nhắn từ khách (đang hoạt động — đường email; đường API chờ Etsy duyệt)

Khi khách hỏi về tình trạng đơn, yêu cầu sửa địa chỉ giao, báo lỗi sản phẩm hoặc hỏi cá nhân hoá mới.

### Đường email (đang chạy)

1. Khách gửi tin nhắn qua Etsy, Etsy gửi email báo "buyer messaged you" đến shop inbox.
2. Cron Gmail mỗi 10 phút đọc email mới.
3. Hệ thống nhận diện email là tin-nhắn-khách (khác với email báo đơn mới).
4. Tin nhắn được liên kết với đơn (nếu nội dung có Receipt ID) và post vào chatter đơn đó.
5. Nếu chưa khớp đơn thì giữ trong "Buffer" để cron đối chiếu khi đơn tới sau.
6. BA Marketing đọc và trả lời từ chatter của đơn (Odoo gửi email ra).

### Đường API

Sẽ hoạt động khi Etsy duyệt scope `conversations_r`: cron mỗi 10 phút gọi Etsy Conversations API, lấy tin nhắn mới, ánh xạ vào đơn theo Receipt ID. Đường API và đường email tự khử trùng lặp.

### Yêu cầu đổi địa chỉ qua tin nhắn

1. BA Marketing đọc tin nhắn trong chatter đơn.
2. Bấm **"Yêu cầu đổi địa chỉ"** trên form đơn và mô tả thay đổi trong wizard.
3. Hệ thống tạo "Yêu cầu thay đổi địa chỉ" và khoá trường địa chỉ trên đơn.
4. BA Lead duyệt thì địa chỉ mới được áp dụng (chỉ khi đơn chưa in nhãn vận chuyển).

## 3. Hoàn trả & Hoàn tiền (đang hoạt động)

Quy trình ticket hậu mãi đã được E2E xác thực (2026-07-05). Hoàn tiền vẫn thực hiện thủ công trên Etsy.

1. Tạo Ticket để theo dõi mỗi yêu cầu hậu mãi (loại: hoàn trả / hoàn tiền / gửi lại).
2. BA Marketing tạo ticket trên đơn khi khách báo vấn đề.
3. Workflow: `draft` → `approved` / `rejected` → `refunded` (đã hoàn / đã gửi lại / đã đóng).
4. BA Lead duyệt và xác nhận xử lý trong ticket.
5. Khi refunded: ghi nhận chi phí hoàn vào đơn; báo cáo hoàn tiền hàng tháng cho Kế toán và Chủ shop.

Hoàn tiền: BA refund trên Etsy buyer và ghi chú vào ticket trên hệ thống. Hoàn trả vật lý: chưa có quy trình hoá đơn ngược, đội kho ghi nhận thủ công. Báo cáo: BA xuất Excel hàng tháng từ Etsy Shop Manager.

## Câu hỏi thường gặp

**Khách yêu cầu hủy đơn sau khi đã in nhãn.** Trong nhiều trường hợp không thể hủy. BA Marketing trả lời khách qua chatter, đơn vẫn giao và xử lý hoàn ở giai đoạn "Hoàn trả" sau khi khách nhận.

**Đơn in lại nhưng khách báo vẫn lỗi.** Tạo phiếu in lại lần 2 và ghi rõ lý do "in lại lần 2" trong chatter. BA Lead xem xét có nên đổi đội thiết kế hay đổi đối tác in.

**Tin nhắn từ buyer không liên kết được với đơn nào — phải làm gì?** Tin nhắn ở "Buffer" 7 ngày, sau đó chuyển sang trạng thái "orphaned" để BA review. Nếu khách hỏi về đơn cụ thể nhưng không kèm Receipt ID, BA Marketing copy nội dung vào chatter đơn tương ứng.

**Refund trên Etsy có tự cập nhật vào hệ thống không?** Hiện tại chưa. BA Marketing phải ghi note vào chatter đơn (và cập nhật ticket hậu mãi). Tự động đồng bộ refund từ Etsy nằm trong kế hoạch phiên bản kế tiếp.

## Liên hệ

- Tin nhắn khách hàng: BA Marketing.
- In lại do lỗi sản xuất: BA Lead và Sản xuất.
- Hoàn trả vật lý / Hoàn tiền: BA Lead, Kế toán và Chủ shop.
