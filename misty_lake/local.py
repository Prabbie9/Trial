"""Misty mountain lake at dawn: rebuild the scene and render it. Needs only Blender 4.5 LTS and internet (first build).

  blender -b --factory-startup --python-exit-code 1 --python local.py -- build
  blender -b --factory-startup --python-exit-code 1 --python local.py -- test          (low-res image + time estimate for 4K)
  blender -b --factory-startup --python-exit-code 1 --python local.py -- final         (3840x2160, 128 samples)

Options after the command: --device AUTO|CPU|OPTIX|CUDA|HIP|METAL|ONEAPI   --cache DIR   --out DIR
'final' renders 4 passes of 32 samples; if it is interrupted, run it again and finished passes are kept."""
import argparse, glob, os, re, subprocess, sys, time
import bpy

D = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(prog='local.py'); ap.add_argument('cmd', choices=['build', 'test', 'final'])
ap.add_argument('--device', default='AUTO', type=str.upper); ap.add_argument('--cache', default=os.path.join(D, '.cache')); ap.add_argument('--out', default=os.path.join(D, 'out'))
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
if bpy.app.version[:2] != (4, 5): sys.exit(f'Blender 4.5 LTS is required (this is {bpy.app.version_string}); other versions render the mist differently or fail.')
cache, out = os.path.abspath(a.cache), os.path.abspath(a.out)
A, LIBS, P = (os.path.join(cache, x) for x in ('assets', 'libs', 'passes'))
for x in (A, LIBS, P, out): os.makedirs(x, exist_ok=True)
scene = os.path.join(A, 'scene.blend')
py = next(p for g in ('bin/python3*', 'bin/python.exe', 'python.exe') for p in sorted(glob.glob(os.path.join(sys.prefix, g))) if not p.endswith('config'))
env = dict(os.environ, ASSETS=A, LIBS=LIBS, DEVICE=a.device, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
if not env.get('SSL_CERT_FILE'):
    import certifi; env['SSL_CERT_FILE'] = certifi.where()

def run(cmd, log):
    """Run a step, keep its output in a log file and stop with the last lines if it fails."""
    log = os.path.join(cache, log + '.log'); t = time.time()
    with open(log, 'w', encoding='utf-8') as f: r = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    txt = open(log, encoding='utf-8', errors='replace').read()
    if r: sys.exit(f'FAILED ({r}): see {log}\n' + '\n'.join(txt.splitlines()[-25:]))
    print(f'  {os.path.basename(log)[:-4]}: {time.time() - t:.0f} s', flush=True); return txt
def script(name, *args, log=None, libs=True):
    if libs: env['PYTHONPATH'] = LIBS
    try: return run([py, os.path.join(D, name), *map(str, args)], log or name[:-3])
    finally: env.pop('PYTHONPATH', None)
def blender(name, *args, blend=None, log=None):
    return run([bpy.app.binary_path, '-b', '--factory-startup', *([blend] if blend else []), '--python-exit-code', '1', '--python', os.path.join(D, name), '--', *map(str, args)], log or name[:-3])
def render(exr, w, h, total, off, n):
    t = blender('render_pass.py', exr, w, h, total, off, n, blend=scene, log=os.path.basename(exr)[:-4])
    print('   ', re.search(r'RENDER_DEVICE .*', t)[0], flush=True); return float(re.search(r'PASS_SECONDS \d+ \d+ ([\d.]+)', t)[1])

def build():
    if os.path.exists(scene): print('scene already built:', scene); return
    if not os.path.isdir(os.path.join(LIBS, 'PIL')): run([py, '-m', 'pip', 'install', '-q', '--target', LIBS, '--no-deps', '--only-binary=:all:', 'scipy==1.14.1', 'pillow==11.3.0'], 'pip')
    ph, tex, dem = (os.path.join(A, x) for x in ('ph', 'tex', 'dem.npz'))
    script('get.py', ph, '1k', 'fir_tree_01', 'fir_sapling_medium', 'grass_medium_01', log='get_1k')
    script('get.py', ph, '2k', 'rock_moss_set_01', 'rock_moss_set_02', log='get_2k')
    script('tex.py', tex, 'ganges_river_pebbles:4k', 'forest_ground_04:2k', 'rock_face_03:2k', 'qwantani_dawn_puresky:4k')
    if not os.path.exists(dem): script('dem.py', dem, os.path.join(A, 'dem.png'))
    script('terrain.py', A, os.path.join(A, 'terrain.npz')); blender('mist.py')
    tmp = os.path.join(A, 'scene_part.blend'); blender('build.py', A, tmp); os.replace(tmp, scene); print('built:', scene)

def test():
    w, h = 640, 360
    t0 = render(os.path.join(P, 'warm.exr'), w, h, 4, 0, 4); e = os.path.join(P, 'test.exr'); t1 = render(e, w, h, 64, 0, 64)
    png = os.path.join(out, 'test_640x360.png'); blender('merge.py', scene, png, w, h, e); compare(png)
    rate = w * h * 60 / max(t1 - t0, .5); s = 3840 * 2160 * 128 / rate + 4 * t0
    print(f'TEST {png}\nSPEED {rate / 1e6:.2f} M samples/s, start-up about {t0:.0f} s per pass\nESTIMATE for the 3840x2160 final: about {s / 60:.0f} min (allow +/-20%)')

def final():
    t = time.time(); L = [os.path.join(P, f'final_{o}.exr') for o in (0, 32, 64, 96)]
    for o, e in zip((0, 32, 64, 96), L):
        if os.path.exists(e): print('  pass already done:', e)
        else: render(e, 3840, 2160, 128, o, 32)
    png = os.path.join(out, 'misty_lake_dawn_4k.png'); blender('merge.py', scene, png, 3840, 2160, *L); compare(png)
    print(f'FINAL {png} ({(time.time() - t) / 60:.0f} min this run)')

def compare(png): print(' ', script('compare.py', png, os.path.join(D, 'reference.jpg')).strip().splitlines()[-1])

if a.cmd != 'build' and not os.path.exists(scene): build()
{'build': build, 'test': test, 'final': final}[a.cmd]()
