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
let ai=false, last=null, baseline=null, busy=false;
let active=null, ownedId=null;
const cards=new Map(), chats=new Map();
function add(parent,tag,text) {
    const node=document.createElement(tag);
    node.textContent=text;
    parent.appendChild(node);
    return node;
}
// Keep the exit action outside the scrolling panel, including during cleanup errors.
let markers,watch,closing=false;
function syncOverlay() {
    const mode=markers?.owner?.mode;
    el('overlay').hidden=!mode;
    el('overlayLabel').textContent=mode==='linked'?'联动路径 · 仅示意':'候选路径 · 原铜保留';
    for(const button of document.querySelectorAll('[data-overlay]'))
        button.setAttribute('aria-pressed',String(button.dataset.overlay===mode));
    for(const field of document.querySelectorAll('.trial input')) field.disabled=!!mode;
}
async function stopOverlay() {
    clearInterval(watch);
    try { await markers?.clear(); }
    finally { syncOverlay(); }
}
function leave(dest) {
    if(markers?.owner) return guard(()=>page(dest));
    page(dest);
}
el('exitOverlay').onclick=()=>guard(()=>{});
window.addEventListener('pagehide',()=>{
    closing=true;
    clearCredentials();
    stopOverlay().catch(()=>{});
});
window.addEventListener('pageshow',()=>{closing=false;});
async function watchOverlay() {
    const owner=markers?.owner;
    if(!owner || busy) return;
    try {await verify(last.ctx);}
    catch {
        if(!busy && owner===markers.owner)
            await guard(()=>{throw Error('图页已切换，已退出画布预览。请回到原图页复检。');});
    }
}
function canvasTools(plan,space,group) {
    const paths=previewPaths(space);
    if(!paths) {
        add(plan,'small','无法确定路径或断点位置，暂不绘制。');
        return;
    }
    const box=add(plan,'div','');
    box.className='drawing';
    const s=space.summary;
    const delta=s.connections?.trial || s;
    add(box,'strong','画布预览 · ΔX '+delta.dx+' / ΔY '+delta.dy+' mil');
    add(box,'small',paths.widthOnly?'双线表示目标线宽的两侧边界。':
        paths.breaks?'圆圈标出可能脱开的端点。'+(paths.linked?'联动仅示意接合，未验证间距或整网。':'无法可靠联动，请手动核对连接。'):
        '临时线表示候选中心路径，实际间距和通断请复核。');
    add(box,'small','切换或退出会清除本图页全部指示标记，包括其他工具的标记。').className='risk';
    const actions=add(box,'div','');
    actions.className='actions';
    function choice(mode,label) {
        const b=add(actions,'button',label);
        b.dataset.overlay=mode;
        b.onclick=()=>guard(async()=>{
            const fields=plan.querySelectorAll('.trial input');
            if(fields.length && (fields[0].valueAsNumber!==(delta.dx??0) ||
                fields[1].valueAsNumber!==(delta.dy??0))) throw Error('位移已修改，请先点「试移并分析」。');
            await confirmSpace(last,group,space);
            if(closing) return;
            markers ||= markerSession(eda.dmt_EditorControl);
            await markers.draw(last.ctx,paths,mode);
            try {
                if(closing) return await stopOverlay();
                await verify(last.ctx);
            } catch(e) {await stopOverlay();throw e;}
            watch=setInterval(watchOverlay,800);
        });
    }
    choice('single',paths.widthOnly?'预览加宽边界':'预览单段');
    if(paths.linked) choice('linked','联动邻段');
}

function page(name) {
    const view=el('view');
    view.dataset.page=name;
    for(const button of el('tabs').children)
        button.setAttribute('aria-pressed',String(button.dataset.page===name));
    el('inspection').hidden=name!=='check';
    el('other').hidden=name==='check';
    view.scrollTop=0;
    const plan=name==='plan';
    const item=active?.item;
    const available=active && (plan?chats.get(active)?.space:ai);
    el('target').textContent=item?[item.net,item.primitiveId].filter(Boolean).join(' · '):'';
    el('empty').hidden=!!available;

    el('tip').hidden=!available;
    el('emptyTitle').textContent=plan?'走线空间试算':'针对当前违规追问';
    el('hint').textContent=!ai && !plan?'在检查条件中选择「AI 需求」，配置 AI 服务后发起检查。切换模式会清空当前结果。':
        !active?'请先完成检查并选择违规图元。': '当前图元没有空间试算数据，请选择支持的违规走线。';
    if(plan && chats.get(active)?.error) el('hint').textContent=chats.get(active).error;
    el('start').textContent=name!=='check'?'返回设计检查':last?'重新检查':'检查当前 PCB';
}
function previewCurrent() {
    if(!active || active.item.primitiveType!=='Line') return page('plan');
    if(!ai) return guard(async()=>{
        await refreshSpace(last,active);
        renderChat(active);
        page('plan');
    });
    if(!chats.get(active)?.space) return page('plan');
    return guard(async()=>{
        await confirmSpace(last,active,chats.get(active).space);
        page('plan');
    });
}
for(const button of el('tabs').children)
    button.onclick=()=>button.dataset.page==='plan'?previewCurrent():leave(button.dataset.page);
el('configure').onclick=()=>{page('check');el('settings').open=true;};
function reset(repeat=false) {
    if(!repeat) ownedId=null;
    active=null;
    cards.clear();
    chats.clear();
    if(!repeat) last=baseline=null;
    el('again').disabled=true;
    page('check');
    el('revision').replaceChildren();
    el('result').replaceChildren();
    el('tip').replaceChildren();
    el('notice').textContent='';
    statusText('');
}
function mode(enabled) {
    if(ai===enabled) return;
    ai=enabled;
    clearCredentials();
    el('modeName').textContent=enabled?providerTitle():'手动 · 离线可用';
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
    const controls=disabled=>document.querySelectorAll('button,input,textarea,select').forEach(c=>c.disabled=disabled);
    controls(true);
    el('notice').textContent='';
    el('notice').removeAttribute('style');
    try {
        if(markers?.owner) await stopOverlay();
        await task();
    } catch(e) {
        if(!last) statusText('');
        else if(!cards.size) statusText('待复检 · 请返回原图页重试','pending');
        el('notice').textContent=e.message||String(e);
    }
    finally {
        busy=false;
        controls(false);
        syncOverlay();
        el('again').disabled=!last;
        if(el('view').dataset.page!=='check') page(el('view').dataset.page);
        if(el('notice').textContent && !el('notice').style.color) el('view').scrollTop=0;
    }
}
function focusGroup(group,scroll=false) {
    if(active) cards.get(active).classList.remove('current');
    active=group;
    const card=cards.get(group);
    card.classList.add('current');
    if(ai) renderChat(group);
    page('check');
    if(scroll) card.scrollIntoView({block:'start'});
}
async function jump(group) {
    const result=await locate(last,group,ownedId);
    ownedId=result.ownedId;
    if(ai) await refreshSpace(last,group);
    el('notice').style.color='#09694f';
    el('notice').textContent='已选中并缩放至 '+group.item.primitiveId+'，可最小化窗口查看。';
    focusGroup(group,true);
}
function showRevision(current,previous) {
    const d=compareRevision(previous,current);
    const root=el('revision');
    root.replaceChildren();
    const uncertain=d.changes?.uncertain.length || 0;
    const incomplete=!d.complete || d.rats===null || !!uncertain ||
        (previous && (!d.changes || d.beforeRats===null));
    const state=incomplete?'pending':d.rats?'violated':current.report.status;
    const title=incomplete?'待复检':d.rats?(d.addedRats.length?'出现新飞线':'仍有飞线'):
        state==='passed'?'所选检查通过':d.changes?.added.length?'出现新违规':'发现违规';
    const count=(d.changes?previous.report.violationCount+' → ':'')+current.report.violationCount;
    statusText(title+' · '+(d.rats?'所选规则 ':'')+count+' 条违规',state);
    root.dataset.state=state;
    const seen=n=>n===null?'未知':n;
    const ratCount=(previous?seen(d.beforeRats)+' → ':'')+seen(d.rats);
    add(root,'strong','全板飞线 '+ratCount+' 条');
    if(d.rats===null || d.beforeRats===null)
        add(root,'p','飞线数据不完整，无法确认连接变化。').className='risk';
    if(!d.complete || (previous && !d.changes))
        add(root,'p','规则数据不完整，暂不判断修复情况。').className='risk';
    if(d.changes) {
        const {fixed,remaining,added,uncertain}=d.changes;
        const totals='已解决 '+fixed.length+' · 仍存在 '+remaining.length+' · 新增 '+added.length;
        add(root,'div',totals+(uncertain.length?' · 待核对 '+uncertain.length:''));
        const list=add(root,'details','');
        list.open=fixed.length+remaining.length+added.length+uncertain.length<=2;
        add(list,'summary','查看逐项变化');
        const label=i=>(i.net?i.net+' · ':'')+labels[i.type]+' · '+i.id;
        for(const i of fixed) add(list,'p','已解决 · '+label(i)+' · '+i.measuredMil+
            (i.after===undefined?' mil → 达标':' → '+i.after+' mil'));
        for(const i of remaining) add(list,'p','仍存在 · '+label(i)+' · '+i.before+' → '+i.measuredMil+' mil');
        for(const i of added) add(list,'p','新增 · '+label(i)+' · '+i.measuredMil+' mil').className='risk';
        for(const i of uncertain) add(list,'p','待核对 · '+label(i)+' · 无法确认原图元身份');
        if(!list.querySelector('p')) list.remove();
        if(uncertain.length) add(root,'small','原违规已不在列表中，请核对图元是否删除、换网或重画。');
    }
    const describe=r=>r.net+' · '+r.a+' ↔ '+r.b;
    const rows=[];
    const addedSet=new Set(d.addedRats);
    for(const r of d.addedRats) rows.push('新增飞线 · '+describe(r));
    for(const r of current.rats||[]) if(!addedSet.has(r)) rows.push('当前飞线 · '+describe(r));
    for(const r of d.removedRats) rows.push('飞线消失 · '+describe(r));
    if(rows.length) {
        add(root,'p',rows[0]).className=d.rats?'risk':'';
        if(rows.length>1) {
            const more=add(root,'details','');
            add(more,'summary','其余 '+(rows.length-1)+' 条飞线记录');
            for(const row of rows.slice(1)) add(more,'p',row);
        }
    }
    if(d.rats) add(root,'small','请核对飞线两端，接回后保存并复检。');
    else if(previous && d.rats===0) add(root,'small','当前未见飞线，仍需在 EDA 执行完整 DRC。');
}

function show(snapshot,previous,preferred) {
    const {report,groups}=snapshot;
    showRevision(snapshot,previous);
    const result=el('result');
    for(const row of report.checks) {
        const line=add(result,'div','');
        line.className='check';
        line.dataset.state=row.status;
        add(line,'span',labels[row.type]+' ≥ '+Number(row.thresholdMil.toPrecision(8))+' mil');
        add(line,'span',row.reason || (row.status==='passed'?'通过':'违规')+' · 最小 '+row.minimumMeasuredMil+' mil');
    }
    const lines=groups.filter(g=>g.item.primitiveType==='Line');
    let lineIndex=0;
    for(const [index,group] of groups.entries()) {
        const card=add(result,'article','');
        cards.set(group,card);
        const {primitiveType,primitiveId,position,layer}=group.item;
        const {x,y}=position.canvasMil;
        const name=({Line:'走线',Pad:'焊盘',Via:'过孔',Pour:'铺铜'})[primitiveType]||primitiveType;
        add(card,'strong',name+' '+(index+1)+' / '+groups.length+' · '+group.issues.length+' 项违规');
        add(card,'div',(group.item.net || primitiveType)+' · '+primitiveId);
        add(card,'p','层 '+(layer??'—')+' · 画布 ('+x+', '+y+') mil');
        for(const issue of group.issues) {
            add(card,'small',labels[issue.type]+' · mil');
            const metric=add(card,'div','');
            metric.className='metric';
            const m=issue.measuredMil, t=issue.thresholdMil;
            for(const [key,value] of [['实测值',m],['最小要求',t],['差值',Number((m-t).toFixed(6))]]){
                const field=add(metric,'span',key);
                add(field,'em',String(value));
            }
        }
        const actions=add(card,'div','');
        actions.className='actions';
        if(primitiveType==='Line') {
            const i=lineIndex++;
            const link=(text,target)=>{
                const button=add(text==='定位'?card:actions,'button',text);
                if(text==='定位') button.className='locate';
                button.onclick=()=>guard(()=>jump(target));
            };
            link('定位',group);
            if(i>0) link('上一条',lines[i-1]);
            if(i+1<lines.length) link('下一条',lines[i+1]);
        }
        const destinations=ai?['chat']:[];
        if(primitiveType==='Line') destinations.push('plan');
        for(const dest of destinations)
            add(actions,'button',dest==='chat'?'追问':'方案预览').onclick=()=>guard(async()=>{
                await refreshSpace(snapshot,group);
                focusGroup(group,true);
                if(!ai) renderChat(group);
                page(dest);
            });
    }
    if(groups.length) focusGroup(groups.find(g=>g.item.primitiveId===preferred?.primitiveId &&
        g.item.primitiveType===preferred.primitiveType) || groups[0]);
}
async function run(repeat) {
    const previous=repeat?last:null;
    const preferred=previous && active?.item;
    reset(repeat);
    if(ai) reserveMil();
    const ctx=previous?.ctx || await context();
    await verify(ctx);
    el('board').textContent=ctx.name;
    let rules=previous?.rules;
    if(!rules && ai){
        statusText('正在理解检查要求…');
        const text=el('request').value.trim();
        if(!text) throw Error('请输入检查要求。');
        rules=(await modelRequest({action:'plan',text})).rules;
        connection(directAI()?'已通过 DeepSeek 解析条件。':'已连接本机 Pado 服务。');
    } else if(!rules) {
        rules=[];
        for(const [id,type] of [['width',WIDTH],['edge',EDGE]]) {
            if(el(id).validity.badInput) throw Error('请填写有效数值。');
            if(el(id).value) rules.push({type,thresholdMil:Number(el(id).value)});
        }
    }
    statusText('正在读取 PCB…');
    const snapshot=await readRevision(ctx,rules);
    last=snapshot;
    el('settings').open=snapshot.report.status==='pending';
    show(snapshot,baseline||previous,preferred);
    if(snapshot.rats && snapshot.report.status!=='pending' && !snapshot.report.pendingCount)
        baseline=snapshot;
    page('check');
    if(ai && active) {
        const {textContent:savedStatus,dataset:{state}}=el('status');
        statusText('正在分析当前图元…');
        await advise(snapshot,active);
        statusText(savedStatus,state);
        if(!repeat) page('chat');
    }
}
function reserveMil() {
    const value=ai?el('reserve').valueAsNumber:Number(el('reserve').defaultValue);
    if(!Number.isFinite(value) || value<0.01) throw Error('邻铜预留请填写至少 0.01 mil。');
    return value;
}
async function refreshSpace(snapshot,group,trial) {
    const chat=chats.get(group);
    const space=await spaceFor(snapshot,group,reserveMil(),trial===undefined?chat?.space?.summary.connections?.trial:trial);
    if(!chat || JSON.stringify(space)!==JSON.stringify(chat.space)) chats.set(group,{space});
    return space;
}
async function confirmSpace(snapshot,group,space) {
    try {
        sameSpace(space,await spaceFor(snapshot,group,reserveMil(),space?.summary.connections?.trial));
    } catch(e) {
        // A stale displacement is unsafe to keep on screen even if the reply is dropped.
        chats.set(group,{error:e.message});
        renderChat(group);
        throw e;
    }
}
function renderSpace(tip,space,group) {
    const s=space.summary;
    const box=add(tip,'div','');
    box.className='space '+s.state;
    if(s.state==='unknown') {
        add(box,'strong','空间待核查');
        add(box,'p',space.reason);
        return;
    }
    const names={Line:'走线',Pad:'焊盘',Via:'过孔',Edge:'板框'};
    const signed=v=>v>0?'+'+v:String(v);
    const trial=s.connections?.trial;
    if(space.links) {
        const {contacts,reachable,partial}=space.links;
        const lost=contacts.filter(o=>o.state==='lost');
        const uncertain=partial || !contacts.length || contacts.some(o=>o.state!=='kept');
        const title=lost.length?'单移有断线风险':uncertain?'连接待核查':'原有局部接触仍在';
        add(box,'strong',title+' · '+group.item.net);
        if(uncertain || ['edge','copper'].includes(s.connections.clearance)) box.classList.add('blocked');
        const pads=reachable.filter(o=>o.kind==='Pad').map(o=>o.reference || o.id);
        if(pads.length) add(box,'p','同层可达焊盘 · '+pads.join('、'));
        const where={start:'起点',end:'终点',middle:'中段',both:'两端'};
        const state={kept:'保持接触',uncertain:'接触待核查',untested:'未试移',lost:'失去接触'};
        for(const o of contacts) {
            const row=add(box,'div',where[o.at]+' · '+names[o.kind]+' '+(o.reference||o.id)+' · '+state[o.state]+
                (o.state==='lost'?'，铜间隙 '+o.gap+' mil':''));
            if(o.state==='lost') row.className='risk';
            if(o.kind==='Line' && o.state==='lost' && ['start','end'].includes(o.at)) {
                const points=reachable.find(obj=>obj.id===o.id)?.geometry.points || [];
                const {dataMil,canvasMil}=group.item[o.at];
                const i=points.findIndex(p=>Math.hypot(p.x-dataMil.x,p.y-dataMil.y)<1e-6);
                if(i>=0) {
                    const {dx,dy}=trial||s;
                    add(box,'small','若联动，请核对邻段'+(i?'终点':'起点')+'能否接到画布 ('+
                        spaceRound(canvasMil.x+dx)+', '+spaceRound(canvasMil.y+dy)+') mil。');
                }
            }
        }
        if(lost.some(o=>o.kind==='Line')) add(box,'p','请联动调整脱开的邻段，或保留连接点并补折线。');
        if(lost.some(o=>o.kind!=='Line')) add(box,'p','固定焊盘或过孔位置，保留引出段后再转折。');
        if(!contacts.length) add(box,'small','未识别到直接同网接触。');
        if(partial) add(box,'small','仅能追踪部分连接。');
        add(box,'small','仅判断本层局部铜接触，请核对飞线和 DRC。');
        if(trial) {
            add(box,'p','假设单移 ΔX '+signed(trial.dx)+'，ΔY '+signed(trial.dy)+' mil · 线宽 '+s.targetWidth+' mil');
            add(box,'p','试移后板边净距 '+space.trial.edge+' mil');
            if(s.connections.clearance!=='clear') add(box,'div','试移未满足板边或邻铜预留。').className='risk';
            return;
        }
    } else add(box,'small','未取得有效网络，无法判断断线风险。');
    const title=s.state==='blocked'?'无法确认可直移 · '+names[s.limit]+'限制':
        s.state==='widen'?'可试原地加宽':'中心线试移 · ΔX '+signed(s.dx)+'，ΔY '+signed(s.dy)+' mil';
    add(box,'strong',(space.links?'空间试算 · ':'')+title);
    if(s.state==='shift') {
        const moved=({canvasMil:p})=>'('+spaceRound(p.x+s.dx)+', '+spaceRound(p.y+s.dy)+')';
        add(box,'small','目标画布端点 '+moved(group.item.start)+' → '+moved(group.item.end)+' mil');
    }
    add(box,'p','线宽 '+s.width+' → '+s.targetWidth+' mil · 板边 '+s.edgeGap+
        (s.finalEdge===undefined?'':' → '+s.finalEdge)+' mil');
    if(s.need>0) add(box,'p','至少移动 '+s.need+' mil · '+names[s.limit]+'限制下最多 '+s.room+' mil');
    for(const kind of ['Pad','Line','Via']) {
        const item=space.near.find(o=>o.kind===kind);
        if(item) add(box,'small',names[kind]+' '+item.id+' · 投影间隔 '+item.gap+' mil');
    }
    add(box,'small','邻铜预留 '+s.reserve+' mil。仅试算整段平移，请核对端点连接并运行 DRC。');
}
function trialControls(tip,group,space) {
    const s=space.summary;
    const values=s.connections.trial || s;
    const row=add(tip,'div','');
    row.className='row trial';
    const fields=['dx','dy'].map((key,i)=>{
        const label=add(row,'label',i?'ΔY · mil':'ΔX · mil');
        const input=add(label,'input','');
        input.type='number';
        input.step='any';
        input.value=values[key]??0;
        return input;
    });
    add(row,'button','试移并分析').onclick=()=>guard(async()=>{
        const [dx,dy]=fields.map(f=>f.valueAsNumber);
        if(![dx,dy].every(Number.isFinite)) throw Error('请输入有效的试移距离。');
        await advise(last,group,{dx,dy});
    });
    if(s.connections.trial) add(tip,'button','恢复自动试算').onclick=()=>guard(()=>advise(last,group,null));
    add(tip,'small','按目标线宽试算，仅移动当前线段，不修改 PCB。');
}
function showFacts(tip,group,space) {
    const facts=add(tip,'div','');
    facts.className='facts';
    for(const issue of group.issues)
        add(facts,'div',labels[issue.type]+' '+issue.measuredMil+' mil · 要求 ≥ '+issue.thresholdMil+' mil');
    if(group.item.primitiveType!=='Line') return;
    const s=space?.summary;
    if(!space?.links) {
        add(facts,'div','缺少同网连接数据，无法判断断线风险。');
        return;
    }
    const trial=s.connections.trial;
    const delta=trial || (s.state==='shift'?s:null);
    const move=delta?'ΔX '+delta.dx+' · ΔY '+delta.dy+' mil':s.state==='widen'?'原地加宽':'无可确认的位移';
    add(facts,'div',(trial?'指定试移':'自动试算')+' · '+move+' · 目标线宽 '+s.targetWidth+' mil');
    const {contacts,partial}=space.links;
    const lost=contacts.filter(c=>c.state==='lost');
    const ends={start:'起点',end:'终点',middle:'中段',both:'两端'};
    for(const c of lost)
        add(facts,'div',ends[c.at]+'可能断开 · '+(c.reference||c.id)+' · 间隙 '+c.gap+' mil').className='risk';
    if(!lost.length) add(facts,'div',partial||!contacts.length||contacts.some(c=>c.state!=='kept')?
        '局部连接待核查':'局部接触保持 · 仍需核对整网飞线');
}
function renderChat(group) {
    const tip=el('tip');
    tip.replaceChildren();
    const chat=chats.get(group) || {};
    chats.set(group,chat);
    const {suggestion,previous,space}=chat;
    showFacts(tip,group,space);
    const quick=add(tip,'div','');
    quick.className='quick';
    const progress=add(tip,'small','');
    progress.className='quickStatus';
    progress.setAttribute('role','status');
    if(previous) {
        add(tip,'strong','你问 · '+previous.question);
        add(tip,'p',previous.answer).className='answer';
    }
    if(!ai && !space) return;
    if(space) {
        const plan=add(tip,'div','');
        plan.className='plan';
        canvasTools(plan,space,group);
        if(space.links) trialControls(plan,group,space);
        renderSpace(plan,space,group);
        add(plan,'small','仅显示局部几何试算，不写入 PCB。');
        if(!ai) return;
        const back=add(plan,'button','返回 AI 助手');
        back.onclick=()=>leave('chat');
        const open=add(tip,'button','查看方案预览 →');
        open.className='preview';
        open.onclick=previewCurrent;
    }
    if(suggestion && !previous) {
        add(tip,'strong',suggestion.hintNote || 'AI 建议');
        if(suggestion.fallbackReason) add(tip,'div',suggestion.fallbackReason);
        add(tip,'p','为什么 · '+suggestion.why);
        add(tip,'p','怎么改 · '+suggestion.how);
    }
    if(chat.error) add(tip,'p',chat.error).className='risk';
    if(chat.error || suggestion?.hintNote)
        add(tip,'button','重新测量并重试建议').onclick=()=>guard(()=>run(true));
    const input=add(tip,'textarea','');
    input.placeholder='例如，空间有限时该怎么调整？';
    input.setAttribute('aria-label','针对当前图元追问');
    input.maxLength=300;
    input.rows=2;
    input.value=chat.draft || '';
    input.oninput=()=>{chat.draft=input.value;};
    const send=add(tip,'button','发送追问');
    send.className='send';
    const note=add(tip,'small','仅保留此图元最近一轮问答，复检后清空。');
    const ask=(question,shortcut=false)=>guard(async()=>{
        if(!question) {note.textContent='请输入问题。';return;}
        progress.textContent='正在核对当前图元…';
        try {
            await confirmSpace(last,group,chat.space);
            progress.textContent='正在回答「'+question+'」…';
            const reply=await modelRequest({action:'ask',primitiveType:group.item.primitiveType,
                issues:group.issues,space:chat.space?.summary,question,previous});
            await confirmSpace(last,group,chat.space);
            if(!reply.answer) throw Error('没有收到有效回答，请重试。');
            chat.previous={question,answer:reply.answer};
            if(!shortcut) chat.draft='';
            renderChat(group);
        } catch(e) {
            progress.textContent='未更新回答 · '+e.message;
        }
    });
    send.onclick=()=>ask(input.value.trim());
    const questions=['为什么','怎么改'];
    if(space?.links) questions.push('移动后会断线吗');
    for(const question of questions) {
        const button=add(quick,'button',question);
        button.setAttribute('aria-pressed',String(previous?.question===question));
        button.onclick=()=>ask(question,true);
    }
}
async function advise(snapshot,group,trial) {
    const tip=el('tip');
    tip.textContent='正在读取周边几何…';
    let current;
    try {
        const space=await refreshSpace(snapshot,group,trial);
        current=space;
        if(!ai) return renderChat(group);
        tip.textContent='正在分析当前图元…';
        if(space) renderSpace(tip,space,group);
        const suggestion=await modelRequest({action:'advise',primitiveType:group.item.primitiveType,
            issues:group.issues,space:space?.summary});
        await confirmSpace(snapshot,group,space);
        const chat=chats.get(group);
        delete chat.error;
        chat.suggestion=suggestion;
    } catch(e) {
        const chat=chats.get(group);
        if(!current || chat.space!==current) chats.set(group,{});
        chats.get(group).error='未取得建议 · '+e.message;
    }
    renderChat(group);
}
el('manual').onclick=()=>mode(false);
el('ai').onclick=()=>mode(true);
el('start').onclick=()=>el('view').dataset.page==='check'?guard(()=>run(false)):leave('check');
el('again').onclick=()=>guard(()=>run(true));
el('ping').onclick=()=>guard(async()=>{
    connection('正在连接…');
    try {
        const result=await modelRequest({action:'ping'});
        if(directAI()) connection(result.ready?'模型列表包含 deepseek-flash，未请求推理。':'未找到 deepseek-flash 模型。',!result.ready);
        else connection(result.ready?'已连接本机 Pado 服务。':'服务响应不完整。',!result.ready);
    } catch(e) {connection(e.message,true);}
});
function providerTitle(){return directAI()?'AI · DeepSeek':'AI · 本机服务';}
function clearCredentials(){
    el('code').value=el('apiKey').value='';
    connection(directAI()?'输入密钥后可测试连接，仅查询模型列表。':'双击 Start-Pado.cmd，输入本次配对码。');
}
el('provider').onchange=()=>{
    clearCredentials();
    reset();
    el('modeName').textContent=providerTitle();
    el('apiKey').hidden=el('directNote').hidden=!directAI();
    el('code').hidden=directAI();
};
el('apiKey').oninput=()=>connection('请点击「测试连接」查询模型列表。');
el('code').oninput=()=>connection('请点击「测试连接」确认配对码。');
for(const id of ['request','width','edge','reserve']) el(id).oninput=()=>reset();
context().then(ctx=>el('board').textContent=ctx.name).catch(e=>{if(!busy&&!last)statusText(e.message);});
