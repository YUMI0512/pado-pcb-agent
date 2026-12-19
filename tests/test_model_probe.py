"""Cross-origin browser control and denied-request fallback using the probe payload."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from model_fixture import ROOT, SOURCE, EXPECTED, mock_server, record

EDGE = shutil.which('msedge') or Path(os.environ.get('ProgramFiles(x86)', '')) / 'Microsoft/Edge/Application/msedge.exe'


class ModelProbeTest(unittest.TestCase):
    @unittest.skipUnless(Path(EDGE).is_file(), 'Microsoft Edge required')
    def test_controls(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, mock_server() as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                page=Path(folder)/'test.html'
                with ZipFile(ROOT/'outputs/pado-model-probe.eext') as package:
                    html=package.read('iframe/index.html').decode()
                self.assertIn(SOURCE,html)
                harness="""<script>
                (async()=>{
                    const test=document.getElementById('test'), result=document.getElementById('result');
                    const prefs=new Map();
                    window.eda={sys_Storage:{
                        setExtensionUserConfig:(k,v)=>!!prefs.set(k,v),
                        getExtensionUserConfig:k=>prefs.get(k),
                        deleteExtensionUserConfig:k=>prefs.delete(k)
                    },sys_ClientUrl:{request(){throw Error('denied')}}};
                    await test.onclick();
                    const denied=result.textContent;
                    // Virtual time pauses for network IO. Delay delivery in the same clock as the timer.
                    eda.sys_ClientUrl.request=async(url,method,body,opts)=>{
                        url=url.replace('127.0.0.1:18769','127.0.0.1:PORT');
                        const response=await fetch(url,{method,body,...opts});
                        if(url.includes("/slow/")) await new Promise(resolve=>setTimeout(resolve,1000));
                        return response;
                    };
                    await test.onclick();
                    document.body.textContent=JSON.stringify({denied,browser:result.textContent,
                        remaining:prefs.size,enabled:!test.disabled});
                })();
                </script></body>""".replace('PORT',str(server.server_port))
                page.write_text(html.replace('</body>',harness),encoding='utf8')
                result=subprocess.run([str(EDGE),'--headless','--no-first-run','--disable-gpu',
                    '--user-data-dir='+str(page.parent/'profile'),'--virtual-time-budget=10000',
                    '--dump-dom',page.as_uri()],capture_output=True,timeout=30,check=True)
                body=re.search(r'<body>(.*?)</body>',result.stdout.decode('utf8'),re.S)
                data=json.loads(body.group(1))
                dest=ROOT/'work/model-probe'
                record(dest/'browser.json',data)
                record(dest/'browser-requests.json',server.events)
                self.assertIn('blocked-or-network',data['denied'])
                self.assertIn('手动检查仍可使用',data['denied'])
                self.assertEqual(data['remaining'],0)
                self.assertTrue(data['enabled'])
                for value in EXPECTED.values():
                    self.assertIn(' · '+value,data['browser'])
                self.assertIn('无跨域许可 · blocked-or-network',data['browser'])
                self.assertFalse(any(r['case']=='no-cors' and r['method']=='POST' for r in server.events))
                self.assertTrue(any(r['method']=='OPTIONS' for r in server.events))
            finally:
                server.shutdown()


if __name__=='__main__':
    unittest.main()
