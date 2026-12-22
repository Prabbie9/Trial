import json,sys,urllib.request,os
def op(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'blender-scene-script'}))
root=sys.argv[1]
for a,res in [s.split(':') for s in sys.argv[2:]]:
    d=json.load(op(f'https://api.polyhaven.com/files/{a}')); os.makedirs(f'{root}/{a}',exist_ok=True)
    if 'hdri' in d: L=[('hdri',d['hdri'][res]['hdr'])]
    else: L=[(k,d[k][res]['jpg' if 'jpg' in d[k][res] else 'png']) for k in ('Diffuse','nor_gl','Rough','Displacement') if k in d]
    for k,v in L:
        p=f"{root}/{a}/{k}.{v['url'].split('.')[-1]}"
        if not os.path.exists(p): open(p,'wb').write(op(v['url']).read())
        print(p)
