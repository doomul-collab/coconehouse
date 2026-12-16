#!/usr/bin/env python3
"""매물 한 건의 표기를 정리한다.

- 건물명·주소·역은 일본어 원문 그대로 두고, *_ko 필드에 일본어 발음 한글을 넣는다.
- 원문 칸에 한국어 설명이 섞여 있으면(예: '투자용 맨션 (南区大楠, 건물명 표기 없음)') 걷어낸다.
- 준공 '1994年3月' → '1994년 3월'
"""
import re, unicodedata
from yomi import address_ko, station_ko, name_ko

HANGUL = re.compile(r"[가-힣]")


def clean_title(t):
    t = unicodedata.normalize("NFKC", t or "").strip()
    if not t or HANGUL.search(t):
        return ""  # 건물명 없음
    return t


def clean_station(st):
    s = unicodedata.normalize("NFKC", st or "").strip()
    s = re.sub(r"\s*徒歩\s*\d+\s*分.*$", "", s)
    return s.replace("「", " ").replace("」", "").strip()


def built_ko(b):
    b = unicodedata.normalize("NFKC", str(b or "")).strip()
    m = re.match(r"(\d{4})\s*年\s*(\d{1,2})?\s*月?", b)
    if m:
        return m.group(1) + "년" + (f" {int(m.group(2))}월" if m.group(2) else "")
    return b if not re.search(r"[぀-ヿ一-鿿]", b) else ""


def normalize(item):
    it = dict(item)
    unknown = []
    it["title"] = clean_title(it.get("title"))
    it["title_ko"] = name_ko(it["title"], unknown) if it["title"] else ""
    it["address"] = unicodedata.normalize("NFKC", it.get("address") or "").strip()
    it["address_ko"] = address_ko(it["address"], unknown) if it["address"] else ""
    it["station"] = clean_station(it.get("station"))
    it["station_ko"] = station_ko(it["station"], unknown) if it["station"] else ""
    it["built"] = built_ko(it.get("built"))
    if it.get("building"):
        b = dict(it["building"])
        b["name_ko"] = name_ko(b.get("name", ""))
        it["building"] = b
    if unknown:
        it["reading_check"] = sorted(set(unknown))  # 사전에 없어서 자동으로 읽은 부분
    else:
        it.pop("reading_check", None)
    return it
