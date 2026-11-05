---
id: hep-flow-3a-in-noi-bo
title: "Flow 3a — Giao hàng (In nội bộ)"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/5767190
lang: vi
bin: PRJ-02
---

# Flow 3a — Giao hàng (In nội bộ)

**Phiên bản:** 1.0 · **Ngày:** 2026-06-07 · **Mã luồng:** flow-3a

> Luồng 3a: sản phẩm in tại xưởng nội bộ, vận chuyển bằng USPS / UniUni / YunExpress.

## Giai đoạn 1 — Confirm + Pick

BA confirm đơn hàng, tự sinh phiếu giao hàng (kho đến khách). Vai trò: BA Shipping.

## Giai đoạn 2 — In nội bộ + Pack

Sản phẩm in tại xưởng dựa trên SKU và design file.

## Giai đoạn 3 — Upload tracking + Push lên Etsy

Form đơn hàng, header, nút "Upload Tracking" mở wizard. Trường bắt buộc: `carrier_name` và `tracking_number`. Wizard gọi bộ đẩy tracking lên Etsy để chuyển trạng thái Etsy sang "Shipped".

## Báo lỗi

| Triệu chứng | Hành động |
| --- | --- |
| Tracking push 400 | Kiểm tra `carrier_name` phải khớp danh sách carrier của Etsy (USPS, UniUni…) |
| Design file thiếu | Cảnh báo BA: không in được khi trường file thiết kế trên dòng sản phẩm rỗng |
