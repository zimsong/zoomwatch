// 대한항공 '보너스 좌석 조회' 화면에서, 브라우저가 받은 좌석 응답을 그대로 모아 두는 스크립트.
// 화면을 조작하지 않고(조회는 사람이 누르듯 화면에서 누른다) 받은 응답만 읽는다.
// 쓰는 법: 조회 화면이 열린 뒤 이 파일 전체를 한 번 실행 → 화면에서 조회·'다음 달' →
//         __zw.status() 로 받은 달을 확인 → __zw.part('ICN', 0), __zw.part('ICN', 1) … 로 꺼낸다.
//         (도구 출력이 1,000자에서 잘리므로 850자 이하 조각으로 나눠 준다. 0번 조각에 조각 수가 있다.)
(() => {
  const fresh = !window.__zw;
  const zw = window.__zw || (window.__zw = { items: [] });
  if (fresh) {
  const KEY = 'bonusSeatView/bonusSeatView';
  const add = (reqText, status, text) => {
    const it = { status };
    try { it.req = JSON.parse(reqText || '{}'); } catch (e) { it.req = {}; }
    try { it.body = JSON.parse(text); } catch (e) { it.body = null; }
    zw.items.push(it);
  };
  const XO = XMLHttpRequest.prototype.open;
  const XS = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, u) {
    this.__zwUrl = String(u);
    return XO.apply(this, arguments);
  };
  XMLHttpRequest.prototype.send = function (b) {
    if ((this.__zwUrl || '').includes(KEY)) {
      this.addEventListener('load', () => {
        let t = '';
        try { t = typeof this.response === 'string' ? this.response : JSON.stringify(this.response); } catch (e) {}
        add(typeof b === 'string' ? b : '', this.status, t);
      });
    }
    return XS.apply(this, arguments);
  };
  const F = window.fetch;
  window.fetch = function (input, init) {
    const p = F.apply(this, arguments);
    try {
      const u = typeof input === 'string' ? input : input.url;
      if (String(u).includes(KEY)) {
        p.then((r) => r.clone().text().then((t) => add(init && typeof init.body === 'string' ? init.body : '', r.status, t))).catch(() => {});
      }
    } catch (e) {}
    return p;
  };
  }

  // 좌석 등급 → 비트. 한 항공편의 하루치를 글자 하나로 줄인다.
  const BIT = { E: 1, P: 2, U: 4, R: 8, G: 16, F: 32 };
  const ABC = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_';
  const hash = (s) => { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0; return h; };
  const ymd = (d) => d.getFullYear() + String(d.getMonth() + 1).padStart(2, '0') + String(d.getDate()).padStart(2, '0');
  const toDate = (s) => new Date(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8));

  zw.status = () => zw.items.map((i) => (i.req.departureAirport || '?') + (i.req.departureDate || '') + ':' + i.status + ':' + ((i.body && i.body.flightList) || []).length);

  // 출발 공항(dep)의 응답을 모아 작게 줄인다.
  //  flights: 항공편 번호(정렬). times: 항공편별 출발 시각이 바뀌는 날짜 목록.
  //  seg: {"그 달 첫 날짜(YYYYMMDD)": "하루에 항공편 수만큼의 글자, 날짜순으로 이어 붙임"}
  //       글자 = 좌석 등급 비트(E1 P2 U4 R8 G16 F32)를 ABC 에서 찾은 것, '.' = 그날 그 항공편 없음
  zw.encode = (dep) => {
    const days = {};
    let arr = '';
    for (const it of zw.items) {
      if (it.status !== 200 || !it.body || it.req.departureAirport !== dep) continue;
      arr = it.req.arrivalAirport || arr;
      for (const d of it.body.flightList || []) {
        const m = days[d.departureDate] || (days[d.departureDate] = {});
        for (const f of d.flightDetailList || []) {
          const x = m[f.flightNumber] || (m[f.flightNumber] = { mask: 0, time: f.departureTime });
          if (f.availableSeat) x.mask |= BIT[f.frontBookingClass] || 0;
        }
      }
    }
    const dates = Object.keys(days).sort();
    const flights = [...new Set(dates.flatMap((d) => Object.keys(days[d])))].sort();
    const times = {};
    for (const f of flights) {
      times[f] = [];
      let last = null;
      for (const d of dates) {
        const x = days[d][f];
        if (x && x.time !== last) { times[f].push([d, x.time]); last = x.time; }
      }
    }
    const seg = {};
    const byMonth = {};
    for (const d of dates) (byMonth[d.slice(0, 6)] || (byMonth[d.slice(0, 6)] = [])).push(d);
    for (const mk of Object.keys(byMonth).sort()) {
      const first = byMonth[mk][0], lastD = byMonth[mk][byMonth[mk].length - 1];
      let s = '';
      for (let t = toDate(first); ymd(t) <= lastD; t.setDate(t.getDate() + 1)) {
        const m = days[ymd(t)];
        s += flights.map((f) => (m && m[f] ? ABC[m[f].mask] : '.')).join('');
      }
      seg[first] = s;
    }
    const keys = Object.keys(seg).sort();
    const sum = hash(dep + arr + flights.join(',') + JSON.stringify(times) + keys.map((k) => k + seg[k]).join(''));
    return { dep, arr, flights, times, n: dates.length, seg, hash: sum };
  };

  // 850자 이하 조각들로 나눈다. 0번 = 머리(조각 수 포함), 1번부터 = seg 조각.
  zw.parts = (dep) => {
    const e = zw.encode(dep);
    const chunks = [];
    let cur = {}, len = 0;
    for (const k of Object.keys(e.seg).sort()) {
      const add = k.length + e.seg[k].length + 6;
      if (len && len + add > 800) { chunks.push(cur); cur = {}; len = 0; }
      cur[k] = e.seg[k]; len += add;
    }
    if (len) chunks.push(cur);
    const head = { dep: e.dep, arr: e.arr, flights: e.flights, times: e.times, n: e.n, hash: e.hash, parts: chunks.length };
    return [JSON.stringify(head), ...chunks.map((c) => JSON.stringify({ dep: e.dep, seg: c }))];
  };
  zw.part = (dep, i) => zw.parts(dep)[i];
  return (fresh ? 'installed' : 'ready') + ': ' + zw.items.length;
})()
