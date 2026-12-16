"""Load the packaged HTML in a browser. Test only DOM bindings, without a simulated PCB."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
browser = shutil.which('msedge') or Path(os.environ.get('ProgramFiles(x86)', '')) / 'Microsoft/Edge/Application/msedge.exe'
with TemporaryDirectory(dir=ROOT / 'work', ignore_cleanup_errors=True) as temp:
    page = Path(temp) / 'probe.html'
    with ZipFile(ROOT / 'outputs/pado.eext') as package:
        html = package.read('iframe/index.html').decode()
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
    assert b'<body data-bound="yes">' in result.stdout
    print('PASS packaged panel bindings')
