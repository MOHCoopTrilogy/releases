"""python -I docs/tools/test_ignored_assets.py : a forgotten image is found, a packed one passes, an empty pak folder is no pass."""
import os, subprocess, sys, tempfile, zipfile
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ignored_assets.py')


def run(*a):
    r = subprocess.run([sys.executable, '-I', T, *a], capture_output=True, text=True)
    return r.returncode, r.stdout


with tempfile.TemporaryDirectory() as d:
    w, i, k, e = (os.path.join(d, x) for x in ('work', 'into', 'paks', 'empty'))
    for x in (w, i):
        os.makedirs(os.path.join(x, 'textures'))
        subprocess.run(['git', 'init', '-q', x], check=True)
        open(os.path.join(x, '.gitignore'), 'w').write('*.TGA\n*.tga\n')
    os.makedirs(k); os.makedirs(e)
    open(os.path.join(w, 'textures', 'spray.tga'), 'wb').write(b'new')
    pak = os.path.join(k, 'a.pk3')
    zipfile.ZipFile(pak, 'w').writestr('x.txt', 'x')
    c, o = run('--into', i, '--paks', k, w); assert c == 1 and 'MISSING' in o, o
    with zipfile.ZipFile(pak, 'w') as z: z.writestr('textures/spray.tga', b'old')
    c, o = run('--into', i, '--paks', k, w); assert c == 1 and 'OTHER' in o, o
    with zipfile.ZipFile(pak, 'w') as z: z.writestr('textures/SPRAY.tga', b'new')
    c, o = run('--into', i, '--paks', k, w); assert c == 0 and 'PASS' in o, o
    c, o = run('--into', i, '--paks', e, w); assert c == 2, o
print('ignored_assets: 4 of 4 cases right')
