from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
import tempfile
import time
try:
    import msvcrt
except ImportError:  # not Windows
    msvcrt = None
    import fcntl

ROOT = Path(__file__).resolve().parents[1]
# Everything this machine adds (Python and Node packages, the pinned upstream trees, saved
# styles) lives outside the skill, so a plugin update never loses it. `run.py setup` fills it.
HOME = Path(os.environ.get('PPT_MAKER_HOME') or Path.home() / '.claude' / 'skill-runtimes' / 'ppt-maker')
os.environ['PPT_MAKER_HOME'] = str(HOME)   # engine.mjs reads the same runtime.json
if not (HOME / 'runtime.json').is_file():
    raise RuntimeError(f'PPT Maker runtime is not set up at {HOME}; run: python "{ROOT / "scripts" / "run.py"}" setup')
RUNTIME = json.loads((HOME / 'runtime.json').read_text(encoding='utf-8'))
UPSTREAM = Path(os.environ.get('PPT_MAKER_UPSTREAM') or RUNTIME['upstream'])
STYLES = HOME / 'styles'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(value):
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def file_hash(path):
    return digest(Path(path).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def now():
    return datetime.now(timezone.utc).isoformat()


def workspace(value):
    p = Path(value)
    if not p.is_absolute():
        raise ValueError('workspace must be an absolute project output directory')
    p = p.resolve()
    for protected in (ROOT.resolve(), UPSTREAM.resolve(), HOME.resolve(), Path.home() / '.claude' / 'skills', Path.home() / '.claude' / 'plugins',
                      Path.home() / '.codex' / 'skills', Path.home() / '.codex' / 'plugins' / 'cache'):
        if p == protected or protected in p.parents:
            raise ValueError('Deck output must not be written inside installed code or upstream sources')
    return p


@contextmanager
def locked(path):
    path.mkdir(parents=True, exist_ok=True)
    with open(path / '.ppt-maker.lock','a+b') as stream:
        stream.seek(0); stream.write(b'0'); stream.flush()
        deadline=time.monotonic()+10
        while True:
            try:
                stream.seek(0)
                if msvcrt: msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
                else: fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic()>deadline: raise TimeoutError('Workspace is busy in another PPT Maker operation')
                time.sleep(.1)
        try: yield
        finally:
            stream.seek(0)
            if msvcrt: msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


def required(obj, fields, label):
    if not isinstance(obj, dict):
        raise ValueError(f'{label} must be an object')
    missing = [key for key in fields if key not in obj or obj[key] in ('', None)]
    if missing:
        raise ValueError(f'{label} missing: {", ".join(missing)}')


def write_text(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding='utf-8')
