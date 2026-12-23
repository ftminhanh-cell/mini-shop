# Mini Shop — Multi-vendor E-commerce

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/ftminhanh-cell/mini-shop)

Ứng dụng thương mại điện tử nhiều người bán, xây dựng bằng Flask + MySQL 8 + HTML/CSS/JavaScript/Bootstrap.

## Mới: Admin đối soát tiền chuyển khoản
- Trang `/admin` có mục **Đơn chưa nhận đủ tiền**: Đã nhận đủ / Chưa nhận được / Báo thiếu (nhập tổng số đã nhận) / Đã hoàn, hủy đơn / Đã hoàn tiền thừa.
- Người mua nhận thông báo và thấy số tiền còn thiếu; mã QR tạo tự động sẽ ghi đúng số còn thiếu.
- Người mua bấm **Tôi đã chuyển tiền** thì Admin thấy thông báo trên menu (tự cập nhật 15 giây/lần). Admin xử lý xong thì thông báo đóng; người mua báo lại sẽ có thông báo mới.
- Đơn **COD** không cộng vào ví shop (shipper giao tiền thẳng cho shop). Các khoản COD đã cộng trước đây được tự trừ lại khi khởi động. Hoa hồng đơn COD được ghi nhận nhưng chưa thu.
- Người bán không thể xác nhận hay giao đơn trả trước khi sàn chưa nhận đủ. Đơn COD không bị ảnh hưởng.
- Cột mới trong bảng `payment` tự được thêm khi chạy `python app.py`.

## 1. Chức năng hiện có trong source

### Khách hàng
- Đăng ký, đăng nhập, đăng xuất; hồ sơ, đổi mật khẩu, avatar.
- Tìm kiếm, lọc/sắp xếp, xem chi tiết sản phẩm và biến thể.
- **Xem trang gian hàng (trang cá nhân) của từng người bán** (`/shop/<seller_id>`): xem thông tin shop, độ uy tín, số lượt bán, điểm đánh giá, tìm kiếm và lọc sản phẩm riêng trong shop.
- Khám phá sự kiện mua sắm kèm banner chiến dịch (`/events`, `/events/<event_id>`).
- Giỏ hàng, yêu thích, voucher, đặt hàng nhiều shop (tách đơn theo shop).
- Theo dõi đơn hàng, hủy đơn khi chưa thanh toán, mua lại, đánh giá sau giao hàng.
- Trung tâm thông báo và yêu cầu đổi trả sau khi đơn giao.
- Thanh toán COD, mô phỏng DEMO, VNPay, MoMo, chuyển khoản ngân hàng VietQR.
- **Chat với shop** (`/chat`): nút "Chat với shop" ở trang gian hàng và trang sản phẩm (tự điền tên sản phẩm đang xem), lịch sử tin nhắn, huy hiệu tin chưa đọc trên thanh điều hướng.

### Người bán
- Đăng ký shop và chờ Admin duyệt.
- Cập nhật thông tin gian hàng (tên shop, địa chỉ, mô tả giới thiệu shop).
- Quản lý sản phẩm, ảnh, SKU/biến thể, tồn kho và nhập kho.
- Quản lý voucher, đơn hàng, trạng thái vận chuyển.
- Đề cử sản phẩm tham gia sự kiện / chiến dịch của sàn.
- Dashboard doanh thu, ví shop, lịch sử giao dịch, yêu cầu rút tiền.
- **Biểu đồ doanh thu** (7 ngày / 30 ngày / 90 ngày / 12 tháng): doanh thu, thực nhận sau hoa hồng, số đơn và tỷ lệ trạng thái đơn.
- **Nhận và trả lời tin nhắn khách hàng** tại `/chat` (nút "Tin nhắn khách hàng" ở Kênh người bán).
- Nhận và phản hồi yêu cầu đổi trả.

### Admin
- Dashboard và quản lý người dùng, shop, sản phẩm, danh mục, thương hiệu, đơn hàng.
- **Biểu đồ doanh thu toàn sàn**: GMV, hoa hồng sàn, top 5 shop, tỷ lệ trạng thái đơn.
- **Quản lý sự kiện & ảnh banner chiến dịch**: tạo mới kèm banner, chỉnh sửa sự kiện, thay thế hoặc xóa ảnh banner.
- Duyệt đề cử sản phẩm của các shop tham gia sự kiện.
- Cấu hình hoa hồng mặc định; ghi đè theo danh mục, shop hoặc sản phẩm.
- Theo dõi hoa hồng, ví shop và duyệt/từ chối yêu cầu rút tiền.
- Duyệt bước ghi nhận hoàn tiền đổi trả sau khi kiểm tra giao dịch ngân hàng/cổng thanh toán.

## 2. Cài đặt và chạy

1. Tạo database mới trong MySQL và chạy toàn bộ file `schema.sql`.
   (Nếu đang dùng DB cũ: không cần chạy lại — khi chạy `python app.py`, hệ thống tự tạo thêm 2 bảng `chat_conversations` và `chat_messages`.)
2. Sao chép `.env.example` thành `.env`, điền `MYSQL_PASSWORD` và `SECRET_KEY`.
3. Cài thư viện: `pip install -r requirements.txt`
4. Chạy ứng dụng: `python app.py`
5. Mở trình duyệt tại `http://127.0.0.1:5000`.

### Triển khai lên Render
- Repo có `render.yaml` để tạo Flask Web Service; Render sẽ sinh `SECRET_KEY` và chạy ứng dụng bằng Gunicorn.
- Ứng dụng cần MySQL 8/MariaDB có thể truy cập từ Render. Render không cấp MySQL trong Blueprint này; nhập `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD` và `MYSQL_DATABASE` vào Environment của service bằng thông tin từ nhà cung cấp MySQL. Không commit các giá trị này.
- Tạo database riêng và nạp `schema.sql` trước khi dùng website. File này chứa tài khoản mẫu; hãy đổi mật khẩu quản trị mẫu trước khi mở website cho người dùng thật. `schema_and_seed.sql` cũng chứa dữ liệu mẫu, chỉ dùng cho thử nghiệm.
- Ảnh tải lên trong `static/uploads/` không được Git theo dõi; dùng object storage riêng nếu cần lưu ảnh lâu dài trên hosting.

### Cấu hình OTP SMS thật
- Mặc định hệ thống dùng `SMS_PROVIDER=esms`. Đăng ký tài khoản eSMS, lấy `ESMS_API_KEY`, `ESMS_SECRET_KEY` và `ESMS_BRANDNAME` được cấp cho tài khoản.
- Điền 3 giá trị này vào file `.env` (không điền vào `.env.example`), lưu lại và khởi động lại Flask.
- Nếu dùng một SMS gateway khác, đặt `SMS_PROVIDER=webhook`, cấu hình `SMS_WEBHOOK_URL` và tùy chọn `SMS_WEBHOOK_TOKEN`. Gateway phải nhận POST JSON gồm `to` và `message`, đồng thời trả HTTP 2xx khi gửi thành công.
- Không có API key/secret/brandname hợp lệ thì website không thể tự gửi SMS thật. Không chia sẻ các khóa này công khai hoặc đưa chúng lên GitHub.
- Sau khi bấm **Gửi mã OTP**, nếu eSMS từ chối yêu cầu, website sẽ hiển thị mã lỗi/phản hồi để dễ kiểm tra. OTP có hiệu lực 5 phút.

### Tài khoản mẫu
- Admin: `admin` / `admin123`
- Khách hàng: `khachhang01` / `123456`
- Chủ shop: `nguoiban01` / `123456`

## 3. Ghi chú kỹ thuật cho Chat & Biểu đồ
- Chat dùng polling (3 giây/lần khi đang mở cuộc trò chuyện, 20 giây/lần cho huy hiệu) — không cần thêm thư viện hay WebSocket.
- API: `GET /api/chat/conversations`, `GET /api/chat/<id>/messages?after=<message_id>`, `POST /api/chat/<id>/send`, `GET /api/chat/unread`.
- Biểu đồ dùng Chart.js qua CDN (cần Internet giống Bootstrap). API: `GET /seller/api/revenue?range=7|30|90|12m` và `GET /admin/api/revenue?range=...`.
- Doanh thu chỉ tính đơn `Da giao`, gom theo ngày đặt hàng.

## 4. Chức năng mở rộng (v5)
Mã nguồn các chức năng này nằm trong thư mục `features/` (app.py chỉ gọi vào một vài điểm). Bảng/cột mới tự tạo khi chạy `python app.py`.

**Khách hàng**: quên/đặt lại mật khẩu (`/forgot`), xác minh email và số điện thoại bằng OTP (`/verify/phone`), sổ địa chỉ nhiều địa chỉ (`/account/addresses`),
voucher sàn + freeship và dùng xu ngay ở giỏ hàng, xu thưởng (`/account/coins`), Flash Sale có đếm ngược và thanh "đã bán", đánh giá kèm ảnh + lọc theo sao + xem phản hồi của shop,
hành trình đơn hàng (timeline), theo dõi shop (`/following`) và nhận thông báo, báo cáo vi phạm sản phẩm/shop, gợi ý tìm kiếm + lịch sử tìm kiếm,
"đã xem gần đây", "khách mua cũng mua", gửi ảnh trong chat.

**Người bán** (`/seller/tools`): thống kê lượt xem/tỷ lệ chuyển đổi/sản phẩm bán chậm, combo "mua nhiều giảm giá", phản hồi đánh giá, tin nhắn nhanh trong chat,
đăng sản phẩm hàng loạt bằng CSV, in phiếu giao hàng, xuất Excel doanh thu (có biểu đồ).

**Admin** (`/admin/tools`): tạo voucher sàn/freeship, xử lý báo cáo (có thể gỡ sản phẩm), tạo nhân viên + vai trò + phân quyền theo chức năng,
nhật ký thao tác, xuất Excel doanh thu toàn sàn. Sự kiện có thể đánh dấu **Flash Sale** (số suất = số lượng shop cam kết khi đề cử).

### Cấu hình (biến môi trường, tùy chọn)
| Biến | Ý nghĩa |
|---|---|
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SSL=1` | Gửi email đặt lại mật khẩu / xác minh |
| `SMS_WEBHOOK_URL`, `SMS_WEBHOOK_TOKEN` | Gửi OTP (nhận JSON `{"to","message"}`; tự nối nhà cung cấp SMS bạn dùng) |
| `APP_BASE_URL` | Địa chỉ gốc đưa vào liên kết trong email (VD `https://shop.example.com`) |
| `SHOW_DEV_LINKS=1` hoặc `FLASK_DEBUG=1` | Khi chưa cấu hình SMTP/SMS: hiện liên kết đặt lại / mã OTP trên màn hình để thử nghiệm. **Không bật khi chạy thật.** |
| `COIN_EARN_PERCENT` (mặc định 1), `COIN_MAX_PERCENT` (mặc định 50) | % xu thưởng và % tối đa giá trị hàng được trả bằng xu |

### Quy tắc tiền cần biết
- Voucher sàn, freeship và xu do **sàn tài trợ**: khách trả ít hơn nhưng hoa hồng và tiền thực nhận của shop **không đổi**. Admin xem chi phí này ở `Công cụ → Voucher sàn`.
- Giảm giá combo do **shop chịu** (giống voucher của shop).
- Hủy đơn sẽ hoàn xu đã dùng, trả lại lượt voucher sàn và trả lại suất Flash Sale.
- Giới hạn tốc độ (đăng nhập, quên mật khẩu, OTP, chat, báo cáo) lưu trong bộ nhớ của từng tiến trình; nếu chạy nhiều worker cần dùng Redis để chia sẻ.

## 5. Trung tâm xu & giao diện mới (v6)
**Trung tâm xu** (`/account/coins`, nút xu nổi ở góc phải, cửa sổ chào 1 lần/ngày ở trang chủ):
- **Thử thách 7 ngày:** mỗi ngày mua hàng từ 100.000 đ được 1 ô (đơn phải *giao thành công*). Đủ 3 / 5 / 7 ô nhận xu. Không có điểm danh miễn phí.
- **Nhiệm vụ gắn với giá trị thật:** xác minh email + SĐT (1 lần), đánh giá có ảnh (≥ 15 ký tự), mua lần đầu tại shop mới, mua hàng Flash Sale — đều có giới hạn theo tuần/tháng.
- **Ngân sách xu mỗi ngày** toàn sàn: hết ngân sách thì khách không nhận thêm quà tự động tới hôm sau.
- **Admin** (`/admin/tools?tab=coins`): chỉnh mọi mức thưởng/giới hạn/ngân sách, cấp hoặc trừ xu thủ công (có lý do, ghi nhật ký, báo cho khách).
- Quà do máy chủ tự tính; trình duyệt không thể tự báo kết quả.

**Giao diện:** `static/css/theme.css` (màu thương hiệu, hero nhiều slide, thẻ thử thách, danh mục dạng biểu tượng, hiệu ứng thẻ sản phẩm, footer). Muốn đổi màu chủ đạo, sửa các biến ở đầu file này.

## 6. Thanh toán VietQR + SePay và xác minh OTP SMS thật (v6.1 nâng cấp)

### Mô hình tiền
- Mini Shop nhận tiền vào **một tài khoản ngân hàng chung** đã liên kết SePay. QR được tạo riêng theo từng đơn con (mỗi shop một đơn), gồm đúng số tiền `payment.amount` và nội dung `MINISHOP<order_id>`.
- SePay gửi webhook về `/payment/bank/webhook`. Backend xác thực `Authorization: Apikey ...`, kiểm tra tài khoản nhận, giao dịch tiền vào, mã đơn, số tiền và ID giao dịch chống ghi nhận trùng.
- Khi đơn giao thành công, cơ chế hoa hồng hiện có tạo `commission_records` và cộng phần thực nhận vào `seller_wallet`. Admin duyệt yêu cầu rút tiền của shop. **Bản này không tự chuyển tiền từ ngân hàng sang tài khoản shop và không phải split settlement.**

### Cấu hình VietQR + SePay
1. Sao chép `.env.example` thành `.env`, điền `BANK_ID`, `BANK_ACCOUNT_NO`, `BANK_ACCOUNT_NAME`. Đây là tài khoản nhận tiền chung của sàn.
2. Tạo tài khoản SePay, liên kết đúng tài khoản ngân hàng trên, tạo webhook sự kiện tiền vào.
3. Đặt URL webhook là `https://TEN-MIEN-CONG-KHAI/payment/bank/webhook`. Khi chạy thử trên máy cá nhân, có thể dùng URL HTTPS ngrok đang hoạt động.
4. Chọn phương thức xác thực **API Key**, nhập một API key riêng và lưu đúng giá trị đó vào `SEPAY_API_KEY` trong `.env`. Không chọn webhook không xác thực.
5. Chạy lại Flask. Đặt một đơn BANK_QR, quét QR và chuyển đúng số tiền, giữ nguyên nội dung `MINISHOP...`. Kiểm tra lịch sử webhook trên SePay và trạng thái thanh toán trong chi tiết đơn.
6. Thử webhook mô phỏng trước, sau đó chuyển thử số tiền nhỏ trên tài khoản thật. Không đánh dấu thanh toán bằng thao tác ở trình duyệt.

### Cấu hình OTP bằng eSMS
1. Đăng ký eSMS, hoàn thành cấu hình Brandname/template và nạp số dư SMS theo yêu cầu nhà cung cấp.
2. Điền `SMS_PROVIDER=esms`, `ESMS_API_KEY`, `ESMS_SECRET_KEY`, `ESMS_BRANDNAME` trong `.env`.
3. Người dùng vào Tài khoản → Xác minh số điện thoại → Gửi OTP. eSMS tự sinh và gửi mã; website gọi CHECKCODE để xác minh. Website không lưu mã OTP dạng rõ.
4. Đặt hàng bị chặn nếu số điện thoại chưa được xác minh. Nếu người dùng đổi số điện thoại, phải xác minh lại số mới.

### Lưu ý bảo mật và vận hành
- Không đưa API key/secret vào HTML, JavaScript, GitHub hoặc gửi công khai. `.env` đã được thêm vào `.gitignore`.
- `FLASK_DEBUG=0` và `SHOW_DEV_LINKS=0` khi chạy thật; không dùng mã OTP hiển thị trên màn hình trong môi trường production.
- Webhook phải dùng HTTPS, API Key/HMAC, kiểm tra đúng số tiền và tài khoản nhận. Giao dịch sai số tiền hoặc tiền chuyển thừa được lưu thành sự kiện cần admin đối soát, không tự đánh dấu đơn đã thanh toán.
- VietQR chỉ tạo thông tin chuyển khoản. SePay mới là thành phần theo dõi biến động số dư và gửi webhook; cần tài khoản ngân hàng liên kết và gói/dịch vụ phù hợp của nhà cung cấp.
- Tài khoản chung là mô hình thu hộ/đối soát nội bộ cho bản Mini Shop. Nếu vận hành thương mại thật, cần làm rõ điều kiện pháp lý, hợp đồng với ngân hàng/cổng thanh toán và cơ chế chi trả cho người bán; không nên coi ví nội bộ là tài khoản tiền gửi hoặc tự động chia tiền ngân hàng.

