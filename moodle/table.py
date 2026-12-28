"""Turn downloaded results into results.csv, which GitHub shows as a searchable table.

Usage: python3 table.py <folder with results-*.jsonl> > results.csv
"""
import csv, glob, json, re, sys

rows = [json.loads(line) for f in glob.glob(sys.argv[1] + '/**/*.jsonl', recursive=True) for line in open(f)]
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['Plugin', 'Name', 'Sites', 'Newest listed version', 'Result on Moodle 5.3', 'Detail', 'Commit', 'Repository'])
for r in sorted(rows, key=lambda r: -r['installs']):
    if r['result'] in ('fails to install', 'installs, a file fails'):
        problems = [s for s in r.get('smoke') or [] if 'ERROR' in s or 'Fatal' in s] or [r['install'] if r['install'] != 'ok' else r['lint']]
        found = re.search(r'!!! (.+?) !!!', problems[0], re.S)
        detail = found[1] if found else problems[0]
        more = re.search(r'^!! (?!Error code|Stack|php_ext)(.+)$', problems[0], re.M)
        detail = more[1] if more and 'defective' in detail else detail
    elif r['result'] == 'loads, old calls':
        detail = 'May call ' + ', '.join(f'{n}() in {w[0]}' for n, w in list(r['missing']['functions'].items())[:3])
    else:
        detail = r.get('detail', '')
    detail = re.sub(r'/home/runner/work/upkeep/upkeep/', '', ' '.join(detail.split()))[:220]
    commit = (r.get('version') or {}).get('commit', '')
    out.writerow([r['component'], r['name'], r['installs'], r['max'], r['result'], detail, commit, r['repo']])
