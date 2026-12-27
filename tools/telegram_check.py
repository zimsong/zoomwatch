#!/usr/bin/env python3
"""텔레그램 연결 확인 (Actions의 telegram-check 가 실행).

- TELEGRAM_CHAT_ID 가 없으면: 최근 봇에게 말을 건 방마다 그 방의 번호를 보내 준다.
  온 말이 없으면 WAIT_SECONDS 동안 기다렸다가, 말을 걸자마자 답한다.
- 있으면: 그 방에 시험 알림을 한 통 보낸다.
공개 저장소라 로그가 공개되므로 토큰·방 번호·이름은 출력하지 않는다.
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import notify


def chat_ids(updates):
    """getUpdates 결과에서 방 번호만 순서대로(중복 없이). 채널은 뺀다."""
    out = []
    for u in updates:
        for kind in ("message", "my_chat_member"):
            chat = (u.get(kind) or {}).get("chat") or {}
            if chat.get("id") and chat.get("type") != "channel" and chat["id"] not in out:
                out.append(chat["id"])
    return out


def _get(token, method):
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", timeout=60) as r:
        return json.load(r).get("result")


def get_updates(token):
    """온 소식을 읽는다. 없으면 정해진 시간까지 기다린다(말을 걸면 바로 돌아온다)."""
    end = time.monotonic() + int(os.environ.get("WAIT_SECONDS") or 0)
    while True:
        left = int(end - time.monotonic())
        found = _get(token, f"getUpdates?timeout={max(0, min(left, 45))}") or []
        if found or left <= 0:
            return found


def bot_mark(token):
    """토큰이 어느 봇의 것인지 맞대어 볼 확인값(아이디를 로그에 그대로 적지 않는다)."""
    name = (_get(token, "getMe") or {}).get("username", "")
    return hashlib.sha256(name.lower().encode()).hexdigest()[:10]


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token:
        print("::error::TELEGRAM_BOT_TOKEN 이 비어 있습니다.")
        return 1
    try:
        if chat:
            notify.telegram_post(token, chat, "왓치 시험 알림이에요. 새 좌석이 뜨면 이 방으로 알려 드려요.\n" + notify.BOARD_URL)
            print("시험 알림을 보냈습니다.")
            return 0
        updates = get_updates(token)
        print(f"봇 확인값 {bot_mark(token)} / 받은 소식 {len(updates)}건")
        ids = chat_ids(updates)
        if not ids:
            print("::error::봇에게 온 메시지가 없습니다. 봇 대화방에서 '시작'을 누른 뒤 다시 실행하세요.")
            return 1
        for c in ids:
            notify.telegram_post(token, c, f"왓치 연결 번호예요. GitHub의 TELEGRAM_CHAT_ID 칸에 아래 숫자를 넣어 주세요.\n{c}")
        print(f"방 {len(ids)}곳에 연결 번호를 보냈습니다.")
        return 0
    except ValueError as e:      # 방 번호 칸에 다른 값이 들어 있음(값은 남기지 않는다)
        print(f"::error::{e}")
        return 1
    except urllib.error.HTTPError as e:
        # 주소에 토큰이 들어 있으므로 상태 코드만 남긴다
        why = {401: "토큰이 맞지 않습니다", 404: "토큰이 맞지 않습니다", 400: "방 번호가 맞지 않습니다",
               403: "봇이 그 방에 보낼 수 없습니다(시작을 누르지 않았거나 차단됨)"}.get(e.code, "텔레그램 응답 오류")
        print(f"::error::{why} (HTTP {e.code})")
        return 1


if __name__ == "__main__":
    sys.exit(main())
