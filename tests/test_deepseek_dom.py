"""Run the packaged provider against recorded PCB facts and a fake EDA transport."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EDGE = shutil.which('msedge') or Path(os.environ['ProgramFiles(x86)']) / 'Microsoft/Edge/Application/msedge.exe'

PROBE = """
window.addEventListener('load',async()=>{
    const check=(ok,msg)=>{if(!ok) throw Error(msg);};
    try {
        const [board,space]=RECORDS;
        context=async()=>board.ctx;
        verify=async()=>{};
        measure=async()=>board;
        readSpace=async()=>space;
        const calls=[],secret='test-only-credential';
        let status=200,output;
        window.eda={sys_ClientUrl:{request:async(url,method,body,opts)=>{
            calls.push({url,method,body,opts});
            if(status===0) throw Error(secret);
            return {status,text:async()=>JSON.stringify(method==='GET'?{data:[{id:'deepseek-flash'}]}:
                {choices:[{finish_reason:'stop',message:{content:JSON.stringify(output || (calls.length===2?
                    {rules:board.rules}:calls.length===3?{why:'线宽不足',how:'加宽后复检'}:{answer:'核对端点'}))}}]})};
        }}};
        el('ai').click();
        const select=value=>{el('provider').value=value;el('provider').onchange();};
        el('code').value='local-only';
        select('deepseek');
        check(!el('code').value && !el('apiKey').hidden,'selector');
        await el('ping').onclick();
        check(!calls.length,'empty');
        el('apiKey').value=secret;
        await el('ping').onclick();
        check(calls[0].url==='https://api.deepseek.com/models' && calls[0].method==='GET' &&
            !calls[0].body && el('connection').textContent.includes('deepseek-flash'),'ping');
        await el('start').onclick();
        check(el('tip').textContent.includes('加宽后复检'),'advice '+el('notice').textContent+el('tip').textContent.slice(-80));
        for(const q of ['为什么','然后呢']){
            el('tip').querySelector('textarea').value=q;
            await el('tip').querySelector('.send').onclick();
        }
        check(calls.length===5 && el('tip').textContent.includes('核对端点'),'ask');
        for(const {url,method,body,opts} of calls.slice(1)){
            check(method==='POST' && url==='https://api.deepseek.com/chat/completions','endpoint');
            check(opts.headers.Authorization==='Bearer '+secret && !body.includes(secret) &&
                !/local-only|primitiveId|projectId|tabId|LED_A/.test(body),'privacy');
            check(JSON.parse(body).model==='deepseek-flash','model');
        }
        const facts=JSON.parse(JSON.parse(calls[4].body).messages[1].content);
        check(facts.previous.question==='为什么' && facts.space.connections.pads===2 &&
            facts.issues[0].measuredMil===6,'context');
        await el('again').onclick();
        check(calls.length===6 && !JSON.parse(JSON.parse(calls[5].body).messages[1].content).text,'repeat');
        const plan={action:'plan',text:'线宽 0.2032 mm，板边 20 mil'};
        output={rules:board.rules};
        check((await modelRequest(plan)).rules[0].thresholdMil===8,'units');
        for(const bad of [null,[],[9,20],[20,8],[8,8]]){
            output=bad?{rules:bad.map((thresholdMil,i)=>({...board.rules[i],thresholdMil}))}:{bad:true};
            let rejected=false;
            try{await modelRequest(plan);}catch{rejected=true;}
            check(rejected,'invalid plan');
        }
        output={why:'不会断线',how:'可以直接平移'};
        await el('again').onclick();
        check(el('tip').textContent.includes('本地测量提示') &&
            el('tip').textContent.includes('实测 6 mil') && !el('tip').textContent.includes('可以直接平移'),'fallback');
        for(status of [0,401,402,429,503]){
            await el('ping').onclick();
            check(el('connection').dataset.error==='true' && !document.body.innerText.includes(secret),'redaction');
        }
        select('codex');
        check(!el('apiKey').value && !last && !chats.size,'wipe');
        select('deepseek');
        el('apiKey').value=secret;
        el('manual').click();
        check(!el('apiKey').value,'offline');
        document.body.dataset.probe='pass';
    }catch(e){document.body.dataset.probe=e.message.slice(0,160);}
});
"""


class DirectTest(unittest.TestCase):
    def test_packaged_panel(self):
        with ZipFile(ROOT / 'outputs/pado.eext') as package:
            html = package.read('iframe/index.html').decode()
        records = ROOT / 'docs/bridge-evidence/v036'
        data = [json.loads((records / (name+'.json')).read_bytes())['value']
                for name in ('before', 'auto')]
        probe = PROBE.replace('RECORDS', json.dumps(data))
        with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            page = Path(temp) / 'panel.html'
            page.write_text(html.replace('})();\n</script>', probe+'})();\n</script>'), encoding='utf8')
            result = subprocess.run([EDGE, '--headless', '--disable-gpu', '--no-first-run',
                                     '--user-data-dir='+temp+'/profile', '--dump-dom', page.as_uri()],
                                    capture_output=True, check=True, timeout=30)
            body = result.stdout.decode().split('<body', 1)[1].split('>', 1)[0]
            self.assertIn('data-probe="pass"', body)


if __name__ == '__main__':
    unittest.main()
