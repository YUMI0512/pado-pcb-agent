// EDA indicator markers are temporary, in data mil. Never create PCB primitives.
function previewPaths(space) {
    const s=space.summary;
    const delta=s.connections?.trial ?? s;
    if(!space.target || ![delta.dx,delta.dy,s.targetWidth].every(Number.isFinite))
        return null;
    const original=space.target.points;
    const moved=original.map(p=>({x:p.x+delta.dx,y:p.y+delta.dy}));
    const line=(p,q)=>({type:'line',startX:p.x,startY:p.y,endX:q.x,endY:q.y});
    const circle=p=>({type:'circle',x:p.x,y:p.y,r:Math.max(7,s.targetWidth/2)});
    if(!delta.dx && !delta.dy) {
        // Coincident centre lines would be invisible. Show the two proposed sides.
        const [a,b]=moved;
        const k=s.targetWidth/2/Math.hypot(b.x-a.x,b.y-a.y);
        const sides=[-1,1].map(sign=>line(...moved.map(p=>({
            x:p.x+sign*k*(a.y-b.y), y:p.y+sign*k*(b.x-a.x)
        }))));
        return {single:sides, widthOnly:true, breaks:0};
    }
    const single=[line(...moved)], linked=[line(...moved)];
    const lost=space.links?.contacts.filter(c=>c.state==='lost') || [];
    const ends=new Set();
    let canLink=lost.length>0 && !space.links.partial &&
        space.links.contacts.every(c=>['kept','lost'].includes(c.state));
    for(const c of lost) {
        const i=c.at==='start'?0:c.at==='end'?1:-1;
        // No invented break location for a mid-span contact.
        if(i<0) return null;
        if(!ends.has(i)) single.push(circle(moved[i]));
        ends.add(i);
        const neighbor=space.links.reachable.find(o=>o.id===c.id && o.kind==='Line');
        const points=neighbor?.geometry.points;
        const shared=points?.findIndex(p=>Math.hypot(p.x-original[i].x,p.y-original[i].y)<1e-6);
        if(c.kind!=='Line'||points?.length!==2||shared<0 ||
           Math.hypot(points[1-shared].x-moved[i].x,points[1-shared].y-moved[i].y)<1e-6) {
            canLink=false;
            continue;
        }
        linked.push(line(moved[i],points[1-shared]));
    }
    return {single,linked:canLink?linked:null,breaks:ends.size};
}

function markerSession(editor) {
    let owner=null;
    async function clear() {
        if(!owner) return;
        if(!await editor.removeIndicatorMarkers(owner.tabId))
            throw Error('原图页标记未清除，请返回原图页重试退出。');
        owner=null;
    }
    async function draw(ctx,paths,mode) {
        if(!['single','linked'].includes(mode) || !paths?.[mode]?.length)
            throw Error('当前几何不支持此预览。');
        if(!ctx.tabId) throw Error('缺少 PCB 图页标识。');
        await clear();
        const color=mode==='linked'?{r:0,g:255,b:180,alpha:1}:{r:255,g:170,b:0,alpha:1};
        const ok=await editor.generateIndicatorMarkers(paths[mode],color,4,false,ctx.tabId);
        if(!ok) throw Error('画布未能生成标记，请核对 PCB 图页。');
        owner={tabId:ctx.tabId,mode};
    }
    return {draw,clear,get owner(){return owner;}};
}
