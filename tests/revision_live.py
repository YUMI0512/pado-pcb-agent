"""Use the real EDA on the disposable free-routing-test copy only."""
from bridge_live import main
from connections_live import EDIT

READ = """
const rules=[{type:WIDTH,thresholdMil:8},{type:EDGE,thresholdMil:20}];
const current=await readRevision(await context(),rules);
return {current,delta:compareRevision(__CLI__.args.previous,current)};
"""
NEIGHBOR = """
if((await eda.dmt_Project.getCurrentProjectInfo()).friendlyName!=='free-routing-test') throw Error();
const {id,width}=__CLI__.args;
const line=await eda.pcb_PrimitiveLine.modify(id,{lineWidth:width});
if(line.getState_LineWidth()!==width) throw Error();
return await eda.pcb_Document.save();
"""


def revision(cli, session, js, remote):
    previous=None

    def check(name):
        nonlocal previous
        out=js(name,READ,previous=previous)
        previous=out['current']
        d=out['delta']
        print(name,previous['report']['violationCount'],d['rats'],flush=True)
        assert d['complete'] and d['rats'] is not None
        return d

    def edit(name,y,width,joint=515):
        return cli.invoke(name+'-edit',session,EDIT,y=y,width=width,joint=joint)

    ids=edit('thin',515,6)
    assert check('thin')['rats']==0
    assert check('unchanged')['changes']['remaining'][0]['measuredMil']==6
    edit('alone',495,8)
    alone=check('alone')
    fixed,=alone['changes']['fixed']
    assert fixed['id']==ids['id'] and fixed['after']==8 and fixed['measuredMil']==6
    rat,=alone['addedRats']
    assert rat['net']=='LED_A' and {rat['a'],rat['b']}==set([ids['id'],ids['adjacent']])
    edit('joint',495,8,495)
    joint=check('joint')
    assert joint['removedRats']==[rat] and joint['rats']==0
    edit('reset',515,6)
    assert check('reset')['changes']['added'][0]['id']==ids['id']
    edit('replace',515,8)
    assert cli.invoke('new-thin',session,NEIGHBOR,id=ids['adjacent'],width=5)
    replaced=check('replace')['changes']
    assert replaced['fixed'][0]['id']==ids['id'] and replaced['added'][0]['id']==ids['adjacent']
    assert not replaced['remaining'] and not replaced['uncertain']
    assert cli.invoke('restore',session,NEIGHBOR,id=ids['adjacent'],width=15)
    final=check('final')
    assert final['rats']==0 and previous['report']['status']=='passed'
    assert final['changes']['fixed'][0]['after']==15
    print('PASS')


if __name__=='__main__':
    main(revision)
