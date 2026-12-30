# 한국 서점에서 파는 외국 책(nlk/F.pkl)을 nlkf/ 에 담는다. 모양은 nlk/ 와 같다
import pickle,re,json,os,shutil,gzip,base64,html
out=lambda p,t:open(p,'wb').write(base64.b64encode(gzip.compress(t.encode(),9,mtime=0)))
F=pickle.load(open('/root/w/nlk/F.pkl','rb'))
KR=re.compile('[^0-9a-z\uac00-\ud7a3\u3131-\u318e\u4e00-\u9fff\u3041-\u30ff]');key=lambda s:KR.sub('',s.lower())
LP=re.compile(r'^\s*[(（\[][^)）\]]*[)）\]]\s*');AR=re.compile(r'^\s*(the|an?)\s+',re.I);tkey=lambda s:key(AR.sub('',LP.sub('',s))) or key(s)
sp=lambda s:re.sub(r'\s+',' ',html.unescape(s)).strip()
cut=lambda s,n:s if len(s)<=n else s[:n-1]+'…'
L=[]
for i,v in F.items():
    t=cut(sp(v[0]),100);k=tkey(t)
    if k:L.append((k,t,cut(sp(v[1]),60),cut(sp(v[2]),30),i))
L.sort();D='/root/w/page/nlkf';shutil.rmtree(D,ignore_errors=True);os.makedirs(D)
ix=dict(n=len(L),t=[],i=[]);N=[];cur=[];sz=0
def flush():
    global cur,sz
    if not cur:return
    n=len(ix['t']);ix['t'].append(cur[0][0]);out(f'{D}/t{n}.txt',json.dumps([x[1:] for x in cur],ensure_ascii=False,separators=(',',':')));N.extend((x[4],n) for x in cur);cur=[];sz=0
for x in L:
    cur.append(x);sz+=len(''.join(x[1:]).encode())+14
    if sz>2_400_000:flush()
flush();N.sort()
for k in range(0,len(N),84000):
    p=N[k:k+84000];n=len(ix['i']);ix['i'].append(p[0][0]);out(f'{D}/i{n}.txt',json.dumps(p,separators=(',',':')))
json.dump(ix,open(D+'/index.json','w'),ensure_ascii=False,separators=(',',':'))
print(ix['n'],len(ix['t']),len(ix['i']))
