const el = id => document.getElementById(id);
function statusText(text,state='') {
    el('status').textContent=text;
    el('status').dataset.state=state;
}
function connection(text,error=false) {
    el('connection').textContent=text;
    el('connection').dataset.error=String(error);
}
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
    el('result').after(el('tip'));
    el('result').replaceChildren();
    el('tip').replaceChildren();
    el('notice').textContent='';
    statusText('');
}
function mode(enabled) {
    if(ai===enabled) return;
    ai=enabled;
    reset();
    el('limits').hidden=enabled;
    el('prompt').hidden=!enabled;
    el('ai').className=enabled?'primary':'';
    el('manual').className=enabled?'':'primary';
    el('manual').setAttribute('aria-pressed',String(!enabled));
    el('ai').setAttribute('aria-pressed',String(enabled));
}
function code() {
    const token=el('code').value.trim();
    if (!token) throw Error('请双击 Start-Pado.cmd 并输入本次配对码。');
    return token;
}
async function guard(task) {
    if(busy) return;
    busy=true;
    const controls=disabled=>document.querySelectorAll('button,input,textarea').forEach(c=>c.disabled=disabled);
    controls(true);
    el('notice').textContent='';
    el('notice').removeAttribute('style');
    try { await task(); } catch(e) {
        if(!last) statusText('');
        el('notice').textContent=e.message||String(e);
    }
    finally {busy=false;controls(false);el('again').disabled=!last;}
}
function show(snapshot,previous) {
    const {report,groups}=snapshot;
    const summary=report.status==='pending'?'待复检':report.status==='passed'?'所选检查通过':'发现违规';
    const comparison=previous && previous.report.status!=='pending' && report.status!=='pending'
        ? previous.report.violationCount+' → ' : '';
    statusText(summary+' · '+comparison+report.violationCount+' 条违规 · '+groups.length+' 个图元',report.status);
    const result=el('result');
    for(const row of report.checks) {
        const line=add(result,'div','');
        line.className='check';
        line.dataset.state=row.status;
        add(line,'span',labels[row.type]+' ≥ '+Number(row.thresholdMil.toPrecision(8))+' mil');
        add(line,'span',row.reason || (row.status==='passed'?'通过':'违规')+' · 最小 '+row.minimumMeasuredMil+' mil');
    }
    for(const [index,group] of groups.entries()) {
        const card=add(result,'article','');
        const {primitiveType,primitiveId,position,layer}=group.item;
        const {x,y}=position.canvasMil;
        if(primitiveType==='Line') add(card,'button','定位').onclick=()=>guard(async()=>{
            await locate(snapshot,group);
            el('notice').style.color='#09694f';
            el('notice').textContent='已选中并缩放至 '+primitiveId+'，可最小化窗口查看。';
        });
        const name=({Line:'走线',Pad:'焊盘',Via:'过孔',Pour:'铺铜'})[primitiveType]||primitiveType;
        add(card,'strong',name+' '+(index+1)+' / '+groups.length+' · '+group.issues.length+' 项违规');
        add(card,'div',primitiveType+' · '+primitiveId);
        add(card,'p','层 '+(layer??'—')+' · 画布 ('+x+', '+y+') mil');
        for (const issue of group.issues) add(card,'p',labels[issue.type]+' '+issue.measuredMil+' mil，要求 ≥ '+issue.thresholdMil+' mil');
        if(ai && index===0) card.after(el('tip'));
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
        connection('已连接本机 Pado 服务。');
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
    if(ai && snapshot.groups.length) await adviseFirst(snapshot);
}
async function adviseFirst(snapshot) {
    const first=snapshot.groups[0];
    const tip=el('tip');
    tip.textContent='正在分析首个图元…';
    try {
        const suggestion=await job(code(),{action:'advise',primitiveType:first.item.primitiveType,issues:first.issues},wait);
        await verify(snapshot.ctx);
        tip.replaceChildren();
        add(tip,'strong',suggestion.hintNote || 'AI 建议 · '+first.item.primitiveId);
        if(suggestion.fallbackReason) add(tip,'div',suggestion.fallbackReason);
        add(tip,'p','为什么 · '+suggestion.why);
        add(tip,'p','怎么改 · '+suggestion.how);
        if(!suggestion.hintNote) return;
    } catch(e) {
        tip.textContent='未取得建议 · '+e.message;
    }
    add(tip,'button','重新测量并重试建议').onclick=()=>guard(()=>run(true));
}
el('manual').onclick=()=>mode(false);
el('ai').onclick=()=>mode(true);
el('start').onclick=()=>guard(()=>run(false));
el('again').onclick=()=>guard(()=>run(true));
el('ping').onclick=()=>guard(async()=>{
    connection('正在连接…');
    try {
        const result=await post(code(),{action:'ping'});
        connection(result.ready?'已连接本机 Pado 服务。':'服务响应不完整。',!result.ready);
    } catch(e) {connection(e.message,true);}
});
el('code').oninput=()=>connection('请点击「测试连接」确认配对码。');
for(const id of ['request','width','edge']) el(id).oninput=reset;
context().then(ctx=>el('board').textContent=ctx.name).catch(e=>{if(!busy&&!last)statusText(e.message);});
