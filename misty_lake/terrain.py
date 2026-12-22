"""View-aligned terrain (log-polar grid around the camera, so detail is even on screen) + tree/rock/grass scatter.
Frame: camera at origin, +Y = view direction, z=0 water level, metres."""
import numpy as np, sys
from scipy.ndimage import map_coordinates as mc, gaussian_filter as gf, distance_transform_edt as edt
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
import os
root,out=(sys.argv[1:3] if __name__=='__main__' else (os.environ['ASSETS'],'')); rng=np.random.default_rng(7)
d=np.load(f'{root}/dem.npz'); H,mpp=d['H'],float(d['mpp'])
cam=np.array([1271.,468.]); peak=np.array([719.8,889.7])
f=(peak-cam)/np.linalg.norm(peak-cam); r=np.array([-f[1],f[0]])   # image y is down -> right-hand vector
Hs=gf(H,1.6)
z0=float(mc(Hs,[[489.],[1244.]],order=1)[0])
def dem(x,y):
    p=cam[:,None]+(f[:,None]*y.ravel()+r[:,None]*x.ravel())/mpp
    return (mc(Hs,[p[1],p[0]],order=3,mode='nearest')-z0).reshape(x.shape)
G=[rng.random((256,256)) for _ in range(12)]
def noise(x,y,s,i): return mc(G[i%12],[(y/s+i*17.3).ravel()%256,(x/s+i*9.1).ravel()%256],order=3,mode='grid-wrap').reshape(x.shape)*2-1
def fbm(x,y,s,o=5,i=0,ridge=False,g=.5):
    a,t=1,0
    for k in range(o):
        n=noise(x,y,s/2**k,i+k); t=t+a*((1-2*np.abs(n)) if ridge else n); a*=g
    return t
# --- lake mask on 1 m raster -> signed distance (+ = land)
gx,gy=np.meshgrid(np.arange(-500,501.),np.arange(-60,901.))
w=fbm(gx,gy,90,4,2)*14+fbm(gx,gy,18,3,5)*2.2
t=np.clip(gy/620,0,1)
xl=-(28+110*np.sin(np.pi*np.clip(t*1.05+.03,0,1))**.8)+ 66*np.exp(-((gy-135)/42)**2)
xr= (45+125*np.sin(np.pi*np.clip(t*.98+.06,0,1))**.7)- 22*np.exp(-((gy-300)/70)**2)
near=3.9+.055*gx+.9*np.sin(gx/3.1+.6)+ .5*np.sin(gx/1.3) - .0*gx
near=near+np.where(gx<-3,(-gx-3)*.75,0)     # bank curls forward on the left
lake=(gx>xl+w*np.clip(gy/60,0,1))&(gx<xr+w*np.clip(gy/60,0,1))&(gy>near)&(gy<615+w*2)
sd=gf((edt(~lake)-edt(lake)).astype(np.float32),.8)
def shore(x,y):
    s=mc(sd,[(y+60).ravel(),(x+500).ravel()],order=1,mode='nearest').reshape(x.shape)
    # sub-metre analytic near shore
    n=3.9+.055*x+.9*np.sin(x/3.1+.6)+.5*np.sin(x/1.3)+np.where(x<-3,(-x-3)*.75,0)+.25*noise(x,y,.9,3)
    k=np.clip((np.hypot(x,y)-14)/10,0,1); return (n-y)*.8*(1-k)+s*k
S=lambda a,b,v:(lambda q:q*q*(3-2*q))(np.clip((v-a)/(b-a),0,1))
def height(x,y,detail=True):
    s=shore(x,y); D=dem(x,y); rr=np.hypot(x,y)
    bank=np.where(s>0,.16*np.clip(s,0,6)+.05*np.clip(s-6,0,400),np.maximum(.11*s,-7))
    bank=bank+S(1,12,s)*fbm(x,y,14,4,1)*.35
    h=bank+S(12,140,s)*np.maximum(D-bank,0)
    if detail:
        a=S(150,900,h+0*x)      # rocky detail grows with altitude
        h=h+S(30,120,s)*(fbm(x,y,60,5,4)*2.0*(1-a)+a*(fbm(x,y,170,7,6,True,.56)*13))
        zz=h+22*noise(x,y,420,2)+7*noise(x,y,90,3); 
        saw=lambda P:(lambda u:np.where(u<.7,u/.7,(1-u)/.3))((zz/P)%1)-.5
        h=h+S(250,800,h)*S(30,120,s)*(saw(46.)*13+saw(17.)*5)
    return h,s
if __name__=='__main__':
    NA=1360
    az=np.linspace(-.68,.68,NA); R=np.r_[np.exp(np.arange(np.log(1.2),np.log(900),.0062)),np.arange(905,1800,6.),np.arange(1800,7000,5.5),np.arange(7010,9500,40.)]
    A,Rg=np.meshgrid(az,R); X,Y=Rg*np.sin(A),Rg*np.cos(A)
    Z,SD=height(X,Y)
    disp=np.asarray(Image.open(f'{root}/tex/ganges_river_pebbles/Displacement.'+('jpg'))).astype(np.float32); disp=disp[...,0] if disp.ndim==3 else disp
    disp/=disp.max(); n=disp.shape[0]; T=2.2
    pd=mc(gf(disp,2),[((-Y/T)%1*n).ravel(),((X/T)%1*n).ravel()],order=1,mode='grid-wrap').reshape(X.shape)
    Z=Z+(pd-.5)*.075*(1-S(25,45,Rg))*(1-.8*S(1.5,3.,SD))
    print('lake z',z0,'peak',Z.max(),'verts',X.size)
    # --- forest
    N=900000; rr=np.sqrt(rng.random(N)*(4300**2-40**2)+40**2); a=(rng.random(N)-.5)*1.45
    x,y=rr*np.sin(a),rr*np.cos(a); h,s=height(x,y); e=4.; hx=height(x+e,y)[0]; hy=height(x,y+e)[0]
    sl=np.degrees(np.arctan(np.hypot(hx-h,hy-h)/e)); area=.5*1.45*4300**2
    m=fbm(x,y,260,4,8)*.5+.5; line=430+fbm(x,y,300,4,3)*110
    p=S(.22,.5,m)*(1-S(line-90,line+40,h))*(1-S(38,50,sl)); near_l=S(260,60,s); p=np.maximum(p,near_l*S(.15,.45,m+.1))
    p*=S(2.5,7,s)*(1-S(-1,1,-s)); keep=(rng.random(N)<p*1.0)&(s>3)
    tx,ty,tz=x[keep],y[keep],h[keep]-.25
    sc=.62+.55*rng.random(tx.size)**1.3; sc*=1-.45*S(250,520,tz)
    sc*=.45+.55*S(3,26,s[keep]+6*rng.random(tx.size))       # smaller trees at the forest edge
    # hand-placed framing trees on the left point
    hx_,hy_=rng.uniform(-92,-40,4000),rng.uniform(88,180,4000); hh,hs=height(hx_,hy_); ok=np.where(hs>2.6)[0]; sel=[]
    for i in ok:
        if all(np.hypot(hx_[i]-hx_[j],hy_[i]-hy_[j])>3.4 for j in sel): sel.append(i)
        if len(sel)>=26: break
    q=~((tx>-95)&(tx<-38)&(ty>85)&(ty<183)); tx,ty,tz,sc=tx[q],ty[q],tz[q],sc[q]; sel=np.array(sel,int); print('hero trees',len(sel))
    tx,ty,tz,sc=np.r_[tx,hx_[sel]],np.r_[ty,hy_[sel]],np.r_[tz,hh[sel]-.2],np.r_[sc,np.clip(.45+.75*rng.random(len(sel)),0,1.1)*np.clip(hs[sel]/7,.55,1)]
    print('density/m2',N/area,'trees',tx.size)
    # --- vertex colours for the far terrain
    fx=np.gradient(Z,axis=1)/(np.maximum(Rg,.1)*(az[1]-az[0])); fr=np.gradient(Z,axis=0)/np.gradient(Rg,axis=0); NZ=1/np.sqrt(1+fx**2+fr**2)
    ns=lambda sz,o,i,g=.55:fbm(X,Y,sz,o,i,g=g)*.5      # ~-.5...5
    strat=mc(G[9],[((Z*.035+ns(260,3,2)*4)*1.0).ravel()%256,np.zeros(Z.size)],order=1,mode='grid-wrap').reshape(Z.shape)*.6+mc(G[10],[((Z*.10+ns(200,3,5)*5)).ravel()%256,np.zeros(Z.size)],order=1,mode='grid-wrap').reshape(Z.shape)*.4
    c3=lambda *v:np.array(v)[None,None]
    rock=c3(.150,.112,.112)*(.45+1.0*strat+.45*ns(45,4,1))[...,None]
    gmix=np.clip(.5+ns(40,5,3),0,1)[...,None]; grassc=c3(.030,.036,.015)*(1-gmix)+c3(.095,.080,.036)*gmix
    gm=S(.66,.84,NZ+.22*ns(35,5,4))*(1-S(520,820,Z+170*ns(170,4,6)))
    COL=rock*(1-gm[...,None])+grassc*gm[...,None]
    fm=S(.2,.5,fbm(X,Y,260,4,8)*.5+.5)*(1-S(330,470,Z))*(1-S(38,50,np.degrees(np.arccos(NZ)))); lowg=(.8*(1-S(330,480,Z)))[...,None]; COL=COL*(1-lowg)+c3(.024,.027,.013)*lowg; COL=COL*(1-.8*fm[...,None])+c3(.014,.017,.009)*.8*fm[...,None]
    sn=NZ+.60*ns(85,7,7,.62)+np.interp(Z,[250,1350],[-.34,.14]); sn=(S(.74,.80,sn)*S(430,760,Z+230*ns(120,5,3)))[...,None]; COL=np.clip(COL,.004,1)*(1-sn)+c3(.80,.83,.88)*sn
    np.savez_compressed(out,COL=COL.astype(np.float32),X=X.astype(np.float32),Y=Y.astype(np.float32),Z=Z.astype(np.float32),SD=SD.astype(np.float32),tx=tx,ty=ty,tz=tz,ts=sc)
    c=np.clip(.5+np.gradient(Z,axis=1)/np.maximum(Rg*(az[1]-az[0]),.001)*.35,0,1)
    # quick elevation-profile preview: skyline as seen by camera
    el=np.degrees(np.arctan2(Z-1.7,Rg)); sky=el.max(0); print('skyline deg',np.round(sky[::100],1)); 
    for yy in (100,200,300,450,600,800): print(yy,[round(float(v),1) for v in dem(np.arange(-300,301,75.),np.full(9,float(yy)))])
