#!/usr/bin/env python3
"""새 책 봇: 국립중앙도서관 ISBN 서지정보에서 한국에서 나온 종이책을 받아 new/ 에 쌓는다.

하는 일은 이것 하나다. 날마다 최근 두 달을, 월요일에는 최근 13개월을 다시 받고,
비어 있는 옛 달(START부터)을 차례로 채운다. 인공지능은 쓰지 않는다.
인증키는 GitHub Secrets의 NLK_KEY에서만 읽고, 주소나 기록에 남기지 않는다.
"""
import bisect, calendar, datetime as dt, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request

BASE = os.environ.get('NLK_BASE', 'https://www.nl.go.kr/seoji/SearchApi.do')
KEY = os.environ.get('NLK_KEY', '').strip()
OUT = sys.argv[1] if len(sys.argv) > 1 else 'new'
START = os.environ.get('NLK_START', '2021-01')
BUDGET = float(os.environ.get('NLK_MINUTES', '40')) * 60
PAUSE = float(os.environ.get('NLK_PAUSE', '1'))
SHARD = int(os.environ.get('NLK_SHARD', '700000'))
ISBNS = int(os.environ.get('NLK_ISBNS', '25000'))
KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
TODAY = NOW.date()
T0 = time.monotonic()


class Stop(Exception):
    """code: key(인증키 문제) net(연결 문제) data(자료가 이상함)"""
    def __init__(self, code, why):
        super().__init__(why)
        self.code = code


# ---- 받아 오기
def scrub(s):
    s = str(s)
    for k in {KEY, urllib.parse.quote_plus(KEY), urllib.parse.quote(KEY)} - {''}:
        s = s.replace(k, '***')
    return s[:300]


def call(**q):
    q = {'cert_key': KEY, 'result_style': 'json', **q}
    url = BASE + '?' + urllib.parse.urlencode(q)
    why = ''
    for n in range(4):
        if n:
            time.sleep(PAUSE * 4 ** n)
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': 'new-book-bot/1.0', 'Accept': 'application/json'})
            with urllib.request.urlopen(rq, timeout=60) as r:
                body = r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            why = f'HTTP {e.code}'
            if e.code in (401, 403):
                break
            continue
        except Exception as e:
            why = type(e).__name__ + ' ' + scrub(getattr(e, 'reason', ''))
            continue
        try:
            j = json.loads(body, strict=False)
        except ValueError:
            why = '응답이 JSON이 아님: ' + scrub(re.sub(r'\s+', ' ', body))
            continue
        if isinstance(j, dict) and isinstance(j.get('docs'), list):
            return j
        why = scrub(json.dumps(j, ensure_ascii=False))
        m = re.search(r'"0(1[0-3])"', why)
        if m and m[1] in ('10', '11'):
            raise Stop('key', why)
        if m and m[1] == '13':
            raise Stop('size', why)
    raise Stop('net', why)


def fetch(a, b):
    """발행일이 a부터 b까지인 종이책을 모두 받는다"""
    size = 1000
    while True:
        rows, seen, page, total = {}, 0, 1, None
        try:
            while total is None or (page - 1) * size < total:
                j = call(page_no=page, page_size=size, ebook_yn='N', start_publish_date=f'{a:%Y%m%d}',
                         end_publish_date=f'{b:%Y%m%d}', sort='INPUT_DATE', order_by='ASC')
                total = int(str(j.get('TOTAL_COUNT') or 0).replace(',', '') or 0)
                seen += len(j['docs'])
                for d in j['docs']:
                    r = row(d)
                    if r:
                        rows[r[3]] = r
                if not j['docs']:
                    break
                page += 1
                time.sleep(PAUSE)
        except Stop as e:
            if e.code != 'size' or size <= 100:
                raise Stop('net' if e.code == 'size' else e.code, str(e))
            size //= 2
            continue
        if seen < (total or 0) * .98:
            raise Stop('data', f'{a}~{b}: {total}건 가운데 {seen}건만 받음')
        return rows


# ---- 한 권 다듬기: 제목, 저자, 출판사 표기는 도서관이 적은 그대로 두고 빈칸만 하나로 줄인다
one = lambda v: re.sub(r'\s+', ' ', str(v or '')).strip()
cut = lambda s, n: s if len(s) <= n else s[:n - 1] + '…'


def isbn_ok(i):
    return bool(re.fullmatch(r'97[89]\d{10}', i)) and sum(int(c) * (3 if k % 2 else 1) for k, c in enumerate(i)) % 10 == 0


def day(v):
    s = re.sub(r'\D', '', str(v or ''))[:8]
    try:
        d = dt.datetime.strptime(s, '%Y%m%d').date()
    except ValueError:
        return ''
    return s if d.year > 1900 else ''


def row(d):
    i = re.sub(r'\D', '', str(d.get('EA_ISBN') or ''))
    t, vol = cut(one(d.get('TITLE')), 100), one(d.get('VOL'))
    when = day(d.get('REAL_PUBLISH_DATE')) or day(d.get('PUBLISH_PREDATE'))
    if not isbn_ok(i) or not when or when > f'{TODAY:%Y%m%d}' or d.get('EBOOK_YN') == 'Y' or '오디오' in str(d.get('FORM') or ''):
        return None
    if re.fullmatch(r'\d{1,3}', vol) and not re.search(r'(?<!\d)0*' + vol + r'(?!\d)', t):
        t += ' ' + vol
    return [t, cut(one(d.get('AUTHOR')), 70), cut(one(d.get('PUBLISHER')), 30), i, when] if tkey(t) else None


_K = re.compile('[^0-9a-z\uac00-\ud7a3\u3131-\u318e\u4e00-\u9fff]')
_L = re.compile(r'^\s*[(（\[][^)）\]]*[)）\]]\s*')
key = lambda s: _K.sub('', s.lower())
tkey = lambda s: key(_L.sub('', s)) or key(s)


# ---- 저장: 제목순 조각 t*.json, ISBN순 조각 i*.json. 경계를 그대로 두어 날마다 바뀌는 양을 줄인다
def load():
    try:
        ix = json.load(open(f'{OUT}/index.json', encoding='utf-8'))
    except FileNotFoundError:
        return {'n': 0, 't': [], 'tf': [], 'i': [], 'if': []}, {}
    books = {}
    for f in ix['tf']:
        for r in json.load(open(f'{OUT}/t{f}.json', encoding='utf-8')):
            books[r[3]] = r
    if len(books) != ix['n']:
        raise Stop('data', f"저장된 책이 {ix['n']}권이어야 하는데 {len(books)}권")
    return ix, books


def pack(items, starts, names, size, most):
    """items: (열쇠, 크기, 내용) 차례. 옛 경계로 나누고 너무 커진 조각만 둘로 쪼갠다"""
    starts, names = list(starts), list(names)
    if not items:
        return [], [], []
    if not starts:
        starts, names = [items[0][0]], [0]
    if items[0][0] < starts[0]:
        starts[0] = items[0][0]
    part = [[] for _ in starts]
    for x in items:
        part[bisect.bisect_right(starts, x[0]) - 1].append(x)
    out, new = [], max(names) + 1
    for name, p in zip(names, part):
        total = sum(x[1] for x in p)
        if not p:
            continue
        if total <= most:
            out.append((p[0][0], name, p))
            continue
        cur, sz, first = [], 0, True
        for k, x in enumerate(p):
            if sz >= size and x[0] != p[k - 1][0]:
                out.append((cur[0][0], name if first else new, cur))
                new, first, cur, sz = new + (not first), False, [], 0
            cur.append(x)
            sz += x[1]
        out.append((cur[0][0], name if first else new, cur))
        new += not first
    return [x[0] for x in out], [x[1] for x in out], [x[2] for x in out]


def write(p, t):
    if os.path.exists(p) and open(p, encoding='utf-8').read() == t:
        return
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        f.write(t)
    os.replace(p + '.tmp', p)


J = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))


def save(ix, books):
    os.makedirs(OUT, exist_ok=True)
    T = sorted((tkey(r[0]), r[0], r[3]) for r in books.values())
    items = [(k, len(''.join(books[i]).encode()) + 16, J(books[i]), i) for k, _, i in T]
    ts, tn, tp = pack(items, ix['t'], ix['tf'], SHARD // 2, SHARD)
    pos = sorted((x[3], n) for n, p in zip(tn, tp) for x in p)
    is_, in_, ip = pack([(i, 1, J([i, n])) for i, n in pos], ix['i'], ix['if'], ISBNS // 2, ISBNS)
    for c, names, parts in (('t', tn, tp), ('i', in_, ip)):
        for n, p in zip(names, parts):
            write(f'{OUT}/{c}{n}.json', '[\n' + ',\n'.join(x[2] for x in p) + '\n]\n')
    keep = {f't{n}.json' for n in tn} | {f'i{n}.json' for n in in_}
    for f in os.listdir(OUT):
        if re.fullmatch(r'[ti]\d+\.json', f) and f not in keep:
            os.remove(f'{OUT}/{f}')
    write(f'{OUT}/index.json', J({'n': len(books), 'v': f'{NOW:%Y%m%d%H%M}', 't': ts, 'tf': tn, 'i': is_, 'if': in_}) + '\n')


# ---- 한 번 일하기
def months():
    y, m = map(int, START.split('-'))
    while dt.date(y, m, 1) <= TODAY:
        yield f'{y}-{m:02}'
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)


def span(m):
    y, k = map(int, m.split('-'))
    return dt.date(y, k, 1), min(TODAY, dt.date(y, k, calendar.monthrange(y, k)[1]))


def main():
    try:
        st = json.load(open(f'{OUT}/status.json', encoding='utf-8'))
    except FileNotFoundError:
        st = {'done': [], 'recent': [], 'runs': []}
    done, added, touched, err, ix = set(st['done']), [], False, None, None
    try:
        ix, books = load()
        if not KEY:
            try:
                call(page_no=1, page_size=1)
                raise Stop('wait', '인증키가 아직 없음')
            except Stop as e:
                print('키 없이 연결 확인:', e.code, e)
                raise Stop('wait' if e.code in ('key', 'wait') else e.code, str(e))
        allm = list(months())
        near = [m for m in allm if span(m)[1] >= TODAY - dt.timedelta(days=62)]
        if NOW.weekday() == 0:
            near = allm[-13:]
        todo = near[::-1] + [m for m in allm[::-1] if m not in done and m not in near]
        for m in todo:
            if time.monotonic() - T0 > BUDGET:
                print('오늘 몫을 마침. 남은 달은 다음에 이어서 받음')
                break
            got = fetch(*span(m))
            if not got and span(m)[1] < TODAY - dt.timedelta(days=5):
                raise Stop('data', f'{m}: 받은 책이 없음')
            fresh = [r for i, r in got.items() if i not in books]
            books.update(got)
            touched = touched or bool(got)
            added += fresh
            done.add(m)
            print(f'{m}: {len(got)}권 받음, 새 책 {len(fresh)}권', flush=True)
    except Stop as e:
        err = e
        print('멈춤:', e.code, e)
    if touched:
        save(ix, books)
        st['n'] = len(books)
        ok = [m for m in months()][::-1]
        st['from'] = next((ok[k - 1] for k, m in enumerate(ok) if m not in done and k), ok[-1] if ok[0] in done else '')
        st['last'] = max(r[4] for r in books.values())
        # 새로 찾은 책 가운데 가장 최근에 나온 것부터 보여 준다
        top = sorted(added, key=lambda r: r[4], reverse=True)[:20]
        have = {r[3] for r in top}
        st['recent'] = (top + [r for r in st['recent'] if r[3] not in have])[:20]
    now = NOW.isoformat(timespec='minutes')
    st.update(at=now, state=err.code if err else 'ok', why=str(err)[:200] if err else '', done=sorted(done))
    if not err:
        st['good'] = now
    st['runs'] = ([{'at': now, 'new': len(added), 'state': st['state']}] + st['runs'])[:14]
    os.makedirs(OUT, exist_ok=True)
    write(f'{OUT}/status.json', json.dumps(st, ensure_ascii=False, indent=1) + '\n')
    if not ix or not os.path.exists(f'{OUT}/index.json'):
        if err is None or err.code == 'wait' or not os.path.exists(f'{OUT}/index.json'):
            write(f'{OUT}/index.json', J({'n': 0, 'v': '0', 't': [], 'tf': [], 'i': [], 'if': []}) + '\n')
    print(f"상태 {st['state']}, 새 책 {len(added)}권, 모두 {st.get('n', 0)}권")
    return 0 if not err or err.code == 'wait' else 1


if __name__ == '__main__':
    sys.exit(main())
