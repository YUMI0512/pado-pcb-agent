const el = id => document.getElementById(id);
const statusText = text => { el('status').textContent=text; };
const wait = () => new Promise(resolve=>setTimeout(resolve,1000));
let ai=false, last=null, busy=false;
function add(parent,tag,text) {
    const node=document.createElement(tag);
    node.textContent=text;
    parent.appendChild(node);
    return node;
}
function reset() {
    last=null;
    el('again').disabled=true;
    el('result').replaceChildren();
    el('tip').replaceChildren();
    statusText('');
}
function mode(enabled) {
    ai=enabled;
    reset();
    el('limits').hidden=enabled;
    el('prompt').hidden=!enabled;
    el('ai').className=enabled?'primary':'';
    el('manual').className=enabled?'':'primary';
}
function code() {
    const token=el('code').value.trim();
    if (!token) throw Error('请启动 pado_bridge.py 并输入本次配对码。');
    return token;
}
async function guard(task) {
    if(busy) return;
    busy=true;
    const controls=disabled=>document.querySelectorAll('button,input,textarea').forEach(c=>c.disabled=disabled);
    controls(true);
    try { await task(); } catch(e) { statusText(e.message||String(e)); }
    finally {busy=false;controls(false);el('again').disabled=!last;}
}
function show(snapshot,previous) {
    const {report,groups}=snapshot;
    const summary=report.status==='pending'?'待复检':report.status==='passed'?'所选检查通过':'发现违规';
    const comparison=previous && previous.report.status!=='pending' && report.status!=='pending'
        ? previous.report.violationCount+' → ' : '';
    statusText(summary+' · '+comparison+report.violationCount+' 条违规 · '+groups.length+' 个图元');
    const result=el('result');
    for(const row of report.checks) {
        add(result,'p',labels[row.type]+' ≥ '+Number(row.thresholdMil.toPrecision(8))+' mil · '+
            (row.reason || '最小实测 '+row.minimumMeasuredMil+' mil'));
    }
    for(const group of groups) {
        const card=add(result,'article','');
        const {primitiveType,primitiveId,position,layer}=group.item;
        const {x,y}=position.canvasMil;
        if(primitiveType==='Line') add(card,'button','定位').onclick=()=>guard(async()=>{
            await locate(snapshot,group);
            statusText('已选中并缩放至 '+primitiveId+'，可最小化窗口查看。');
        });
        add(card,'strong',primitiveType+' · '+primitiveId);
        add(card,'p','层 '+(layer??'—')+' · 画布 ('+x+', '+y+') mil');
        for (const issue of group.issues) add(card,'p',labels[issue.type]+' '+issue.measuredMil+' mil，要求 ≥ '+issue.thresholdMil+' mil');
    }
}
async function run(repeat) {
    const previous=repeat?last:null;
    reset();
    const ctx=previous?.ctx || await context();
    await verify(ctx);
    el('board').textContent=ctx.name;
    let rules=previous?.rules;
    if(!rules && ai){
        statusText('正在理解检查要求…');
        const text=el('request').value.trim();
        if(!text) throw Error('请输入检查要求。');
        rules=(await job(code(),{action:'plan',text},wait)).rules;
    } else if(!rules) {
        rules=[];
        for(const [id,type] of [['width',WIDTH],['edge',EDGE]]) {
            if(el(id).validity.badInput) throw Error('请填写有效数值。');
            if(el(id).value) rules.push({type,thresholdMil:Number(el(id).value)});
        }
    }
    statusText('正在读取 PCB…');
    const snapshot=await measure(ctx,rules);
    last=snapshot;
    show(snapshot,previous);
    if(ai && snapshot.groups.length) {
        const first=snapshot.groups[0];
        const tip=el('tip');
        tip.textContent='正在分析首个图元…';
        try {
            const suggestion=await job(code(),{action:'advise',primitiveType:first.item.primitiveType,issues:first.issues},wait);
            await verify(ctx);
            tip.textContent=suggestion.hintNote || 'AI 建议 · '+first.item.primitiveId;
            add(tip,'p',suggestion.why);
            add(tip,'p',suggestion.how);
        } catch(e) {tip.textContent='未取得建议 · '+e.message;}
    }
}
el('manual').onclick=()=>mode(false);
el('ai').onclick=()=>mode(true);
el('start').onclick=()=>guard(()=>run(false));
el('again').onclick=()=>guard(()=>run(true));
el('ping').onclick=()=>guard(async()=>{
    const result=await post(code(),{action:'ping'});
    statusText(result.ready?'已连接本机 Pado 服务。':'服务响应不完整。');
});
for(const id of ['request','width','edge']) el(id).oninput=reset;
context().then(ctx=>el('board').textContent=ctx.name).catch(e=>statusText(e.message));
