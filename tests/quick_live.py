"""Exercise the three quick questions through the existing EDA and Codex bridge."""
from bridge_live import main
from connections_live import EDIT


def quick(cli, session, js, remote):
    ids = cli.invoke('thin', session, EDIT, y=515, width=6, joint=515)
    rules = [dict(type='min_trace_width', thresholdMil=8), dict(type='copper_to_board_edge', thresholdMil=20)]
    snapshot = js('before', 'return await measure(await context(),__CLI__.args.rules);', rules=rules)
    group, = snapshot['groups']
    assert group['item']['primitiveId'] == ids['id']
    read = 'const {s,trial}=__CLI__.args; return await spaceFor(s,s.groups[0],6,trial);'
    previous = None
    for key, question, dy in [('why', '为什么', None), ('how', '怎么改', None),
                              ('risk', '移动后会断线吗', -20)]:
        trial = None if dy is None else dict(dx=0, dy=dy)
        data = js(key+'-space', read, s=snapshot, trial=trial)
        if trial:
            previous = None
            lost, = [o for o in data['links']['contacts'] if o['state']=='lost']
            assert lost['id']==ids['adjacent'] and lost['at']=='end'
        answer = remote('ask', key, primitiveType='Line', issues=group['issues'],
                        space=data['summary'], question=question, **(dict(previous=previous) if previous else {}))
        assert answer['provider']=='Codex CLI' and answer['answer']
        print(key, answer, flush=True)
        assert js(key+'-confirm', read, s=snapshot, trial=trial)==data
        previous = dict(question=question, answer=answer['answer'])
    cli.invoke('widen', session, EDIT, y=515, width=8, joint=515)
    after = js('after', 'return await measure(await context(),__CLI__.args.rules);', rules=rules)
    assert after['report']['status']=='passed'
    print('PASS')


if __name__=='__main__':
    main(quick)
