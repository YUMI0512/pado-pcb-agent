// All lengths are mil. Keep raw coordinates, IDs and nets inside EDA.
const spaceRound = v=>Number(v.toFixed(6));
function corridor(target, edges, obstacles, rules, reserve) {
    const [p,q]=target.points;
    const length=Math.hypot(q.x-p.x,q.y-p.y);
    if(!length || !Number.isFinite(reserve) || reserve<=0) throw Error('线段或预留间距无效。');
    const u={nx:(q.x-p.x)/length,ny:(q.y-p.y)/length};
    const n={nx:-u.ny,ny:u.nx};
    const dot=(a,b,d)=>(a.x-b.x)*d.nx+(a.y-b.y)*d.ny;
    const width=Math.max(target.width,rules.widthMil||0);
    const radius=width/2;
    // Intersect all inward half-planes for the entire round-ended segment.
    const walls=edges.map(e=>({
        distance:Math.min(dot(p,e.start,e),dot(q,e.start,e)),
        rate:n.nx*e.nx+n.ny*e.ny, edge:e
    })).sort((a,b)=>a.distance-b.distance);
    const edgeGap=walls[0].distance-target.radius;
    // If only width was requested, do not silently spend existing board margin.
    const edgeMin=rules.edgeMil??Math.max(edgeGap,0);
    let low=-Infinity,high=Infinity,lowType='Edge',highType='Edge',blocked=null;
    for(const {distance,rate} of walls) {
        const need=edgeMin+radius-distance;
        if(Math.abs(rate)<1e-10) {
            if(need>1e-8) blocked='Edge';
        } else if(rate>0) low=Math.max(low,need/rate);
        else high=Math.min(high,need/rate);
    }
    const near=[];
    // Project onto the trace axis and its normal. Include end caps. This can
    // reject diagonal clearances, but does not jump over intervening copper.
    for(const {kind,id,geometry} of obstacles) {
        const span=axis=>{
            const xs=geometry.points.map(a=>dot(a,p,axis));
            const extent=copperExtent(geometry,axis);
            return [Math.min(...xs)-extent,Math.max(...xs)+extent];
        };
        const [left,right]=span(u);
        const margin=radius+reserve;
        if(right < -margin || left > length+margin) continue;
        const [a,b]=span(n);
        const positive=a>=0;
        const gap=(positive?a:-b)-target.radius;
        near.push({kind,id,gap:spaceRound(gap),side:positive?1:-1,geometry});
        if(a<=target.radius && b>=-target.radius) blocked=kind;
        else if(positive && a-margin<high) {high=a-margin;highType=kind;}
        else if(!positive && b+margin>low) {low=b+margin;lowType=kind;}
    }
    near.sort((a,b)=>a.gap-b.gap || a.id.localeCompare(b.id));
    // Round inwards to a 0.01 mil grid, never round a required move down.
    low=Math.ceil(low*100-1e-7)/100;
    high=Math.floor(high*100+1e-7)/100;
    const sign=low>0?1:high<0?-1:1;
    const need=Math.max(0,sign===1?low:-high);
    const room=sign===1?high:-low;
    const feasible=!blocked && low<=high && Number.isFinite(need) && Number.isFinite(room);
    const move=feasible?sign*need:0;
    const summary={
        state:!feasible?'blocked':move?'shift':'widen',
        width:target.width,targetWidth:width,reserve,
        edgeGap:spaceRound(edgeGap),edgeMin:spaceRound(edgeMin),
        limit:blocked || (sign===1?highType:lowType),
        ...(!blocked?{need,room:Math.max(0,room)}:{}),
        ...(feasible?{dx:spaceRound(move*n.nx),dy:spaceRound(move*n.ny),
            finalEdge:spaceRound(Math.min(...walls.map(w=>w.distance+move*w.rate-radius)))}:{})
    };
    for(const kind of ['Pad','Line','Via']) {
        const closest=near.find(o=>o.kind===kind);
        if(closest) summary[kind+'Gap']=closest.gap;
    }
    return {summary,near,outline:edges,target};
}

async function readSpace(group,rules,reserve,trial) {
    const {layer,primitiveId,net}=group.item;
    const lines=await eda.pcb_PrimitiveLine.getAll();
    const paths=await eda.pcb_PrimitivePolyline.getAll();
    const arcs=await eda.pcb_PrimitiveArc.getAll();
    const at=l=>item=>item.getState_Layer()===l;
    const frames=paths.filter(at(11));
    const fills=await eda.pcb_PrimitiveFill.getAll();
    if(frames.length!==1 || [...lines,...arcs,...fills].some(at(11)) ||
        [...paths,...arcs,...fills,...await eda.pcb_PrimitivePour.getAll()].some(at(layer)))
        throw Error('存在复杂板框、同层铺铜或未支持的铜形状。');
    const edges=outlineEdges(frames[0].getState_Polygon().getSource());
    let target;
    const obstacles=[];
    function include(item,kind,geometry) {
        const id=item.getState_PrimitiveId();
        if(!id) throw Error('缺少邻近图元标识。');
        obstacles.push({kind,id,geometry,net:item.getState_Net()});
    }
    for(const line of lines.filter(at(layer))) {
        if(line.getState_PrimitiveId()===primitiveId) target=lineGeometry(line);
        else include(line,'Line',lineGeometry(line));
    }
    if(!target) throw Error('未找到目标走线。');
    for(const pad of await eda.pcb_PrimitivePad.getAll()) {
        if(at(layer)(pad) || at(12)(pad)) include(pad,'Pad',padGeometry(pad));
    }
    for(const via of await eda.pcb_PrimitiveVia.getAll()) {
        const radius=via.getState_Diameter()/2;
        if(!Number.isFinite(radius) || radius<=0) throw Error('过孔几何不完整。');
        include(via,'Via',{points:[dfmPoint(via.getState_X(),via.getState_Y())],radius});
    }
    const links=connections(target,net,obstacles);
    const space=corridor(target,edges,links.others,parameters(rules),reserve);
    if(net) {
        const pads=new Map(links.reachable.filter(o=>o.kind==='Pad').map(o=>[o.id,o]));
        if(pads.size) for(const component of await eda.pcb_PrimitiveComponent.getAll()) {
            const pins=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(component.getState_PrimitiveId());
            for(const pin of pins) {
                const pad=pads.get(pin.getState_PrimitiveId());
                if(pad) pad.reference=component.getState_Designator()+'.'+pin.getState_PadNumber();
            }
        }
        predictContacts(space,links,trial);
    }
    return space;
}

async function spaceFor(snapshot,group,reserve,trial) {
    await verifyGroup(snapshot,group);
    if(group.item.primitiveType!=='Line') return undefined;
    let space;
    try {
        space=await readSpace(group,snapshot.rules,reserve,trial);
    } catch(e) {
        space={summary:{state:'unknown'},reason:e.message||'未取得完整几何。'};
    }
    await verify(snapshot.ctx);
    return space;
}

function sameSpace(previous,current) {
    if(JSON.stringify(previous)!==JSON.stringify(current)) throw Error('邻近图元或板框已变化，请按原条件复检。');
}
