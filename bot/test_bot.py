# 가짜 도서관 서버로 봇을 시험한다: python3 test_bot.py
import http.server,threading,json,random,subprocess,os,sys,tempfile,datetime as dt,urllib.parse,shutil,re,hashlib
random.seed(3);here=os.path.dirname(os.path.abspath(__file__));today=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=9)).date()
def isbn(n):
    b=f'97911{n:07}';return b+str((10-sum(int(c)*(3 if k%2 else 1) for k,c in enumerate(b))%10)%10)
W=['별','바다','수학','고양이','역사','밤','길','Data','(개정판) 나무','시간']
D=[]
for n in range(6000):
    d=today-dt.timedelta(days=random.randrange(-40,300));D.append(dict(EA_ISBN=isbn(n),TITLE=' '.join(random.choices(W,k=3))+f' {n}',VOL=random.choice(['','2']),AUTHOR='지은이:  김가나',PUBLISHER='출판사',PUBLISH_PREDATE=f'{d:%Y%m%d}',EBOOK_YN='N',FORM='종이책'))
D[0]['EA_ISBN']='';D[1]['EA_ISBN']='9791100000000';D[2]['TITLE']='줄\n바꿈  제목'
mode={'m':'ok','max':500};calls=[]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        q=dict(urllib.parse.parse_qsl(urllib.parse.urlparse(s.path).query));calls.append(q);c=200
        if mode['m']=='down':c,o=503,{}
        elif not q.get('cert_key'):o={'RESULT':'ERROR','ERR_CODE':'010','ERR_MESSAGE':'no key'}
        elif q['cert_key']!='good+key':o={'RESULT':'ERROR','ERR_CODE':'011','ERR_MESSAGE':'bad '+q['cert_key']}
        elif int(q['page_size'])>mode['max']:o={'ERR_CODE':'013'}
        else:
            L=[d for d in D if q['start_publish_date']<=d['PUBLISH_PREDATE']<=q['end_publish_date']];z=int(q['page_size']);p=int(q['page_no'])
            o={'PAGE_NO':q['page_no'],'TOTAL_COUNT':str(len(L)+(50 if mode['m']=='short' else 0)),'docs':L[(p-1)*z:p*z]}
        b=json.dumps(o,ensure_ascii=False).encode();s.send_response(c);s.end_headers();s.wfile.write(b)
sv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=sv.serve_forever,daemon=True).start()
T=tempfile.mkdtemp();O=T+'/new';st0=(today.replace(day=1)-dt.timedelta(days=200));fail=0
def ok(n,c,x=''):
    global fail;fail+=not c;print('PASS' if c else 'FAIL',n,x)
def run(key='good+key',**e):
    calls.clear();env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower()}
    r=subprocess.run([sys.executable,here+'/bot.py',O],capture_output=True,text=True,env={**env,'NLK_BASE':f'http://127.0.0.1:{sv.server_port}/x','NLK_KEY':key,'NLK_PAUSE':'0','NLK_SHARD':'30000','NLK_ISBNS':'800','NLK_START':f'{st0:%Y-%m}',**e});return r,json.load(open(O+'/status.json'))
def check():
    ix=json.load(open(O+'/index.json'));B={};
    for k,f in enumerate(ix['tf']):
        L=json.load(open(f'{O}/t{f}.json'))
        for r in L:B[r[3]]=(r,f)
    I={}
    for f in ix['if']:I.update(json.load(open(f'{O}/i{f}.json')))
    files={f for f in os.listdir(O) if re.match(r'[ti]\d',f)}
    return ix,B,len(B)==ix['n'] and I=={i:f for i,(r,f) in B.items()} and ix['t']==sorted(ix['t']) and ix['i']==sorted(ix['i']) and len(files)==len(ix['tf'])+len(ix['if'])
r,s=run('');ok('no key waits',r.returncode==0 and s['state']=='wait' and check()[0]['n']==0)
r,s=run('secret/bad');ok('bad key fails and hides key',r.returncode==1 and s['state']=='key' and 'secret/bad' not in r.stdout+r.stderr+json.dumps(s),r.stdout[-90:])
r,s=run();ix,B,c=check()
lo=f'{st0:%Y%m}01';want={d['EA_ISBN'] for d in D[2:] if lo<=d['PUBLISH_PREDATE']<=f'{today:%Y%m%d}'}
ok('all released books, none from the future',r.returncode==0 and set(B)==want,f'{len(B)}/{len(want)} {r.stderr[-300:]}');ok('shards agree',c,f"{len(ix['tf'])} {len(ix['if'])}")
ok('page size steps down',any(q['page_size']=='500' for q in calls));ok('title cleaned',D[2]['EA_ISBN'] not in B or B[D[2]['EA_ISBN']][0][0].startswith('줄 바꿈 제목'))
ok('status',s['state']=='ok' and s['n']==len(B) and len(s['recent'])==20 and s['from']==f'{st0:%Y-%m}' and s['last']<=f'{today:%Y%m%d}',s['from']+' '+s['last'])
h=lambda:{f:hashlib.md5(open(O+'/'+f,'rb').read()).hexdigest() for f in os.listdir(O) if re.match(r'[ti]\d',f)}
a=h()
D.append(dict(D[5],EA_ISBN=isbn(900001),TITLE='고양이 새 책',PUBLISH_PREDATE=f'{today:%Y%m%d}'))
r,s=run();b=h();ix,B,c=check();ch=[f for f in b if a.get(f)!=b[f]]
ok('second run adds one, touches few files',s['runs'][0]['new']==1 and c and len(ch)<=2,ch);ok('newest shown first',s['recent'][0][0].startswith('고양이 새 책'))
if today.weekday():ok('daily run is light',len({q['start_publish_date'] for q in calls})<=4)
for n in range(3000):D.append(dict(D[5],EA_ISBN=isbn(910000+n),TITLE=f'고양이 {n}',PUBLISH_PREDATE=f'{today:%Y%m%d}'))
r,s=run();ix,B,c=check();ok('split keeps everything',c and s['runs'][0]['new']==3000 and len(set(ix['tf']))==len(ix['tf']),len(ix['tf']))
a=h();mode['m']='down';r,s=run();ok('site down keeps books',r.returncode==1 and s['state']=='net' and h()==a and s['n']==len(B))
mode['m']='short';r,s=run();ok('missing pages noticed',r.returncode==1 and s['state']=='data' and h()==a);mode['m']='ok'
r,s=run();ok('recovers',r.returncode==0 and s['state']=='ok')
if len(sys.argv)>1:shutil.copytree(O,sys.argv[1],dirs_exist_ok=True)
shutil.rmtree(O);r,s=run(NLK_MINUTES='0');ok('time budget stops cleanly',r.returncode==0 and not s['done'])
r,s=run();ok('continues later',len(s['done'])>=7)
shutil.rmtree(T);print(fail,'failed');sys.exit(fail>0)
