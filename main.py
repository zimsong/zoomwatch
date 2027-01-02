#!/usr/bin/env python3
"""
왓치(watch) 메인 — 수집 → 매칭/델타 → 알림 → 스냅샷 저장.

실행:
  python3 main.py                # 실제 수집(GitHub Actions 등 인터넷 열린 환경)
  ZOOMWATCH_BASE=./_testfixture/data python3 main.py   # 로컬 픽스처로 테스트
  NOTIFY_PROVIDER=console python3 main.py              # 알림 대신 콘솔 출력

환경변수:
  ZOOMWATCH_BASE    데이터 베이스 URL/경로 (기본 https://zoommytrip.kr/data/)
  NOTIFY_PROVIDER   kakao | telegram | console (기본 console)
  KAKAO_REST_API_KEY, KAKAO_REFRESH_TOKEN      (카카오 사용 시)
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID         (텔레그램 사용 시)
"""
import json
import os
import sys
from datetime import datetime

from zoomwatch import source, logic, notify, board, history, trips_alert, daily_new, guard, direct, direct_alert, compare
try:
    from zoomwatch import vault
except ImportError:      # cryptography가 없는 환경에서는 잠금 자료를 쓰지 않는다
    vault = None

ROOT = os.path.dirname(os.path.abspath(__file__))
WATCHLIST_PATH = os.path.join(ROOT, "config", "watchlist.json")
STATE_PATH = os.path.join(ROOT, "state", "snapshot.json")
DOCS_DATA_PATH = os.path.join(ROOT, "docs", "data.json")
SEEN_BOARD_PATH = os.path.join(ROOT, "state", "seen_board.json")
HISTORY_EVENTS_PATH = os.path.join(ROOT, "history", "events.jsonl")
TRIPS_PATH = os.path.join(ROOT, "docs", "trips.json")
TRIPS_SEEN_PATH = os.path.join(ROOT, "state", "trips_seen.json")
PRIVATE_SEEN_PATH = os.path.join(ROOT, "state", "trips_seen.enc.json")
DAILY_NEW_PATH = os.path.join(ROOT, "state", "daily_new.json")
GUARD_PATH = os.path.join(ROOT, "state", "guard.json")
DIRECT_PATH = os.path.join(ROOT, "docs", "direct.json")
COMPARE_LOG_PATH = os.path.join(ROOT, "state", "compare_log.json")
DIRECT_SEEN_PATH = os.path.join(ROOT, "state", "direct_seen.json")
FETCH_FAIL_PATH = os.path.join(ROOT, "state", "fetch_fail.json")
SENT_LOG_PATH = os.path.join(ROOT, "state", "sent_log.json")


def load_watches():
    with open(WATCHLIST_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return [w for w in cfg.get("watches", [])]


def load_prev_snapshot():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_snapshot(snap):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False)


def site_failed(e):
    """자료 사이트를 못 읽은 것: 한 번은 조용히 넘기고, 두 번 연속이면 텔레그램으로 한 번만 알린다.
    실행을 실패로 끝내지 않으므로 GitHub 실패 메일은 가지 않는다. 코드 오류는 여기로 오지 않는다."""
    st = guard.load(FETCH_FAIL_PATH, {})
    n = st.get("count", 0) + 1
    print(f"::warning:: 수집 {n}번 연속 실패: {e}")
    code = 0
    if n >= 2 and not st.get("notified"):
        try:
            notify.notify(f"[왓치] 좌석 자료를 {n}번 연속 못 읽었어요.\n"
                          "줌마이트립이 응답하지 않거나 거절했어요. 다시 읽힐 때까지 새 좌석 알림이 늦어져요.")
            st["notified"] = True
        except Exception as x:
            print(f"::error:: 수집 실패 알림 발송 실패: {type(x).__name__}: {x}")
            code = 1          # 알리지도 못했으면 실패로 남긴다
    st["count"] = n
    guard.save(FETCH_FAIL_PATH, st)
    return code


def main():
    watches = load_watches()
    enabled = [w for w in watches if w.get("enabled", True)]
    if not enabled:
        print("활성화된 워치가 없습니다.")
        return 0

    base = os.environ.get("ZOOMWATCH_BASE")
    try:
        records, index = source.collect(enabled, base=base)
    except source.SiteError as e:
        return site_failed(e)
    except Exception as e:
        print(f"::error:: 수집 실패: {type(e).__name__}: {e}")
        return 1
    if guard.load(FETCH_FAIL_PATH, {}).get("count"):
        guard.save(FETCH_FAIL_PATH, {"count": 0})

    if not os.environ.get("NOTIFY_PROVIDER"):
        print("::warning:: NOTIFY_PROVIDER가 비어 있어 알림을 보내지 않고 로그에만 출력합니다.")

    # 감시 도시와 여행 도시는 자료가 오래 끊겨도 이전 좌석을 계속 유지한다
    private, keys = None, None
    try:
        private, keys = vault.load_private() if vault else (None, None)
    except Exception as e:
        print(f"::warning:: 잠금 자료를 열지 못함: {type(e).__name__}")
    trips = [] if private else trips_alert.load_trips(TRIPS_PATH)
    watched = {w["city_contains"] for w in enabled if w.get("city_contains")}
    watched |= {t["city"] for t in trips if t.get("city")}

    # 보드용 data.json 출력(매 실행, 알림 로직과 무관하게 전체 좌석을 보드로 내보냄)
    bd = None
    try:
        built = board.build_board_data(base=base)
        # 덮어쓰기 전에 두 자료(대한항공 직접 수집 / zoommytrip)를 맞대어 정확도를 본다
        cmp = None
        try:
            cmp = compare.run(built, DIRECT_PATH)
            if cmp:
                cmp["trend"] = compare.log(cmp, COMPARE_LOG_PATH)
                for city, r in cmp["cities"].items():
                    print(f"자료 대조 {city}: 일치율 {r['rate']:.1%} (둘 다 {r['both']} / 직접만 "
                          f"{len(r['only_direct'])} / zoommytrip만 {len(r['only_zoom'])})")
        except Exception as e:
            print(f"::warning:: 자료 대조 실패: {type(e).__name__}: {e}")
        # 대한항공 직접 수집 자료가 새것이면 해당 도시는 그 값으로 덮어쓴다
        dcities = direct.overlay(built, DIRECT_PATH)
        if dcities:
            print(f"직접 수집 자료 적용: {', '.join(dcities)} (수집 {built['direct']['collected']})")
        bd = guard.protect_board(guard.load(DOCS_DATA_PATH, {}), built, watched)
        if cmp:
            bd["compare"] = cmp
        else:
            bd.pop("compare", None)
        if bd.get("alert"):
            print(f"::warning:: 자료 이상: {len(bd['alert']['cities'])}개 도시의 이전 좌석을 유지합니다 "
                  f"({', '.join(bd['alert']['cities'][:10])})")
        # 출처별 자료 시각: 보드 오른쪽 위에 따로 보여 준다
        bd["sources"] = {
            "zoom": {"data": index.get("updated_at"), "fetched": built["updated"]},
            "direct": {"collected": (direct.load(DIRECT_PATH) or {}).get("collected"), "cities": dcities},
        }
        # 화면 '새로 뜬 좌석' 표식을 '전날(기준선) 대비 신규'로 재계산해 덮어씀
        dn = daily_new.mark_new(bd, DAILY_NEW_PATH)
        board.dump(DOCS_DATA_PATH, bd)
        print(f"보드 데이터 출력: docs/data.json ({len(bd['cities'])}개 도시, updated={bd['updated']}, 오늘 신규 {dn['new']}건/기준선 {dn['baseline']})")
    except Exception as e:
        print(f"::warning:: 보드 데이터 출력 실패: {type(e).__name__}: {e}")

    # 감시 도시의 자료가 끊기거나 복구되면 한 번씩만 알림
    if bd is not None:
        smsg, gstate = guard.status_message(bd, watched, guard.load(GUARD_PATH, {}))
        try:
            if smsg:
                print(smsg)
                notify.notify(smsg)
            guard.save(GUARD_PATH, gstate)
        except Exception as e:
            # 상태를 저장하지 않아 다음 실행에서 다시 알린다
            print(f"::error:: 자료 상태 알림 발송 실패: {type(e).__name__}: {e}")

    # 변화 로그 누적(미래 예측용): 좌석 appear/disappear 이벤트를 history/events.jsonl에 추가
    if bd is not None:
        try:
            h = history.update_from_board(bd, SEEN_BOARD_PATH, HISTORY_EVENTS_PATH)
            print(f"히스토리: {h}")
        except Exception as e:
            print(f"::warning:: 히스토리 기록 실패: {type(e).__name__}: {e}")

    # 같은 좌석을 여러 알림이 겹쳐 보내지 않도록 최근 보낸 좌석을 기억한다
    now = datetime.now(board.KST)
    sent = guard.load(SENT_LOG_PATH, {})

    # 타겟 여행 알림: trips.json의 여행 날짜에 좌석이 새로 뜨면 알림
    if bd is not None:
        try:
            if private:                     # 여행 날짜와 이름은 로그에 찍지 않는다
                points = trips_alert.watch_points(private, now.strftime("%Y-%m-%d"))
                p_alerts, p_state = trips_alert.check_private(points, bd, vault.load_sealed(keys, PRIVATE_SEEN_PATH, {}))
                pmsg = trips_alert.format_private(p_alerts)
                if pmsg and not os.environ.get("NOTIFY_PROVIDER"):   # 보낼 곳이 없으면 로그에 찍히므로 상태도 남기지 않고 넘긴다
                    raise RuntimeError("NOTIFY_PROVIDER 없음")
                if pmsg:
                    notify.notify(pmsg)
                vault.save_sealed(keys, PRIVATE_SEEN_PATH, p_state)
                print(f"내 여행: 대기 구간 확인 완료, 알림 {'보냄' if pmsg else '없음'}")
            elif trips:
                t_alerts, _ = trips_alert.check(trips, bd, TRIPS_SEEN_PATH)
                tmsg = trips_alert.format_msg(t_alerts)
                if tmsg:
                    print("---- 타겟 여행 알림 ----")
                    print(tmsg)
                    try:
                        notify.notify(tmsg)
                        direct_alert.record(sent, "trip", ["|".join(a) for a in t_alerts], now)
                    except Exception as e:
                        print(f"::error:: 타겟 알림 발송 실패: {type(e).__name__}: {e}")
                else:
                    print(f"타겟 여행 {len(trips)}건 — 새로 뜬 좌석 없음")
            else:
                print("타겟 여행 없음(docs/trips.json 비어있음)")
        except Exception as e:
            print(f"::warning:: 타겟 알림 처리 실패: {type(e).__name__}" + ("" if private else f": {e}"))

    # 직접 수집 자료에 새로 뜬 프레스티지 좌석: 모든 날짜
    try:
        fresh, dstate = direct_alert.check(DIRECT_PATH, guard.load(DIRECT_SEEN_PATH, {}), now)
        rows = [r for r in fresh if not direct_alert.sent_elsewhere(sent, "direct", "|".join(r[:3]), now)]
        print(f"직접 수집 새 좌석 {len(fresh)}건 (이미 알린 {len(fresh) - len(rows)}건 제외)")
        dmsg = direct_alert.format_msg(rows)
        if dmsg:
            print(dmsg)
            notify.notify(dmsg)
            direct_alert.record(sent, "direct", ["|".join(r[:3]) for r in rows], now)
        guard.save(DIRECT_SEEN_PATH, dstate)
    except Exception as e:
        # 상태를 저장하지 않아 다음 실행에서 다시 알린다
        print(f"::error:: 직접 수집 알림 실패: {type(e).__name__}: {e}")

    prev = load_prev_snapshot()
    first_run = not prev  # 첫 실행이면 전부 '신규'로 쏟아지지 않게 알림은 건너뛰고 기준선만 저장

    alerts, snapshot = logic.run(enabled, records, prev)
    found = len(alerts)
    alerts = direct_alert.drop_sent_records(alerts, sent, now)
    if found != len(alerts):
        print(f"이미 알린 좌석과 겹치는 {found - len(alerts)}건 제외")
    snapshot, held = guard.protect_snapshot(prev, snapshot, datetime.now(board.KST).strftime("%Y-%m-%d"))
    if held:
        print(f"::warning:: 알림 기준 유지: {', '.join('/'.join(g) for g in held[:10])} (총 {len(held)}묶음)")

    print(f"수집 레코드 {len(records)}건 / index updated_at={index.get('updated_at')} "
          f"/ 매칭·신규 알림 후보 {len(alerts)}건 / 첫실행={first_run}")

    if first_run:
        print("첫 실행: 기준 스냅샷만 저장하고 알림은 생략합니다(다음 실행부터 '신규'가 의미를 가짐).")
        guard.save(SENT_LOG_PATH, direct_alert.record(sent, "", [], now))
        save_snapshot(snapshot)
        return 0

    msg = notify.format_alerts(alerts)
    if msg:
        print("---- 알림 내용 ----")
        print(msg)
        try:
            notify.notify(msg)
            direct_alert.record(sent, "zoom", {k for a in alerts for k in direct_alert.leg_keys(a["rec"])
                                               if a["rec"].get("airline") == "KE" and a["rec"].get("trip") == "oneway"}, now)
        except Exception as e:
            print(f"::error:: 알림 발송 실패: {type(e).__name__}: {e}")
            # 기준을 저장하지 않아 다음 실행에서 같은 좌석을 다시 알린다
            guard.save(SENT_LOG_PATH, direct_alert.record(sent, "", [], now))
            return 0
    else:
        print("새로 뜬 좌석 없음 — 알림 생략.")

    guard.save(SENT_LOG_PATH, direct_alert.record(sent, "", [], now))
    save_snapshot(snapshot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
