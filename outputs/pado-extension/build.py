from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent


def core():
    grader = (ROOT.parent / 'grade-level2.js').read_text(encoding='utf-8')
    def section(start, end):
        a = grader.index(start)
        return grader[a:grader.index(end, a)]
    return (section('function isCopperLayer(', 'async function exclusionCheck(')
            + section('function dfmPoint(', 'const checkers =')
            + section('async function inspectPcb(', '// Only explicit')
            + (ROOT / 'bridge.js').read_text(encoding='utf-8-sig')
            + '\n' + (ROOT / 'connections.js').read_text(encoding='utf-8-sig')
            + '\n' + (ROOT / 'space.js').read_text(encoding='utf-8-sig')
            + '\n' + (ROOT / 'markers.js').read_text(encoding='utf-8-sig')
            + '\n' + (ROOT / 'review.js').read_text(encoding='utf-8-sig'))


if __name__ == '__main__':
    html = (ROOT / 'index.html').read_text(encoding='utf-8-sig')
    body = core() + ''.join('\n' + (ROOT / name).read_text(encoding='utf-8-sig')
                            for name in ('providers.js', 'panel.js'))
    assert html.count('/*PADO*/') == 1 and '</script' not in body.lower()
    with ZipFile(ROOT.parent / 'pado.eext', 'w') as z:
        for name, content in [('extension.json', (ROOT / 'extension.json').read_text(encoding='utf-8-sig')),
                              ('dist/index.js', (ROOT / 'index.js').read_text(encoding='utf-8-sig')),
                              ('iframe/index.html', html.replace('/*PADO*/', body))]:
            z.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
