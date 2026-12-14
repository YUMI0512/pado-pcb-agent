"""Run read-only checks in a specified, already open EDA session."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys


def threshold(value):
    number = float(value)
    if not math.isfinite(number) or number < 0.01:
        raise argparse.ArgumentTypeError('请输入至少 0.01 mil 的有限数值')
    return number


def main():
    parser = argparse.ArgumentParser(description='检查当前 PCB 的铜层直线宽度与铜到板边间距（mil）')
    parser.add_argument('--session', required=True, help='EDA sessionId')
    parser.add_argument('--width-mil', type=threshold, help='最小直线宽度')
    parser.add_argument('--edge-mil', type=threshold, help='最小铜到板边间距')
    parser.add_argument('--eda', default=shutil.which('lceda-pro') or r'D:\lceda-pro\lceda-pro.exe')
    args = parser.parse_args()
    options = {'mode': 'inspect'}
    if args.width_mil is not None:
        options['widthMil'] = args.width_mil
    if args.edge_mil is not None:
        options['edgeMil'] = args.edge_mil
    if len(options) == 1:
        parser.error('至少指定 --width-mil 或 --edge-mil')
    command = [args.eda, 'invoke', '--session', args.session, '--code-file',
               str(Path(__file__).resolve().with_name('grade-level2.js')),
               '--args', json.dumps(options), '--timeout', '45000']
    try:
        proc = subprocess.run(command, capture_output=True, timeout=55)
        envelope = json.loads(proc.stdout)
        if proc.returncode or not envelope.get('ok'):
            raise RuntimeError(envelope.get('error') or 'EDA 调用失败')
        result = envelope.get('value')
        if not isinstance(result, dict) or result.get('status') not in ('passed', 'violated', 'pending') or 'total' in result:
            raise RuntimeError('未收到自由检查结果，请确认 CLI 与评分脚本版本匹配。')
    except (OSError, subprocess.TimeoutExpired, ValueError, RuntimeError) as error:
        result = {'status': 'pending', 'reason': str(error)}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
