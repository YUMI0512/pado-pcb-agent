"""Exercise real Codex planning and PCB checks in a temporary EDA session."""
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from inspect_live import EDIT, ROOT, OverviewReplay, replay


def main():
    evidence = ROOT / 'work/pado-live'
    evidence.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe', evidence)
    with TemporaryDirectory(dir=evidence) as temp:
        source = replay['copy_project']('layout-level2-correct', Path(temp))
        project = source.rename(source.with_name('free-routing-test.eprj3'))
        manifest = replay['read'](project)
        manifest['name'] = project.stem
        project.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        with cli.pcb('pado', project) as session:
            def check(name, *extra):
                value = cli.run(name, [sys.executable, '-B', '-X', 'utf8', ROOT / 'outputs/pado.py',
                                       '--session', session, '--eda', cli.eda, '--json', *extra])
                print(name, value['inspection']['status'], value['plan']['rules'], flush=True)
                return value

            line = cli.invoke('insert', session, EDIT, remove=None)
            path = Path(temp) / 'baseline.json'
            before = check('before', '--save', path, '帮我检查一下这块板子，所有走线至少 8 mil，铜到板边至少留 20 mil。')
            assert before == replay['read'](path)
            assert before['plan']['modelUsage']['output_tokens'] and not before['reusedPlan']
            group, = before['groups']
            assert group['primitiveId'] == line
            assert [(i['measuredMil'], i['thresholdMil']) for i in group['issues']] == [(6, 8), (13, 20)]
            assert group['advice']['provider'] == 'Codex CLI'
            single = check('single', '只看走线宽度，不能低于 0.1524 毫米')
            assert single['inspection']['status'] == 'passed' and len(single['inspection']['checks']) == 1
            assert single['inspection']['checks'][0]['thresholdMil'] == 6
            cli.invoke('repair', session, EDIT, remove=line)
            after = check('after', '--recheck', path)
            assert after['inspection']['status'] == 'passed' and after['reusedPlan']
            assert after['comparison']['before'] == 2 and after['comparison']['after'] == 0
            assert after['plan'] == before['plan']
            cli.invoke('switch', session, replay['PCB_SETUP'], schematic=True)
            wrong = check('schematic', '--recheck', path)
            assert wrong['inspection']['status'] == 'pending' and wrong['comparison']['status'] == 'skipped'
    print('PASS', evidence)


if __name__ == '__main__':
    main()
