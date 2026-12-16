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
    records = ROOT / 'docs/bridge-evidence/v034'
    snapshots = [json.loads((records / (name+'.json')).read_bytes())['value']
                 for name in ('before', 'middle', 'after')]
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
        const ask=async text=>{
            el('tip').querySelector('textarea').value=text;
            await el('tip').querySelector('.send').onclick();
        };
        window.addEventListener('load',async()=>{
            el('code').value='test';
            await el('start').onclick();
            if(!el('tip').textContent.includes('超时')) return;
            const summary=el('status').textContent;
            await el('ping').onclick();
            if(!summary || summary!==el('status').textContent) return;
            await el('tip').querySelector('button').onclick();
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
            el('manual').click();
            if(!el('tip').textContent && el('again').disabled) document.body.dataset.retry='yes';
        });
    """.replace('FIXTURE', json.dumps(snapshots))
    html = html.replace('})();\n</script>',probe+'})();\n</script>')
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
    print('PASS panel bindings, fallback, isolated follow-ups, navigation, stale replies, 3 -> 1 -> 0')
