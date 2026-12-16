"""Exercise two real traces in a disposable EDA session, with real follow-up answers."""
from bridge_live import EDIT, main, replay


def multi(cli, session, js, remote):
    rules = [dict(type='min_trace_width', thresholdMil=8), dict(type='copper_to_board_edge', thresholdMil=20)]
    first = cli.invoke('insert', session, EDIT, remove=None)
    second_edit = EDIT.replace('320, y, 420, y', '530, y, 630, y').replace('30 : 16', '120 : 120').replace('10 : 6', '10 : 7')
    second = cli.invoke('insert2', session, second_edit, remove=None)

    def check(name, count):
        result = js(name, 'return await measure(await context(),__CLI__.args.rules);', rules=rules)
        assert result['report']['violationCount'] == count and not result['report']['pendingCount']
        print(name, count, flush=True)
        return result

    before = check('before', 3)
    a, b = before['groups']
    assert [g['item']['primitiveId'] for g in (a, b)] == [first, second]
    go = 'const {s,i,owned}=__CLI__.args;return await locate(s,s.groups[i],owned);'
    reject = 'try{'+go+'}catch(e){return e.message}'
    assert js('first', go, s=before, i=0, owned=None)['ownedId'] == first
    assert '其他选择' in js('protected', reject, s=before, i=1, owned=None)
    assert js('next', go, s=before, i=1, owned=first)['ids'] == [second]
    assert js('back', go, s=before, i=0, owned=second)['ids'] == [first]

    def ask(name, group, question, **extra):
        answer = remote('ask', name, primitiveType=group['item']['primitiveType'],
                        issues=group['issues'], question=question, **extra)
        assert answer['provider'] == 'Codex CLI'
        print(name, answer['answer'], flush=True)
        return dict(question=question, answer=answer['answer'])

    turn = ask('ask-a', a, '直接加宽这段线会怎样？')
    ask('again-a', a, '那我应该先做什么？', previous=turn)
    cli.invoke('repair', session, EDIT, remove=first)
    assert '变化' in js('stale', reject, s=before, i=0, owned=first)
    middle = check('middle', 1)
    assert middle['groups'] == [b]
    assert js('remaining', go, s=middle, i=0, owned=first)['ids'] == [second]
    ask('ask-b', b, '这个图元还有哪项违规？怎么改？')
    cli.invoke('repair2', session, second_edit, remove=second)
    assert check('after', 0)['report']['status'] == 'passed'
    cli.invoke('switch', session, replay['PCB_SETUP'], schematic=True)
    assert 'PCB' in js('wrong', reject, s=middle, i=0, owned=second)


if __name__ == '__main__':
    main(multi)
    print('PASS')
