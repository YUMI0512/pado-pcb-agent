// Local-only revision evidence. No net names or ratline endpoints enter model requests.
function ratlineSnapshot(raw) {
    if(!raw || !Array.isArray(raw.items) || raw.hasMore!==false ||
        raw.total!==raw.items.length) return null;
    const edges=[];
    for(const r of raw.items) {
        if(![r.net,r.startId,r.endId].every(v=>typeof v==='string' && v.trim())) return null;
        const [a,b]=[r.startId,r.endId].sort();
        edges.push({net:r.net,a,b});
    }
    return edges;
}

async function readRevision(ctx,rules) {
    const snapshot=await measure(ctx,rules);
    let rats=null, lines=null;
    try {
        rats=ratlineSnapshot(await eda.pcb_Document.getRatlines());
    } catch { /* Keep the measured rules available even when connectivity is unavailable. */ }
    try {
        lines=(await eda.pcb_PrimitiveLine.getAll())
            .filter(l=>isCopperLayer(l.getState_Layer()))
            .map(l=>({id:l.getState_PrimitiveId(),net:l.getState_Net(),width:l.getState_LineWidth()}));
    } catch { /* Never infer that a missing trace was repaired. */ }
    await verify(ctx);
    return {...snapshot,rats,lines};
}

function issueIndex(snapshot) {
    const issues=new Map();
    for(const {item,issues:rows} of snapshot.groups) {
        for(const row of rows) {
            const id=item.primitiveId, kind=item.primitiveType;
            issues.set(JSON.stringify([kind,id,row.type,item.net]),{id,kind,net:item.net,...row});
        }
    }
    return issues;
}

// A reroute can reverse endpoint order or replace a ratline without changing its count.
function unmatchedRats(current,baseline) {
    const counts=new Map();
    const key=r=>JSON.stringify([r.net,r.a,r.b]);
    for(const r of baseline) counts.set(key(r),(counts.get(key(r))||0)+1);
    return current.filter(r=>{
        const n=counts.get(key(r));
        if(!n) return true;
        counts.set(key(r),n-1);
        return false;
    });
}

function compareRevision(previous,current) {
    if(previous && (previous.ctx.tabId!==current.ctx.tabId ||
        previous.ctx.projectId!==current.ctx.projectId ||
        JSON.stringify(previous.rules)!==JSON.stringify(current.rules)))
        throw Error('图页或检查条件不同，不能对比。请重新检查。');
    const result={complete:current.report.status!=='pending' && !current.report.pendingCount,
        rats:current.rats?.length??null,addedRats:[],removedRats:[]};
    if(!previous) return result;
    result.beforeRats=previous.rats?.length??null;
    if(previous.rats && current.rats) {
        result.addedRats=unmatchedRats(current.rats,previous.rats);
        result.removedRats=unmatchedRats(previous.rats,current.rats);
    }
    if(!result.complete || previous.report.status==='pending' || previous.report.pendingCount) return result;
    const old=issueIndex(previous), now=issueIndex(current);
    const lines=new Map((current.lines||[]).map(line=>[line.id,line]));
    const fixed=[], remaining=[], added=[], uncertain=[];
    for(const [key,issue] of old) {
        if(now.has(key)) {
            remaining.push({...now.get(key),before:issue.measuredMil});
            continue;
        }
        const line=lines.get(issue.id);
        if(issue.kind!=='Line' || !line || line.net!==issue.net ||
            !Number.isFinite(line.width)) uncertain.push(issue);
        else fixed.push({...issue,after:issue.type===WIDTH?line.width:undefined});
    }
    for(const [key,issue] of now) if(!old.has(key)) added.push(issue);
    result.changes={fixed,remaining,added,uncertain};
    return result;
}
