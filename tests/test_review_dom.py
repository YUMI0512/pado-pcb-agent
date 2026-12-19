"""Exercise the packed recheck UI in Edge with measurements from revision_live.py."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'docs/extension-evidence/v044'
EDGE = shutil.which('msedge') or Path(os.environ.get('ProgramFiles(x86)', '')) / 'Microsoft/Edge/Application/msedge.exe'
FLOW = """
const records=RECORDS;
let sample=records.thin;
context=async()=>sample.ctx;
verify=async()=>{};
measure=async()=>sample;
const rats=()=>({items:sample.rats.map(r=>({net:r.net,startId:r.a,endId:r.b})),
    hasMore:false,total:sample.rats.length});
window.eda={
    pcb_Document:{getRatlines:rats},
    pcb_PrimitiveLine:{getAll:()=>sample.lines.map(l=>({
        getState_PrimitiveId:()=>l.id,getState_Layer:()=>1,
        getState_Net:()=>l.net,getState_LineWidth:()=>l.width
    }))}
};
async function check(name,first=false) {
    sample=records[name];
    await el(first?'start':'again').onclick();
    if(el('notice').textContent) throw Error(name+' '+el('notice').textContent);
}
function expect(text) {
    if(!el('inspection').innerText.includes(text)) throw Error(text);
}
async function replay() {
    const target=window.location.hash.slice(1);
    for(const name of Object.keys(records)) {
        await check(name,name==='thin');
        if(name===target) return;
        if(name==='unchanged') expect('仍存在 1');
        if(name==='alone') {
            expect('出现新飞线');
            expect('6 → 8 mil');
            expect('新增飞线 · LED_A');
            expect('全板飞线 0 → 1 条');
            if(el('status').dataset.state==='passed') throw Error('false pass');
        }
        if(name==='joint') {
            expect('全板飞线 1 → 0 条');
            expect('所选检查通过');
        }
        if(name==='replace') {
            expect('1 → 1 条违规');
            expect('已解决 1 · 仍存在 0 · 新增 1');
            expect('新增 · LED_A · 线宽 · '+sample.groups[0].item.primitiveId);
        }
        if(name==='final') expect('5 → 15 mil');
    }
    await check('thin',true);
    eda.pcb_Document.getRatlines=()=>({...rats(),hasMore:true});
    await check('alone');
    expect('待复检');
    eda.pcb_Document.getRatlines=rats;
    await check('alone');
    expect('全板飞线 0 → 1 条');
    await check('thin',true);
    eda.pcb_PrimitiveLine.getAll=()=>[];
    await check('joint');
    expect('待核对 1');
    expect('待复检');
    if(ratlineSnapshot({items:[],total:1,hasMore:false})!==null) throw Error('truncated');
    if(ratlineSnapshot({items:[{}],total:1,hasMore:false})!==null) throw Error('missing IDs');
    const [a]=records.alone.rats;
    const reverse=ratlineSnapshot({hasMore:false,total:1,items:[{net:a.net,startId:a.b,endId:a.a}]});
    if(unmatchedRats(reverse,[a]).length) throw Error('reverse');
    if(!unmatchedRats([{...a,net:'GND'}],[a]).length) throw Error('changed net');
    document.body.dataset.review='passed';
}
window.addEventListener('load',()=>replay().catch(e=>document.body.dataset.fail=e.message));
"""


def page_html():
    with ZipFile(ROOT / 'outputs/pado.eext') as package:
        html = package.read('iframe/index.html').decode()
    records = {n: json.loads((DATA/(n+'.json')).read_bytes())['value']['current']
               for n in ('thin','unchanged','alone','joint','reset','replace','final')}
    hook = '})();\n</script>'
    assert html.count(hook)==1
    return html.replace(hook, FLOW.replace('RECORDS',json.dumps(records))+hook)


class ReviewTest(unittest.TestCase):
    @unittest.skipUnless(Path(EDGE).is_file(), 'Microsoft Edge required')
    def test_recheck(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            page = Path(folder)/'replay.html'
            page.write_text(page_html(),encoding='utf8')
            result = subprocess.run([str(EDGE),'--headless','--disable-gpu','--no-first-run',
                                     '--user-data-dir='+str(page.parent/'profile'),
                                     '--dump-dom',page.as_uri()],capture_output=True,check=True,timeout=30)
            body = re.search(r'<body[^>]*>',result.stdout.decode('utf8')).group()
            self.assertIn('data-review="passed"',body)


if __name__=='__main__':
    unittest.main()
