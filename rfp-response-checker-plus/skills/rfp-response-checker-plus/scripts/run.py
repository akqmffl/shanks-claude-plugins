#!/usr/bin/env python3
"""RFP Response Checker Plus launcher: sets up this machine's private runtime and runs the workbench in it.

    python run.py check                                        is the runtime ready? (JSON, exit 0 when it is)
    python run.py setup                                        create or repair the runtime (network; a minute or two)
    python run.py --workspace DIR --action ACTION [--input request.json]

Standard library only, so any Python 3.10+ can start it. Everything it installs goes to
~/.claude/skill-runtimes/rfp-response-checker-plus (override: RFP_CHECKER_HOME), never into the
skill itself: a Python venv and the three pinned upstream repositories this workflow was built
from. Those repositories are downloaded from their own GitHub pages at fixed commits; this skill
does not carry copies of them.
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

NAME = 'rfp-response-checker-plus'
ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get('RFP_CHECKER_HOME') or Path.home() / '.claude' / 'skill-runtimes' / NAME)
WINDOWS = os.name == 'nt'

PY_PACKAGES = ['pypdf==6.10.0', 'pypdfium2==5.14.0', 'pillow==13.0.0', 'python-docx==1.2.0', 'openpyxl==3.1.5',
               'reportlab==4.4.9', 'xlrd==2.0.2']
# dir under <HOME>/vendor, GitHub owner/repo, pinned commit. File hashes are checked against SOURCE.json.
UPSTREAM = [
    ('aymenfurter--rfp-agent', 'aymenfurter/rfp-agent', '21768339697512632e98ebee46e5eb776e39733a'),
    ('aniket-work--autonomous-rfp-agent', 'aniket-work/autonomous-rfp-agent', 'b8a1564fda0888592829fc62856478d47b53d702'),
    ('Satyapraveenv--ai-rfp-response-generator', 'Satyapraveenv/ai-rfp-response-generator', '8037670d9327e5428be813d4adc244b11d9737ad'),
]
SPEC = hashlib.sha256(json.dumps([PY_PACKAGES, UPSTREAM], sort_keys=True).encode()).hexdigest()[:16]


def venv_python():
    return HOME / 'venv' / ('Scripts/python.exe' if WINDOWS else 'bin/python')


def say(text):
    print(text, file=sys.stderr, flush=True)


def run(cmd, **kw):
    say('  $ ' + ' '.join(str(c) for c in cmd))
    done = subprocess.run([str(c) for c in cmd], **kw)
    if done.returncode:
        raise SystemExit(f'setup step failed ({done.returncode}): {cmd[0]}')


def pinned_files(repo):
    source = json.loads((ROOT / 'SOURCE.json').read_text(encoding='utf-8'))
    return {f['path']: f['sha256'] for r in source['repositories'] if r['repository'] == repo for f in r['files']}


def fetch_upstream(folder, repo, commit):
    dest = HOME / 'vendor' / folder
    marker = dest / '.pinned'
    if marker.is_file() and marker.read_text(encoding='utf-8').strip() == commit:
        return
    say(f'  downloading {repo}@{commit[:10]}')
    with urllib.request.urlopen(f'https://codeload.github.com/{repo}/zip/{commit}', timeout=120) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    expected, found = pinned_files(repo), {}
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for item in archive.infolist():
        parts = Path(item.filename).parts[1:]          # drop GitHub's "<repo>-<commit>/" folder
        if not parts or item.is_dir() or '..' in parts:
            continue
        data = archive.read(item)
        target = dest.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        found['/'.join(parts)] = hashlib.sha256(data).hexdigest()
    if found != expected:
        shutil.rmtree(dest)
        raise SystemExit(f'{repo}@{commit[:10]}: downloaded files do not match the hashes pinned in SOURCE.json')
    marker.write_text(commit + '\n', encoding='utf-8')


def setup():
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required to set up RFP Response Checker Plus')
    HOME.mkdir(parents=True, exist_ok=True)
    say(f'[1/2] Python packages -> {HOME / "venv"}')
    uv = shutil.which('uv')
    if not venv_python().is_file():
        if uv: run([uv, 'venv', '--python', sys.executable, HOME / 'venv'])
        else: run([sys.executable, '-m', 'venv', HOME / 'venv'])
    if uv: run([uv, 'pip', 'install', '--python', venv_python(), *PY_PACKAGES])
    else: run([venv_python(), '-m', 'pip', 'install', '--disable-pip-version-check', *PY_PACKAGES])
    say('[2/2] Pinned upstream references')
    for item in UPSTREAM:
        fetch_upstream(*item)
    runtime = dict(spec=SPEC, python=str(venv_python()), vendor=str(HOME / 'vendor'))
    (HOME / 'runtime.json').write_text(json.dumps(runtime, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(check(), ensure_ascii=False))


def check():
    missing = []
    runtime = {}
    try: runtime = json.loads((HOME / 'runtime.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): missing.append('runtime.json')
    if runtime and runtime.get('spec') != SPEC: missing.append('runtime is from an older version of this skill')
    if not venv_python().is_file(): missing.append('python venv')
    for folder, _, commit in UPSTREAM:
        marker = HOME / 'vendor' / folder / '.pinned'
        if not marker.is_file() or marker.read_text(encoding='utf-8').strip() != commit: missing.append('vendor ' + folder)
    return dict(ready=not missing, missing=missing, home=str(HOME), skill=str(ROOT), vendor=str(HOME / 'vendor'),
                fix='' if not missing else f'python "{Path(__file__).resolve()}" setup')


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__); return 0
    if argv[0] == 'setup':
        setup(); return 0
    state = check()
    if argv[0] == 'check':
        print(json.dumps(state, ensure_ascii=False)); return 0 if state['ready'] else 1
    if not state['ready']:
        print(json.dumps(dict(error='RuntimeNotReady', message='RFP Response Checker Plus runtime is not set up on this machine', **state), ensure_ascii=False)); return 2
    env = dict(os.environ, RFP_CHECKER_HOME=str(HOME), PYTHONUTF8='1')
    return subprocess.run([str(venv_python()), '-X', 'utf8', '-B', str(ROOT / 'scripts' / 'workbench.py'), *argv], env=env).returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
