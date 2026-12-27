// 여행 스티커 지도 검색용 — 한국관광공사 국문 관광정보(전국 장소 목록)를 받아 couple/places.json 으로 줄여 둔다.
// 이름·시군구·좌표·종류만 남긴다. 받은 것이 지나치게 적으면 기존 파일을 지키고 실패로 끝낸다.
const fs = require('fs');
const KEY = process.env.DATA_GO_KEY, OUT = 'couple/places.json';
if (!KEY) { console.log('열쇠 없음'); process.exit(1); }
const key = KEY.includes('%') ? KEY : encodeURIComponent(KEY);
const U = 'https://apis.data.go.kr/B551011/KorService2/areaBasedList2';
const KIND = { 12: 0, 14: 1, 15: 2, 28: 3, 32: 4, 38: 5, 39: 6 }; // 관광지 문화시설 행사 레포츠 숙박 쇼핑 음식점 (여행코스 25는 뺀다)
const hide = s => String(s).split(KEY).join('***').split(key).join('***');
async function page(no) {
  const q = `${U}?serviceKey=${key}&MobileOS=ETC&MobileApp=couplemap&_type=json&numOfRows=1000&arrange=A&pageNo=${no}`;
  for (let t = 1; ; t++) {
    try {
      const r = await fetch(q, { signal: AbortSignal.timeout(60000) }), x = await r.text();
      let j; try { j = JSON.parse(x); } catch { throw Error(`응답 ${r.status}: ${hide(x).slice(0, 200)}`); }
      const h = j.response && j.response.header;
      if (!h || h.resultCode !== '0000') throw Error(`응답 ${r.status}: ${hide(x).slice(0, 200)}`);
      return j.response.body;
    } catch (e) { if (t >= 3) throw Error(hide(e.message)); await new Promise(r => setTimeout(r, 3000 * t)); }
  }
}
(async () => {
  const L = [], seen = new Set(), regs = [], ri = new Map(); let total = 1;
  for (let p = 1; (p - 1) * 1000 < total; p++) {
    const b = await page(p); total = +b.totalCount;
    for (const o of [].concat((b.items && b.items.item) || [])) {
      const k = KIND[o.contenttypeid], a = +(+o.mapy).toFixed(5), g = +(+o.mapx).toFixed(5), n = String(o.title || '').replace(/\s+/g, ' ').trim();
      if (k === undefined || !n || !(a > 32.5 && a < 39 && g > 124 && g < 132.5)) continue;
      const r = String(o.addr1 || '').split(/\s+/).slice(0, 2).join(' '), id = n + '|' + a + '|' + g;
      if (seen.has(id)) continue; seen.add(id);
      if (!ri.has(r)) { ri.set(r, regs.length); regs.push(r); }
      L.push([n, ri.get(r), k, a, g]);
    }
  }
  console.log('전체', total, '남긴 것', L.length, '종류별', JSON.stringify(L.reduce((m, x) => (m[x[2]] = (m[x[2]] || 0) + 1, m), {})));
  let old = 0; try { old = JSON.parse(fs.readFileSync(OUT)).p.length; } catch {}
  if (L.length < 5000 || L.length < old * 0.8) throw Error(`받은 것이 너무 적음 ${L.length} (전에는 ${old})`);
  L.sort((x, y) => x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : x[3] - y[3] || x[4] - y[4]);
  fs.writeFileSync(OUT, JSON.stringify({ src: '한국관광공사 국문 관광정보', r: regs, p: L }));
  console.log('크기', fs.statSync(OUT).size);
})().catch(e => { console.error(e.message); process.exit(1); });
