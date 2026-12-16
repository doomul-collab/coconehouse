#!/usr/bin/env python3
"""하루치 결과로 발송용 메일(제목·HTML)을 만든다. 표기는 normalize.py 결과를 그대로 쓴다.

사용법:
  python3 tools/mail.py myguest/data/listings/2026-12-16.json [--types mansion,rent,house,apartment] [--admin "추가 메모(HTML 아님)"]
출력: {"subject": "...", "html": "...", "count": N, "ref": K}  (count=민박 가능, ref=민박 불가 참고)
"""
import argparse, html, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from normalize import normalize

TYPE = {"mansion": "맨션 매매", "rent": "맨션 임대", "house": "단독주택", "apartment": "아파트 한 동"}
ORDER = ["mansion", "rent", "house", "apartment"]
PAGE = "https://stay.coconehouse.com/myguest/"
e = html.escape


def price(it):
    p = it.get("price")
    if p in (None, ""):
        return ""
    try:
        n = float(p)
    except ValueError:
        return str(p)
    n = int(n) if n == int(n) else n
    if it.get("type") == "rent":
        return f"월세 {n:,}만엔"
    if isinstance(n, int) and n >= 10000:
        return f"{n // 10000}억 {n % 10000:,}만엔".replace(" 0만엔", "엔")
    return f"{n:,}만엔"


def ja_ko(ja, ko):
    if not ja:
        return ""
    return f"{e(ja)} ({e(ko)})" if ko else e(ja)


def item_html(it):
    it = normalize(it)
    lines = []
    head = f"[{e(it.get('status') or '신착')}] {TYPE.get(it.get('type'), '')} · "
    head += ja_ko(it["title"], it["title_ko"]) if it["title"] else "건물명 없음"
    if it.get("minpaku") is False:
        head = "민박 불가(참고): " + head
    lines.append(f"<strong>{head}</strong>")
    spec = [price(it), it.get("layout") or "", f"{it['area']}㎡" if it.get("area") else "",
            f"{it['built']} 준공" if it.get("built") else "",
            f"표면이율 {it['yield']}%" if it.get("yield") else ""]
    lines.append("가격: " + " · ".join(e(s) for s in spec if s))
    if it["address"]:
        lines.append("주소: " + ja_ko(it["address"], it["address_ko"]))
    if it["station"]:
        w = f", 도보 {it['walk']}분" if it.get("walk") not in (None, "") else ""
        lines.append("역: " + ja_ko(it["station"], it["station_ko"]) + e(w))
    b = it.get("building")
    if b:
        lists = "·".join(y for y, k in (("2020", "l2020"), ("2024", "l2024"), ("2026", "l2026")) if b.get(k))
        rooms = f", 신고 호실 {b['rooms']}" if b.get("rooms") else ""
        lines.append(f"민박 신고 이력: {ja_ko(b.get('name'), b.get('name_ko'))}, {lists} 목록{e(rooms)}"
                     + (", 현재 신고 중" if b.get("current") else ", 과거 이력"))
    if it.get("minpaku") is False:
        lines.append("민박 불가: 민박 신고 목록에 없는 건물입니다. 500만엔 이하라 참고로 알려 드립니다.")
    if it.get("url"):
        lines.append(f'<a href="{e(it["url"])}">매물 보기 ({e(it.get("source") or "사이트")})</a>')
    return "<li>" + "<br>".join(lines) + "</li>"


def build(day, types, admin_note=""):
    items = [i for i in day.get("items", []) if i.get("type") in types]
    ok = [i for i in items if i.get("minpaku") is not False]
    ref = [i for i in items if i.get("minpaku") is False]
    md = day["date"][5:].replace("-", "/")
    subject = f"[코코네하우스] 후쿠오카 민박 가능 신규 매물 {md} (민박 가능 {len(ok)}건, 참고 {len(ref)}건)"
    cnt = ", ".join(f"{TYPE[t]} {sum(1 for i in ok if i.get('type') == t)}건" for t in ORDER if t in types)
    parts = [f"<p>오늘 민박 가능 신규 {len(ok)}건: {cnt}. 민박 불가 참고 맨션 {len(ref)}건.</p>",
             "<p>건물명·주소·역은 일본어 원문이고, 괄호 안은 일본어 발음을 한글로 적은 것입니다.</p>"]
    if not items:
        parts.append(f"<p>{e(day.get('note') or '오늘은 조건에 맞는 신규 물건이 없습니다.')}</p>")
    for t in ORDER:
        sub = [i for i in ok if i.get("type") == t]
        if sub:
            parts.append(f"<h2>{TYPE[t]} {len(sub)}건</h2><ul>" + "".join(item_html(i) for i in sub) + "</ul>")
    if ref:
        parts.append(f"<h2>민박 불가(참고) {len(ref)}건 — 500만엔 이하 맨션, 민박 신고 목록에 없음</h2><ul>"
                     + "".join(item_html(i) for i in ref) + "</ul>")
    if admin_note:
        parts.append("<h2>관리자 메모</h2><p>" + e(admin_note).replace("\n", "<br>") + "</p>")
    parts.append(f'<p>전체 기록과 민박 기준 맨션 목록(회원 로그인): <a href="{PAGE}">{PAGE}</a></p>')
    parts.append("<p>수신을 원하지 않으시면 이 메일에 답장으로 알려 주세요.</p>")
    return {"subject": subject, "html": "\n".join(parts), "count": len(ok), "ref": len(ref)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("day")
    ap.add_argument("--types", default=",".join(ORDER))
    ap.add_argument("--admin", default="")
    a = ap.parse_args()
    day = json.loads(Path(a.day).read_text())
    print(json.dumps(build(day, a.types.split(","), a.admin), ensure_ascii=False))
