# Contributing · Đóng góp

[English](#english) · [Tiếng Việt](#tiếng-việt)

## English

Thank you for helping keep small children's feeds clean.

**Good first contributions**
- Keywords for a category or a new language in `src/ytkids/rules.py` / `src/ytkids/language.py`.
- Channel notes in `examples/channels.json` (id, name, `ok`/`block`, one-line reason).
- Translations of `docs/` and fixes to the policy wording.

**Rules of thumb**
1. **Never commit family data.** No profiles, blocked lists, scans, screenshots of a child's feed,
   API keys or account details. `.gitignore` is only a safety net – check `git status` before committing.
2. **Measure false positives.** A keyword that blocks good channels is worse than no keyword. Before a
   rules PR, run `uv run ytkids scan <channel id>` on a few good channels (Sesame Street, Numberblocks,
   a local educational channel) and put the before/after counts in the PR.
3. **Add a test** in `tests/` for every rule change (a title that must match and one that must not).
4. **Keep it small:** stdlib + yt-dlp for the core, the MCP SDK only for the server. Avoid new dependencies.
5. **Bilingual docs:** a change to `docs/en/*` needs the same change in `docs/vi/*` (or say in the PR
   that a translation is needed).

**Workflow**
```
uv run --extra mcp python -m unittest discover -s tests
claude plugin validate .
```
Open a PR describing the behavior change and the measured effect.

## Tiếng Việt

Cảm ơn bạn đã góp sức giữ trang chủ của các bé sạch sẽ.

**Đóng góp dễ bắt đầu**
- Từ khoá cho một nhóm nội dung hoặc ngôn ngữ mới trong `src/ytkids/rules.py` / `src/ytkids/language.py`.
- Ghi chú kênh trong `examples/channels.json` (id, tên, `ok`/`block`, lý do một dòng).
- Dịch `docs/` và sửa câu chữ của tiêu chí.

**Nguyên tắc**
1. **Không bao giờ commit dữ liệu gia đình.** Không hồ sơ bé, danh sách chặn, lượt quét, ảnh chụp
   trang chủ của bé, API key hay thông tin tài khoản. `.gitignore` chỉ là lưới an toàn – xem
   `git status` trước khi commit.
2. **Đo bắt nhầm.** Từ khoá chặn nhầm kênh tốt còn tệ hơn không có. Trước khi gửi PR về luật, chạy
   `uv run ytkids scan <id kênh>` trên vài kênh tốt (Sesame Street, Numberblocks, một kênh giáo dục
   Việt) và ghi số trước/sau vào PR.
3. **Thêm test** trong `tests/` cho mỗi thay đổi luật (một tiêu đề phải khớp, một tiêu đề không được khớp).
4. **Giữ gọn:** phần lõi chỉ dùng thư viện chuẩn + yt-dlp, SDK MCP chỉ cho server. Tránh thêm thư viện.
5. **Tài liệu song ngữ:** sửa `docs/en/*` thì sửa cả `docs/vi/*` (hoặc ghi trong PR là cần dịch).

**Quy trình**
```
uv run --extra mcp python -m unittest discover -s tests
claude plugin validate .
```
Mở PR mô tả thay đổi hành vi và hiệu quả đo được.
