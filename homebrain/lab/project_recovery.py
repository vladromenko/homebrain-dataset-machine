"""Ask the scientific owner to reconcile persisted effects; never repeat the action."""


async def reconcile_peer(lab,session):
    snapshot=await lab.swarm.call('snapshot',{'target':session['task_id']})
    unknown=[row for row in snapshot.get('pending_work',[]) if row.get('status')=='unknown']
    for row in unknown:
        await lab.swarm.call('reconcile',{'identifier':row['operation_id']})
    snapshot=await lab.swarm.call('snapshot',{'target':session['task_id']})
    if any(row.get('status')=='unknown' for row in snapshot.get('pending_work',[])):
        raise PermissionError('The project recorder outcome remains unknown. Check native STOP and retained evidence; Start was not repeated.')
    return snapshot
