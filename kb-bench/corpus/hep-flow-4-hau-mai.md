---
id: hep-flow-4-hau-mai
title: "Flow 4 — Hậu mãi (đổi/trả/refund)"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/5767211
lang: vi
bin: PRJ-02
---

# Flow 4 — Hậu mãi (đổi, trả, refund)

**Phiên bản:** 1.0 · **Ngày:** 2026-06-07 · **Mã luồng:** flow-4

> Luồng 4: xử lý các yêu cầu sau bán: đổi hàng, trả hàng, refund, đổi địa chỉ.

## Giai đoạn 1 — Yêu cầu từ buyer

Trigger: Etsy buyer message hoặc form "Return/Refund" của Etsy. Nhập qua scope `conversations_r`, đang chờ approval.

## Giai đoạn 2 — Address change request

Form đơn hàng, header, "Address Change Request". Mô hình `etsy.address.change.request`.

## Giai đoạn 3 — Quyết định (Replace / Refund / Reship)

BA Lead duyệt. Server action chuyển trạng thái `pending` sang `approved` hoặc `rejected`.

## Giai đoạn 4 — Thực thi refund

Nếu Refund: tạo phiếu kế toán (Credit Note) liên kết với đơn hàng, gọi API refund lên Etsy, trạng thái Etsy chuyển sang "Refunded".

## Báo lỗi

| Triệu chứng | Hành động |
| --- | --- |
| Conversation không vào Odoo | Scope `conversations_r` chưa được Etsy approve |
| Refund 400 "amount exceeds" | Kiểm tra `refund_amount` không vượt tổng `transaction_amount` |
| Address change không sync lên Etsy | API sửa địa chỉ chưa hỗ trợ; operator phải sửa thủ công trên Shop Manager |
