"""직접 수집 자료(대한항공)와 zoommytrip 자료를 날짜별로 맞대어 본다.

직접 수집 자료가 덮어쓰기 전에, 같은 도시의 zoommytrip 좌석과 비교해
'둘 다 있음 / 직접 수집에만 있음 / zoommytrip에만 있음'을 센다.
결과는 보드(data.json 의 compare)와 기록(state/compare_log.json)에 남는다.

두 자료는 찍힌 시각이 다르다(대한항공 01:30 기준, zoommytrip 은 자체 수집 시각).
그래서 차이의 일부는 그 사이에 좌석이 실제로 바뀐 것이다.
"""
import json
import os
from datetime import datetime

from . import board, direct

KEEP_LOG = 120      # 기록 보관 건수
TREND = 14          # 보드에 싣는 최근 기록 수
TAGS = ("B", "U")


def _keys(seats, today):
    # zoommytrip 에는 일반석(E) 자료가 없으므로 프레스티지(B)·승급(U)만 맞대어 본다
    return {(s[0], s[1], (s[4] if len(s) > 4 else "B")) for s in seats
            if s[0] >= today and (s[4] if len(s) > 4 else "B") in TAGS}


def compare_city(zoom_seats, route, today):
    """한 도시 비교. zoom_seats: 보드 좌석 행 목록, route: direct.json 의 route."""
    z = _keys(zoom_seats, today)
    d = _keys(direct.seats_of(route, today), today)
    # 두 자료가 모두 다루는 날짜 범위만 본다 (조회 가능 기간이 서로 다르다)
    ends = []
    for k in ("O", "I"):
        dates = [x for x in (route.get(k) or {}) if x >= today]
        if dates:
            ends.append(max(dates))
    zmax = max((k[0] for k in z), default=None)
    if not ends or not zmax:
        return None
    end = min(min(ends), zmax)
    z = {k for k in z if k[0] <= end}
    d = {k for k in d if k[0] <= end}
    both, od, oz = z & d, sorted(d - z), sorted(z - d)
    total = len(both) + len(od) + len(oz)
    by_tag = {}
    for t in TAGS:
        b = sum(1 for k in both if k[2] == t)
        o1 = sum(1 for k in od if k[2] == t)
        o2 = sum(1 for k in oz if k[2] == t)
        by_tag[t] = {"both": b, "only_direct": o1, "only_zoom": o2,
                     "rate": round(b / (b + o1 + o2), 4) if b + o1 + o2 else None}
    return {"range": [today, end], "both": len(both),
            "only_direct": [list(k) for k in od], "only_zoom": [list(k) for k in oz],
            "rate": round(len(both) / total, 4) if total else None, "by_tag": by_tag}


def run(built, direct_path, now=None):
    """덮어쓰기 전의 보드(built)와 직접 수집 파일을 비교. 비교할 게 없으면 None."""
    d = direct.load(direct_path)
    if not d or not d.get("collected"):
        return None
    now = now or datetime.now(board.KST)
    today = now.strftime("%Y-%m-%d")
    zoom = {c["city"]: c for c in built.get("cities", [])}
    cities = {}
    for r in d.get("routes", []):
        c = zoom.get(r.get("city"))
        if not c or c.get("direct"):       # 이미 덮어쓴 보드면 비교할 원본이 없다
            continue
        res = compare_city(c.get("seats", []), r, today)
        if res:
            cities[r["city"]] = res
    if not cities:
        return None
    return {"collected": d["collected"], "zoom_updated": built.get("updated"), "cities": cities}


def log(result, path):
    """직접 수집 한 번마다 한 줄씩 기록하고 최근 기록을 돌려준다."""
    rows = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                rows = json.load(f)
        except Exception:
            rows = []
    for city, r in result["cities"].items():
        row = {"collected": result["collected"], "zoom_updated": result["zoom_updated"], "city": city,
               "rate": r["rate"], "both": r["both"],
               "only_direct": len(r["only_direct"]), "only_zoom": len(r["only_zoom"])}
        # 직접 수집 한 번에 기록 한 줄: 같은 수집분은 가장 최근 비교로 바꿔 적는다
        rows = [x for x in rows if not (x.get("city") == city and x.get("collected") == row["collected"])]
        rows.append(row)
    rows = rows[-KEEP_LOG:]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=0)
    return rows[-TREND:]
