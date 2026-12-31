# 서재 봇 시험: python3 test_shelf.py
import subprocess,json,gzip,base64,os,sys,tempfile
H=os.path.dirname(os.path.abspath(__file__));T=tempfile.mkdtemp();fail=0
pk=lambda v:base64.urlsafe_b64encode(gzip.compress(v if isinstance(v,bytes) else json.dumps(v).encode())).decode().rstrip('=')
def run(body,who=1,a='OWNER'):
    json.dump({'issue':{'number':1,'body':body,'user':{'id':who},'author_association':a}},open(T+'/e.json','w'))
    subprocess.run([sys.executable,'-I',H+'/shelf.py','apply'],cwd=T,check=True,capture_output=True,env={**os.environ,'GITHUB_EVENT_PATH':T+'/e.json','RESULT':T+'/r.json'});return json.load(open(T+'/r.json'))
def ok(n,c,x=''):
    global fail;fail+=not c;print('PASS' if c else 'FAIL',n,x)
ix=lambda:json.load(open(T+'/shelves/index.json'))
V=dict(i='sabc1234',n='창가',d='',u=5,b=[])
ok('stranger refused',not run('gyoyang-shelf:'+pk(V),9,'NONE')['ok'] and not os.path.exists(T+'/shelves'))
ok('published',run('안내\n\ngyoyang-shelf:'+pk(V))['ok'] and ix()==[{'id':'sabc1234','u':5,'by':1}] and open(T+'/shelves/sabc1234.txt').read().strip()==pk(V))
ok('update moves version even if clock is behind',run('gyoyang-shelf:'+pk({**V,'u':3}))['ok'] and ix()[0]['u']==6)
ok('other account cannot replace',not run('gyoyang-shelf:'+pk(V),2,'COLLABORATOR')['ok'] and not run('gyoyang-shelf-off:sabc1234',2,'COLLABORATOR')['ok'])
ok('bad path refused',not run('gyoyang-shelf:'+pk({**V,'i':'../../x'}))['ok'])
ok('cut text refused',not run('gyoyang-shelf:'+pk({**V,'n':'가나다'*50})[:-30])['ok'])
ok('huge text refused',not run('gyoyang-shelf:'+pk(b' '*9_000_000))['ok']);ok('empty refused',not run('')['ok'])
ok('taken down',run('gyoyang-shelf-off:sabc1234')['ok'] and ix()==[] and os.listdir(T+'/shelves')==['index.json'])
print(fail,'failed');sys.exit(fail>0)
