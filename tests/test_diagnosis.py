"""Offline checks using archived, real inspection data and explicit negative cases."""
import json
import runpy
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
api = runpy.run_path(str(ROOT / 'outputs/diagnose-pcb.py'))
compare = api['compare']


def load(key):
    check = json.loads((ROOT / 'docs/inspect-evidence' / (key + '.json')).read_bytes())
    return dict(sessionKey='local', inspection=check, groups=api['groups_for'](check))


before, after = load('before'), load('after')
assert len(before['groups']) == 1 and len(before['groups'][0]['issues']) == 2
assert all(c['state'] == 'new' for c in compare(after, before)['changes'])
assert all(c['state'] == 'absent' for c in compare(before, after)['changes'])
assert compare(before, load('partial'))['status'] == 'skipped'
assert compare(before, load('relaxed'))['status'] == 'skipped'
assert compare(before, dict(after, sessionKey='another'))['status'] == 'skipped'
other = deepcopy(after)
other['inspection']['pcb']['uuid'] = 'another'
assert compare(before, other)['status'] == 'skipped'
assert compare({}, after)['status'] == 'skipped'
split = deepcopy(before['inspection'])
split['checks'][1]['violations'][0]['primitiveId'] = 'different'
assert len(api['groups_for'](split)) == 2
for name in ['before', 'after', 'partial', 'schematic', 'width', 'edge']:
    report = load(name)
    report['comparison'] = compare(before, report)
    assert api['render'](report).endswith(api['SCOPE'])
original = api['tutor']['generate_hints']
try:
    api['tutor']['generate_hints'] = lambda *args: ({'why':'全板通过','how':'直接打样'}, {})
    assert api['advise'](before['groups'][0], 'stub')['provider'] == 'template'
finally:
    api['tutor']['generate_hints'] = original
print('PASS')
