from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


def build():
    root=Path(__file__).resolve().parent
    html=(root/'index.html').read_text(encoding='utf8')
    assert html.count('/*PROBE*/')==1
    html=html.replace('/*PROBE*/',(root/'probe.js').read_text(encoding='utf8'))
    with ZipFile(root.parent/'pado-model-probe.eext','w') as archive:
        for name,text in [('extension.json',(root/'extension.json').read_text(encoding='utf8')),
                          ('dist/index.js',(root/'index.js').read_text(encoding='utf8')),
                          ('iframe/index.html',html)]:
            archive.writestr(ZipInfo(name),text,compress_type=ZIP_DEFLATED)


if __name__=='__main__':
    build()
