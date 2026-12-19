"""Run on the disposable copy managed by bridge_live, never the user's PCB."""
import base64
import json
from bridge_live import main, ROOT, replay
from connections_live import EDIT

SCRIPT = """
const d=eda.dmt_EditorControl, panel=eda.sys_PanelControl;
const {tabId}=await eda.dmt_SelectControl.getCurrentDocumentInfo();
const {id,adjacent}=__CLI__.args;
const read=async()=> (await eda.pcb_PrimitiveLine.getAll()).map(l=>({
 id:l.getState_PrimitiveId(),net:l.getState_Net(),layer:l.getState_Layer(),width:l.getState_LineWidth(),
 startX:l.getState_StartX(),startY:l.getState_StartY(),endX:l.getState_EndX(),endY:l.getState_EndY()
})).sort((a,b)=>a.id.localeCompare(b.id));
const lines=await read(), a=lines.find(l=>l.id===id), b=lines.find(l=>l.id===adjacent);
if(!a||!b||a.endX!==b.startX||a.endY!==b.startY) throw Error('Unexpected board');
const out={a,b,origin:await eda.pcb_Document.getCanvasOrigin(),tabId};
await panel.openRightPanel('pcb-attr');
out.locked=await panel.isRightPanelLocked();
out.panel='pcb-attr';
await new Promise(resolve=>setTimeout(resolve,1750));
out.zoom=await d.zoomToRegion(a.startX-70,b.endX+65,a.startY+85,a.startY-90,tabId);
const frames={};
async function snap(name){
 await new Promise(resolve=>setTimeout(resolve,550));
 await d.getCurrentRenderedAreaImage(tabId);
 await new Promise(resolve=>setTimeout(resolve,750));
 const image=await d.getCurrentRenderedAreaImage(tabId);
 if(!image)throw Error('Missing render');
 const bytes=new Uint8Array(await image.arrayBuffer());
 let str='';
 for(let i=0;i<bytes.length;i+=8192)str+=String.fromCharCode(...bytes.subarray(i,i+8192));
 frames[name]=btoa(str);
}
const ctx=await context();
const snapshot=await measure(ctx,[{type:WIDTH,thresholdMil:8},{type:EDGE,thresholdMil:20}]);
const group=snapshot.groups.find(g=>g.item.primitiveId===id);
const space=await spaceFor(snapshot,group,6,{dx:0,dy:-20});
const paths=previewPaths(space);
const markers=markerSession(d);
out.shapes=paths;
out.contacts=space.links.contacts;
const rats=await eda.pcb_Document.getRatlines();
try{
 await snap('before');
 for(const mode of ['single','linked']){
    sameSpace(space,await spaceFor(snapshot,group,6,{dx:0,dy:-20}));
    await markers.draw(ctx,paths,mode);
    out[mode]=markers.owner.mode===mode;
    await snap(mode);
 }
} finally {await markers.clear()}
out.clear=!markers.owner;
await snap('cleared');
out.sameLines=JSON.stringify(lines)===JSON.stringify(await read());
out.lineCount=lines.length;
out.sameRats=JSON.stringify(rats)===JSON.stringify(await eda.pcb_Document.getRatlines());
return {out,frames};
"""

def preview(cli,session,js,remote):
    ids=cli.invoke('fixture',session,EDIT,y=515,width=6,joint=515)
    result=js('preview',SCRIPT,**ids)
    dest=ROOT/'work/preview-live'
    for name,data in result['frames'].items():
        (dest/(name+'.png')).write_bytes(base64.b64decode(data))
    out=result['out']
    print(out)
    (dest/'report.json').write_text(json.dumps(out,indent=2),encoding='utf8')
    assert all(out[k] for k in ['single','linked','clear','sameLines','sameRats'])
    assert out['shapes']['single'][1]['type']=='circle'
    assert out['shapes']['linked'][1]['endX']==out['b']['endX']
    assert out['shapes']['linked'][1]['startY']==out['a']['endY']-20
    frames=result['frames']
    assert len(set(frames.values()))==3 and frames['before']==frames['cleared']
    switch=js('tab-switch', """
const ctx=await context(), markers=markerSession(eda.dmt_EditorControl);
let schematic, rejected=false;
try {
    await markers.draw(ctx,__CLI__.args.paths,'single');
    schematic=await (async()=>{""" + replay['PCB_SETUP'] + """})();
    try {await verify(ctx)} catch {rejected=true}
} finally {await markers.clear()}
return {rejected,cleared:!markers.owner,original:ctx.tabId,active:schematic.tabId,
    stayedOnSchematic:(await eda.dmt_SelectControl.getCurrentDocumentInfo()).tabId===schematic.tabId};
""",paths=out['shapes'],schematic=True)
    assert switch['rejected'] and switch['cleared'] and switch['stayedOnSchematic']
    assert switch['original']!=switch['active']

if __name__=='__main__':
    main(preview)
