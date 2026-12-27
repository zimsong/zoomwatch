"""대한항공 직접 수집 자료(docs/direct.json)에서 새로 뜬 프레스티지 좌석을 모든 날짜에 대해 찾는다.

- 직접 수집이 새로 올라올 때마다 직전 수집과 '날짜·방향'으로 비교한다. 처음에는 기준만 저장한다.
- 수집에서 빠진 날짜는 직전 판정을 유지하고, 좌석이 갑자기 거의 다 사라진 수집은 비교 기준으로 쓰지 않는다.
- 같은 좌석을 여행 알림·zoommytrip 알림·직접 수집 알림이 겹쳐 보내지 않도록 최근 보낸 좌석을 기억한다.

상태: state/direct_seen.json = {도시: {collected, days:{O:[..],I:[..]}, seats:{O:[..],I:[..]}}}
      state/sent_log.json    = {"도시|O|날짜": {보낸 곳: 보낸 시각}}
"""
from datetime import datetime, timedelta

from . import board, direct, guard

REPEAT_HOURS = 48       # 이 안에 다른 쪽에서 이미 알린 좌석은 다시 알리지 않는다
DIRS = ("O", "I")


def _p_days(route, k, today):
    """(자료가 있는 날짜, 프레스티지 좌석이 있는 날짜)"""
    rows = {d: r for d, r in (route.get(k) or {}).items() if d >= today}
    return set(rows), {d for d, r in rows.items() if any("P" in (x[2] if len(x) > 2 else "") for x in r)}


def check(direct_path, seen, now=None):
    """반환: (새 좌석 [(도시, 방향, 날짜, 출발시각)], 저장할 상태). 새 수집이 없으면 새 좌석도 없다."""
    now = now or datetime.now(board.KST)
    today = now.strftime("%Y-%m-%d")
    d = direct.load(direct_path) or {}
    state, new = dict(seen), []
    try:
        if now - datetime.fromisoformat(d["collected"]) > timedelta(hours=direct.MAX_AGE_HOURS):
            return [], state
    except (KeyError, ValueError):
        return [], state
    for r in d.get("routes", []):
        city = r.get("city")
        if not city or any(len(r.get(k) or {}) < direct.MIN_DAYS for k in DIRS):
            continue
        prev = seen.get(city)
        if prev and prev["collected"] == d["collected"]:
            continue
        got = {k: _p_days(r, k, today) for k in DIRS}
        if prev:
            before = sum(1 for k in DIRS for x in prev["seats"][k] if x >= today)
            if before >= guard.MIN_SEATS and sum(len(got[k][1]) for k in DIRS) < before * guard.KEEP_RATIO:
                print(f"::warning:: 직접 수집 {city}: 좌석이 갑자기 줄어 비교 기준을 유지합니다")
                continue
        days, seats = {}, {}
        for k in DIRS:
            cover, have = got[k]
            if prev:
                pcover = {x for x in prev["days"][k] if x >= today}
                phave = {x for x in prev["seats"][k] if x >= today}
                last = max(prev["days"][k], default="")
                for x in sorted(have - phave):
                    # 직전 수집에서 빠졌던 날짜는 새로 뜬 것인지 알 수 없어 알리지 않는다
                    if x in pcover or x > last:
                        times = [f[1] for f in r[k][x] if "P" in f[2]]
                        new.append((city, k, x, min(times)))
                have = have | (phave - cover)
                cover = cover | pcover
            days[k], seats[k] = sorted(cover), sorted(have)
        state[city] = {"collected": d["collected"], "days": days, "seats": seats}
    return new, state


# ---------- 겹쳐 보내지 않기 ----------

def _key(city, k, date):
    return f"{city}|{k}|{date}"


def sent_elsewhere(log, source, key, now):
    """다른 쪽(source 가 아닌 곳)에서 최근에 이미 알린 좌석인가."""
    limit = now - timedelta(hours=REPEAT_HOURS)
    return any(s != source and datetime.fromisoformat(t) > limit for s, t in log.get(key, {}).items())


def record(log, source, keys, now):
    """보낸 좌석을 적고 오래된 기록을 지운다."""
    for key in keys:
        log.setdefault(key, {})[source] = now.isoformat(timespec="minutes")
    limit = now - timedelta(hours=REPEAT_HOURS)
    for key in list(log):
        log[key] = {s: t for s, t in log[key].items() if datetime.fromisoformat(t) > limit}
        if not log[key]:
            del log[key]
    return log


def leg_keys(rec):
    """zoommytrip 레코드 → 관련된 편도 좌석 키 (왕복이면 두 구간)."""
    city = rec.get("city")
    if rec.get("cabin") != "business":
        return []
    if rec.get("trip") == "oneway":
        k = {"outbound": "O", "inbound": "I"}.get(rec.get("direction"))
        return [_key(city, k, rec.get("dep_date"))] if k else []
    return [_key(city, "O", rec.get("dep_date"))] + (
        [_key(city, "I", rec.get("ret_date"))] if rec.get("ret_date") else [])


def drop_sent_records(alerts, log, now):
    """zoommytrip 알림 후보에서 여행·직접 수집 알림으로 이미 알린 구간을 뺀다.
    왕복은 한쪽 구간이라도 이미 알렸으면 뺀다(다른 구간이 새로 떴다면 편도 알림으로 따로 간다)."""
    return [a for a in alerts
            if a["rec"].get("airline") != "KE"
            or not any(sent_elsewhere(log, "zoom", key, now) for key in leg_keys(a["rec"]))]


def format_msg(rows, max_lines=20):
    if not rows:
        return None
    lines = [f"[마일리지 좌석 {len(rows)}건] 대한항공 조회 기준"]
    for city, k, date, tm in rows[:max_lines]:
        lines.append(f"🆕 {city} 프레스티지 {'가는편' if k == 'O' else '오는편'} {date} {tm}")
    if len(rows) > max_lines:
        lines.append(f"…외 {len(rows) - max_lines}건")
    return "\n".join(lines)
