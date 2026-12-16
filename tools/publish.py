#!/usr/bin/env python3
"""하루치 결과를 myguest 데이터 폴더에 기록한다.

사용법: python3 tools/publish.py day.json
day.json: {"date": "2026-12-14", "items": [...], "note": "..."}
 - myguest/data/listings/<date>.json 을 쓰고 (같은 날 다시 실행하면 url 기준으로 합침)
 - myguest/data/index.json 의 날짜 목록을 갱신한다.
"""
import json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from normalize import normalize
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "myguest/data"
day = json.loads(Path(sys.argv[1]).read_text())
date = day["date"]
out = DATA / "listings" / f"{date}.json"
out.parent.mkdir(parents=True, exist_ok=True)

items = [normalize(i) for i in day.get("items", [])]
if out.exists():
    old = json.loads(out.read_text())
    seen = {i.get("url") or i.get("title") for i in items}
    items = items + [i for i in old.get("items", []) if (i.get("url") or i.get("title")) not in seen]

order = {"mansion": 0, "rent": 1, "house": 2, "apartment": 3}
items.sort(key=lambda i: (order.get(i.get("type"), 9), i.get("price") or 0))
now = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
out.write_text(json.dumps({"date": date, "generated": now, "note": day.get("note", ""), "items": items},
                          ensure_ascii=False, indent=1))

idx_p = DATA / "index.json"
idx = json.loads(idx_p.read_text()) if idx_p.exists() else {"dates": []}
dates = [d for d in idx.get("dates", []) if d["date"] != date]
dates.append({"date": date, "count": len(items)})
dates.sort(key=lambda d: d["date"], reverse=True)
idx_p.write_text(json.dumps({"dates": dates, "updated": now}, ensure_ascii=False, indent=1))
print(f"{date}: {len(items)} items written")
