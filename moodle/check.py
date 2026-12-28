#!/usr/bin/env python3
"""Install stalled Moodle plugins, one at a time, on a current Moodle and record what breaks.

Usage: check.py MOODLE_DIR SHARD SHARDS OUT   (Moodle is already installed; database "moodle", template "moodle_tpl")
"""
import json, os, re, shutil, subprocess, sys

MOODLE, SHARD, SHARDS, OUT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = MOODLE + '/public' if os.path.isdir(MOODLE + '/public') else MOODLE
MIN = int(os.environ.get('MIN_INSTALLS', '100'))
plugins = json.load(open(HERE + '/plugins.json'))
known = {p['component']: p for p in plugins}
mine = [p for p in plugins if (p['installs'] or 0) >= MIN][SHARD::SHARDS]
only = [c for c in os.environ.get('ONLY', '').split() if c]
fork = os.environ.get('FORK', '')
if only:
    mine = [known[c] for c in only][SHARD::SHARDS]
if fork:  # Try a fix: use this owner's copy, on the branch moodle-5.3.
    mine = [dict(p, repo=f"https://github.com/{fork}/{p['repo'].rstrip('/').split('/')[-1]}", ref='moodle-5.3') for p in mine]


def sh(cmd, timeout=300, cwd=None):
    try:
        r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT='0'))
        return r.returncode, r.stdout.decode('utf8', 'replace')
    except subprocess.TimeoutExpired:
        return 124, 'timed out'


types = json.loads(sh(['php', HERE + '/types.php', MOODLE])[1].strip().splitlines()[-1])


def reset():
    sh(['dropdb', '--if-exists', '--force', 'moodle'])
    sh(['createdb', '-T', 'moodle_tpl', 'moodle'])
    for d in ('cache', 'localcache', 'muc', 'temp'):
        shutil.rmtree(os.environ['MOODLEDATA'] + '/' + d, ignore_errors=True)


def release_number(branch):
    """Sort MOODLE_39_STABLE before MOODLE_310_STABLE and MOODLE_405_STABLE."""
    n = re.search(r'\d+', branch)[0]
    return int(n[0]) * 100 + int(n[1:])


def number(path):
    try:
        return int(re.search(r'->version\s*=\s*(\d+)', open(path + '/version.php', errors='replace').read())[1])
    except (OSError, TypeError):
        return 0


def place(plugin, placed, depth=0):
    """Clone a plugin and the plugins it depends on. Returns (version facts, problem)."""
    kind, name = plugin['component'].split('_', 1)
    if kind not in types:
        return None, f'no plugin type "{kind}" on this Moodle'
    dest = types[kind] + '/' + name
    if os.path.exists(dest):
        return None, 'already in Moodle core'
    code, out = sh(['git', 'clone', '-q', '--depth', '1', '--recurse-submodules', '--shallow-submodules',
                    *(['-b', plugin['ref']] if 'ref' in plugin else []), plugin['repo'], dest], 180)
    if code:
        shutil.rmtree(dest, ignore_errors=True)
        return None, 'clone failed: ' + out.strip()[-200:]
    # The default branch is sometimes years behind the release branch. Use whichever has the higher version.
    heads = [] if 'ref' in plugin else re.findall(r'refs/heads/(\S+)', sh(['git', 'ls-remote', '--heads', plugin['repo']], 60)[1])
    stable = sorted((h for h in heads if re.fullmatch(r'MOODLE_\d+_STABLE', h)), key=release_number)[-1:]
    for branch in {b for b in stable + [plugin.get('branch')] if b in heads}:
        other = dest + '.other'
        if sh(['git', 'clone', '-q', '--depth', '1', '-b', branch, plugin['repo'], other], 180)[0] == 0 and number(other) > number(dest):
            shutil.rmtree(dest); shutil.move(other, dest)
        shutil.rmtree(other, ignore_errors=True)
    placed.append(dest)
    # Some repositories keep the plugin in a subfolder.
    if not os.path.exists(dest + '/version.php'):
        for base, dirs, files in os.walk(dest):
            if 'version.php' in files and plugin['component'] in open(base + '/version.php', errors='replace').read():
                shutil.move(base, dest + '.tmp'); shutil.rmtree(dest); shutil.move(dest + '.tmp', dest)
                break
        else:
            return None, 'no version.php in the repository'
    code, out = sh(['php', HERE + '/version.php', dest + '/version.php', MOODLE])
    try:
        facts = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None, 'version.php: ' + out.strip()[-300:]
    facts['commit'] = sh(['git', '-C', dest, 'log', '-1', '--format=%h %cs'])[1].strip()
    for dep in (facts.get('dependencies') or {}):
        k, n = dep.split('_', 1) if '_' in dep else ('mod', dep)
        if k in types and not os.path.exists(f'{types[k]}/{n}') and dep in known and depth < 3:
            place(known[dep], placed, depth + 1)
    return facts, None


def check(p):
    row = {k: p[k] for k in ('component', 'name', 'max', 'installs', 'downloads90', 'released', 'repo')}
    placed = []
    try:
        facts, problem = place(p, placed)
        row['version'] = facts
        if problem:
            row['result'], row['detail'] = 'not checked', problem
            return row
        dest = placed[0]
        files = sh(['find', dest, '-name', '*.php', '-not', '-path', '*/vendor/*', '-not', '-path', '*/node_modules/*', '-not', '-path', '*/tests/*'])[1].split('\n')
        lint = sh(['bash', '-c', 'find "$1" -name "*.php" -not -path "*/vendor/*" -not -path "*/tests/*" -print0 | xargs -0 -n 40 -P 4 '
                   'php -d display_errors=1 -d error_reporting=-1 -l 2>&1 | grep -v "^No syntax errors" | grep -v "^$" | head -20', '_', dest])[1]
        row['lint'] = lint.replace(dest + '/', '').strip()[:1500]
        row['files'] = len(files)
        row['branch'] = sh(['git', '-C', dest, 'branch', '--show-current'])[1].strip()
        row['has_tests'] = os.path.isdir(dest + '/tests')
        row['missing'] = json.loads(sh(['php', '-d', 'memory_limit=2G', HERE + '/calls.php', MOODLE, dest])[1].strip().splitlines()[-1])
        reset()
        code, out = sh(['php', MOODLE + '/admin/cli/upgrade.php', '--non-interactive', '--allow-unstable'], 400)
        row['install'] = 'ok' if code == 0 else out.replace(WEB + '/', '').replace(MOODLE + '/', '').strip()[-1500:]
        if code == 0:
            bad = [b for b in re.findall(r'(?:PHP )?(?:Fatal error|Warning|Deprecated|Notice):[^\n]*|Exception - [^\n]*|\+\+ [^\n]*\+\+', out) if 'Success' not in b]
            row['install_notes'] = [b.replace(WEB + '/', '')[:300] for b in bad[:8]]
            code, out = sh(['php', HERE + '/smoke.php', MOODLE, p['component']], 300)
            row['smoke'] = [] if code == 0 and not out.strip() else out.replace(WEB + '/', '').replace(MOODLE + '/', '').strip()[-1800:].split('\n')[-14:]
        if 'Dependencies check failed' in row['install']:
            row['result'] = 'needs another plugin'
        elif row['install'] != 'ok':
            row['result'] = 'fails to install'
        elif 'Parse error' in row['lint'] or any('ERROR' in s or 'Fatal' in s for s in row.get('smoke', [])):
            row['result'] = 'installs, a file fails'
        elif row['missing']['functions'] or row['missing']['classes']:
            row['result'] = 'loads, old calls'
        else:
            row['result'] = 'loads'
    except Exception as e:  # One bad repository must not stop the run.
        row['result'], row['detail'] = 'not checked', f'{type(e).__name__}: {e}'[:300]
    finally:
        for d in placed:
            shutil.rmtree(d, ignore_errors=True)
    return row


with open(OUT, 'a') as out:
    for n, p in enumerate(mine):
        row = check(p)
        out.write(json.dumps(row, ensure_ascii=False) + '\n'); out.flush()
        why = row.get('detail') or (row.get('install') if row.get('install') != 'ok' else '') or row.get('missing') or ''
        print(f"{n + 1}/{len(mine)} {row['result']:20} {p['component']} ({p['installs']}) {str(why)[-160:]!r}", flush=True)
