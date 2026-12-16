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
    snapshot = json.loads((ROOT / 'docs/bridge-evidence/before.json').read_bytes())['value']
    # In the disposable page only, replace I/O inside the packaged closure.
    probe = """
        const fixture = FIXTURE;
        let reads=0, plans=0;
        context=async()=>fixture.ctx;
        verify=async()=>{};
        measure=async()=>{reads++;return fixture;};
        post=async()=>({ready:true});
        job=async(_,req)=>{
            if(req.action==='plan'){plans++;return {rules:fixture.rules};}
            const advice={why:'原因',how:'保存后复检'};
            return reads===1?{...advice,hintNote:'模板',fallbackReason:'超时'}:advice;
        };
        window.addEventListener('load',async()=>{
            el('code').value='test';
            await el('start').onclick();
            if(!el('tip').textContent.includes('超时')) return;
            const summary=el('status').textContent;
            await el('ping').onclick();
            if(!summary || summary!==el('status').textContent) return;
            await el('tip').querySelector('button').onclick();
            if(reads!==2 || plans!==1 || !el('tip').textContent.includes('AI 建议')
                || /正在分析|超时/.test(el('tip').textContent)) return;
            el('manual').click();
            if(!el('tip').textContent && el('again').disabled) document.body.dataset.retry='yes';
        });
    """.replace('FIXTURE', json.dumps(snapshot))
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
    print('PASS packaged panel bindings, fallback, retry, reset')
