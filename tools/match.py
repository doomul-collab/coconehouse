#!/usr/bin/env python3
"""매물(맨션)을 후쿠오카시 민박 기준 건물 목록과 대조한다.

사용법:
  python3 tools/match.py candidates.json > matched.json

candidates.json: [{"id": "...", "name": "건물명", "address": "福岡市中央区大名2-9-1", ...}, ...]
출력: 같은 목록에 "match" 필드를 붙인다.
  match = {"level": "strong"|"weak"|None, "reason": "...", "building": {...}}
  strong = 건물명 일치(같은 区) 또는 番地까지 주소 일치
  weak   = 같은 町·丁目 안에서 건물명 일부 일치 (사람 확인 필요)
"""
import json, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILDINGS = json.loads((ROOT / "myguest/data/buildings.json").read_text())["buildings"]

KANJI_NUM = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}


def kata(s):
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)


def norm_name(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = kata(s).upper()
    s = s.replace("ヶ", "ケ").replace("ヴ", "ブ")
    s = re.sub(r"[\s・･\-‐ー－―~〜'’\".,、。()（）\[\]【】「」/]", "", s)
    return s


def norm_addr(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("福岡県", "").replace("福岡市", "")
    s = re.sub(r"([一二三四五六七八九十])丁目", lambda m: KANJI_NUM[m.group(1)] + "丁目", s)
    s = re.sub(r"(\d+)丁目", r"\1-", s)
    s = re.sub(r"(\d+)番地?", r"\1-", s)
    s = re.sub(r"(\d+)号", r"\1", s)
    s = re.sub(r"(?<=\d)[ー−‐の](?=\d)", "-", s)
    s = s.replace("ヶ", "ケ").replace("渡辺通り", "渡辺通").replace("西中州", "西中洲")
    s = re.sub(r"\s", "", s)
    return s.rstrip("-")


WARD_RE = re.compile(r"(中央区|博多区|東区|南区|城南区|早良区|西区)")


def split_addr(a):
    a = norm_addr(a)
    m = WARD_RE.search(a)
    ward = m.group(1) if m else ""
    rest = a[m.end():] if m else a
    t = re.match(r"([^\d]+)([\d\-]*)", rest)
    town = t.group(1) if t else rest
    nums = [x for x in (t.group(2) if t else "").split("-") if x]
    return ward, town, nums


IDX = []
for b in BUILDINGS:
    names = [norm_name(b["name"])] + [norm_name(x) for x in (b.get("alt") or "").split(",") if x.strip()]
    nums = [x for x in str(b["banchi"]).split("-") if x]
    IDX.append((b, set(n for n in names if n), b["ward"], norm_addr(b["town"]), nums))


def slim(b):
    return {k: b[k] for k in ("ward", "town", "banchi", "name", "rooms", "nrooms", "l2020", "l2024", "l2026", "current", "last")}


def match_one(c):
    nm = norm_name(c.get("name", ""))
    ward, town, nums = split_addr(c.get("address", ""))
    # 1) 건물명 완전 일치 (区가 같거나 区 정보 없음)
    for b, names, bw, bt, bn in IDX:
        if nm and nm in names and (not ward or ward == bw):
            return {"level": "strong", "reason": "건물명 일치", "building": slim(b)}
    # 2) 番地까지 주소 일치 (丁目-番-号 3단계 이상 또는 기준과 동일 길이)
    for b, names, bw, bt, bn in IDX:
        if ward == bw and town == bt and len(nums) >= 2 and nums[: len(bn)] == bn:
            return {"level": "strong", "reason": "주소(番地) 일치", "building": slim(b)}
    # 3) 같은 町·丁目 + 건물명 부분 일치(5자 이상)
    for b, names, bw, bt, bn in IDX:
        if ward == bw and town == bt and (not nums or not bn or nums[0] == bn[0]):
            for n in names:
                if nm and len(n) >= 5 and len(nm) >= 5 and (n in nm or nm in n):
                    return {"level": "weak", "reason": "같은 동네 + 건물명 부분 일치", "building": slim(b)}
    return {"level": None, "reason": "기준 목록에 없음", "building": None}


if __name__ == "__main__":
    items = json.loads(Path(sys.argv[1]).read_text())
    for c in items:
        c["match"] = match_one(c)
    json.dump(items, sys.stdout, ensure_ascii=False, indent=1)
