# youtube-kids-review

[English](README.md) · Tiếng Việt

Plugin cho Claude Code: **mỗi ngày duyệt trang chủ YouTube Kids** của bé theo tiêu chí của gia đình,
chặn video/kênh không đạt, và phát vài video học tốt để YouTube Kids đề xuất thêm nội dung tương tự.
Làm cho gia đình nói tiếng Việt và tiếng Anh; ngôn ngữ và mục tiêu học chỉnh được.

- **Tiêu chí rõ ràng:** chỉ ngôn ngữ được phép, không Halloween/rùng rợn, không brain rot, không bạo
  lực, chơi khăm, Elsagate hay đập hộp – và *chặn nhầm còn hơn bỏ sót*. Xem
  [docs/vi/criteria.md](docs/vi/criteria.md).
- **Tự kiểm tra trước:** nhóm nội dung theo tiêu đề, mục lục chương, kiểm tra ngôn ngữ trên 3 câu phụ
  đề (đầu, giữa ngẫu nhiên, cuối), phát hiện kênh đăng hàng loạt/video AI, tỉ lệ rủi ro của kênh.
- **Claude quyết và làm:** skill chấm từng video (ảnh bìa, tiêu đề, cờ), chặn video hoặc cả kênh trên
  youtubekids.com qua Claude in Chrome, và ghi lại mọi thứ.
- **Ít token:** MCP server trả lời gọn từng bước thay vì để Claude đọc nguyên file.

## Cách hoạt động

```
Trang chủ YouTube Kids ──(Claude in Chrome)──▶ id video
        │
        ▼
MCP server "youtube-kids" (src/ytkids)            Claude (skill youtube-kids-review)
  review_feed ── YouTube Data API + yt-dlp ──▶   chấm ĐẠT/CHẶN, tra search_rules
  channel_report, promotion_candidates            chặn trong Chrome, rồi mark_blocked
  save_verdicts, mark_blocked, …  ◀──────────────  phát video tốt, record_picks
        │
        ▼
Thư mục dữ liệu riêng ($YTKIDS_DATA, mặc định ~/.local/share/ytkids) – không bao giờ nằm trong repo
```

Đo trên dữ liệu thật, câu trả lời gọn của các tool giảm 85–95% lượng chữ Claude phải đọc mỗi bước
(38 video ứng viên: 84 nghìn → 13 nghìn ký tự; backlog: 99 nghìn → 4,5 nghìn; tiêu chí: 8,7 nghìn →
1,3 nghìn mỗi mục). Xem [docs/vi/mcp-tools.md](docs/vi/mcp-tools.md). Chế độ chỉ nội dung được duyệt: [docs/vi/approval-mode.md](docs/vi/approval-mode.md).

## Cài đặt

Cần: [Claude Code](https://claude.com/claude-code) có Claude in Chrome, [uv](https://docs.astral.sh/uv/),
khoá YouTube Data API v3 (miễn phí, chỉ đọc dữ liệu công khai).

1. Cài plugin:
   ```
   /plugin marketplace add nhanlagc60299/youtube-kids-review
   /plugin install youtube-kids-review@youtube-kids-review
   ```
2. Tạo thư mục dữ liệu riêng và hồ sơ bé:
   ```
   uvx --from git+https://github.com/nhanlagc60299/youtube-kids-review ytkids init
   ```
   Sửa `~/.local/share/ytkids/profile.json` (tên bé, `languages`, `learning_goals`, `reply_language`).
3. Ghi API key vào `~/.config/ytkids/.env` dạng `YT_API_KEY=...` (hoặc đặt biến môi trường `YT_API_KEY`).
4. Trong Chrome, đăng nhập YouTube Kids ở hồ sơ của bé, rồi nói với Claude: *"duyệt youtube kids"*.
   Muốn chạy hằng ngày thì tạo tác vụ hẹn giờ với câu đó.

Tuỳ chọn: [review-page/index.html](review-page/index.html) là trang cho phụ huynh xem trên điện thoại
(mục đã chặn, nút mở chặn, video đã phát), đăng dưới dạng artifact của Claude; ghi slug vào
`profile.review_page`.

## Quyền riêng tư

Repo chỉ chứa code và tiêu chí. Hồ sơ bé, quyết định về kênh, danh sách đã chặn và các lượt quét nằm
trong thư mục dữ liệu của bạn. API key đọc từ thư mục nhà, không bao giờ in ra. Claude không nhập mật
khẩu, không đổi mức nội dung của YouTube Kids, không xoá lịch sử xem.

## Phát triển

```
uv run --extra mcp python -m unittest discover -s tests   # chạy test
uv run ytkids title "Spiderman Elsa prank"                # thử luật tiêu đề
uv run ytkids scan UCxxxx                                 # tỉ lệ của một kênh
uv run --extra mcp ytkids-mcp                             # MCP server qua stdio
```

Rất hoan nghênh đóng góp – từ khoá cho ngôn ngữ khác, ghi chú về kênh, cách dò tốt hơn. Đọc
[CONTRIBUTING.md](CONTRIBUTING.md).

## Giấy phép

[MIT](LICENSE)
