# Các tool MCP

[English](../en/mcp-tools.md) · Tiếng Việt

Server `youtube-kids` (`src/ytkids/mcp_server.py`, thư viện MCP Python chính thức bản 2.x, stdio).
Plugin khởi động nó bằng `uv run --extra mcp ytkids-mcp`.

## Vì sao cần server, vì sao trả lời gọn
Trước đây mỗi lượt Claude đọc nguyên file: danh sách video kèm phụ đề, backlog 500 mục, toàn bộ tiêu
chí. Giờ mỗi tool chỉ trả đúng thứ bước hiện tại cần, chi tiết thì hỏi thêm khi cần:

| Bước | Trước (đọc file) | Tool | Sau |
|---|---|---|---|
| video ứng viên (38) | 84 nghìn ký tự | `promotion_candidates` | 13 nghìn |
| backlog | 99 nghìn ký tự | `blocking_queue(30)` | 4,5 nghìn |
| tiêu chí | 8,7 nghìn ký tự | `search_rules(query)` | 1,3 nghìn mỗi mục |

Claude Code còn hoãn nạp mô tả tool MCP (Tool Search): 16 mô tả (~8 nghìn ký tự) chỉ được nạp khi
Claude tìm tới tool, nên phiên nào không dùng thì không tốn.

Nguyên tắc khi thêm tool: ít tool, mỗi tool một việc trọn vẹn (không phải mỗi file một tool); mô tả
ngắn, nói rõ khi nào gọi; mặc định trả dòng gọn, có tool riêng để xem chi tiết; gắn
`readOnlyHint`/`openWorldHint` để client tự cho phép các tool chỉ đọc.

## Danh sách tool
| Tool | Loại | Làm gì |
|---|---|---|
| `get_profile` | đọc | tên bé, ngôn ngữ, mục tiêu học, ngôn ngữ trả lời, trang duyệt |
| `search_rules(query, limit)` | đọc | các mục tiêu chí khớp nhất + tên mọi mục |
| `review_feed(video_ids)` | YouTube | kiểm tra trước video trang chủ chưa chấm (≤ 40/lần), kênh mới kèm tỉ lệ |
| `video_details(id, transcript_chars)` | đọc | mô tả, mục lục, cờ đã lưu; phụ đề khi yêu cầu |
| `save_verdicts(verdicts)` | ghi | lưu ĐẠT/CHẶN; trả `channels_to_block` (luật trang chủ) |
| `channel_report(channel_id, max_bad)` | YouTube | mọi video của kênh: tuổi kênh, cờ đăng hàng loạt, tỉ lệ nặng/phong cách, tiêu đề xấu |
| `find_channels(query)` | đọc | tìm kênh đã biết theo id/tên |
| `set_channel(...)` | ghi | thêm/sửa quyết định về kênh |
| `blocking_queue(limit)` | đọc | các mục backlog cần chặn tiếp |
| `blocked_items(query)` | đọc | mọi mục đã chặn (để chặn lại sau "Bỏ chặn video") |
| `mark_blocked(items)` | ghi | ghi các mục đã chặn và kiểm chứng, bỏ khỏi backlog |
| `unmark_blocked(ids)` | ghi | bỏ các mục phụ huynh đã mở chặn |
| `backlog_add(items)` | ghi | xếp hàng video cũ xấu của kênh `ok` |
| `reaudit_feed()` | ghi | sau khi đổi tiêu chí: video trang chủ từng cho qua nay trượt luật → hàng chờ chặn; kênh ok cần xem lại |
| `promotion_candidates(per_channel)` | YouTube | video sạch 2–15 phút từ kênh `promote` + ảnh bìa |
| `record_picks(video_ids)` | ghi | không đề xuất lại các video này |

Tool ghi chỉ đụng thư mục dữ liệu riêng (thay file nguyên khối, không ghi dở). Việc chặn do Claude làm
trong trình duyệt; server không điều khiển YouTube Kids.
