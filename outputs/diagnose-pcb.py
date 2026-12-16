"""Read-only PCB diagnosis. Measurements and comparisons come from Pado, not the model."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
tutor = runpy.run_path(str(ROOT / 'level2-tutor.py'))
inspect = runpy.run_path(str(ROOT / 'inspect-pcb.py'))
WIDTH = 'min_trace_width'
EDGE = 'copper_to_board_edge'
LABELS = {WIDTH: '线宽', EDGE: '铜到板边间距'}
SCOPE = '仅覆盖所选规则支持的图元，不代表完整 DRC 或打样审核通过。'


def groups_for(check):
    groups = {}
    for row in check.get('checks', []):
        for item in row.get('violations', []):
            key = (item['primitiveType'], item['primitiveId'])
            group = groups.setdefault(key, dict(primitiveType=key[0], primitiveId=key[1],
                                               layer=item['layer'], position=item['position']['canvasMil'],
                                               issues=[]))
            group['issues'].append(dict(type=row['type'], measuredMil=item['measuredMil'],
                                        thresholdMil=item['thresholdMil']))
    return sorted(groups.values(), key=lambda g: -len(g['issues']))


def compare(previous, current):
    def blocked(reason):
        return dict(status='skipped', reason=reason)
    try:
        old, new = previous['inspection'], current['inspection']
        if any(r['status'] not in ('passed', 'violated') for r in (old, new)):
            return blocked('存在待复检项，不能确认违规是否消除。')
        if (previous['sessionKey'] != current['sessionKey'] or old['project'] != new['project']
                or old['pcb'] != new['pcb']):
            return blocked('会话、工程或图页不同。')

        def settings(report):
            return sorted((r['type'], r['thresholdMil'], r['toleranceMil']) for r in report['checks'])

        if settings(old) != settings(new):
            return blocked('检查项目、阈值或容差不同。')

        def records(report):
            return {(row['type'], v['primitiveType'], v['primitiveId']): v['measuredMil']
                    for row in report['checks'] for v in row['violations']}

        a, b = records(old), records(new)
        changes = []
        for key in sorted(a.keys() | b.keys()):
            state = 'new' if key not in a else 'absent' if key not in b else 'remaining'
            changes.append(dict(type=key[0], primitiveType=key[1], primitiveId=key[2],
                                state=state, beforeMil=a.get(key), afterMil=b.get(key)))
        return dict(status='compared', before=len(a), after=len(b), changes=changes)
    except (KeyError, TypeError, AttributeError):
        return blocked('历史报告结构不完整。')


def advise(group, codex, *, explain_fallback=False):
    # Send only the selected measurements, never file paths, project names, nets or previous reports.
    issues = group['issues']
    kinds = {issue['type'] for issue in issues}
    if len(kinds) == 2:
        why = '同一段线过细且靠近板边。中心线不动时，加宽会让铜边更靠近板框。'
        how = '先向板内移动走线，为加宽留出空间，再调整线宽。保存后按原阈值复检两项。'
    elif WIDTH in kinds:
        why = '该段走线宽度低于要求。'
        how = '将该段线加宽至要求值，留意邻近铜的间距，保存后复检。'
    else:
        why = '该图元的铜边距低于要求。'
        how = '检查最近板边，在满足布局要求的前提下将铜向板内调整，保存后复检。'
    template = dict(look='查看报告中优先列出的图元。', why=why, how=how)
    focus = dict(kind='inspection', primitiveType=group['primitiveType'], issues=issues)
    role = ('你在审查用户自己的 PCB。使用“用户设定的阈值”，不要提题目、关卡或学员。'
            '解释这些测量结果，所有问题属于同一图元。'
            '只写中文定性解释，不要写数字、单位、标识符或任何通过结论。'
            '若同时有两项问题，说明加宽对板边间距的影响，给出向内调整和加宽的顺序。'
            'how 必须提醒保存后复检。')
    config = {'tutor': {'templates': {'inspection': template}, 'role': role}}
    model = tutor['DEFAULT_MODEL']
    try:
        hints, usage = tutor['generate_hints'](codex, {'checks': []}, focus, model, config)
        text = hints['why'] + hints['how']
        if 'hintNote' in usage:
            reason = '回复不完整或格式不符'
        elif re.search(r'\d|通过|打样|https?://|已修复|已消除', text):
            reason = '建议含额外数字、链接或结论'
        elif '复检' not in hints['how'] or '保存' not in hints['how']:
            reason = '未明确提醒保存和复检'
        elif len(kinds) == 2 and not all(term in text for term in ('加宽', '板边', '内')):
            reason = '未说明加宽和板边间距的关联'
        else:
            return dict(provider='Codex CLI', model=model, modelUsage=usage, why=hints['why'], how=hints['how'])
    except subprocess.TimeoutExpired:
        reason = '模型请求超时'
    except FileNotFoundError:
        reason = '找不到 Codex CLI 或所需文件'
    except (OSError, ValueError, RuntimeError):
        reason = '模型调用失败，请检查 Codex CLI 和登录状态'
    fallback = dict(provider='template', hintNote='本次提示由模板兜底', why=why, how=how)
    if explain_fallback:
        fallback['fallbackReason'] = reason
    return fallback


def render(report):
    check = report['inspection']
    lines = []
    if 'checks' in check:
        lines.append(f"{check['project']} · {check['pcb']['name']} | {check['violationCount']} 条违规，"
                     f"{len(report['groups'])} 个图元，{check['pendingCount']} 项待复检")
    else:
        lines.append('待复检 · ' + check['reason'])
    for row in check.get('checks', []):
        state = {'passed': '通过', 'violated': '违规', 'pending': '待复检'}[row['status']]
        detail = row.get('reason') or f"最小实测 {row['minimumMeasuredMil']} mil，要求 ≥ {row['thresholdMil']} mil"
        lines.append(f"{LABELS[row['type']]} · {state} · {detail}")
    for group in report['groups']:
        pos = group['position']
        lines.append(f"{group['primitiveType']} {group['primitiveId']} · 层 {group['layer']} · 画布 ({pos['x']}, {pos['y']}) mil")
        for issue in group['issues']:
            lines.append(f"  {LABELS[issue['type']]} {issue['measuredMil']} mil，要求 ≥ {issue['thresholdMil']} mil")
        if 'advice' in group:
            advice = group['advice']
            lines.extend([advice.get('hintNote', 'AI 建议'), '为什么 · ' + advice['why'], '怎么改 · ' + advice['how']])
    diff = report.get('comparison')
    if diff and diff['status'] == 'compared':
        lines.append(f"同条件复检 · 违规记录 {diff['before']} → {diff['after']}")
        for item in diff['changes']:
            state = {'absent': '未再检出', 'remaining': '仍存在', 'new': '新增'}[item['state']]
            lines.append(f"  {item['primitiveId']} · {LABELS[item['type']]} · {state}")
    elif diff:
        lines.append('跳过对比 · ' + diff['reason'])
    lines.append(SCOPE)
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='Pado 当前 PCB 诊断与同条件复检')
    parser.add_argument('--session', required=True)
    parser.add_argument('--width-mil', type=inspect['threshold'])
    parser.add_argument('--edge-mil', type=inspect['threshold'])
    parser.add_argument('--eda')
    parser.add_argument('--codex', default='codex')
    parser.add_argument('--previous', type=Path, help='上次 --save 的报告')
    parser.add_argument('--save', type=Path, help='新建 JSON 报告，不覆盖已有文件')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if args.width_mil is None and args.edge_mil is None:
        parser.error('至少指定一项阈值')
    command = [sys.executable, '-B', '-X', 'utf8', ROOT / 'inspect-pcb.py', '--session', args.session]
    for flag, value in [('--width-mil', args.width_mil), ('--edge-mil', args.edge_mil), ('--eda', args.eda)]:
        if value is not None:
            command.extend([flag, str(value)])
    try:
        check = json.loads(subprocess.check_output(command, timeout=65))
    except (subprocess.SubprocessError, OSError, ValueError):
        check = {'status': 'pending', 'reason': '未取得完整的 CLI 检查结果，请确认 EDA 会话后重试。'}
    groups = groups_for(check)
    report = dict(sessionKey=hashlib.sha256(args.session.encode()).hexdigest(), inspection=check,
                  groups=groups, scope=SCOPE)
    if args.previous:
        try:
            report['comparison'] = compare(json.loads(args.previous.read_bytes()), report)
        except (OSError, ValueError):
            report['comparison'] = dict(status='skipped', reason='无法读取历史报告。')
    if groups:
        groups[0]['advice'] = advise(groups[0], args.codex)
    data = json.dumps(report, ensure_ascii=False, indent=2)
    print(data if args.json else render(report))
    if args.save:
        try:
            with args.save.open('x', encoding='utf-8') as file:
                file.write(data + '\n')
        except OSError as error:
            parser.error(f'未保存报告，请指定可写的新文件。{error}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
