/* 왓치 앱: 언제나 새로 받고, 연결이 안 될 때만 마지막에 받은 파일을 쓴다.
   여기에 남는 것은 누구나 받을 수 있는 공개 파일뿐이다. 이름·예약은 암호화된 채로만 남고,
   풀린 자료·비밀번호·열쇠는 이 파일을 거치지 않는다. */
const CACHE="watch-last";
const KEEP=["./","vault.js","manifest.webmanifest","icon-seat-192.png","data.json","trips.json","lock.json","private.enc.json"].map(p=>new URL(p,self.registration.scope).href);
const WAIT_MS=12000;

self.addEventListener("install",e=>{ self.skipWaiting(); });
self.addEventListener("activate",e=>e.waitUntil((async()=>{
  for(const k of await caches.keys()) if(k.startsWith("watch-")&&k!==CACHE) await caches.delete(k);
  await self.clients.claim();
})()));

function keyOf(req){ const u=new URL(req.url); u.search=""; u.hash=""; if(u.href.endsWith("/index.html")) u.pathname=u.pathname.slice(0,-10); return u.href; }

async function fresh(req,key){
  const ctl=new AbortController(), t=setTimeout(()=>ctl.abort(),WAIT_MS);
  try{
    const res=await fetch(key+"?t="+Date.now(),{cache:"no-store",credentials:"same-origin",redirect:"follow",signal:ctl.signal});
    if(res.status>=500) throw new Error("server "+res.status);
    const body=await res.arrayBuffer();
    return {res,body};
  } finally { clearTimeout(t); }
}
async function answer(req){
  const key=keyOf(req), c=await caches.open(CACHE);
  try{
    const {res,body}=await fresh(req,key);
    const type=res.headers.get("content-type")||"application/octet-stream";
    if(res.ok) await c.put(key,new Response(body,{headers:{"content-type":type,"x-watch-saved":new Date().toISOString()}})).catch(()=>{});
    else if(res.status===404) await c.delete(key);
    return new Response(body,{status:res.status,headers:{"content-type":type,"cache-control":"no-store"}});
  }catch(err){
    const old=await c.match(key);
    if(!old) throw err;
    const h=new Headers(old.headers); h.set("x-watch-last",old.headers.get("x-watch-saved")||"1");   // 화면이 '마지막 자료'라고 표시한다
    return new Response(await old.arrayBuffer(),{headers:h});
  }
}
self.addEventListener("fetch",e=>{
  if(e.request.method==="GET"&&KEEP.includes(keyOf(e.request))) e.respondWith(answer(e.request));
});
