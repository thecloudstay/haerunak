# 여행 스티커 지도 검색용 전국 장소 목록 → couple/places.json
# ① 오픈스트리트맵(오픈 데이터베이스 라이선스) ② 한국관광공사 국문 관광정보(열쇠에 활용신청이 되어 있을 때만)
# 이름·시군구·종류·좌표만 남긴다. 갑자기 줄면 기존 파일을 지키고 실패로 끝낸다.
import collections, json, math, os, re, subprocess, sys, time, urllib.parse, urllib.request
from shapely import STRtree
from shapely.geometry import Point, shape
OUT = 'couple/places.json'
SEE, EAT, PLAY, STAY, AREA, SHOP = range(6)
SIDO = {'11': '서울', '21': '부산', '22': '대구', '23': '인천', '24': '광주', '25': '대전', '26': '울산', '29': '세종', '31': '경기', '32': '강원', '33': '충북', '34': '충남', '35': '전북', '36': '전남', '37': '경북', '38': '경남', '39': '제주'}

def kind(t):
    g = t.get
    if g('tourism') in ('hotel', 'motel', 'guest_house', 'hostel', 'chalet', 'apartment', 'camp_site', 'caravan_site', 'alpine_hut', 'wilderness_hut'): return STAY
    if g('tourism') in ('theme_park', 'zoo', 'aquarium') or g('leisure') in ('water_park', 'marina', 'ice_rink', 'miniature_golf', 'amusement_arcade') or g('amenity') in ('theatre', 'cinema', 'public_bath') or g('aerialway') == 'station' or g('landuse') == 'winter_sports': return PLAY
    if g('tourism') in ('attraction', 'museum', 'gallery', 'viewpoint', 'artwork', 'picnic_site', 'yes') or g('historic') or g('natural') in ('beach', 'peak', 'cave_entrance', 'waterfall', 'cape', 'bay', 'arch', 'spring', 'hot_spring') or g('waterway') == 'waterfall' or g('leisure') in ('park', 'garden', 'nature_reserve') or g('boundary') == 'national_park' or g('man_made') in ('lighthouse', 'observatory') or g('place') in ('island', 'islet'): return SEE
    if g('amenity') == 'place_of_worship' and (g('religion') == 'buddhist' or g('wikidata')): return SEE
    if g('amenity') in ('restaurant', 'cafe', 'bar', 'pub', 'ice_cream', 'food_court') or g('shop') in ('bakery', 'pastry', 'confectionery', 'coffee'): return EAT
    if g('amenity') == 'marketplace' or g('shop') in ('mall', 'department_store'): return SHOP
    if g('railway') in ('station', 'halt') or g('amenity') in ('ferry_terminal', 'bus_station') or g('aeroway') == 'aerodrome' or g('place') in ('town', 'village', 'suburb', 'quarter', 'neighbourhood', 'hamlet', 'locality'): return AREA
    return None

def osm():
    subprocess.run(['curl', '-fsSL', '--retry', '3', '-o', '/tmp/k.pbf', 'https://download.geofabrik.de/asia/south-korea-latest.osm.pbf'], check=True)
    keys = ['tourism', 'historic', 'natural', 'waterway=waterfall', 'leisure', 'boundary=national_park', 'man_made', 'place', 'amenity', 'shop', 'railway=station,halt', 'aeroway=aerodrome', 'aerialway=station', 'landuse=winter_sports']
    subprocess.run(['osmium', 'tags-filter', '-O', '-o', '/tmp/f.pbf', '/tmp/k.pbf'] + ['nwr/' + k for k in keys], check=True)
    subprocess.run(['osmium', 'export', '-O', '-f', 'geojsonseq', '-x', 'print_record_separator=false', '-o', '/tmp/f.seq', '/tmp/f.pbf'], check=True)
    for line in open('/tmp/f.seq', encoding='utf-8'):
        o = json.loads(line); t = o['properties']; n = t.get('name:ko') or t.get('name')
        if not n or not re.search('[가-힣A-Za-z]', n): continue
        k = kind(t)
        if k is None: continue
        try: c = shape(o['geometry']).representative_point()
        except Exception: continue
        yield n, k, c.y, c.x, int('wikidata' in t or 'wikipedia' in t), next((t[x] for x in ('alt_name:ko', 'alt_name', 'old_name:ko', 'official_name:ko', 'official_name') if re.search('[가-힣]', t.get(x, '')) and t[x] != n), '')

def tour():
    key = os.environ.get('DATA_GO_KEY', '')
    if not key: print('관광공사: 열쇠 없음'); return
    q = key if '%' in key else urllib.parse.quote(key, safe=''); total, p = 1, 1
    K = {'12': SEE, '14': SEE, '15': PLAY, '28': PLAY, '32': STAY, '38': SHOP, '39': EAT}
    while (p - 1) * 1000 < total:
        u = f'https://apis.data.go.kr/B551011/KorService2/areaBasedList2?serviceKey={q}&MobileOS=ETC&MobileApp=couplemap&_type=json&numOfRows=1000&arrange=A&pageNo={p}'
        for t in range(3):
            try:
                x = urllib.request.urlopen(u, timeout=60).read().decode(); b = json.loads(x)['response']['body']; break
            except urllib.error.HTTPError as e:
                m = e.read().decode('utf-8', 'replace')
                if 'NOT_REGISTERED' in m or e.code == 403: print('관광공사: 아직 활용신청이 안 된 열쇠라 건너뜀'); return
            except Exception as e: pass
            time.sleep(4 * (t + 1))
        else: raise SystemExit(f'관광공사: {p}쪽을 받지 못함')
        total = int(b['totalCount'])
        for o in (b['items'] or {}).get('item', []):
            k = K.get(str(o['contenttypeid']))
            if k is not None and o.get('mapy') and o.get('mapx'): yield o['title'], k, float(o['mapy']), float(o['mapx']), 1, ''
        p += 1

F = json.load(open('/tmp/regions.geojson')); G = [shape(f['geometry']) for f in F['features']]; tree = STRtree(G)
NM = []
for f in F['features']:
    n = f['properties']['name']; m = re.match(r'(.+시)(.+구)$', n); s = '대구' if n == '군위군' else SIDO[f['properties']['code'][:2]]
    NM.append(s if n == '세종시' else s + ' ' + (m[1] + ' ' + m[2] if m else n))
def region(a, b):
    p = Point(b, a); i = tree.query(p, predicate='within')
    if len(i): return NM[i[0]]
    j = tree.nearest(p); return NM[j] if G[j].distance(p) < .3 else ''
norm = lambda n: re.sub(r'[\s()\[\]·,.\-]', '', n).lower()
L, by, src = [], collections.defaultdict(list), collections.Counter()
for name, it in (('관광공사', tour()), ('오픈스트리트맵', osm())):
    for n, k, a, b, fame, alt in it:
        n = re.sub(r'\s+', ' ', n).strip()[:40]
        if not (32.5 < a < 39 and 124 < b < 132.5): continue
        w = norm(n); near = .004 if k in (EAT, STAY, SHOP) else .02
        if not w or any(abs(a - x) < near and abs(b - y) < near for x, y in by[w]): continue
        r = region(a, b)
        if not r: continue
        by[w].append((a, b)); L.append((n, r, k, round(a, 5), round(b, 5), fame, alt[:40])); src[name] += 1
print('출처별', dict(src), '종류별', dict(collections.Counter(x[2] for x in L)), '합계', len(L))
try: old = len(json.load(open(OUT))['p'])
except Exception: old = 0
if len(L) < 10000 or len(L) < old * .8: sys.exit(f'받은 것이 너무 적음 {len(L)} (전에는 {old})')
regs = sorted({x[1] for x in L}); ix = {r: i for i, r in enumerate(regs)}; L.sort()
json.dump({'src': ['© OpenStreetMap 기여자 (ODbL 1.0)'] + (['한국관광공사 국문 관광정보'] if src['관광공사'] else []), 'r': regs, 'p': [[n, ix[r], k, a, b] + ([w, e] if e else [w] if w else []) for n, r, k, a, b, w, e in L]}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('크기', os.path.getsize(OUT))
