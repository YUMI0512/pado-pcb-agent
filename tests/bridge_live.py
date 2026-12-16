"""Run the extension core in EDA command space against a real loopback bridge."""
import json
import runpy
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from inspect_live import EDIT, ROOT, OverviewReplay, replay

sys.path.insert(0, str(ROOT / 'outputs'))
from pado_bridge import Bridge

CORE = runpy.run_path(str(ROOT / 'outputs/pado-extension/build.py'))['core']()
REMOTE = """
const {code,request} = __CLI__.args;
return await post(code,request);
"""


def main(scenario=None):
    dest = ROOT / 'work' / ((scenario.__name__ + '-live') if scenario else 'bridge-live')
    dest.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe',dest)
    with TemporaryDirectory(dir=dest) as temp, Bridge() as server:
        Thread(target=server.serve_forever,daemon=True).start()
        source = replay['copy_project']('layout-level2-correct', Path(temp))
        project = source.rename(source.with_name('free-routing-test.eprj3'))
        manifest = replay['read'](project)
        manifest['name'] = project.stem
        project.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        with cli.pcb('agent',project) as session:
            def js(name,script,**data):
                return cli.invoke(name,session,CORE+'\n'+script,**data)

            def remote(action,name=None,**data):
                name = name or action
                start=js(name+'-start',REMOTE,request=dict(action=action,**data),code=server.code)
                server.job.result(timeout=165)
                return js(name,REMOTE,request=dict(action='poll',job=start['job']),code=server.code)['result']

            if scenario:
                try:
                    scenario(cli, session, js, remote)
                finally:
                    server.shutdown()
                return

            line=cli.invoke('insert',session,EDIT,remove=None)
            rules=remote('plan',text='所有走线至少 8 mil，铜到板边至少 20 mil')['rules']
            print(rules,flush=True)
            read='return await measure(await context(),__CLI__.args.rules);'
            before=js('before',read,rules=rules)
            group,=before['groups']
            assert group['item']['primitiveId']==line and len(group['issues'])==2
            advice=remote('advise',primitiveType='Line',issues=group['issues'])
            print(advice,flush=True)
            assert advice['provider']=='Codex CLI'
            go='const s=__CLI__.args.snapshot;return await locate(s,s.groups[0]);'
            assert js('locate',go,snapshot=before)['ids']==[line]
            cli.invoke('repair',session,EDIT,remove=line)
            stale=js('stale','try{'+go+'}catch(e){return e.message}',snapshot=before)
            assert '变化' in stale
            assert js('after',read,rules=rules)['report']['status']=='passed'
            cli.invoke('switch',session,replay['PCB_SETUP'],schematic=True)
            wrong=js('wrong','try{'+go+'}catch(e){return e.message}',snapshot=before)
            assert 'PCB' in wrong
        server.shutdown()
    print('PASS',dest)


if __name__ == '__main__':
    main()
