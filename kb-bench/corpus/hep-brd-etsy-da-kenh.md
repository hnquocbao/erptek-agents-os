---
id: hep-brd-etsy-da-kenh
title: "BRD — Hệ thống quản lý đơn hàng Etsy đa kênh"
source_url: https://erptek.atlassian.net/wiki/spaces/HEP/pages/3702786
lang: vi
bin: PRJ-02
---

# Tài liệu Yêu cầu Kinh doanh (BRD) — Hệ thống quản lý đơn hàng Etsy đa kênh

**Phiên bản:** 1.0 · **Ngày phát hành:** 2026-05-21 · **Trạng thái:** Bản nháp chờ Chủ dự án ký

> Tài liệu này viết bằng ngôn ngữ kinh doanh, dành cho Chủ dự án (CDA) đọc và duyệt.

## 1. Bối cảnh và vấn đề hiện tại

Doanh nghiệp đang vận hành **19 cửa hàng Etsy**, kết hợp đối tác sản xuất ngoài (**Gearment**), nhà vận chuyển (**GKE Logistics**) và một phần kênh Amazon. Toàn bộ thao tác chạy trên email Gmail, Google Sheet và file Excel, tin nhắn rời rạc qua Etsy Messages, Discord, Zalo nội bộ, và thao tác sao chép tay giữa email, Excel và file đối tác.

Các vấn đề chính:

1. Nhập đơn từ email vào Excel bằng tay (khoảng 17 đơn/ngày/người): BA mất 2 giờ/ngày, dễ bỏ sót.
2. Khoảng **17.659 đơn cũ** bị thiếu giá, trùng khách, thiếu thông tin.
3. **423 đơn** ghi giá $0 (lỗi nhập), sai lệch báo cáo tài chính.
4. Không biết đơn nào đang sản xuất, đơn nào sắp trễ giao.
5. Tin nhắn khách hàng rải rác 19 shop, trả lời chậm.
6. File thiết kế gửi đi gửi lại, Sản xuất in nhầm bản cũ.
7. Tracking nhập tay từ file Excel của GKE.
8. Đổi địa chỉ giao hàng không có quy trình duyệt, từng gửi nhầm đơn.
9. Giá bán và giá ship không có cách kiểm tra hàng ngày.
10. Mỗi phòng giữ một file Excel riêng, họp giao ban mất 30 phút khớp số.

## 2. Tầm nhìn

Một hệ thống duy nhất thay thế Excel + Gmail + Discord: khách đặt đơn trên Etsy, hệ thống tự kéo đơn về mỗi 5 phút, duyệt file thiết kế, đẩy sản xuất (nội bộ Việt Nam hoặc Gearment), cập nhật tracking ngược về Etsy, phản hồi tin nhắn khách trong cùng hệ thống.

## 3. Lợi ích kỳ vọng

BA giảm khoảng 70% thời gian nhập đơn (2 giờ/ngày xuống 30 phút); đơn vào hệ thống trong 5 phút; tracking đến Etsy dưới 5 phút; đổi địa chỉ phải qua duyệt; đơn lệch giá tự nổi đỏ trên dashboard.

## 4. Phạm vi

**Trong phạm vi:** kênh Etsy (19 shop), Gearment, nhập tracking GKE, duyệt thiết kế, duyệt đổi địa chỉ, dashboard nghiệp vụ, lịch sử thao tác, phân quyền theo bộ phận. **Ngoài phạm vi (phase sau):** kênh Amazon đầy đủ, website tự xây, quét barcode kho nguyên liệu, forecast tồn kho 12 tháng, AI phân tích doanh số.

## 5. Vai trò người dùng

Chủ dự án; BA (Business Analyst); Marketing (MP); Sản xuất (PD); Kiểm soát giá (RD).

## 6. Các phase nghiệp vụ

Nhập đơn tự động; Duyệt thiết kế; Sản xuất; Vận chuyển và tracking; Tin nhắn khách hàng; Báo cáo và quản trị; Trung tâm sản phẩm + xuất kênh (thêm 2026-05-23). Trên Jira, mỗi nhóm là một Epic, mỗi đầu mục nhỏ là một Story.

## 7. Lộ trình (đến 2026-05-21)

Nhập đơn 85%; Duyệt thiết kế 95%; Sản xuất 90%; Vận chuyển 80%; Tin nhắn khách 60% (chờ Etsy duyệt); Báo cáo 70%; Trung tâm sản phẩm 65%. Toàn dự án đã coding xong khoảng **73%**.

## 8. Tiêu chí thành công (trong 8 tuần sau go-live)

Google Sheet đơn hàng ngừng dùng; không bỏ sót đơn nào (sai lệch = 0 trong 10 ngày); BA giảm ít nhất 70% thời gian nhập đơn; tracking trễ dưới 1%; không có vụ gửi nhầm địa chỉ nào trong 3 tháng; RD phát hiện ít nhất 90% đơn lệch giá trong ngày; tin nhắn khách được trả lời trong ngày ít nhất 80%.

## 9. Phụ thuộc và rủi ro

Etsy app đã duyệt 4/5 quyền (2026-05-12), thiếu quyền đọc tin nhắn `conversations_r` nên chặn Phase 5. Khóa API Gearment (sandbox + production) đang chờ, chặn Phase 4. Rủi ro: Etsy đổi format email (đã chuyển sang API); bộ phận quay lại Excel (cần đào tạo và 2 tuần chạy song song); gộp khách trùng chỉ thực hiện sau khi BA tick duyệt Excel, không tự gộp.
