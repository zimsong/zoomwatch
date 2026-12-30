/* 보드 잠금: 브라우저 쪽. 짝은 zoomwatch/vault.py (형식과 상수가 같아야 한다).
   비밀번호와 지문 결과는 이 기기 밖으로 나가지 않는다. */
(function(root){
  const C=root.crypto, S=C.subtle, enc=new TextEncoder(), dec=new TextDecoder();
  const LOCK_AAD=enc.encode("watch-lock-v1"), DATA_AAD=enc.encode("watch-private-v1"), FINGER_AAD=enc.encode("watch-finger-v1");
  const EC={name:"ECDH",namedCurve:"P-256"};
  const b64=a=>{ let s=""; new Uint8Array(a).forEach(x=>s+=String.fromCharCode(x)); return btoa(s); };
  const un=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  const cat=(a,b)=>{ const o=new Uint8Array(a.length+b.length); o.set(a); o.set(b,a.length); return o; };
  const clean=p=>(p||"").normalize("NFC").trim();

  async function hkdf(bits,salt,info,use){
    const k=await S.importKey("raw",bits,"HKDF",false,["deriveKey"]);
    return S.deriveKey({name:"HKDF",hash:"SHA-256",salt,info},k,{name:"AES-GCM",length:256},false,use);
  }
  // 비밀번호 → 개인 열쇠(PKCS8). 틀리면 null
  async function openWithPassword(lock,password){
    const base=await S.importKey("raw",enc.encode(clean(password)),"PBKDF2",false,["deriveKey"]);
    const k=await S.deriveKey({name:"PBKDF2",hash:"SHA-256",salt:un(lock.salt),iterations:lock.iter},base,{name:"AES-GCM",length:256},false,["decrypt"]);
    try{ return new Uint8Array(await S.decrypt({name:"AES-GCM",iv:un(lock.iv),additionalData:LOCK_AAD},k,un(lock.key))); }
    catch(e){ return null; }
  }
  async function unseal(lock,pkcs8,box){
    const priv=await S.importKey("pkcs8",pkcs8,EC,false,["deriveBits"]);
    const epk=un(box.epk), peer=await S.importKey("raw",epk,EC,false,[]);
    const shared=await S.deriveBits({name:"ECDH",public:peer},priv,256);
    const k=await hkdf(shared,cat(epk,un(lock.pub)),DATA_AAD,["decrypt"]);
    return JSON.parse(dec.decode(await S.decrypt({name:"AES-GCM",iv:un(box.iv),additionalData:DATA_AAD},k,un(box.data))));
  }

  // 공개 열쇠로 잠그기(vault.py의 seal과 같은 형식). 앱에서 읽은 예약을 이 휴대폰에 둘 때 쓴다
  async function seal(lock,obj){
    const e=await S.generateKey(EC,true,["deriveBits"]), epk=new Uint8Array(await S.exportKey("raw",e.publicKey)), pub=un(lock.pub);
    const shared=await S.deriveBits({name:"ECDH",public:await S.importKey("raw",pub,EC,false,[])},e.privateKey,256), iv=C.getRandomValues(new Uint8Array(12));
    const k=await hkdf(shared,cat(epk,pub),DATA_AAD,["encrypt"]);
    return {v:1,epk:b64(epk),iv:b64(iv),data:b64(await S.encrypt({name:"AES-GCM",iv,additionalData:DATA_AAD},k,enc.encode(JSON.stringify(obj))))};
  }

  // ---- 지문·얼굴: 기기 인증기가 준 비밀(PRF)로 개인 열쇠를 한 번 더 잠가 이 기기에만 둔다 ----
  const wrapKey=(prf,salt,use)=>hkdf(prf,salt,FINGER_AAD,use);
  async function wrapForDevice(prf,salt,pkcs8){
    const iv=C.getRandomValues(new Uint8Array(12));
    return {iv:b64(iv),key:b64(await S.encrypt({name:"AES-GCM",iv,additionalData:FINGER_AAD},await wrapKey(prf,salt,["encrypt"]),pkcs8))};
  }
  async function unwrapForDevice(prf,rec){
    return new Uint8Array(await S.decrypt({name:"AES-GCM",iv:un(rec.iv),additionalData:FINGER_AAD},await wrapKey(prf,un(rec.salt),["decrypt"]),un(rec.key)));
  }
  const prfOf=cred=>{ const r=cred.getClientExtensionResults(); return r.prf&&r.prf.results&&r.prf.results.first||null; };
  async function askFinger(id,salt){
    const cred=await navigator.credentials.get({publicKey:{challenge:C.getRandomValues(new Uint8Array(32)),rpId:location.hostname,
      allowCredentials:[{type:"public-key",id}],userVerification:"required",timeout:60000,extensions:{prf:{eval:{first:salt}}}}});
    return prfOf(cred);
  }
  async function enrollFinger(lock,pkcs8){
    const salt=C.getRandomValues(new Uint8Array(32));
    const cred=await navigator.credentials.create({publicKey:{challenge:C.getRandomValues(new Uint8Array(32)),
      rp:{name:"왓치 보드",id:location.hostname},user:{id:C.getRandomValues(new Uint8Array(16)),name:"watch",displayName:"왓치 보드"},
      pubKeyCredParams:[{type:"public-key",alg:-7},{type:"public-key",alg:-257}],
      authenticatorSelection:{authenticatorAttachment:"platform",residentKey:"required",requireResidentKey:true,userVerification:"required"},
      timeout:60000,extensions:{prf:{eval:{first:salt}}}}});
    const id=new Uint8Array(cred.rawId);
    const prf=prfOf(cred)||await askFinger(id,salt);   // 등록 때 바로 주지 않는 기기는 한 번 더 묻는다
    if(!prf) throw new Error("no-prf");
    return {v:1,id:b64(id),salt:b64(salt),pub:lock.pub,...await wrapForDevice(prf,salt,pkcs8)};
  }
  async function openWithFinger(rec){
    const prf=await askFinger(un(rec.id),un(rec.salt));
    if(!prf) throw new Error("no-prf");
    return unwrapForDevice(prf,rec);
  }
  const isPhone=()=>/Android|iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.maxTouchPoints>1&&matchMedia("(pointer:coarse)").matches);
  // 지문을 쓸 수 없으면 이유와 할 일을 한 줄로, 쓸 수 있으면 null
  async function fingerProblem(){
    const ua=navigator.userAgent, ios=/iPhone|iPad|iPod|Macintosh/.test(ua), go=ios?"사파리":"크롬";
    if(/; wv\)|KAKAOTALK|NAVER\(|Instagram|FBAN|FBAV|Line\/|DaumApps/i.test(ua)) return "다른 앱 안에서 열려 있어 지문을 쓸 수 없어요. 메뉴에서 "+(ios?"사파리로":"크롬으로")+" 열어 주세요.";
    if(!root.PublicKeyCredential||!navigator.credentials) return "이 브라우저는 지문 열기를 지원하지 않아요. "+go+"에서 이 주소를 열어 주세요.";
    try{ const c=PublicKeyCredential.getClientCapabilities&&await PublicKeyCredential.getClientCapabilities(); if(c&&c["extension:prf"]===false) return "이 브라우저는 지문 열기를 지원하지 않아요. "+go+" 최신 버전에서 열어 주세요."; }catch(e){}
    try{ if(await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable()) return null; }catch(e){}
    return "휴대폰에 지문이나 화면 잠금이 켜져 있는지 봐 주세요."+(/SamsungBrowser/.test(ua)?" 켜져 있으면 크롬에서 이 주소를 열어 주세요.":"");
  }
  const fingerReady=async()=>isPhone()&&!await fingerProblem();
  root.WatchVault={openWithPassword,unseal,seal,enrollFinger,openWithFinger,fingerReady,fingerProblem,isPhone,wrapForDevice,unwrapForDevice,b64,un};
})(typeof window!=="undefined"?window:globalThis);
