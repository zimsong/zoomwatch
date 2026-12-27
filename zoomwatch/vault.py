"""
보드 잠금(이름·예약 요약을 공개 저장소에 암호화해서만 두기 위한 모듈).

- docs/lock.json        : 비밀번호로 잠근 개인 열쇠 + 공개 열쇠. 누구나 볼 수 있지만 비밀번호 없이는 쓸모가 없다.
- docs/private.enc.json : 공개 열쇠로 잠근 자료. 만들 때는 비밀번호가 필요 없고, 열 때만 필요하다.

비밀번호는 GitHub 비밀 값 BOARD_PASSWORD로만 받는다. 화면·로그·파일에 적지 않는다.
브라우저 쪽 짝은 docs/vault.js. 두 파일의 상수와 형식은 같아야 한다(tests/test_vault.py가 확인).
"""
import base64
import json
import os
import sys
import unicodedata

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITER = 10_000_000   # 휴대폰에서 비밀번호로 열 때 몇 초. 지문으로 열 때는 이 계산을 하지 않는다
MIN_LEN = 10
LOCK_AAD = b"watch-lock-v1"
DATA_AAD = b"watch-private-v1"
PAD = 4096

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK_PATH = os.path.join(ROOT, "docs", "lock.json")
DATA_PATH = os.path.join(ROOT, "docs", "private.enc.json")


def _b(x):
    return base64.b64encode(x).decode()


def _u(x):
    return base64.b64decode(x)


def clean(password):
    """기기마다 한글을 다르게 저장하는 것(NFC/NFD)과 앞뒤 공백을 맞춘다."""
    return unicodedata.normalize("NFC", password or "").strip()


def weakness(password):
    """약하면 이유를, 괜찮으면 None을 돌려준다."""
    p = clean(password)
    if len(p) < MIN_LEN:
        return f"비밀번호가 {MIN_LEN}자보다 짧습니다"
    if p.isdigit():
        return "숫자로만 된 비밀번호입니다"
    if len(set(p)) < 6:
        return "같은 글자가 너무 많이 반복됩니다"
    return None


def _stretch(password, salt, iterations):
    return PBKDF2HMAC(hashes.SHA256(), 32, salt, iterations).derive(clean(password).encode("utf-8"))


def _raw_pub(pub):
    return pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def make_lock(password, iterations=ITER):
    why = weakness(password)
    if why:
        raise ValueError(why)
    priv = ec.generate_private_key(ec.SECP256R1())
    pkcs8 = priv.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                               serialization.NoEncryption())
    salt, iv = os.urandom(16), os.urandom(12)
    sealed = AESGCM(_stretch(password, salt, iterations)).encrypt(iv, pkcs8, LOCK_AAD)
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": iterations, "salt": _b(salt), "iv": _b(iv),
            "key": _b(sealed), "pub": _b(_raw_pub(priv.public_key()))}


def open_lock(lock, password):
    """맞는 비밀번호면 개인 열쇠, 아니면 None."""
    try:
        der = AESGCM(_stretch(password, _u(lock["salt"]), lock["iter"])).decrypt(
            _u(lock["iv"]), _u(lock["key"]), LOCK_AAD)
    except InvalidTag:
        return None
    return serialization.load_der_private_key(der, None)


def _data_key(shared, epk, pub):
    return HKDF(hashes.SHA256(), 32, salt=epk + pub, info=DATA_AAD).derive(shared)


def seal(lock, obj):
    """공개 열쇠로 잠근다(비밀번호 불필요). 길이로 내용이 짐작되지 않게 4KB 단위로 채운다."""
    pub_raw = _u(lock["pub"])
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pub_raw)
    eph = ec.generate_private_key(ec.SECP256R1())
    epk = _raw_pub(eph.public_key())
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % PAD)
    iv = os.urandom(12)
    data = AESGCM(_data_key(eph.exchange(ec.ECDH(), pub), epk, pub_raw)).encrypt(iv, text, DATA_AAD)
    return {"v": 1, "epk": _b(epk), "iv": _b(iv), "data": _b(data)}


def unseal(priv, box):
    epk = _u(box["epk"])
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), epk)
    key = _data_key(priv.exchange(ec.ECDH(), peer), epk, _raw_pub(priv.public_key()))
    return json.loads(AESGCM(key).decrypt(_u(box["iv"]), _u(box["data"]), DATA_AAD))


def _write(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
        f.write("\n")


def load_private():
    """BOARD_PASSWORD로 잠긴 자료를 연다. 준비되지 않았으면 (None, None). 내용은 로그에 찍지 않는다."""
    pw = os.environ.get("BOARD_PASSWORD", "")
    if not clean(pw) or not os.path.exists(LOCK_PATH) or not os.path.exists(DATA_PATH):
        return None, None
    with open(LOCK_PATH, encoding="utf-8") as f:
        lock = json.load(f)
    priv = open_lock(lock, pw)
    if priv is None:
        raise ValueError("BOARD_PASSWORD가 지금 잠금과 맞지 않습니다")
    with open(DATA_PATH, encoding="utf-8") as f:
        return unseal(priv, json.load(f)), (lock, priv)


def load_sealed(keys, path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return unseal(keys[1], json.load(f))


def save_sealed(keys, path, obj):
    """내용이 그대로면 파일을 건드리지 않는다(잠글 때마다 값이 달라져 매번 커밋되는 것을 막음)."""
    if os.path.exists(path) and load_sealed(keys, path, None) == obj:
        return False
    _write(path, seal(keys[0], obj))
    return True


def init(replace=False):
    """GitHub 실행용: BOARD_PASSWORD로 lock.json을 만든다. 비밀번호에 대해서는 결과만 말한다."""
    pw = os.environ.get("BOARD_PASSWORD", "")
    if not clean(pw):
        print("::error::BOARD_PASSWORD 비밀 값이 비어 있습니다")
        return 1
    why = weakness(pw)
    if why:
        print(f"::error::{why}. 더 긴 비밀번호로 바꿔 넣어 주세요")
        return 1
    if os.path.exists(LOCK_PATH) and not replace:
        with open(LOCK_PATH, encoding="utf-8") as f:
            same = open_lock(json.load(f), pw) is not None
        print("이미 잠겨 있고 비밀번호가 맞습니다" if same else
              "::error::지금 잠금과 다른 비밀번호입니다. 바꾸려면 replace로 다시 실행하세요")
        return 0 if same else 1
    _write(LOCK_PATH, make_lock(pw))
    print("잠금 파일을 만들었습니다")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "init":
        sys.exit(init(replace="--replace" in sys.argv))
    if cmd == "seal" and len(sys.argv) == 3:       # python -m zoomwatch.vault seal <저장소 밖의 원본.json>
        with open(LOCK_PATH, encoding="utf-8") as f:
            _lock = json.load(f)
        with open(sys.argv[2], encoding="utf-8") as f:
            _write(DATA_PATH, seal(_lock, json.load(f)))
        print("docs/private.enc.json 저장")
        sys.exit(0)
    sys.exit("사용법: python -m zoomwatch.vault init [--replace] | seal <원본.json>")
