# Tiêu chí duyệt video

[English](../en/criteria.md) · Tiếng Việt

Tiêu chí mặc định cho trẻ mầm non (2–4 tuổi). Hồ sơ riêng của bé (tên, tuổi, ngôn ngữ được xem, mục
tiêu học) nằm trong `profile.json` ở thư mục dữ liệu, không nằm trong repo. Claude tra cứu tài liệu này
theo từng mục qua tool MCP `search_rules`, nên mỗi mục nên tự đứng được.

## Nguyên tắc: chặn nhầm còn hơn bỏ sót
Không có mục "cần phụ huynh xem" – phân vân là CHẶN. Chặn nhầm thì mất một video hay; để lọt thì bé
xem nội dung xấu. Phụ huynh luôn gỡ chặn được. Các trường hợp sau đều CHẶN:
- Không chắc qua được cổng nào bên dưới (kể cả chỉ nghi ngờ từ ảnh bìa).
- Livestream (không soi trước được).
- Dài hơn 20 phút, TRỪ kênh giáo dục chính chủ (Ms Rachel, Numberblocks… đăng tổng hợp dài là bình
  thường, nhưng vẫn soi ảnh bìa/tiêu đề) và **video học tập** (dạy chữ cái, ghép vần, dấu thanh, đếm
  số, phonics…) ở mọi kênh: dạy trẻ phải đọc chậm, lặp nhiều nên video dài là bình thường. Video học
  tập vẫn phải qua mọi cổng bên dưới.
- Kênh giả mạo/fan: tên giống kênh chính hãng (Numberblocks Reverse, ASMR, giọng AI).
- Không đủ thông tin (mô tả trống, tiêu đề mơ hồ).
- Người thật hoá trang có thể làm trẻ 2 tuổi sợ (Grinch…).

## Cổng bắt buộc (trượt 1 cổng = CHẶN)
1. **Ngôn ngữ:** chỉ các ngôn ngữ trong `profile.languages` (mặc định tiếng Việt, tiếng Anh). Có
   lời/phụ đề/tiêu đề ngôn ngữ khác → chặn. Xem mục "Kiểm tra ngôn ngữ".
2. **Không giật gân, rùng rợn:** ma, quái vật, zombie, máu, tai nạn, bắt cóc, khóc thét, hù doạ,
   tiêu đề VIẾT HOA/!!!/😱, ảnh bìa mặt hoảng sợ hoặc biểu cảm cường điệu.
3. **Không brain rot:** Skibidi, meme/nhân vật AI vô nghĩa (Italian brainrot…), cắt cảnh liên tục,
   âm thanh chói, màu nhấp nháy, nội dung lặp vô nghĩa (lặp để dạy – đọc đi đọc lại một chữ, một âm, một số – KHÔNG tính là
   brain rot), video AI tạo hàng loạt không có nội dung học.
4. **Thuần phong mỹ tục:** không hôn/yêu đương, không hỗn với người lớn, không hài vệ sinh/bẩn thỉu,
   không nói tục.
5. **An toàn:** không bạo lực/đánh nhau, không chơi khăm, không hành vi nguy hiểm dễ bắt chước (leo
   trèo, nghịch lửa, nuốt đồ vật, tiêm chích giả).
6. **Không Elsagate:** siêu anh hùng/công chúa/nhân vật nổi tiếng bị chế lại, người lớn hoá trang
   trong tình huống lạ.
7. **Không thương mại:** đập hộp đồ chơi, quảng cáo, khoe đồ, **trailer/teaser/clip quảng bá phim**.
8. **Không Halloween:** mọi video Halloween, kể cả loại vui: bí ngô khắc mặt, hoá trang, trick or
   treat, ma/phù thuỷ/bộ xương/zombie, "Lễ hội ma".
9. **Không siêu nhân:** mọi video siêu nhân/siêu anh hùng (Người Nhện, Siêu Nhân Gao, Power Rangers,
   Ultraman, PJ Masks…), kể cả bản chính chủ, không chỉ bản chế lại. Nhìn cả ảnh bìa: nhân vật đeo mặt
   nạ, mặc áo choàng siêu anh hùng → CHẶN.
10. **Không phim hoạt hình** (phụ huynh chọn 11/12/2026): phim/series hoạt hình kể chuyện, giải trí
   (Heo Peppa, Bluey, Tom và Jerry, Đội chó cứu hộ, Doraemon, Masha, Disney/Pixar…), từng tập, tuyển tập
   và phim hoạt hình chiếu rạp → CHẶN, dù tiêu đề ghi gì: xét bằng ảnh bìa và ảnh dọc video. Được giữ:
   video hoạt hình **dạy học** mà mục đích chính là dạy chữ, số, phonics, màu, hình (Numberblocks,
   Alphablocks, bài hát bảng chữ cái/đếm số). Phân vân (truyện có đếm vài số) → CHẶN.

## Kiểm tra ngôn ngữ
- Tiêu đề/tags có chữ viết hoặc từ đặc trưng của ngôn ngữ khác (Hindi, Thái, Hàn, Nhật, Trung, Ả Rập,
  Nga, Tây Ban Nha, Bồ Đào Nha, Indonesia…) → cờ `lang_xx` → CHẶN.
- Lời thoại: lấy phụ đề nhận dạng giọng nói gốc (không có thì phụ đề kênh tự làm), chọn 3 câu – câu
  đầu, 1 câu ngẫu nhiên ở giữa, câu cuối – và đoán ngôn ngữ từng câu (`lang_sample`).
  - Có câu ra ngôn ngữ khác → `lang_xx` → CHẶN.
  - Không câu nào ra ngôn ngữ được phép, kể cả video không lời/không phụ đề → `lang_unknown` → CHẶN.
  - Kênh đã duyệt (status `ok`): không xác định được thì coi là ngôn ngữ của kênh → `lang_from_channel`,
    không chặn vì lý do này. Ngôn ngữ khác vẫn chặn.
- Không dùng mã ngôn ngữ YouTube tự đoán (thử 09/12/2026: nhạc tiếng Việt bị đoán "en", bài Ms Rachel
  bị đoán "nl"). Phụ đề máy có thể nghe nhầm – vẫn chặn theo nguyên tắc chặn nhầm còn hơn bỏ sót.

## Cờ tự động
| Cờ | Ý nghĩa | Xử lý |
|---|---|---|
| `bad_chapter:…` | mục lục chương có đoạn Halloween/rùng rợn | CHẶN (kể cả kênh chính chủ) |
| `cat_<nhóm>` | tiêu đề thuộc một nhóm nội dung (bảng bên dưới) | theo mức của nhóm |
| `livestream` | đang/sắp phát trực tiếp | CHẶN |
| `over_20_min` | dài hơn 20 phút | CHẶN trừ kênh chính chủ và video học tập |
| `long_no_chapters` | > 20 phút, không mục lục | kênh chính chủ / video học tập: soi kỹ ảnh bìa/tiêu đề |
| `not_made_for_kids` | không đánh dấu cho trẻ em | soi kỹ; phân vân thì CHẶN |
| `lang_xx` | ngôn ngữ ngoài danh sách được phép | CHẶN |
| `lang_unknown[:no_speech]` | không xác định được ngôn ngữ | CHẶN |
| `lang_from_channel` | kênh `ok`, coi là ngôn ngữ của kênh | không chặn vì lý do này |
| `lang_unknown:caption_error` | YouTube không trả lời khi tải phụ đề (không phải "không có phụ đề") | chưa chấm: không lưu kết luận, lượt sau xét lại |
| `no_subtitles` | không có phụ đề | đi kèm một trong hai cờ trên |
| `bad_speech:…` | lời thoại có từ Halloween/rùng rợn | đọc đoạn trích, bỏ dương tính giả ("bí ngô" rau củ), còn lại CHẶN |
| `bulk_upload:N_in_7_days` | ≥ 14 video/7 ngày | nghi video AI → chặn cả kênh |
| `new_channel_daily:…` | kênh < 1 năm, ≥ 1 video/ngày | nghi video AI → chặn cả kênh |

## Nhóm nội dung
`ytkids.rules` tự dò tiêu đề, gắn cờ `cat_<nhóm>`:

| Nhóm | Mức | Ví dụ từ khoá |
|---|---|---|
| `scary` rùng rợn | nặng | zombie, ma quái, quái vật, bộ xương, đáng sợ, spooky, scary |
| `violence` bạo lực | nặng | đánh nhau, súng, kiếm, trừng phạt, hình phạt, fight, gun, kill |
| `dangerous` nguy hiểm dễ bắt chước | nặng | chơi khăm, troll, nghịch lửa, prank, dare, slime ăn được |
| `elsagate` | nặng | ≥ 2 nhân vật siêu anh hùng/công chúa trong 1 tiêu đề |
| `adult` người lớn/tuổi teen | nặng | crush, hẹn hò, bạn gái, nụ hôn, girlfriend, dating |
| `superhero` siêu nhân | vừa | siêu nhân, người nhện, superman, batman, superhero, power rangers, ultraman, pj masks |
| `cartoon` phim hoạt hình | vừa | phim hoạt hình, hoạt hình, cartoon, anime, full episodes, heo peppa, bluey, tom và jerry, doraemon, disney – trừ khi tiêu đề là bài học (numberblocks, alphablocks, abc, phonics, đếm, học, dạy bé) |
| `trailer` trailer phim | vừa | trailer, teaser, sneak peek, official clip, phim chiếu rạp |
| `halloween` Halloween nhẹ | vừa | halloween, bí ngô, phù thuỷ, trick or treat |
| `distress` giật gân cảm xúc | vừa | khóc, bị ốm, tiêm, lạc mẹ, bị bỏ rơi, sick, boo boo |
| `consumerism` tiêu dùng | vừa | đập hộp, trứng bất ngờ, kẹo khổng lồ, surprise eggs, mukbang |
| `bad_behavior` hành vi xấu | xem | bé hư, ăn vạ, nói dối, ăn trộm, naughty, bad baby |
| `vlog` | phong cách | vlog, review đồ chơi, toys review, thử thách 24h |
| `brain_rot` | phong cách | skibidi, sigma, rizz, #viral, #trending, #fyp |
| `toilet_humor` vệ sinh câu cười | phong cách | poop, fart, xì hơi, đi ị, toilet |

- **Nặng** → CHẶN video, tính vào tỉ lệ nặng của kênh. **Vừa** → CHẶN video. **Phong cách** → CHẶN
  video, tính vào tỉ lệ phong cách. **Xem** → Claude đọc tiêu đề/ảnh bìa/lời: dạy bé bỏ thói xấu thì
  ĐẠT, cổ vũ thói xấu thì CHẶN.
- Bài dạy bé ("không sợ tiêm", "khóc nhè xấu lắm", "vì sao xì hơi", bài hát đi bô/rửa tay) không bị
  tính vào nhóm cảm xúc/hành vi/vệ sinh.

### Cố ý KHÔNG dò
Thử trên ~50.000 tiêu đề ngày 09/12/2026 thấy bắt nhầm kênh tốt: "challenge/thử thách" (trò chơi học
của Numberblocks, Tép Còi), "battle" (Battle of the Bands), "kiss" (Bluey, Sesame), "unboxing"
(Sesame, CBeebies), "jealous" (bài dạy cảm xúc), viết HOA cả câu và nhiều emoji (VTV7 KIDS,
Numberblocks). Claude vẫn soi bằng mắt.

## Ngày lễ (danh sách cứng, 13/12/2026)
Chỉ các dịp dưới đây có mùa duyệt (`src/ytkids/seasons.py`). Trong mùa, chỉ từ của chính dịp đó được qua bước lọc
tiêu đề; mọi cổng khác giữ nguyên. Dịp không có trong danh sách thì không có mùa: video được chấm như video thường.

| Dịp | Ngày | Mùa duyệt | Vẫn chặn trong mùa |
|---|---|---|---|
| Tết Dương lịch | 1/1 | 28/12 – 3/1 | tiệc rượu, tiếng nổ lớn |
| Tết Nguyên đán (gồm ông Công ông Táo, Rằm tháng Giêng) | mùng 1 tháng Giêng âm lịch | 21 ngày trước – 14 ngày sau | bầu cua, đánh bài, pháo nổ, đập hộp lì xì |
| Quốc tế Phụ nữ | 8/3 | 7 ngày trước | |
| Giỗ Tổ Hùng Vương | 10/3 âm lịch | 7 ngày trước | cảnh đánh nhau (cổng bạo lực) |
| Phục sinh | Chủ nhật Phục sinh | 10 ngày trước | đóng đinh, đập hộp trứng socola |
| Ngày Trái Đất | 22/4 | 7 ngày trước | cảnh thảm hoạ |
| Ngày của Mẹ | Chủ nhật thứ 2 tháng 5 | 7 ngày trước | |
| Quốc tế Thiếu nhi | 1/6 | 7 ngày trước | đập hộp quà |
| Ngày của Cha | Chủ nhật thứ 3 tháng 6 | 7 ngày trước | |
| Mùa hè | 1/6 – 31/8 | cả mùa | đuối nước, thử thách nguy hiểm |
| Vu Lan (chỉ phần biết ơn cha mẹ) | 15/7 âm lịch | 7 ngày trước | cô hồn, cúng cô hồn |
| Khai giảng | 5/9 | 14 ngày trước | |
| Trung thu | 15/8 âm lịch | 14 ngày trước | mặt nạ đáng sợ, truyện ma |
| Ngày Nhà giáo VN | 20/11 | 7 ngày trước | |
| Giáng sinh | 25/12 | 1/12 – 26/12 | Krampus, ông già Noel đáng sợ, Santa prank, đập hộp quà |

**Chặn quanh năm** (`seasons.ALWAYS_SKIP`, tiêu đề có tên này không bao giờ được duyệt): Halloween (tiêu chí 8);
cô hồn, xá tội vong nhân, Hungry Ghost (ma); Day of the Dead (cái chết); Krampus (quái vật); thứ Sáu ngày 13,
Walpurgis (kinh dị, phù thuỷ); Cá tháng Tư (prank); Valentine, Thất Tịch (tình yêu đôi lứa); Black Friday,
Cyber Monday, sale 11.11/12.12 (mua sắm); St Patrick's, Oktoberfest (rượu bia); Guy Fawkes, Bonfire Night (đốt
hình nhân); Thanh minh (mồ mả); Squid Game, Five Nights at Freddy's, Poppy Playtime (bạo lực, kinh dị).

## Khi tiêu chí thay đổi: duyệt lại những gì đã cho qua
Luật mới áp cả cho quyết định cũ. Sau mỗi lần đổi tiêu chí, chạy `ytkids reaudit` một lần:
- **Chế độ duyệt nội dung:** mọi video đã duyệt (mọi ngày) được xét lại. Tiêu đề nay trượt luật thì được đánh
  dấu gỡ ngay (và không bao giờ duyệt lại); số còn lại được liệt kê trong `runs/<ngày>/reaudit.json` kèm ảnh bìa
  và ảnh dọc video. Xem lại từng video theo luật mới rồi trả lời bằng `ytkids rejudge FILE.json`
  (`[{"id", "verdict": "pass"|"block", "reason"}]`). Lượt `ytkids recheck` hoặc `approve` kế tiếp bấm huy hiệu để
  gỡ duyệt, các ngày sau cũng tiếp tục cho đến khi xong.
- **Trang chủ:** video đã cho qua ở các lần quét trước mà nay trượt luật được đưa vào hàng chờ chặn, mỗi lượt chặn
  vài video (MCP `reaudit_feed`). Kênh `ok` có tên trượt luật được liệt kê: kiểm tra lại bằng `channel_report`.

## Quy tắc chặn cả kênh
Xét lần lượt:
1. **Chặn ngay, không đếm:** cờ `bulk_upload`/`new_channel_daily`; phong cách kênh trượt cổng (brain
   rot, nhịp dồn dập/nhấp nháy, Shorts dồn dập, Elsagate, ngôn ngữ khác, rượt đuổi/hù doạ, đập hộp,
   **kênh vlog** (vlog gia đình, bé ngôi sao/influencer, review đồ chơi – người thật quay đời sống),
   phần lớn nội dung tuổi teen/người lớn); ≥ 1 video bạo lực/tình dục trá hình hoạt hình thiếu nhi;
   hoặc **tỉ lệ phong cách** (`style_pct` = video `brain_rot`/`toilet_humor`/`vlog` / tổng video) ≥ 3%.
2. **Tỉ lệ nặng** (`severe_pct` = video thuộc nhóm nặng / tổng video của kênh; nhóm vừa không tính):
   - Dưới 3 video nặng → không áp tỉ lệ (kênh nhỏ không bị chặn vì 1–2 video).
   - ≥ 5% → chặn kênh.
   - 2% – dưới 5% → chặn kênh nếu KHÔNG phải kênh giáo dục chính chủ.
   - < 2% → giữ kênh, đưa video xấu vào backlog, chặn dần ≤ 30 video/lượt.
3. **Theo trang chủ của bé:** ≥ 3 video bị chặn của cùng kênh trong 1 lượt quét, hoặc ≥ 10 trong 7
   ngày (`save_verdicts` trả về `channels_to_block`).

**Kênh giáo dục chính chủ** = của nhà sản xuất/đài/tổ chức giáo dục có thương hiệu (Sesame Workshop,
PBS, BBC/CBeebies, Super Simple, Blue Zoo, British Council, VTV7…); không phải kênh đăng lại, lồng
tiếng lại hay sản xuất hàng loạt.

Kênh `ok` vẫn được chấm từng video mới xuất hiện trên trang chủ.

### Số liệu lúc đặt luật (09/12/2026, nặng / phong cách)
Kids TV 6,3% / 10,3% · Kids Tv Vietnam 3,9% / 5,3% · English Tree 2,6% → chặn. Super Simple Songs 2,9%
· TheLearningStation 2,6% · Sesame 2,1% · CBeebies 1,7% · Alphablocks 1,3% · Numberblocks 1,2% · PBS
1,0% · VTV7 KIDS 0,4% → giữ (phong cách 0%). Cocomelon (0,7%), BHMEDIA (1,0%), Pinkfong, Bebefinn,
LiaChaCha chặn theo bước 1 (phong cách xem bằng mắt). Luật cũ "> 10 video xấu là chặn kênh" đã bỏ vì
kênh giáo dục lớn nào cũng có vài chục video Halloween theo mùa.

## Thang chấm chất lượng học (chọn video phát lái đề xuất)
Dựa trên APPROVE (SRI) và Neumann & Herodotou (2020): 4 tiêu chí, mỗi cái 0–2 điểm. Chỉ phát video
qua mọi cổng và ≥ 6/8.
1. **Đúng mục tiêu học** (`profile.learning_goals`): 2 = đúng thứ bé đang học; 1 = có ích chung;
   0 = chỉ giải trí.
2. **Dạy rõ ràng** – nói tên/âm rõ, lặp lại nhiều lần, 1 khái niệm mỗi video.
3. **Nhịp chậm** – ít cắt cảnh, không nhấp nháy, giọng bình tĩnh (AAP: tránh video nhịp nhanh); đoán
   từ ảnh bìa, tiêu đề, loại kênh và `words_per_min` (< 100 chậm, > 160 dồn dập; bài hát nới tay).
4. **Tương tác** – đọc lời: hỏi rồi ngừng chờ bé trả lời, mời bé làm theo (hát, chỉ, đếm).

## Kết quả mỗi video
`pass` (ĐẠT) hoặc `block` (CHẶN) + lý do một dòng bằng ngôn ngữ trả lời của phụ huynh
(`profile.reply_language`). Video ĐẠT không cần chất lượng học cao – chỉ cần qua mọi cổng; video giải
trí sạch, nhịp vừa phải là ĐẠT.
