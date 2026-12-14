"""Live test on a temporary, unregistered EDA project. Run from the repository root."""
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from overview_live import ROOT, OverviewReplay, replay

EDIT = """
if ((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName !== 'free-routing-test')
    throw new Error('Unexpected test project');
const old = __CLI__.args.remove;
if (old && !(await eda.pcb_PrimitiveLine.delete([old]))) throw new Error('Cannot replace test line');
const y = old ? 30 : 16;
const line = await eda.pcb_PrimitiveLine.create('', 2, 320, y, 420, y, old ? 10 : 6);
if (!line || !(await eda.pcb_Document.setCanvasOrigin(75,95)) || !(await eda.pcb_Document.save()))
    throw new Error('Cannot save test line');
return line.getState_PrimitiveId();
"""


def main():
    evidence = ROOT / 'work/inspect-live'
    evidence.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe', evidence)
    with TemporaryDirectory(dir=evidence) as temp:
        source = replay['copy_project']('layout-level2-correct', Path(temp))
        project = source.rename(source.with_name('free-routing-test.eprj3'))
        manifest = replay['read'](project)
        manifest['name'] = project.stem
        project.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        with cli.pcb('free', project) as session:
            def check(name, *flags):
                value = cli.run(name, [sys.executable, '-B', '-X', 'utf8', ROOT / 'outputs/inspect-pcb.py',
                                       '--session', session, '--eda', cli.eda, *flags])
                print(name, value['status'], value.get('reason', ''), flush=True)
                assert 'total' not in value
                return value

            both = ('--width-mil', '10', '--edge-mil', '25')
            line = cli.invoke('insert', session, EDIT, remove=None)
            before = check('before', *both)
            assert before['project'] == project.stem and before['violationCount'] == 2
            assert before['status'] == 'violated'
            width, edge = before['checks']
            for row, kind, measured, limit in [(width, 'min_trace_width', 6, 10),
                                                (edge, 'copper_to_board_edge', 13, 25)]:
                assert row['type'] == kind and row['status'] == 'violated'
                issue, = row['violations']
                assert issue['primitiveId'] == line and issue['layer'] == 2
                assert issue['measuredMil'] == measured and issue['thresholdMil'] == limit
                assert issue['start']['canvasMil'] == {'x': 245, 'y': -79}
            assert 'nearestEdge' not in width['violations'][0] and edge['violations'][0]['nearestEdge']
            relaxed = check('relaxed', '--width-mil', '6', '--edge-mil', '13')
            assert relaxed['status'] == 'passed'
            for name, flag in [('width', '--width-mil'), ('edge', '--edge-mil')]:
                single = check(name, flag, '14')
                assert single['violationCount'] == 1 and len(single['checks']) == 1
            cli.invoke('repair', session, EDIT, remove=line)
            after = check('after', *both)
            assert after['status'] == 'passed' and after['violationCount'] == 0
            assert [r['minimumMeasuredMil'] for r in after['checks']] == [10, 25]
            cli.invoke('remove-outline', session, """
const paths = await eda.pcb_PrimitivePolyline.getAll(undefined, 11);
return await eda.pcb_PrimitivePolyline.delete([paths[0].getState_PrimitiveId()]);
""")
            partial = check('partial', '--width-mil', '12', '--edge-mil', '25')
            assert partial['status'] == 'pending' and partial['violationCount'] == 1
            assert [r['status'] for r in partial['checks']] == ['violated', 'pending']
            cli.invoke('switch', session, replay['PCB_SETUP'], schematic=True)
            wrong = check('schematic', *both)
            assert wrong['status'] == 'pending' and 'PCB' in wrong['reason']
    print('PASS', evidence)


if __name__ == '__main__':
    main()
