"""Probe neighbor geometry and AI responses on a temporary PCB, never on the original."""
from bridge_live import main, EDIT

SETUP = """
if ((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName!=='free-routing-test') throw Error();
const pad=await eda.pcb_PrimitivePad.create(2,'P',350,60,0,['RECT',20,20,0],'',null,0,0,0,false,0);
const near=await eda.pcb_PrimitiveLine.create('',2,385,45,430,45,10);
const other=await eda.pcb_PrimitiveLine.create('',1,320,32,420,32,10);
if (!await eda.pcb_Document.save()) throw Error();
return {pad:pad.getState_PrimitiveId(),line:near.getState_PrimitiveId(),other:other.getState_PrimitiveId()};
"""
EDIT_NEIGHBOR = """
if ((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName!=='free-routing-test') throw Error();
const {id,kind,y,width}=__CLI__.args;
const obj=kind==='pad'?await eda.pcb_PrimitivePad.modify(id,{y}):
    await eda.pcb_PrimitiveLine.modify(id,{startY:y,endY:y,lineWidth:width});
if (!obj || !await eda.pcb_Document.save()) throw Error();
return {id,y:kind==='pad'?obj.getState_Y():obj.getState_StartY()};
"""


def space(cli, session, js, remote):
    target=cli.invoke('target',session,EDIT,remove=None)
    ids=cli.invoke('setup',session,SETUP)
    rules=[dict(type='min_trace_width',thresholdMil=8),dict(type='copper_to_board_edge',thresholdMil=20)]
    read='return await measure(await context(),__CLI__.args.rules);'
    s=js('before',read,rules=rules)
    g,=s['groups']
    assert g['item']['primitiveId']==target
    probe='const {s}=__CLI__.args;return await spaceFor(s,s.groups[0],6);'

    def move(name, kind, y):
        result=cli.invoke(name,session,EDIT_NEIGHBOR,id=ids[kind],kind=kind,y=y,width=10)
        assert result['y']==y

    def advice(name, summary, question=None):
        args=dict(primitiveType='Line',issues=g['issues'],space=summary)
        if question:
            args['question']=question
        result=remote('ask' if question else 'advise',name,**args)
        print(name,result,flush=True)
        assert result['provider']=='Codex CLI'

    original=js('open-space',probe,s=s)
    free=original['summary']
    print(free,flush=True)
    assert free['state']=='shift' and free['dy']==8 and free['dx']==0 and free['room']==14
    assert free['PadGap']==31 and free['LineGap']==21 and free['finalEdge']==20
    move('line-in','line',37)
    tight=js('line-block',probe,s=s)['summary']
    assert tight['state']=='blocked' and tight['limit']=='Line' and tight['room']==6
    assert js('stale-space','try{sameSpace(__CLI__.args.old,__CLI__.args.now);}catch(e){return e.message}',
              old=original,now=js('changed',probe,s=s)).startswith('邻近')
    move('line-back','line',45)
    move('pad-in','pad',42)
    pad=js('pad-block',probe,s=s)['summary']
    assert pad['state']=='blocked' and pad['limit']=='Pad' and pad['room']==6
    advice('pad-answer',pad,'这里能直接把线往板内移吗？')
    move('pad-back','pad',60)
    current=js('restored',probe,s=s)['summary']
    assert current==free
    advice('move-advice',current)
    cli.invoke('repair',session,EDIT_NEIGHBOR,id=target,kind='line',
               y=g['item']['start']['dataMil']['y']+free['dy'],width=free['targetWidth'])
    after=js('after',read,rules=rules)
    assert after['report']['status']=='passed' and after['report']['violationCount']==0


if __name__=='__main__':
    main(space)
    print('PASS')
