#!/usr/bin/env python3
"""PPT Maker launcher: sets up this machine's private runtime and runs the workbench in it.

    python run.py check                  is the runtime ready? (JSON, exit 0 when it is)
    python run.py setup                  create or repair the runtime (network; a few minutes)
    python run.py <request.json>         run one workbench action: {workspace, action, data}

Standard library only, so any Python 3.10+ can start it. Everything it installs goes to
~/.claude/skill-runtimes/ppt-maker (override: PPT_MAKER_HOME), never into the skill itself:
a Python venv, the Node packages, the three pinned upstream repositories and saved styles.
The upstream repositories are downloaded from their own GitHub pages at fixed commits; this
skill does not carry copies of them.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

NAME = 'ppt-maker'
ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get('PPT_MAKER_HOME') or Path.home() / '.claude' / 'skill-runtimes' / NAME)
WINDOWS = os.name == 'nt'

PY_PACKAGES = ['lxml==6.1.1', 'openpyxl==3.1.5', 'python-docx==1.2.0', 'python-pptx==1.0.2', 'pdfplumber==0.11.9']
NODE_PACKAGES = {'pptxgenjs': '4.0.1', 'playwright': '1.62.1'}
# dir under <HOME>/upstream, GitHub owner/repo, pinned commit, digest of the tree at that commit.
UPSTREAM = [
    ('Phlegonlabs--Powerpoint-fancy-design', 'Phlegonlabs/Powerpoint-fancy-design',
     'd6167dbc5d1ee9a0f3b2b90b399156322e9178ae',
     '4212ad5d804645818ebec4daa090c240a002c5ff6f00d9ae05b4e1bbbcd54de6'),
    ('Kuneosu--make-slide', 'Kuneosu/make-slide',
     '3b58beb0f0409889866dd4c18b1736cb9878a4ad',
     'eb5822fdbc3fde17fb20f65d7b895b0bc3f21effce7fc169bbbec449aebcf7e9'),
    ('ningzimu--codex-ppt-skill', 'ningzimu/codex-ppt-skill',
     '85d4e629275e6c5793a33801d29b364383ea4c1e',
     '1a2ea598419bcb2b27a74913026b338be4f632704a647a672ffaddc9e6606fae'),
]
SPEC = hashlib.sha256(json.dumps([PY_PACKAGES, NODE_PACKAGES, UPSTREAM], sort_keys=True).encode()).hexdigest()[:16]


def venv_python():
    return HOME / 'venv' / ('Scripts/python.exe' if WINDOWS else 'bin/python')


def say(text):
    print(text, file=sys.stderr, flush=True)


def run(cmd, **kw):
    say('  $ ' + ' '.join(str(c) for c in cmd))
    done = subprocess.run([str(c) for c in cmd], **kw)
    if done.returncode:
        raise SystemExit(f'setup step failed ({done.returncode}): {cmd[0]}')


def tree_digest(folder):
    """One hash for a whole tree: sorted relative path + content hash of every file."""
    h = hashlib.sha256()
    for f in sorted(p for p in folder.rglob('*') if p.is_file() and p.name != '.pinned'):
        h.update(f.relative_to(folder).as_posix().encode() + b'\0' + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def fetch_upstream(folder, repo, commit, expected):
    dest = HOME / 'upstream' / folder
    marker = dest / '.pinned'
    if marker.is_file() and marker.read_text(encoding='utf-8').strip() == commit:
        return
    url = f'https://codeload.github.com/{repo}/zip/{commit}'
    say(f'  downloading {repo}@{commit[:10]}')
    with urllib.request.urlopen(url, timeout=120) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for item in archive.infolist():
        parts = Path(item.filename).parts[1:]          # drop GitHub's "<repo>-<commit>/" folder
        if not parts or item.is_dir() or '..' in parts:
            continue
        target = dest.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(item))
    found = tree_digest(dest)
    if expected and found != expected:
        shutil.rmtree(dest)
        raise SystemExit(f'{repo}@{commit[:10]}: downloaded tree does not match the pinned digest')
    marker.write_text(commit + '\n', encoding='utf-8')
    return found


def setup():
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required to set up PPT Maker')
    node, npm = shutil.which('node'), shutil.which('npm')
    if not node or not npm:
        raise SystemExit('Node.js 18+ (node and npm on PATH) is required: https://nodejs.org')
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / 'styles').mkdir(exist_ok=True)
    say(f'[1/4] Python packages -> {HOME / "venv"}')
    uv = shutil.which('uv')
    if not venv_python().is_file():
        if uv: run([uv, 'venv', '--python', sys.executable, HOME / 'venv'])
        else: run([sys.executable, '-m', 'venv', HOME / 'venv'])
    if uv: run([uv, 'pip', 'install', '--python', venv_python(), *PY_PACKAGES])
    else: run([venv_python(), '-m', 'pip', 'install', '--disable-pip-version-check', *PY_PACKAGES])
    say('[2/4] Node packages')
    (HOME / 'package.json').write_text(json.dumps(dict(name='ppt-maker-runtime', private=True, dependencies=NODE_PACKAGES), indent=2) + '\n', encoding='utf-8')
    run([npm, 'install', '--no-audit', '--no-fund', '--loglevel=error'], cwd=HOME)
    say('[3/4] Headless Chromium for layout measurement')
    run([node, HOME / 'node_modules' / 'playwright' / 'cli.js', 'install', 'chromium-headless-shell'], cwd=HOME)
    say('[4/4] Pinned upstream design sources')
    for item in UPSTREAM:
        fetch_upstream(*item)
    runtime = dict(spec=SPEC, python=str(venv_python()), node=node, node_modules=str(HOME / 'node_modules'),
                   chromium=os.environ.get('PPT_MAKER_CHROMIUM') or None, upstream=str(HOME / 'upstream'), styles=str(HOME / 'styles'))
    (HOME / 'runtime.json').write_text(json.dumps(runtime, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(check(), ensure_ascii=False))


def check():
    missing = []
    runtime = {}
    try: runtime = json.loads((HOME / 'runtime.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): missing.append('runtime.json')
    if runtime and runtime.get('spec') != SPEC: missing.append('runtime is from an older version of this skill')
    if not venv_python().is_file(): missing.append('python venv')
    for name in NODE_PACKAGES:
        if not (HOME / 'node_modules' / name / 'package.json').is_file(): missing.append('node package ' + name)
    for folder, _, commit, _ in UPSTREAM:
        marker = HOME / 'upstream' / folder / '.pinned'
        if not marker.is_file() or marker.read_text(encoding='utf-8').strip() != commit: missing.append('upstream ' + folder)
    if runtime.get('node') and not Path(runtime['node']).is_file(): missing.append('node')
    powerpoint = bool(WINDOWS and any(Path(os.environ.get(v, 'C:/none'), 'Microsoft Office/root/Office16/POWERPNT.EXE').is_file()
                                      for v in ('ProgramFiles', 'ProgramFiles(x86)')))
    return dict(ready=not missing, missing=missing, home=str(HOME), skill=str(ROOT),
                powerpoint_found=powerpoint, fix='' if not missing else f'python "{Path(__file__).resolve()}" setup')


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__); return 0
    if argv[0] == 'setup':
        setup(); return 0
    state = check()
    if argv[0] == 'check':
        print(json.dumps(state, ensure_ascii=False)); return 0 if state['ready'] else 1
    if not state['ready']:
        print(json.dumps(dict(error='RuntimeNotReady', message='PPT Maker runtime is not set up on this machine', **state), ensure_ascii=False)); return 2
    env = dict(os.environ, PPT_MAKER_HOME=str(HOME), PYTHONUTF8='1')
    return subprocess.run([str(venv_python()), '-X', 'utf8', '-B', str(ROOT / 'scripts' / 'workbench.py'), *argv], env=env).returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
