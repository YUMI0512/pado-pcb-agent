"""Live diagnosis on a temporary board. The first call requires a working Codex CLI."""
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from inspect_live import EDIT, ROOT, OverviewReplay, replay


def main():
    evidence = ROOT / 'work/diagnose-live'
    evidence.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe', evidence)
    with TemporaryDirectory(dir=evidence) as temp:
        source = replay['copy_project']('layout-level2-correct', Path(temp))
        project = source.rename(source.with_name('free-routing-test.eprj3'))
        manifest = replay['read'](project)
        manifest['name'] = project.stem
        project.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        with cli.pcb('diagnose', project) as session:
            def check(name, *extra, width='10', edge='25'):
                value = cli.run(name, [sys.executable, '-B', '-X', 'utf8', ROOT / 'outputs/diagnose-pcb.py',
                                       '--session', session, '--eda', cli.eda, '--width-mil', width,
                                       '--edge-mil', edge, '--json', *extra])
                print(name, value['inspection']['status'], value.get('comparison'), flush=True)
                return value

            line = cli.invoke('insert', session, EDIT, remove=None)
            path = Path(temp) / 'baseline.json'
            before = check('before', '--save', path)
            assert before == replay['read'](path)
            group, = before['groups']
            assert group['primitiveId'] == line and len(group['issues']) == 2
            print(group['advice'], flush=True)
            relaxed = check('relaxed', '--previous', path, width='6', edge='13')
            assert relaxed['comparison']['status'] == 'skipped' and not relaxed['groups']
            fallback = check('fallback', '--previous', path, '--codex', 'nonexistent-test-codex.exe')
            assert fallback['groups'][0]['advice']['provider'] == 'template'
            assert all(c['state'] == 'remaining' for c in fallback['comparison']['changes'])
            cli.invoke('repair', session, EDIT, remove=line)
            after = check('after', '--previous', path)
            assert not after['groups'] and after['inspection']['status'] == 'passed'
            assert after['comparison']['before'] == 2 and after['comparison']['after'] == 0
            cli.invoke('switch', session, replay['PCB_SETUP'], schematic=True)
            wrong = check('schematic', '--previous', path)
            assert wrong['inspection']['status'] == 'pending' and wrong['comparison']['status'] == 'skipped'
            assert group['advice']['provider'] == 'Codex CLI' and group['advice']['modelUsage']['output_tokens']
    print('PASS', evidence)


if __name__ == '__main__':
    main()
