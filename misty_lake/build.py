import bpy,sys,math,numpy as np,os
root,out=sys.argv[sys.argv.index('--')+1:][:2]; root=os.path.abspath(root)
bpy.ops.wm.read_factory_settings(use_empty=True)
import addon_utils; addon_utils.enable('cycles',default_set=True)
sc=bpy.context.scene; rng=np.random.default_rng(3); C=sc.collection
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); sys.path.append(os.environ['LIBS'])
D=np.load(f'{root}/terrain.npz')
HDR=f'{root}/tex/qwantani_dawn_puresky/hdri.hdr'
SKYROT=math.radians(float(os.environ.get('SKYROT','303')))
# ---------- node helper
class N:
    def __init__(s,t): s.t=t; s.n=t.nodes; s.l=t.links
    def __call__(s,typ,*inp,out=0,**kw):
        n=s.n.new(typ)
        for k,v in kw.items(): setattr(n,k,v)
        for i,v in enumerate(inp):
            if v is None: continue
            s.set(n.inputs[i],v)
        n_out=n.outputs[out] if n.outputs else None
        return n_out if n_out is not None else n
    def set(s,sock,v):
        if isinstance(v,bpy.types.NodeSocket): s.l.new(v,sock)
        elif isinstance(v,bpy.types.Node): s.l.new(v.outputs[0],sock)
        else: sock.default_value=v
    def m(s,op,a,b=None,c=None,clamp=False): return s('ShaderNodeMath',a,b,c,operation=op,use_clamp=clamp)
    def v(s,op,a,b=None,out=0): return s('ShaderNodeVectorMath',a,b,operation=op,out=out)
    def ss(s,a,b,x):
        return s('ShaderNodeMapRange',x,a,b,0.,1.,interpolation_type='SMOOTHSTEP')
    def mix(s,f,a,b,blend='MIX'):
        n=s.n.new('ShaderNodeMix'); n.data_type='RGBA'; n.blend_type=blend
        s.set(n.inputs['Factor'],f); s.set(n.inputs[6],a); s.set(n.inputs[7],b); return n.outputs[2]
    def noise(s,vec,scale,detail=4.,rough=.5,lac=2.,dist=0.):
        n=s.n.new('ShaderNodeTexNoise'); s.set(n.inputs['Vector'],vec)
        for k,v in dict(Scale=scale,Detail=detail,Roughness=rough,Lacunarity=lac,Distortion=dist).items(): n.inputs[k].default_value=v
        return n.outputs[0]
    def attr(s,name): return s('ShaderNodeAttribute',attribute_name=name,out=2)
    def img(s,path,vec,data=False,box=False):
        n=s.n.new('ShaderNodeTexImage'); n.image=bpy.data.images.load(path,check_existing=True)
        if data: n.image.colorspace_settings.name='Non-Color'
        if box: n.projection='BOX'; n.projection_blend=.3
        s.set(n.inputs[0],vec); return n.outputs[0]
def mat(name):
    m=bpy.data.materials.new(name); m.use_nodes=True; m.node_tree.nodes.clear(); return m,N(m.node_tree)
# ---------- aerial perspective group: Shader -> hazed Shader (analytic, noise-free, works in reflections)
g=bpy.data.node_groups.new('Aerial','ShaderNodeTree')
g.interface.new_socket('Shader',in_out='INPUT',socket_type='NodeSocketShader'); g.interface.new_socket('Shader',in_out='OUTPUT',socket_type='NodeSocketShader')
n=N(g); gi=n.n.new('NodeGroupInput'); go=n.n.new('NodeGroupOutput')
geo=n.n.new('ShaderNodeNewGeometry'); lp=n.n.new('ShaderNodeLightPath')
z=n('ShaderNodeSeparateXYZ',geo.outputs['Position'],out=2)
u=n.m('DIVIDE',n.m('MAXIMUM',z,1.),520.)
fall=n.m('DIVIDE',n.m('SUBTRACT',1.,n.m('EXPONENT',n.m('MULTIPLY',u,-1.))),u)
dist=n.v('LENGTH',n.v('SUBTRACT',geo.outputs['Position'],(0,0,1.7)),out=1)
od=n.m('MULTIPLY',n.m('MULTIPLY',dist,float(os.environ.get('HAZE',1/8500))),fall)
fac=n.m('SUBTRACT',1.,n.m('EXPONENT',n.m('MULTIPLY',od,-1.)))
seen=n.m('MAXIMUM',lp.outputs['Is Camera Ray'],lp.outputs['Is Glossy Ray'])
dirv=n.v('MULTIPLY',geo.outputs['Incoming'],(-1.,-1.,0.)); dirv=n.v('ADD',n.v('NORMALIZE',dirv),(0,0,.10))
mp=n('ShaderNodeMapping',dirv,None,(0,0,SKYROT))
env=n('ShaderNodeTexEnvironment',mp); env.node.image=bpy.data.images.load(HDR)
hz=n.mix(.25,env,(.62,.70,.86,1.))
em=n('ShaderNodeEmission',hz,float(os.environ.get('HAZEE','0.7')))
n.l.new(n('ShaderNodeMixShader',n.m('MULTIPLY',fac,seen),gi.outputs[0],em),go.inputs[0])
def haze(nn,sh):
    a=nn.n.new('ShaderNodeGroup'); a.node_tree=g; nn.set(a.inputs[0],sh); return a.outputs[0]
def output(nn,surf=None,vol=None):
    o=nn.n.new('ShaderNodeOutputMaterial')
    if surf is not None: nn.set(o.inputs[0],surf)
    if vol is not None: nn.set(o.inputs[1],vol)
# ---------- terrain mesh (near = textured, far = vertex-colour)
def terrain(name,i0,i1):
    X,Y,Z,SD,COL=[D[k][i0:i1] for k in ('X','Y','Z','SD','COL')]; nr,na=X.shape
    me=bpy.data.meshes.new(name); co=np.stack([X,Y,Z],-1).reshape(-1,3).astype(np.float32)
    i=(np.arange(nr-1)[:,None]*na+np.arange(na-1)).ravel(); q=np.stack([i,i+1,i+na+1,i+na],1).astype(np.int32)
    me.vertices.add(len(co)); me.vertices.foreach_set('co',co.ravel()); me.loops.add(q.size); me.loops.foreach_set('vertex_index',q.ravel())
    me.polygons.add(len(q)); me.polygons.foreach_set('loop_start',np.arange(0,q.size,4,dtype=np.int32)); me.update()
    me.polygons.foreach_set('use_smooth',np.ones(len(q),bool))
    me.attributes.new('sd','FLOAT','POINT').data.foreach_set('value',SD.ravel().astype(np.float32))
    me.attributes.new('col','FLOAT_VECTOR','POINT').data.foreach_set('vector',COL.ravel().astype(np.float32))
    ob=bpy.data.objects.new(name,me); C.objects.link(ob); return ob
R0=np.hypot(D['X'][:,0],D['Y'][:,0]); cut=int(np.searchsorted(R0,220.)); tn=terrain('TerrainNear',0,cut+1); tf=terrain('TerrainFar',cut,len(R0)); T=f'{root}/tex'
m,n=mat('TerrainFar'); P=n.n.new('ShaderNodeNewGeometry').outputs['Position']; vc=n('ShaderNodeAttribute',attribute_name='col',out=1)
q=n.v('SCALE',P); q.node.inputs['Scale'].default_value=1/90; rk=n('ShaderNodeRGBToBW',n.img(f'{T}/rock_face_03/Diffuse.jpg',q,box=True))
col=n.mix(1.,vc,n('ShaderNodeMapRange',rk,.08,.45,.6,1.4),'MULTIPLY'); b=n('ShaderNodeBsdfDiffuse',col)
bmp=n.n.new('ShaderNodeBump'); bmp.inputs['Strength'].default_value=.5; bmp.inputs['Distance'].default_value=4.
n.set(bmp.inputs['Height'],n.noise(P,.07,4.,.6)); n.l.new(bmp.outputs[0],b.node.inputs['Normal']); output(n,haze(n,b)); tf.data.materials.append(m)
m,n=mat('TerrainNear'); geo=n.n.new('ShaderNodeNewGeometry'); P=geo.outputs['Position']; z=n('ShaderNodeSeparateXYZ',P,out=2); sdn=n.attr('sd'); rd=n.v('LENGTH',P,out=1)
uvp=n.v('SCALE',P); uvp.node.inputs['Scale'].default_value=1/2.2; peb=n.img(f'{T}/ganges_river_pebbles/Diffuse.jpg',uvp)
uvf=n.v('SCALE',P); uvf.node.inputs['Scale'].default_value=1/2.7; fl=n.img(f'{T}/forest_ground_04/Diffuse.jpg',uvf)
fcol=n('ShaderNodeHueSaturation',None,.8,.55,1.,fl); col=n.mix(n.ss(60.,200.,rd),fcol,n('ShaderNodeAttribute',attribute_name='col',out=1))
col=n.mix(n.ss(.7,2.4,n.m('ADD',sdn,n.noise(P,.9,3.))),peb,col)
wet=n.m('SUBTRACT',1.,n.ss(.035,.14,n.m('ADD',z,n.m('MULTIPLY',n.noise(P,1.5,3.),.05))))
col=n.mix(n.m('MULTIPLY',wet,.62),col,(0,0,0,1))
dep=n.m('MULTIPLY',n.m('MINIMUM',z,0.),1.)     # absorption through the water column
ab=n('ShaderNodeCombineColor',n.m('EXPONENT',n.m('MULTIPLY',dep,2.6)),n.m('EXPONENT',n.m('MULTIPLY',dep,1.35)),n.m('EXPONENT',n.m('MULTIPLY',dep,1.5)))
col=n.mix(1.,col,ab,'MULTIPLY')
b=n.n.new('ShaderNodeBsdfPrincipled'); n.set(b.inputs['Base Color'],col)
n.set(b.inputs['Roughness'],n('ShaderNodeMapRange',wet,0.,1.,.85,.28))
output(n,haze(n,b)); tn.data.materials.append(m)
# ---------- assets
def grab(asset,pred,adjust=None):
    p=f'{root}/ph/{asset}/{asset}.blend'
    with bpy.data.libraries.load(p) as (s,d): d.objects=[o for o in s.objects if pred(o)]
    r=[]
    for o in d.objects:
        for md in list(o.modifiers): o.modifiers.remove(md)
        o.parent=None; o.matrix_world.identity(); r.append(o)
    return sorted(r,key=lambda o:o.name)
def collect(name,objs):
    c=bpy.data.collections.new(name)
    for k,o in enumerate(objs): o.name=f'{k:02d}_{o.name}'; c.objects.link(o)
    return c
def L(asset,letters,lod): return grab(asset,lambda o:any(o==f'{asset}_{q}_LOD{lod}' for q in letters))
m,n=mat('ConiferSolid'); rn=n.n.new('ShaderNodeObjectInfo').outputs['Random']
cc=n.mix(rn,(.012,.022,.010,1),(.034,.044,.020,1)); output(n,haze(n,n('ShaderNodeBsdfDiffuse',cc))); csolid=m
def conifer(k,H=19.,R=3.0,bare=.06):
    r=np.random.default_rng(100+k); V=[];F=[]
    def tri(a,b,c): j=len(V); V.extend([a,b,c]); F.append((j,j+1,j+2))
    for q in range(5):
        a0,a1=q*1.2566,(q+1)*1.2566; tri((.2*math.cos(a0),.2*math.sin(a0),-1),(.2*math.cos(a1),.2*math.sin(a1),-1),(0,0,H))
    h=H*bare
    while h<H*.985:
        t=h/H; Lb=R*(1-t)**.82*(.8+.2*math.sin(h*2.1+k)); 
        for q in range(9 if t<.7 else 6):
            a=r.random()*6.283; l=Lb*(.55+.55*r.random())+.12; dr=(.45*(1-t)+.02)*(.7+.6*r.random()); ca,sa=math.cos(a),math.sin(a); z=h+r.normal(0,.12)
            pt=lambda s,o,dz=0:(ca*l*s-sa*o,sa*l*s+ca*o,z-l*dr*s+.22*l*s*s*s+dz)
            tri(pt(0,-.05),pt(0,.05),pt(1,0))
            for s_ in (.22,.38,.54,.7,.84):
                wd=l*.42*(1-s_*.75)*(.7+.6*r.random())
                for sg in(-1,1): tri(pt(s_-.09,0,.02),pt(s_+.07,0),pt(s_+.20,sg*wd,-.10*l*(1+r.random())-.05))
        h+=.24+.16*(1-t)
    me=bpy.data.meshes.new(f'conifer{k}'); me.from_pydata(V,[],F); me.materials.append(csolid); return bpy.data.objects.new(f'conifer{k}',me)
far=collect('TreesFar',[conifer(0),conifer(1,R=2.4),conifer(2,R=3.5),conifer(3,R=2.1,bare=.15),conifer(4,R=2.7,bare=.1),conifer(5,R=3.1)])
mid=collect('TreesMid',L('fir_sapling_medium','abc',1)+L('fir_tree_01','abc',1))
rocks=collect('Rocks',grab('rock_moss_set_02',lambda o:'rock' in o.split('set_02')[-1])+grab('rock_moss_set_01',lambda o:'_rock0' in o))
g1=[o for o in grab('grass_medium_01',lambda o:'geonodes' not in o and o.endswith('LOD1') and any(k in o for k in('large','mid','tall')))]
grass=collect('Grass',g1)
hscale=[19/8.8*.95,17/7.9*.95,15/5.9*.9,1,1.15,1.1]
# material touch-ups on imported assets
for m in bpy.data.materials:
    if m.name.startswith('Terrain') or not m.use_nodes: continue
    m.displacement_method='BUMP'; nn=N(m.node_tree); o=[x for x in nn.n if x.type=='OUTPUT_MATERIAL' and x.is_active_output][0]
    if not o.inputs[0].links: continue
    if 'fir' in m.name:
        for p in [x for x in nn.n if x.type=='BSDF_PRINCIPLED']:
            s=p.inputs['Base Color']
            if s.links:
                src=s.links[0].from_socket; oi=nn.n.new('ShaderNodeObjectInfo')
                h=nn('ShaderNodeHueSaturation',nn('ShaderNodeMapRange',oi.outputs['Random'],0.,1.,.475,.505),.72,nn('ShaderNodeMapRange',oi.outputs['Random'],0.,1.,.55,.95),1.,src); nn.set(s,h)
        ps=[x for x in nn.n if x.type=='BSDF_PRINCIPLED'][0]; al=ps.inputs['Alpha']
        if al.links:
            asrc=al.links[0].from_socket; nn.l.remove(al.links[0]); al.default_value=1.
            nn.set(o.inputs[0],nn('ShaderNodeMixShader',nn.m('GREATER_THAN',asrc,.4),nn.n.new('ShaderNodeBsdfTransparent'),haze(nn,ps)))
        else: nn.set(o.inputs[0],haze(nn,ps))
    if 'rock_moss' in m.name:
        for p in [x for x in nn.n if x.type=='BSDF_PRINCIPLED']:
            s=p.inputs['Base Color']; src=s.links[0].from_socket
            zz=nn('ShaderNodeSeparateXYZ',nn.n.new('ShaderNodeNewGeometry').outputs['Position'],out=2)
            P2=nn.n.new('ShaderNodeNewGeometry').outputs['Position']
            w=nn.m('SUBTRACT',1.,nn.ss(.05,.12,nn.m('ADD',zz,nn.m('MULTIPLY',nn.noise(P2,3.,3.),.06))))
            nn.set(s,nn.mix(nn.m('MULTIPLY',w,.65),nn('ShaderNodeHueSaturation',None,.7,.8,1.,src),(0,0,0,1)))
            ro=nn('ShaderNodeMapRange',w,0.,1.,.8,.25); nn.set(p.inputs['Roughness'],ro)
            # below the waterline: the lakebed's depth absorption, and almost no specular (rock and water have similar IOR)
            dz=nn.m('MINIMUM',zz,0.); src=s.links[0].from_socket
            nn.set(s,nn.mix(1.,src,nn('ShaderNodeCombineColor',*[nn.m('EXPONENT',nn.m('MULTIPLY',dz,k)) for k in(2.6,1.35,1.5)]),'MULTIPLY'))
            sl=p.inputs['Specular IOR Level']; sv=sl.links[0].from_socket if sl.links else sl.default_value
            nn.set(sl,nn.m('MULTIPLY',nn('ShaderNodeMapRange',zz,-.01,0.,.05,1.),sv))
# ---------- instancing
def scatter(name,co,scale,rot,idx,coll):
    me=bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set('co',np.asarray(co,np.float32).ravel())
    for nm,t,v,k in(('scl','FLOAT_VECTOR',scale,'vector'),('rot','FLOAT_VECTOR',rot,'vector'),('idx','INT',idx,'value')):
        me.attributes.new(nm,t,'POINT').data.foreach_set(k,np.asarray(v,np.int32 if t=='INT' else np.float32).ravel())
    ob=bpy.data.objects.new(name,me); C.objects.link(ob)
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree'); ng.interface.new_socket('G',in_out='INPUT',socket_type='NodeSocketGeometry'); ng.interface.new_socket('G',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    n=N(ng); gi=n.n.new('NodeGroupInput'); go=n.n.new('NodeGroupOutput')
    ci=n.n.new('GeometryNodeCollectionInfo'); ci.inputs[0].default_value=coll; ci.inputs[1].default_value=True; ci.inputs[2].default_value=True
    def at(nm,t): x=n.n.new('GeometryNodeInputNamedAttribute'); x.data_type=t; x.inputs[0].default_value=nm; return x.outputs[0]
    ip=n.n.new('GeometryNodeInstanceOnPoints'); n.l.new(gi.outputs[0],ip.inputs['Points']); n.l.new(ci.outputs[0],ip.inputs['Instance'])
    ip.inputs['Pick Instance'].default_value=True; n.l.new(at('idx','INT'),ip.inputs['Instance Index'])
    n.l.new(at('rot','FLOAT_VECTOR'),ip.inputs['Rotation']); n.l.new(at('scl','FLOAT_VECTOR'),ip.inputs['Scale'])
    n.l.new(ip.outputs[0],go.inputs[0]); md=ob.modifiers.new('gn','NODES'); md.node_group=ng; return ob
def trees(name,co,s,coll,solid=False):
    k=len(co); idx=rng.choice(6,k,p=[.27,.25,.12,.16,.12,.08]); b=s*(1. if solid else np.array(hscale)[idx])
    w=b*(.72+.25*rng.random(k)); w=np.where((idx<3)&(not solid),w*.62,w)
    scatter(name,co,np.stack([w,w,b],1),np.stack([rng.normal(0,.025,k),rng.normal(0,.025,k),rng.random(k)*6.283],1),idx,coll)
t=np.stack([D['tx'],D['ty'],D['tz']],1); ts=D['ts']; r=np.hypot(t[:,0],t[:,1])
q=(r<350)&(r>55); trees('ForestNear',t[q],ts[q],mid); q=r>=350; trees('ForestFar',t[q],ts[q],far,True)
import terrain as TT
def H(x,y): return TT.height(np.atleast_1d(np.asarray(x,float)),np.atleast_1d(np.asarray(y,float)))
def rocks_at(name,x,y,s,sink):
    h,_=H(x,y); k=len(x); s=np.asarray(s,float); idx=np.where(s>.0,rng.integers(0,13,k),0)
    scatter(name,np.stack([x,y,h-s*sink],1),np.stack([s*(.85+.3*rng.random(k)),s*(.85+.3*rng.random(k)),s*(.8+.3*rng.random(k))],1),np.stack([rng.normal(0,.15,k),rng.normal(0,.15,k),rng.random(k)*6.28],1),idx,rocks)
hero=np.array([[-2.6,5.6,.52],[-3.7,6.6,.72],[-1.55,6.3,.26],[-4.9,8.6,.6],[-.9,5.0,.2],[2.3,5.9,.34],[3.3,7.2,.5],[1.55,6.6,.17],[4.4,6.3,.42],[-3.0,9.2,.3],[5.6,8.8,.36],[.35,7.6,.15],[2.6,9.6,.22],[-6.6,11.5,.7]])
rocks_at('HeroRocks',hero[:,0],hero[:,1],hero[:,2],.10)
x=rng.uniform(-9,9,2600); y=rng.uniform(2,14,2600); _,s=H(x,y); q=(s>-1.6)&(s<1.8); x,y=x[q],y[q]; rocks_at('Pebbles',x,y,.025+.09*rng.random(len(x))**3,.12)
x=rng.uniform(-150,170,60000); y=rng.uniform(20,640,60000); _,s=H(x,y); q=(s>-1.2)&(s<1.0); x,y=x[q][:900],y[q][:900]; rocks_at('ShoreRocks',x,y,.15+.55*rng.random(len(x))**2.5,.12)
x=rng.uniform(-11,9,60000); y=rng.uniform(1.6,24,60000); h,s=H(x,y); clump=TT.fbm(x,y,1.6,3,2)*.5+.5
q=(s>.55)&(rng.random(len(x))<np.clip((clump-.36)*3,0,1)*np.clip((s-.4)*1.0,0,1)); x,y,h=x[q][:9000],y[q][:9000],h[q][:9000]; k=len(x); s=.8+1.1*rng.random(k)
scatter('GrassNear',np.stack([x,y,h-.02],1),np.stack([s,s,s*1.15],1),np.stack([rng.normal(0,.1,k),rng.normal(0,.1,k),rng.random(k)*6.28],1),rng.integers(0,len(g1),k),grass)
x=rng.uniform(-170,190,150000); y=rng.uniform(24,330,150000); h,s=H(x,y); q=(s>.4)&(s<9); x,y,h=x[q][:16000],y[q][:16000],h[q][:16000]; k=len(x); s=2.+2.5*rng.random(k)
scatter('GrassFar',np.stack([x,y,h-.03],1),np.stack([s,s,s],1),np.stack([np.zeros(k),np.zeros(k),rng.random(k)*6.28],1),rng.integers(0,len(g1),k),grass)
# ---------- water
me=bpy.data.meshes.new('Water'); me.from_pydata([(-600,1,0),(600,1,0),(600,900,0),(-600,900,0)],[],[(0,1,2,3)]); wa=bpy.data.objects.new('Water',me); C.objects.link(wa)
m,n=mat('Water'); P=n.n.new('ShaderNodeNewGeometry').outputs['Position']; rd=n.v('LENGTH',P,out=1)
patch=n.ss(.46,.64,n.noise(n.v('MULTIPLY',P,(.006,.016,1.)),1.,3.))
h1=n.noise(n.v('MULTIPLY',P,(.55,1.1,1.)),1.,3.,.5,dist=.3); h2=n.noise(n.v('MULTIPLY',P,(2.6,6.5,1.)),1.,2.,.5)
hh=n.m('ADD',n.m('MULTIPLY',h1,.0085),n.m('MULTIPLY',h2,n.m('ADD',.0004,n.m('MULTIPLY',patch,.0022))))
bp=n.n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=1.; bp.inputs['Distance'].default_value=1.; n.set(bp.inputs['Height'],hh)
fr=n('ShaderNodeFresnel',1.333,bp.outputs[0]); gl=n.n.new('ShaderNodeBsdfAnisotropic'); gl.inputs['Color'].default_value=(1,1,1,1)
n.set(gl.inputs['Roughness'],n('ShaderNodeMapRange',patch,0.,1.,.012,.05)); n.l.new(bp.outputs[0],gl.inputs['Normal'])
tr=n('ShaderNodeBsdfTransparent',(.93,.97,.96,1)); output(n,n('ShaderNodeMixShader',fr,tr,gl)); me.materials.append(m)
# ---------- mist (true volumetric)
m,n=mat('Mist'); v=n.n.new('ShaderNodeVolumePrincipled'); v.inputs['Color'].default_value=(.97,.975,.985,1); v.inputs['Anisotropy'].default_value=.35; v.inputs['Density'].default_value=float(os.environ.get('MIST','1')); output(n,vol=v.outputs[0])
for nm,st in(('MistLow',9.),('MistBand',25.)):
    vd=bpy.data.volumes.new(nm); vd.filepath=f'{root}/{nm}.vdb'; vd.render.space='WORLD'; vd.render.step_size=st; vd.materials.append(m); o=bpy.data.objects.new(nm,vd); C.objects.link(o)
# ---------- light
w=bpy.data.worlds.new('Dawn'); sc.world=w; w.use_nodes=True; w.node_tree.nodes.clear(); n=N(w.node_tree)
mp=n('ShaderNodeMapping',n('ShaderNodeTexCoord').node.outputs['Generated'],None,(0,0,SKYROT)); en=n('ShaderNodeTexEnvironment',mp); en.node.image=bpy.data.images.load(HDR,check_existing=True)
dv=n('ShaderNodeSeparateXYZ',n.n.new('ShaderNodeTexCoord').outputs['Generated']).node.outputs
den=n.m('ADD',n.m('MAXIMUM',dv[2],0.),.10); pl=n('ShaderNodeCombineXYZ',n.m('DIVIDE',dv[0],den),n.m('DIVIDE',dv[1],den),0.)
cl=n.noise(n.v('MULTIPLY',pl,(.55,1.5,1.)),1.,7.,.58,dist=.55); cm=n.m('MULTIPLY',n.ss(.47,.74,cl),n.ss(.02,.16,dv[2]))
sky=n('ShaderNodeHueSaturation',None,1.5,.92,1.,en); sky=n.mix(n.m('MULTIPLY',cm,.62),sky,(2.35,1.62,1.42,1))
bg=n('ShaderNodeBackground',sky,1.); wo=n.n.new('ShaderNodeOutputWorld'); n.l.new(bg,wo.inputs[0]); w.cycles.sampling_method='MANUAL'; w.cycles.sample_map_resolution=1024
from mathutils import Vector
az,el=math.radians(-112),math.radians(4.5); s=Vector((math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el)))
sl=bpy.data.lights.new('Sun','SUN'); sl.energy=float(os.environ.get('SUN','9')); sl.color=(1.,.50,.27); sl.angle=math.radians(.9); so=bpy.data.objects.new('Sun',sl); so.rotation_euler=s.to_track_quat('Z','Y').to_euler(); C.objects.link(so)
hd=Vector((s.x,s.y,0)).normalized(); side=Vector((-hd.y,hd.x,0)); ctr=Vector((0,4700,0))+hd*9000; top=9000*math.tan(el)+float(os.environ.get('TERMZ','620'))
xs=np.linspace(-14000,14000,240); jag=TT.fbm(xs,xs*0,2600,6,3)*130
vs=[tuple(ctr+side*float(a)+Vector((0,0,-500))) for a in xs]+[tuple(ctr+side*float(a)+Vector((0,0,top+float(j)))) for a,j in zip(xs,jag)]; k=len(xs)
me=bpy.data.meshes.new('EastRidge'); me.from_pydata(vs,[],[(i,i+1,k+i+1,k+i) for i in range(k-1)]); o=bpy.data.objects.new('EastRidge',me); C.objects.link(o)
for a in('camera','diffuse','glossy','transmission','volume_scatter'): setattr(o,'visible_'+a,False)
# ---------- camera & render
cd=bpy.data.cameras.new('Cam'); cd.lens=30; cd.clip_end=30000; cd.clip_start=.05; co=bpy.data.objects.new('Cam',cd); co.location=(0,0,1.7); co.rotation_euler=(math.radians(90.6),0,0); C.objects.link(co); sc.camera=co
cd.dof.use_dof=True; cd.dof.focus_distance=22; cd.dof.aperture_fstop=11
sc.render.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.max_bounces=8; c.diffuse_bounces=2; c.glossy_bounces=3; c.transmission_bounces=2; c.volume_bounces=2; c.transparent_max_bounces=16
c.sample_clamp_indirect=4; c.caustics_reflective=c.caustics_refractive=False; c.use_adaptive_sampling=True; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.volume_max_steps=256
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=float(os.environ.get('EXP','-0.3'))
sc.render.use_persistent_data=False
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out),compress=False); print('SAVED')
