import sys,os; sys.path.append(os.environ['LIBS'])
import numpy as np, openvdb as vdb
from scipy.ndimage import map_coordinates as mc
root=os.environ['ASSETS']; rng=np.random.default_rng(11); G=[rng.random((48,48,48)).astype(np.float32) for _ in range(6)]
def fbm(x,y,z,s,o=5,i=0,g=.55):
    t=0;a=1;n=0
    for k in range(o):
        q=[(c*2**k/w+7.7*(k+i)).ravel()%48 for c,w in zip((x,y,z),s)]; t=t+a*mc(G[(i+k)%6],q,order=1,mode='grid-wrap').reshape(x.shape); n+=a; a*=g
    return t/n
S=lambda a,b,v:(lambda q:q*q*(3-2*q))(np.clip((v-a)/(b-a),0,1))
def grid(name,lo,hi,vx,f):
    ax=[np.arange(l+v/2,h,v,dtype=np.float32) for l,h,v in zip(lo,hi,vx)]; x,y,z=np.meshgrid(*ax,indexing='ij'); d=f(x,y,z).astype(np.float32); d[d<2e-6]=0
    g=vdb.FloatGrid(); g.copyFromArray(d); g.name='density'; g.gridClass=vdb.GridClass.FOG_VOLUME
    g.transform=vdb.createLinearTransform([[vx[0],0,0,0],[0,vx[1],0,0],[0,0,vx[2],0],[lo[0]+vx[0]/2,lo[1]+vx[1]/2,lo[2]+vx[2]/2,1]]); vdb.write(f'{root}/{name}.vdb',grids=[g]); print('VDB',name,d.shape,d.max(),(d>0).mean())
def low(x,y,z):
    wx=(fbm(x,y,z,(90,90,40),3,2)-.5)*70; big=fbm(x,y,z*0,(260,300,99),3,1); w=fbm(x+wx,y+wx*.6,z+wx*.12,(62,80,13),6,3)
    top=1.6+S(.38,.66,big)*11; d=S(.44,.66,w)*np.exp(-z/top)*S(16,170,y)*.030
    bank=S(320,760,y)*np.exp(-z/24)*S(.33,.62,big*.6+w*.4)*.0085
    edge=S(0,60,560-np.abs(x))*S(0,150,1500-y)*S(0,12,85-z); return (d+bank)*edge
def band(x,y,z):
    wx=(fbm(x,y,z,(500,500,200),3,2)-.5)*400; w=fbm(x+wx,y,z+wx*.12,(330,420,75),6,4); c=175+(fbm(x,y,z*0,(700,700,9),2,5)-.5)*170
    return np.exp(-((z-c)/48)**2)*S(.47,.64,w)*.0060*S(0,200,1500-np.abs(x))*S(0,150,y-1520)*S(0,200,3000-y)
grid('MistLow',(-560,14,.1),(560,1500,85),(5,5,1.5),low); grid('MistBand',(-1500,1520,60),(1500,3000,330),(12,12,6),band)
