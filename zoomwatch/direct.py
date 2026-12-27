"""대한항공 직접 수집 자료(docs/direct.json)를 보드에 덮어쓴다.

NAS 수집기가 대한항공 '보너스 좌석 조회'에서 모아 올린 파일이 있고 충분히 새것이면,
그 파일에 들어 있는 도시(기본: 밴쿠버)의 좌석은 zoommytrip 대신 직접 수집 값을 쓴다.
파일이 없거나 오래됐거나 빈약하면 아무것도 바꾸지 않는다.

direct.json:
  {"collected": "2026-12-27T03:10+09:00",
   "routes": [{"code": "YVR", "city": "밴쿠버", "cont": "북미",
               "O": {"2027-01-11": [["KE071", "18:15", "EU"], ["KE075", "22:55", "EPU"]]},
               "I": {...}}]}
  세 번째 값은 그 편에 좌석이 있는 등급 글자 (P=프레스티지 보너스, U=좌석승급, E=일반석).
"""
import json
import os
from datetime import datetime, timedelta

from . import board

MAX_AGE_HOURS = 48      # 이보다 오래된 직접 수집 자료는 쓰지 않는다
MIN_DAYS = 25           # 방향별로 이만큼의 날짜는 있어야 믿는다
# 등급 글자 → 보드 태그 (B=프레스티지 보너스, U=좌석승급, E=일반석 보너스)
CLASS_TAG = (("P", "B"), ("U", "U"), ("E", "E"))


def load(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def seats_of(route, today):
    seats = []
    for direction in ("O", "I"):
        for date, rows in sorted((route.get(direction) or {}).items()):
            if date < today:
                continue
            for cls, tag in CLASS_TAG:
                times = [r[1] for r in rows if cls in (r[2] if len(r) > 2 else "")]
                if times:
                    seats.append([date, direction, min(times), 0, tag])
    return seats


def overlay(bd, path, now=None):
    """bd(보드 dict)를 직접 수집 자료로 고쳐 쓴다. 반환: 적용한 도시 이름 목록."""
    d = load(path)
    if not d or not d.get("collected"):
        return []
    now = now or datetime.now(board.KST)
    try:
        collected = datetime.fromisoformat(d["collected"])
    except ValueError:
        return []
    if now - collected > timedelta(hours=MAX_AGE_HOURS):
        return []
    today = now.strftime("%Y-%m-%d")
    cities = {c["city"]: c for c in bd["cities"]}
    applied = []
    for r in d.get("routes", []):
        city = r.get("city")
        if not city or any(len(r.get(k) or {}) < MIN_DAYS for k in ("O", "I")):
            continue
        cont = cities.get(city, {}).get("cont") or r.get("cont") or "기타"
        cities[city] = {"cont": cont, "city": city, "seats": seats_of(r, today), "direct": d["collected"]}
        applied.append(city)
    if applied:
        bd["cities"] = board.sort_cities(list(cities.values()))
        bd["direct"] = {"collected": d["collected"], "cities": applied}
    return applied
