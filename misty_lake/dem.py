# stitch terrarium z14 tiles -> npy height grid (metres) + georef
import math,io,sys,urllib.request,numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
z=14; lat0,lon0,lat1,lon1=39.12,-107.03,39.04,-106.91
def t(lat,lon):
    n=2**z; return (lon+180)/360*n,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
x0,y0=t(lat0,lon0); x1,y1=t(lat1,lon1); X0,X1,Y0,Y1=int(x0),int(x1),int(y0),int(y1)
H=np.zeros(((Y1-Y0+1)*256,(X1-X0+1)*256),np.float32)
def g(a):
    x,y=a; b=urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png').read()
    im=np.asarray(Image.open(io.BytesIO(b)).convert('RGB')).astype(np.float32)
    H[(y-Y0)*256:(y-Y0+1)*256,(x-X0)*256:(x-X0+1)*256]=im[...,0]*256+im[...,1]+im[...,2]/256-32768
with ThreadPoolExecutor(8) as ex: list(ex.map(g,[(x,y) for x in range(X0,X1+1) for y in range(Y0,Y1+1)]))
mpp=156543.034*math.cos(math.radians(39.08))/2**z
def px(lat,lon): a,b=t(lat,lon); return (a-X0)*256,(b-Y0)*256
print(H.shape,H.min(),H.max(),'m/px',mpp); print('lake px',px(39.0975,-106.9440),'peak px',px(39.0708,-106.989))
np.savez(sys.argv[1],H=H,mpp=mpp)
gy,gx=np.gradient(H,mpp); s=np.clip(0.55+0.4*(gx*.7+gy*.7),0,1)
c=(s*255).astype(np.uint8); im=Image.fromarray(c); im.thumbnail((1100,1100)); im.save(sys.argv[2])
