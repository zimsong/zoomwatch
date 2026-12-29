#!/usr/bin/env python3
"""대표 본인 텔레그램 방으로 한 통 보내기 (Actions의 tell 이 실행).

저장소와 로그가 공개라서 내용은 두 가지 방식으로만 받는다.
- KIND: 미리 정해 둔 내용 없는 문구
- SEALED: docs/lock.json의 공개 열쇠로 잠근 글. BOARD_PASSWORD로 여기서만 풀고, 로그에는 찍지 않는다.
"""
import base64
import json
import os
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import notify, vault

TEXT = {
    "change": "✈️ 예약현황에 달라진 점이 있어요. 클로드 채팅에서 확인해 주세요.",
    "urgent": "⏰ 예약현황에 서둘러 볼 일이 있어요. 클로드 채팅에서 바로 확인해 주세요.",
    "login": '🔑 대한항공 계정과 예약현황을 맞춰 볼 때예요. 클로드 채팅에 "더블체크하자"라고 적어 주세요.',
    "account": "🔑 대한항공 계정과 예약현황을 맞춰 봤어요. 결과는 클로드 채팅에서 확인해 주세요.",
    "calendar": "📅 캘린더에서 사라진 여행 일정이 있어요. 왓치에서도 지울지 클로드 채팅에서 알려 주세요.",
    "test": "✅ 예약현황 알림 시험이에요. 메일과 예약현황이 달라지면 이 방으로 알려 드려요.",
}


def opened(sealed):
    """잠긴 글을 푼다. 풀 수 없으면 None(정해 둔 문구로 대신한다)."""
    try:
        with open(vault.LOCK_PATH, encoding="utf-8") as f:
            priv = vault.open_lock(json.load(f), os.environ.get("BOARD_PASSWORD", ""))
        return vault.unseal(priv, json.loads(base64.b64decode(sealed)))["text"] if priv else None
    except Exception:
        return None


def main():
    kind, sealed = os.environ.get("KIND", ""), os.environ.get("SEALED", "")
    if kind not in TEXT:
        print("::error::모르는 종류입니다.")
        return 1
    text = opened(sealed) if sealed else None
    try:
        notify.telegram_post(os.environ["TELEGRAM_BOT_TOKEN"].strip(), os.environ["TELEGRAM_CHAT_ID"].strip(), text or TEXT[kind])
    except urllib.error.HTTPError as e:      # 주소에 토큰이 있으므로 상태 코드만 남긴다
        print(f"::error::텔레그램 전송 실패 (HTTP {e.code})")
        return 1
    except Exception as e:
        print(f"::error::텔레그램 전송 실패 ({type(e).__name__})")
        return 1
    print("보냈습니다." + (" (잠긴 글)" if text else " (정해 둔 문구)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
