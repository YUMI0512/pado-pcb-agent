from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

root = Path(__file__).resolve().parent
with ZipFile(root.parent / 'pado-probe.eext', 'w', ZIP_DEFLATED) as archive:
    for name in ('extension.json', 'index.js', 'iframe/index.html'):
        entry = ZipInfo('dist/index.js' if name == 'index.js' else name)
        archive.writestr(entry, (root / name).read_text(encoding='utf-8-sig'), compress_type=ZIP_DEFLATED)
