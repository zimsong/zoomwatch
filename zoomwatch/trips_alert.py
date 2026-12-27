"""
타겟 여행 알림.

docs/trips.json에 저장된 여행(출국일=가는편, 입국일=오는편)을 읽어,
현재 보드 데이터(편도 프레스티지 좌석)에 그 좌석이 '새로' 떴는지 확인하고 알림을 만든다.

- 좌석 가능 여부는 board.build_board_data() 결과(bd)에서 바로 판단(추가 수집 없음).
- '새로 떴을 때만' 알리기 위해 직전 상태를 state/trips_seen.json에 저장하고 비교.
- 첫 실행(파일 없음)에는 기준선만 저장하고 알리지 않는다(한꺼번에 쏟아짐 방지).
"""
import json
import os


def _load(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def load_trips(path):
    data = _load(path, {"trips": []})
    trips = data.get("trips") if isinstance(data, dict) else []
    return trips if isinstance(trips, list) else []


def _avail_set(board_data):
    """보드 데이터 → 가능한 'city|dir|date' 집합.
    여행 알림은 프레스티지(비즈) 보너스 좌석만 대상으로 한다(좌석승급 U·일반석 E는 제외)."""
    s = set()
    for c in board_data.get("cities", []):
        city = c.get("city", "")
        for seat in c.get("seats", []):
            if len(seat) >= 2 and (seat[4] if len(seat) >= 5 else "B") == "B":
                s.add(city + "|" + seat[1] + "|" + seat[0])
    return s


def check(trips, board_data, seen_path):
    """새로 가능해진 타겟 레그 목록과 현재 상태를 반환. (first_run이면 알림 억제)

    자료 이상(stale)인 도시는 직전 판정을 그대로 두고 알리지 않는다. 복구된 뒤 다시 판단한다.
    """
    stale = {c.get("city") for c in board_data.get("cities", []) if c.get("stale")}
    avail = _avail_set(board_data)
    first_run = not os.path.exists(seen_path)
    prev = _load(seen_path, {})
    cur, alerts = {}, []
    for t in trips:
        city = t.get("city")
        if not city:
            continue
        for direction, date in (("O", t.get("out")), ("I", t.get("in"))):
            if not date:
                continue
            key = city + "|" + direction + "|" + date
            if city in stale:
                if key in prev:
                    cur[key] = prev[key]
                continue
            is_avail = key in avail
            cur[key] = is_avail
            if is_avail and not prev.get(key):
                alerts.append((city, direction, date))

    os.makedirs(os.path.dirname(seen_path), exist_ok=True)
    with open(seen_path, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False)

    if first_run:
        return [], cur
    return alerts, cur


def format_msg(alerts):
    if not alerts:
        return None
    lines = ["🎯 타겟 항공권 좌석 떴어요!"]
    for city, direction, date in alerts:
        leg = f"가는편 ICN→{city}" if direction == "O" else f"오는편 {city}→ICN"
        lines.append(f"• {city} {leg} {date} 프레스티지 ○")
    lines.append("→ 대한항공 앱/홈페이지에서 예약")
    return "\n".join(lines)


# ---- 잠금 자료(이름·예약)를 쓰는 알림: 아직 확정되지 않은 구간만 P와 U를 함께 본다 ----
KIND = {"B": "프레스티지", "U": "좌석승급"}


def watch_points(private, today):
    """확정되지 않은 구간 [(도시, 방향, 날짜, 코드, 대기 이름들)]. 모두 발권된 구간은 넣지 않는다."""
    pts = {}
    for f in private.get("flights", []):
        people = f.get("people") or []
        waiting = [p["name"] for p in people if p.get("status") == "waitlist"]
        if f["date"] < today or (people and not waiting):
            continue
        out = f["code"].endswith("가")
        key = (f["to"] if out else f["from"], "O" if out else "I", f["date"])
        code, names = pts.setdefault(key, (f["code"][:3], []))
        names.extend(n for n in waiting if n not in names)
    return [(*k, *v) for k, v in sorted(pts.items(), key=lambda x: x[0][2])]


def check_private(points, board_data, prev):
    """새로 뜬 (지점, 종류, 출발 시각) 목록과 새 상태. 처음 보는 지점에 이미 자리가 있으면 그것도 알린다."""
    stale = {c.get("city") for c in board_data.get("cities", []) if c.get("stale")}
    seats = {}
    for c in board_data.get("cities", []):
        for x in c.get("seats", []):
            tag = x[4] if len(x) >= 5 else "B"
            if tag in KIND:
                seats["|".join((c["city"], x[1], x[0], tag))] = x[2] or ""
    alerts, cur = [], {}
    for p in points:
        for tag in KIND:
            key = "|".join((*p[:3], tag))
            if p[0] in stale:
                if key in prev:
                    cur[key] = prev[key]
                continue
            cur[key] = key in seats
            if cur[key] and not prev.get(key):
                alerts.append((p, tag, seats[key]))
    return alerts, cur


def format_private(alerts):
    if not alerts:
        return None
    lines = ["🎯 대기 중인 여행 날짜에 좌석이 떴어요"]
    for (city, direction, date, code, names), tag, dep in alerts:
        leg = f"인천→{city}" if direction == "O" else f"{city}→인천"
        lines.append(f"• {code} {date} {leg} {KIND[tag]}{' ' + dep + ' 출발' if dep else ''}" + (f" (대기: {', '.join(names)})" if names else ""))
    lines.append("예약 전에 대한항공에서 자리를 다시 확인해 주세요")
    return "\n".join(lines)
