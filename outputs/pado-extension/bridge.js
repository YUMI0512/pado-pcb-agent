const WIDTH = 'min_trace_width', EDGE = 'copper_to_board_edge';
const labels = {[WIDTH]:'线宽', [EDGE]:'铜到板边'};
async function context() {
    const tab = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    const project = await eda.dmt_Project.getCurrentProjectInfo();
    const pcb = project?.data?.find(b => b.pcb?.uuid && b.pcb.uuid === tab?.uuid)?.pcb;
    if (!pcb || !tab.tabId || tab.parentProjectUuid !== project.uuid) throw Error('请先激活目标 PCB 图页。');
    return {tabId:tab.tabId, projectId:project.uuid, name:project.friendlyName+' · '+pcb.name};
}
async function verify(ctx) {
    const now = await context();
    if (ctx.tabId !== now.tabId || ctx.projectId !== now.projectId) throw Error('图页已切换，请重新检查。');
}
async function post(code, data) {
    let response;
    try {
        response = await eda.sys_ClientUrl.request('http://127.0.0.1:18765/pado','POST', JSON.stringify({...data,code}));
    } catch (e) {
        throw Error('请确认扩展已启用外部交互，本机服务已启动。也可使用手动检查。');
    }
    if (response.status !== 200) throw Error('连接失败，请核对配对码和本机服务。');
    const answer = JSON.parse(await response.text());
    if (answer.error) throw Error(answer.error);
    return answer;
}
async function job(code, request, sleep) {
    let reply = await post(code,request);
    for (let i=0; reply.job && i<180; i++) {
        await sleep();
        reply = await post(code,{action:'poll',job:reply.job});
    }
    if (!reply.result || reply.result.error) throw Error(reply.result?.error || '服务超时，请重试。');
    return reply.result;
}
function parameters(rules) {
    const params = {};
    if (!rules.length) throw Error('请至少填写一个阈值。');
    for (const {type,thresholdMil} of rules) {
        if (![WIDTH,EDGE].includes(type) || !Number.isFinite(thresholdMil) || thresholdMil < .01)
            throw Error('仅支持线宽和铜到板边间距，最小阈值 0.01 mil。');
        const key = type === WIDTH ? 'widthMil' : 'edgeMil';
        if (key in params) throw Error('同一规则只能指定一个阈值。');
        params[key] = thresholdMil;
    }
    return params;
}
async function measure(ctx, rules) {
    await verify(ctx);
    const report = await inspectPcb(parameters(rules));
    await verify(ctx);
    if (!report.checks) throw Error(report.reason || '读取不完整，请复检。');
    const groups = new Map();
    for (const row of report.checks) {
        for (const item of row.violations || []) {
            const key = item.primitiveType + '/' + item.primitiveId;
            if (!groups.has(key)) groups.set(key,{item,issues:[]});
            groups.get(key).issues.push({type:row.type, measuredMil:item.measuredMil,thresholdMil:item.thresholdMil});
        }
    }
    return {ctx,rules,report,groups:[...groups.values()].sort((a,b)=>b.issues.length-a.issues.length)};
}
async function verifyGroup(snapshot,group) {
    const {ctx,rules} = snapshot;
    const latest = await measure(ctx,rules);
    const found = latest.groups.find(g => g.item.primitiveId === group.item.primitiveId &&
        g.item.primitiveType === group.item.primitiveType);
    if (!found || JSON.stringify(found)!==JSON.stringify(group)) throw Error('图元或违规已变化，请重新检查。');
}
async function locate(snapshot,group,ownedId=null) {
    const {ctx} = snapshot;
    await verifyGroup(snapshot,group);
    const select = eda.pcb_SelectControl;
    const id = group.item.primitiveId;
    await verify(ctx);
    let selected = await select.getAllSelectedPrimitives_PrimitiveId();
    if (ownedId && ownedId!==id && selected.length===1 && selected[0]===ownedId) {
        await verify(ctx);
        const current = await select.getAllSelectedPrimitives_PrimitiveId();
        if (current.length!==1 || current[0]!==ownedId) throw Error('选区已变化，请重新定位。');
        await select.clearSelected();
        await verify(ctx);
        selected = await select.getAllSelectedPrimitives_PrimitiveId();
    }
    if (selected.some(other=>other!==id)) throw Error('请先取消画布中其他选择，再定位。');
    if (!selected.includes(id) && !await select.doSelectPrimitives([id])) throw Error('未能选中目标。');
    await verify(ctx);
    const ids = await select.getAllSelectedPrimitives_PrimitiveId();
    if (ids.length!==1 || ids[0]!==id) throw Error('未能确认目标，请复检。');
    const bounds = await eda.dmt_EditorControl.zoomToSelectedPrimitives(ctx.tabId);
    if (!bounds) throw Error('已选中，未能自动缩放。');
    return {ids,bounds,ownedId:!selected.includes(id) || ownedId===id ? id : null};
}
