"""Only mutate the free-routing-test temporary copy created by bridge_live."""
from bridge_live import main

EDIT = """
if((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName!=='free-routing-test') throw Error();
const lines=(await eda.pcb_PrimitiveLine.getAll()).filter(o=>o.getState_Net()==='LED_A');
const target=lines.find(l=>l.getState_StartX()===939.4 && l.getState_EndX()===1039.4);
const next=lines.find(l=>l.getState_StartX()===1039.4 && l.getState_EndX()===1054.4);
if(!target || !next) throw Error('Unexpected fixture');
const {y,width,joint}=__CLI__.args;
const id=target.getState_PrimitiveId(),adjacent=next.getState_PrimitiveId();
const t=await eda.pcb_PrimitiveLine.modify(id,{startY:y,endY:y,lineWidth:width});
const n=await eda.pcb_PrimitiveLine.modify(adjacent,{startY:joint});
if(t.getState_StartY()!==y || t.getState_EndY()!==y || t.getState_LineWidth()!==width ||
   n.getState_StartY()!==joint || !(await eda.pcb_Document.save())) throw Error('Edit failed');
return {id,adjacent,y,width,joint};
"""


def connections(cli, session, js, remote):
    def edit(name, y, width, joint=515):
        ids=cli.invoke(name,session,EDIT,y=y,width=width,joint=joint)
        rats=cli.invoke(name+'-rats',session,'return await eda.pcb_Document.getRatlines();')
        assert not rats['hasMore'] and rats['total']==len(rats['items'])
        print(name,rats,flush=True)
        return ids, [r for r in rats['items'] if r['net']=='LED_A']

    ids,rats=edit('thin',515,6)
    assert not rats
    rules=[dict(type='min_trace_width',thresholdMil=8),dict(type='copper_to_board_edge',thresholdMil=20)]
    read='return await measure(await context(),__CLI__.args.rules);'
    s=js('before',read,rules=rules)
    g,=s['groups']
    assert g['item']['primitiveId']==ids['id']
    def predict(name,dy=None):
        result=js(name,'const {s,trial}=__CLI__.args; return await spaceFor(s,s.groups[0],6,trial);',
                  s=s,trial=None if dy is None else dict(dx=0,dy=dy))
        print(name,result['summary'],flush=True)
        contacts=result['links']['contacts']
        assert any(o.get('reference')=='R1.2' and o['at']=='start' for o in contacts)
        assert any(o['id']==ids['adjacent'] and o['at']=='end' for o in contacts)
        assert {o['reference'] for o in result['links']['reachable'] if o['kind']=='Pad'}=={'R1.2','D1.1'}
        return result
    predict('auto')
    keep=predict('widen',0)
    assert all(o['state']=='kept' for o in keep['links']['contacts'])
    shift=predict('shift',-20)
    assert [o['id'] for o in shift['links']['contacts'] if o['state']=='lost']==[ids['adjacent']]
    far=predict('far',-40)
    assert sum(o['state']=='lost' for o in far['links']['contacts'])==2
    args=dict(primitiveType='Line',issues=g['issues'],space=shift['summary'])
    advice=remote('advise','advice',**args)
    print(advice,flush=True)
    answer=remote('ask','answer',question='只移这段会断线吗？应该怎么调整相邻走线？',**args)
    print(answer,flush=True)
    assert advice['provider']==answer['provider']=='Codex CLI'
    assert not edit('wide',515,8)[1]
    single=edit('alone',495,8)[1]
    assert len(single)==1 and {single[0]['startId'],single[0]['endId']}=={ids['id'],ids['adjacent']}
    assert len(edit('far-alone',475,8)[1])==2
    assert not edit('joint',495,8,495)[1]
    assert js('after',read,rules=rules)['report']['status']=='passed'


if __name__=='__main__':
    main(connections)
    print('PASS')
