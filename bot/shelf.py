#!/usr/bin/env python3
"""서재 봇: '서재 공개' 이슈로 들어온 서재를 shelves/ 에 담거나 내린다.

shelf.py apply  이슈를 읽어 파일을 고치고 결과 문구를 result.json 에 적는다
shelf.py reply  결과를 이슈에 답하고, 본문의 서재 내용을 지운 뒤 닫는다
이슈 글은 누가 썼는지 모르는 자료로 다룬다. 정해진 모양만 받고 셸에 넘기지 않는다.
"""
import base64, json, os, re, sys, urllib.request, zlib

# 이 저장소의 주인과 함께 관리하는 계정만 올릴 수 있다. 누구나 올리게 하려면 True
OPEN = False
OUT, RESULT = 'shelves', os.environ.get('RESULT', '/tmp/shelf-result.json')


class No(Exception):
    pass


def unpack(s):
    try:
        z = zlib.decompressobj(31)
        raw = z.decompress(base64.urlsafe_b64decode(s + '=' * (-len(s) % 4)), 8_000_000)
        if not z.eof:
            raise ValueError
        v = json.loads(raw)
        ok = isinstance(v, dict) and re.fullmatch(r's[a-z0-9]{6,40}', str(v.get('i'))) and isinstance(v.get('b'), list) \
            and len(v['b']) <= 5000 and isinstance(v.get('n'), str) and isinstance(v.get('u'), int) and not isinstance(v['u'], bool)
        if not ok:
            raise ValueError
        return v
    except Exception:
        raise No('서재 내용이 잘렸거나 맞지 않아요. 앱에서 다시 올려 주세요.')


def apply(ev):
    it = ev['issue']
    body, who = it.get('body') or '', it['user']['id']
    if not OPEN and it.get('author_association') not in ('OWNER', 'MEMBER', 'COLLABORATOR'):
        raise No('지금은 이 저장소를 관리하는 계정만 서재를 올릴 수 있어요.')
    try:
        L = json.load(open(f'{OUT}/index.json', encoding='utf-8'))
    except FileNotFoundError:
        L = []
    on = re.search(r'gyoyang-shelf:([A-Za-z0-9_-]+)', body)
    off = re.search(r'gyoyang-shelf-off:(s[a-z0-9]{6,40})\b', body)
    if on:
        v = unpack(on[1])
        i = v['i']
    elif off:
        i = off[1]
    else:
        raise No('서재 내용을 찾지 못했어요. 앱에서 다시 올려 주세요.')
    old = next((x for x in L if x['id'] == i), None)
    if old and old['by'] != who:
        raise No('다른 계정이 올린 서재라서 바꿀 수 없어요.')
    if off and not on:
        if not old:
            raise No('광장에 없는 서재예요.')
        L.remove(old)
        os.remove(f'{OUT}/{i}.txt')
        msg = '광장에서 서재를 내렸어요. 1~2분 뒤 사라져요.'
    else:
        if old:
            L.remove(old)
        if len(L) >= 100:
            raise No('광장에 서재가 꽉 찼어요.')
        os.makedirs(OUT, exist_ok=True)
        open(f'{OUT}/{i}.txt', 'w').write(on[1] + '\n')
        L.append({'id': i, 'u': max(v['u'], old['u'] + 1 if old else 0), 'by': who})
        msg = '광장에 서재를 올렸어요. 1~2분 뒤 모든 기기의 광장에서 보여요.'
    json.dump(sorted(L, key=lambda x: x['id']), open(f'{OUT}/index.json', 'w'), indent=1)
    return msg


def api(method, path, data):
    rq = urllib.request.Request(os.environ.get('GITHUB_API_URL', 'https://api.github.com') + path, json.dumps(data).encode(), method=method, headers={
        'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'], 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'})
    urllib.request.urlopen(rq, timeout=30).read()


def main():
    ev = json.load(open(os.environ['GITHUB_EVENT_PATH'], encoding='utf-8'))
    if sys.argv[1] == 'apply':
        try:
            r = {'ok': True, 'msg': apply(ev)}
        except No as e:
            r = {'ok': False, 'msg': str(e)}
        json.dump(r, open(RESULT, 'w'))
        print(r)
        return
    r = json.load(open(RESULT))
    p = f"/repos/{os.environ['GITHUB_REPOSITORY']}/issues/{ev['issue']['number']}"
    api('POST', p + '/comments', {'body': r['msg']})
    api('PATCH', p, {'body': '서재 봇이 처리했어요.', 'state': 'closed', 'state_reason': 'completed' if r['ok'] else 'not_planned'})


if __name__ == '__main__':
    main()
