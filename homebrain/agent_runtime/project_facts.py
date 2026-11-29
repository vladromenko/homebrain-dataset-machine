"""Read project-owned collection facts without routing routine guidance through a model."""


async def inspect(lab, session=None, field='next_action', view=None):
    target = (view or {}).get('task_id') or (session or {}).get('task_id') or 'station-setup'
    if (session or {}).get('project_id')!='smart-swarm' and not (view or {}).get('project_id')=='smart-swarm':
        target='station-setup'
    evidence = await lab.swarm.call('inspect',{'target':target,'field':field})
    if field=='next_action':
        explanation=await lab.swarm.call('inspect',{'target':target,'field':'explanation'})
        operator=explanation['value']['operator']
        next_task=operator.get('next_eligible_task')
        card=await lab.swarm.call('task_card',{'target':next_task['task_id']}) if next_task else None
        evidence.update(next_eligible_task=next_task,task_card=card,instruction=explanation['value']['instruction'])
    return evidence


def message(kind, evidence):
    value=evidence['value']
    if kind=='collection':
        task=evidence.get('next_eligible_task')
        if not task:return evidence.get('instruction','')+' No next eligible collection task is currently reported by the project.'
        card=evidence['task_card']
        return f"Next recording: {card['title']} ({task['task_id']}). Unmet collection requirement: {task.get('coverage_gap') or task.get('reason')}. {task.get('reason','')} Current step: {value.get('label',value.get('action','Await project readback'))}."
    if kind=='setup':
        instructions=value['operator'].get('instructions',{})
        return value['instruction']+' '+ ' '.join(str(text) for text in instructions.values())
    import json
    return ('Project collection progress: ' if kind=='progress' else 'Selected project capture evidence: ')+json.dumps(value,ensure_ascii=False)
