"""Test packaged bindings and replay a saved inspection with stubbed AI results."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
browser = shutil.which('msedge') or Path(os.environ.get('ProgramFiles(x86)', '')) / 'Microsoft/Edge/Application/msedge.exe'
(ROOT / 'work').mkdir(exist_ok=True)
with TemporaryDirectory(dir=ROOT / 'work', ignore_cleanup_errors=True) as temp:
    page = Path(temp) / 'probe.html'
    with ZipFile(ROOT / 'outputs/pado.eext') as package:
        html = package.read('iframe/index.html').decode()
        entry = package.read('dist/index.js').decode()
    records = ROOT / 'docs/bridge-evidence/v034'
    snapshots = [json.loads((records / (name+'.json')).read_bytes())['value']
                 for name in ('before', 'middle', 'after')]
    spaces = [json.loads((records.parent / 'v035' / (name+'.json')).read_bytes())['value']
              for name in ('before','open-space','pad-block','line-block','move-advice')]
    wires = [json.loads((records.parent / 'v036' / (name+'.json')).read_bytes())['value']
             for name in ('before','auto','widen','shift','far','advice','answer')]
    # In the disposable page only, replace I/O inside the packaged closure.
    probe = """
        const [fixture,middle,after] = FIXTURE;
        let board=fixture, adviceCount=0, plans=0, switched=false;
        const asks=[];
        context=async()=>fixture.ctx;
        verify=async()=>{if(switched)throw Error('图页已切换');};
        measure=async()=>board;
        post=async()=>({ready:true});
        job=async(_,req)=>{
            if(req.action==='plan'){plans++;return {rules:fixture.rules};}
            if(req.action==='ask'){
                asks.push(req);
                if(req.question==='过期') board=after;
                return {answer:'回答'+asks.length};
            }
            const advice={why:'原因',how:'保存后复检'};
            return ++adviceCount===1?{...advice,hintNote:'模板',fallbackReason:'超时'}:advice;
        };
        let selection=[];
        window.eda={pcb_SelectControl:{
            getAllSelectedPrimitives_PrimitiveId:async()=>selection,
            doSelectPrimitives:async ids=>{selection=ids;return true;},
            clearSelected:async()=>{selection=[];}
        },dmt_EditorControl:{zoomToSelectedPrimitives:async()=>true}};
        const action=async name=>[...document.querySelectorAll('article.current button')]
            .find(b=>b.textContent===name).onclick();
        const tab=name=>document.querySelector('#tabs [data-page="'+name+'"]').click();
        const ask=async text=>{
            tab('chat');
            el('tip').querySelector('textarea').value=text;
            await el('tip').querySelector('.send').onclick();
        };
        window.addEventListener('load',async()=>{
            let options;
            eda.sys_IFrame={openIFrame:async(...args)=>{options=args[4];}};
            eda.sys_Window={getViewportSize:async()=>({width:1291,height:676})};
            await edaEsbuildExportName.openPado();
            if(options.x!==838 || options.y!==72 || options.minimizeStyle!=='collapsed') return;
            delete eda.sys_Window;
            await edaEsbuildExportName.openPado();
            if('x' in options || 'y' in options) return;
            el('code').value='test';
            tab('check');
            await el('start').onclick();
            if(!el('tip').textContent.includes('超时')) return;
            if(el('tip').querySelectorAll('.quick button').length!==2) return;
            const summary=el('status').textContent;
            await el('ping').onclick();
            if(!summary || summary!==el('status').textContent) return;
            await [...el('tip').querySelectorAll('button')].find(b=>b.textContent.includes('重试建议')).onclick();
            if(adviceCount!==2 || plans!==1 || !el('tip').textContent.includes('AI 建议')
                || /正在分析|超时/.test(el('tip').textContent)) return;
            await action('定位');
            await ask('第一个');
            await ask('然后呢');
            if(asks[1].previous.answer!=='回答1' || asks[1].issues.length!==2) return;
            await action('下一条');
            if(selection[0]!==fixture.groups[1].item.primitiveId || el('tip').textContent.includes('回答2')) return;
            await ask('第二个');
            if(asks[2].previous || asks[2].issues.length!==1) return;
            await action('上一条');
            if(!el('tip').textContent.includes('回答2')) return;
            board=middle;
            await ask('过期前');
            if(asks.length!==3 || !el('tip').textContent.includes('变化')) return;
            switched=true;
            await el('again').onclick();
            if(el('again').disabled || el('tip').textContent) return;
            switched=false;
            await el('again').onclick();
            if(!el('status').textContent.includes('3 → 1') || el('tip').textContent.includes('回答')) return;
            await ask('过期');
            if(asks[3].previous || el('tip').textContent.includes('回答4') || !el('tip').textContent.includes('变化')) return;
            await el('again').onclick();
            if(!el('status').textContent.includes('1 → 0') || el('tip').textContent || plans!==1) return;
            const [original,open,pad,line,advice]=SPACE_DATA;
            if(!testSpace(open,pad,line)) return;
            board=original;
            let space=open, sent;
            readSpace=async()=>space;
            job=async(_,req)=>{
                if(req.action==='plan') return {rules:original.rules};
                sent=req.space;
                if(req.action==='ask'){space=pad;return {answer:'stale-answer'};}
                return advice.result;
            };
            tab('check');
            await el('start').onclick();
            if(sent!==open.summary || !el('tip').textContent.includes('ΔY +8')
                || !el('tip').textContent.includes('(245, -71) → (345, -71)')
                || !el('tip').textContent.includes('最多 14 mil')) return;
            await ask('可以直接平移吗？');
            if(!el('tip').textContent.includes('邻近图元') || /stale-answer|ΔY/.test(el('tip').textContent)) return;
            await action('追问');
            if(!el('tip').textContent.includes('焊盘限制') || !el('tip').textContent.includes('最多 6 mil')) return;
            const [circuit,automatic,widen,shift,far,recommend,reply]=WIRE_DATA;
            if(!testWires([automatic,widen,shift,far])) return;
            board=circuit;
            let changed=false;
            const shortcuts=[];
            readSpace=async(g,r,reserve,trial)=>changed?far:trial?.dy===-20?shift:automatic;
            job=async(_,req)=>{
                if(req.action==='plan') return {rules:circuit.rules};
                sent=req.space;
                if(req.action==='ask'){
                    if(req.question==='变化后') changed=true;
                    shortcuts.push(req);
                    return reply.result;
                }
                return sent.connections.trial?recommend.result:{why:'保持',how:'保存复检'};
            };
            tab('check');
            await el('start').onclick();
            const tip=el('tip');
            if(el('view').dataset.page!=='chat'||!tip.querySelector('.send').offsetWidth) return;
            const shortcut=label=>[...tip.querySelectorAll('.quick button')].find(b=>b.textContent===label).onclick();
            const draft=tip.querySelector('textarea');
            draft.value='未发送';
            draft.oninput();
            await shortcut('为什么');
            await shortcut('怎么改');
            if(shortcuts[0].question!=='为什么'||shortcuts[1].previous.question!=='为什么'
               ||shortcuts[1].question!=='怎么改'||tip.querySelector('textarea').value!=='未发送'
               ||shortcuts[0].issues[0].measuredMil!==6||shortcuts[0].space!==automatic.summary) return;
            tab('check');
            if(!el('result').querySelector('.metric').offsetWidth || el('settings').open) return;
            await action('方案预览');
            if(!tip.querySelector('.trial').offsetWidth||tip.querySelector('.send').offsetWidth) return;
            if(!tip.textContent.includes('R1.2') || !tip.textContent.includes('D1.1')) return;
            tip.querySelectorAll('.trial input')[1].value='-20';
            await tip.querySelector('.trial button').onclick();
            if(sent.connections.trial.dy!==-20 || !tip.textContent.includes('单移有断线风险')
              || !tip.textContent.includes('邻段起点') || !tip.textContent.includes('8.5 mil')) return;
            tip.querySelector('.plan > button:last-child').click();
            await shortcut('移动后会断线吗');
            if(shortcuts[2].previous||shortcuts[2].space.connections.trial.dy!==-20
                ||!tip.querySelector('.facts').textContent.includes('8.5 mil')) return;
            await tip.querySelector('.preview').onclick();
            if(el('view').dataset.page!=='plan'||!tip.querySelector('.trial').offsetWidth) return;
            const editor=eda.dmt_EditorControl, events=[];
            let fail=false;
            editor.generateIndicatorMarkers=async(shapes,color,width,zoom,id)=>{
                events.push({op:'draw',shapes,id}); return true;
            };
            editor.removeIndicatorMarkers=async id=>{events.push({op:'remove',id});return !fail;};
            const draw=mode=>tip.querySelector('[data-overlay="'+mode+'"]').onclick();
            await draw('linked');
            await tip.querySelector('.plan > button:last-child').onclick();
            if(events.length!==2||events[1].op!=='remove'||el('view').dataset.page!=='chat') return;
            events.length=0;
            await ask('变化后');
            if(!tip.textContent.includes('已变化') || tip.textContent.includes(reply.result.answer)) return;
            changed=false;
            tab('check');
            await action('追问');
            changed=true;
            await tip.querySelector('.preview').onclick();
            if(el('view').dataset.page!=='chat'||tip.querySelector('.preview')||
                !tip.textContent.includes('已变化')) return;
            el('manual').click();
            if(el('tip').textContent || !el('again').disabled) return;
            // Offline path and temporary markers. Use the same geometry as the real board.
            changed=false;
            await el('start').onclick();
            await action('方案预览');
            if(!tip.querySelector('.trial') || tip.querySelector('.send')) return;
            tip.querySelectorAll('.trial input')[1].value='-20';
            await draw('single');
            if(events.length || !el('notice').textContent.includes('请先点')) return;
            await tip.querySelector('.trial button').onclick();
            await draw('single');
            if(el('overlay').hidden || events[0].shapes[1].type!=='circle') return;
            await draw('linked');
            if(events[1].op!=='remove'||events[2].shapes[1].type!=='line') return;
            fail=true;
            await el('exitOverlay').onclick();
            if(el('overlay').hidden||!el('notice').textContent.includes('重试退出')) return;
            fail=false;
            await el('exitOverlay').onclick();
            if(!el('overlay').hidden || events.length!==5) return;
            await draw('single');
            await el('start').onclick();
            if(!el('overlay').hidden || el('view').dataset.page!=='check') return;
            await action('方案预览');
            await draw('single');
            switched=true;
            await watchOverlay();
            switched=false;
            if(!el('overlay').hidden || events.at(-1).op!=='remove') return;
            await draw('single');
            await el('again').onclick();
            if(!el('overlay').hidden || events.at(-1).op!=='remove') return;
            await action('方案预览');
            await draw('single');
            window.dispatchEvent(new Event('pagehide'));
            await new Promise(resolve=>setTimeout(resolve,0));
            if(!el('overlay').hidden || events.at(-1).op!=='remove' ||
                events.some(e=>e.id!==circuit.ctx.tabId)) return;
            if(previewPaths(far).linked || !previewPaths(widen).widthOnly) return;
            const reversed=structuredClone(shift);
            reversed.links.reachable.find(o=>o.kind==='Line'&&o.at==='end').geometry.points.reverse();
            if(JSON.stringify(previewPaths(reversed))!==JSON.stringify(previewPaths(shift))) return;
            document.body.dataset.retry='yes';
        });
        function testSpace(open,pad,line) {
            const rules={widthMil:8,edgeMil:20};
            for(const x of [open,pad,line]) {
                const actual=corridor(x.target,x.outline,x.near,rules,6);
                if(JSON.stringify(actual.summary)!==JSON.stringify(x.summary)) return false;
            }
            const run=(points,reserve=6,near=[])=>corridor({...open.target,points},
                open.outline,near,rules,reserve).summary;
            const pts=open.target.points;
            return run([...pts].reverse()).dy===8 &&
                run([{x:16,y:100},{x:16,y:200}]).dx===8 &&
                run([{x:300,y:884},{x:400,y:884}]).dy===-8 &&
                run([{x:300,y:300},{x:350,y:350}]).state==='widen' &&
                run([{x:16,y:16},{x:116,y:16}]).state==='blocked' &&
                run(pts,12,open.near).room===8 && run(pts,12,open.near).state==='shift' &&
                run(pts,12.01,open.near).state==='blocked';
        }
        function testWires(samples) {
            for(const x of samples) {
                const objects=x.links.reachable;
                const links=connections(x.target,'LED_A',objects);
                const copy={target:x.target,summary:{...x.summary},outline:x.outline};
                predictContacts(copy,links,x.summary.connections.trial);
                if(JSON.stringify(copy.links.contacts)!==JSON.stringify(x.links.contacts)) return false;
            }
            const {target}=samples[0];
            const [p,q]=target.points;
            const branch={kind:'Line',id:'T',net:'LED_A',geometry:{radius:3,points:[
                {x:p.x+50,y:p.y},{x:p.x+50,y:p.y+100}]}};
            const links=connections(target,'LED_A',[branch,{...branch,id:'other',net:'VCC'}]);
            if(links.direct.length!==1 || links.direct[0].at!=='middle') return false;
            if(connections(target,'',[{...branch,net:''}]).direct.length) return false;
            const tangent={points:[{x:q.x+6,y:q.y}],radius:3};
            if(copperGap(target,tangent)!==0) return false;
            const rotated={points:[{x:p.x-10,y:p.y}],padShape:{kind:'RECT',rx:12,ry:4,angle:Math.PI/2}};
            return Math.abs(copperGap(target,rotated)-3)<1e-6;
        }
    """.replace('FIXTURE', json.dumps(snapshots)).replace('SPACE_DATA', json.dumps(spaces)).replace('WIRE_DATA',json.dumps(wires))
    html = html.replace('})();\n</script>',entry+'\n'+probe+'})();\n</script>')
    page.write_text(html.replace('</body>', """<script>
        const get=id=>document.getElementById(id);
        if(typeof get('start').onclick==='function' && typeof get('ping').onclick==='function'){
            get('ai').click();
            if(!get('prompt').hidden && get('limits').hidden) document.body.dataset.bound='yes';
        }
    </script></body>"""),encoding='utf-8')
    result = subprocess.run([browser, '--headless','--disable-gpu','--no-first-run',
                             '--user-data-dir='+str(page.parent/'profile'), '--dump-dom',page.as_uri()],
                            capture_output=True,check=True,timeout=25)
    assert b'<body data-bound="yes" data-retry="yes">' in result.stdout
    print('PASS bindings, quick questions, navigation, corridor, contacts, trial, stale reply, marker switching and cleanup')
