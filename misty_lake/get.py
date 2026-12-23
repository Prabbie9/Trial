# usage: get.py <assetdir> <res> asset... | downloads blend + textures into its own dir
import json,sys,urllib.request,os,hashlib
from concurrent.futures import ThreadPoolExecutor
root,res=sys.argv[1:3]
def op(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'blender-scene-script'}))
for a in sys.argv[3:]:
    x=json.load(op(f'https://api.polyhaven.com/files/{a}'))['blend'][res]['blend']
    base=os.path.realpath(f'{root}/{a}'); jobs=[(x['url'],f'{base}/{a}.blend',x['md5'])]
    for p,i in x.get('include',{}).items(): jobs.append((i['url'],f'{base}/{p}',i['md5']))
    def dl(j):
        u,p,m=j; assert os.path.realpath(p).startswith(base+os.sep)
        if os.path.exists(p): return
        os.makedirs(os.path.dirname(p),exist_ok=True)
        b=op(u).read(); assert hashlib.md5(b).hexdigest()==m; open(p,'wb').write(b)
    with ThreadPoolExecutor(6) as ex: list(ex.map(dl,jobs))
    print(a,len(jobs),'files')
