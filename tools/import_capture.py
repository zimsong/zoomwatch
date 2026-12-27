#!/usr/bin/env python3
"""크롬에서 꺼낸 조각(tools/chrome_capture.js 의 __zw.part 출력)을 docs/direct.json 으로 바꾼다.

  python3 tools/import_capture.py capture.jsonl            # docs/direct.json 에 쓴다
  python3 tools/import_capture.py capture.jsonl --check    # 검사만

capture.jsonl: 한 줄에 조각 하나(JSON). 방향마다 머리 1줄 + seg 조각 여러 줄.
머리의 hash 가 맞지 않으면(옮겨 적다 글자가 틀리면) 쓰지 않고 끝낸다.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ABC = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_"
BITS = (("E", 1), ("P", 2), ("U", 4), ("R", 8), ("G", 16), ("F", 32))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_DAYS = 25
# 한국 쪽 공항(출발이면 '가는편')과 도시 이름
HOME = {"ICN", "GMP"}
CITY = {"YVR": ("밴쿠버", "북미")}


def js_hash(s):
    h = 5381
    for ch in s:
        h = ((h * 33) ^ ord(ch)) & 0xFFFFFFFF
    return h


def read(path):
    heads, segs = {}, {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            o = json.loads(line)
            if "flights" in o:
                heads[o["dep"]] = o
            else:
                segs.setdefault(o["dep"], {}).update(o["seg"])
    return heads, segs


def decode(head, seg):
    """→ {"YYYY-MM-DD": [[편명, 출발시각, 등급글자], ...]}"""
    flights, times = head["flights"], head["times"]
    canon = (head["dep"] + head["arr"] + ",".join(flights)
             + json.dumps(times, separators=(",", ":"), ensure_ascii=False)
             + "".join(k + seg[k] for k in sorted(seg)))
    if js_hash(canon) != head["hash"]:
        raise ValueError(f"{head['dep']}: 검사값 불일치 — 조각을 옮겨 적다 틀린 글자가 있습니다")
    nf = len(flights)
    days = {}
    for first in sorted(seg):
        s = seg[first]
        if len(s) % nf:
            raise ValueError(f"{head['dep']} {first}: 글자 수가 항공편 수의 배수가 아닙니다")
        d0 = datetime.strptime(first, "%Y%m%d")
        for i in range(len(s) // nf):
            ymd = (d0 + timedelta(days=i)).strftime("%Y%m%d")
            rows = []
            for j, fno in enumerate(flights):
                ch = s[i * nf + j]
                if ch == ".":
                    continue
                mask = ABC.index(ch)
                t = [tm for since, tm in times[fno] if since <= ymd]
                rows.append([fno, t[-1] if t else times[fno][0][1], "".join(c for c, b in BITS if mask & b)])
            if rows:
                days[f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"] = rows
    if len(days) != head["n"]:
        raise ValueError(f"{head['dep']}: 날짜 수 {len(days)} ≠ {head['n']}")
    return days


def build(path, now=None):
    heads, segs = read(path)
    routes = {}
    for dep, head in heads.items():
        days = decode(head, segs.get(dep, {}))
        out = dep in HOME
        code = head["arr"] if out else dep
        city, cont = CITY.get(code, (code, "기타"))
        r = routes.setdefault(code, {"code": code, "city": city, "cont": cont, "O": {}, "I": {}})
        r["O" if out else "I"] = days
    for r in routes.values():
        for k in ("O", "I"):
            if len(r[k]) < MIN_DAYS:
                raise ValueError(f"{r['code']} {k}: {len(r[k])}일뿐 — 수집이 덜 됐습니다")
    now = now or datetime.now(KST)
    return {"collected": now.isoformat(timespec="minutes"),
            "source": "koreanair.com 보너스 좌석 조회 (회사 PC 크롬)",
            "routes": list(routes.values())}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    d = build(argv[1])
    for r in d["routes"]:
        for k in ("O", "I"):
            n = lambda c: sum(1 for rows in r[k].values() if any(c in x[2] for x in rows))
            print(f"{r['city']} {k}: {len(r[k])}일 / P {n('P')}일 / U {n('U')}일 / E {n('E')}일 "
                  f"({min(r[k])} ~ {max(r[k])})")
    if "--check" in argv:
        return 0
    out = os.path.join(ROOT, "docs", "direct.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    print("저장:", out, f"({os.path.getsize(out):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
