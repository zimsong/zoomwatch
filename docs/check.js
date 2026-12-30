/* 더블체크: 왓치 안드로이드 앱(window.WatchApp) 안에서만 쓴다.
   앱이 대한항공 화면을 따로 띄우고, 주인이 직접 로그인하면 예약 목록과 상세를 차례로 '보기만' 한다.
   - 누르는 것: '예약 상세보기', 접힌 여정 펼치기, 로그아웃. 그 밖의 버튼은 누르지 않는다.
   - 읽지 않는 것: 비밀번호. 저장하지 않는 것: 예약번호·항공권 번호·회원번호·연락처·마일리지.
   - 막히거나 일부만 읽으면 지난 기록을 그대로 둔다. */
(function(root){
"use strict";

// ---- ① 대한항공 화면 안에서 도는 부분(글자로 바꿔 보내므로 바깥 것을 쓰지 않는다) ----
function READER(cmd,arg){
  const vis=e=>!!(e&&e.getClientRects().length);
  const nodes=r=>{ const o=[], go=x=>{ for(const c of x.childNodes){ if(c.nodeType===3){ const t=c.nodeValue.replace(/\s+/g," ").trim(); if(t&&vis(c.parentElement)) o.push({t,e:c.parentElement}); } else if(c.nodeType===1&&!/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(c.tagName)){ go(c); if(c.shadowRoot) go(c.shadowRoot); } } }; go(r); return o; };
  const all=(sel,r)=>{ const o=[], go=x=>{ x.querySelectorAll(sel).forEach(e=>o.push(e)); x.querySelectorAll("*").forEach(e=>{ if(e.shadowRoot) go(e.shadowRoot); }); }; go(r||document); return o; };
  const up=e=>e.parentElement||(e.getRootNode&&e.getRootNode().host)||null;
  const txt=e=>(e.textContent||"").replace(/\s+/g," ").trim();
  const FL=/^(KE|OZ)\s?(\d{3,4})$/;
  const openBtns=()=>all("button,a").filter(b=>/예약 상세보기/.test(txt(b))&&vis(b));
  const codeOf=b=>{ const m=txt(b).match(/예약 상세보기\s*([A-Z0-9]{6})\b/); if(m) return m[1]; for(let e=up(b),i=0;e&&i<8;e=up(e),i++){ const k=txt(e).match(/예약번호\s*:?\s*([A-Z0-9]{6})/g); if(k) return k.length===1?k[0].slice(-6):null; } return null; };
  const logout=()=>all("button,a").find(b=>txt(b)==="로그아웃");
  const wide=()=>{ let m=document.querySelector("meta[name=viewport]"); if(!m){ m=document.createElement("meta"); m.name="viewport"; document.head.appendChild(m); } if(m.content!=="width=1280") m.content="width=1280"; };
  const cards=()=>{   // 여정(편) 하나를 감싸는 가장 큰 상자
    const f=nodes(document.body).filter(n=>FL.test(n.t)), seen=[], out=[];
    for(const n of f){ let e=n.e; for(let p=up(e);p&&p!==document.body;p=up(p)){ const k=f.filter(x=>x.e!==n.e&&p.contains(x.e)); if(k.length||/항공권 번호|대표자 연락처/.test(txt(p))) break; e=p; } if(!seen.includes(e)){ seen.push(e); out.push({e,f:n.t.replace(/\s/g,"")}); } }
    return out;
  };

  if(cmd==="state"){
    if(arg&&arg.wide) wide();
    const ns=nodes(document.body||document.documentElement), t=ns.slice(0,400).map(n=>n.t).join(" ");
    const code=(t.match(/예약번호\s*:\s*([A-Z0-9]{6})\b/)||[])[1]||null;
    return {path:location.pathname,ready:document.readyState==="complete",pw:all("input[type=password]").some(vis),out:!!logout(),list:openBtns().length,legs:ns.filter(n=>FL.test(n.t)).length,code,size:ns.length,
      deny:/access denied|접근이 거부|접속이 차단|비정상적인 접근/i.test(document.title+" "+t.slice(0,600)),
      cpt:all("#sec-if-cpt-container,#sec-cpt-if,iframe[src*='sec-cpt'],iframe[src*='captcha']").some(vis),
      none:/예약 ?(내역|목록|정보)?[이가]? ?(없습니다|없어요|존재하지)/.test(t)};
  }
  if(cmd==="list") return openBtns().map(b=>{ const code=codeOf(b); let s="",n=0; for(let e=up(b),i=0;e&&i<10;e=up(e),i++){ const t=txt(e); if((t.match(/예약번호/g)||[]).length>1) break; const m=t.match(/대기 예약|구매 완료|예약 완료|결제 대기|미결제/); if(m) s=m[0]; const k=t.match(/탑승 인원 수\s*(\d+)\s*명/); if(k) n=+k[1]; if(s&&n) break; } return {code,status:s,n}; });
  if(cmd==="open"){ const b=openBtns().find(b=>codeOf(b)===arg); if(!b) return false; b.click(); return true; }
  if(cmd==="back"){ history.back(); return true; }
  if(cmd==="expand"){ let n=0; all("[aria-expanded=false]").forEach(b=>{ if(!vis(b)||!/^(BUTTON|A)$/.test(b.tagName)) return; const own=(b.getAttribute("aria-label")||"")+" "+txt(b), box=txt(up(b)||b).slice(0,80); if(/여정\s?\d/.test(own)||(own.trim().length<12&&/여정\s?\d/.test(box))){ b.click(); n++; } }); return n; }
  if(cmd==="logout"){ const b=logout(); if(!b) return false; b.click(); return true; }

  if(cmd==="detail"){
    const ns=nodes(document.body), names=(arg&&arg.names)||{}, plain=s=>s.toUpperCase().replace(/[^A-Z]/g,"");
    // 탑승객 표에서 영문 이름만 읽는다. 회원번호·항공권 번호·연락처는 읽지 않는다
    const pax=[]; all("table,[role=table]").filter(t=>/탑승객/.test(txt(t))).forEach(t=>all("tr,[role=row]",t).forEach(r=>{ const c=r.querySelector("th,td,[role=rowheader],[role=cell]"); if(!c) return; const m=nodes(c).map(n=>n.t).join(" ").replace(/\([A-Z]{2}\).*$/,"").trim(); if(/^[A-Z]{2,}( [A-Z]+)+$/.test(m)&&!pax.includes(m)) pax.push(m); }));
    const heads=new Set(ns.map(n=>n.t).filter(t=>/^여정 ?\d+$/.test(t))).size;
    const legs=cards().map(({e,f})=>{
      const T=nodes(e).map(n=>n.t), t=T.join(" ");
      const day=t.match(/(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일/), dep=t.match(/출발시간\s*(\d\d:\d\d)/), arr=t.match(/도착시간\s*(\d\d:\d\d)(?:\s*\+\s*(\d)\s*일)?/), hm=t.match(/\d\d:\d\d(?:\s*\+\s*\d\s*일)?/g)||[];
      const ap=[]; (t.match(/\b[A-Z]{3}\b/g)||[]).forEach(x=>{ if(ap.length<2&&!ap.includes(x)) ap.push(x); });
      const c=t.match(/(일등석|프레스티지석|프리미엄석|일반석|이코노미석)\s*(?:\(\s*([^)]*?)\s*\))?/);
      // 이름 다음에 나오는 좌석 번호를 그 사람의 좌석으로 본다
      const who=[]; let cur=null; const known=x=>x in names||pax.some(p=>plain(p)===x);
      for(let i=0;i<T.length;i++){ let hit=0; for(let k=3;k>=1&&!hit;k--){ const s=T.slice(i,i+k); if(s.length===k&&s.every(x=>/^[A-Z][A-Z .\-]*$/.test(x))){ const x=plain(s.join("")); if(x.length>4&&known(x)) hit=k, cur={key:x,seat:"",svc:false}; } }
        if(hit){ who.push(cur); i+=hit-1; continue; } if(!cur) continue; const m=T[i].match(/(?:^|\s)(\d{1,2}[A-K])$/); if(m&&!cur.seat) cur.seat=m[1]; if(/좌석|기내식|서비스/.test(T[i])) cur.svc=true; }
      const p2=n=>String(n).padStart(2,"0"), last=hm.length>1?hm[1]:"";
      return {flight:f,date:day?`${day[1]}-${p2(day[2])}-${p2(day[3])}`:"",dep:dep?dep[1]:(hm[0]||"").slice(0,5),arr:arr?arr[1]:last.slice(0,5),plus:arr?+(arr[2]||0):+((last.match(/\+\s*(\d)/)||[])[1]||0),from:ap[0]||"",to:ap[1]||"",cabin:c?c[1]:"",how:c&&c[2]||"",wait:T.some(x=>/^대기(중| 중| 예약)?$/.test(x)),who};
    });
    return {code:(ns.slice(0,400).map(n=>n.t).join(" ").match(/예약번호\s*:\s*([A-Z0-9]{6})\b/)||[])[1]||null,heads,legs,pax:pax.map(plain)};
  }
  // 못 읽었을 때 고치는 데 쓸 화면 모양. 영문·숫자는 모두 가려 이름·번호·연락처가 남지 않는다
  const who=new RegExp(Object.values((arg&&arg.names)||{}).join("|")||"$^","g");
  if(cmd==="shape") return location.pathname+" "+innerWidth+"px\n"+nodes(document.querySelector("main")||document.body).slice(0,160).map(n=>n.e.tagName.toLowerCase()+":"+n.t.replace(/여정 ?\d/g,m=>m.replace(/\d/,"N")).replace(/[A-Z]/g,"A").replace(/[a-z]/g,"a").replace(/\d/g,"9").replace(/[가-힣*★]+\/[^ ]*/g,"(별명)").replace(/^(9명 ·).*/,"$1 (별명)").replace(who,"(이름)").slice(0,40)).join("\n");
  return null;
}

// ---- ② 읽은 것을 왓치 자료 모양으로 ----
const CITY={ICN:"인천",GMP:"김포",YVR:"밴쿠버",CTS:"삿포로",KIX:"오사카",UKB:"고베",NRT:"도쿄",HND:"도쿄",FUK:"후쿠오카",OKA:"오키나와",NGO:"나고야",LAX:"로스앤젤레스",SEA:"시애틀",SFO:"샌프란시스코",JFK:"뉴욕",YYZ:"토론토",HNL:"호놀룰루",PUS:"부산",CJU:"제주"};
const plus=(d,n)=>{ const x=new Date(d+"T00:00:00Z"); x.setUTCDate(x.getUTCDate()+n); return x.toISOString().slice(0,10); };
function cabin(l){ return l.cabin==="프레스티지석"?/승급/.test(l.how)?"프레스티지(마일리지 승급)":/보너스/.test(l.how)?"프레스티지(보너스)":"프레스티지":l.cabin.replace("이코노미석","일반석"); }
// 상세 화면 하나 → 줄들. 하나라도 모자라면 이유를 돌려준다(짐작해서 채우지 않는다)
function rowsOf(b,item,d,names){
  const bad=w=>({why:w}); if(!d||!d.legs.length) return bad("항공편을 못 찾음"); if(d.heads&&d.legs.length<d.heads) return bad("접힌 여정이 있음");
  const pax=d.pax.length?d.pax:[...new Set(d.legs.flatMap(l=>l.who.map(w=>w.key)))]; if(!pax.length) return bad("탑승객 이름을 못 찾음"); if(item.n&&pax.length!==item.n) return bad("탑승객 수가 다름");
  const rows=[];
  for(const l of d.legs){
    if(!/^\d{4}-\d\d-\d\d$/.test(l.date)||!/^\d\d:\d\d$/.test(l.dep)||!/^\d\d:\d\d$/.test(l.arr)||!l.from||!l.to||!l.cabin) return bad("날짜·시각·구간·등급 가운데 빈 것이 있음");
    const wait=l.wait||(d.legs.length===1&&item.status==="대기 예약");
    for(const k of pax){ const w=l.who.find(w=>w.key===k); if(!wait&&(!w||(!w.seat&&!w.svc))) return bad("좌석 칸을 못 찾음");
      rows.push({b,person:names[k]||k,date:l.date,flight:l.flight,from:CITY[l.from]||l.from,to:CITY[l.to]||l.to,dep:l.dep,arr:l.arr,arrDate:plus(l.date,l.plus),cls:cabin(l),seat:wait?"":w.seat,status:wait?"waitlist":"ok"}); }
  }
  if(item.status==="대기 예약"&&!rows.some(r=>r.status==="waitlist")) return bad("대기 표시를 못 찾음");
  return {rows};
}

// ---- ③ 지난 기록과 비교(비공개 account.py, sync.py 와 같은 규칙) ----
const HOME=["인천","김포"];
function newCode(F,p){
  const out=HOME.includes(p.from), same=F.find(f=>f.date===p.date&&f.from===p.from&&f.to===p.to); if(same) return same.code;
  if(!out){ const L={}; F.forEach(f=>{ (L[f.code.slice(0,3)]=L[f.code.slice(0,3)]||{})[f.code.slice(4)]=f; });
    const c=Object.values(L).filter(l=>l["가"]&&!l["오"]&&l["가"].to===p.from&&l["가"].date<=p.date).map(l=>l["가"]); if(c.length) return c.reduce((a,b)=>b.date>a.date?b:a).code.slice(0,3)+"-오"; }
  return "W"+String(Math.max(0,...F.map(f=>+f.code.slice(1,3)))+1).padStart(2,"0")+"-"+(out?"가":"오");
}
function trips(F){
  const t=new Map();
  F.forEach(f=>{ const out=f.code.endsWith("가"), c=f.code.slice(0,3); if(!t.has(c)) t.set(c,{code:c,city:out?f.to:f.from,out:null,in:null}); const x=t.get(c), k=out?"out":"in", ok=(f.people||[]).some(p=>p.status!=="waitlist"); if(!x[k]||(ok&&!x["_"+k])){ x[k]=f.date; x["_"+k]=ok; } });
  return [...t.values()].map(({_out,_in,...x})=>x);
}
const cmp=(a,b)=>a<b?-1:a>b?1:0;
function compare(rows,listed,readAt,priv,today){
  const p=JSON.parse(JSON.stringify(priv)), F=p.flights, items=[], seen=new Set(), id=f=>F.indexOf(f);
  const add=(kind,f,who,what)=>items.push({f,x:{kind,who,date:f.date,flight:f.flight,what}});
  const tags=new Map(); let n=0; const tag=f=>{ if(!tags.has(f)) tags.set(f,n++); return tags.get(f); };
  rows.filter(r=>r.date>=today).sort((a,b)=>cmp(a.date,b.date)||cmp(a.dep,b.dep)).forEach(r=>{
    let f=F.find(f=>f.flight===r.flight&&f.date===r.date&&f.from===r.from); const who=r.person;
    if(!f){ f={date:r.date,flight:r.flight,from:r.from,to:r.to,dep:r.dep,arr:r.arr,arrDate:r.arrDate}; f.code=newCode(F,f); f.people=[]; F.push(f); }
    const ch={}; ["dep","arr","arrDate"].forEach(k=>{ if(r[k]&&r[k]!==f[k]) ch[k]=r[k]; });
    if(ch.dep&&f.dep) add("시각 변경",f,"",`${f.dep} → ${ch.dep} 출발`); Object.assign(f,ch);
    delete f.note; seen.add(tag(f)+"|"+who);
    let q=f.people.find(x=>x.name===who); const wait=r.status==="waitlist", seat=r.seat||"";
    if(!q){ q={name:who}; f.people.push(q); add(wait?"새 대기":"새 예약",f,who,seat?"좌석 "+seat:wait?"":"좌석 미지정"); }
    else if(q.status==="waitlist"&&!wait) add("대기 확정",f,who,seat?"좌석 "+seat:"좌석 미지정");
    else if(q.status!=="waitlist"&&wait) add("대기로 바뀜",f,who,"");
    else if(!wait){ if((q.seat||"")!==seat) add("좌석 변경",f,who,`${q.seat||"미지정"} → ${seat||"미지정"}`); if(q.cls!==r.cls) add("등급 변경",f,who,`${q.cls||"모름"} → ${r.cls}`); }
    delete q.status; delete q.seat; q.cls=r.cls; if(wait) q.status="waitlist"; else q.seat=seat;
  });
  const ask=[];
  F.forEach(f=>{ if(f.date<today) return; (f.people||[]).slice().forEach(q=>{ if(!seen.has(tag(f)+"|"+q.name)){ add("계정에서 없어짐",f,q.name,q.status==="waitlist"?"대기":""); f.people.splice(f.people.indexOf(q),1); } }); if(!f.people.length) f.note="대한항공 계정에 예약이 없어요"; });
  F.sort((a,b)=>cmp(a.date,b.date)||cmp(a.dep||"",b.dep||"")); p.trips=trips(F);
  F.forEach(f=>{ if(f.date>=today&&!f.people.length) ask.push({code:f.code.slice(0,3),date:f.date,flight:f.flight}); });
  const prev=priv.checked_at||null; p.checked_at=readAt; const d=new Date(readAt); p.checked=`대한항공 계정에서 ${d.getFullYear()}년 ${d.getMonth()+1}월 ${d.getDate()}일에 확인했어요`;
  p.compare={at:readAt,prev,count:listed,items:items.map(({f,x})=>({code:f.code.slice(0,3),...x})),ask};
  return p;
}

// ---- ④ 순서대로 진행 ----
const LOGIN="https://www.koreanair.com/login?hl=ko", LIST="https://www.koreanair.com/reservation/list?hl=ko";
class Stop extends Error{ constructor(m,x){ super(m); Object.assign(this,x||{}); } }
function bridge(app,now){
  const wait=new Map(); let n=0; const ev=[];
  root.__watch={cb:(i,v)=>{ const f=wait.get(i); if(f){ wait.delete(i); f(v); } }, ev:(k,v)=>ev.push({k,v})};
  return {app,ev,run:(cmd,arg)=>new Promise(ok=>{ const i=++n; wait.set(i,ok); app.run(i,`(${READER.toString()})(${JSON.stringify(cmd)},${JSON.stringify(arg===undefined?null:arg)})`); setTimeout(()=>{ if(wait.delete(i)) ok(null); },8000); })};
}
async function read(app,names,opt){
  const o={tick:700,login:15*60e3,page:45e3,...opt}, B=bridge(app), sl=ms=>new Promise(r=>setTimeout(r,ms));
  const check=()=>{ for(const e of B.ev.splice(0)){ if(e.k==="cancel") throw new Stop("멈췄어요.",{quiet:true}); if(e.k==="http") throw new Stop(`대한항공이 화면을 열어 주지 않았어요(번호 ${e.v}).`,{blocked:true}); if(e.k==="error") throw new Stop(`대한항공 화면을 열지 못했어요(${e.v}). 인터넷 연결을 봐 주세요.`); if(e.k==="action") acted=true; } };
  let acted=false, reading=false;
  const look=async()=>{ check(); const s=await B.run("state",{wide:reading}); check(); if(s&&s.deny) throw new Stop("대한항공이 접속을 막았어요.",{blocked:true}); return s; };
  const until=async(test,ms)=>{ let end=Date.now()+ms, key="", hits=0, told=false; for(;;){ const s=await look(); 
      if(s&&s.cpt){ if(!told){ told=true; app.cover(""); app.say("대한항공 보안 확인이 떴어요. 직접 확인해 주시면 이어서 읽을게요."); } end=Date.now()+Math.max(ms,180e3); await sl(o.tick); continue; }
      if(told){ told=false; app.say("예약을 읽고 있어요."); }
      if(s&&s.ready&&test(s)){ const k=[s.path,s.code,s.list,s.legs,s.size].join(); hits=k===key?hits+1:1; key=k; if(hits>=2) return s; } else { hits=0; key=""; }
      if(Date.now()>end) return null; await sl(o.tick); } };
  const login=async()=>{ app.cover(""); app.say("대한항공에 로그인해 주세요. 로그인하시면 예약을 바로 읽기 시작해요."); let ok=0, t0=Date.now(), asked=false, seen=false; acted=false;
    while(Date.now()-t0<o.login){ const s=await look(); if(s&&s.pw) seen=true;
      // 로그아웃 버튼이 보이거나, 비밀번호 칸이 있던 로그인 화면을 벗어나면 로그인된 것으로 본다(아니면 목록이 다시 로그인으로 보낸다)
      const left=seen&&s&&s.ready&&!/login|otp|verif|cert|password|sign/i.test(s.path);
      if(s&&!s.cpt&&!s.pw&&(s.out||left)){ if(++ok>=(s.out?2:4)) return; } else ok=0; if(acted) return;
      if(!asked&&s&&s.ready&&!s.pw&&!s.cpt&&Date.now()-t0>20e3){ asked=true; app.ask("로그인을 마치셨으면 오른쪽 버튼을 눌러 주세요.","로그인했어요"); } if(asked&&s&&s.pw){ asked=false; app.say("대한항공에 로그인해 주세요. 로그인하시면 예약을 바로 읽기 시작해요."); }
      await sl(o.tick); }
    throw new Stop("로그인을 기다리다 멈췄어요."); };
  app.open(); app.go(LOGIN); await sl(o.tick);
  let list=null, codes=[];
  for(let tries=0;tries<4&&!list;tries++){
    await login(); reading=true; app.cover("예약 목록을 열고 있어요."); app.say("예약을 읽고 있어요. 이 화면을 켜 두세요."); app.go(LIST); await sl(o.tick*2);
    const s=await until(s=>s.list>0||s.pw||s.none,o.page); if(!s) throw new Stop("예약 목록이 뜨지 않았어요.",{shape:await B.run("shape",{names})});
    if(s.pw){ reading=false; continue; } if(!s.list) throw new Stop("계정에 예약이 하나도 보이지 않아요."); list=await B.run("list");
  }
  if(!list) throw new Stop("로그인이 되지 않았어요.");
  if(!list.length||list.some(x=>!x.code)||new Set(list.map(x=>x.code)).size!==list.length) throw new Stop("예약 목록을 알아보지 못했어요.",{shape:await B.run("shape",{names})});
  const rows=[], fails=[]; let shape="";
  for(let i=0;i<list.length;i++){
    app.cover(`예약 ${i+1} / ${list.length} 읽는 중`); let r=null;
    for(let t=0;t<2&&!(r&&r.rows);t++){
      if(!await until(s=>s.list>0,t?o.page:o.page/2)){ app.go(LIST); if(!await until(s=>s.list>0,o.page)) throw new Stop("예약 목록으로 돌아가지 못했어요.",{done:i,listed:list.length,shape:await B.run("shape",{names})}); }
      if(!await B.run("open",list[i].code)){ r={why:"상세보기 버튼을 못 찾음"}; continue; }
      const s=await until(s=>s.code===list[i].code&&s.legs>0&&!s.list,o.page);
      if(!s) r={why:"상세 화면이 뜨지 않음"};
      else for(let k=0;k<8;k++){ r=rowsOf(i+1,list[i],await B.run("detail",{names}),names); if(r.rows) break; if(k===3) await B.run("expand"); await sl(o.tick); check(); }
      if(!(r&&r.rows)&&!shape) shape=(r?r.why+"\n":"")+(await B.run("shape",{names})||"");
      await B.run("back"); await sl(o.tick);
    }
    if(r&&r.rows) rows.push(...r.rows); else fails.push(r?r.why:"");
  }
  app.cover("다 읽었어요. 로그아웃하고 있어요."); await B.run("logout"); await sl(o.tick*3);
  if(fails.length) throw new Stop(`예약 ${list.length}건 가운데 ${list.length-fails.length}건만 읽었어요.`,{done:list.length-fails.length,listed:list.length,shape});
  const dup=rows.map(r=>[r.person,r.date,r.flight].join()); if(new Set(dup).size!==dup.length) throw new Stop("같은 사람의 같은 편이 두 번 보여서 멈췄어요.",{shape});
  return {listed:list.length,rows,read_at:new Date().toISOString()};
}
root.WatchCheck={read,compare,trips,newCode,rowsOf,READER};
})(typeof window!=="undefined"?window:globalThis);
