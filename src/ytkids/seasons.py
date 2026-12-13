"""Seasons and holidays (Vietnam): when seasonal videos may be approved, and what they are about.

Outside its window a holiday's words stay on the approval skip list (approve.SKIP: "santa", "christmas",
"lunar"...); inside it they are let through the title screen, and every other gate still applies. A video judged
for a season goes on the seasonal list and is withdrawn from the app when the window closes (it stays judged
good: the next year it is approved again without a new judgment). Halloween has no window: blocked all year.

Lunar dates: Ho Ngoc Duc's algorithm (public, Vietnam time zone UTC+7), no extra dependency.
"""
import datetime as dt
import math
import re

from . import config

# The hard allowlist (parent decision 13/12/2026): only these holidays have a season. Any other holiday has none:
# its videos are judged like any video and its words are not let through.
# id: (Vietnamese name, date, days before, days after, topic words)
# date: ("solar"|"lunar", month, day) | ("easter",) | ("nth", month, weekday 0=Mon, n)
SEASONS = {
    "new_year": ("Tết Dương lịch", ("solar", 1, 1), 4, 2, r"new year|năm mới|countdown|đếm ngược"),
    "tet": ("Tết Nguyên đán", ("lunar", 1, 1), 21, 14,
            r"tết|lunar new year|chinese new year|năm mới|bánh chưng|bánh tét|lì xì|hoa đào|hoa mai|con giáp|"
            r"múa lân|lion dance|ông công|ông táo|chúc tết|happy new year"),
    "women_day": ("Quốc tế Phụ nữ 8/3", ("solar", 3, 8), 7, 1, r"8/3|8 tháng 3|phụ nữ|women'?s day|tặng mẹ|tặng bà|tặng cô"),
    "hung_kings": ("Giỗ Tổ Hùng Vương", ("lunar", 3, 10), 7, 1, r"hùng vương|giỗ tổ|bánh chưng|bánh giầy|bánh giày|lang liêu"),
    "easter": ("Phục sinh", ("easter",), 10, 1,
               r"easter|phục sinh|trứng phục sinh|egg hunt|easter bunny|thỏ phục sinh|tô màu trứng"),
    "earth_day": ("Ngày Trái Đất", ("solar", 4, 22), 7, 1,
                  r"earth day|ngày trái đất|trồng cây|plant a tree|recycl|tái chế|phân loại rác|save water|tiết kiệm nước"),
    "mothers_day": ("Ngày của Mẹ", ("nth", 5, 6, 2), 7, 1, r"mother'?s day|ngày của mẹ|tặng mẹ|thiệp mẹ|i love (you )?mom"),
    "children_day": ("Quốc tế Thiếu nhi 1/6", ("solar", 6, 1), 7, 1, r"thiếu nhi|1/6|1 tháng 6|children'?s day"),
    "fathers_day": ("Ngày của Cha", ("nth", 6, 6, 3), 7, 1, r"father'?s day|ngày của (cha|bố)|tặng bố|i love (you )?dad"),
    "summer": ("Mùa hè", ("solar", 6, 1), 0, 91, r"mùa hè|summer|đi biển|bãi biển|beach|bơi|swim|kem|ice cream"),
    "vu_lan": ("Vu Lan (biết ơn mẹ)", ("lunar", 7, 15), 7, 1, r"vu lan|bông hồng cài áo|ơn mẹ|cha mẹ|thương mẹ|mother"),
    "back_to_school": ("Khai giảng", ("solar", 9, 5), 14, 3, r"khai giảng|back to school|first day of school|đến trường|đi học"),
    "mid_autumn": ("Tết Trung thu", ("lunar", 8, 15), 14, 1,
                   r"trung thu|mid.?autumn|moon festival|lồng đèn|đèn lồng|đèn ông sao|lantern|chị hằng|chú cuội|"
                   r"bánh trung thu|mooncake|rước đèn|múa lân|lion dance"),
    "teachers_day": ("Ngày Nhà giáo 20/11", ("solar", 11, 20), 7, 1, r"nhà giáo|20/11|thầy cô|cô giáo|teacher'?s'? day"),
    "christmas": ("Giáng sinh", ("solar", 12, 25), 24, 1,
                  r"christmas|xmas|santa|giáng sinh|noel|jingle bells?|reindeer|tuần lộc|snowman|người tuyết|"
                  r"cây thông|christmas tree|merry"),
}
# The denylist: never approved, any day. The dark side of allowed holidays, and holidays that are bad for a small
# child as a whole (death, horror, pranks, romance, shopping, alcohol). Halloween is in approve.SKIP and rules.py.
ALWAYS_SKIP = re.compile(
    r"cô hồn|xá tội vong nhân|ma quỷ|hungry ghost|krampus|grinch|scary santa|evil santa|santa prank|bầu cua|"
    r"đánh bài|cờ bạc|pháo nổ|firecrackers?|crucifixion|đóng đinh|"
    r"day of the dead|d[íi]a de (los )?muertos|friday the 13|thứ sáu ngày 13|walpurgis|april fool|cá tháng tư|"
    r"valentine|thất tịch|black friday|cyber monday|(11\.11|12\.12) ?sale|siêu sale|st\.? patrick|saint patrick|"
    r"oktoberfest|guy fawkes|bonfire night|tết thanh minh|lễ thanh minh|squid game|five nights at freddy|\bfnaf\b|"
    r"poppy playtime", re.I)


# --- lunar calendar (Ho Ngoc Duc) ---
def _jd(d, m, y):
    a = (14 - m) // 12
    y, m = y + 4800 - a, m + 12 * a - 3
    return d + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def _date(jd):
    a = jd + 32044
    b = (4 * a + 3) // 146097
    c = a - b * 146097 // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return dt.date(b * 100 + d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1)


def _new_moon(k):
    t, dr = k / 1236.85, math.pi / 180
    t2, t3 = t * t, t * t * t
    jd = 2415020.75933 + 29.53058868 * k + 0.0001178 * t2 - 0.000000155 * t3
    jd += 0.00033 * math.sin((166.56 + 132.87 * t - 0.009173 * t2) * dr)
    m = 359.2242 + 29.10535608 * k - 0.0000333 * t2 - 0.00000347 * t3
    mpr = 306.0253 + 385.81691806 * k + 0.0107306 * t2 + 0.00001236 * t3
    f = 21.2964 + 390.67050646 * k - 0.0016528 * t2 - 0.00000239 * t3
    c = (0.1734 - 0.000393 * t) * math.sin(m * dr) + 0.0021 * math.sin(2 * dr * m)
    c -= 0.4068 * math.sin(mpr * dr) - 0.0161 * math.sin(dr * 2 * mpr)
    c -= 0.0004 * math.sin(dr * 3 * mpr)
    c += 0.0104 * math.sin(dr * 2 * f) - 0.0051 * math.sin(dr * (m + mpr))
    c -= 0.0074 * math.sin(dr * (m - mpr)) - 0.0004 * math.sin(dr * (2 * f + m))
    c -= 0.0004 * math.sin(dr * (2 * f - m)) - 0.0006 * math.sin(dr * (2 * f + mpr))
    c += 0.0010 * math.sin(dr * (2 * f - mpr)) + 0.0005 * math.sin(dr * (2 * mpr + m))
    delta = (0.001 + 0.000839 * t + 0.0002261 * t2 - 0.00000845 * t3 - 0.000000081 * t * t3 if t < -11
             else -0.000278 + 0.000265 * t + 0.000262 * t2)
    return jd + c - delta


def _new_moon_day(k, tz=7):
    return math.floor(_new_moon(k) + 0.5 + tz / 24)


def _sun_longitude(day, tz=7):
    t = (day - 0.5 - tz / 24 - 2451545.0) / 36525
    t2, dr = t * t, math.pi / 180
    m = 357.52910 + 35999.05030 * t - 0.0001559 * t2 - 0.00000048 * t * t2
    l0 = 280.46645 + 36000.76983 * t + 0.0003032 * t2
    dl = (1.914600 - 0.004817 * t - 0.000014 * t2) * math.sin(dr * m)
    dl += (0.019993 - 0.000101 * t) * math.sin(dr * 2 * m) + 0.000290 * math.sin(dr * 3 * m)
    lon = (l0 + dl) * dr
    lon -= 2 * math.pi * math.floor(lon / (2 * math.pi))
    return math.floor(lon / math.pi * 6)


def _month11(y, tz=7):
    k = math.floor((_jd(31, 12, y) - 2415021) / 29.530588853)
    nm = _new_moon_day(k, tz)
    return _new_moon_day(k - 1, tz) if _sun_longitude(nm, tz) >= 9 else nm


def _leap_offset(a11, tz=7):
    k = math.floor((a11 - 2415021.076998695) / 29.530588853 + 0.5)
    i, arc = 1, _sun_longitude(_new_moon_day(k + 1, tz), tz)
    while True:
        last, i = arc, i + 1
        arc = _sun_longitude(_new_moon_day(k + i, tz), tz)
        if arc == last or i >= 14:
            return i - 1


def lunar_to_solar(day, month, year, tz=7):
    """Day `day` of lunar month `month` (not the leap one) of lunar year `year` -> datetime.date"""
    a11, b11 = (_month11(year - 1, tz), _month11(year, tz)) if month < 11 else (_month11(year, tz), _month11(year + 1, tz))
    k = math.floor(0.5 + (a11 - 2415021.076998695) / 29.530588853)
    off = (month - 11) % 12
    if b11 - a11 > 365 and off >= _leap_offset(a11, tz):
        off += 1
    return _date(_new_moon_day(k + off, tz) + day - 1)


# --- windows ---
def easter(year):
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return dt.date(year, month, (h + l - 7 * m + 33 * month + 19) % 32)


def day_of(sid, year):
    when = SEASONS[sid][1]
    if when[0] == "easter":
        return easter(year)
    if when[0] == "nth":  # e.g. second Sunday of May
        _, m, weekday, n = when
        first = dt.date(year, m, 1)
        return first + dt.timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))
    kind, m, d = when
    return lunar_to_solar(d, m, year) if kind == "lunar" else dt.date(year, m, d)


def window(sid, today=None):
    """(first, last) day of the window that contains `today`, else of the next one."""
    today = today or dt.date.fromisoformat(config.today())
    _, _, before, after, _ = SEASONS[sid]
    for y in (today.year - 1, today.year, today.year + 1):
        day = day_of(sid, y)
        first, last = day - dt.timedelta(before), day + dt.timedelta(after)
        if today <= last:
            return first, last


def enabled():
    """Seasons the family turned on: all, minus profile.seasons.off."""
    off = set((config.profile().get("seasons") or {}).get("off", []))
    return [s for s in SEASONS if s not in off]


def active(today=None):
    """Seasons whose window is open today: [id]"""
    today = today or dt.date.fromisoformat(config.today())
    return [s for s in enabled() if window(s, today)[0] <= today]


def in_season(sid, today=None):
    return sid in active(today)


def topic(sid):
    return re.compile(SEASONS[sid][4], re.I)


def let_through(title, today=None):
    """The title with the words of the open seasons taken out, for the skip list. -> str"""
    for s in active(today):
        title = topic(s).sub(" ", title)
    return title


def upcoming(days=28, today=None):
    """Seasons opening within `days` or open now: [{id, name, first, last, open}] for reminders."""
    today = today or dt.date.fromisoformat(config.today())
    out = []
    for s in enabled():
        first, last = window(s, today)
        if (first - today).days <= days:
            out.append({"id": s, "name": SEASONS[s][0], "first": first.isoformat(), "last": last.isoformat(),
                        "open": first <= today})
    return sorted(out, key=lambda r: r["first"])
