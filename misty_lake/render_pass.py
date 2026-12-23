"""Render one slice of the sample sequence to a multilayer EXR (undenoised, with denoising data).
args: out.exr width height samples_total offset length"""
import bpy, sys, time, os
o, w, h, total, off, n = sys.argv[sys.argv.index('--') + 1:][:6]
s = bpy.context.scene; r = s.render; c = s.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = int(w), int(h), 100
want = os.environ.get('DEVICE', 'CPU').upper(); used = 'CPU'; c.device = 'CPU'
if want != 'CPU':
    cp = bpy.context.preferences.addons['cycles'].preferences
    for k in (['OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'] if want == 'AUTO' else [want]):
        try: cp.compute_device_type = k; cp.get_devices()
        except TypeError: continue                       # backend not in this build
        gpus = [d for d in cp.devices if d.type == k]
        if gpus:
            for d in cp.devices: d.use = d.type == k
            c.device = 'GPU'; used = k + ' ' + ', '.join(d.name for d in gpus); break
    else:
        if want != 'AUTO': sys.exit(f'No {want} device found')
print('RENDER_DEVICE', used, flush=True)
c.use_adaptive_sampling = False; c.samples = int(total)
c.use_sample_subset = True; c.sample_offset = int(off); c.sample_subset_length = int(n)
c.use_denoising = False; s.view_layers[0].cycles.denoising_store_passes = True
r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'; r.image_settings.color_depth = '16'; r.image_settings.exr_codec = 'ZIP'
tmp = o + '.part.exr'; r.filepath = tmp; t = time.time()
bpy.ops.render.render(write_still=True); os.replace(tmp, o)
print('PASS_SECONDS', off, n, round(time.time() - t, 1), flush=True)
