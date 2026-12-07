#!/usr/bin/env python3
"""RFP Response Checker Plus launcher: sets up this machine's private runtime and runs the workbench in it.

    python run.py check                                        is the runtime ready? (JSON, exit 0 when it is)
    python run.py setup                                        create or repair the runtime (network; a minute or two)
    python run.py --workspace DIR --action ACTION [--input request.json]

Standard library only, so any Python 3.10+ can start it. Everything it installs goes to
~/.claude/skill-runtimes/rfp-response-checker-plus (override: RFP_CHECKER_HOME), never into the
skill itself: a Python venv and the three pinned upstream repositories this workflow was built
from. Those repositories are downloaded from their own GitHub pages at fixed commits; this skill
does not carry copies of them. A machine without Malgun Gothic (macOS, Linux) also gets Noto Sans KR
for Korean PDF export.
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
# Korean PDF font for machines without Malgun Gothic. Kept out of SPEC so Windows runtimes stay valid.
MALGUN = Path('C:/Windows/Fonts/malgun.ttf')
FONT = HOME / 'fonts' / 'NotoSansKR-Regular.ttf'
FONT_URL = 'https://raw.githubusercontent.com/google/fonts/1c96438dec81b2b5078557d91315e31fb29b9462/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf'
FONT_SHA256 = '194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252'
FONTTOOLS = 'fonttools==4.69.1'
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


def pip_install(*packages):
    uv = shutil.which('uv')
    if uv: run([uv, 'pip', 'install', '--python', venv_python(), *packages])
    else: run([venv_python(), '-m', 'pip', 'install', '--disable-pip-version-check', *packages])


def need_font():
    return not MALGUN.is_file() and not FONT.is_file()


def fetch_font():
    say('  downloading Noto Sans KR')
    with urllib.request.urlopen(FONT_URL, timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        raise SystemExit('Noto Sans KR: the downloaded file does not match its pinned hash')
    pip_install(FONTTOOLS)
    FONT.parent.mkdir(parents=True, exist_ok=True)
    variable, partial = FONT.with_name('variable.ttf'), FONT.with_name('partial.ttf')
    variable.write_bytes(data)
    # ReportLab ignores variation axes and would draw the default Thin weight, so fix it at Regular.
    run([venv_python(), '-m', 'fontTools.varLib.instancer', variable, 'wght=400', '-o', partial], stdout=sys.stderr)
    partial.replace(FONT)
    variable.unlink()


def setup():
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required to set up RFP Response Checker Plus')
    HOME.mkdir(parents=True, exist_ok=True)
    say(f'[1/3] Python packages -> {HOME / "venv"}')
    if not venv_python().is_file():
        uv = shutil.which('uv')
        if uv: run([uv, 'venv', '--python', sys.executable, HOME / 'venv'])
        else: run([sys.executable, '-m', 'venv', HOME / 'venv'])
    pip_install(*PY_PACKAGES)
    say('[2/3] Pinned upstream references')
    for item in UPSTREAM:
        fetch_upstream(*item)
    say('[3/3] Korean PDF font')
    if need_font(): fetch_font()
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
    if need_font(): missing.append('Korean PDF font')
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
