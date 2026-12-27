import json, os, subprocess, sys, tempfile, unicodedata, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from zoomwatch import vault

PW = "파도 자전거 구름 라디오 7"
DATA = {"v": 1, "flights": [{"date": "2030-01-02", "people": [{"name": "홍길동", "seat": "1A"}]}]}


def node(script, *args):
    src = "require(%s);const V=globalThis.WatchVault;const A=process.argv.slice(2).map(p=>JSON.parse(require('fs').readFileSync(p,'utf8')));(async()=>{%s})().catch(e=>{console.error(e);process.exit(1)})" % (
        json.dumps(os.path.join(ROOT, "docs", "vault.js")), script)
    with tempfile.TemporaryDirectory() as d:
        js = os.path.join(d, "t.js")
        with open(js, "w") as f:
            f.write(src)
        paths = []
        for i, a in enumerate(args):
            p = os.path.join(d, f"{i}.json")
            with open(p, "w") as f:
                json.dump(a, f)
            paths.append(p)
        r = subprocess.run(["node", js, *paths], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


class VaultTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = vault.make_lock(PW)

    def test_roundtrip(self):
        box = vault.seal(self.lock, DATA)
        self.assertEqual(vault.unseal(vault.open_lock(self.lock, PW), box), DATA)

    def test_wrong_password(self):
        self.assertIsNone(vault.open_lock(self.lock, PW + "x"))

    def test_browser_opens_python_file(self):
        out = node("const k=await V.openWithPassword(A[0],A[2]);const bad=await V.openWithPassword(A[0],'틀린 비밀번호 아무거나');"
                   "console.log(JSON.stringify({d:await V.unseal(A[0],k,A[1]),bad}))",
                   self.lock, vault.seal(self.lock, DATA), "  " + unicodedata.normalize("NFD", PW))
        self.assertEqual(out, {"d": DATA, "bad": None})

    def test_device_wrap(self):
        out = node("const r=n=>crypto.getRandomValues(new Uint8Array(n));const prf=r(32),salt=r(32),key=r(138);"
                   "const rec={salt:V.b64(salt),...await V.wrapForDevice(prf,salt,key)};const back=await V.unwrapForDevice(prf,rec);"
                   "let other='opened';try{await V.unwrapForDevice(r(32),rec)}catch(e){other='refused'}"
                   "console.log(JSON.stringify({same:V.b64(back)===V.b64(key),other}))")
        self.assertEqual(out, {"same": True, "other": "refused"})

    def test_files_do_not_leak(self):
        box = vault.seal(self.lock, DATA)
        text = json.dumps([self.lock, box], ensure_ascii=False)
        for word in ("홍길동", "2030", PW, "flights"):
            self.assertNotIn(word, text)
        small, big = vault.seal(self.lock, {}), vault.seal(self.lock, DATA)
        self.assertEqual(len(small["data"]), len(big["data"]))   # 길이로도 내용이 드러나지 않는다

    def test_tampered(self):
        box = vault.seal(self.lock, DATA); raw = bytearray(vault._u(box["data"])); raw[5] ^= 1; box["data"] = vault._b(bytes(raw))
        with self.assertRaises(Exception):
            vault.unseal(vault.open_lock(self.lock, PW), box)

    def test_weak(self):
        for p in ("", "short1!", "19830210198302", "aaaaaaaaaaaaaaaaaa"):
            with self.assertRaises(ValueError):
                vault.make_lock(p)


if __name__ == "__main__":
    unittest.main()
