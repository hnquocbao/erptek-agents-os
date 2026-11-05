---
id: hep-huong-dan-giao-hang
title: "Hướng dẫn sử dụng — Giao hàng (MTO + Dropship)"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3866639
lang: vi
bin: TRN-03
---

# Hướng dẫn sử dụng — Giao hàng (MTO nội bộ + Dropship Gearment)

**Phiên bản:** 2.0 · **Ngày:** 2026-07-05 · **Đối tượng:** BA Lead, BA Shipping, Đội sản xuất, Đội QC + Đóng gói, PD, Marketing

> Hướng dẫn từng bước cho hai đường giao hàng: MTO (in nội bộ) và Dropship Gearment: pipeline MTO, design files, gọi Gearment, và push tracking lên Etsy.

## Tổng quan 2 đường

| Đường | Khi nào dùng | Ai làm | Tracking từ đâu |
| --- | --- | --- | --- |
| **MTO** | Sản phẩm không có Mã SKU Gearment | Xưởng VN | Nhập Excel GKE |
| **Dropship** | Sản phẩm có Mã SKU Gearment | Gearment Mỹ | Webhook Gearment |

Một đơn có thể có cả hai loại; khách nhận 2 bưu kiện.

## Đường MTO

Pipeline gồm 17 trạng thái từ "Mới nhận" đến "Hoàn tất" (Mới nhận, BA kiểm tra, Thiết kế, Chờ duyệt thiết kế, Đã duyệt, Sản xuất, QC, Đóng gói, Chờ nhãn vận chuyển, Đã in nhãn, Giao bưu vận, Đang vận chuyển, Đã giao, Có vấn đề, Hoàn trả, In lại, Hoàn tất).

**Không** sửa trực tiếp trường "Pipeline State" trên form đơn. Phải dùng **nút hành động**: mở đơn, tab Pipeline, bấm nút trạng thái mong muốn; hệ thống ghi audit trong tab "Pipeline Transitions". Hoặc dùng bulk action **"Bulk advance pipeline"** trên Operations Dashboard.

Huy hiệu **"Design Ready"** xuất hiện trên Lệnh sản xuất (MO) khi thiết kế đã được duyệt; đây chỉ là chỉ thị thông tin.

Xem lịch sử chuyển trạng thái: **Vận hành → Pipeline Transitions**, lọc theo Sale Order.

## Quy trình Design Files

1. Marketing mở đơn ở trạng thái "Thiết kế", tab Design Files, bấm "Upload file mới", chọn dòng sản phẩm.
2. Hai cách lưu: **URL mode** (khuyến nghị, dán link Google Drive) hoặc **Filestore mode** (upload trực tiếp ≤ 10 MB).
3. Chọn **Vị trí in**: Mặt trước hoặc Mặt sau. Bỏ trống thì tự động: file cũ nhất in mặt trước, file tiếp theo in mặt sau. Không được để 2 file đã duyệt cùng một mặt trên cùng sản phẩm; hệ thống sẽ chặn khi đẩy sang Gearment.
4. PD / Sản xuất duyệt trên Design Files Kanban với 4 trạng thái: Chờ duyệt `pending`, Đã gửi proof `proof_sent`, Duyệt `approved`, Cần chỉnh lại `rejected`.
5. Trạng thái dòng theo quy tắc lowest-state-wins: có file Rejected thì cả dòng Rejected.

Giới hạn 10 MB cho upload trực tiếp; file lớn hơn để trên Google Drive và dán link.

## Đường Dropship Gearment

Điều kiện: đơn có ít nhất 1 dòng với sản phẩm có Mã SKU Gearment; tự động đặt tuyến Dropship và nhà cung cấp Gearment.

- **Bước 1:** tuyến Dropship tự tạo **Đơn mua hàng (PO) nháp** với Gearment. Xem tại Mua hàng → Yêu cầu báo giá.
- **Bước 2:** mở PO nháp, bấm **"Yêu cầu báo giá Gearment"**. Hệ thống ghi chi phí vào dòng PO: giá in từng sản phẩm và một dòng "Gearment shipping & fees".
- **Bước 3:** kiểm tra giá và địa chỉ rồi bấm **"Xác nhận đơn hàng"** trên PO; đơn được đẩy sang Gearment. Hệ thống kiểm tra chặn trước khi đẩy: mỗi sản phẩm phải có ít nhất 1 file thiết kế đã duyệt kèm link; link Google Drive phải mở public; mỗi mặt in chỉ có 1 file. Sau bước này đơn ở trạng thái **nháp** bên Gearment (chưa in, chưa tính phí); nút "Xác nhận sản xuất Gearment" đang tắt, chỉ chủ shop bật vì bước này tính phí thật.
- **Bulk action** khi cron tạm dừng: lọc Pipeline State "Đã duyệt giá Gearment" và Push Status "pending", chọn nhiều dòng, Action → "Đồng bộ Gearment hàng loạt".
- **Tracking từ Gearment:** webhook về Odoo, trạng thái "Đang vận chuyển". Nhật ký ở Vận hành → Giám sát → Nhật ký Gearment.
- Khi khách nhận, Gearment báo Delivered, đơn "Đã giao" rồi "Hoàn tất".

## Push tracking lên Etsy

Nguồn tracking: Gearment webhook (Dropship) hoặc Excel GKE (MTO). Hệ thống gọi Etsy API đặt receipt sang **"Shipped"**, đính kèm tracking và tên carrier. Tab **Etsy** hiển thị "Tracking push status": none, pending, pushed, failed.

Khi push failed: cron tự thử lại sau 5 phút (tối đa 3 lần), sau đó trạng thái `failed` cố định; BA Shipping mở đơn, tab Etsy, bấm **"Push lại tracking"**.

## Nhập tracking từ Excel GKE

Menu **Vận hành → Giao hàng → Nhập tracking**. Upload Excel GKE, hệ thống bóc tách mã đơn nội bộ hoặc Receipt ID, tracking number, carrier (USPS / UniUni / YunExpress), ngày dự kiến giao. Bấm "Preview" rồi "Import". Nếu schema Excel thay đổi (hash hàng tiêu đề), import bị từ chối và cảnh báo BA Manager duyệt schema mới ở Vận hành → Giao hàng → Schema Versions. Dòng không khớp được ghi `unmatched`, dòng lỗi format ghi `error`.

## Câu hỏi thường gặp

**Gearment báo lỗi khi gửi đơn.** Mở đơn, tab Gearment, xem nhật ký API. Cron tự thử lại 3 lần (mỗi 5 phút), sau đó đơn ở "Lỗi đồng bộ Gearment" để BA Shipping can thiệp.

**Hệ thống có gửi nhãn vận chuyển không?** Dropship Gearment thì Gearment tự in nhãn. MTO thì BA Shipping in nhãn thủ công và nhập tracking sau.

**Nhiều file thiết kế cho cùng 1 sản phẩm có giới hạn không?** Không có giới hạn cứng; trạng thái tổng hợp theo lowest-state-wins.

## Báo lỗi cho ai

Đơn kẹt pipeline: BA Lead. File thiết kế bị reject nhiều lần: BA Lead + Marketing Manager. Gearment báo giá / gửi đơn lỗi: BA Shipping Manager. Tracking lên Etsy bị từ chối hoặc webhook Gearment không về: Đội Kỹ thuật. Excel GKE không nhận diện được: BA Shipping Manager.
