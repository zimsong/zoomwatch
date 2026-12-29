"""
알림 발송 (교체 가능한 구조).

NOTIFY_PROVIDER 환경변수로 선택:
  kakao    : 카카오톡 '나에게 보내기' (대표님 본인 카톡으로)
  telegram : 텔레그램 봇 (가족 그룹방 가능). 연결은 tools/telegram_check.py 로 확인
  console  : 그냥 출력 (테스트용, 기본값)

표준 라이브러리만 사용 — GitHub Actions에서 pip install 불필요.
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime

KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"
KAKAO_SEND_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"
ZMT_URL = "https://zoommytrip.kr/"
BOARD_URL = "https://zimsong.github.io/zoomwatch/"


# ---------- 메시지 조립 ----------

def _cabin_ko(c):
    return {"business": "비즈", "first": "퍼스트"}.get(c, c or "")


def format_seats(rows, source="", max_days=100):
    """편도 좌석 [(도시, 'O'|'I', 날짜, 출발시각들, 좌석 이름)] → 방향별·날짜순으로 하루 한 줄씩 모두 보여 주는 문구."""
    groups = {}
    for city, k, date, times, cabin in rows:
        ts = groups.setdefault((city, cabin, k), {}).setdefault(date, set())
        ts.update(x for x in (times or "").split(", ") if x)
    if not groups:
        return None
    total = sum(max(len(ts), 1) for days in groups.values() for ts in days.values())
    lines, left = [f"[마일리지 좌석 {total}건]" + (f" {source} 기준" if source else "")], max_days
    for (city, cabin, k), days in sorted(groups.items(), key=lambda g: (g[0][0], g[0][1], g[0][2] != "O")):
        lines.append(f"\n🆕 {city} {cabin} {'가는편' if k == 'O' else '오는편'}")
        for date in sorted(days)[:max(left, 0)]:
            wd = "월화수목금토일"[datetime.strptime(date, "%Y-%m-%d").weekday()]
            lines.append(f"{date}({wd}) {', '.join(sorted(days[date]))}".rstrip())
        if len(days) > left:
            lines.append(f"…외 {len(days) - max(left, 0)}일은 왓치에서 볼 수 있어요")
        left -= len(days)
    return "\n".join(lines)


def format_alerts(alerts, max_lines=12):
    """alerts(logic.run 결과)를 사람이 읽는 한국어 메시지로. 편도는 날짜순으로 모두, 왕복 등 나머지는 뒤에 몇 줄만."""
    oneway, lines = [], []
    for a in alerts:
        r = a["rec"]
        k = {"outbound": "O", "inbound": "I"}.get(r.get("direction"))
        if r.get("trip") == "oneway" and k and r.get("dep_date"):
            cabin = {"business": "프레스티지", "first": "퍼스트", "upgrade": "승급"}.get(r.get("cabin"), r.get("cabin") or "")
            oneway.append((r.get("city"), k, r["dep_date"], r.get("dep_time"), cabin))
            continue
        trip = {"roundtrip": "왕복", "oneway": "편도", "upgrade": "승급"}.get(r.get("trip"), r.get("trip"))
        date_str = r.get("dep_date") or ""
        if r.get("ret_date"):
            date_str += "~" + r.get("ret_date")
        seats = [n for n, v in (("가O", r.get("seat_out")), ("오O", r.get("seat_ret"))) if str(v).upper() == "O"]
        tag = "🆕" if a["reason"] == "new" else "•"
        lines.append(f"{tag} {r.get('city')} {_cabin_ko(r.get('cabin'))} {trip} {date_str} {'/'.join(seats)}".strip())
    parts = [format_seats(oneway, "줌마이트립")]
    if lines:
        more = f"\n…외 {len(lines) - max_lines}건" if len(lines) > max_lines else ""
        parts.append(f"[왕복 {len(lines)}건]\n" + "\n".join(lines[:max_lines]) + more)
    return "\n\n".join(p for p in parts if p) or None


# ---------- 카카오 ----------

def _post_form(url, data, headers=None):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def kakao_refresh_access_token(rest_api_key, refresh_token):
    """refresh_token으로 새 access_token을 발급. Kakao가 새 refresh_token을 줄 때도 있다."""
    res = _post_form(KAKAO_TOKEN_URL, {
        "grant_type": "refresh_token",
        "client_id": rest_api_key,
        "refresh_token": refresh_token,
    })
    return res  # {access_token, expires_in, [refresh_token, refresh_token_expires_in]}


def kakao_send_memo(access_token, text, link_url=ZMT_URL):
    template = {
        "object_type": "text",
        "text": text[:200],  # 카카오 텍스트 200자 제한
        "link": {"web_url": link_url, "mobile_web_url": link_url},
        "button_title": "좌석 보기",
    }
    return _post_form(
        KAKAO_SEND_URL,
        {"template_object": json.dumps(template, ensure_ascii=False)},
        headers={"Authorization": f"Bearer {access_token}"},
    )


def send_kakao(text):
    rest = os.environ["KAKAO_REST_API_KEY"]
    refresh = os.environ["KAKAO_REFRESH_TOKEN"]
    tok = kakao_refresh_access_token(rest, refresh)
    access = tok["access_token"]
    kakao_send_memo(access, text)
    # Kakao가 refresh_token을 갱신해 주면(약 2개월마다) 알려준다.
    # 공개 저장소에서는 Actions 로그가 공개되므로 토큰 값을 로그에 남기지 않는다.
    # 로그에는 마스킹(::add-mask::)하고, 실제 값은 본인 카톡('나와의 채팅')으로만 전달.
    if tok.get("refresh_token"):
        new_rt = tok["refresh_token"]
        print("::add-mask::" + new_rt)
        print("::warning:: 카카오가 새 refresh_token을 발급했습니다. "
              "카톡 '나와의 채팅'으로 보낸 값으로 GitHub Secret(KAKAO_REFRESH_TOKEN)을 교체하세요.")
        try:
            kakao_send_memo(access,
                            "🔑 왓치: 카카오 refresh_token 갱신됨\n"
                            "GitHub Secret KAKAO_REFRESH_TOKEN 을 아래 값으로 교체하세요:\n" + new_rt)
        except Exception:
            pass


# ---------- 텔레그램 ----------

def telegram_post(token, chat_id, text):
    # 방 번호 칸에 다른 값(비밀번호 등)이 잘못 들어가면 밖으로 내보내지 않는다. 값은 오류에도 적지 않는다
    chat_id = str(chat_id).strip()
    if not re.fullmatch(r"-?[0-9]{1,20}", chat_id):
        raise ValueError("TELEGRAM_CHAT_ID가 방 번호(숫자) 형식이 아닙니다")
    return _post_form(TELEGRAM_API.format(token=token),
                      {"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": "true"})


def send_telegram(text):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    telegram_post(token, chat_id, text)


# ---------- 디스패처 ----------

def notify(text):
    if not text:
        return
    provider = os.environ.get("NOTIFY_PROVIDER", "console").lower()
    if provider == "kakao":
        send_kakao(text)
    elif provider == "telegram":
        send_telegram(text)
    else:
        print("[console 알림]\n" + text)
