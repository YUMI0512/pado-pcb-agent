"""Run a real EDA request probe, using a fresh disposable PCB and test data only."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from model_fixture import ROOT, SOURCE, EXPECTED, mock_server, record
from overview_live import OverviewReplay, replay

CALL = """
return await runModelProbe((...args)=>eda.sys_ClientUrl.request(...args),
    __CLI__.args.port,eda.sys_Storage);
"""


def main():
    dest=ROOT/'work/model-probe'
    dest.mkdir(parents=True,exist_ok=True)
    cli=OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe',dest)
    with TemporaryDirectory(dir=dest) as temp, mock_server() as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            project=replay['copy_project']('dfm-demo-width',Path(temp))
            with cli.pcb('probe',project) as session:
                result=cli.invoke('transport',session,SOURCE+CALL,port=server.server_port)
                print(result,flush=True)
        finally:
            server.shutdown()
            record(dest/'cli-requests.json',server.events)
        assert all(result.get(k)==v for k,v in EXPECTED.items()),result
        assert all(r['bearer'] and r['body'] and r['json'] for r in server.events if r['method']=='POST')


if __name__=='__main__':
    main()
