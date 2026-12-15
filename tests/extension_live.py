"""Real CLI probe on a disposable board. Installed extension checks are manual."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from overview_live import ROOT, OverviewReplay, replay

PROBE = """
const d=eda.dmt_EditorControl, s=eda.pcb_SelectControl;
const project=await eda.dmt_Project.getCurrentProjectInfo();
const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
const pcb=project.data.find(b=>b.pcb?.uuid===active?.uuid)?.pcb;
if (!pcb || project.friendlyName!=='dfm-demo-width') throw new Error('Unexpected test board');
const {id,url}=__CLI__.args;
const line=(await eda.pcb_PrimitiveLine.getAll()).find(l=>l.getState_PrimitiveId()===id);
if(!line) throw new Error('Missing target');
const x=(line.getState_StartX()+line.getState_EndX())/2;
const y=(line.getState_StartY()+line.getState_EndY())/2;
const result={project:project.friendlyName,pcb:pcb.name,id,x,y,width:line.getState_LineWidth(),
    origin:await eda.pcb_Document.getCanvasOrigin()};
async function probe(name,fn){
    try {result[name]={value:(await fn())??null};}
    catch(e){result[name]={error:e.message||String(e)};}
}
await probe('panel',async()=>{await eda.sys_PanelControl.openRightPanel('pcb-attr');});
await probe('iframe',async()=>await eda.sys_IFrame.openIFrame('/iframe/index.html',320,200,'pado_test'));
if(result.iframe.value) await probe('close',()=>eda.sys_IFrame.closeIFrame('pado_test'));
await probe('loopback',async()=>{
    const r=await eda.sys_ClientUrl.request(url,'GET');
    return {status:r.status,reply:await r.text()};
});
await probe('fit',()=>d.zoomToAllPrimitives(active.tabId));
await probe('clear',()=>s.clearSelected());
await probe('select',()=>s.doSelectPrimitives([id]));
await probe('selected',()=>s.getAllSelectedPrimitives_PrimitiveId());
await probe('zoom',()=>d.zoomToSelectedPrimitives(active.tabId));
await probe('region',()=>d.zoomToRegion(x-170,x+170,y+80,y-80,active.tabId));
await probe('mark',()=>d.generateIndicatorMarkers([{type:'circle',x,y,r:35}],
    {r:255,g:110,b:28,alpha:1},3,false,active.tabId));
await probe('remove',()=>d.removeIndicatorMarkers(active.tabId));
await probe('unselect',()=>s.clearSelected());
await probe('remaining',()=>s.getAllSelectedPrimitives_PrimitiveId());
return result;
"""


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/health':
            self.send_error(404)
            return
        self.server.hits.append(self.path)
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(b'pado-probe-ok')


def main():
    dest = ROOT / 'work/extension-live'
    dest.mkdir(parents=True, exist_ok=True)
    cli = OverviewReplay(shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe',dest)
    with TemporaryDirectory(dir=dest) as tmp, ThreadingHTTPServer(('127.0.0.1',0),Health) as server:
        project = replay['copy_project']('dfm-demo-width',Path(tmp))
        server.hits=[]
        Thread(target=server.serve_forever,daemon=True).start()
        with cli.pcb('extension',project) as session:
            args = ['invoke','--session',session,'--code-file',ROOT/'outputs/grade-level2.js',
                    '--args',json.dumps({'mode':'inspect','widthMil':10})]
            before = cli.eda_call('before',*args)
            issue, = before['checks'][0]['violations']
            result = cli.invoke('probe',session,PROBE,id=issue['primitiveId'],url=f'http://127.0.0.1:{server.server_port}/health')
            print(json.dumps(result,ensure_ascii=False),server.hits,flush=True)
            after = cli.eda_call('after',*args)
            assert before == after
            assert result['width'] == issue['measuredMil']
            assert result['selected']['value'] == [issue['primitiveId']]
            bounds = result['zoom']['value']
            for point in [issue['start']['dataMil'], issue['end']['dataMil']]:
                assert bounds['left'] <= point['x'] <= bounds['right']
                assert bounds['bottom'] <= point['y'] <= bounds['top']
            for action in ('select', 'region', 'mark', 'remove', 'unselect'):
                assert result[action]['value'] is True, action
            assert result['remaining']['value'] == []
            assert result['loopback']['value'] == {'status': 200, 'reply': 'pado-probe-ok'}
            assert server.hits == ['/health']
        server.shutdown()
    print('PASS', dest)


if __name__=='__main__':
    main()
