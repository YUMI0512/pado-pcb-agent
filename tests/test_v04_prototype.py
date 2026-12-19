"""Exercise the standalone Pado design without an EDA or model session."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDGE = shutil.which("msedge") or Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe"
FLOW = """
<script>
(async () => {
  const click = label => {
    const b = [...document.querySelectorAll('button')].find(
      e => e.getClientRects().length && e.textContent.includes(label));
    if (!b) throw Error(label);
    b.click();
  };
  const expect = text => {
    if (!document.body.innerText.includes(text)) throw Error(text);
  };
  const wait = () => new Promise(resolve => setTimeout(resolve, 1250));
  click('重新演示');
  click('开始检查');
  await wait();
  click('定位');
  click('试问断线风险');
  click('查看断点预览');
  expect('8.5 mil');
  click('回放方案 B');
  click('按原条件复检');
  await wait();
  expect('0 → 1 条');
  click('查看联动方案 C');
  click('回放方案 C');
  click('按原条件复检');
  await wait();
  expect('0 → 0 条');
  expect('6 → 8 mil');
  document.body.dataset.passed = 'yes';
})().catch(err => document.body.dataset.fail = err.message);
</script>
"""


class PrototypeTest(unittest.TestCase):
    @unittest.skipUnless(Path(EDGE).is_file(), "Microsoft Edge required")
    def test_connection_recovery(self):
        html = (ROOT / "outputs/pado-v04/index.html").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            page = Path(folder) / "flow.html"
            page.write_text(html.replace("</body>", FLOW + "</body>"), encoding="utf-8")
            result = subprocess.run(
                [str(EDGE), "--headless", "--disable-gpu", "--no-first-run",
                 "--window-size=1380,880", "--virtual-time-budget=6000",
                 "--user-data-dir=" + str(page.parent / "profile"), "--dump-dom", page.as_uri()],
                capture_output=True, check=True, timeout=30,
            )
            body = re.search(r"<body[^>]*>", result.stdout.decode("utf-8")).group()
            self.assertIn('data-passed="yes"', body)


if __name__ == "__main__":
    unittest.main()
