"""수집부터 새 좌석 비교까지 그대로 돌리되, 알림을 보내지 않고 아무것도 저장(커밋)하지 않는다.
내 여행 알림은 내용 없이 '있다'는 것만 로그에 남긴다."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["NOTIFY_PROVIDER"] = "console"
import main
from zoomwatch import notify

notify.notify = lambda *a, **k: print("[확인만] 보낼 알림 1건이 있지만 보내지 않았습니다.")
sys.exit(main.main())
