"""Run on the disposable copy managed by bridge_live, never the user's PCB."""
import base64
import json
from bridge_live import main, ROOT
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
const moved={type:'line',startX:a.startX,startY:a.startY-20,endX:a.endX,endY:a.endY-20};
const joint={type:'line',startX:moved.endX,startY:moved.endY,endX:b.endX,endY:b.endY};
const mark=(items,r,g,b)=>d.generateIndicatorMarkers(items,{r,g,b,alpha:1},4,false,tabId);
out.shapes=[moved,joint];
const rats=await eda.pcb_Document.getRatlines();
try{
 out.fit=await d.generateIndicatorMarkers([moved,joint],{r:0,g:255,b:180,alpha:1},4,true,tabId);
 await new Promise(resolve=>setTimeout(resolve,1600));
 await d.removeIndicatorMarkers(tabId);
 await snap('before');
 out.single=await mark([moved,{type:'circle',x:moved.endX,y:moved.endY,r:7}],255,170,0);
 await snap('single');
 out.reset=await d.removeIndicatorMarkers(tabId);
 out.linked=await mark([moved,joint],0,255,180);
 await snap('linked');
} finally {out.clear=await d.removeIndicatorMarkers(tabId)}
await snap('cleared');
out.sameLines=JSON.stringify(lines)===JSON.stringify(await read());
out.lineCount=lines.length;
out.sameRats=JSON.stringify(rats)===JSON.stringify(await eda.pcb_Document.getRatlines());
return {out,frames};
"""

def preview(cli,session,js,remote):
    ids=cli.invoke('fixture',session,EDIT,y=515,width=6,joint=515)
    result=cli.invoke('preview',session,SCRIPT,**ids)
    dest=ROOT/'work/preview-live'
    for name,data in result['frames'].items():
        (dest/(name+'.png')).write_bytes(base64.b64decode(data))
    out=result['out']
    print(out)
    (dest/'report.json').write_text(json.dumps(out,indent=2),encoding='utf8')
    assert all(out[k] for k in ['single','linked','reset','clear','sameLines','sameRats'])
    frames=result['frames']
    assert len(set(frames.values()))==3 and frames['before']==frames['cleared']

if __name__=='__main__':
    main(preview)
