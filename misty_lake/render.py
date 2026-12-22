import bpy,sys,time,os
o,w,h,spp,thr=sys.argv[sys.argv.index('--')+1:][:5]; s=bpy.context.scene; r=s.render
r.resolution_x,r.resolution_y,r.resolution_percentage=int(w),int(h),100; s.cycles.samples=int(spp); s.cycles.adaptive_threshold=float(thr)
if float(thr)==0: s.cycles.use_adaptive_sampling=False
for n in filter(None,os.environ.get('HIDE','').split(',')): bpy.data.objects[n].hide_render=True
if os.environ.get('THREADS'): r.threads_mode='FIXED'; r.threads=int(os.environ['THREADS'])
if os.environ.get('PY'): exec(os.environ['PY'])
r.image_settings.file_format='PNG'; r.filepath=o; t=time.time(); bpy.ops.render.render(write_still=True); print('RENDER_SECONDS',round(time.time()-t,1))
