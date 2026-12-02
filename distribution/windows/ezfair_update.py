"""EZ-FAIR source-only stable updater. No customer data is transmitted."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path
from contextlib import contextmanager

BASE = 'https://raw.githubusercontent.com/danieloculus0-bot/EZ-FAIR/'
MANIFEST_URL = BASE + 'main/distribution/stable.json'
PYTHON_VERSION = (3, 14, 3)
REQUIRED = {'polished_gui.py', 'default_fai_template.py', 'requirements.txt'}
SHA = re.compile(r'[a-f0-9]{40}\Z')
NAME = re.compile(r'[a-zA-Z0-9_]+\.py\Z')

def blob(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()

def read_url(url, timeout=8, limit=2_000_000):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Download exceeds permitted size')
    return data

def validate(m):
    if m.get('schema') != 1 or m.get('python') != '3.14.3' or not SHA.fullmatch(m.get('revision', '')):
        raise ValueError('Unsupported stable manifest')
    if type(m.get('release')) is not int or m['release'] < 1:
        raise ValueError('Invalid release number')
    fs = m.get('files', {})
    if not isinstance(fs, dict) or not REQUIRED <= fs.keys() or len(fs) > 100:
        raise ValueError('Incomplete source manifest')
    for name, digest in fs.items():
        if not (NAME.fullmatch(name) or name == 'requirements.txt') or not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise ValueError('Invalid file entry')
    return m

def matches(path, digest):
    return path.is_file() and blob(path.read_bytes()) == digest

def verify_release(folder, m):
    if not all(matches(folder / name, sha) for name, sha in m['files'].items()):
        raise RuntimeError('Source verification failed: ' + str(folder))
    actual = {p.name for p in folder.glob('*.py')}
    if actual != {n for n in m['files'] if n.endswith('.py')}:
        raise RuntimeError('Unexpected Python source in release directory')

def prepare_source(root, m, old=None, fetch=read_url):
    validate(m)
    releases = root / 'releases'
    releases.mkdir(parents=True, exist_ok=True)
    target = releases / m['revision']
    if target.exists():
        verify_release(target, m)
        return target, 0, 0
    stage = Path(tempfile.mkdtemp(prefix='.stage-', dir=releases))
    count = total = 0
    try:
        for name, sha in m['files'].items():
            candidate = old / name if old is not None else None
            if candidate is not None and matches(candidate, sha):
                shutil.copyfile(candidate, stage / name)
            else:
                data = fetch(BASE + m['revision'] + '/' + name)
                if blob(data) != sha:
                    raise RuntimeError('Downloaded source hash mismatch: ' + name)
                (stage / name).write_bytes(data)
                count += 1
                total += len(data)
        verify_release(stage, m)
        stage.rename(target)
        return target, count, total
    finally:
        if stage.exists():
            shutil.rmtree(stage)

def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def venv_python(root, m):
    return root / 'envs' / m['files']['requirements.txt'] / 'Scripts' / 'python.exe'

def run_checked(args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)

def validate_env(exe, requirements):
    code = '''import sys, importlib.metadata as md, pathlib
assert sys.version_info[:3] == (3,14,3), sys.version
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    line = line.strip()
    if line and not line.startswith('#'):
        name, version = line.split('==',1)
        assert md.version(name) == version, (name, md.version(name), version)
'''
    run_checked([exe, '-I', '-c', code, requirements])
    run_checked([exe, '-I', '-m', 'pip', 'check'])

def prepare_env(root, source, m):
    exe = venv_python(root, m)
    envdir = exe.parent.parent
    if envdir.exists():
        validate_env(exe, source / 'requirements.txt')
        return exe
    envdir.parent.mkdir(parents=True, exist_ok=True)
    try:
        run_checked([sys.executable, '-m', 'venv', envdir])
        run_checked([exe, '-I', '-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary=:all:', '--cache-dir', root / 'pip-cache', '-r', source / 'requirements.txt'])
        validate_env(exe, source / 'requirements.txt')
    except BaseException:
        if envdir.exists(): shutil.rmtree(envdir, ignore_errors=True)
        raise
    return exe

def template_path(source):
    return source / 'local_templates' / 'EZFAIR_Default_FAI.xlsx'

def app_env(source):
    env = os.environ.copy()
    env.pop('PYTHONPATH', None); env.pop('PYTHONHOME', None)
    env['PYTHONNOUSERSITE'] = '1'
    env['EZFAIR_TEMPLATE'] = str(template_path(source))
    return env

def smoke(root, source, exe):
    data = root / 'data'
    data.mkdir(exist_ok=True)
    (data / 'local_outputs').mkdir(exist_ok=True)
    (data / 'local_inputs').mkdir(exist_ok=True)
    code = '''import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from default_fai_template import builtin_template_path
from openpyxl import load_workbook
import polished_gui
p = builtin_template_path(sys.argv[1])
w = load_workbook(p, data_only=False)
assert 'FAI FORM' in w.sheetnames
assert w['FAI FORM']['K24'].data_type == 'f'
w.close()
a = polished_gui.EzFairApp()
a.withdraw(); a.update_idletasks()
assert Path(a.template_path.get()).resolve() == p.resolve()
a.destroy()
print('GUI and built-in template smoke test passed')
'''
    run_checked([exe, '-I', '-c', code, source], cwd=data, env=app_env(source))

def load_state(root):
    path = root / 'state.json'
    if not path.exists(): return {}
    state = json.loads(path.read_text(encoding='utf-8'))
    for key in ('current', 'previous'):
        if state.get(key): validate(state[key])
    return state

def source_for(root, m):
    return root / 'releases' / m['revision']

def activate(root, state, m):
    old = state.get('current')
    source, count, size = prepare_source(root, m, source_for(root, old) if old else None)
    exe = prepare_env(root, source, m)
    smoke(root, source, exe)
    atomic_json(root / 'state.json', {'current': m, 'previous': old, 'dismissed': None})
    print(f'Activated release {m["release"]}; {count} source files downloaded, {size:,} bytes.')

def rollback(root, state):
    previous = state.get('previous')
    if previous is None: raise RuntimeError('No previous installed release')
    source = source_for(root, previous)
    verify_release(source, previous)
    exe = venv_python(root, previous)
    validate_env(exe, source / 'requirements.txt')
    smoke(root, source, exe)
    atomic_json(root / 'state.json', {'current': previous, 'previous': state['current'], 'dismissed': state['current']['revision']})

def ask(title, message, error=False):
    import tkinter as tk
    from tkinter import messagebox
    r = tk.Tk(); r.withdraw()
    try:
        if error: messagebox.showerror(title, message, parent=r); return False
        return messagebox.askyesno(title, message, parent=r)
    finally: r.destroy()

@contextmanager
def lock(root):
    import msvcrt
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'update.lock').open('a+b') as f:
        if f.tell() == 0: f.write(b'0'); f.flush()
        f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try: yield
        finally: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def main():
    if sys.version_info[:3] != PYTHON_VERSION: raise RuntimeError('Python 3.14.3 required')
    root = Path(__file__).resolve().parent
    mode = sys.argv[1] if len(sys.argv)>1 else 'launch'
    if mode not in {'install','launch','update','rollback'}: raise ValueError('Invalid action')
    with lock(root):
        state = load_state(root)
        if mode == 'rollback':
            if ask('EZ-FAIR rollback', 'Switch to the previous installed release?'): rollback(root, state)
            return
        current = state.get('current')
        try:
            m = validate(json.loads(read_url(MANIFEST_URL, timeout=5, limit=65536)))
            newer = current is None or m['release'] > current['release']
            if current and m['release'] == current['release'] and m != current:
                raise RuntimeError('Stable release number was reused with different contents')
            if newer and (mode != 'launch' or m['revision'] != state.get('dismissed')):
                approved = current is None or ask('EZ-FAIR update', f'Approved release {m["release"]} is available. Install changed files now?')
                if approved: activate(root, state, m)
                elif mode == 'launch':
                    state['dismissed'] = m['revision']; atomic_json(root / 'state.json', state)
            elif mode == 'update':
                import tkinter as tk
                from tkinter import messagebox
                r=tk.Tk(); r.withdraw(); messagebox.showinfo('EZ-FAIR', 'You are on the current approved release.', parent=r); r.destroy()
        except Exception as exc:
            if current is None: raise
            print('Update unavailable; current release retained:', exc)
            if mode != 'launch': ask('EZ-FAIR update', str(exc), error=True)
        state = load_state(root)
        current = state['current']
        source = source_for(root, current)
        verify_release(source, current)
        exe = venv_python(root, current)
    if mode == 'launch':
        subprocess.run([str(exe), '-E', '-s', str(source / 'polished_gui.py')], cwd=root / 'data', env=app_env(source), check=True)

if __name__ == '__main__':
    try: main()
    except Exception as e:
        print('EZ-FAIR:', e, file=sys.stderr)
        sys.exit(1)
