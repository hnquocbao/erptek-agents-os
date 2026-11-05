---
id: hep-flow-2-nhan-don
title: "Flow 2 — Tiếp nhận đơn hàng Etsy"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/5701690
lang: vi
bin: PRJ-02
---

# Flow 2 — Tiếp nhận đơn hàng từ Etsy

**Phiên bản:** 1.0 · **Ngày:** 2026-06-07 · **Mã luồng:** flow-2

> Luồng 2 mô tả 2 đường nhận đơn: (a) API (mới, mặc định), Etsy gọi webhook và Odoo tạo đơn hàng; (b) Email (cũ, dự phòng), Gmail fetch, parser, đơn hàng.

## Giai đoạn 1 — Đường API (mặc định)

Trigger: webhook từ Etsy hoặc cron poll receipts của shop. Controller `etsy_webhook.py`, mô hình chống trùng `etsy.message.dedupe`. Hệ thống parse, dedupe, tạo đơn hàng, gắn khách và ảnh, thông báo "Đơn mới" cho BA User.

## Giai đoạn 2 — Đường Email (dự phòng)

Trigger: cron poll Gmail 10 phút/lần. Parser `email_parser.py` chỉ dùng regex, không dùng ORM. Chống trùng bằng nhật ký email.

## Giai đoạn 3 — BA xử lý đơn

Đơn mới xuất hiện trong Sales > Quotations với tên khách, Etsy ID, thumbnail, biến thể và cá nhân hoá. BA confirm để chuyển sang `sale`, rồi chuyển tiếp sang Flow 3a hoặc 3b cho khâu giao hàng.

## Báo lỗi

| Triệu chứng | Hành động |
| --- | --- |
| Webhook không nhận | Kiểm tra URL webhook của shop và callback URL trên Etsy Dev Portal |
| Đơn duplicate | Xem `etsy.message.dedupe`, ràng buộc unique theo `receipt_id` |
| Email parser fail | Xem thông báo lỗi trong nhật ký email |
