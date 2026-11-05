---
id: hep-flow-3b-gearment
title: "Flow 3b — Giao hàng (Gearment dropship)"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/5668866
lang: vi
bin: PRJ-02
---

# Flow 3b — Giao hàng (Gearment dropship)

**Phiên bản:** 1.0 · **Ngày:** 2026-06-07 · **Mã luồng:** flow-3b

> Luồng 3b: sản phẩm in và ship bởi Gearment (đối tác dropship POD). Tự động hoá qua Gearment API v3 và webhook.

## Giai đoạn 1 — Confirm + Quote

BA mở đơn hàng, header, "Get Gearment Quote" mở wizard. Wizard gọi API báo giá và trả về `quote_id`, giá ship và ETA.

## Giai đoạn 2 — Create order qua Gearment API

Sau quote, BA bấm "Send to Gearment" để tạo `gearment.order`. Service: `gearment_client.py`.

## Giai đoạn 3 — Webhook tracking

Khi Gearment ship hàng, webhook POST về Odoo. Xác thực chữ ký HMAC SHA256 trong header `X-Connect-Signature`. Khi nhận tracking, Odoo tự động push lên Etsy giống Flow 3a.

## Báo lỗi

| Triệu chứng | Hành động |
| --- | --- |
| Quote 400 "missing SKU" | Kiểm tra `gearment_sku` trên product.template |
| Webhook 401 invalid signature | Kiểm tra lại `GEARMENT_API_SECRET` khớp với Gearment dashboard |
| Tracking không push tiếp lên Etsy | Xem `etsy.tracking.audit_log.error_msg` |
