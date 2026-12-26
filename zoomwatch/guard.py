"""
원본 자료가 통째로(또는 도시 단위로) 갑자기 비었을 때 이전 자료를 지키는 모듈.

zoommytrip이 대한항공 자료를 잠시 내리면 보드·기준선이 0으로 덮이고, 복구되는 순간
모든 좌석이 '새 좌석'으로 쏟아졌다(2026-11-24, 12-17, 12-22). 그래서:

- 도시 좌석이 하루 사이 거의 다 사라지면 '자료 이상'으로 보고 직전 좌석을 유지한다.
  기준: 오늘 이후 좌석이 MIN_SEATS개 이상이던 도시가 KEEP_RATIO 미만으로 줄어든 경우.
  (2026-11-07~12-27 수집 190회에서 정상적인 감소는 가장 큰 것도 38%가 남았다.)
- 유지한 도시에는 stale(마지막 정상 시각)을 붙여 화면에 표시한다. 지난 날짜는 지운다.
- 알림용 스냅샷도 같은 방식으로 지켜, 복구 뒤 정말 새로 뜬 좌석만 알린다.
- 끊김과 복구는 각각 한 번만 알린다.

끊긴 동안 새로 뜨거나 사라진 좌석은 알 수 없다.
"""
import json
import os
from datetime import datetime, timedelta

from . import board

MIN_SEATS = 30
KEEP_RATIO = 0.25
MAX_HOLD_DAYS = 21      # 감시·여행 도시가 아니면 이 기간 뒤 실제로 없어진 것으로 본다


def load(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def _collapsed(before, after):
    return before >= MIN_SEATS and after < before * KEEP_RATIO


def _ahead(seats, today):
    return [s for s in seats if s[0] >= today]


def protect_board(prev, new, always_keep=()):
    """직전 보드와 비교해 갑자기 빈 도시를 직전 좌석으로 채운 보드를 돌려준다.

    always_keep에 이름이 들어가는 도시는 기간 제한 없이 유지한다.
    """
    today = new["updated"][:10]
    limit = (datetime.fromisoformat(new["updated"]) - timedelta(days=MAX_HOLD_DAYS)).isoformat()
    cities = {(c["cont"], c["city"]): c for c in new["cities"]}
    stale = []
    for old in (prev or {}).get("cities", []):
        key = (old["cont"], old["city"])
        kept = _ahead(old["seats"], today)
        now = cities.get(key, {"seats": []})["seats"]
        if not _collapsed(len(kept), len(_ahead(now, today))):
            continue
        last_ok = old.get("stale") or prev["updated"]
        if last_ok < limit and not any(k in old["city"] for k in always_keep):
            continue
        cities[key] = {"cont": old["cont"], "city": old["city"], "stale": last_ok,
                       "seats": [[s[0], s[1], s[2], 0, *s[4:]] for s in kept]}
        stale.append(old["city"])
    out = dict(new, cities=board.sort_cities(list(cities.values())))
    out.pop("alert", None)
    if stale:
        out["alert"] = {"cities": stale, "all": len(stale) == len(out["cities"]),
                        "last_ok": min(c["stale"] for c in out["cities"] if c.get("stale"))}
    return out


def stale_cities(bd):
    return {c["city"] for c in bd["cities"] if c.get("stale")}


def protect_snapshot(prev, cur, today):
    """알림용 스냅샷을 항공사·종류·도시 묶음별로 지킨다. 반환: (스냅샷, 유지한 묶음)."""
    def group(k):
        return tuple(k.split("|")[:3])

    def count(snap):
        n = {}
        for k in snap:
            if k.split("|")[5] >= today:
                n[group(k)] = n.get(group(k), 0) + 1
        return n

    before, after = count(prev), count(cur)
    held = {g for g, n in before.items() if _collapsed(n, after.get(g, 0))}
    kept = {k: v for k, v in prev.items() if group(k) in held and k.split("|")[5] >= today}
    return {**kept, **cur}, sorted(held)


def status_message(bd, watched, state):
    """감시 도시가 끊기거나 복구된 첫 실행에만 문구를 만든다. 반환: (문구 또는 None, 다음 상태)."""
    down = {c["city"]: c["stale"] for c in bd["cities"]
            if c.get("stale") and any(w in c["city"] for w in watched)}
    was = state.get("down", {})
    lost = sorted(set(down) - set(was))
    back = sorted(set(was) - set(down))
    lines = []
    if lost:
        t = min(down[c] for c in lost)
        lines.append(f"⚠️ 줌워치 자료 이상: {', '.join(lost)} 좌석이 원본에서 갑자기 사라졌어요.\n"
                     f"마지막 정상 {t[5:10]} {t[11:16]} (한국 시간). 보드는 그때 좌석을 보여 드려요. "
                     "복구될 때까지 새 좌석은 알 수 없어요.")
    if back:
        lines.append(f"✅ 줌워치 자료 복구: {', '.join(back)} 좌석이 다시 들어와요.")
    return ("\n".join(lines) or None), {"down": down}
