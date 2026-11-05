---
id: hep-flow-1-tao-san-pham
title: "Flow 1 — Tạo sản phẩm + publish Etsy"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/5767169
lang: vi
bin: PRJ-02
---

# Flow 1 — Tạo sản phẩm và publish lên Etsy

**Phiên bản:** 1.0 · **Ngày:** 2026-06-07 · **Mã luồng:** flow-1

> Luồng 1 mô tả chuỗi thao tác từ lúc BA Lead tạo sản phẩm mới trong Odoo đến lúc draft listing xuất hiện trên Etsy Shop Manager. Bao gồm các tính năng Wave-2/3 (taxonomy, shipping profile, who/when made, video, per-channel overrides, FX conversion).

## Giai đoạn 1 — Tạo sản phẩm

Vị trí: menu Inventory > Products > New. Vai trò: BA Lead. Điền tên sản phẩm, Category (tự động sinh SKU theo grammar) và thuộc tính biến thể (Material, Apparel Size, Color…). Thuộc tính được map sang Etsy property_id qua bảng ánh xạ thuộc tính của shop hoặc của sản phẩm.

## Giai đoạn 2 — Cấu hình kênh và giá

Tab Channels: thêm Etsy vào kênh áp dụng. Trường giá `list_price` (VND cho JaHandmadeArt). Sau khi publish, hệ thống tự convert giá VND sang đơn vị tiền tệ của shop; xem ô preview giá quy đổi trên form Listing.

## Giai đoạn 3 — Cấu hình Etsy-specific

Taxonomy, shipping profile, who made / when made / is supply không cần điền thủ công: hệ thống dùng fallback 3 tầng: per-listing, rồi product, rồi **shop default**.

## Giai đoạn 4 — Video (tuỳ chọn)

Mỗi listing Etsy hỗ trợ tối đa 1 video. Form Listing, tab "Video", chọn file đính kèm; publisher gọi API upload video (multipart) khi publish.

## Giai đoạn 5 — Publish Draft

Nút "Publish to Etsy" ở header form sản phẩm, chọn shop, "Run Publish Draft Only". Title / Description / Image lấy theo fallback chain: per-listing override, per-product, shop default (Publisher Defaults > Shop Brand-Voice Defaults).

## Giai đoạn 6 — Xác nhận trên Etsy

Sau khi publish, `external_ref` bằng listing_id của Etsy, trạng thái Listing là `published`. Xem draft tại Etsy Shop Manager.

## Báo lỗi

| Triệu chứng | Hành động |
| --- | --- |
| Publish 400 "price too low" | Kiểm tra `list_price` không thấp hơn giá tối thiểu của Etsy cho shop (JaHandmadeArt = 250,000 VND) |
| `external_ref` không update | Chờ 20 giây rồi refresh; nếu vẫn trống, xem log |
| Taxonomy / shipping profile trống | Refresh cache: nút "Sync Taxonomy" / "Sync Shipping Profiles" trên Etsy Shop |
| Brand-voice không áp dụng | Xác nhận các field default_title đã set; kiểm tra fallback chain |
