"""Re-render one region with corrected submerged rock (undenoised EXR + denoising data):
almost no specular below the waterline (rock and water have similar IOR) and the lakebed's depth absorption.
args: out.exr samples x y w h   (pixels in the 3840x2160 frame, origin top-left)"""
import bpy, sys, time
o, spp, x, y, w, h = sys.argv[sys.argv.index('--') + 1:][:6]; x, y, w, h = map(int, (x, y, w, h))
for m in bpy.data.materials:
    if 'rock_moss' not in m.name: continue
    t = m.node_tree; N = lambda k, **a: [n := t.nodes.new(k), [setattr(n, p, v) for p, v in a.items()]][0]
    for p in [n for n in t.nodes if n.type == 'BSDF_PRINCIPLED']:
        s = p.inputs['Base Color']; src = s.links[0].from_socket
        g = N('ShaderNodeNewGeometry'); sp = N('ShaderNodeSeparateXYZ'); t.links.new(g.outputs['Position'], sp.inputs[0])
        mn = N('ShaderNodeMath', operation='MINIMUM'); mn.inputs[1].default_value = 0; t.links.new(sp.outputs[2], mn.inputs[0])
        cc = N('ShaderNodeCombineColor')
        for i, k in enumerate((2.6, 1.35, 1.5)):
            a = N('ShaderNodeMath', operation='MULTIPLY'); a.inputs[1].default_value = k; e = N('ShaderNodeMath', operation='EXPONENT')
            t.links.new(mn.outputs[0], a.inputs[0]); t.links.new(a.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], cc.inputs[i])
        mx = N('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mx.inputs['Factor'].default_value = 1
        t.links.new(src, mx.inputs[6]); t.links.new(cc.outputs[0], mx.inputs[7]); t.links.new(mx.outputs[2], s)
        sl = p.inputs['Specular IOR Level']; mr = N('ShaderNodeMapRange')   # 1 above water, 0.05 from 1 cm below
        for i, v in enumerate((-.01, 0., .05, 1.)): mr.inputs[i + 1].default_value = v
        t.links.new(sp.outputs[2], mr.inputs[0]); q = N('ShaderNodeMath', operation='MULTIPLY'); q.inputs[0].default_value = sl.default_value
        if sl.links: t.links.new(sl.links[0].from_socket, q.inputs[0])
        t.links.new(mr.outputs[0], q.inputs[1]); t.links.new(q.outputs[0], sl)
s = bpy.context.scene; r = s.render; c = s.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
r.use_border = r.use_crop_to_border = True
r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x / 3840, (x + w) / 3840, 1 - (y + h) / 2160, 1 - y / 2160
c.use_adaptive_sampling = False; c.samples = int(spp); c.use_denoising = False; s.view_layers[0].cycles.denoising_store_passes = True
r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'; r.image_settings.color_depth = '16'; r.filepath = o
t0 = time.time(); bpy.ops.render.render(write_still=True); print('PATCH_SECONDS', round(time.time() - t0, 1))
