"""Average equal-length passes, denoise (OIDN with albedo+normal) and write the final PNG.
args: scene.blend out.png width height pass1.exr pass2.exr ..."""
import bpy, sys
blend, out, w, h, *ps = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=blend); src = bpy.context.scene; v = src.view_settings
look = (v.view_transform, v.look, v.exposure, v.gamma)
s = bpy.data.scenes.new('Merge'); bpy.context.window.scene = s
s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = look
s.render.engine = 'CYCLES'; s.cycles.samples = 1; s.camera = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(s.camera)
s.use_nodes = True; t = s.node_tree; t.nodes.clear()
ims = []
for p in ps:
    n = t.nodes.new('CompositorNodeImage'); n.image = bpy.data.images.load(p); ims.append(n)
print('PASSES', len(ps), [x.name for x in ims[0].outputs])
s.render.resolution_x, s.render.resolution_y = int(w), int(h); s.render.resolution_percentage = 100
def avg(name):
    a = ims[0].outputs[name]
    for n in ims[1:]:
        m = t.nodes.new('CompositorNodeMixRGB'); m.blend_type = 'ADD'; m.inputs[0].default_value = 1
        t.links.new(a, m.inputs[1]); t.links.new(n.outputs[name], m.inputs[2]); a = m.outputs[0]
    m = t.nodes.new('CompositorNodeMixRGB'); m.blend_type = 'MULTIPLY'; m.inputs[0].default_value = 1
    k = 1 / len(ims); m.inputs[2].default_value = (k, k, k, 1); t.links.new(a, m.inputs[1]); return m.outputs[0]
d = t.nodes.new('CompositorNodeDenoise'); d.use_hdr = True; d.prefilter = 'ACCURATE'
t.links.new(avg('Combined'), d.inputs['Image']); t.links.new(avg('Denoising Albedo'), d.inputs['Albedo']); t.links.new(avg('Denoising Normal'), d.inputs['Normal'])
c = t.nodes.new('CompositorNodeComposite'); t.links.new(d.outputs[0], c.inputs[0])
s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'; s.render.image_settings.color_depth = '16' if out.endswith('16.png') else '8'
s.render.filepath = out; bpy.ops.render.render(write_still=True); print('MERGED', out)
