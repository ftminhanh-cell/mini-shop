# Mini Shop - Cơ chế hoa hồng & đối soát ví

- Tỷ lệ mặc định: 5%, có thể thay đổi tại trang Admin.
- Thứ tự ưu tiên hoa hồng: Sản phẩm -> Shop -> Danh mục -> Mặc định sàn.
- Tỷ lệ được chụp (snapshot) vào từng dòng `order_details` tại thời điểm đặt hàng; thay đổi cấu hình không tác động đơn cũ.
- Hoa hồng tính trên giá trị sản phẩm sau khi phân bổ giảm giá, không tính phí vận chuyển.
- Chỉ khi đơn chuyển sang `Da giao`, hệ thống mới tạo `commission_records` và cộng tiền shop vào `seller_wallet`.
