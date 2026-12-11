# Chế độ chỉ nội dung được duyệt

YouTube Kids có hai cách giới hạn nội dung. Plugin hỗ trợ cả hai; đặt `content_mode` trong `profile.json`.

| `content_mode` | Cài đặt YouTube Kids | Claude làm gì |
|---|---|---|
| `preschool` (mặc định) | theo độ tuổi | quét trang chủ, **chặn** video/kênh xấu trên website |
| `approved` | "Chỉ nội dung được phê duyệt" | **duyệt** từng video đã chấm đạt trong app Android |

Vì sao `approved` an toàn hơn: video chưa kiểm duyệt không thể xuất hiện, nên video bị sót cũng không tới
được bé. Đổi lại việc duyệt chậm hơn và chỉ làm được trong app (website không duyệt được).

Quy tắc an toàn (cũng có trong `skills/youtube-kids-review/references/approving.md`):
- phụ huynh tự đăng nhập và mở khu vực phụ huynh; Claude không nhập mật khẩu, passkey hay mã PIN;
- chỉ duyệt từng video, không bao giờ bấm "Approve collection" hay duyệt cả kênh;
- chỉ duyệt video Claude đã tự chấm nội dung (phụ đề, ảnh trong video); kênh tin cậy thôi là chưa đủ;
- Claude không đổi mức nội dung hay cài đặt tài khoản.

Mỗi lượt: `ytkids approve` (lướt app) → `review-tiles` (tra video lạ trên YouTube, lấy phụ đề và ảnh dọc video) →
`judge` (đạt/loại, bắt buộc kèm lý do) → `approve` lại → `recheck` → `report`. Kết quả hiện ở trang duyệt, mục
"Duyệt video trong app": đã duyệt, đã gỡ, không duyệt, kèm lý do.
Khi tiêu chí thay đổi, `ytkids reaudit` → `rejudge` xét lại mọi video đã duyệt trước đó; lượt lướt kế tiếp gỡ
những video trượt.

Điều khiển app: chạy YouTube Kids trong máy ảo Android (BlueStacks Desktop dùng được), Claude đọc màn hình
dạng chữ qua ADB (`uiautomator dump`), ít tốn token hơn ảnh chụp nhiều. Một MCP điều khiển di động như
[mobile-mcp](https://github.com/mobile-next/mobile-mcp) cũng làm được việc này.
