// Local copper contact, in data mil. A shared net name alone is not a connection.
function pointDistance(p,a,b) {
    const x=b.x-a.x,y=b.y-a.y;
    const t=Math.max(0,Math.min(1,((p.x-a.x)*x+(p.y-a.y)*y)/(x*x+y*y||1)));
    return Math.hypot(p.x-a.x-t*x,p.y-a.y-t*y);
}
function segmentDistance([a,b],[c,d]) {
    const cross=(p,q,r)=>(q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x);
    if(cross(a,b,c)*cross(a,b,d)<0 && cross(c,d,a)*cross(c,d,b)<0) return 0;
    return Math.min(pointDistance(a,c,d),pointDistance(b,c,d),pointDistance(c,a,b),pointDistance(d,a,b));
}
function copperGap(trace,g) {
    if(g.points.length===2) return segmentDistance(trace.points,g.points)-trace.radius-g.radius;
    const [center]=g.points, pad=g.padShape;
    if(!pad || (pad.kind==='ELLIPSE' && pad.rx===pad.ry))
        return pointDistance(center,...trace.points)-trace.radius-(pad?pad.rx:g.radius);
    const {rx,ry,angle}=pad;
    const local=trace.points.map(p=>{
        const x=p.x-center.x,y=p.y-center.y;
        return {x:x*Math.cos(angle)+y*Math.sin(angle),y:y*Math.cos(angle)-x*Math.sin(angle)};
    });
    const corners=[{x:-rx,y:-ry},{x:rx,y:-ry},{x:rx,y:ry},{x:-rx,y:ry}];
    const distance=local.some(p=>Math.abs(p.x)<=rx && Math.abs(p.y)<=ry)?0:
        Math.min(...corners.map((p,i)=>segmentDistance(local,[p,corners[(i+1)%4]])));
    // A bounding rectangle cannot prove contact with a non-circular ellipse.
    return pad.kind!=='RECT' && distance<=trace.radius+1e-6 ? null : distance-trace.radius;
}

function connections(target,net,objects) {
    const direct=[],others=[],same=[];
    let ambiguous=false;
    for(const obj of objects) {
        if(!net || obj.net!==net) {others.push(obj);continue;}
        same.push(obj);
        const gap=copperGap(target,obj.geometry);
        if(gap===null || Math.abs(gap)<=1e-6) ambiguous=true;
        if(gap!==null && gap < -1e-6) {
            const ends=target.points.map(p=>copperGap({points:[p,p],radius:target.radius},obj.geometry));
            const at=ends[0]<0?(ends[1]<0?'both':'start'):ends[1]<0?'end':'middle';
            direct.push({...obj,at});
        } else others.push(obj);
    }
    direct.sort((a,b)=>a.id.localeCompare(b.id));
    // Follow only real same-layer line contacts. No cross-layer inference at a via.
    const seen=new Map(direct.map(o=>[o.id,o]));
    const queue=direct.filter(o=>o.kind==='Line');
    let partial=same.length>500;
    if(!partial) for(const line of queue) {
        for(const next of same) {
            if(seen.has(next.id)) continue;
            const gap=copperGap(line.geometry,next.geometry);
            if(gap===null) partial=true;
            if(gap!==null && gap < -1e-6) {
                seen.set(next.id,next);
                if(next.kind==='Line') queue.push(next);
            }
        }
    }
    const reachable=[...seen.values()].sort((a,b)=>a.id.localeCompare(b.id));
    return {direct,others,reachable,partial:partial || ambiguous};
}

function predictContacts(space,links,trial) {
    const s=space.summary;
    const delta=trial || (s.dx===undefined ? null : {dx:s.dx,dy:s.dy});
    const moved=delta && {radius:s.targetWidth/2,points:space.target.points.map(
        p=>({x:p.x+delta.dx,y:p.y+delta.dy}))};
    const contacts=links.direct.map(obj=>{
        const gap=moved && copperGap(moved,obj.geometry);
        const state=!moved?'untested':gap===null || Math.abs(gap)<=1e-6?'uncertain':gap>0?'lost':'kept';
        return {kind:obj.kind,id:obj.id,reference:obj.reference,at:obj.at,state,
            gap:gap===null?null:spaceRound(Math.max(0,gap))};
    });
    // Explicit offsets are what-if tests, never replacement routing instructions.
    let clearance='untested';
    if(moved) {
        const edge=Math.min(...space.outline.flatMap(e=>moved.points.map(p=>
            (p.x-e.start.x)*e.nx+(p.y-e.start.y)*e.ny-moved.radius)));
        const close=links.others.filter(o=>{
            const gap=copperGap(moved,o.geometry);
            return gap===null || gap<s.reserve-1e-6;
        });
        clearance=edge<s.edgeMin-1e-6?'edge':close.length?'copper':'clear';
        if(trial) space.trial={...delta,edge:spaceRound(edge),close};
    }
    space.links={contacts,reachable:links.reachable,partial:links.partial};
    const pads=links.reachable.filter(o=>o.kind==='Pad').length;
    const counts=new Map();
    for(const {kind,at,state} of contacts) {
        const key=kind+at+state;
        if(!counts.has(key)) counts.set(key,{kind,at,state,count:0});
        counts.get(key).count++;
    }
    s.connections={pads,partial:links.partial,clearance,contacts:[...counts.values()],
        ...(trial?{trial:{dx:delta.dx,dy:delta.dy}}:{})};
}
