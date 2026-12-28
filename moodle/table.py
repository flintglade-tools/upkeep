"""Turn downloaded results into results.csv, which GitHub shows as a searchable table.

Usage: python3 table.py <folder with results-*.jsonl> [README.md] > results.csv
"""
import csv, glob, json, re, sys

rows = [json.loads(line) for f in glob.glob(sys.argv[1] + '/**/*.jsonl', recursive=True) for line in open(f)]
# Read by hand: the error came from the way the check works, or from another plugin.
READ = {
    'mod_hvp': ('loads', ''),
    'mod_studentquiz': ('loads', 'One file is only for versions before Moodle 4.3'),
    'block_autoattend': ('not checked', 'The repository leaves out some files'),
    'tool_imageoptimize': ('not checked', 'The repository leaves out some files'),
    'mod_openmeetings': ('not checked', 'The repository has no finished version.php'),
    'webservice_xmlrpc': ('not checked', 'Needs the PHP extension xmlrpc'),
    'local_purgequestioncategory': ('not checked', 'The repository now holds qbank_purgecategory'),
    'local_moofactory_notification': ('needs another plugin', 'format_moofactory'),
    'assignsubmission_helixassign': ('needs another plugin', 'mod_helixmedia, which fails to install'),
    'assignfeedback_helixfeedback': ('needs another plugin', 'mod_helixmedia, which fails to install'),
}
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
    if r['component'] in READ:
        r['result'], detail = READ[r['component']]
    detail = re.sub(r'/home/runner/work/upkeep/upkeep/', '', ' '.join(detail.split()))[:220]
    commit = (r.get('version') or {}).get('commit', '')
    out.writerow([r['component'], r['name'], r['installs'], r['max'], r['result'], detail, commit, r['repo']])

if len(sys.argv) > 2:  # Put the most used plugins in the README too.
    top = ['| Plugin | Sites | Listed up to | On Moodle 5.3 |', '| --- | ---: | --- | --- |']
    for r in sorted(rows, key=lambda r: -r['installs']):
        if r['installs'] >= 1000:
            result = READ.get(r['component'], [r['result']])[0]
            top.append(f"| [{r['name'].replace('|', '/').strip()}]({r['repo']}) | {r['installs']:,} | {r['max']} | {result} |")
    text = open(sys.argv[2]).read()
    text = re.sub(r'(?s)\| Plugin \|.*?(?=\n\n|\Z)', lambda m: '\n'.join(top), text)
    open(sys.argv[2], 'w').write(text)
