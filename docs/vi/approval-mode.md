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

## Hai danh sách: core và theo mùa
Danh sách duyệt trong app không phải chỗ an toàn: đổi cài đặt nội dung, tạo lại hồ sơ hay cài lại app đều có thể
xoá nó. Danh sách của gia đình là `approved.json` trong thư mục dữ liệu; app chỉ hiển thị.
- **core**: duyệt quanh năm.
- **theo mùa**: chỉ duyệt quanh một dịp lễ (15 dịp trong danh sách cứng ở `criteria.md` mục "Ngày lễ": Tết, Trung thu, 1/6,
  20/11, Giáng sinh, Phục sinh, Vu Lan (chỉ phần biết ơn cha mẹ), khai giảng, mùa hè…; ngày trong `src/ytkids/seasons.py`, ngày âm lịch tính theo giờ Việt Nam). Hết mùa, lượt
  duyệt kế tiếp gỡ chúng khỏi app; video vẫn được ghi là đạt, năm sau duyệt lại không cần chấm lại. Tắt một dịp
  bằng `profile.seasons.off`, ví dụ `["christmas"]`. Halloween không có mùa; mặt tối của các dịp lễ (cô hồn,
  Krampus, cờ bạc, pháo nổ) không bao giờ được duyệt.

Lệnh: `ytkids seasons` (dịp đang mở hoặc trong 4 tuần tới) → `ytkids seasonal SEASON` (video về dịp đó trên các
kênh tin cậy) → `review-tiles` → `judge` có `"season": "SEASON"` cho mỗi video đạt theo mùa → `approve`.
Trong mùa chỉ từ của chính dịp đó được qua bước lọc tiêu đề ("christmas", "santa"); mọi cổng khác giữ nguyên.

## App mất danh sách, khôi phục và sao lưu
- `ytkids recheck` so bản xem trước của app với sổ. Nếu thấy dưới 20% số video đáng lẽ được duyệt (khi có từ 20
  video trở lên), lệnh in cảnh báo: báo phụ huynh, rồi `ytkids restore` duyệt lại các video thiếu, không chấm lại.
- `ytkids backup [DIR]` giữ ảnh chụp hằng ngày trong `<data>/backups` (30 ngày) và chép các quyết định sang DIR
  hoặc `profile.backup_dir`: bản mới nhất ở ngay thư mục đó, ảnh chụp theo ngày trong `history/` (30 ngày). Trỏ nó
  vào một thư mục đồng bộ đám mây, ví dụ **Google Drive for desktop** trên Mac:
  `"backup_dir": "~/Library/CloudStorage/GoogleDrive-<tài khoản>/My Drive/ytkids-backup"`, app Drive tự tải lên,
  không thêm thư viện. (Nếu thư mục là repo git thì cũng commit và push: khi đó dùng repo **riêng tư** riêng,
  không bao giờ dùng repo này.) `ytkids backup-restore DIR` chép bản sao lưu (thư mục đó hoặc một ngày trong
  `history/`) về thư mục dữ liệu mới.
