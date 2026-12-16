#!/usr/bin/env python3
"""일본어 지명·역명·건물명을 '일본어 발음 그대로' 한글로 적는다.

규칙(국립국어원 일본어 표기 기준에 맞춤):
- カ·タ행은 첫소리도 거센소리(카, 타)로 적는다 (덴진→텐진, 지요→치요)
- ツ=츠, ン=ㄴ 받침, ッ=ㅅ 받침, 장음(ー, オウ/ウウ의 ウ, オオ의 두 번째 オ)은 적지 않음
- 시·구·초메·역 같은 행정 단위는 따로 붙인다 (후쿠오카시 주오구 다이묘 2초메)

주소 읽기: tools/fukuoka_towns.json (일본우편 주소 데이터의 공식 가타카나 읽기)
역 읽기: 아래 STATIONS 표 (후쿠오카시 지하철·JR·니시테츠)
그 밖의 한자: pykakasi로 읽고, 결과 목록에 unknown으로 남긴다.
"""
import json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOWNS = json.loads((ROOT / "fukuoka_towns.json").read_text())

WARDS_KO = {"東区": "히가시구", "博多区": "하카타구", "中央区": "주오구", "南区": "미나미구",
            "城南区": "조난구", "早良区": "사와라구", "西区": "니시구"}

# ---- 가나 → 한글 ---------------------------------------------------------
CHO, JUNG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ", "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]


def add_jong(s, j):
    if not s:
        return s
    c = s[-1]
    code = ord(c) - 0xAC00
    if 0 <= code < 11172 and code % 28 == 0:
        return s[:-1] + chr(ord(c) + JONG.index(j))
    return s


# (어두, 어중) 표기. 같은 경우는 하나만 쓴다.
BASE = {
    "ア": "아", "イ": "이", "ウ": "우", "エ": "에", "オ": "오",
    "カ": ("가", "카"), "キ": ("기", "키"), "ク": ("구", "쿠"), "ケ": ("게", "케"), "コ": ("고", "코"),
    "ガ": "가", "ギ": "기", "グ": "구", "ゲ": "게", "ゴ": "고",
    "サ": "사", "シ": "시", "ス": "스", "セ": "세", "ソ": "소",
    "ザ": "자", "ジ": "지", "ズ": "즈", "ゼ": "제", "ゾ": "조",
    "タ": ("다", "타"), "チ": ("지", "치"), "ツ": "츠", "テ": ("데", "테"), "ト": ("도", "토"),
    "ダ": "다", "ヂ": "지", "ヅ": "즈", "デ": "데", "ド": "도",
    "ナ": "나", "ニ": "니", "ヌ": "누", "ネ": "네", "ノ": "노",
    "ハ": "하", "ヒ": "히", "フ": "후", "ヘ": "헤", "ホ": "호",
    "バ": "바", "ビ": "비", "ブ": "부", "ベ": "베", "ボ": "보",
    "パ": "파", "ピ": "피", "プ": "푸", "ペ": "페", "ポ": "포",
    "マ": "마", "ミ": "미", "ム": "무", "メ": "메", "モ": "모",
    "ヤ": "야", "ユ": "유", "ヨ": "요",
    "ラ": "라", "リ": "리", "ル": "루", "レ": "레", "ロ": "로",
    "ワ": "와", "ヰ": "이", "ヱ": "에", "ヲ": "오", "ヴ": "부",
}
YOON = {  # 拗音 (어두, 어중)
    "キャ": ("갸", "캬"), "キュ": ("규", "큐"), "キョ": ("교", "쿄"),
    "ギャ": "갸", "ギュ": "규", "ギョ": "교",
    "シャ": "샤", "シュ": "슈", "ショ": "쇼", "シェ": "셰",
    "ジャ": "자", "ジュ": "주", "ジョ": "조", "ジェ": "제",
    "チャ": ("자", "차"), "チュ": ("주", "추"), "チョ": ("조", "초"), "チェ": ("제", "체"),
    "ニャ": "냐", "ニュ": "뉴", "ニョ": "뇨",
    "ヒャ": "햐", "ヒュ": "휴", "ヒョ": "효",
    "ビャ": "뱌", "ビュ": "뷰", "ビョ": "뵤",
    "ピャ": "퍄", "ピュ": "퓨", "ピョ": "표",
    "ミャ": "먀", "ミュ": "뮤", "ミョ": "묘",
    "リャ": "랴", "リュ": "류", "リョ": "료",
    "ファ": "파", "フィ": "피", "フェ": "페", "フォ": "포",
    "ティ": "티", "ディ": "디", "トゥ": "투", "ドゥ": "두",
    "ウィ": "위", "ウェ": "웨", "ウォ": "워", "ヴァ": "바", "ヴィ": "비", "ヴェ": "베", "ヴォ": "보",
}
VOWEL_OF = {}
for k, v in list(BASE.items()) + list(YOON.items()):
    h = v[0] if isinstance(v, tuple) else v
    VOWEL_OF[k] = JUNG[((ord(h[-1]) - 0xAC00) % 588) // 28]


def to_kata(s):
    s = unicodedata.normalize("NFKC", s)
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)


def kana_to_hangul(kana):
    """가타카나/히라가나 한 단어를 한글로. 가나가 아닌 글자는 그대로 둔다."""
    s = to_kata(kana)
    out, i, prev_v, first, prev_k = "", 0, None, True, None
    while i < len(s):
        c = s[i]
        two = s[i:i + 2]
        if two in YOON:
            v = YOON[two]; key = two; i += 2
        elif c in BASE:
            v = BASE[c]; key = c; i += 1
        elif c == "ン":
            out = add_jong(out, "ㄴ"); i += 1; prev_v = None; continue
        elif c == "ッ":
            out = add_jong(out, "ㅅ"); i += 1; prev_v = None; continue
        elif c == "ー":
            i += 1; continue
        else:
            out += c; i += 1; first = True; prev_v = None; continue
        # 장음: オウ·ウウ의 ウ, オオ의 두 번째 オ는 생략
        if key == "ウ" and prev_v in ("ㅗ", "ㅛ", "ㅜ", "ㅠ"):
            continue
        if key == "オ" and prev_k in ("オ", "ド", "ト", "ゴ", "コ", "ホ", "ボ", "ロ", "ヨ", "ショ", "ジョ", "チョ", "キョ", "リョ") and prev_k != "モ":
            continue
        h = v[1] if isinstance(v, tuple) else v  # 첫소리도 거센소리(사용자 요청 2026-12-16)
        out += h
        prev_v = VOWEL_OF.get(key)
        prev_k = key
        first = False
    return out


# ---- 한자 읽기 보조 -------------------------------------------------------
_kks = None


def kanji_to_kana(s):
    global _kks
    try:
        import pykakasi
    except ImportError:
        return None
    if _kks is None:
        _kks = pykakasi.kakasi()
    return "".join(x["kana"] for x in _kks.convert(s))


def word_ko(s, unknown=None):
    """한 단어(한자·가나 섞임 가능)를 한글 발음으로."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    if re.fullmatch(r"[぀-ヿー・ ]+", s):
        return kana_to_hangul(s.replace("・", " "))
    kana = kanji_to_kana(s)
    if unknown is not None:
        unknown.append(s)
    return kana_to_hangul(kana) if kana else s


# ---- 주소 ----------------------------------------------------------------
def address_ko(addr, unknown=None):
    """'福岡県福岡市中央区大名2丁目9-1' → '후쿠오카현 후쿠오카시 주오구 다이묘 2초메 9-1'"""
    a = unicodedata.normalize("NFKC", addr or "").replace(" ", "")
    parts = []
    if a.startswith("福岡県"):
        parts.append("후쿠오카현"); a = a[3:]
    if a.startswith("福岡市"):
        parts.append("후쿠오카시"); a = a[3:]
    ward = next((w for w in WARDS_KO if a.startswith(w)), None)
    if ward:
        parts.append(WARDS_KO[ward]); a = a[len(ward):]
    towns = TOWNS.get(ward, {}) if ward else {k: v for d in TOWNS.values() for k, v in d.items()}
    hit = max((t for t in towns if a.startswith(t)), key=len, default=None)
    if hit:
        town, rest = hit, a[len(hit):]
        m2 = re.match(r"([^\d一二三四五六七八九十]*)(.*)", rest)
        town, rest = hit + m2.group(1), m2.group(2)
    else:
        m = re.match(r"([^\d一二三四五六七八九十]+)(.*)", a)
        town, rest = (m.group(1), m.group(2)) if m else ("", a)
    has_chome = True
    if hit:
        parts.append(kana_to_hangul(towns[hit][0]))
        has_chome = towns[hit][1]
        extra = town[len(hit):]
        if extra:
            parts.append(word_ko(extra, unknown))
    elif town:
        parts.append(word_ko(town, unknown))
    # 丁目·番地·号
    kn = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
    rest = re.sub(r"([一二三四五六七八九十])(?=丁目)", lambda x: kn[x.group(1)], rest)
    m = re.match(r"(\d+)丁目(.*)", rest)
    if m:
        parts.append(m.group(1) + "초메")
        rest = m.group(2)
    rest = re.sub(r"番地?", "-", rest).replace("号", "").strip("-")
    if rest:
        if has_chome and parts and re.fullmatch(r"[\d\-]+", rest) and not parts[-1].endswith("초메") and re.match(r"\d", rest):
            # '大名2-9-1'처럼 丁目 없이 숫자가 바로 오면 첫 숫자를 초메로 본다
            nums = rest.split("-")
            parts.append(nums[0] + "초메")
            if nums[1:]:
                parts.append("-".join(nums[1:]))
        else:
            parts.append(rest)
    return " ".join(p for p in parts if p)


# ---- 역 -----------------------------------------------------------------
LINES = {
    "福岡市地下鉄空港線": "후쿠오카시 지하철 쿠코선", "地下鉄空港線": "지하철 쿠코선", "空港線": "쿠코선",
    "福岡市地下鉄箱崎線": "후쿠오카시 지하철 하코자키선", "地下鉄箱崎線": "지하철 하코자키선", "箱崎線": "하코자키선",
    "福岡市地下鉄七隈線": "후쿠오카시 지하철 나나쿠마선", "地下鉄七隈線": "지하철 나나쿠마선", "七隈線": "나나쿠마선",
    "西鉄天神大牟田線": "니시테츠 텐진오무타선", "西鉄貝塚線": "니시테츠 카이즈카선",
    "JR鹿児島本線": "JR 카고시마본선", "鹿児島本線": "카고시마본선",
    "JR香椎線": "JR 카시이선", "香椎線": "카시이선",
    "JR筑肥線": "JR 치쿠히선", "筑肥線": "치쿠히선",
    "JR篠栗線": "JR 사사구리선", "篠栗線": "사사구리선", "JR福北ゆたか線": "JR 후쿠호쿠유타카선",
    "JR博多南線": "JR 하카타미나미선", "西鉄": "니시테츠", "JR": "JR",
}
STATIONS = {  # 역명: 가타카나 읽기
    # 지하철 쿠코선
    "姪浜": "メイノハマ", "室見": "ムロミ", "藤崎": "フジサキ", "西新": "ニシジン", "唐人町": "トウジンマチ",
    "大濠公園": "オオホリコウエン", "赤坂": "アカサカ", "天神": "テンジン", "中洲川端": "ナカスカワバタ",
    "祇園": "ギオン", "博多": "ハカタ", "東比恵": "ヒガシヒエ", "福岡空港": "フクオカクウコウ",
    # 하코자키선
    "呉服町": "ゴフクマチ", "千代県庁口": "チヨケンチョウグチ", "馬出九大病院前": "マイダシキュウダイビョウインマエ",
    "箱崎宮前": "ハコザキミヤマエ", "箱崎九大前": "ハコザキキュウダイマエ", "貝塚": "カイヅカ",
    # 나나쿠마선
    "橋本": "ハシモト", "次郎丸": "ジロウマル", "賀茂": "カモ", "野芥": "ノケ", "梅林": "ウメバヤシ",
    "福大前": "フクダイマエ", "七隈": "ナナクマ", "金山": "カナヤマ", "茶山": "チャヤマ", "別府": "ベフ",
    "六本松": "ロッポンマツ", "桜坂": "サクラザカ", "薬院大通": "ヤクインオオドオリ", "薬院": "ヤクイン",
    "渡辺通": "ワタナベドオリ", "天神南": "テンジンミナミ", "櫛田神社前": "クシダジンジャマエ",
    # 니시테츠 텐진오무타선
    "西鉄福岡(天神)": "ニシテツフクオカ(テンジン)", "西鉄福岡": "ニシテツフクオカ", "西鉄平尾": "ニシテツヒラオ",
    "高宮": "タカミヤ", "大橋": "オオハシ", "井尻": "イジリ", "雑餉隈": "ザッショノクマ", "桜並木": "サクラナミキ",
    "春日原": "カスガバル", "白木原": "シラキバル",
    # 니시테츠 카이즈카선
    "名島": "ナジマ", "西鉄千早": "ニシテツチハヤ", "香椎宮前": "カシイミヤマエ", "西鉄香椎": "ニシテツカシイ",
    "香椎花園前": "カシイカエンマエ", "唐の原": "トウノハル", "三苫": "ミトマ", "西鉄新宮": "ニシテツシングウ",
    # JR 카고시마본선
    "吉塚": "ヨシヅカ", "箱崎": "ハコザキ", "千早": "チハヤ", "香椎": "カシイ", "九産大前": "キュウサンダイマエ",
    "福工大前": "フッコウダイマエ", "竹下": "タケシタ", "笹原": "ササバル", "南福岡": "ミナミフクオカ", "春日": "カスガ",
    # JR 카시이선
    "西戸崎": "サイトザキ", "海ノ中道": "ウミノナカミチ", "雁ノ巣": "ガンノス", "奈多": "ナタ", "和白": "ワジロ",
    "香椎神宮": "カシイジングウ", "舞松原": "マイマツバラ", "土井": "ドイ", "伊賀": "イガ", "長者原": "チョウジャバル",
    # JR 치쿠히선
    "下山門": "シモヤマト", "今宿": "イマジュク", "九大学研都市": "キュウダイガッケントシ", "周船寺": "スセンジ",
    "波多江": "ハタエ",
    # JR 사사구리선
    "柚須": "ユス", "原町": "ハルマチ", "博多南": "ハカタミナミ",
}


def station_ko(st, unknown=None):
    """'西鉄天神大牟田線 高宮' / '地下鉄空港線「藤崎」' → '니시테츠 텐진오무타선 다카미야역'"""
    s = unicodedata.normalize("NFKC", st or "").replace("「", " ").replace("」", " ").strip()
    s = re.sub(r"\s*徒歩\d+分.*$", "", s).strip()
    if not s:
        return ""
    line_ko, name = "", s
    for ln in sorted(LINES, key=len, reverse=True):
        if s.startswith(ln):
            line_ko, name = LINES[ln], s[len(ln):].strip()
            break
    else:
        m = re.match(r"(.+?線)\s*(.+)", s)
        if m:
            line_ko = " ".join(word_ko(p, unknown) for p in m.group(1).split())
            name = m.group(2).strip()
    name = name.rstrip("駅")
    if name in STATIONS:
        nm = kana_to_hangul(STATIONS[name])
    else:
        nm = word_ko(name, unknown)
    return (line_ko + " " if line_ko else "") + nm + "역"


# ---- 건물명 --------------------------------------------------------------
def name_ko(name, unknown=None):
    """건물명: 가나는 그대로 한글로, 한자는 읽어서. 영문·숫자는 그대로. 글자 종류가 바뀌는 곳은 띄어 쓴다."""
    if not name:
        return ""
    s = unicodedata.normalize("NFKC", name).replace("\u30fb", " ").replace("\uff65", " ")
    KANA = "[\u3040-\u30fa\u30fc]+"
    KANJI = "[\u4e00-\u9fff\u3005]+"
    LATIN = "[A-Za-z0-9\\-\\.&' ]+"
    out = []
    for tok in re.findall(LATIN + "|" + KANA + "|" + KANJI + "|.", s):
        if re.fullmatch(KANA, tok):
            piece = kana_to_hangul(tok)
        elif re.fullmatch(KANJI, tok):
            hit = None
            for d in TOWNS.values():
                if tok in d:
                    hit = d[tok][0]
            if tok in STATIONS:
                hit = STATIONS[tok]
            piece = kana_to_hangul(hit) if hit else word_ko(tok, unknown)
        else:
            piece = tok
        if out and piece.strip() and not out[-1].endswith(" ") and not re.fullmatch(LATIN, tok):
            out.append(" ")
        out.append(piece)
    return re.sub(r"\s+", " ", "".join(out)).strip()


if __name__ == "__main__":
    import sys
    tests = ["福岡県福岡市中央区大名2丁目9-1", "福岡県福岡市東区西戸崎2", "福岡県福岡市南区大楠",
             "福岡県福岡市中央区荒戸2丁目5-30", "福岡市早良区原１-41-1", "福岡県福岡市博多区千代1-30-24",
             "福岡市中央区今川１", "福岡県福岡市東区松香台2丁目10-43", "福岡県福岡市南区玉川町18-39"]
    for t in tests:
        print(t, "→", address_ko(t))
    for t in ["西鉄天神大牟田線 高宮", "地下鉄空港線「藤崎」徒歩13分", "JR鹿児島本線 九産大前", "JR香椎線 西戸崎",
              "福岡市地下鉄七隈線 薬院", "JR鹿児島本線 笹原", "地下鉄空港線「唐人町」"]:
        print(t, "→", station_ko(t))
    for t in ["ラ・レジダンス・ド・パンテール", "メゾン・ド・コンフォート", "ラ・レジダンス・ド・福岡県庁前",
              "アンバサダー大濠", "日商岩井弥生マンション", "エメラルドタウン和白B棟", "エスポアール大濠公園"]:
        print(t, "→", name_ko(t))
