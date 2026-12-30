# 외국 책: 도서관 자료에 한국 서점(알라딘) 표지가 있거나 원화 정가가 적힌 책만 고른다 -> nlk/F.pkl
import csv,pickle,subprocess,collections,re
csv.field_size_limit(10**9)
def good(i): return len(i)==13 and i.isdigit() and i[:3] in('978','979') and sum(int(x)*(3 if k%2 else 1) for k,x in enumerate(i))%10==0
F={};c=collections.Counter();ex=[]
p=subprocess.Popen(['zcat','/root/w/nlk/train.csv.gz'],stdout=subprocess.PIPE,text=True,encoding='utf-8',errors='replace',bufsize=1<<22)
for r in csv.reader(p.stdout):
    if len(r)<8 or r[0][:5] in('97889','97911') or not good(r[0]) or not r[2].strip(): continue
    c['all']+=1;al='aladin' in r[6];pr=bool(re.search(r'\d{4,}',r[5]));c['img']+=bool(r[6]);c['aladin']+=al;c['price']+=bool(r[5].strip());c['won']+=pr
    if len(ex)<12 and r[5].strip(): ex.append(r[:7])
    if not(al or pr): continue
    i=r[0];c[i[:5] if i[3]=='8' else i[:4]]+=1
    if i not in F: F[i]=[r[2].strip(),r[3].strip(),r[4].strip(),r[1].strip()[:12]]
print(len(F),c.most_common(20));print(*ex,sep='\n')
import random;random.seed(1)
for k in random.sample(list(F),12):print(k,F[k])
pickle.dump(F,open('/root/w/nlk/F.pkl','wb'),-1)
