"""Live EDA integration test. Only the temporary project copy is edited."""
import json
import runpy
import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
replay = runpy.run_path(str(ROOT / 'docs/replay-acceptance.py'))
OVERVIEW = ROOT / 'outputs/pcb-overview.js'
SETUP = """
if ((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName !== 'sensor-sandbox')
    throw new Error('Unexpected test project');
const connector = (await eda.pcb_PrimitiveComponent.getAll()).find(c => c.getState_Designator() === 'J1');
await eda.pcb_PrimitiveComponent.modify(connector.getState_PrimitiveId(), {designator:'CN7'});
await eda.pcb_PrimitiveLine.create('', 2, 320, 230, 420, 230, 7);
await eda.pcb_Document.setCanvasOrigin(75, 95);
return await eda.pcb_Document.save();
"""


class OverviewReplay(replay['Replay']):
    def invoke(self, evidence, session, source, **args):
        # Local EDA can time out if the first invoke races headless startup.
        if evidence.endswith('.focus'):
            time.sleep(6)
        return super().invoke(evidence, session, source, **args)


def main():
    evidence = ROOT / 'work/overview-live'
    evidence.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe', evidence)
    with TemporaryDirectory(dir=evidence) as temp:
        source = replay['copy_project']('layout-level2-correct', Path(temp))
        project = source.rename(source.with_name('sensor-sandbox.eprj3'))
        manifest = replay['read'](project)
        manifest['name'] = project.stem
        project.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        with cli.pcb('setup', project) as session:
            saved = cli.invoke('edit-copy', session, SETUP)
            assert saved
        # Allow EDA to release the previous headless window before reopening the same folder.
        time.sleep(5)
        with cli.pcb('reopen', project) as session:
            value = cli.grade('overview', session, OVERVIEW)
            assert value['status'] == 'read' and value['project'] == project.stem
            assert value['pcb']['name'] == 'PCB1' and 'total' not in value
            assert value['canvasOrigin'] == {'x': 75, 'y': 95}
            assert sorted(c['reference'] for c in value['components']) == ['CN7', 'D1', 'R1']
            assert value['networks'] == ['GND', 'LED_A', 'VCC']
            assert value['copperLines'] == dict(count=16, byLayer={'1': 15, '2': 1}, minWidth=7, maxWidth=18)
            assert value['outlinePaths'] == [[0, 0, 'L', 0, 900, 1400, 900, 1400, 0, 0, 0]]
            legacy = cli.grade('legacy', session)
            assert legacy['status'] == 'pending' and legacy['total'] is None and 'J1' in legacy['reason']
            active = cli.invoke('switch', session, replay['PCB_SETUP'], schematic=True)
            result = cli.grade('schematic', session, OVERVIEW)
            assert result['status'] == 'pending' and 'total' not in result
            after = cli.invoke('after', session, 'return await eda.dmt_SelectControl.getCurrentDocumentInfo();')
            assert after['tabId'] == active['tabId']
    print('PASS', evidence)


if __name__ == '__main__':
    main()
